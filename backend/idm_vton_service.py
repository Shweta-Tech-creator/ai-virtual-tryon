from concurrent.futures import ThreadPoolExecutor
import uuid
from PIL import Image

import database
from config import settings
from garment_processing import prepare_garment_inputs
from human_parsing import compute_clothing_mask, run_human_parsing
from image_storage import cleanup_temp_files, save_pil_result
from logo_reprojector import apply_tryon_logo_preservation
from model_loader import model_registry
from pose_detection import run_densepose_image, run_openpose_keypoints
from preprocessing import preprocess_person_image, stitch_generated_result


_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="idm-vton-worker")


def submit_tryon_job(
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
    denoise_steps: int,
    seed: int,
    randomize_seed: bool,
    auto_mask: bool,
    auto_crop: bool,
    allow_untucked: bool = True,
    logo_spec: dict | None = None,
) -> None:
    _EXECUTOR.submit(
        _run_tryon_pipeline_job,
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
        denoise_steps=denoise_steps,
        seed=seed,
        randomize_seed=randomize_seed,
        auto_mask=auto_mask,
        auto_crop=auto_crop,
        allow_untucked=allow_untucked,
        logo_spec=logo_spec,
    )


def _abort_if_cancelled(job_id: str) -> None:
    if database.is_job_cancelled(job_id):
        raise InterruptedError("Job cancelled by user.")


