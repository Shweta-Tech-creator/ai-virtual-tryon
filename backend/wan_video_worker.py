"""Isolated Wan 2.2 TI2V-5B (Apache 2.0) Image-to-Video worker.

Runs inside a dedicated Python environment (/tmp/wan_venv with modern diffusers)
so IDM-VTON (diffusers==0.25.1) and FASHN v1.5 remain completely isolated.
Executes text encoding and diffusion denoising in sequential 4-bit NF4 stages so
Wan2.2-TI2V-5B-Diffusers fits within 12 GB system RAM and 14.5 GB T4 VRAM.
"""

from __future__ import annotations

import argparse
import gc
import html
import json
import re
import sys
from pathlib import Path

from PIL import Image


def emit(progress: int, stage: str) -> None:
    print(json.dumps({"progress": int(progress), "stage": stage}), flush=True)


def _prompt_clean(text: str) -> str:
    text = html.unescape(html.unescape(text or ""))
    return re.sub(r"\s+", " ", text).strip()


def _snap_dimensions(src_width: int, src_height: int, target_area: int = 704 * 928) -> tuple[int, int]:
    """Compute (width, height) divisible by 32 at 720p-tier density for Wan2.2-TI2V-5B (16x VAE * 2x patch)."""
    aspect = max(0.35, min(2.8, src_width / max(1, src_height)))
    ideal_w = (target_area * aspect) ** 0.5
    ideal_h = target_area / max(1.0, ideal_w)
    width = max(512, min(1024, int(round(ideal_w / 32.0)) * 32))
    height = max(512, min(1024, int(round(ideal_h / 32.0)) * 32))
    return width, height


def _snap_num_frames(num_frames: int) -> int:
    # AutoencoderKLWan has temporal stride 4 -> requires (num_frames - 1) % 4 == 0
    clamped = max(17, min(121, int(num_frames)))
    return ((clamped - 1) // 4) * 4 + 1


def _select_text_dtype(torch):
    # UMT5 overflows float16 attention; seq_len=512 is tiny so bfloat16 works cleanly even on T4.
    if not torch.cuda.is_available():
        return torch.float32
    try:
        probe = torch.ones((2, 2), device="cuda", dtype=torch.bfloat16)
        _ = probe @ probe
        return torch.bfloat16
    except Exception:
        return torch.float32


def _select_dit_dtype(torch):
    # Flash/MemEfficient SDPA only supports bfloat16 on Ampere+ (SM >= 8.0); Turing T4 (SM 7.5)
    # falls back to O(N^2) math attention in bf16 (~6.4 GiB OOM) and needs float16 for O(N) SDPA.
    if not torch.cuda.is_available():
        return torch.float32
    major, _ = torch.cuda.get_device_capability(0)
    if major >= 8 and torch.cuda.is_bf16_supported():
        return torch.bfloat16
    return torch.float16


def _build_fashion_prompt(raw_prompt: str) -> str:
    base = _prompt_clean(raw_prompt) or "Walk like a fashion runway model."
    return (
        f"{base} Smooth natural movement, preserve exact face identity, clothing outfit, "
        "fabric details and colors, stable background lighting, sharp focus, high quality."
    )


def _encode_prompts_stage1(
    *,
    source: str,
    prompt: str,
    negative_prompt: str,
    compute_dtype,
):
    import torch
    from transformers import BitsAndBytesConfig as TransformersBitsAndBytesConfig
    from transformers import T5TokenizerFast, UMT5EncoderModel

    emit(18, "Loading 4-bit UMT5 text encoder for Wan 2.2...")
    tokenizer = T5TokenizerFast.from_pretrained(source, subfolder="tokenizer")
    text_quant = TransformersBitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=True,
    )
    text_encoder = UMT5EncoderModel.from_pretrained(
        source,
        subfolder="text_encoder",
        quantization_config=text_quant,
        torch_dtype=compute_dtype,
        low_cpu_mem_usage=True,
        device_map={"": 0},
    )
    text_encoder.eval()

    def _encode_one(raw_text: str) -> torch.Tensor:
        cleaned = _prompt_clean(raw_text)
        inputs = tokenizer(
            [cleaned],
            padding="max_length",
            max_length=512,
            truncation=True,
            add_special_tokens=True,
            return_attention_mask=True,
            return_tensors="pt",
        )
        input_ids = inputs.input_ids.to("cuda")
        mask = inputs.attention_mask.to("cuda")
        seq_len = int(mask.gt(0).sum(dim=1).item())
        with torch.inference_mode():
            hidden = text_encoder(input_ids, mask).last_hidden_state[0, :seq_len]
        padded = torch.cat(
            [hidden, hidden.new_zeros(512 - hidden.size(0), hidden.size(1))],
            dim=0,
        ).unsqueeze(0)
        return padded.to(dtype=compute_dtype, device="cpu")

    emit(28, "Encoding movement prompt with UMT5...")
    prompt_embeds = _encode_one(prompt)
    negative_prompt_embeds = _encode_one(negative_prompt)

    del text_encoder, tokenizer
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    return prompt_embeds, negative_prompt_embeds


