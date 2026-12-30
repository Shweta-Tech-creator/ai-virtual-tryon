#!/usr/bin/env bash
set -euo pipefail

# Downloads actual IDM-VTON weights, preprocessing checkpoints, FASHN v1.5, and optional Wan 2.2 weights.
# Requires ~20 GB free disk for IDM-VTON + FASHN v1.5, or ~55 GB total when also downloading Wan 2.2.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODELS_DIR="${IDM_VTON_MODELS_DIR:-${ROOT_DIR}/models}"
CKPT_DIR="${IDM_VTON_CKPT_DIR:-${MODELS_DIR}/ckpt}"

mkdir -p "${CKPT_DIR}/densepose" "${CKPT_DIR}/humanparsing" "${CKPT_DIR}/openpose/ckpts"

echo "[1/4] Checking/downloading yisol/IDM-VTON + SDXL FP16 VAE weights..."
python3 - <<PY
import shutil
import time
from pathlib import Path
from huggingface_hub import hf_hub_download, snapshot_download

def with_retry(fn, *args, **kwargs):
    last_exc = None
    for attempt in range(1, 4):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            last_exc = exc
            print(f"Download attempt {attempt}/3 failed ({exc}); retrying in 5s...", flush=True)
            time.sleep(5)
    raise last_exc

def has_weights(folder: Path) -> bool:
    return folder.is_dir() and (
        any(folder.glob("*.safetensors")) or any(folder.glob("*.bin"))
    )

models_dir = Path("${MODELS_DIR}")
ckpt_dir = Path("${CKPT_DIR}")
idm_dir = models_dir / "yisol_IDM-VTON"
vae_dir = models_dir / "sdxl-vae-fp16-fix"

idm_cached = (
    (idm_dir / "model_index.json").is_file()
    and (idm_dir / "unet" / "diffusion_pytorch_model.safetensors").is_file()
    and has_weights(idm_dir / "unet_encoder")
    and has_weights(idm_dir / "image_encoder")
    and has_weights(idm_dir / "text_encoder")
    and has_weights(idm_dir / "text_encoder_2")
)
if idm_cached:
    print(f"Cached yisol/IDM-VTON weights found at {idm_dir}; skipping snapshot scan.", flush=True)
else:
    with_retry(
        snapshot_download,
        repo_id="yisol/IDM-VTON",
        local_dir=str(idm_dir),
        local_dir_use_symlinks=False,
        max_workers=4,
    )

if (vae_dir / "config.json").is_file() and (vae_dir / "diffusion_pytorch_model.safetensors").is_file():
    print(f"Cached sdxl-vae-fp16-fix weights found at {vae_dir}; skipping snapshot scan.", flush=True)
else:
    with_retry(
        snapshot_download,
        repo_id="madebyollin/sdxl-vae-fp16-fix",
        local_dir=str(vae_dir),
        local_dir_use_symlinks=False,
        max_workers=4,
    )

aux_files = {
    "densepose/model_final_162be9.pkl": ckpt_dir / "densepose" / "model_final_162be9.pkl",
    "humanparsing/parsing_atr.onnx": ckpt_dir / "humanparsing" / "parsing_atr.onnx",
    "humanparsing/parsing_lip.onnx": ckpt_dir / "humanparsing" / "parsing_lip.onnx",
    "openpose/ckpts/body_pose_model.pth": ckpt_dir / "openpose" / "ckpts" / "body_pose_model.pth",
}

for rel_path, dest in aux_files.items():
    if dest.exists() and dest.stat().st_size > 10_000_000:
        continue
    in_snapshot = idm_dir / rel_path
    in_ckpt_snapshot = idm_dir / "ckpt" / rel_path
    if in_snapshot.is_file() and in_snapshot.stat().st_size > 10_000_000:
        shutil.copy2(in_snapshot, dest)
        continue
    if in_ckpt_snapshot.is_file() and in_ckpt_snapshot.stat().st_size > 10_000_000:
        shutil.copy2(in_ckpt_snapshot, dest)
        continue
    try:
        downloaded = with_retry(
            hf_hub_download,
            repo_id="yisol/IDM-VTON",
            filename=rel_path,
        )
    except Exception:
        downloaded = with_retry(
            hf_hub_download,
            repo_id="yisol/IDM-VTON",
            repo_type="space",
            filename=f"ckpt/{rel_path}",
        )
    shutil.copy2(downloaded, dest)

shutil.rmtree(idm_dir / ".cache", ignore_errors=True)
PY

echo "[1.5/4] Downloading FASHN VTON v1.5 + DWPose + FASHN HumanParser weights (~2.3 GB)..."
if [ "${DOWNLOAD_FASHN:-1}" = "1" ]; then
  python3 - <<PY
import shutil
import time
from pathlib import Path
from huggingface_hub import hf_hub_download, snapshot_download

def with_retry(fn, *args, **kwargs):
    last_exc = None
    for attempt in range(1, 4):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            last_exc = exc
            print(f"FASHN download attempt {attempt}/3 failed ({exc}); retrying in 5s...", flush=True)
            time.sleep(5)
    raise last_exc

