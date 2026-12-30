import importlib
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from config import CORE_DIR, FASHN_CORE_DIR, MODELS_DIR, settings


def _get_ram_gb() -> tuple[float, float]:
    try:
        import psutil  # type: ignore

        vm = psutil.virtual_memory()
        return round(vm.total / (1024 ** 3), 2), round(vm.available / (1024 ** 3), 2)
    except Exception:
        pass

    total_gb = 0.0
    avail_gb = 0.0
    try:
        if platform.system() == "Darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
            total_gb = round(int(out) / (1024 ** 3), 2)
        elif Path("/proc/meminfo").exists():
            info = Path("/proc/meminfo").read_text()
            for line in info.splitlines():
                if line.startswith("MemTotal:"):
                    total_gb = round(int(line.split()[1]) / (1024 ** 2), 2)
                elif line.startswith("MemAvailable:"):
                    avail_gb = round(int(line.split()[1]) / (1024 ** 2), 2)
    except Exception:
        pass
    return total_gb, avail_gb


def _check_module(name: str) -> tuple[bool, Any]:
    try:
        mod = importlib.import_module(name)
        return True, mod
    except Exception:
        return False, None


def _has_hf_snapshot(repo_id: str) -> bool:
    cache_dir = Path(
        os.environ.get("HF_HOME", str(Path.home() / ".cache" / "huggingface"))
    ) / "hub"
    folder = f"models--{repo_id.replace('/', '--')}"
    repo_cache = cache_dir / folder / "snapshots"
    if repo_cache.exists():
        return any(p.is_dir() and any(p.iterdir()) for p in repo_cache.iterdir())
    return False


def inspect_checkpoints() -> dict[str, bool]:
    idm_local = settings.local_idm_vton_dir.exists() and (settings.local_idm_vton_dir / "model_index.json").exists()
    idm_weights = idm_local or _has_hf_snapshot(settings.model_id)
    fashn_weights = (
        settings.fashn_weights_file.is_file()
        and settings.fashn_weights_file.stat().st_size > 100_000_000
        and settings.fashn_yolox_weights.is_file()
        and settings.fashn_dwpose_weights.is_file()
    )
    fashn_parser = (
        (settings.local_fashn_parser_dir / "model.safetensors").is_file()
        or _has_hf_snapshot(settings.fashn_parser_model_id)
    )
    wan_legacy_dir = settings.local_wan_video_dir.parent / "Wan2.2-TI2V-5B"
    wan_local = any(
        (d / "model_index.json").is_file() and (d / "vae" / "diffusion_pytorch_model.safetensors").is_file()
        for d in (settings.local_wan_video_dir, wan_legacy_dir)
    )
    wan_weights = wan_local or _has_hf_snapshot(settings.video_model_id)
    sdxl_unet_ok = (
        (settings.local_sdxl_unet_dir / "unet" / "diffusion_pytorch_model.fp16.safetensors").is_file()
        or (settings.local_sdxl_unet_dir / "diffusion_pytorch_model.fp16.safetensors").is_file()
    )
    cn_ok = (
        (settings.local_controlnet_canny_dir / "config.json").is_file()
        and (
            (settings.local_controlnet_canny_dir / "diffusion_pytorch_model.fp16.safetensors").is_file()
            or (settings.local_controlnet_canny_dir / "diffusion_pytorch_model.safetensors").is_file()
        )
    )
    ip_ok = (settings.local_ip_adapter_dir / "ip-adapter-plus_sdxl_vit-h.safetensors").is_file()
    redesign_weights = idm_local and sdxl_unet_ok and cn_ok and ip_ok
    return {
        "densepose": settings.densepose_weights.is_file() and settings.densepose_weights.stat().st_size > 10_000_000,
        "humanparsing_atr": settings.parsing_atr_weights.is_file() and settings.parsing_atr_weights.stat().st_size > 10_000_000,
        "humanparsing_lip": settings.parsing_lip_weights.is_file() and settings.parsing_lip_weights.stat().st_size > 10_000_000,
        "openpose": settings.openpose_weights.is_file() and settings.openpose_weights.stat().st_size > 10_000_000,
        "idm_vton_weights": idm_weights,
        "fashn_vton_weights": fashn_weights,
        "fashn_human_parser": fashn_parser,
        "wan22_weights": wan_weights,
        "redesign_weights": redesign_weights,
    }