def main() -> int:
    parser = argparse.ArgumentParser(description="Wan 2.2 TI2V-5B 4-bit worker")
    parser.add_argument("--model-source", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument(
        "--negative-prompt",
        default=(
            "Bright tones, overexposed, static, blurred details, subtitles, watermark, text, logo, "
            "signature, style, works, paintings, images, overall gray, worst quality, low quality, "
            "JPEG compression residue, ugly, incomplete, extra fingers, poorly drawn hands, "
            "poorly drawn faces, deformed, disfigured, misshapen limbs, fused fingers, flickering, "
            "glitch, messy background, three legs, many people in the background, walking backwards"
        ),
    )
    parser.add_argument("--out-mp4", required=True)
    parser.add_argument("--num-frames", type=int, default=49)
    parser.add_argument("--fps", type=int, default=16)
    parser.add_argument("--steps", type=int, default=36)
    parser.add_argument("--guidance-scale", type=float, default=4.5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch
    from diffusers import (
        AutoencoderKLWan,
        BitsAndBytesConfig as DiffusersBitsAndBytesConfig,
        UniPCMultistepScheduler,
        WanImageToVideoPipeline,
        WanTransformer3DModel,
    )
    from diffusers.utils import export_to_video

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is required for Wan 2.2 video generation.")

    text_dtype = _select_text_dtype(torch)
    dit_dtype = _select_dit_dtype(torch)
    init_img = Image.open(args.image).convert("RGB")
    width, height = _snap_dimensions(init_img.width, init_img.height)
    init_img = init_img.resize((width, height), Image.Resampling.LANCZOS)
    valid_frames = _snap_num_frames(args.num_frames)
    num_steps = max(16, min(50, int(args.steps)))

    prompt_embeds, negative_prompt_embeds = _encode_prompts_stage1(
        source=args.model_source,
        prompt=_build_fashion_prompt(args.prompt),
        negative_prompt=args.negative_prompt,
        compute_dtype=text_dtype,
    )

    emit(36, f"Loading 4-bit Wan 2.2 transformer + 3D VAE ({width}x{height}, {valid_frames} frames, {dit_dtype})...")
    transformer_quant = DiffusersBitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=dit_dtype,
        bnb_4bit_use_double_quant=True,
        llm_int8_skip_modules=[
            "condition_embedder",
            "patch_embedding",
            "proj_out",
            "scale_shift_table",
        ],
    )
    transformer = WanTransformer3DModel.from_pretrained(
        args.model_source,
        subfolder="transformer",
        quantization_config=transformer_quant,
        torch_dtype=dit_dtype,
        low_cpu_mem_usage=True,
        device_map={"": 0},
    )
    vae = AutoencoderKLWan.from_pretrained(
        args.model_source,
        subfolder="vae",
        torch_dtype=torch.float32,
        low_cpu_mem_usage=True,
    ).to("cuda")
    if hasattr(vae, "enable_slicing"):
        vae.enable_slicing()

    model_idx_file = Path(args.model_source) / "model_index.json"
    if model_idx_file.is_file():
        idx_cfg = json.loads(model_idx_file.read_text(encoding="utf-8"))
    else:
        from huggingface_hub import hf_hub_download

        idx_cfg = json.loads(
            Path(hf_hub_download(args.model_source, "model_index.json")).read_text(encoding="utf-8")
        )
    scheduler = UniPCMultistepScheduler.from_pretrained(args.model_source, subfolder="scheduler")
    pipe = WanImageToVideoPipeline(
        tokenizer=None,
        text_encoder=None,
        vae=vae,
        scheduler=scheduler,
        transformer=transformer,
        transformer_2=None,
        boundary_ratio=idx_cfg.get("boundary_ratio"),
        expand_timesteps=bool(idx_cfg.get("expand_timesteps", True)),
    )

    def _on_step_end(_pipe, step_index: int, _timestep, callback_kwargs: dict):
        done_steps = step_index + 1
        pct = 45 + int((done_steps / max(1, num_steps)) * 40)
        emit(min(85, pct), f"Wan 2.2 denoising step {done_steps}/{num_steps} ({width}x{height})...")
        return callback_kwargs

    emit(45, f"Generating fashion runway latents with Wan 2.2 ({width}x{height}, {valid_frames} frames)...")
    if hasattr(torch.backends, "cuda") and hasattr(torch.backends.cuda, "enable_mem_efficient_sdp"):
        torch.backends.cuda.enable_mem_efficient_sdp(True)
    generator = torch.Generator(device="cuda").manual_seed(int(args.seed))
    with torch.inference_mode():
        latents = pipe(
            image=init_img,
            prompt=None,
            negative_prompt=None,
            prompt_embeds=prompt_embeds.to("cuda", dtype=dit_dtype),
            negative_prompt_embeds=negative_prompt_embeds.to("cuda", dtype=dit_dtype),
            height=height,
            width=width,
            num_frames=valid_frames,
            num_inference_steps=num_steps,
            guidance_scale=float(args.guidance_scale),
            generator=generator,
            output_type="latent",
            callback_on_step_end=_on_step_end,
        ).frames

    emit(87, "Freeing transformer VRAM and decoding 3D VAE video frames (tiled)...")
    video_processor = pipe.video_processor
    latents_cpu = latents.detach().cpu()
    if hasattr(vae, "clear_cache"):
        vae.clear_cache()
    vae.to("cpu")
    del latents, pipe.transformer, transformer, pipe, prompt_embeds, negative_prompt_embeds
    gc.collect()
    torch.cuda.empty_cache()
    if hasattr(torch.cuda, "ipc_collect"):
        torch.cuda.ipc_collect()

    vae.to("cuda")
    if hasattr(vae, "enable_tiling"):
        vae.enable_tiling(
            tile_sample_min_height=256,
            tile_sample_min_width=256,
            tile_sample_stride_height=192,
            tile_sample_stride_width=192,
        )

    with torch.inference_mode():
        latents = latents_cpu.to(device="cuda", dtype=vae.dtype)
        latents_mean = (
            torch.tensor(vae.config.latents_mean)
            .view(1, vae.config.z_dim, 1, 1, 1)
            .to(latents.device, latents.dtype)
        )
        latents_std = 1.0 / torch.tensor(vae.config.latents_std).view(1, vae.config.z_dim, 1, 1, 1).to(
            latents.device, latents.dtype
        )
        latents = latents / latents_std + latents_mean
        decoded = vae.decode(latents, return_dict=False)[0]
        frames = video_processor.postprocess_video(decoded, output_type="pil")[0]

    del vae, latents, latents_cpu, decoded
    gc.collect()
    torch.cuda.empty_cache()

    emit(93, "Exporting video frames to MP4...")
    Path(args.out_mp4).parent.mkdir(parents=True, exist_ok=True)
    export_to_video(frames, args.out_mp4, fps=int(args.fps))
    emit(95, "Encoding browser-ready H.264 MP4...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
