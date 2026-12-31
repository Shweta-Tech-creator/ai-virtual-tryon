import os
import sys
import threading
from typing import Any

from config import CKPT_DIR, CORE_DIR, FASHN_CORE_DIR, settings
from hardware_check import check_hardware_compatibility


def _ensure_core_on_sys_path() -> None:
    core_str = str(CORE_DIR)
    if core_str not in sys.path:
        sys.path.append(core_str)


def _ensure_fashn_core_on_sys_path() -> None:
    fashn_str = str(FASHN_CORE_DIR)
    if fashn_str not in sys.path:
        sys.path.append(fashn_str)


def _release_cpu_memory() -> None:
    import ctypes
    import gc

    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass


class IDMVTONModelRegistry:
    """Singleton model manager loading IDM-VTON, VAE, SCHP, OpenPose & DensePose once on startup."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.gpu_lock = threading.Lock()
        self.pipe: Any = None
        self.unet: Any = None
        self.unet_encoder: Any = None
        self.parsing_model: Any = None
        self.openpose_model: Any = None
        self.densepose_bundle: dict[str, Any] | None = None
        self.fashn_pipe: Any = None
        self.fashn_loaded: bool = False
        self.fashn_load_error: str | None = None
        self.device: Any = None
        self.dtype: Any = None
        self.loaded: bool = False
        self.unloaded_for_fashn: bool = False
        self.load_error: str | None = None
        self.need_restart_cpu_offload: bool = False
        self.hardware_report: dict[str, Any] = check_hardware_compatibility()

    def refresh_hardware_status(self) -> dict[str, Any]:
        self.hardware_report = check_hardware_compatibility()
        return self.hardware_report

    def startup(self) -> None:
        with self._lock:
            report = self.refresh_hardware_status()
            if settings.preload_fashn_on_startup and report.get("fashn_ready"):
                try:
                    self._load_fashn_pipeline(on_gpu=not report["inference_ready"])
                except Exception as exc:
                    self.fashn_loaded = False
                    self.fashn_load_error = f"Failed to preload FASHN v1.5: {exc}"
            if not settings.preload_models_on_startup:
                self.load_error = "Startup preloading disabled via IDM_VTON_PRELOAD=false."
                return
            if not report["inference_ready"]:
                reasons = report["hardware"]["blocking_reasons"]
                self.load_error = " ".join(reasons)
                self.loaded = False
                return

            try:
                self._load_all_models(report["hardware"]["selected_device"])
                self.loaded = True
                self.load_error = None
            except Exception as exc:
                self.loaded = False
                self.load_error = f"Failed to load IDM-VTON checkpoints on startup: {exc}"

    def _load_all_models(self, selected_device: str) -> None:
        _ensure_core_on_sys_path()
        os.environ.setdefault("IDM_VTON_CKPT_DIR", str(CKPT_DIR))
        os.environ.setdefault("IDM_VTON_OPENPOSE_CKPT_DIR", str(CKPT_DIR / "openpose" / "ckpts"))
        os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
        if "inline" in os.environ.get("MPLBACKEND", "").lower():
            os.environ["MPLBACKEND"] = "Agg"
        os.environ.setdefault("MPLBACKEND", "Agg")

        import gc
        import huggingface_hub
        if not hasattr(huggingface_hub, "cached_download"):
            huggingface_hub.cached_download = huggingface_hub.hf_hub_download

        import torch
        from diffusers import AutoencoderKL
        from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection
        from detectron2.engine.defaults import DefaultPredictor

        import apply_net
        from preprocess.humanparsing.run_parsing import Parsing
        from preprocess.openpose.run_openpose import OpenPose
        from src.tryon_pipeline import StableDiffusionXLInpaintPipeline as TryonPipeline
        from src.unet_hacked_garmnet import UNet2DConditionModel as UNet2DConditionModel_ref
        from src.unet_hacked_tryon import UNet2DConditionModel
        from util.pipeline import quantize_4bit

        self.device = torch.device("cuda:0" if selected_device == "cuda" else selected_device)
        self.dtype = torch.float16
        use_fp8_quant = False
        if settings.load_mode in ("4bit", "8bit") and selected_device == "cuda":
            major, minor = torch.cuda.get_device_capability(0)
            use_fp8_quant = (major, minor) >= (8, 9)
        dtype_quantize = torch.float8_e4m3fn if use_fp8_quant else self.dtype

        if selected_device == "cuda":
            torch.backends.cudnn.allow_tf32 = False
            torch.backends.cuda.allow_tf32 = False

        # Load lightweight preprocessing models first before mapping large diffusion checkpoints
        # Call Parsing(0) with upstream single-arg signature; idm_vton_core/ckpt is symlinked to CKPT_DIR
        self.parsing_model = Parsing(0)
        self.openpose_model = OpenPose(0)
        self.openpose_model.preprocessor.body_estimation.model.to(self.device)

        densepose_device = "cuda" if selected_device == "cuda" else "cpu"
        args_apply = apply_net.create_argument_parser().parse_args(
            (
                "show",
                str(settings.densepose_config),
                str(settings.densepose_weights),
                "dp_segm",
                "-v",
                "--opts",
                "MODEL.DEVICE",
                densepose_device,
            )
        )
        cfg = apply_net.ShowAction.setup_config(
            args_apply.cfg,
            args_apply.model,
            args_apply,
            [],
        )
        predictor = DefaultPredictor(cfg)
        context = apply_net.ShowAction.create_context(args_apply, cfg)
        self.densepose_bundle = {"predictor": predictor, "context": context}
        _release_cpu_memory()

        model_source = (
            str(settings.local_idm_vton_dir)
            if settings.local_idm_vton_dir.exists()
            else settings.model_id
        )
        vae_source = (
            str(settings.local_vae_dir)
            if settings.local_vae_dir.exists()
            else settings.vae_model_id
        )

        # Memory-map large .bin checkpoints (e.g. unet) on CPU to prevent RAM OOM spikes
        orig_torch_load = torch.load

        def _mmap_torch_load(*args, **kwargs):
            if "mmap" not in kwargs and str(kwargs.get("map_location", "")) == "cpu":
                try:
                    return orig_torch_load(*args, mmap=True, **kwargs)
                except Exception:
                    return orig_torch_load(*args, **kwargs)
            return orig_torch_load(*args, **kwargs)

        torch.load = _mmap_torch_load
        try:
            # Load UNet_Encoder first and move straight to GPU so CPU RAM never holds both UNets at once
            self.unet_encoder = UNet2DConditionModel_ref.from_pretrained(
                model_source,
                subfolder="unet_encoder",
                torch_dtype=dtype_quantize,
                low_cpu_mem_usage=True,
            )
            if settings.load_mode == "4bit":
                quantize_4bit(self.unet_encoder)
            self.unet_encoder.requires_grad_(False)
            self.unet_encoder.to(self.device)
            _release_cpu_memory()

            self.unet = UNet2DConditionModel.from_pretrained(
                model_source,
                subfolder="unet",
                torch_dtype=dtype_quantize,
                low_cpu_mem_usage=True,
            )
            if settings.load_mode == "4bit":
                quantize_4bit(self.unet)
            self.unet.requires_grad_(False)
            # In 4bit mode (or full VRAM), move UNet onto GPU immediately so CPU RAM stays free
            if settings.load_mode == "4bit" or not (settings.low_vram and selected_device == "cuda"):
                self.unet.to(self.device)
            _release_cpu_memory()

            image_encoder = CLIPVisionModelWithProjection.from_pretrained(
                model_source,
                subfolder="image_encoder",
                torch_dtype=torch.float16,
                low_cpu_mem_usage=True,
            )
            image_encoder.requires_grad_(False)
            if settings.load_mode == "4bit" or not (settings.low_vram and selected_device == "cuda"):
                image_encoder.to(self.device)

            if settings.fixed_vae:
                vae = AutoencoderKL.from_pretrained(
                    vae_source,
                    torch_dtype=self.dtype,
                    low_cpu_mem_usage=True,
                )
            else:
                vae = AutoencoderKL.from_pretrained(
                    model_source,
                    subfolder="vae",
                    torch_dtype=self.dtype,
                    low_cpu_mem_usage=True,
                )
            vae.requires_grad_(False)
            if settings.load_mode == "4bit" or not (settings.low_vram and selected_device == "cuda"):
                vae.to(self.device)

            pipe = TryonPipeline.from_pretrained(
                model_source,
                unet=self.unet,
                torch_dtype=self.dtype,
                vae=vae,
                image_encoder=image_encoder,
                feature_extractor=CLIPImageProcessor(),
                low_cpu_mem_usage=True,
            )
        finally:
            torch.load = orig_torch_load

        if not hasattr(pipe, "unet_name"):
            pipe.unet_name = "unet"

        # Keep text_encoder & text_encoder_2 on CPU in fp16 when low_vram or 4bit so VRAM & Linear4bit stay optimal
        if not settings.low_vram and settings.load_mode != "4bit":
            pipe = pipe.to(self.device)
        pipe.unet_encoder = self.unet_encoder
        pipe.unet_encoder.to(self.device)

        if settings.low_vram and selected_device == "cuda" and settings.load_mode != "4bit":
            pipe.enable_model_cpu_offload()
            self.need_restart_cpu_offload = True

        self.pipe = pipe
        _release_cpu_memory()
        if selected_device == "cuda":
            torch.cuda.empty_cache()

    def _load_fashn_pipeline(self, on_gpu: bool = True) -> Any:
        import torch

        _ensure_fashn_core_on_sys_path()
        from fashn_vton import TryOnPipeline as FashnTryOnPipeline

        dtype_override = None
        if settings.fashn_dtype == "float16":
            dtype_override = torch.float16
        elif settings.fashn_dtype == "bfloat16":
            dtype_override = torch.bfloat16
        elif settings.fashn_dtype == "float32":
            dtype_override = torch.float32

        hp_source = (
            str(settings.local_fashn_parser_dir)
            if (settings.local_fashn_parser_dir / "model.safetensors").is_file()
            else settings.fashn_parser_model_id
        )
        device_str = "cuda" if (on_gpu and torch.cuda.is_available()) else "cpu"
        pipe = FashnTryOnPipeline(
            weights_dir=str(settings.local_fashn_dir),
            device=device_str,
            hp_model_id=hp_source,
            dtype_override=dtype_override,
        )
        self.fashn_pipe = pipe
        self.fashn_loaded = True
        self.fashn_load_error = None
        return pipe

    def _set_idm_movable_device(self, target_device: Any) -> None:
        if self.pipe is not None:
            for attr in ("image_encoder", "vae", "text_encoder", "text_encoder_2"):
                mod = getattr(self.pipe, attr, None)
                if mod is not None:
                    try:
                        mod.to(target_device)
                    except Exception:
                        pass
        if self.openpose_model is not None:
            try:
                self.openpose_model.preprocessor.body_estimation.model.to(target_device)
            except Exception:
                pass
        if self.densepose_bundle is not None:
            try:
                self.densepose_bundle["predictor"].model.to(target_device)
            except Exception:
                pass

    def _unload_idm_models(self) -> None:
        import torch

        self.pipe = None
        self.unet = None
        self.unet_encoder = None
        self.parsing_model = None
        self.openpose_model = None
        self.densepose_bundle = None
        self.loaded = False
        self.need_restart_cpu_offload = False
        self.unloaded_for_fashn = True
        _release_cpu_memory()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def _offload_fashn_to_cpu(self) -> None:
        import torch

        if self.fashn_pipe is None:
            return
        try:
            avail_gb = check_hardware_compatibility()["hardware"].get("available_ram_gb", 0.0)
        except Exception:
            avail_gb = 4.0

        # Keep in CPU RAM if headroom >= 2.5 GB for fast reuse; otherwise unload to avoid host OOM
        if avail_gb < 2.5:
            self.fashn_pipe = None
            self.fashn_loaded = False
        else:
            if getattr(self.fashn_pipe, "tryon_model", None) is not None:
                self.fashn_pipe.tryon_model.to("cpu")
            if getattr(self.fashn_pipe, "hp_model", None) is not None:
                self.fashn_pipe.hp_model.model.to("cpu")
                self.fashn_pipe.hp_model.device = "cpu"
        _release_cpu_memory()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def prepare_fashn_for_inference(self) -> Any:
        import torch

        report = self.refresh_hardware_status()
        if not report.get("fashn_ready"):
            raise RuntimeError(
                "FASHN VTON v1.5 weights are not available on this host. Run docker/download_checkpoints.sh on the GPU host."
            )
        if torch.cuda.is_available():
            # Free ~2 GB VRAM from movable IDM-VTON modules while FASHN pixel MMDiT runs
            if self.pipe is not None and not settings.low_vram:
                self._set_idm_movable_device("cpu")
            _release_cpu_memory()
            torch.cuda.empty_cache()

            free_bytes, _total_bytes = torch.cuda.mem_get_info()
            free_gb = free_bytes / (1024**3)
            # If <7.0 GiB free (e.g. 8-12 GB GPU or fragmented VRAM), temporarily unload IDM-VTON UNets
            if free_gb < 7.0 and self.pipe is not None:
                self._unload_idm_models()

        target = "cuda" if torch.cuda.is_available() else "cpu"
        if self.fashn_pipe is None:
            self._load_fashn_pipeline(on_gpu=(target == "cuda"))
        else:
            dtype = getattr(self.fashn_pipe, "inference_dtype", torch.float16 if target == "cuda" else torch.float32)
            self.fashn_pipe.tryon_model.to(target, dtype=dtype)
            # FashnHumanParser is moved to GPU inside pipeline.__call__ right before parsing
        return self.fashn_pipe

    def finish_fashn_inference(self) -> None:
        self._offload_fashn_to_cpu()

    def release_gpu_for_video_worker(self) -> None:
        """Free GPU VRAM and host RAM in uvicorn before spawning the isolated Wan 2.2 worker."""
        import torch

        self.fashn_pipe = None
        self.fashn_loaded = False
        if self.pipe is not None or self.loaded:
            self._unload_idm_models()
        _release_cpu_memory()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            try:
                torch.cuda.ipc_collect()
            except Exception:
                pass

    def prepare_redesign_environment(self) -> bool:
        """Free FASHN & move movable IDM modules to CPU; return True if IDM UNets can stay on GPU."""
        import torch

        self.fashn_pipe = None
        self.fashn_loaded = False
        if self.pipe is not None and self.loaded:
            self._set_idm_movable_device("cpu")
            if getattr(self.pipe, "text_encoder", None) is not None:
                try:
                    self.pipe.text_encoder.to("cpu")
                except Exception:
                    pass
            if getattr(self.pipe, "text_encoder_2", None) is not None:
                try:
                    self.pipe.text_encoder_2.to("cpu")
                except Exception:
                    pass

        _release_cpu_memory()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            try:
                free_bytes, _ = torch.cuda.mem_get_info()
                free_gb = free_bytes / (1024**3)
            except Exception:
                free_gb = 0.0
        else:
            free_gb = 0.0

        try:
            avail_ram_gb = self.refresh_hardware_status()["hardware"].get("available_ram_gb", 0.0)
        except Exception:
            avail_ram_gb = 0.0

        if (
            self.loaded
            and self.pipe is not None
            and torch.cuda.is_available()
            and free_gb >= 8.8
            and avail_ram_gb >= 3.5
        ):
            return True

        self.release_gpu_for_video_worker()
        return False

    def prepare_for_inference(self) -> None:
        _ensure_core_on_sys_path()
        from util.pipeline import restart_cpu_offload, torch_gc

        self._offload_fashn_to_cpu()
        torch_gc()
        if not self.loaded and self.unloaded_for_fashn:
            self.fashn_pipe = None
            self.fashn_loaded = False
            _release_cpu_memory()
            report = self.refresh_hardware_status()
            if report.get("inference_ready"):
                self._load_all_models(report["hardware"]["selected_device"])
                self.loaded = True
                self.unloaded_for_fashn = False
                self.load_error = None
                return
        if (not settings.low_vram or settings.load_mode == "4bit") and self.device is not None:
            # Restore movable modules after a prior FASHN or Cloth Redesign run
            self._set_idm_movable_device(self.device)
            if self.pipe is not None and self.device.type == "cuda":
                if getattr(self.pipe, "text_encoder", None) is not None:
                    self.pipe.text_encoder.to("cpu")
                if getattr(self.pipe, "text_encoder_2", None) is not None:
                    self.pipe.text_encoder_2.to("cpu")
        if (
            settings.low_vram
            and settings.load_mode != "4bit"
            and self.pipe is not None
            and self.device.type == "cuda"
        ):
            if not hasattr(self.pipe, "unet_name"):
                self.pipe.unet_name = "unet"
            if self.need_restart_cpu_offload:
                restart_cpu_offload(self.pipe, settings.load_mode)
            else:
                self.pipe.enable_model_cpu_offload()
                self.need_restart_cpu_offload = True


model_registry = IDMVTONModelRegistry()
