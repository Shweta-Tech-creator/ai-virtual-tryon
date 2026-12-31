"""Isolated SDXL + ControlNet Canny + IP-Adapter-Plus garment redesign worker.

Converts an uploaded fabric/garment image into a specific clean flat-lay clothing item
(shirt, tshirt, pant, shorts, dress, hoodie) while preserving fabric texture, color, and pattern.
Reuses text_encoder/text_encoder_2/tokenizer/tokenizer_2/scheduler/image_encoder from local
yisol_IDM-VTON + sdxl-vae-fp16-fix, keeping disk footprint small (~6.3 GB extra).
"""

from __future__ import annotations

import argparse
import gc
import inspect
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


def filter_supported_kwargs(callable_obj, kwargs: dict) -> dict:
    """Return only keyword arguments accepted by `callable_obj` (or all if **kwargs exists)."""
    params = inspect.signature(callable_obj).parameters
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return dict(kwargs)
    return {k: v for k, v in kwargs.items() if k in params}


def build_controlnet_img2img_pipeline(
    pipeline_cls,
    *,
    vae,
    text_encoder,
    text_encoder_2,
    tokenizer,
    tokenizer_2,
    unet,
    controlnet,
    scheduler,
    feature_extractor,
    image_encoder,
):
    """Instantiate SDXL ControlNet Img2Img cleanly across diffusers 0.25.1 and 0.26+."""
    init_kwargs = filter_supported_kwargs(
        pipeline_cls.__init__,
        {
            "vae": vae,
            "text_encoder": text_encoder,
            "text_encoder_2": text_encoder_2,
            "tokenizer": tokenizer,
            "tokenizer_2": tokenizer_2,
            "unet": unet,
            "controlnet": controlnet,
            "scheduler": scheduler,
            "add_watermarker": False,
            "feature_extractor": feature_extractor,
            "image_encoder": image_encoder,
        },
    )
    pipe = pipeline_cls(**init_kwargs)
    if getattr(pipe, "feature_extractor", None) is None:
        pipe.feature_extractor = feature_extractor
    if getattr(pipe, "image_encoder", None) is None:
        pipe.image_encoder = image_encoder
    return pipe


def _coerce_device_call(fn, args: tuple, kwargs: dict, exec_dev):
    """Force `device` to `exec_dev` whether passed positionally or by keyword (avoids duplicate kwargs)."""
    params = list(inspect.signature(fn).parameters.keys())
    fixed = list(args)
    if "device" in params:
        idx = params.index("device")
        if idx < len(fixed):
            fixed[idx] = exec_dev
        else:
            kwargs["device"] = exec_dev
    return fixed, kwargs