def check_hardware_compatibility() -> dict[str, Any]:
    os_name = platform.system()
    arch = platform.machine()
    total_ram_gb, available_ram_gb = _get_ram_gb()
    disk_free_gb = round(shutil.disk_usage(str(MODELS_DIR.parent)).free / (1024 ** 3), 2)

    torch_installed, torch_mod = _check_module("torch")
    diffusers_ready, _ = _check_module("diffusers")
    transformers_ready, _ = _check_module("transformers")
    bitsandbytes_ready, _ = _check_module("bitsandbytes")

    # Detectron2 requires compiled _C matching current Python/PyTorch ABI
    detectron2_ready = False
    try:
        import detectron2  # type: ignore
        from detectron2 import _C  # type: ignore  # noqa: F401
        detectron2_ready = True
    except Exception:
        detectron2_ready = False

    cuda_available = False
    cuda_device_name = None
    cuda_vram_gb = None
    mps_available = False
    torch_version = None

    if torch_installed and torch_mod is not None:
        torch_version = getattr(torch_mod, "__version__", None)
        cuda_available = bool(torch_mod.cuda.is_available())
        if cuda_available:
            try:
                cuda_device_name = torch_mod.cuda.get_device_name(0)
                props = torch_mod.cuda.get_device_properties(0)
                cuda_vram_gb = round(props.total_memory / (1024 ** 3), 2)
            except Exception:
                pass
        mps_backend = getattr(torch_mod.backends, "mps", None)
        mps_available = bool(mps_backend is not None and mps_backend.is_available())

    ffmpeg_available = shutil.which("ffmpeg") is not None
    checkpoints = inspect_checkpoints()

    warnings: list[str] = []
    blocking_reasons: list[str] = []

    if not torch_installed:
        blocking_reasons.append("PyTorch (torch) is not installed in the active Python environment.")
    if not diffusers_ready or not transformers_ready:
        blocking_reasons.append("Hugging Face diffusers / transformers packages are not installed.")
    if not detectron2_ready:
        blocking_reasons.append(
            "Detectron2 compiled extension (_C) is unavailable for this OS/Python/PyTorch runtime (required by DensePose)."
        )

    if cuda_available:
        selected_device = "cuda"
        if cuda_vram_gb is not None and cuda_vram_gb < 8.0:
            blocking_reasons.append(
                f"NVIDIA GPU '{cuda_device_name}' has {cuda_vram_gb} GB VRAM; at least 8 GB CUDA VRAM (with 4-bit/CPU offload) or 16+ GB VRAM is required."
            )
        elif cuda_vram_gb is not None and cuda_vram_gb < 16.0:
            warnings.append(
                f"GPU has {cuda_vram_gb} GB VRAM; enable IDM_VTON_LOW_VRAM=true (and optionally IDM_VTON_LOAD_MODE=4bit) for 8–12 GB GPUs."
            )
    elif mps_available and settings.allow_experimental_mps:
        selected_device = "mps"
        warnings.append(
            "Apple MPS is experimental for IDM-VTON: bitsandbytes 4-bit/8-bit CUDA quantization is unsupported and Detectron2 DensePose frequently requires CPU fallback."
        )
        if total_ram_gb < 16.0:
            blocking_reasons.append(
                f"System has {total_ram_gb} GB unified memory. IDM-VTON SDXL dual-UNet + preprocessors exceed 8 GB unified RAM."
            )
    else:
        selected_device = "unavailable"
        if os_name == "Darwin":
            blocking_reasons.append(
                f"Running on macOS ({arch}) with {total_ram_gb} GB unified RAM and no NVIDIA CUDA GPU. Local IDM-VTON execution is impractical; deploy the backend to a self-hosted NVIDIA GPU server via docker/docker-compose.yml."
            )
        else:
            blocking_reasons.append(
                "No NVIDIA CUDA GPU detected. CPU-only SDXL dual-UNet inference is unsupported for interactive production use."
            )

    if settings.load_mode in ("4bit", "8bit") and not bitsandbytes_ready:
        blocking_reasons.append("Quantization requested (IDM_VTON_LOAD_MODE), but bitsandbytes is not installed.")
    if settings.load_mode in ("4bit", "8bit") and not cuda_available:
        blocking_reasons.append("bitsandbytes 4-bit/8-bit quantization requires NVIDIA CUDA and is incompatible with macOS/CPU.")

    optional_ckpts = {"wan22_weights", "fashn_vton_weights", "fashn_human_parser", "redesign_weights"}
    missing_ckpts = [k for k, ok in checkpoints.items() if k not in optional_ckpts and not ok]
    if missing_ckpts:
        blocking_reasons.append(
            "Missing IDM-VTON checkpoints: " + ", ".join(missing_ckpts) + ". Run docker/download_checkpoints.sh on the GPU host."
        )

    if disk_free_gb < 20.0 and missing_ckpts:
        warnings.append(
            f"Only {disk_free_gb} GB disk free; downloading yisol/IDM-VTON + DensePose/SCHP/OpenPose requires ~16–20 GB (plus ~2.3 GB for FASHN v1.5 and 25+ GB for Wan 2.2)."
        )

    core_exists = (CORE_DIR / "src" / "tryon_pipeline.py").is_file()
    if not core_exists:
        blocking_reasons.append("idm_vton_core reference pipeline modules are missing.")

    fashn_core_exists = (FASHN_CORE_DIR / "fashn_vton" / "pipeline.py").is_file()
    inference_ready = len(blocking_reasons) == 0 and core_exists
    fashn_ready = bool(
        fashn_core_exists
        and torch_installed
        and transformers_ready
        and cuda_available
        and (cuda_vram_gb or 0) >= 6.0
        and checkpoints["fashn_vton_weights"]
    )
    inproc_wan_ok = False
    if diffusers_ready:
        try:
            inproc_wan_ok = importlib.util.find_spec("diffusers.pipelines.wan.pipeline_wan_i2v") is not None
        except Exception:
            inproc_wan_ok = False
    wan_runtime_ready = settings.wan_python_bin.is_file() or inproc_wan_ok
    video_ready = (
        inference_ready
        and cuda_available
        and (cuda_vram_gb or 0) >= 12.0
        and checkpoints["wan22_weights"]
        and wan_runtime_ready
        and ffmpeg_available
    )
    redesign_ready = (
        inference_ready
        and cuda_available
        and (cuda_vram_gb or 0) >= 8.0
        and checkpoints["redesign_weights"]
    )

    return {
        "inference_ready": inference_ready,
        "fashn_ready": fashn_ready,
        "video_ready": video_ready,
        "redesign_ready": redesign_ready,
        "checkpoints": checkpoints,
        "hardware": {
            "os": os_name,
            "arch": arch,
            "python_version": sys.version.split()[0],
            "cpu_cores": os.cpu_count() or 1,
            "total_ram_gb": total_ram_gb,
            "available_ram_gb": available_ram_gb,
            "disk_free_gb": disk_free_gb,
            "torch_installed": torch_installed,
            "torch_version": torch_version,
            "cuda_available": cuda_available,
            "cuda_device_name": cuda_device_name,
            "cuda_vram_gb": cuda_vram_gb,
            "mps_available": mps_available,
            "detectron2_ready": detectron2_ready,
            "diffusers_ready": diffusers_ready,
            "bitsandbytes_ready": bitsandbytes_ready,
            "wan_runtime_ready": wan_runtime_ready,
            "ffmpeg_available": ffmpeg_available,
            "selected_device": selected_device,
            "warnings": warnings,
            "blocking_reasons": blocking_reasons,
        },
    }
