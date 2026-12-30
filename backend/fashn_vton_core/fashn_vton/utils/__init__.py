"""
Utility functions for FASHN VTON.

This package provides common utilities:
- Common Python helpers (exists, default, cast_tuple, compact)
- Model checkpoint loading
- Tensor operations and conversions
- Sampling schedules for Rectified Flow
- Pose keypoint utilities
- Logging setup
"""

from .common import cast_tuple, compact, default, exists
from .keypoints import get_dummy_dw_keypoints
from .logger import setup_logger

__all__ = [
    # Common helpers
    "exists",
    "default",
    "cast_tuple",
    "compact",
    # Checkpoint loading
    "load_checkpoint",
    # Tensor operations
    "numpy_to_torch",
    "unpack_images",
    "normalize_uint8_to_neg1_1",
    "tensor_to_pil",
    # Sampling
    "time_shift",
    "get_rf_schedule",
    # Pose
    "get_dummy_dw_keypoints",
    # Logging
    "setup_logger",
]


def __getattr__(name: str):
    if name == "load_checkpoint":
        from .checkpoint import load_checkpoint

        return load_checkpoint
    if name in ("get_rf_schedule", "time_shift"):
        from . import sampling

        return getattr(sampling, name)
    if name in ("normalize_uint8_to_neg1_1", "numpy_to_torch", "tensor_to_pil", "unpack_images"):
        from . import tensor

        return getattr(tensor, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
