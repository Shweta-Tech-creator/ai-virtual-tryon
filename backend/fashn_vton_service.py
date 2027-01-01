import re
import numpy as np
from PIL import Image
import uuid

import database
from config import settings
from garment_processing import (
    DEFAULT_CATEGORY_DESCRIPTIONS,
    FASHN_CATEGORY_MAP,
    resolve_segmentation_free,
    validate_category,
    validate_garment_photo_type,
)
from idm_vton_service import _EXECUTOR, _abort_if_cancelled
from image_storage import cleanup_temp_files, save_pil_result
from logo_reprojector import apply_tryon_logo_preservation
from model_loader import model_registry

_SKIRT_OR_SHORTS_DESC_RE = re.compile(
    r"\b(skirts?|skorts?|miniskirts?|mini-skirts?|shorts|hotpants|bermuda)\b",
    re.IGNORECASE,
)


def _detect_garment_photo_type_from_seg(seg_pred: np.ndarray) -> str:
    """Classify garment upload as 'model' or 'flat-lay' from a precomputed FASHN seg map."""
    from fashn_human_parser import LABELS_TO_IDS

    total_pixels = max(1, seg_pred.size)
    face_ratio = float(np.sum(seg_pred == LABELS_TO_IDS["face"])) / total_pixels
    hair_ratio = float(np.sum(seg_pred == LABELS_TO_IDS["hair"])) / total_pixels
    upper_limb_ratio = float(
        np.sum(np.isin(seg_pred, [LABELS_TO_IDS["arms"], LABELS_TO_IDS["hands"]]))
    ) / total_pixels
    limb_ids = [
        LABELS_TO_IDS["arms"],
        LABELS_TO_IDS["hands"],
        LABELS_TO_IDS["legs"],
        LABELS_TO_IDS["feet"],
    ]
    limb_ratio = float(np.sum(np.isin(seg_pred, limb_ids))) / total_pixels

    if (
        face_ratio > 0.003
        or upper_limb_ratio > 0.03
        or limb_ratio > 0.12
        or (hair_ratio > 0.015 and limb_ratio > 0.02)
    ):
        return "model"
    return "flat-lay"


def _person_has_wide_flared_trousers(person_seg: np.ndarray) -> bool:
    """
    Detect genuinely wide/flared palazzo trousers or long flowing dresses that flare wide
    relative to the hips (where maskless FASHN v1.5 alone may leave outer trouser flares under
    a shorter skirt). Slim/straight/tapered jeans and pants stay False so maskless mode runs
    without painting 127-gray halos onto clean studio backgrounds.
    """
    from fashn_human_parser import LABELS_TO_IDS

    total_pixels = max(1, person_seg.size)
    dress_ratio = float(np.sum(person_seg == LABELS_TO_IDS["dress"])) / total_pixels
    if dress_ratio >= 0.08:
        return True

    pants_mask = person_seg == LABELS_TO_IDS["pants"]
    if float(np.sum(pants_mask)) / total_pixels < 0.03:
        return False

    rows = np.where(pants_mask.any(axis=1))[0]
    if rows.size < 40:
        return False

    hip_rows = rows[max(0, int(0.05 * rows.size)) : max(1, int(0.28 * rows.size))]
    calf_rows = rows[int(0.55 * rows.size) : max(int(0.55 * rows.size) + 1, int(0.92 * rows.size))]
    if hip_rows.size == 0 or calf_rows.size == 0:
        return False

    hip_fg = np.median(pants_mask[hip_rows].sum(axis=1))
    calf_fg = np.percentile(pants_mask[calf_rows].sum(axis=1), 75)
    if hip_fg <= 0:
        return False

    hip_spans = [
        int(np.where(pants_mask[r])[0][-1] - np.where(pants_mask[r])[0][0] + 1) for r in hip_rows
    ]
    calf_spans = [
        int(np.where(pants_mask[r])[0][-1] - np.where(pants_mask[r])[0][0] + 1) for r in calf_rows
    ]
    med_hip_span = max(1.0, float(np.median(hip_spans)))
    med_calf_span = float(np.percentile(calf_spans, 75))

    return bool(calf_fg >= hip_fg * 0.96 and med_calf_span >= med_hip_span * 1.15)


