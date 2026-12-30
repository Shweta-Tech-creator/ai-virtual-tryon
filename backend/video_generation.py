from collections import deque
from concurrent.futures import ThreadPoolExecutor
import json
import os
import shutil
import subprocess
import sys
import uuid

import database
from config import BACKEND_DIR, settings
from image_storage import resolve_stored_file
from model_loader import model_registry

_VIDEO_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wan22-video-worker")


def _resolve_wan_model_source() -> str:
    legacy_dir = settings.local_wan_video_dir.parent / "Wan2.2-TI2V-5B"
    for candidate in (settings.local_wan_video_dir, legacy_dir):
        if (candidate / "model_index.json").is_file() and (
            candidate / "vae" / "diffusion_pytorch_model.safetensors"
        ).is_file():
            return str(candidate)
    return settings.video_model_id


def _resolve_wan_python() -> str:
    if settings.wan_python_bin.is_file():
        return str(settings.wan_python_bin)
    return sys.executable


def submit_video_job(
    *,
    job_id: str,
    result_id: str,
    user_id: str,
    result_file: str,
    prompt: str,
    num_frames: int,
    fps: int,
    seed: int,
) -> None:
    _VIDEO_EXECUTOR.submit(
        _run_video_job,
        job_id=job_id,
        result_id=result_id,
        user_id=user_id,
        image_kind="results",
        image_file=result_file,
        prompt=prompt,
        num_frames=num_frames,
        fps=fps,
        seed=seed,
    )


def submit_video_from_image_job(
    *,
    job_id: str,
    user_id: str,
    upload_file: str,
    prompt: str,
    num_frames: int,
    fps: int,
    seed: int,
) -> None:
    _VIDEO_EXECUTOR.submit(
        _run_video_job,
        job_id=job_id,
        result_id=None,
        user_id=user_id,
        image_kind="uploads",
        image_file=upload_file,
        prompt=prompt,
        num_frames=num_frames,
        fps=fps,
        seed=seed,
    )


def _run_video_job(
    *,
    job_id: str,
    result_id: str | None,
    user_id: str,
    image_kind: str,
    image_file: str,
    prompt: str,
    num_frames: int,
    fps: int,
    seed: int,
) -> None:
    raw_mp4 = None
    try:
        report = model_registry.refresh_hardware_status()
        if not report["video_ready"]:
            reasons = report["hardware"]["blocking_reasons"] + [
                "Wan 2.2 requires NVIDIA CUDA (12–24+ GB VRAM), Wan2.2-TI2V-5B-Diffusers checkpoints, Wan diffusers runtime, and ffmpeg."
            ]
            raise RuntimeError(" ".join(reasons))

        with model_registry.gpu_lock:
            if database.is_job_cancelled(job_id):
                raise InterruptedError("Video generation cancelled by user.")

            database.update_job(
                job_id,
                status="running",
                stage_label="Freeing GPU VRAM for Wan 2.2 Image-to-Video worker...",
                progress_pct=8,
            )
            model_registry.release_gpu_for_video_worker()

            image_path = resolve_stored_file(image_kind, image_file)
            settings.tmp_dir.mkdir(parents=True, exist_ok=True)
            settings.videos_dir.mkdir(parents=True, exist_ok=True)
            video_id = uuid.uuid4().hex
            raw_mp4 = settings.tmp_dir / f"raw_{video_id}.mp4"
            final_name = f"fashion_{video_id}.mp4"
            final_mp4 = settings.videos_dir / final_name

            python_bin = _resolve_wan_python()
            model_source = _resolve_wan_model_source()
            worker_script = BACKEND_DIR / "wan_video_worker.py"

            env = os.environ.copy()
            env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
            env.setdefault("TOKENIZERS_PARALLELISM", "false")

            cmd = [
                python_bin,
                "-u",
                str(worker_script),
                "--model-source",
                model_source,
                "--image",
                str(image_path),
                "--prompt",
                prompt,
                "--out-mp4",
                str(raw_mp4),
                "--num-frames",
                str(num_frames),
                "--fps",
                str(fps),
                "--steps",
                str(settings.wan_steps),
                "--seed",
                str(seed),
            ]

            database.update_job(
                job_id,
                stage_label="Starting isolated Wan 2.2 TI2V-5B 4-bit pipeline...",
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
                    raise InterruptedError("Video generation cancelled by user.")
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

            ret = proc.wait()
            if ret != 0 or not raw_mp4.is_file():
                err_tail = "\n".join(tail_logs)[-1200:]
                raise RuntimeError(f"Wan 2.2 worker failed (exit {ret}): {err_tail}")

            database.update_job(
                job_id,
                stage_label="Encoding browser-ready MP4 (H.264 + faststart)...",
                progress_pct=96,
            )
            ffmpeg_bin = shutil.which("ffmpeg")
            if ffmpeg_bin:
                subprocess.run(
                    [
                        ffmpeg_bin,
                        "-y",
                        "-i",
                        str(raw_mp4),
                        "-c:v",
                        "libx264",
                        "-pix_fmt",
                        "yuv420p",
                        "-movflags",
                        "+faststart",
                        str(final_mp4),
                    ],
                    check=True,
                    capture_output=True,
                )
                raw_mp4.unlink(missing_ok=True)
            else:
                shutil.move(str(raw_mp4), str(final_mp4))

            if result_id:
                database.record_generated_video(
                    video_id=video_id,
                    result_id=result_id,
                    user_id=user_id,
                    prompt=prompt,
                    video_file=final_name,
                    fps=fps,
                    num_frames=num_frames,
                )
            database.update_job(
                job_id,
                status="completed",
                stage_label="Fashion video ready",
                progress_pct=100,
                result_id=result_id,
                video_file=final_name,
            )
    except InterruptedError as exc:
        database.update_job(
            job_id,
            status="cancelled",
            stage_label="Cancelled by user",
            error=str(exc),
        )
    except Exception as exc:
        database.update_job(
            job_id,
            status="failed",
            stage_label="Video generation failed",
            error=str(exc),
            error_details=[
                "Ensure Wan-AI/Wan2.2-TI2V-5B-Diffusers checkpoints, isolated Wan diffusers runtime (/tmp/wan_venv), NVIDIA CUDA GPU, and ffmpeg are available."
            ],
        )
    finally:
        if raw_mp4 is not None and raw_mp4.exists():
            raw_mp4.unlink(missing_ok=True)