def run_controlnet_redesign_pipeline(
    pipe,
    *,
    ip_adapter_dir: str,
    prompt: str,
    negative_prompt: str,
    init_img: Image.Image,
    control_image: Image.Image,
    source_pil: Image.Image,
    garment_type: str,
    total_steps: int,
    seed: int,
    device: str,
    torch_module,
    enable_offload: bool = True,
    progress_cb=None,
    prompt_embeds=None,
    negative_prompt_embeds=None,
    pooled_prompt_embeds=None,
    negative_pooled_prompt_embeds=None,
) -> Image.Image:
    """Attach IP-Adapter safely across diffusers versions and run ControlNet synthesis."""
    reporter = progress_cb or emit
    call_params = inspect.signature(pipe.__call__).parameters
    ip_ready = False

    if hasattr(pipe, "load_ip_adapter") and "ip_adapter_image" in call_params:
        try:
            load_kwargs = filter_supported_kwargs(
                pipe.load_ip_adapter,
                {
                    "subfolder": "",
                    "weight_name": "ip-adapter-plus_sdxl_vit-h.safetensors",
                    "image_encoder_folder": None,
                },
            )
            pipe.load_ip_adapter(ip_adapter_dir, **load_kwargs)
            if hasattr(pipe, "set_ip_adapter_scale"):
                pipe.set_ip_adapter_scale(0.55)
            ip_ready = True
        except Exception as exc:
            print(f"WARN: IP-Adapter skipped ({exc}); using ControlNet + quilted fabric Img2Img.", flush=True)
            if hasattr(pipe, "unload_ip_adapter"):
                try:
                    pipe.unload_ip_adapter()
                except Exception:
                    pass

    if ip_ready and hasattr(pipe, "encode_image"):
        offload_seq = str(getattr(pipe, "model_cpu_offload_seq", "") or "")
        if (not enable_offload or "image_encoder" not in offload_seq) and getattr(pipe, "image_encoder", None) is not None:
            orig_encode = pipe.encode_image
            exec_dev = torch_module.device(device) if hasattr(torch_module, "device") else device

            def _safe_encode(*args, **kwargs):
                pipe.image_encoder.to(device)
                fixed_args, fixed_kwargs = _coerce_device_call(orig_encode, args, dict(kwargs), exec_dev)
                try:
                    return orig_encode(*fixed_args, **fixed_kwargs)
                finally:
                    pipe.image_encoder.to("cpu")
                    if torch_module.cuda.is_available():
                        torch_module.cuda.empty_cache()

            pipe.encode_image = _safe_encode

    if enable_offload and device == "cuda":
        if hasattr(pipe, "enable_model_cpu_offload"):
            pipe.enable_model_cpu_offload()
        if hasattr(pipe, "enable_vae_slicing"):
            pipe.enable_vae_slicing()
    elif device == "cuda" and hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()

    generator = torch_module.Generator(device=device).manual_seed(int(seed))

    def _on_step(_pipe, step_idx: int, _timestep, kwargs):
        pct = 52 + int(((step_idx + 1) / total_steps) * 40)
        reporter(min(92, pct), f"Tailoring {garment_type} silhouette & fabric ({step_idx + 1}/{total_steps})...")
        return kwargs

    def _on_step_legacy(step_idx: int, _timestep, _latents):
        pct = 52 + int(((step_idx + 1) / total_steps) * 40)
        reporter(min(92, pct), f"Tailoring {garment_type} silhouette & fabric ({step_idx + 1}/{total_steps})...")

    base_kwargs = {
        "image": init_img,
        "control_image": control_image,
        "strength": 0.72 if ip_ready else 0.62,
        "controlnet_conditioning_scale": 0.68,
        "guidance_scale": 6.5,
        "num_inference_steps": total_steps,
        "generator": generator,
    }
    if (
        prompt_embeds is not None
        and negative_prompt_embeds is not None
        and "prompt_embeds" in call_params
    ):
        base_kwargs["prompt_embeds"] = prompt_embeds
        base_kwargs["negative_prompt_embeds"] = negative_prompt_embeds
        if pooled_prompt_embeds is not None and "pooled_prompt_embeds" in call_params:
            base_kwargs["pooled_prompt_embeds"] = pooled_prompt_embeds
        if negative_pooled_prompt_embeds is not None and "negative_pooled_prompt_embeds" in call_params:
            base_kwargs["negative_pooled_prompt_embeds"] = negative_pooled_prompt_embeds
    else:
        base_kwargs["prompt"] = prompt
        base_kwargs["negative_prompt"] = negative_prompt
    if "callback_on_step_end" in call_params:
        base_kwargs["callback_on_step_end"] = _on_step
    elif "callback" in call_params:
        base_kwargs["callback"] = _on_step_legacy
        if "callback_steps" in call_params:
            base_kwargs["callback_steps"] = 1

    if ip_ready and "ip_adapter_image" in call_params:
        base_kwargs["ip_adapter_image"] = source_pil.resize((512, 512), Image.LANCZOS)

    try:
        return pipe(**base_kwargs).images[0]
    except Exception as exc:
        if ip_ready and hasattr(pipe, "unload_ip_adapter"):
            print(
                f"WARN: IP-Adapter inference fallback ({exc}); retrying ControlNet + quilted fabric Img2Img.",
                flush=True,
            )
            pipe.unload_ip_adapter()
            base_kwargs.pop("ip_adapter_image", None)
            base_kwargs["strength"] = 0.62
            return pipe(**base_kwargs).images[0]
        raise


