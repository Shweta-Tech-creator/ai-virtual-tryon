from pathlib import Path
import os
from dataclasses import dataclass


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parent
CORE_DIR = BACKEND_DIR / "idm_vton_core"
FASHN_CORE_DIR = BACKEND_DIR / "fashn_vton_core"
MODELS_DIR = Path(os.environ.get("IDM_VTON_MODELS_DIR", str(PROJECT_ROOT / "models"))).resolve()
CKPT_DIR = Path(os.environ.get("IDM_VTON_CKPT_DIR", str(MODELS_DIR / "ckpt"))).resolve()
STORAGE_DIR = Path(os.environ.get("IDM_VTON_STORAGE_DIR", str(PROJECT_ROOT / "storage"))).resolve()


@dataclass(frozen=True)
class Settings:
    host: str = os.environ.get("IDM_VTON_HOST", "0.0.0.0")
    port: int = int(os.environ.get("IDM_VTON_PORT", "8000"))

    model_id: str = os.environ.get("IDM_VTON_MODEL_ID", "yisol/IDM-VTON")
    vae_model_id: str = os.environ.get("IDM_VTON_VAE_ID", "madebyollin/sdxl-vae-fp16-fix")
    fashn_model_id: str = os.environ.get("FASHN_MODEL_ID", "fashn-ai/fashn-vton-1.5")
    fashn_parser_model_id: str = os.environ.get("FASHN_PARSER_MODEL_ID", "fashn-ai/fashn-human-parser")
    video_model_id: str = os.environ.get("WAN_VIDEO_MODEL_ID", "Wan-AI/Wan2.2-TI2V-5B-Diffusers")
    redesign_model_id: str = os.environ.get("REDESIGN_MODEL_ID", "stabilityai/stable-diffusion-xl-base-1.0")

    # Optional local snapshot directories under models/
    local_idm_vton_dir: Path = MODELS_DIR / "yisol_IDM-VTON"
    local_vae_dir: Path = MODELS_DIR / "sdxl-vae-fp16-fix"
    local_fashn_dir: Path = MODELS_DIR / "fashn_vton_1_5"
    local_fashn_parser_dir: Path = MODELS_DIR / "fashn_human_parser"
    local_wan_video_dir: Path = MODELS_DIR / "Wan2.2-TI2V-5B-Diffusers"
    local_sdxl_unet_dir: Path = MODELS_DIR / "sdxl_base_unet"
    local_controlnet_canny_dir: Path = MODELS_DIR / "controlnet_canny_sdxl_small"
    local_ip_adapter_dir: Path = MODELS_DIR / "ip_adapter_sdxl"
    redesign_steps: int = int(os.environ.get("REDESIGN_INFERENCE_STEPS", "28"))
    wan_python_bin: Path = Path(os.environ.get("WAN_PYTHON_BIN", "/tmp/wan_venv/bin/python"))
    wan_steps: int = int(os.environ.get("WAN_INFERENCE_STEPS", "36"))

    densepose_config: Path = CORE_DIR / "configs" / "densepose_rcnn_R_50_FPN_s1x.yaml"
    densepose_weights: Path = CKPT_DIR / "densepose" / "model_final_162be9.pkl"
    parsing_atr_weights: Path = CKPT_DIR / "humanparsing" / "parsing_atr.onnx"
    parsing_lip_weights: Path = CKPT_DIR / "humanparsing" / "parsing_lip.onnx"
    openpose_weights: Path = CKPT_DIR / "openpose" / "ckpts" / "body_pose_model.pth"
    fashn_weights_file: Path = MODELS_DIR / "fashn_vton_1_5" / "model.safetensors"
    fashn_yolox_weights: Path = MODELS_DIR / "fashn_vton_1_5" / "dwpose" / "yolox_l.onnx"
    fashn_dwpose_weights: Path = MODELS_DIR / "fashn_vton_1_5" / "dwpose" / "dw-ll_ucoco_384.onnx"

    load_mode: str | None = os.environ.get("IDM_VTON_LOAD_MODE") or None  # None | "4bit" | "8bit"
    low_vram: bool = os.environ.get("IDM_VTON_LOW_VRAM", "true").lower() == "true"
    fixed_vae: bool = os.environ.get("IDM_VTON_FIXED_VAE", "true").lower() == "true"
    preload_models_on_startup: bool = os.environ.get("IDM_VTON_PRELOAD", "true").lower() == "true"
    preload_fashn_on_startup: bool = os.environ.get("FASHN_PRELOAD", "false").lower() == "true"
    fashn_dtype: str = os.environ.get("FASHN_DTYPE", "auto").lower()
    preload_video_model: bool = os.environ.get("WAN_PRELOAD", "false").lower() == "true"
    allow_experimental_mps: bool = os.environ.get("IDM_VTON_ALLOW_MPS", "false").lower() == "true"

    max_upload_bytes: int = int(os.environ.get("IDM_VTON_MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
    target_width: int = 768
    target_height: int = 1024
    preprocess_width: int = 384
    preprocess_height: int = 512

    uploads_dir: Path = STORAGE_DIR / "uploads"
    results_dir: Path = STORAGE_DIR / "results"
    masks_dir: Path = STORAGE_DIR / "masks"
    videos_dir: Path = STORAGE_DIR / "videos"
    tmp_dir: Path = STORAGE_DIR / "tmp"
    db_path: Path = STORAGE_DIR / "app.db"


settings = Settings()
