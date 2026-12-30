# AI Virtual Try-On & Fashion Video Studio (IDM-VTON + FASHN v1.5 + Wan 2.2)

Complete cross-platform Flutter application and FastAPI Python AI backend integrating **IDM-VTON** ([FurkanGozukara/IDM-VTON](https://github.com/FurkanGozukara/IDM-VTON), [yisol/IDM-VTON](https://huggingface.co/yisol/IDM-VTON)) for upper-body clothing, **FASHN VTON v1.5** ([fashn-AI/fashn-vton-1.5](https://github.com/fashn-AI/fashn-vton-1.5), [fashn-ai/fashn-vton-1.5](https://huggingface.co/fashn-ai/fashn-vton-1.5)) pixel-space MMDiT for bottom wear & dresses (`lower_body` & `dresses` by default), and optional open-source **Wan 2.2** image-to-video generation (`Wan-AI/Wan2.2-TI2V-5B`).

---

## Architecture & Project Structure

```text
ai_virtual_tryon/
├── flutter_app/               # Flutter UI (Light/Dark theme, responsive Desktop/Web/Mobile)
│   ├── lib/
│   │   ├── main.dart
│   │   ├── models/tryon_models.dart
│   │   ├── services/          # api_client.dart, app_state.dart, image_helper.dart
│   │   ├── theme/app_theme.dart
│   │   ├── widgets/           # before_after_slider.dart, image_upload_card.dart, etc.
│   │   └── screens/           # Home, Person Upload, Garment Selection, Description, Try-On, Result, Video, Gallery, Server Settings
│   ├── test/widget_test.dart
│   └── pubspec.yaml
├── backend/                   # FastAPI Python backend
│   ├── main.py                # FastAPI endpoints & startup lifecycle
│   ├── config.py              # Model IDs, paths & quantization settings
│   ├── hardware_check.py      # CUDA / MPS / RAM / Disk / Detectron2 / Checkpoint diagnostics
│   ├── model_loader.py        # Singleton startup + lazy FASHN v1.5 loader & CPU/GPU VRAM orchestrator
│   ├── idm_vton_service.py    # Async IDM-VTON job worker + cancellation + memory cleanup
│   ├── fashn_vton_service.py  # Async FASHN VTON v1.5 job worker (default for lower_body)
│   ├── preprocessing.py       # 3:4 auto-crop, 768x1024 resize, outer-frame stitching
│   ├── human_parsing.py       # SCHP ATR + LIP ONNX parsing & utils_mask agnostic masking
│   ├── pose_detection.py      # OpenPose keypoints + DensePose (Detectron2) mapping
│   ├── garment_processing.py  # Category/engine validation & prompt construction
│   ├── image_storage.py       # Upload validation & filesystem storage under storage/
│   ├── database.py            # SQLite persistence (users, uploads, garments, jobs, results, videos)
│   ├── video_generation.py    # Optional Wan 2.2 Image-to-Video MP4 generation (results or standalone garments)
│   ├── garment_templates.py   # 6 flat-lay garment silhouettes (shirt, tshirt, pant, shorts, dress, hoodie) + fabric quilting
│   ├── garment_redesign_worker.py # Isolated SDXL + ControlNet Canny + IP-Adapter garment shape conversion worker
│   ├── garment_redesign_service.py # Async garment conversion job manager
│   ├── logo_compositor.py     # White-bg flood removal + fold-blended/puff custom logo compositor
│   ├── wan_video_worker.py    # Isolated 4-bit Wan 2.2 TI2V-5B worker
│   ├── idm_vton_core/         # Core modules from FurkanGozukara/IDM-VTON (src, ip_adapter, preprocess, densepose, configs, util, utils_mask, apply_net)
│   ├── fashn_vton_core/       # Vendored FASHN VTON v1.5 + DWPose + FASHN Human Parser modules
│   ├── tests/test_backend.py
│   └── requirements.txt
├── models/                    # Checkpoint storage directory (populated on GPU server)
├── storage/                   # Uploaded images, generated results, masks, videos, SQLite DB
├── docker/                    # GPU Docker, Colab/Kaggle notebooks & checkpoint scripts
│   ├── Dockerfile.gpu
│   ├── docker-compose.yml
│   ├── download_checkpoints.sh
│   ├── IDM_VTON_Colab_GPU_Server.ipynb
│   └── IDM_VTON_Kaggle_Colab_GPU_Server.ipynb
├── THIRD_PARTY_LICENSES.md
└── README.md
```

---

## Hardware Compatibility Findings (MacBook Air M2, 8 GB RAM)

Verified directly on the local development machine (`Apple M2`, `8 GB` unified RAM, `macOS 26.3.1`):

1. **No NVIDIA CUDA GPU:** `torch.cuda` is unavailable on Apple Silicon.
2. **8 GB Unified Memory Limit:** IDM-VTON runs an SDXL dual-UNet pipeline (`TryonNet` + `GarmentNet`) plus CLIP image encoder, dual SDXL text encoders, fixed FP16 VAE (`madebyollin/sdxl-vae-fp16-fix`), OpenPose, SCHP human parsing, and DensePose. Standard FP16 inference typically requires **16–24 GB VRAM**. `FurkanGozukara/IDM-VTON`'s low-VRAM mode (`bitsandbytes` 4-bit/8-bit quantization + `enable_model_cpu_offload`) targets **8–12 GB NVIDIA CUDA GPUs**, and `bitsandbytes` CUDA quantization does **not** work on Apple MPS. Running the full pipeline in 8 GB unified memory alongside macOS risks OOM / swap lockup.
3. **Detectron2 / DensePose Compatibility:** `FurkanGozukara/IDM-VTON`'s bundled `detectron2/_C.cpython-39-x86_64-linux-gnu.so` binary is compiled for Linux x86_64 Python 3.9 and cannot run on `darwin-arm64`.
4. **Wan 2.2 Video Model:** `Wan-AI/Wan2.2-TI2V-5B` requires ~24 GB VRAM in standard `diffusers` offloading (or 12+ GB CUDA VRAM with heavy offloading) and ~20+ GB disk for weights.

**Recommended Split Architecture:**
* **Local Mac:** Run the **Flutter frontend** (`macos`, `chrome`, or `ios`) and point its **Server & Hardware** setting (`http://<gpu-server-ip>:8000`) to a self-hosted NVIDIA GPU machine.
* **Self-Hosted NVIDIA GPU Server:** Run `docker/docker-compose.yml` after downloading weights via `docker/download_checkpoints.sh`.
* The backend **never simulates or mocks AI results**: if CUDA or checkpoints are absent, `GET /health` reports `inference_ready: false` with exact blocking diagnostics and `POST /api/v1/try-on` returns HTTP `503`.

---

## Running Locally & Deploying to NVIDIA GPU

### 1. Run Backend Tests & Local API Server (Mac / Any Host)
```bash
cd ai_virtual_tryon/backend
python3 -m unittest tests/test_backend.py -v
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 2. Deploy Full AI Inference on Self-Hosted NVIDIA GPU Server
Prerequisites: Linux host with NVIDIA GPU (`>= 8 GB` VRAM with `IDM_VTON_LOAD_MODE=4bit`, or `>= 16-24 GB` VRAM recommended), NVIDIA Container Toolkit, Docker Compose, and ~25–50 GB free disk.

```bash
cd ai_virtual_tryon
# Download IDM-VTON + DensePose + SCHP + OpenPose weights (add DOWNLOAD_WAN22=1 for Wan 2.2 video)
./docker/download_checkpoints.sh

# Build & start the CUDA FastAPI backend
cd docker
docker compose up --build -d
```

Verify readiness:
```bash
curl http://localhost:8000/health
```

### 2b. Google Colab / Kaggle GPU Setup (GitHub Auto-Sync + Google Drive Cache)
* Open the Colab notebook directly from GitHub: `https://colab.research.google.com/github/Shweta-Tech-creator/ai-virtual-tryon/blob/main/docker/IDM_VTON_Colab_GPU_Server.ipynb`
* Select **T4 GPU** (`Runtime -> Change runtime type -> T4 GPU`), then click **Runtime -> Run all**.
* **GitHub Auto-Sync:** Step 2 automatically pulls `main` from `Shweta-Tech-creator/ai-virtual-tryon` (no zip uploads needed).
* **Google Drive Weight Cache (`MyDrive/idm_vton_models`):**
  * **15 GB Free Drive:** Caches **FASHN v1.5 + DWPose + FASHN HumanParser + SDXL FP16 VAE + DensePose/SCHP/OpenPose `ckpt/` (~4.9 GB)** in Drive so resets skip re-downloading them, while keeping `yisol_IDM-VTON` and optional `Wan 2.2` in `/tmp` so Drive stays within 15 GB.
  * **>= 22 GB Free Drive (Google One / Workspace):** Caches both `yisol_IDM-VTON` and FASHN v1.5 weights in Drive.
  * **Kaggle:** Attach an optional `idm-vton-models` Dataset (`/kaggle/input/idm-vton-models`) for instant weight reuse.
* **Optional Permanent Tunnel URL:** Add `CLOUDFLARE_TUNNEL_TOKEN` to Colab **Secrets** (key icon on the left sidebar) for a permanent domain; otherwise Step 4 starts a free `https://....trycloudflare.com` URL automatically.

### 3. Run the Flutter Frontend
```bash
cd ai_virtual_tryon/flutter_app
flutter pub get
flutter test
flutter run -d macos   # or -d chrome
```
In the app's **Server** tab, set the Backend Base URL (default `http://127.0.0.1:8000` or your remote GPU server URL `http://<server-ip>:8000`).

---

## API Endpoints

* `GET /health` — Server readiness, hardware/VRAM/MPS/Detectron2 audit, IDM-VTON + FASHN v1.5 checkpoint status, and licensing notice.
* `POST /api/v1/try-on` — Multipart form (`person_image`, `garment_image`, `category` [`upper_body` | `lower_body` | `dresses`], `engine` [`auto` | `idm_vton` | `fashn_vton_1_5`], `garment_photo_type` [`auto` | `flat-lay` | `model`], `garment_description`, `denoise_steps`, `seed`, `randomize_seed`, `auto_mask`, `auto_crop`). Queues async job and returns `202` with `job_id`.
* `GET /api/v1/jobs/{job_id}` — Poll job stage, percentage (`0–100`), error diagnostics, and `result_id`.
* `POST /api/v1/jobs/{job_id}/cancel` — Interrupts and cancels an active job.
* `GET /api/v1/results/{result_id}` — Returns result metadata & asset URLs (`?raw=true` returns the PNG image directly).
* `POST /api/v1/results/{result_id}/save` — Toggles Saved Looks bookmark state.
* `DELETE /api/v1/results/{result_id}` — Removes result record and associated stored files.
* `GET /api/v1/gallery` — Lists recent results (`?saved_only=true` for Saved Looks).
* `POST /api/v1/video/generate` — Optional Wan 2.2 Image-to-Video generation from a generated try-on result.

---

## Licensing & Attribution

See [THIRD_PARTY_LICENSES.md](./THIRD_PARTY_LICENSES.md). IDM-VTON (`CC BY-NC-SA 4.0`) and FASHN Human Parser (`NVIDIA Source Code License - Non-Commercial`) carry **Non-Commercial** terms (FASHN VTON v1.5 itself is Apache 2.0); do not deploy commercially without obtaining explicit permissions for all included models and checkpoints.
