"""Async garment conversion service orchestrating isolated SDXL + ControlNet + IP-Adapter synthesis."""

from __future__ import annotations

from collections import deque
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import sys
import uuid
from PIL import Image

import database
from config import BACKEND_DIR, settings
from garment_redesign_worker import run_inprocess_redesign
from garment_templates import GARMENT_TO_TRYON_CATEGORY, validate_redesign_garment_type
from image_storage import save_pil_result
from model_loader import model_registry

_REDESIGN_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="garment-redesign-worker")


def submit_garment_redesign_job(
    *,
    job_id: str,
    user_id: str,
    source_pil: Image.Image,
    garment_type: str,
    style_note: str = "",
    steps: int = 28,
    seed: int = 42,
) -> None:
    _REDESIGN_EXECUTOR.submit(
        _run_redesign_job,
        job_id=job_id,
        user_id=user_id,
        source_pil=source_pil,
        garment_type=garment_type,
        style_note=style_note,
        steps=steps,
        seed=seed,
    )


def _run_redesign_job(
    *,
    job_id: str,
    user_id: str,
    source_pil: Image.Image,
    garment_type: str,
    style_note: str,
    steps: int,
    seed: int,
) -> None:
    tmp_dir = settings.tmp_dir / job_id
    try:
        valid_type = validate_redesign_garment_type(garment_type)
        report = model_registry.refresh_hardware_status()
        if not report.get("redesign_ready"):
            reasons = report["hardware"]["blocking_reasons"] + [
                "Garment redesign requires NVIDIA CUDA GPU, yisol/IDM-VTON encoders, SDXL base UNet (fp16), controlnet-canny-sdxl-1.0-small, and ip-adapter-plus_sdxl_vit-h.safetensors."
            ]
            raise RuntimeError(" ".join(reasons))

        with model_registry.gpu_lock:
            if database.is_job_cancelled(job_id):
                raise InterruptedError("Garment redesign cancelled by user.")

            database.update_job(
                job_id,
                status="running",
                stage_label="Preparing GPU & shared encoders for Cloth Redesign...",
                progress_pct=8,
            )
            keep_idm = model_registry.prepare_redesign_environment()
            out_img: Image.Image | None = None

            if keep_idm:
                def _on_progress(pct: int, stage: str) -> None:
                    if database.is_job_cancelled(job_id):
                        raise InterruptedError("Garment redesign cancelled by user.")
                    database.update_job(job_id, stage_label=stage, progress_pct=pct)

                try:
                    out_img = run_inprocess_redesign(
                        shared_pipe=model_registry.pipe,
                        sdxl_unet_dir=str(settings.local_sdxl_unet_dir),
                        controlnet_dir=str(settings.local_controlnet_canny_dir),
                        ip_adapter_dir=str(settings.local_ip_adapter_dir),
                        source_pil=source_pil,
                        garment_type=valid_type,
                        style_note=(style_note or "").strip(),
                        steps=steps,
                        seed=seed,
                        progress_cb=_on_progress,
                    )
                except InterruptedError:
                    raise
                except Exception as fast_exc:
                    err_low = str(fast_exc).lower()
                    if (
                        "out of memory" in err_low
                        or "same device" in err_low
                        or "cuda" in err_low
                    ):
                        database.update_job(
                            job_id,
                            stage_label="Switching Cloth Redesign to isolated GPU worker...",
                            progress_pct=10,
                        )
                        model_registry.release_gpu_for_video_worker()
                    else:
                        raise

            if out_img is None:
                tmp_dir.mkdir(parents=True, exist_ok=True)
                src_path = tmp_dir / "source.png"
                out_path = tmp_dir / "redesigned.png"
                source_pil.convert("RGB").save(src_path, format="PNG")

                worker_script = BACKEND_DIR / "garment_redesign_worker.py"
                env = os.environ.copy()
                env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
                env.setdefault("TOKENIZERS_PARALLELISM", "false")

                cmd = [
                    sys.executable,
                    "-u",
                    str(worker_script),
                    "--idm-dir",
                    str(settings.local_idm_vton_dir),
                    "--vae-dir",
                    str(settings.local_vae_dir),
                    "--sdxl-unet-dir",
                    str(settings.local_sdxl_unet_dir),
                    "--controlnet-dir",
                    str(settings.local_controlnet_canny_dir),
                    "--ip-adapter-dir",
                    str(settings.local_ip_adapter_dir),
                    "--source-image",
                    str(src_path),
                    "--garment-type",
                    valid_type,
                    "--style-note",
                    (style_note or "").strip(),
                    "--out-png",
                    str(out_path),
                    "--steps",
                    str(max(18, min(50, int(steps)))),
                    "--seed",
                    str(int(seed)),
                ]

                database.update_job(
                    job_id,
                    stage_label=f"Starting AI cloth redesign -> {valid_type}...",
                    progress_pct=12,
                )
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(BACKEND_DIR),
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )
                tail_logs: deque[str] = deque(maxlen=40)
                assert proc.stdout is not None
                for raw_line in proc.stdout:
                    line = raw_line.strip()
                    if not line:
                        continue
                    if database.is_job_cancelled(job_id):
                        proc.terminate()
                        proc.wait(timeout=10)
                        raise InterruptedError("Garment redesign cancelled by user.")
                    if line.startswith("{"):
                        try:
                            evt = json.loads(line)
                            if "progress" in evt and "stage" in evt:
                                database.update_job(
                                    job_id,
                                    stage_label=str(evt["stage"]),
                                    progress_pct=int(evt["progress"]),
                                )
                                continue
                        except Exception:
                            pass
                    tail_logs.append(line)

                rc = proc.wait()
                if rc != 0:
                    err_lines = [ln for ln in tail_logs if "GARMENT_REDESIGN_ERROR:" in ln]
                    clean_lines = [
                        ln for ln in tail_logs
                        if "FutureWarning:" not in ln and "_register_pytree_node" not in ln and "torch.utils._pytree" not in ln
                    ]
                    tail = "\n".join(err_lines or clean_lines[-15:] or list(tail_logs)) or f"Worker exited with status {rc}."
                    raise RuntimeError(f"Garment redesign worker failed (exit {rc}): {tail}")
                if not out_path.is_file():
                    raise RuntimeError("Garment redesign worker finished without producing output PNG.")

                out_img = Image.open(out_path).convert("RGB")
            out_stem = f"redesign_{valid_type}_{uuid.uuid4().hex}"
            saved_name = save_pil_result(out_img, "uploads", out_stem)
            out_url = f"/api/v1/files/uploads/{saved_name}"
            _ = GARMENT_TO_TRYON_CATEGORY[valid_type]
            _ = user_id

            database.update_job(
                job_id,
                status="completed",
                stage_label=f"Converted garment into {valid_type}",
                progress_pct=100,
                output_image_url=out_url,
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
            stage_label="Garment conversion failed",
            error=str(exc),
            error_details=[
                "Requires NVIDIA CUDA GPU and SDXL Redesign checkpoints (docker/download_checkpoints.sh with DOWNLOAD_REDESIGN=1)."
            ],
        )
    finally:
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)