def run_inprocess_redesign(
    *,
    shared_pipe,
    sdxl_unet_dir: str,
    controlnet_dir: str,
    ip_adapter_dir: str,
    source_pil: Image.Image,
    garment_type: str,
    style_note: str,
    steps: int,
    seed: int,
    progress_cb=None,
    pipeline_cls=None,
    unet_cls=None,
    controlnet_cls=None,
    scheduler_cls=None,
    torch_module=None,
) -> Image.Image:
    """Run Cloth Redesign in-process using already-loaded CLIP/VAE from IDM-VTON (avoids unloading IDM-VTON)."""
    reporter = progress_cb or emit
    if torch_module is None:
        import torch as torch_module
    if (
        pipeline_cls is None
        or unet_cls is None
        or controlnet_cls is None
        or scheduler_cls is None
    ):
        from diffusers import (
            ControlNetModel,
            EulerDiscreteScheduler,
            StableDiffusionXLControlNetImg2ImgPipeline,
            UNet2DConditionModel,
        )

        pipeline_cls = pipeline_cls or StableDiffusionXLControlNetImg2ImgPipeline
        unet_cls = unet_cls or UNet2DConditionModel
        controlnet_cls = controlnet_cls or ControlNetModel
        scheduler_cls = scheduler_cls or EulerDiscreteScheduler
    from transformers import CLIPImageProcessor

    reporter(16, "Extracting seamless fabric texture & building target garment blueprint...")
    init_img, blueprint, prompt, negative_prompt = prepare_fabric_redesign_inputs(
        source_pil=source_pil,
        garment_type=garment_type,
        style_note=style_note,
    )

    device = "cuda" if torch_module.cuda.is_available() else "cpu"
    dtype = torch_module.float16 if device == "cuda" else torch_module.float32
    unet_root = Path(sdxl_unet_dir)
    unet_sub = "unet" if (unet_root / "unet").is_dir() else ""

    # Pre-encode prompts BEFORE loading SDXL UNet/ControlNet onto GPU (~1.6 GB lower peak VRAM + consistent CUDA tensors)
    prompt_embeds = None
    negative_prompt_embeds = None
    pooled_prompt_embeds = None
    negative_pooled_prompt_embeds = None
    if hasattr(shared_pipe, "encode_prompt") and "prompt_embeds" in inspect.signature(pipeline_cls.__call__).parameters:
        reporter(22, "Encoding garment redesign prompts on shared CLIP encoders...")
        exec_dev = torch_module.device(device) if hasattr(torch_module, "device") else device
        if getattr(shared_pipe, "text_encoder", None) is not None:
            shared_pipe.text_encoder.to(exec_dev)
        if getattr(shared_pipe, "text_encoder_2", None) is not None:
            shared_pipe.text_encoder_2.to(exec_dev)
        try:
            enc_kwargs = filter_supported_kwargs(
                shared_pipe.encode_prompt,
                {
                    "prompt": prompt,
                    "prompt_2": prompt,
                    "device": exec_dev,
                    "num_images_per_prompt": 1,
                    "do_classifier_free_guidance": True,
                    "negative_prompt": negative_prompt,
                    "negative_prompt_2": negative_prompt,
                },
            )
            encoded = shared_pipe.encode_prompt(**enc_kwargs)
            if isinstance(encoded, (tuple, list)) and len(encoded) >= 4:
                prompt_embeds = encoded[0].to(device=exec_dev, dtype=dtype)
                negative_prompt_embeds = encoded[1].to(device=exec_dev, dtype=dtype)
                pooled_prompt_embeds = encoded[2].to(device=exec_dev, dtype=dtype)
                negative_pooled_prompt_embeds = encoded[3].to(device=exec_dev, dtype=dtype)
        finally:
            if getattr(shared_pipe, "text_encoder", None) is not None:
                shared_pipe.text_encoder.to("cpu")
            if getattr(shared_pipe, "text_encoder_2", None) is not None:
                shared_pipe.text_encoder_2.to("cpu")
            if torch_module.cuda.is_available():
                torch_module.cuda.empty_cache()

    reporter(28, "Loading SDXL UNet & ControlNet Canny (reusing IDM-VTON encoders)...")
    unet = None
    controlnet = None
    redesign_pipe = None
    scheduler = scheduler_cls.from_config(shared_pipe.scheduler.config)
    feature_extractor = getattr(shared_pipe, "feature_extractor", None) or CLIPImageProcessor(
        size={"shortest_edge": 224},
        crop_size={"height": 224, "width": 224},
        do_resize=True,
        do_center_crop=True,
        do_normalize=True,
        image_mean=[0.48145466, 0.4578275, 0.40821073],
        image_std=[0.26862954, 0.26130258, 0.27577711],
    )

    try:
        unet = unet_cls.from_pretrained(
            str(unet_root),
            subfolder=unet_sub or None,
            torch_dtype=dtype,
            variant="fp16" if dtype == torch_module.float16 else None,
            use_safetensors=True,
            low_cpu_mem_usage=True,
        ).to(device)
        controlnet = controlnet_cls.from_pretrained(
            controlnet_dir,
            torch_dtype=dtype,
            variant="fp16"
            if (Path(controlnet_dir) / "diffusion_pytorch_model.fp16.safetensors").is_file()
            else None,
            use_safetensors=True,
            low_cpu_mem_usage=True,
        ).to(device)
        shared_pipe.vae.to(device)

        exec_dev = torch_module.device(device) if hasattr(torch_module, "device") else device
        pipe_cls_eff = pipeline_cls
        if device == "cuda" and isinstance(pipeline_cls, type):
            class _PinnedExecPipeline(pipeline_cls):
                @property
                def _execution_device(self):
                    return exec_dev

                @property
                def device(self):
                    return exec_dev

            pipe_cls_eff = _PinnedExecPipeline

        redesign_pipe = build_controlnet_img2img_pipeline(
            pipe_cls_eff,
            vae=shared_pipe.vae,
            text_encoder=shared_pipe.text_encoder,
            text_encoder_2=shared_pipe.text_encoder_2,
            tokenizer=shared_pipe.tokenizer,
            tokenizer_2=shared_pipe.tokenizer_2,
            unet=unet,
            controlnet=controlnet,
            scheduler=scheduler,
            feature_extractor=feature_extractor,
            image_encoder=shared_pipe.image_encoder,
        )

        # Fallback wrapper: coerce positional or keyword `device` safely if encode_prompt runs inside __call__
        if hasattr(redesign_pipe, "encode_prompt") and device == "cuda":
            orig_encode_prompt = redesign_pipe.encode_prompt

            def _safe_encode_prompt(*args, **kwargs):
                if getattr(redesign_pipe, "text_encoder", None) is not None:
                    redesign_pipe.text_encoder.to(exec_dev)
                if getattr(redesign_pipe, "text_encoder_2", None) is not None:
                    redesign_pipe.text_encoder_2.to(exec_dev)
                fixed_args, fixed_kwargs = _coerce_device_call(orig_encode_prompt, args, dict(kwargs), exec_dev)
                try:
                    return orig_encode_prompt(*fixed_args, **fixed_kwargs)
                finally:
                    if getattr(redesign_pipe, "text_encoder", None) is not None:
                        redesign_pipe.text_encoder.to("cpu")
                    if getattr(redesign_pipe, "text_encoder_2", None) is not None:
                        redesign_pipe.text_encoder_2.to("cpu")
                    if torch_module.cuda.is_available():
                        torch_module.cuda.empty_cache()

            redesign_pipe.encode_prompt = _safe_encode_prompt

        total_steps = max(18, min(50, int(steps)))
        reporter(48, f"Starting fast SDXL ControlNet synthesis ({total_steps} steps)...")
        result = run_controlnet_redesign_pipeline(
            redesign_pipe,
            ip_adapter_dir=ip_adapter_dir,
            prompt=prompt,
            negative_prompt=negative_prompt,
            init_img=init_img,
            control_image=blueprint.control_image,
            source_pil=source_pil,
            garment_type=garment_type,
            total_steps=total_steps,
            seed=seed,
            device=device,
            torch_module=torch_module,
            enable_offload=False,
            progress_cb=reporter,
            prompt_embeds=prompt_embeds,
            negative_prompt_embeds=negative_prompt_embeds,
            pooled_prompt_embeds=pooled_prompt_embeds,
            negative_pooled_prompt_embeds=negative_pooled_prompt_embeds,
        )
        reporter(95, "Polishing studio backdrop & saving redesigned garment...")
        return enforce_studio_background(result, blueprint)
    finally:
        for mod_name in ("text_encoder", "text_encoder_2", "image_encoder"):
            mod = getattr(shared_pipe, mod_name, None)
            if mod is not None:
                try:
                    mod.to("cpu")
                except Exception:
                    pass
        del redesign_pipe, unet, controlnet, scheduler
        gc.collect()
        if torch_module.cuda.is_available():
            torch_module.cuda.empty_cache()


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
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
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

    pipe = build_controlnet_img2img_pipeline(
        StableDiffusionXLControlNetImg2ImgPipeline,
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

    emit(46, "Preparing IP-Adapter Plus fabric texture & ControlNet guidance...")
    total_steps = max(18, min(50, int(steps)))
    emit(50, f"Starting SDXL ControlNet garment synthesis ({total_steps} steps)...")
    result = run_controlnet_redesign_pipeline(
        pipe,
        ip_adapter_dir=ip_adapter_dir,
        prompt=prompt,
        negative_prompt=negative_prompt,
        init_img=init_img,
        control_image=blueprint.control_image,
        source_pil=source_pil,
        garment_type=garment_type,
        total_steps=total_steps,
        seed=seed,
        device=device,
        torch_module=torch,
    )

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
