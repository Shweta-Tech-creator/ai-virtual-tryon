"""Isolated SDXL + ControlNet Canny + IP-Adapter-Plus garment redesign worker.

Converts an uploaded fabric/garment image into a specific clean flat-lay clothing item
(shirt, tshirt, pant, shorts, dress, hoodie) while preserving fabric texture, color, and pattern.
Reuses text_encoder/text_encoder_2/tokenizer/tokenizer_2/scheduler/image_encoder from local
yisol_IDM-VTON + sdxl-vae-fp16-fix, keeping disk footprint small (~6.3 GB extra).
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
from pathlib import Path
from PIL import Image

from garment_templates import (
    enforce_studio_background,
    prepare_fabric_redesign_inputs,
)


def emit(progress: int, stage: str) -> None:
    print(json.dumps({"progress": int(progress), "stage": stage}), flush=True)


def run_redesign(
    *,
    idm_dir: str,
    vae_dir: str,
    sdxl_unet_dir: str,
    controlnet_dir: str,
    ip_adapter_dir: str,
    source_image: str,
    garment_type: str,
    style_note: str,
    out_png: str,
    steps: int,
    seed: int,
) -> None:
    import torch
    from diffusers import (
        AutoencoderKL,
        ControlNetModel,
        EulerDiscreteScheduler,
        StableDiffusionXLControlNetImg2ImgPipeline,
        UNet2DConditionModel,
    )
    from transformers import (
        CLIPImageProcessor,
        CLIPTextModel,
        CLIPTextModelWithProjection,
        CLIPTokenizer,
        CLIPVisionModelWithProjection,
    )

    emit(16, "Extracting seamless fabric texture & building target garment blueprint...")
    source_pil = Image.open(source_image).convert("RGB")
    init_img, blueprint, prompt, negative_prompt = prepare_fabric_redesign_inputs(
        source_pil=source_pil,
        garment_type=garment_type,
        style_note=style_note,
    )

    emit(28, "Loading SDXL UNet, ControlNet Canny & IP-Adapter Plus (ViT-H)...")
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    unet_root = Path(sdxl_unet_dir)
    unet_sub = "unet" if (unet_root / "unet").is_dir() else ""

    text_encoder = CLIPTextModel.from_pretrained(
        idm_dir, subfolder="text_encoder", torch_dtype=dtype, low_cpu_mem_usage=True
    )
    text_encoder_2 = CLIPTextModelWithProjection.from_pretrained(
        idm_dir, subfolder="text_encoder_2", torch_dtype=dtype, low_cpu_mem_usage=True
    )
    tokenizer = CLIPTokenizer.from_pretrained(idm_dir, subfolder="tokenizer")
    tokenizer_2 = CLIPTokenizer.from_pretrained(idm_dir, subfolder="tokenizer_2")
    scheduler = EulerDiscreteScheduler.from_pretrained(idm_dir, subfolder="scheduler")
    vae = AutoencoderKL.from_pretrained(vae_dir, torch_dtype=dtype, low_cpu_mem_usage=True)
    image_encoder = CLIPVisionModelWithProjection.from_pretrained(
        idm_dir, subfolder="image_encoder", torch_dtype=dtype, low_cpu_mem_usage=True
    )
    feature_extractor = CLIPImageProcessor(
        size={"shortest_edge": 224},
        crop_size={"height": 224, "width": 224},
        do_resize=True,
        do_center_crop=True,
        do_normalize=True,
        image_mean=[0.48145466, 0.4578275, 0.40821073],
        image_std=[0.26862954, 0.26130258, 0.27577711],
    )
    unet = UNet2DConditionModel.from_pretrained(
        str(unet_root),
        subfolder=unet_sub or None,
        torch_dtype=dtype,
        variant="fp16" if dtype == torch.float16 else None,
        use_safetensors=True,
        low_cpu_mem_usage=True,
    )
    controlnet = ControlNetModel.from_pretrained(
        controlnet_dir,
        torch_dtype=dtype,
        variant="fp16" if (Path(controlnet_dir) / "diffusion_pytorch_model.fp16.safetensors").is_file() else None,
        use_safetensors=True,
        low_cpu_mem_usage=True,
    )

    pipe = StableDiffusionXLControlNetImg2ImgPipeline(
        vae=vae,
        text_encoder=text_encoder,
        text_encoder_2=text_encoder_2,
        tokenizer=tokenizer,
        tokenizer_2=tokenizer_2,
        unet=unet,
        controlnet=controlnet,
        scheduler=scheduler,
        feature_extractor=feature_extractor,
        image_encoder=image_encoder,
    )

    emit(46, "Attaching IP-Adapter Plus fabric texture weights...")
    pipe.load_ip_adapter(
        ip_adapter_dir,
        subfolder="",
        weight_name="ip-adapter-plus_sdxl_vit-h.safetensors",
    )
    pipe.set_ip_adapter_scale(0.55)

    if torch.cuda.is_available():
        pipe.enable_model_cpu_offload()
        pipe.enable_vae_slicing()

    total_steps = max(18, min(50, int(steps)))
    generator = torch.Generator(device="cuda" if torch.cuda.is_available() else "cpu").manual_seed(int(seed))

    def _on_step(_pipe, step_idx: int, _timestep, kwargs):
        pct = 52 + int(((step_idx + 1) / total_steps) * 40)
        emit(min(92, pct), f"Tailoring {garment_type} silhouette & fabric ({step_idx + 1}/{total_steps})...")
        return kwargs

    emit(50, f"Starting SDXL ControlNet + IP-Adapter synthesis ({total_steps} steps)...")
    result = pipe(
        prompt=prompt,
        negative_prompt=negative_prompt,
        image=init_img,
        control_image=blueprint.control_image,
        ip_adapter_image=source_pil.resize((512, 512), Image.LANCZOS),
        strength=0.72,
        controlnet_conditioning_scale=0.68,
        guidance_scale=6.5,
        num_inference_steps=total_steps,
        generator=generator,
        callback_on_step_end=_on_step,
    ).images[0]

    emit(95, "Polishing studio backdrop & saving redesigned garment...")
    clean_out = enforce_studio_background(result, blueprint)
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    clean_out.save(out_png, format="PNG")

    del pipe, unet, controlnet, vae, text_encoder, text_encoder_2, image_encoder
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    emit(99, "Garment conversion complete.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--idm-dir", required=True)
    parser.add_argument("--vae-dir", required=True)
    parser.add_argument("--sdxl-unet-dir", required=True)
    parser.add_argument("--controlnet-dir", required=True)
    parser.add_argument("--ip-adapter-dir", required=True)
    parser.add_argument("--source-image", required=True)
    parser.add_argument("--garment-type", required=True)
    parser.add_argument("--style-note", default="")
    parser.add_argument("--out-png", required=True)
    parser.add_argument("--steps", type=int, default=28)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        run_redesign(
            idm_dir=args.idm_dir,
            vae_dir=args.vae_dir,
            sdxl_unet_dir=args.sdxl_unet_dir,
            controlnet_dir=args.controlnet_dir,
            ip_adapter_dir=args.ip_adapter_dir,
            source_image=args.source_image,
            garment_type=args.garment_type,
            style_note=args.style_note,
            out_png=args.out_png,
            steps=args.steps,
            seed=args.seed,
        )
        return 0
    except Exception as exc:
        print(f"GARMENT_REDESIGN_ERROR: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
