import hashlib
import io
import shutil
import uuid
from pathlib import Path
from PIL import Image, ImageOps

from config import settings


ALLOWED_KINDS = {
    "uploads": settings.uploads_dir,
    "results": settings.results_dir,
    "masks": settings.masks_dir,
    "videos": settings.videos_dir,
}


def ensure_storage_dirs() -> None:
    for directory in [
        settings.uploads_dir,
        settings.results_dir,
        settings.masks_dir,
        settings.videos_dir,
        settings.tmp_dir,
    ]:
        directory.mkdir(parents=True, exist_ok=True)


def validate_and_store_upload(raw_bytes: bytes, prefix: str) -> tuple[str, str, int, int, str, Image.Image]:
    if not raw_bytes:
        raise ValueError(f"Uploaded {prefix} file is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValueError(
            f"Uploaded {prefix} exceeds maximum allowed size ({settings.max_upload_bytes // (1024 * 1024)} MB)."
        )

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.verify()
        img = Image.open(io.BytesIO(raw_bytes))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception as exc:
        raise ValueError(f"Invalid or unsupported {prefix} image file: {exc}") from exc

    width, height = img.size
    if width < 64 or height < 64:
        raise ValueError(f"Uploaded {prefix} image is too small ({width}x{height}); minimum is 64x64.")

    ensure_storage_dirs()
    file_id = uuid.uuid4().hex
    filename = f"{prefix}_{file_id}.png"
    target_path = settings.uploads_dir / filename
    img.save(target_path, format="PNG")
    digest = hashlib.sha256(raw_bytes).hexdigest()
    return file_id, filename, width, height, digest, img


def decode_rgba_upload(raw_bytes: bytes, prefix: str = "logo") -> Image.Image:
    """Validate and decode an uploaded graphic/logo while preserving its RGBA alpha channel."""
    if not raw_bytes:
        raise ValueError(f"Uploaded {prefix} file is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValueError(
            f"Uploaded {prefix} exceeds maximum allowed size ({settings.max_upload_bytes // (1024 * 1024)} MB)."
        )
    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.verify()
        img = Image.open(io.BytesIO(raw_bytes))
        img = ImageOps.exif_transpose(img).convert("RGBA")
    except Exception as exc:
        raise ValueError(f"Invalid or unsupported {prefix} image file: {exc}") from exc

    width, height = img.size
    if width < 16 or height < 16:
        raise ValueError(f"Uploaded {prefix} image is too small ({width}x{height}); minimum is 16x16.")
    return img


def save_pil_result(image: Image.Image, folder_kind: str, stem: str) -> str:
    ensure_storage_dirs()
    target_dir = ALLOWED_KINDS[folder_kind]
    filename = f"{stem}.png"
    image.save(target_dir / filename, format="PNG")
    return filename


def resolve_stored_file(kind: str, filename: str) -> Path:
    if kind not in ALLOWED_KINDS:
        raise ValueError("Unsupported storage category.")
    safe_name = Path(filename).name
    if safe_name != filename or ".." in filename:
        raise ValueError("Invalid filename.")
    target = (ALLOWED_KINDS[kind] / safe_name).resolve()
    base = ALLOWED_KINDS[kind].resolve()
    if base not in target.parents:
        raise ValueError("Path traversal rejected.")
    return target


def cleanup_result_files(deleted_info: dict) -> None:
    candidates = [
        ("results", deleted_info.get("result_file")),
        ("masks", deleted_info.get("mask_file")),
    ]
    for vfile in deleted_info.get("video_files", []):
        candidates.append(("videos", vfile))

    for kind, fname in candidates:
        if not fname:
            continue
        try:
            path = resolve_stored_file(kind, fname)
            if path.exists():
                path.unlink()
        except Exception:
            pass


def cleanup_temp_files(job_id: str) -> None:
    job_tmp = settings.tmp_dir / job_id
    if job_tmp.exists():
        shutil.rmtree(job_tmp, ignore_errors=True)