models_dir = Path("${MODELS_DIR}")
fashn_dir = models_dir / "fashn_vton_1_5"
dwpose_dir = fashn_dir / "dwpose"
parser_dir = models_dir / "fashn_human_parser"
fashn_dir.mkdir(parents=True, exist_ok=True)
dwpose_dir.mkdir(parents=True, exist_ok=True)
parser_dir.mkdir(parents=True, exist_ok=True)

if not (fashn_dir / "model.safetensors").is_file():
    with_retry(
        hf_hub_download,
        repo_id="fashn-ai/fashn-vton-1.5",
        filename="model.safetensors",
        local_dir=str(fashn_dir),
    )

for fn in ("yolox_l.onnx", "dw-ll_ucoco_384.onnx"):
    if not (dwpose_dir / fn).is_file():
        with_retry(
            hf_hub_download,
            repo_id="fashn-ai/DWPose",
            filename=fn,
            local_dir=str(dwpose_dir),
        )

if not (parser_dir / "model.safetensors").is_file():
    with_retry(
        snapshot_download,
        repo_id="fashn-ai/fashn-human-parser",
        local_dir=str(parser_dir),
        local_dir_use_symlinks=False,
        max_workers=4,
    )

shutil.rmtree(fashn_dir / ".cache", ignore_errors=True)
shutil.rmtree(parser_dir / ".cache", ignore_errors=True)
PY
else
  echo "Skipping FASHN VTON v1.5 download (DOWNLOAD_FASHN=0)."
fi