def should_use_maskless_lower_body(
    person_seg: np.ndarray,
    garment_seg: np.ndarray,
    garment_description: str = "",
) -> bool:
    """
    Decide whether auto-mode lower_body try-on should use maskless generation (True, FASHN v1.5
    default) or masked garment erasure (False).

    Official FASHN v1.5 maskless generation works cleanly across pants, jeans, and skirts worn
    over slim/regular trousers while avoiding 127-gray background halos. Masked erasure is engaged
    selectively only when trying a skirt or shorts onto wide flared palazzo trousers or long dresses.
    """
    from fashn_human_parser import LABELS_TO_IDS

    desc_is_skirt_or_shorts = bool(_SKIRT_OR_SHORTS_DESC_RE.search(garment_description or ""))

    garment_total = max(1, garment_seg.size)
    skirt_ratio = float(np.sum(garment_seg == LABELS_TO_IDS["skirt"])) / garment_total
    pants_ratio = float(np.sum(garment_seg == LABELS_TO_IDS["pants"])) / garment_total
    seg_is_skirt = skirt_ratio >= 0.02 and skirt_ratio >= pants_ratio * 1.1

    seg_is_shorts = False
    lower_garment_mask = np.isin(
        garment_seg, [LABELS_TO_IDS["pants"], LABELS_TO_IDS["skirt"]]
    )
    if np.any(lower_garment_mask):
        ys, xs = np.where(lower_garment_mask)
        bbox_h = int(ys.max() - ys.min() + 1)
        bbox_w = max(1, int(xs.max() - xs.min() + 1))
        if (skirt_ratio + pants_ratio) >= 0.04 and (bbox_h / bbox_w) < 0.92:
            seg_is_shorts = True

    if not (desc_is_skirt_or_shorts or seg_is_skirt or seg_is_shorts):
        return True

    return not _person_has_wide_flared_trousers(person_seg)


def should_use_maskless_dress(person_seg: np.ndarray) -> bool:
    """
    Decide whether auto-mode dresses (one-pieces) try-on should run maskless (True)
    or erase existing clothes first (False).

    Measures garment pixel ratios relative to person foreground area (`person_seg > 0`)
    as well as total frame so full-body outdoor photos wearing shorts, mini-skirts,
    tank tops, or jeans still engage clean erasure instead of bleeding through the dress.
    """
    from fashn_human_parser import LABELS_TO_IDS

    total_pixels = max(1, person_seg.size)
    person_pixels = max(1, int(np.sum(person_seg > 0)))

    pants_px = float(np.sum(person_seg == LABELS_TO_IDS["pants"]))
    dress_px = float(np.sum(person_seg == LABELS_TO_IDS["dress"]))
    skirt_px = float(np.sum(person_seg == LABELS_TO_IDS["skirt"]))
    top_px = float(np.sum(person_seg == LABELS_TO_IDS["top"]))

    if (
        (pants_px / total_pixels) >= 0.02
        or (dress_px / total_pixels) >= 0.05
        or (skirt_px / total_pixels) >= 0.05
        or (pants_px / person_pixels) >= 0.015
        or (skirt_px / person_pixels) >= 0.03
        or (dress_px / person_pixels) >= 0.04
        or (top_px / person_pixels) >= 0.04
    ):
        return False
    return not _person_has_wide_flared_trousers(person_seg)


def _dwpose_to_openpose_keypoints(person_pose: dict | None) -> dict | None:
    """Convert normalized DWPose candidate array `(18, 2)` into `(384, 512)` OpenPose dict."""
    if not isinstance(person_pose, dict):
        return None
    bodies = person_pose.get("bodies") or {}
    cand = bodies.get("candidate")
    if cand is None:
        return None
    arr = np.asarray(cand, dtype=np.float32)
    if arr.ndim != 2 or arr.shape[0] < 12 or arr.shape[1] < 2:
        return None
    pts: list[float] = []
    for idx in range(18):
        if idx < arr.shape[0]:
            nx, ny = float(arr[idx, 0]), float(arr[idx, 1])
            if 0.0 <= nx <= 1.0 and 0.0 <= ny <= 1.0:
                pts.extend([nx * 384.0, ny * 512.0])
                continue
        pts.extend([-1.0, -1.0])
    return {"pose_keypoints_2d": pts}


