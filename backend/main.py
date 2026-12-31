import os
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

from contextlib import asynccontextmanager
import uuid
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import database
from config import settings
from fashn_vton_service import submit_fashn_tryon_job
from garment_processing import resolve_engine, resolve_segmentation_free, validate_category, validate_garment_photo_type
from garment_redesign_service import submit_garment_redesign_job
from garment_templates import GARMENT_TO_TRYON_CATEGORY, validate_redesign_garment_type
from idm_vton_service import submit_tryon_job
from image_storage import (
    cleanup_result_files,
    decode_rgba_upload,
    ensure_storage_dirs,
    resolve_stored_file,
    save_pil_result,
    validate_and_store_upload,
)
from logo_compositor import composite_logo_on_garment, validate_logo_blend_mode
from logo_reprojector import validate_preserve_logo_mode
from model_loader import model_registry
from video_generation import submit_video_from_image_job, submit_video_job


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_storage_dirs()
    database.init_db()
    model_registry.startup()
    yield


app = FastAPI(
    title="IDM-VTON Virtual Try-On & Wan 2.2 Fashion Video API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SaveResultRequest(BaseModel):
    saved: bool = True


class GenerateVideoRequest(BaseModel):
    result_id: str
    prompt: str = Field(default="Walk like a fashion runway model.", min_length=3, max_length=500)
    num_frames: int = Field(default=49, ge=16, le=121)
    fps: int = Field(default=16, ge=8, le=30)
    seed: int = Field(default=42)


@app.get("/health")
def get_health():
    report = model_registry.refresh_hardware_status()
    idm_available = bool(report["inference_ready"] and (model_registry.loaded or model_registry.unloaded_for_fashn))
    return {
        "status": "ok" if idm_available else "degraded",
        "inference_ready": idm_available,
        "fashn_ready": bool(report.get("fashn_ready")),
        "fashn_loaded": model_registry.fashn_loaded,
        "video_ready": bool(report["video_ready"]),
        "redesign_ready": bool(report.get("redesign_ready")),
        "model_loaded": model_registry.loaded,
        "load_error": model_registry.load_error,
        "model_id": settings.model_id,
        "fashn_model_id": settings.fashn_model_id,
        "vae_model_id": settings.vae_model_id,
        "video_model_id": settings.video_model_id,
        "redesign_model_id": settings.redesign_model_id,
        "hardware": report["hardware"],
        "checkpoints": report["checkpoints"],
        "license": (
            "IDM-VTON: CC BY-NC-SA 4.0 (Non-Commercial); "
            "FASHN VTON v1.5 & DWPose: Apache 2.0 (fashn-human-parser: NVIDIA SegFormer Non-Commercial); "
            "Wan 2.2: Apache 2.0"
        ),
    }


@app.post("/api/v1/try-on", status_code=202)
async def create_try_on_job(
    person_image: UploadFile = File(...),
    garment_image: UploadFile = File(...),
    category: str = Form("upper_body"),
    garment_description: str = Form(""),
    engine: str = Form("auto"),
    garment_photo_type: str = Form("auto"),
    segmentation_free: str = Form("auto"),
    denoise_steps: int = Form(30),
    seed: int = Form(42),
    randomize_seed: bool = Form(False),
    auto_mask: bool = Form(True),
    auto_crop: bool = Form(True),
    allow_untucked: bool = Form(True),
    logo_image: UploadFile | None = File(None),
    preserve_logo: str = Form("auto"),
    logo_x_norm: float = Form(0.5),
    logo_y_norm: float = Form(0.36),
    logo_scale_norm: float = Form(0.28),
    logo_rotation_deg: float = Form(0.0),
    logo_opacity: float = Form(0.96),
    logo_remove_white_bg: bool = Form(True),
    logo_blend_mode: str = Form("fabric_blend"),
    user_id: str = Form("local_atelier_user"),
):
    try:
        valid_cat = validate_category(category)
        selected_engine = resolve_engine(valid_cat, engine)
        valid_photo_type = validate_garment_photo_type(garment_photo_type)
        resolve_segmentation_free(valid_cat, segmentation_free)
        valid_preserve_logo = validate_preserve_logo_mode(preserve_logo)
        valid_logo_blend = validate_logo_blend_mode(logo_blend_mode)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if denoise_steps < 20 or denoise_steps > 120:
        raise HTTPException(status_code=422, detail="denoise_steps must be between 20 and 120.")

    person_raw = await person_image.read()
    garment_raw = await garment_image.read()
    logo_raw = await logo_image.read() if logo_image is not None else b""
    try:
        person_id, person_file, pw, ph, p_sha, person_pil = validate_and_store_upload(person_raw, "person")
        garment_img_id, garment_file, gw, gh, g_sha, garment_pil = validate_and_store_upload(garment_raw, "garment")
        logo_pil = decode_rgba_upload(logo_raw, "logo") if logo_raw else None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    logo_spec = {
        "logo_pil": logo_pil,
        "preserve_logo": valid_preserve_logo,
        "x_norm": logo_x_norm,
        "y_norm": logo_y_norm,
        "scale_norm": logo_scale_norm,
        "rotation_deg": logo_rotation_deg,
        "opacity": logo_opacity,
        "remove_white_bg": logo_remove_white_bg,
        "blend_mode": valid_logo_blend,
    }

    database.ensure_user(user_id)
    database.record_uploaded_image(
        person_id, user_id, "person", person_image.filename or person_file, person_file, pw, ph, p_sha
    )
    database.record_uploaded_image(
        garment_img_id, user_id, "garment", garment_image.filename or garment_file, garment_file, gw, gh, g_sha
    )
    garment_id = uuid.uuid4().hex
    database.record_garment(garment_id, user_id, garment_img_id, valid_cat, garment_description.strip())

    report = model_registry.refresh_hardware_status()
    if selected_engine == "fashn_vton_1_5":
        if not report.get("fashn_ready"):
            missing = []
            if not report["checkpoints"].get("fashn_vton_weights"):
                missing.append("Missing FASHN VTON v1.5 weights (fashn-ai/fashn-vton-1.5 + DWPose). Run docker/download_checkpoints.sh on the GPU host.")
            raise HTTPException(
                status_code=503,
                detail={
                    "message": "FASHN VTON v1.5 inference cannot run on this host until CUDA GPU & FASHN v1.5 weights are ready.",
                    "blocking_reasons": report["hardware"]["blocking_reasons"] + missing,
                    "load_error": model_registry.fashn_load_error,
                },
            )
        job_id = uuid.uuid4().hex
        job = database.create_job(
            job_id,
            "try_on",
            "Queued for FASHN VTON v1.5 try-on...",
            engine=settings.fashn_model_id,
        )
        submit_fashn_tryon_job(
            job_id=job_id,
            user_id=user_id,
            person_image_id=person_id,
            garment_image_id=garment_img_id,
            garment_id=garment_id,
            person_file=person_file,
            garment_file=garment_file,
            person_pil=person_pil,
            garment_pil=garment_pil,
            category=valid_cat,
            garment_description=garment_description,
            garment_photo_type=valid_photo_type,
            segmentation_free=segmentation_free,
            denoise_steps=denoise_steps,
            seed=seed,
            randomize_seed=randomize_seed,
            logo_spec=logo_spec,
        )
        return job

    if not report["inference_ready"] or not (model_registry.loaded or model_registry.unloaded_for_fashn):
        raise HTTPException(
            status_code=503,
            detail={
                "message": "IDM-VTON inference cannot run on this host until hardware & checkpoint requirements are satisfied.",
                "blocking_reasons": report["hardware"]["blocking_reasons"]
                + ([model_registry.load_error] if model_registry.load_error else []),
                "load_error": model_registry.load_error,
            },
        )

    job_id = uuid.uuid4().hex
    job = database.create_job(
        job_id,
        "try_on",
        "Queued for IDM-VTON virtual try-on...",
        engine=settings.model_id,
    )
    submit_tryon_job(
        job_id=job_id,
        user_id=user_id,
        person_image_id=person_id,
        garment_image_id=garment_img_id,
        garment_id=garment_id,
        person_file=person_file,
        garment_file=garment_file,
        person_pil=person_pil,
        garment_pil=garment_pil,
        category=valid_cat,
        garment_description=garment_description,
        denoise_steps=denoise_steps,
        seed=seed,
        randomize_seed=randomize_seed,
        auto_mask=auto_mask,
        auto_crop=auto_crop,
        allow_untucked=allow_untucked,
        logo_spec=logo_spec,
    )
    return job


@app.get("/api/v1/jobs/{job_id}")
def get_job_status(job_id: str):
    job = database.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return job


@app.post("/api/v1/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    job = database.request_job_cancel(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")
    return job


@app.get("/api/v1/results/{result_id}")
def get_result(result_id: str, raw: bool = Query(default=False)):
    record = database.get_result(result_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Result '{result_id}' not found.")
    if raw:
        raw_row = database.get_result_raw_row(result_id)
        if not raw_row:
            raise HTTPException(status_code=404, detail="Result file missing.")
        file_path = resolve_stored_file("results", raw_row["result_file"])
        if not file_path.is_file():
            raise HTTPException(status_code=404, detail="Stored result image not found.")
        return FileResponse(str(file_path), media_type="image/png")
    return record


@app.post("/api/v1/results/{result_id}/save")
def save_result_toggle(result_id: str, payload: SaveResultRequest):
    updated = database.set_result_saved(result_id, payload.saved)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Result '{result_id}' not found.")
    return updated


@app.delete("/api/v1/results/{result_id}")
def delete_result(result_id: str):
    deleted = database.delete_result(result_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail=f"Result '{result_id}' not found.")
    cleanup_result_files(deleted)
    return {"deleted": True, "result_id": result_id}


@app.get("/api/v1/gallery")
def list_gallery(saved_only: bool = Query(default=False)):
    return {"items": database.list_gallery(saved_only=saved_only)}


@app.post("/api/v1/video/generate", status_code=202)
def generate_fashion_video(payload: GenerateVideoRequest):
    row = database.get_result_raw_row(payload.result_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Result '{payload.result_id}' not found.")

    report = model_registry.refresh_hardware_status()
    if not report["video_ready"]:
        raise HTTPException(
            status_code=503,
            detail={
                "message": "Wan 2.2 fashion video generation is unavailable on this host.",
                "blocking_reasons": report["hardware"]["blocking_reasons"]
                + [
                    "Optional Wan 2.2 video module requires NVIDIA CUDA GPU (12–24+ GB VRAM), Wan2.2-TI2V-5B-Diffusers checkpoints, Wan diffusers runtime (/tmp/wan_venv), and ffmpeg."
                ],
            },
        )

    job_id = uuid.uuid4().hex
    job = database.create_job(
        job_id,
        "video",
        "Queued for Wan 2.2 fashion video generation...",
        engine=settings.video_model_id,
    )
    submit_video_job(
        job_id=job_id,
        result_id=payload.result_id,
        user_id=row["user_id"],
        result_file=row["result_file"],
        prompt=payload.prompt.strip(),
        num_frames=payload.num_frames,
        fps=payload.fps,
        seed=payload.seed,
    )
    return job


@app.post("/api/v1/garment/redesign", status_code=202)
async def redesign_garment_endpoint(
    garment_image: UploadFile = File(...),
    garment_type: str = Form("hoodie"),
    style_note: str = Form(""),
    steps: int = Form(28),
    seed: int = Form(42),
    user_id: str = Form("local_atelier_user"),
):
    try:
        valid_type = validate_redesign_garment_type(garment_type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if steps < 18 or steps > 50:
        raise HTTPException(status_code=422, detail="steps must be between 18 and 50.")

    raw_bytes = await garment_image.read()
    try:
        img_id, file_name, w, h, sha, source_pil = validate_and_store_upload(raw_bytes, "redesign_src")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    report = model_registry.refresh_hardware_status()
    if not report.get("redesign_ready"):
        missing = []
        if not report["checkpoints"].get("redesign_weights"):
            missing.append(
                "Missing SDXL Redesign checkpoints (SDXL UNet fp16, controlnet-canny-sdxl-1.0-small, ip-adapter-plus_sdxl_vit-h.safetensors). Run docker/download_checkpoints.sh."
            )
        raise HTTPException(
            status_code=503,
            detail={
                "message": "AI garment conversion requires NVIDIA CUDA GPU and SDXL Redesign weights.",
                "blocking_reasons": report["hardware"]["blocking_reasons"] + missing,
            },
        )

    database.ensure_user(user_id)
    database.record_uploaded_image(
        img_id, user_id, "redesign_src", garment_image.filename or file_name, file_name, w, h, sha
    )
    job_id = uuid.uuid4().hex
    job = database.create_job(
        job_id,
        "redesign",
        f"Queued AI garment redesign -> {valid_type}...",
        engine=settings.redesign_model_id,
    )
    submit_garment_redesign_job(
        job_id=job_id,
        user_id=user_id,
        source_pil=source_pil,
        garment_type=valid_type,
        style_note=style_note,
        steps=steps,
        seed=seed,
    )
    job["tryon_category"] = GARMENT_TO_TRYON_CATEGORY[valid_type]
    return job


@app.post("/api/v1/garment/compose-logo")
async def compose_logo_endpoint(
    garment_image: UploadFile = File(...),
    logo_image: UploadFile = File(...),
    x_norm: float = Form(0.5),
    y_norm: float = Form(0.36),
    scale_norm: float = Form(0.28),
    rotation_deg: float = Form(0.0),
    opacity: float = Form(0.96),
    remove_white_bg: bool = Form(True),
    blend_mode: str = Form("fabric_blend"),
    raw: bool = Query(default=False),
):
    try:
        valid_mode = validate_logo_blend_mode(blend_mode)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    g_bytes = await garment_image.read()
    l_bytes = await logo_image.read()
    try:
        _, _, _, _, _, garment_pil = validate_and_store_upload(g_bytes, "logo_base")
        logo_pil = decode_rgba_upload(l_bytes, "logo_art")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    composed = composite_logo_on_garment(
        garment_pil=garment_pil,
        logo_pil=logo_pil,
        x_norm=x_norm,
        y_norm=y_norm,
        scale_norm=scale_norm,
        rotation_deg=rotation_deg,
        opacity=opacity,
        remove_white_bg=remove_white_bg,
        blend_mode=valid_mode,
    )
    stem = f"custom_cloth_{uuid.uuid4().hex}"
    saved_name = save_pil_result(composed, "uploads", stem)
    if raw:
        return FileResponse(str(resolve_stored_file("uploads", saved_name)), media_type="image/png")
    return {
        "filename": saved_name,
        "image_url": f"/api/v1/files/uploads/{saved_name}",
        "width": composed.width,
        "height": composed.height,
        "blend_mode": valid_mode,
    }


@app.post("/api/v1/video/generate-from-image", status_code=202)
async def generate_fashion_video_from_image(
    image: UploadFile = File(...),
    prompt: str = Form("Slow 360 degree turntable spin showcase in studio light."),
    num_frames: int = Form(49),
    fps: int = Form(16),
    seed: int = Form(42),
    user_id: str = Form("local_atelier_user"),
):
    if num_frames < 16 or num_frames > 121:
        raise HTTPException(status_code=422, detail="num_frames must be between 16 and 121.")
    if fps < 8 or fps > 30:
        raise HTTPException(status_code=422, detail="fps must be between 8 and 30.")

    raw_bytes = await image.read()
    try:
        img_id, file_name, w, h, sha, _ = validate_and_store_upload(raw_bytes, "vid_src")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    report = model_registry.refresh_hardware_status()
    if not report["video_ready"]:
        raise HTTPException(
            status_code=503,
            detail={
                "message": "Wan 2.2 video generation is unavailable on this host.",
                "blocking_reasons": report["hardware"]["blocking_reasons"]
                + [
                    "Optional Wan 2.2 video module requires NVIDIA CUDA GPU, Wan2.2-TI2V-5B-Diffusers checkpoints, Wan diffusers runtime (/tmp/wan_venv), and ffmpeg."
                ],
            },
        )

    database.ensure_user(user_id)
    database.record_uploaded_image(img_id, user_id, "vid_src", image.filename or file_name, file_name, w, h, sha)
    job_id = uuid.uuid4().hex
    job = database.create_job(
        job_id,
        "video",
        "Queued for Wan 2.2 standalone garment/look video...",
        engine=settings.video_model_id,
    )
    submit_video_from_image_job(
        job_id=job_id,
        user_id=user_id,
        upload_file=file_name,
        prompt=(prompt or "Slow 360 degree turntable spin showcase in studio light.").strip(),
        num_frames=num_frames,
        fps=fps,
        seed=seed,
    )
    return job


@app.get("/api/v1/files/{kind}/{filename}")
def get_stored_file(kind: str, filename: str):
    try:
        file_path = resolve_stored_file(kind, filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(str(file_path))