def _run_tryon_pipeline_job(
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
    denoise_steps: int,
    seed: int,
    randomize_seed: bool,
    auto_mask: bool,
    auto_crop: bool,
    allow_untucked: bool = True,
    logo_spec: dict | None = None,
) -> None:
    try:
        if (not model_registry.loaded or model_registry.pipe is None) and not model_registry.unloaded_for_fashn:
            raise RuntimeError(
                model_registry.load_error or "IDM-VTON pipeline is not loaded on this server."
            )

        import torch
        from torchvision import transforms
        from util.pipeline import torch_gc

        with model_registry.gpu_lock:
            _abort_if_cancelled(job_id)
            if not model_registry.loaded and model_registry.unloaded_for_fashn:
                database.update_job(
                    job_id,
                    status="running",
                    stage_label="Reloading IDM-VTON checkpoints onto GPU after FASHN/video run...",
                    progress_pct=8,
                )
            else:
                database.update_job(
                    job_id,
                    status="running",
                    stage_label="Preprocessing person & garment images (768x1024)...",
                    progress_pct=12,
                )
            model_registry.prepare_for_inference()
            if not model_registry.loaded or model_registry.pipe is None:
                raise RuntimeError(
                    model_registry.load_error or "IDM-VTON pipeline failed to reload on this server."
                )
            database.update_job(
                job_id,
                status="running",
                stage_label="Preprocessing person & garment images (768x1024)...",
                progress_pct=14,
            )
            human_img, stitch_meta = preprocess_person_image(person_pil, auto_crop=auto_crop)
            garment_inputs = prepare_garment_inputs(garment_pil, category, garment_description)

            _abort_if_cancelled(job_id)
            database.update_job(
                job_id,
                stage_label="Running OpenPose skeleton detection (384x512)...",
                progress_pct=26,
            )
            keypoints = run_openpose_keypoints(model_registry.openpose_model, human_img)

            _abort_if_cancelled(job_id)
            database.update_job(
                job_id,
                stage_label="Running SCHP human parsing & clothing mask...",
                progress_pct=42,
            )
            model_parse, _ = run_human_parsing(model_registry.parsing_model, human_img)
            mask, mask_gray = compute_clothing_mask(
                category=garment_inputs.category,
                model_parse=model_parse,
                keypoints=keypoints,
                human_img=human_img,
                auto_mask=auto_mask,
                garment_description=garment_description,
                allow_untucked=allow_untucked,
            )

            _abort_if_cancelled(job_id)
            database.update_job(
                job_id,
                stage_label="Running DensePose body surface mapping...",
                progress_pct=56,
            )
            pose_img = run_densepose_image(model_registry.densepose_bundle, human_img)

            _abort_if_cancelled(job_id)
            database.update_job(
                job_id,
                stage_label="Encoding garment features & text embeddings...",
                progress_pct=68,
            )
            pipe = model_registry.pipe
            device = model_registry.device
            dtype = model_registry.dtype

            if pipe.text_encoder is not None:
                pipe.text_encoder.to(device)
            if pipe.text_encoder_2 is not None:
                pipe.text_encoder_2.to(device)

            tensor_transform = transforms.Compose(
                [
                    transforms.ToTensor(),
                    transforms.Normalize([0.5], [0.5]),
                ]
            )

            def on_step_end(_pipe, step_idx, _timestep, kwargs):
                if database.is_job_cancelled(job_id):
                    _pipe._interrupt = True
                pct = 70 + int(((step_idx + 1) / max(1, denoise_steps)) * 24)
                database.update_job(
                    job_id,
                    stage_label=f"IDM-VTON diffusion denoising step {step_idx + 1}/{denoise_steps}...",
                    progress_pct=min(94, pct),
                )
                return kwargs

            pipe._interrupt = False
            with torch.no_grad():
                autocast_ctx = (
                    torch.cuda.amp.autocast(dtype=dtype)
                    if device.type == "cuda"
                    else torch.no_grad()
                )
                with autocast_ctx:
                    with torch.inference_mode():
                        (
                            prompt_embeds,
                            negative_prompt_embeds,
                            pooled_prompt_embeds,
                            negative_pooled_prompt_embeds,
                        ) = pipe.encode_prompt(
                            garment_inputs.model_prompt,
                            num_images_per_prompt=1,
                            do_classifier_free_guidance=True,
                            negative_prompt=garment_inputs.negative_prompt,
                        )

                        (
                            prompt_embeds_c,
                            _,
                            _,
                            _,
                        ) = pipe.encode_prompt(
                            [garment_inputs.cloth_prompt],
                            num_images_per_prompt=1,
                            do_classifier_free_guidance=False,
                            negative_prompt=[garment_inputs.negative_prompt],
                        )

                        if (settings.low_vram or settings.load_mode == "4bit") and device.type == "cuda":
                            if pipe.text_encoder is not None:
                                pipe.text_encoder.to("cpu")
                            if pipe.text_encoder_2 is not None:
                                pipe.text_encoder_2.to("cpu")
                            torch.cuda.empty_cache()

                        database.update_job(
                            job_id,
                            stage_label=f"Starting IDM-VTON dual-UNet diffusion (0/{denoise_steps})...",
                            progress_pct=70,
                        )
                        pose_img_tensor = tensor_transform(pose_img).unsqueeze(0).to(device, dtype)
                        garm_tensor = tensor_transform(garment_inputs.garment_image).unsqueeze(0).to(device, dtype)

                        actual_seed = seed
                        if randomize_seed or seed == -1:
                            actual_seed = int(torch.randint(0, 2**32, size=(1,)).item())
                        generator = torch.Generator(device).manual_seed(actual_seed)

                        images = pipe(
                            prompt_embeds=prompt_embeds.to(device, dtype),
                            negative_prompt_embeds=negative_prompt_embeds.to(device, dtype),
                            pooled_prompt_embeds=pooled_prompt_embeds.to(device, dtype),
                            negative_pooled_prompt_embeds=negative_pooled_prompt_embeds.to(device, dtype),
                            num_inference_steps=denoise_steps,
                            generator=generator,
                            strength=1.0,
                            pose_img=pose_img_tensor,
                            text_embeds_cloth=prompt_embeds_c.to(device, dtype),
                            cloth=garm_tensor,
                            mask_image=mask,
                            image=human_img,
                            height=settings.target_height,
                            width=settings.target_width,
                            ip_adapter_image=garment_inputs.garment_image,
                            guidance_scale=2.0,
                            dtype=dtype,
                            device=device,
                            callback_on_step_end=on_step_end,
                        )[0]

            _abort_if_cancelled(job_id)
            gen_img = apply_tryon_logo_preservation(
                generated_pil=images[0],
                garment_pil=garment_pil,
                category=garment_inputs.category,
                logo_spec=logo_spec,
                keypoints=keypoints,
                parse_fn=lambda img: (run_human_parsing(model_registry.parsing_model, img)[0], "schp"),
                progress_cb=lambda: database.update_job(
                    job_id,
                    stage_label="Preserving crisp original logo onto worn garment...",
                    progress_pct=95,
                ),
            )

            _abort_if_cancelled(job_id)
            database.update_job(
                job_id,
                stage_label="Stitching & saving generated try-on image...",
                progress_pct=96,
            )
            final_img = stitch_generated_result(gen_img, stitch_meta)
            result_id = uuid.uuid4().hex
            result_file = save_pil_result(final_img, "results", f"tryon_{result_id}")
            mask_file = save_pil_result(mask_gray, "masks", f"mask_{result_id}")

            database.save_tryon_result(
                result_id=result_id,
                user_id=user_id,
                person_image_id=person_image_id,
                garment_id=garment_id,
                person_file=person_file,
                garment_file=garment_file,
                result_file=result_file,
                mask_file=mask_file,
                category=garment_inputs.category,
                garment_description=garment_inputs.description,
                denoise_steps=denoise_steps,
                seed=actual_seed,
                engine=settings.model_id,
            )
            database.update_job(
                job_id,
                status="completed",
                stage_label="Try-on generation complete",
                progress_pct=100,
                result_id=result_id,
            )
            torch_gc()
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
            stage_label="Generation failed",
            error=str(exc),
            error_details=[
                "Verify NVIDIA CUDA GPU availability and downloaded yisol/IDM-VTON + ckpt/ weights."
            ],
        )
    finally:
        cleanup_temp_files(job_id)
