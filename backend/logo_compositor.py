"""Clean high-resolution logo & custom artwork compositing onto flat-lay garments."""

from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

VALID_LOGO_BLEND_MODES = ("normal", "fabric_blend", "puff")


def validate_logo_blend_mode(mode: str) -> str:
    clean = (mode or "fabric_blend").strip().lower()
    if clean not in VALID_LOGO_BLEND_MODES:
        raise ValueError(f"Unsupported blend_mode '{mode}'. Expected one of {VALID_LOGO_BLEND_MODES}.")
    return clean


def _remove_outer_white_background(logo_rgba: Image.Image) -> Image.Image:
    """
    Flood-fill bright neutral background connected to the outer border to transparent alpha
    while keeping interior white letters/graphics inside the logo completely intact.
    """
    arr = np.array(logo_rgba.convert("RGBA"), dtype=np.uint8)
    h, w = arr.shape[:2]
    if h < 4 or w < 4:
        return logo_rgba

    # Skip if image already uses meaningful transparency around edges
    border_alpha = np.concatenate([arr[0, :, 3], arr[-1, :, 3], arr[:, 0, 3], arr[:, -1, 3]])
    if float(np.mean(border_alpha < 30)) > 0.35:
        return Image.fromarray(arr, mode="RGBA")

    rgb = arr[:, :, :3]
    max_c = rgb.max(axis=2)
    min_c = rgb.min(axis=2)
    is_white_bg = ((max_c >= 236) & ((max_c - min_c) <= 24)).astype(np.uint8)

    # Flood-fill connected components from a 1px white border pad so all exterior white vanishes cleanly
    padded = np.pad(is_white_bg, 1, mode="constant", constant_values=1)
    ff_mask = np.zeros((padded.shape[0] + 2, padded.shape[1] + 2), dtype=np.uint8)
    cv2.floodFill(padded, ff_mask, (0, 0), 2)
    outer_bg = padded[1:-1, 1:-1] == 2

    if not np.any(outer_bg):
        return Image.fromarray(arr, mode="RGBA")

    alpha = arr[:, :, 3].astype(np.float32)
    alpha[outer_bg] = 0.0
    # Smooth 1.5px transition along the newly cut edge
    soft_alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    alpha = np.where(outer_bg, np.minimum(alpha, soft_alpha * 0.4), alpha)
    arr[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def _strip_detached_footer_banner(logo_rgba: Image.Image) -> Image.Image:
    """
    Strip detached stock-site attribution/watermark footer bars along the bottom edge
    (wide, thin solid horizontal strips separated below the artwork by a clean empty gap)
    so placing stock graphic PNGs on dresses doesn't add a black bar across the waist.
    """
    arr = np.array(logo_rgba.convert("RGBA"), dtype=np.uint8)
    h, w = arr.shape[:2]
    if h < 48 or w < 48:
        return logo_rgba

    opaque = arr[:, :, 3] > 20
    row_has_fg = opaque.sum(axis=1) > max(1, int(0.015 * w))
    if not np.any(row_has_fg):
        return logo_rgba

    min_gap_h = max(5, int(round(0.06 * h)))
    min_top_y = int(round(0.18 * h))

    # Find contiguous empty horizontal bands separating upper artwork from bottom footer strip
    gap_start = None
    candidate_cut = None
    for y in range(h):
        if not row_has_fg[y]:
            if gap_start is None:
                gap_start = y
        else:
            if gap_start is not None:
                gap_end = y
                if gap_start >= min_top_y and (gap_end - gap_start) >= min_gap_h and gap_end >= int(round(0.55 * h)):
                    candidate_cut = (gap_start, gap_end)
                gap_start = None

    if candidate_cut is None:
        return logo_rgba

    y_gap0, y_gap1 = candidate_cut
    bottom_opaque = opaque[y_gap1:, :]
    bottom_area = int(np.sum(bottom_opaque))
    upper_opaque = opaque[:y_gap0, :]
    upper_area = int(np.sum(upper_opaque))
    if bottom_area <= 0 or upper_area <= 0:
        return logo_rgba

    bys, bxs = np.where(bottom_opaque)
    bh = int(bys.max() - bys.min() + 1)
    bw = int(bxs.max() - bxs.min() + 1)
    uys, _ = np.where(upper_opaque)
    uh = int(uys.max() - uys.min() + 1) if uys.size else 0

    solidity = bottom_area / max(1, bh * bw)
    aspect = bw / max(1.0, float(bh))
    is_thin_footer = (
        (y_gap1 + int(bys.min())) >= int(round(0.72 * h))
        and bh <= max(32, int(round(0.16 * h)))
        and bw >= int(round(0.70 * w))
        and aspect >= 6.0
        and solidity >= 0.65
        and uh >= bh * 3
        and upper_area >= max(30, int(bottom_area * 0.25))
    )
    if not is_thin_footer:
        return logo_rgba

    cropped = Image.fromarray(arr[:y_gap0, :, :], mode="RGBA")
    box = cropped.getchannel("A").getbbox()
    return cropped.crop(box) if box is not None else cropped


def composite_logo_on_garment(
    *,
    garment_pil: Image.Image,
    logo_pil: Image.Image,
    x_norm: float = 0.5,
    y_norm: float = 0.36,
    scale_norm: float = 0.28,
    rotation_deg: float = 0.0,
    opacity: float = 0.96,
    remove_white_bg: bool = True,
    blend_mode: str = "fabric_blend",
) -> Image.Image:
    """Place, scale, rotate, and shade-blend a user design/logo onto a garment canvas."""
    mode = validate_logo_blend_mode(blend_mode)
    base_rgb = garment_pil.convert("RGB")
    bw, bh = base_rgb.size

    logo = logo_pil.convert("RGBA")
    if remove_white_bg:
        logo = _remove_outer_white_background(logo)

    # Crop tightly around non-transparent pixels so scale_norm matches visible artwork size
    alpha_box = logo.getchannel("A").getbbox()
    if alpha_box is not None:
        logo = logo.crop(alpha_box)
    if remove_white_bg:
        logo = _strip_detached_footer_banner(logo)

    clamped_scale = max(0.05, min(0.92, float(scale_norm)))
    target_w = max(8, int(round(bw * clamped_scale)))
    lw, lh = logo.size
    target_h = max(8, int(round(target_w * (lh / max(1, lw)))))
    logo_resized = logo.resize((target_w, target_h), Image.LANCZOS)

    clamped_rot = max(-45.0, min(45.0, float(rotation_deg)))
    if abs(clamped_rot) > 0.1:
        logo_resized = logo_resized.rotate(-clamped_rot, resample=Image.BICUBIC, expand=True)

    rw, rh = logo_resized.size
    cx = int(round(max(0.05, min(0.95, float(x_norm))) * bw))
    cy = int(round(max(0.05, min(0.95, float(y_norm))) * bh))
    x0 = cx - rw // 2
    y0 = cy - rh // 2

    # Clip destination ROI cleanly inside canvas bounds
    ix0, iy0 = max(0, x0), max(0, y0)
    ix1, iy1 = min(bw, x0 + rw), min(bh, y0 + rh)
    if ix1 <= ix0 or iy1 <= iy0:
        return base_rgb

    sx0, sy0 = ix0 - x0, iy0 - y0
    sx1, sy1 = sx0 + (ix1 - ix0), sy0 + (iy1 - iy0)

    canvas = np.array(base_rgb, dtype=np.float32)
    logo_arr = np.array(logo_resized, dtype=np.float32)[sy0:sy1, sx0:sx1]
    patch = canvas[iy0:iy1, ix0:ix1]

    alpha = (logo_arr[:, :, 3:4] / 255.0) * max(0.05, min(1.0, float(opacity)))
    logo_rgb = logo_arr[:, :, :3]

    if mode == "fabric_blend":
        # Modulate print brightness gently by garment folds & seams under the logo
        patch_luma = cv2.cvtColor(patch.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        med = max(25.0, float(np.median(patch_luma)))
        shade = np.clip((patch_luma / med) ** 0.55, 0.58, 1.12)[:, :, None]
        logo_rgb = np.clip(logo_rgb * shade, 0.0, 255.0)
    elif mode == "puff":
        # Subtle raised drop shadow + highlight rim for puff/embroidery print look
        alpha_full = (logo_arr[:, :, 3] / 255.0) * max(0.05, min(1.0, float(opacity)))
        shifted = np.zeros_like(alpha_full)
        dx, dy = min(3, max(1, bw // 300)), min(4, max(1, bh // 280))
        if dy < shifted.shape[0] and dx < shifted.shape[1]:
            shifted[dy:, dx:] = alpha_full[:-dy, :-dx]
        shadow_alpha = cv2.GaussianBlur(np.maximum(0.0, shifted - alpha_full * 0.7), (5, 5), 0)[:, :, None] * 0.42
        patch = patch * (1.0 - shadow_alpha)
        logo_rgb = np.clip(logo_rgb * 1.03, 0.0, 255.0)

    blended = logo_rgb * alpha + patch * (1.0 - alpha)
    canvas[iy0:iy1, ix0:ix1] = np.clip(blended, 0.0, 255.0)
    return Image.fromarray(canvas.astype(np.uint8), mode="RGB")
