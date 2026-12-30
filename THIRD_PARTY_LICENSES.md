# Third-Party Licenses & Attribution

This application integrates multiple open-source research codebases and AI model checkpoints.
Do **not** deploy or commercialize this project without verifying and complying with every upstream license below.

---

## 1. IDM-VTON (Core Virtual Try-On Pipeline & Weights)
* **Upstream Paper & Repository:** [yisol/IDM-VTON](https://github.com/yisol/IDM-VTON) — Choi et al., *"Improving Diffusion Models for Authentic Virtual Try-on in the Wild"* (`arXiv:2403.05139`).
* **Adapted Application Reference:** [FurkanGozukara/IDM-VTON](https://github.com/FurkanGozukara/IDM-VTON) (`app_VTON.py`, low-VRAM 4-bit/CPU-offload utilities, auto-crop & stitch).
* **Model Weights:** [huggingface.co/yisol/IDM-VTON](https://huggingface.co/yisol/IDM-VTON)
* **License:** **CC BY-NC-SA 4.0** (Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International).
  * **Important:** Strictly **Non-Commercial**. Derivative works must preserve attribution and share under the same CC BY-NC-SA 4.0 terms. Commercial usage requires obtaining explicit permission from the respective rights holders (and checking base SDXL / dataset licenses).

## 2. Auxiliary Preprocessing Models (IDM-VTON Dependencies)
* **DensePose & Detectron2 (`model_final_162be9.pkl`):** Meta AI / Facebook Research — Apache 2.0 code (`detectron2` / `densepose`); model weights subject to Detectron2 / DensePose terms.
* **OpenPose (`body_pose_model.pth`):** CMU Perceptual Computing Lab / `pytorch-openpose` / ControlNet annotator — CMU OpenPose license (non-commercial research restrictions apply in upstream OpenPose terms; verify before any commercial distribution).
* **Human Parsing (`parsing_atr.onnx`, `parsing_lip.onnx`):** Self-Correction Human Parsing (SCHP) / OOTDiffusion / DCI-VTON masking utilities — verify upstream SCHP (MIT/academic dataset ATR & LIP restrictions apply).
* **SDXL Fixed FP16 VAE (`madebyollin/sdxl-vae-fp16-fix`):** CreativeML Open RAIL++-M / SDXL derivative license.
* **IP-Adapter:** Tencent AI Lab — Apache 2.0.

## 3. FASHN VTON v1.5 (Bottom-Wear & Optional Maskless Virtual Try-On)
* **Upstream Repository & Weights:** [fashn-AI/fashn-vton-1.5](https://github.com/fashn-AI/fashn-vton-1.5) / [huggingface.co/fashn-ai/fashn-vton-1.5](https://huggingface.co/fashn-ai/fashn-vton-1.5)
* **License:** **Apache License 2.0** (full copy vendored at `backend/fashn_vton_core/LICENSE_FASHN_VTON.txt`).
* **FASHN Human Parser:** [fashn-AI/fashn-human-parser](https://github.com/fashn-AI/fashn-human-parser) / [huggingface.co/fashn-ai/fashn-human-parser](https://huggingface.co/fashn-ai/fashn-human-parser)
  * **License:** **NVIDIA Source Code License - Non-Commercial** (SegFormer derivative; see `backend/fashn_vton_core/LICENSE_FASHN_HUMAN_PARSER.txt`). **Important:** Strictly **Non-Commercial**.
* **DWPose Keypoint Detector (`yolox_l.onnx`, `dw-ll_ucoco_384.onnx`):** [huggingface.co/fashn-ai/DWPose](https://huggingface.co/fashn-ai/DWPose) — Apache License 2.0 (IDEA-Research/DWPose).

## 4. Optional Image-to-Video Module (Wan 2.2)
* **Model:** [Wan-AI/Wan2.2-TI2V-5B](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B) (and `Wan2.2-I2V-A14B`)
* **License:** **Apache License 2.0**.

## 5. Application Frameworks
* **Flutter & Dart Packages:** BSD-3-Clause / MIT / Apache-2.0.
* **FastAPI / Uvicorn / PyTorch / Diffusers / Transformers:** MIT / BSD-3-Clause / Apache-2.0.