def detect_garment_photo_type(pipeline, garment_pil: Image.Image) -> str:
    """
    Detect whether a garment upload is worn by a person ('model') or a standalone product/flat-lay ('flat-lay')
    using FashnHumanParser body/face anatomy labels so flat-lay skirts/tops are never cropped by human parsing.
    """
    resized = pipeline.pre_resize(garment_pil.convert("RGB"), allow_upsampling=False)
    seg_pred = pipeline.hp_model.predict(np.array(resized))
    return _detect_garment_photo_type_from_seg(seg_pred)


def submit_fashn_tryon_job(
    *,
    job_id: str,
    user_id: str,
    person_image_id: str,
    garment_image_id: str,
    garment_id: str,
    person_file: str,
    garment_file: str,
    person_pil: Image.Image,
    garment_pil: Image.Image,
    category: str,
    garment_description: str,
    garment_photo_type: str,
    segmentation_free: str = "auto",
    denoise_steps: int,
    seed: int,
    randomize_seed: bool,
    logo_spec: dict | None = None,
) -> None:
    _EXECUTOR.submit(
        _run_fashn_pipeline_job,
        job_id=job_id,
        user_id=user_id,
        person_image_id=person_image_id,
        garment_image_id=garment_image_id,
        garment_id=garment_id,
        person_file=person_file,
        garment_file=garment_file,
        person_pil=person_pil,
        garment_pil=garment_pil,
        category=category,
        garment_description=garment_description,
        garment_photo_type=garment_photo_type,
        segmentation_free=segmentation_free,
        denoise_steps=denoise_steps,
        seed=seed,
        randomize_seed=randomize_seed,
        logo_spec=logo_spec,
    )


