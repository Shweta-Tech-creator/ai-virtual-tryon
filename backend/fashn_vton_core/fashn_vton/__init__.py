"""FASHN VTON v1.5"""

__version__ = "1.5.0"

__all__ = [
    "TryOnPipeline",
    "PipelineOutput",
    "TryOnModel",
    "__version__",
]


def __getattr__(name: str):
    if name in ("TryOnPipeline", "PipelineOutput"):
        from .pipeline import PipelineOutput, TryOnPipeline

        return TryOnPipeline if name == "TryOnPipeline" else PipelineOutput
    if name == "TryOnModel":
        from .tryon_mmdit import TryOnModel

        return TryOnModel
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