# Clean HF hub cache before deciding/downloading the 31.8 GB Wan 2.2 snapshot
if [ -n "${HF_HOME:-}" ] && [ -d "${HF_HOME}" ]; then
  rm -rf "${HF_HOME}"/* 2>/dev/null || true
fi

WAN_DOWNLOADED=0
if [ "${DOWNLOAD_WAN22:-0}" = "1" ]; then
  FREE_AFTER_TRYON_GB=$(python3 -c "import shutil; print(f'{shutil.disk_usage(\"${MODELS_DIR}\").free / (1024**3):.1f}')")
  ENOUGH_DISK=$(python3 -c "import shutil; print('1' if shutil.disk_usage('${MODELS_DIR}').free >= 34 * (1024**3) else '0')")
  if [ "${ENOUGH_DISK}" = "1" ] || [ -f "${MODELS_DIR}/Wan2.2-TI2V-5B-Diffusers/vae/diffusion_pytorch_model.safetensors" ]; then
    echo "[2/4] DOWNLOAD_WAN22=1 -> Downloading Wan-AI/Wan2.2-TI2V-5B-Diffusers (~31.8 GB; free disk: ${FREE_AFTER_TRYON_GB} GB)..."
    python3 - <<PY
import shutil
import time
from pathlib import Path
from huggingface_hub import snapshot_download

wan_dir = Path("${MODELS_DIR}") / "Wan2.2-TI2V-5B-Diffusers"
if not (
    (wan_dir / "model_index.json").is_file()
    and (wan_dir / "vae" / "diffusion_pytorch_model.safetensors").is_file()
    and (wan_dir / "transformer" / "diffusion_pytorch_model-00005-of-00005.safetensors").is_file()
    and (wan_dir / "text_encoder" / "model-00003-of-00003.safetensors").is_file()
):
    last_exc = None
    for attempt in range(1, 4):
        try:
            snapshot_download(
                repo_id="Wan-AI/Wan2.2-TI2V-5B-Diffusers",
                local_dir=str(wan_dir),
                local_dir_use_symlinks=False,
                ignore_patterns=["assets/*", "examples/*"],
                max_workers=4,
            )
            last_exc = None
            break
        except Exception as exc:
            last_exc = exc
            print(f"Wan 2.2 download attempt {attempt}/3 failed ({exc}); retrying in 5s...", flush=True)
            time.sleep(5)
    if last_exc is not None:
        raise last_exc
shutil.rmtree(wan_dir / ".cache", ignore_errors=True)
PY
    WAN_DOWNLOADED=1
  else
    echo "[2/4] Skipping Wan 2.2 download: only ${FREE_AFTER_TRYON_GB} GB free after IDM-VTON/FASHN (need >= 34 GB). IDM-VTON + FASHN remain ready."
  fi
else
  echo "[2/4] Skipping Wan 2.2 download (set DOWNLOAD_WAN22=1 to download optional video model)."
fi

if [ "${DOWNLOAD_WAN22:-0}" = "1" ]; then
  echo "Cleaning HF cache before optional Garment Redesign download..."
fi
if [ -n "${HF_HOME:-}" ] && [ -d "${HF_HOME}" ]; then
  rm -rf "${HF_HOME}"/* 2>/dev/null || true
fi

REDESIGN_DOWNLOADED=0
if [ "${DOWNLOAD_REDESIGN:-1}" = "1" ]; then
  FREE_FOR_REDESIGN_GB=$(python3 -c "import shutil; print(f'{shutil.disk_usage(\"${MODELS_DIR}\").free / (1024**3):.1f}')")
  ENOUGH_REDESIGN=$(python3 -c "import shutil; print('1' if shutil.disk_usage('${MODELS_DIR}').free >= 8.5 * (1024**3) else '0')")
  if [ "${ENOUGH_REDESIGN}" = "1" ] || [ -f "${MODELS_DIR}/sdxl_base_unet/unet/diffusion_pytorch_model.fp16.safetensors" ]; then
    echo "[2.5/4] Downloading Garment Redesign checkpoints (SDXL UNet fp16 + ControlNet Canny Small + IP-Adapter Plus ViT-H, ~6.3 GB; free disk: ${FREE_FOR_REDESIGN_GB} GB)..."
    python3 - <<PY
import shutil
import time
from pathlib import Path
from huggingface_hub import hf_hub_download, snapshot_download

def with_retry(fn, *args, **kwargs):
    last_exc = None
    for attempt in range(1, 4):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            last_exc = exc
            print(f"Redesign download attempt {attempt}/3 failed ({exc}); retrying in 5s...", flush=True)
            time.sleep(5)
    raise last_exc

models_dir = Path("${MODELS_DIR}")
sdxl_unet_dir = models_dir / "sdxl_base_unet"
cn_dir = models_dir / "controlnet_canny_sdxl_small"
ip_dir = models_dir / "ip_adapter_sdxl"
sdxl_unet_dir.mkdir(parents=True, exist_ok=True)
cn_dir.mkdir(parents=True, exist_ok=True)
ip_dir.mkdir(parents=True, exist_ok=True)

if not (sdxl_unet_dir / "unet" / "diffusion_pytorch_model.fp16.safetensors").is_file():
    with_retry(
        snapshot_download,
        repo_id="stabilityai/stable-diffusion-xl-base-1.0",
        local_dir=str(sdxl_unet_dir),
        local_dir_use_symlinks=False,
        allow_patterns=["unet/config.json", "unet/diffusion_pytorch_model.fp16.safetensors"],
        max_workers=4,
    )

if not (
    (cn_dir / "config.json").is_file()
    and (cn_dir / "diffusion_pytorch_model.fp16.safetensors").is_file()
):
    with_retry(
        snapshot_download,
        repo_id="diffusers/controlnet-canny-sdxl-1.0-small",
        local_dir=str(cn_dir),
        local_dir_use_symlinks=False,
        allow_patterns=["config.json", "diffusion_pytorch_model.fp16.safetensors"],
        max_workers=4,
    )

ip_dest = ip_dir / "ip-adapter-plus_sdxl_vit-h.safetensors"
if not ip_dest.is_file():
    dl_ip = with_retry(
        hf_hub_download,
        repo_id="h94/IP-Adapter",
        filename="sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors",
    )
    shutil.copy2(dl_ip, ip_dest)

shutil.rmtree(sdxl_unet_dir / ".cache", ignore_errors=True)
shutil.rmtree(cn_dir / ".cache", ignore_errors=True)
PY
    REDESIGN_DOWNLOADED=1
  else
    echo "[2.5/4] Skipping Garment Redesign download: only ${FREE_FOR_REDESIGN_GB} GB free (need >= 8.5 GB)."
  fi
  if [ -n "${HF_HOME:-}" ] && [ -d "${HF_HOME}" ]; then
    rm -rf "${HF_HOME}"/* 2>/dev/null || true
  fi
fi

echo "[3/4] Checkpoint summary:"
ls -lh "${CKPT_DIR}/densepose/model_final_162be9.pkl" \
       "${CKPT_DIR}/humanparsing/parsing_atr.onnx" \
       "${CKPT_DIR}/humanparsing/parsing_lip.onnx" \
       "${CKPT_DIR}/openpose/ckpts/body_pose_model.pth"
if [ "${DOWNLOAD_FASHN:-1}" = "1" ]; then
  ls -lh "${MODELS_DIR}/fashn_vton_1_5/model.safetensors" \
         "${MODELS_DIR}/fashn_vton_1_5/dwpose/yolox_l.onnx" \
         "${MODELS_DIR}/fashn_vton_1_5/dwpose/dw-ll_ucoco_384.onnx" \
         "${MODELS_DIR}/fashn_human_parser/model.safetensors"
fi
if [ "${WAN_DOWNLOADED}" = "1" ]; then
  ls -lh "${MODELS_DIR}/Wan2.2-TI2V-5B-Diffusers/model_index.json" \
         "${MODELS_DIR}/Wan2.2-TI2V-5B-Diffusers/vae/diffusion_pytorch_model.safetensors"
fi
if [ "${REDESIGN_DOWNLOADED}" = "1" ]; then
  ls -lh "${MODELS_DIR}/sdxl_base_unet/unet/diffusion_pytorch_model.fp16.safetensors" \
         "${MODELS_DIR}/controlnet_canny_sdxl_small/diffusion_pytorch_model.fp16.safetensors" \
         "${MODELS_DIR}/ip_adapter_sdxl/ip-adapter-plus_sdxl_vit-h.safetensors"
fi

echo "[4/4] Done."