def _run_fashn_pipeline_job(
    *,
    job_id: str,
    user_id: str,
    person_image_id: str,
    garment_image_id: str,
    garment_id: str,
    person_file: str,
    garment_file: str,
    person_pil: Image.Image,
    garment_pil: Image.Image,
    category: str,
    garment_description: str,
    garment_photo_type: str,
    segmentation_free: str = "auto",
    denoise_steps: int,
    seed: int,
    randomize_seed: bool,
    logo_spec: dict | None = None,
) -> None:
    fashn_loaded_for_job = False
    try:
        import torch

        valid_cat = validate_category(category)
        valid_photo_type = validate_garment_photo_type(garment_photo_type)
        use_seg_free = resolve_segmentation_free(valid_cat, segmentation_free)
        fashn_cat = FASHN_CATEGORY_MAP[valid_cat]
        clean_desc = (garment_description or "").strip() or DEFAULT_CATEGORY_DESCRIPTIONS[valid_cat].capitalize()

        with model_registry.gpu_lock:
            _abort_if_cancelled(job_id)
            database.update_job(
                job_id,
                stage_label="Loading FASHN VTON v1.5 (MMDiT + DWPose + HumanParser)...",
                progress_pct=15,
            )
            pipeline = model_registry.prepare_fashn_for_inference()
            fashn_loaded_for_job = True

            _abort_if_cancelled(job_id)
            database.update_job(
                job_id,
                stage_label="Running DWPose keypoints & FASHN semantic parsing...",
                progress_pct=40,
            )
            clean_seg_mode = (segmentation_free or "auto").strip().lower()
            garment_seg = None
            if valid_photo_type == "auto" or (
                clean_seg_mode == "auto" and valid_cat in ("lower_body", "dresses")
            ):
                resized_garment = pipeline.pre_resize(
                    garment_pil.convert("RGB"), allow_upsampling=False
                )
                garment_seg = pipeline.hp_model.predict(np.array(resized_garment))

            resolved_photo_type = (
                _detect_garment_photo_type_from_seg(garment_seg)
                if valid_photo_type == "auto"
                else valid_photo_type
            )
            if clean_seg_mode == "auto" and valid_cat in ("lower_body", "dresses"):
                resized_person = pipeline.pre_resize(
                    person_pil.convert("RGB"), allow_upsampling=False
                )
                person_seg = pipeline.hp_model.predict(np.array(resized_person))
                if valid_cat == "lower_body":
                    use_seg_free = should_use_maskless_lower_body(
                        person_seg=person_seg,
                        garment_seg=garment_seg,
                        garment_description=garment_description,
                    )
                else:
                    use_seg_free = should_use_maskless_dress(person_seg=person_seg)

            actual_seed = seed
            if randomize_seed or seed == -1:
                actual_seed = int(torch.randint(0, 2**32 - 1, size=(1,)).item())

            steps = max(20, min(60, int(denoise_steps)))
            # Official FASHN v1.5 guidance scale is 1.5 across masked and maskless inference
            cfg_scale = 1.5
            database.update_job(
                job_id,
                stage_label=f"FASHN v1.5 pixel-space MMDiT ({fashn_cat}, {resolved_photo_type}, 0/{steps})...",
                progress_pct=55,
            )

            def on_step(step_num: int, total_steps: int) -> None:
                pct = 55 + int((step_num / max(1, total_steps)) * 39)
                database.update_job(
                    job_id,
                    stage_label=f"FASHN v1.5 diffusion step {step_num}/{total_steps}...",
                    progress_pct=min(94, pct),
                )

            output = pipeline(
                person_image=person_pil.convert("RGB"),
                garment_image=garment_pil.convert("RGB"),
                category=fashn_cat,
                garment_photo_type=resolved_photo_type,
                num_samples=1,
                num_timesteps=steps,
                guidance_scale=cfg_scale,
                seed=actual_seed,
                segmentation_free=use_seg_free,
                step_callback=on_step,
                is_cancelled_fn=lambda: database.is_job_cancelled(job_id),
            )

            _abort_if_cancelled(job_id)
            fashn_keypoints = _dwpose_to_openpose_keypoints(
                getattr(output, "person_pose", None) or getattr(pipeline, "last_person_pose", None)
            )
            final_img = apply_tryon_logo_preservation(
                generated_pil=output.images[0],
                garment_pil=garment_pil,
                category=valid_cat,
                logo_spec=logo_spec,
                keypoints=fashn_keypoints,
                parse_fn=lambda img: (
                    pipeline.hp_model.predict(
                        np.array(pipeline.pre_resize(img.convert("RGB"), allow_upsampling=False))
                    ),
                    "fashn",
                ),
                progress_cb=lambda: database.update_job(
                    job_id,
                    stage_label="Preserving crisp original logo onto worn garment...",
                    progress_pct=95,
                ),
            )

            _abort_if_cancelled(job_id)
            database.update_job(
                job_id,
                stage_label="Saving FASHN v1.5 generated image...",
                progress_pct=96,
            )
            result_id = uuid.uuid4().hex
            result_file = save_pil_result(final_img, "results", f"tryon_{result_id}")

            database.save_tryon_result(
                result_id=result_id,
                user_id=user_id,
                person_image_id=person_image_id,
                garment_id=garment_id,
                person_file=person_file,
                garment_file=garment_file,
                result_file=result_file,
                mask_file=None,
                category=valid_cat,
                garment_description=clean_desc,
                denoise_steps=steps,
                seed=actual_seed,
                engine=settings.fashn_model_id,
            )
            database.update_job(
                job_id,
                status="completed",
                stage_label=f"Completed with FASHN v1.5 ({resolved_photo_type})",
                progress_pct=100,
                result_id=result_id,
            )
    except InterruptedError:
        database.update_job(
            job_id,
            status="cancelled",
            stage_label="Cancelled by user",
        )
    except Exception as exc:
        database.update_job(
            job_id,
            status="failed",
            stage_label="FASHN v1.5 generation failed",
            error=str(exc),
            error_details=[
                "Verify NVIDIA CUDA GPU and fashn-ai/fashn-vton-1.5 + DWPose weights (docker/download_checkpoints.sh)."
            ],
        )
    finally:
        if fashn_loaded_for_job:
            with model_registry.gpu_lock:
                model_registry.finish_fashn_inference()
        cleanup_temp_files(job_id)
