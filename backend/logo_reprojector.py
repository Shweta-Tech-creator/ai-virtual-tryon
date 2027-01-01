"""Preserve crisp, pixel-exact garment logos & artwork across virtual try-on diffusion."""

from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image

from logo_compositor import _remove_outer_white_background, _strip_detached_footer_banner, validate_logo_blend_mode

VALID_PRESERVE_LOGO_MODES = ("auto", "true", "false")

# SCHP (IDM-VTON) label IDs matching idm_vton_core/utils_mask.py
_SCHP_TARGET_CLOTH = {
    "upper_body": (4, 7),
    "lower_body": (5, 6),
    "dresses": (4, 5, 6, 7),
}
_SCHP_HEAD_OCCLUDERS = (1, 2, 3, 11)
_SCHP_LIMB_OCCLUDERS = (9, 10, 14, 15, 16)

# FASHN Human Parser label IDs matching fashn_human_parser/labels.py
_FASHN_TARGET_CLOTH = {
    "upper_body": (3, 4),
    "lower_body": (5, 6),
    "dresses": (3, 4, 5, 6),
}
_FASHN_HEAD_OCCLUDERS = (1, 2, 9, 11)
_FASHN_LIMB_OCCLUDERS = (8, 12, 13, 15)


def validate_preserve_logo_mode(mode: str | None) -> str:
    clean = (mode or "auto").strip().lower()
    if clean not in VALID_PRESERVE_LOGO_MODES:
        raise ValueError(
            f"Unsupported preserve_logo '{mode}'. Expected one of {VALID_PRESERVE_LOGO_MODES}."
        )
    return clean


def prepare_crisp_logo_rgba(logo_pil: Image.Image, remove_white_bg: bool = True) -> Image.Image:
    """Prepare cropped full-resolution RGBA logo matching Studio compositor alpha rules."""
    logo = logo_pil.convert("RGBA")
    if remove_white_bg:
        logo = _remove_outer_white_background(logo)
    alpha_box = logo.getchannel("A").getbbox()
    if alpha_box is not None:
        logo = logo.crop(alpha_box)
    if remove_white_bg:
        logo = _strip_detached_footer_banner(logo)
    return logo


def _segment_flat_garment_foreground(garment_rgb: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Segment the flat garment silhouette away from studio background."""
    h, w = garment_rgb.shape[:2]
    b = max(4, min(14, min(h, w) // 24))
    border_pixels = np.concatenate(
        [
            garment_rgb[:b, :, :].reshape(-1, 3),
            garment_rgb[-b:, :, :].reshape(-1, 3),
            garment_rgb[:, :b, :].reshape(-1, 3),
            garment_rgb[:, -b:, :].reshape(-1, 3),
        ],
        axis=0,
    )
    bg_rgb = np.median(border_pixels.astype(np.float32), axis=0)
    diff = np.max(np.abs(garment_rgb.astype(np.float32) - bg_rgb), axis=2)
    fg = (diff > 18.0).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))

    fg_ratio = float(np.mean(fg > 0))
    if fg_ratio < 0.04 or fg_ratio > 0.96:
        full = np.ones((h, w), dtype=np.uint8)
        return full, (0, 0, w, h)

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    if num_labels <= 1:
        return fg, (0, 0, w, h)
    best_lbl = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    main_fg = (labels == best_lbl).astype(np.uint8)
    x = int(stats[best_lbl, cv2.CC_STAT_LEFT])
    y = int(stats[best_lbl, cv2.CC_STAT_TOP])
    bw = int(stats[best_lbl, cv2.CC_STAT_WIDTH])
    bh = int(stats[best_lbl, cv2.CC_STAT_HEIGHT])
    return main_fg, (x, y, x + bw, y + bh)


def _measure_flat_torso_reference(
    fg_mask: np.ndarray,
    bbox: tuple[int, int, int, int],
    category: str,
) -> tuple[float, float, float, float]:
    """
    Locate flat garment chest/waist anchor `(g_cx, y_top_anchor, torso_w, torso_h)`,
    skipping tall hoodie hoods above shoulder width so chest vertical ratios stay aligned.
    """
    gx0, gy0, gx1, gy1 = bbox
    gw = max(1, gx1 - gx0)
    gh = max(1, gy1 - gy0)
    g_cx = 0.5 * (gx0 + gx1)

    row_widths = fg_mask[gy0:gy1, gx0:gx1].sum(axis=1).astype(np.float32)
    p_ref_w = float(np.percentile(row_widths, 92)) if row_widths.size else float(gw)

    y_sh_flat = float(gy0)
    if category == "upper_body" and p_ref_w > 10:
        # Locate true shoulder transition (~66% of garment width) so tall hoodie hoods above shoulders are skipped.
        # Dresses start directly at shoulder straps/neckline gy0 (avoid jumping down onto wide cap sleeves).
        sh_candidates = np.where(row_widths[: max(1, int(0.68 * gh))] >= 0.66 * p_ref_w)[0]
        if sh_candidates.size > 0:
            y_sh_flat = float(gy0 + int(sh_candidates[0]))

    sample_y0 = int(round(min(gy1 - 1, y_sh_flat + 0.08 * gh)))
    sample_y1 = int(round(min(gy1, y_sh_flat + (0.28 * gh if category == "dresses" else 0.40 * gh))))
    central_widths = []
    cx_int = int(round(g_cx))
    for r in range(max(gy0, sample_y0), max(gy0 + 1, sample_y1)):
        cols = np.where(fg_mask[r, gx0:gx1] > 0)[0] + gx0
        if cols.size < 4:
            continue
        gaps = np.where(np.diff(cols) > max(4, gw // 40))[0]
        if gaps.size == 0:
            span = float(cols[-1] - cols[0] + 1)
        else:
            splits = np.split(cols, gaps + 1)
            mid_runs = [run for run in splits if run[0] <= cx_int <= run[-1]]
            run = mid_runs[0] if mid_runs else max(splits, key=len)
            span = float(run[-1] - run[0] + 1)
        central_widths.append(span)

    if central_widths:
        raw_med = float(np.median(central_widths))
        torso_w = min(raw_med, float(gw) * 0.80) if raw_med > gw * 0.88 else raw_med
    else:
        torso_w = float(gw) * 0.72

    torso_w = max(16.0, torso_w)
    if category == "dresses":
        # Match shoulder-to-hip anatomical vertical span so dress chest/waist ratios align with worn keypoints.
        torso_h = max(torso_w * 1.25, min(float(gy1) - y_sh_flat, max(torso_w * 1.48, 0.44 * float(gh))))
    else:
        torso_h = max(torso_w * 1.15, float(gy1) - y_sh_flat)
    return g_cx, y_sh_flat, torso_w, torso_h


def extract_isolated_flat_emblem(
    garment_pil: Image.Image,
    category: str = "upper_body",
) -> tuple[Image.Image, float, float, float] | None:
    """
    Conservative detector for a standalone crisp emblem/badge already baked onto a quiet
    flat-lay garment (used in preserve_logo='auto' when no separate logo_image was attached).
    Returns `(logo_rgba, x_norm, y_norm, scale_norm)` or `None` for plain/patterned clothing.
    """
    rgb = np.array(garment_pil.convert("RGB"), dtype=np.uint8)
    h, w = rgb.shape[:2]
    if h < 64 or w < 64:
        return None

    fg_mask, (gx0, gy0, gx1, gy1) = _segment_flat_garment_foreground(rgb)
    fg_area = int(np.sum(fg_mask > 0))
    if fg_area < 0.08 * h * w:
        return None

    gw = max(1, gx1 - gx0)
    gh = max(1, gy1 - gy0)
    g_cx, y_sh_flat, torso_w, _ = _measure_flat_torso_reference(fg_mask, (gx0, gy0, gx1, gy1), category)

    eroded_fg = cv2.erode(fg_mask, np.ones((15, 15), np.uint8), iterations=1)
    if np.sum(eroded_fg > 0) < 0.05 * h * w:
        eroded_fg = fg_mask

    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    torso_region = eroded_fg.copy()
    if category in ("upper_body", "dresses") and y_sh_flat > gy0 + 0.05 * gh:
        torso_region[: int(round(max(0, y_sh_flat - 0.03 * gh))), :] = 0

    interior_vals = lab[torso_region > 0]
    if interior_vals.shape[0] < 200:
        return None

    med_lab = np.median(interior_vals, axis=0)
    dE = np.linalg.norm(lab - med_lab, axis=2)
    dE_fg = dE[torso_region > 0]
    med_dE = float(np.median(dE_fg))
    if med_dE > 15.0:
        return None

    mad_dE = float(np.median(np.abs(dE_fg - med_dE)))
    thresh = max(30.0, 3.0 * mad_dE + med_dE)
    outlier = ((dE > thresh) & (torso_region > 0)).astype(np.uint8)
    outlier = cv2.morphologyEx(outlier, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))

    outlier_ratio = float(np.sum(outlier > 0)) / max(1, int(np.sum(torso_region > 0)))
    if outlier_ratio < 0.006 or outlier_ratio > 0.36:
        return None

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    gx_sob = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy_sob = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad_mag = cv2.magnitude(gx_sob, gy_sob)
    bg_grad = float(np.median(grad_mag[(torso_region > 0) & (outlier == 0)])) if np.any((torso_region > 0) & (outlier == 0)) else 5.0

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(outlier, connectivity=8)
    if num_labels <= 1:
        return None

    candidates = []
    for lbl in range(1, num_labels):
        cx0 = int(stats[lbl, cv2.CC_STAT_LEFT])
        cy0 = int(stats[lbl, cv2.CC_STAT_TOP])
        cw = int(stats[lbl, cv2.CC_STAT_WIDTH])
        ch = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        if area < max(100, int(0.0018 * fg_area)):
            continue
        if cw < 0.045 * torso_w or cw > 0.68 * gw or ch < 0.03 * gh or ch > 0.48 * gh:
            continue
        aspect = cw / max(1.0, float(ch))
        if aspect < 0.30 or aspect > 3.6:
            continue
        comp_cx = (cx0 + 0.5 * cw) / w
        # Exclude hood openings / centered collar interior tags touching the upper neckline boundary
        if cy0 <= y_sh_flat + 0.06 * gh and abs(comp_cx - (g_cx / w)) < 0.14:
            continue
        comp_mask = labels == lbl
        mean_dE = float(np.mean(dE[comp_mask]))
        mean_grad = float(np.mean(grad_mag[comp_mask]))
        if mean_dE < 34.0 or mean_grad < max(14.0, bg_grad * 1.45):
            continue
        # Rank by crispness (edge energy * color contrast * sqrt(area)) so printed logos beat soft cloth shadows
        salience = mean_grad * mean_dE * math.sqrt(float(area))
        candidates.append((salience, lbl, area, (cx0, cy0, cw, ch)))

    if not candidates:
        return None

    candidates.sort(reverse=True)
    best_sal, best_lbl, best_area, (bx, by, bw, bh) = candidates[0]
    total_sal = sum(c[0] for c in candidates[:4])
    if best_sal < 0.58 * max(1.0, total_sal):
        return None

    crop_comp_full = (labels[by : by + bh, bx : bx + bw] == best_lbl).astype(np.uint8)
    solidity = float(np.sum(crop_comp_full > 0)) / max(1, crop_comp_full.size)

    if solidity >= 0.72:
        # Tight crop on solid rectangular/square badge: trim mixed JPEG/cloth transition rows
        tx0, ty0, tx1, ty1 = bx, by, bx + bw, by + bh
        core_dE = float(np.median(dE[labels == best_lbl]))
        edge_thresh = max(48.0, core_dE * 0.62)
        for _ in range(3):
            if (tx1 - tx0) > 16 and float(np.percentile(dE[ty0:ty1, tx0], 50)) < edge_thresh:
                tx0 += 1
            if (tx1 - tx0) > 16 and float(np.percentile(dE[ty0:ty1, tx1 - 1], 50)) < edge_thresh:
                tx1 -= 1
            if (ty1 - ty0) > 16 and float(np.percentile(dE[ty0, tx0:tx1], 50)) < edge_thresh:
                ty0 += 1
            if (ty1 - ty0) > 16 and float(np.percentile(dE[ty1 - 1, tx0:tx1], 50)) < edge_thresh:
                ty1 -= 1
        px0, py0, px1, py1 = tx0, ty0, tx1, ty1
        crop_rgb = rgb[py0:py1, px0:px1]
        alpha = np.full(crop_rgb.shape[:2], 255, dtype=np.uint8)
        alpha[0, :] = 210
        alpha[-1, :] = 210
        alpha[:, 0] = 210
        alpha[:, -1] = 210
    else:
        px0 = max(0, bx - 1)
        py0 = max(0, by - 1)
        px1 = min(w, bx + bw + 1)
        py1 = min(h, by + bh + 1)
        crop_rgb = rgb[py0:py1, px0:px1]
        crop_comp = (labels[py0:py1, px0:px1] == best_lbl).astype(np.uint8)
        padded = np.pad(crop_comp, 1, mode="constant", constant_values=0)
        ff = np.zeros((padded.shape[0] + 2, padded.shape[1] + 2), dtype=np.uint8)
        cv2.floodFill(padded, ff, (0, 0), 2)
        filled = ((padded[1:-1, 1:-1] != 2) | (crop_comp > 0)).astype(np.uint8) * 255
        alpha = cv2.GaussianBlur(filled.astype(np.float32), (3, 3), 0).clip(0, 255).astype(np.uint8)

    rgba = np.dstack([crop_rgb, alpha])
    logo_rgba = Image.fromarray(rgba, mode="RGBA")
    x_norm = ((px0 + px1) * 0.5) / float(w)
    y_norm = ((py0 + py1) * 0.5) / float(h)
    scale_norm = float(px1 - px0) / float(w)
    return logo_rgba, x_norm, y_norm, scale_norm


def _hole_fill_binary(mask_u8: np.ndarray) -> np.ndarray:
    if mask_u8.size == 0:
        return mask_u8
    padded = np.pad((mask_u8 > 0).astype(np.uint8), 1, mode="constant", constant_values=0)
    ff = np.zeros((padded.shape[0] + 2, padded.shape[1] + 2), dtype=np.uint8)
    cv2.floodFill(padded, ff, (0, 0), 2)
    return ((padded[1:-1, 1:-1] != 2) | (mask_u8 > 0)).astype(np.uint8) * 255


def _build_wearable_and_occluder_masks(
    parse_map: Image.Image | np.ndarray | None,
    category: str,
    width: int,
    height: int,
    schema: str,
    shoulder_top_y: float | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build `cloth_mask` (bool) and `occluder_mask` (bool) on the generated image.
    Hole-fills inside the torso silhouette so printed chest portraits/crests aren't
    falsely masked out by parsing mislabels, while preserving real hair/hands/arms/faces.
    """
    if parse_map is None:
        return np.ones((height, width), dtype=bool), np.zeros((height, width), dtype=bool)

    if isinstance(parse_map, Image.Image):
        arr = np.array(parse_map.resize((width, height), Image.NEAREST))
    else:
        arr = np.asarray(parse_map)
        if arr.shape[:2] != (height, width):
            arr = cv2.resize(arr.astype(np.int32), (width, height), interpolation=cv2.INTER_NEAREST)

    if schema == "fashn":
        target_ids = _FASHN_TARGET_CLOTH.get(category, (3, 4))
        head_ids = _FASHN_HEAD_OCCLUDERS
        limb_ids = _FASHN_LIMB_OCCLUDERS + ((3,) if category == "lower_body" else ())
    else:
        target_ids = _SCHP_TARGET_CLOTH.get(category, (4, 7))
        head_ids = _SCHP_HEAD_OCCLUDERS
        limb_ids = _SCHP_LIMB_OCCLUDERS + ((4,) if category == "lower_body" else ())

    raw_cloth = np.isin(arr, target_ids).astype(np.uint8) * 255
    if not np.any(raw_cloth):
        return np.ones((height, width), dtype=bool), np.zeros((height, width), dtype=bool)

    closed_cloth = cv2.morphologyEx(raw_cloth, cv2.MORPH_CLOSE, np.ones((23, 23), np.uint8))
    filled_cloth = _hole_fill_binary(closed_cloth) > 0

    occluders = np.isin(arr, limb_ids)
    head_mask = np.isin(arr, head_ids).astype(np.uint8)
    if np.any(head_mask):
        num_h, lbl_h, st_h, _ = cv2.connectedComponentsWithStats(head_mask, connectivity=8)
        y_cutoff = shoulder_top_y if shoulder_top_y is not None else height * 0.28
        for idx in range(1, num_h):
            comp = lbl_h == idx
            top_y = float(st_h[idx, cv2.CC_STAT_TOP])
            outside_frac = float(np.mean(~filled_cloth[comp]))
            if top_y < y_cutoff or outside_frac > 0.22:
                occluders |= comp

    cloth_mask = filled_cloth & (~occluders)
    return cloth_mask, occluders


def _estimate_logo_geometry(
    *,
    garment_rgb: np.ndarray,
    logo_w_src: int,
    logo_h_src: int,
    x_norm: float,
    y_norm: float,
    scale_norm: float,
    rotation_deg: float,
    category: str,
    width_m: int,
    height_m: int,
    keypoints: dict | None,
    cloth_mask: np.ndarray,
) -> dict[str, float]:
    """Compute anatomical estimate `(cx, cy, w, h, angle_cw, torso_w, torso_h)` on worn image."""
    gh_img, gw_img = garment_rgb.shape[:2]
    fg_flat, flat_bbox = _segment_flat_garment_foreground(garment_rgb)
    gx0, gy0, gx1, gy1 = flat_bbox
    g_cx, y_sh_flat, torso_w_flat, torso_h_flat = _measure_flat_torso_reference(
        fg_flat, flat_bbox, category
    )

    cx_flat = float(max(0.05, min(0.95, x_norm))) * gw_img
    cy_flat = float(max(0.05, min(0.95, y_norm))) * gh_img
    logo_w_flat = max(8.0, gw_img * float(max(0.05, min(0.92, scale_norm))))

    u_off = (cx_flat - g_cx) / max(1.0, torso_w_flat)
    v_off = (cy_flat - y_sh_flat) / max(1.0, torso_h_flat)
    scale_rel = logo_w_flat / max(1.0, torso_w_flat)
    aspect_lh = logo_h_src / max(1.0, float(logo_w_src))

    ys_m, xs_m = np.where(cloth_mask)
    if ys_m.size > 0:
        mx0, my0, mx1, my1 = int(xs_m.min()), int(ys_m.min()), int(xs_m.max() + 1), int(ys_m.max() + 1)
    else:
        mx0, my0, mx1, my1 = 0, 0, width_m, height_m
    mw = max(24.0, float(mx1 - mx0))
    mh = max(24.0, float(my1 - my0))

    roll_cw = 0.0
    if keypoints and category in ("upper_body", "dresses"):
        pose_raw = keypoints.get("pose_keypoints_2d") or []
        if len(pose_raw) >= 16:
            pts = np.array(pose_raw, dtype=np.float32).reshape(-1, 2)
            sr, sl = pts[2], pts[5]
            if sr[0] > 1 and sr[1] > 1 and sl[0] > 1 and sl[1] > 1:
                sx = width_m / 384.0
                sy = height_m / 512.0
                sr_x, sr_y = float(sr[0] * sx), float(sr[1] * sy)
                sl_x, sl_y = float(sl[0] * sx), float(sl[1] * sy)
                dx, dy = sl_x - sr_x, sl_y - sr_y
                sh_dist = math.hypot(dx, dy)
                if sh_dist >= 24.0:
                    sh_cx = 0.5 * (sr_x + sl_x)
                    sh_cy = 0.5 * (sr_y + sl_y)
                    if dx > 10.0:
                        roll_cw = float(np.clip(math.degrees(math.atan2(dy, dx)), -22.0, 22.0))

                    chest_y = int(round(np.clip(sh_cy + 0.28 * sh_dist, 0, height_m - 1)))
                    chest_cols = np.where(cloth_mask[chest_y])[0]
                    cloth_chest_w = float(chest_cols[-1] - chest_cols[0] + 1) if chest_cols.size >= 8 else sh_dist * 1.22
                    torso_w_m = 0.55 * (1.20 * sh_dist) + 0.45 * min(cloth_chest_w, 1.45 * sh_dist)

                    hip_y_vals = []
                    if len(pts) >= 12:
                        for hip_idx in (8, 11):
                            if pts[hip_idx][0] > 1 and pts[hip_idx][1] > 1:
                                hip_y_vals.append(float(pts[hip_idx][1] * sy))
                    if hip_y_vals:
                        torso_h_m = max(torso_w_m * 1.10, (sum(hip_y_vals) / len(hip_y_vals)) - sh_cy)
                    else:
                        torso_h_m = max(torso_w_m * 1.24, float(my1) - sh_cy)

                    rad = math.radians(roll_cw)
                    est_cx = sh_cx + u_off * torso_w_m * math.cos(rad) - v_off * torso_h_m * math.sin(rad)
                    est_cy = sh_cy + u_off * torso_w_m * math.sin(rad) + v_off * torso_h_m * math.cos(rad)
                    est_w = float(np.clip(scale_rel * torso_w_m, 16.0, 0.85 * width_m))
                    return {
                        "cx": est_cx,
                        "cy": est_cy,
                        "w": est_w,
                        "h": est_w * aspect_lh,
                        "angle_cw": float(rotation_deg) + roll_cw,
                        "torso_w": torso_w_m,
                        "torso_h": torso_h_m,
                    }

    gw_f = max(16.0, float(gx1 - gx0))
    rel_box_x = (cx_flat - gx0) / gw_f
    rel_box_y = (cy_flat - y_sh_flat) / max(16.0, float(gy1) - y_sh_flat)

    # For flared dresses without keypoints, measure worn bodice center & width instead of widest hem
    bodice_w = mw
    bodice_cx = mx0 + 0.5 * mw
    if category == "dresses" and mh >= 40:
        row_spans = []
        row_centers = []
        r0 = int(round(my0 + 0.14 * mh))
        r1 = int(round(min(height_m, my0 + 0.44 * mh)))
        for ry in range(max(0, r0), max(1, r1)):
            cols = np.where(cloth_mask[ry])[0]
            if cols.size >= 6:
                row_spans.append(float(cols[-1] - cols[0] + 1))
                row_centers.append(0.5 * (cols[0] + cols[-1]))
        if row_spans:
            bodice_w = float(np.median(row_spans))
            bodice_cx = float(np.median(row_centers))

    torso_w_m = 0.72 * bodice_w if category != "dresses" else bodice_w
    torso_h_m = mh
    est_cx = (bodice_cx + u_off * bodice_w) if category == "dresses" else (mx0 + rel_box_x * mw)
    est_cy = my0 + rel_box_y * mh
    scale_denom = torso_w_flat if category == "dresses" else gw_f
    scale_num = bodice_w if category == "dresses" else mw
    est_w = float(np.clip((logo_w_flat / max(16.0, scale_denom)) * scale_num, 14.0, 0.85 * width_m))
    return {
        "cx": est_cx,
        "cy": est_cy,
        "w": est_w,
        "h": est_w * aspect_lh,
        "angle_cw": float(rotation_deg),
        "torso_w": torso_w_m,
        "torso_h": torso_h_m,
    }


def _render_template_for_match(
    logo_rgba_arr: np.ndarray,
    bg_rgb: np.ndarray,
    target_w: int,
    target_h: int,
    angle_cw: float,
    opacity: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Render rotated logo template over local cloth RGB so transparent edges don't create false borders."""
    target_w = max(8, target_w)
    target_h = max(8, target_h)
    interp = cv2.INTER_AREA if target_w < logo_rgba_arr.shape[1] else cv2.INTER_LINEAR
    resized = cv2.resize(logo_rgba_arr, (target_w, target_h), interpolation=interp)

    if abs(angle_cw) > 0.25:
        rad = abs(math.radians(angle_cw))
        bw = int(math.ceil(target_w * math.cos(rad) + target_h * math.sin(rad))) + 2
        bh = int(math.ceil(target_w * math.sin(rad) + target_h * math.cos(rad))) + 2
        M = cv2.getRotationMatrix2D((target_w * 0.5, target_h * 0.5), -angle_cw, 1.0)
        M[0, 2] += (bw - target_w) * 0.5
        M[1, 2] += (bh - target_h) * 0.5
        resized = cv2.warpAffine(
            resized,
            M,
            (bw, bh),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(0, 0, 0, 0),
        )

    alpha = (resized[:, :, 3:4].astype(np.float32) / 255.0) * float(np.clip(opacity, 0.1, 1.0))
    rgb = resized[:, :, :3].astype(np.float32) * alpha + bg_rgb.reshape(1, 1, 3) * (1.0 - alpha)
    gray = cv2.cvtColor(np.clip(rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    grad = cv2.magnitude(
        cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3),
        cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3),
    )
    return rgb.astype(np.float32), grad


def _ncc_multichannel(roi_rgb: np.ndarray, tpl_rgb: np.ndarray) -> np.ndarray:
    scores = None
    for c in range(3):
        m = cv2.matchTemplate(roi_rgb[:, :, c], tpl_rgb[:, :, c], cv2.TM_CCOEFF_NORMED)
        scores = m if scores is None else (scores + m)
    return scores / 3.0


def _build_affine_from_center(
    src_w: int,
    src_h: int,
    dst_cx: float,
    dst_cy: float,
    dst_w: float,
    dst_h: float,
    angle_cw: float,
) -> np.ndarray:
    """Return 2x3 float32 affine matrix mapping `(src_w, src_h)` -> destination `(dst_cx, dst_cy)`."""
    sx = dst_w / max(1.0, float(src_w))
    sy = dst_h / max(1.0, float(src_h))
    rad = math.radians(angle_cw)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    a00 = sx * cos_a
    a01 = -sy * sin_a
    a10 = sx * sin_a
    a11 = sy * cos_a
    scx, scy = src_w * 0.5, src_h * 0.5
    tx = dst_cx - (a00 * scx + a01 * scy)
    ty = dst_cy - (a10 * scx + a11 * scy)
    return np.array([[a00, a01, tx], [a10, a11, ty]], dtype=np.float32)


def _locate_rendered_logo(
    *,
    gen_rgb: np.ndarray,
    logo_rgba_arr: np.ndarray,
    cloth_mask: np.ndarray,
    est: dict[str, float],
    opacity: float,
) -> tuple[np.ndarray, float, tuple[int, int, int, int]]:
    """
    Coarse-to-fine multi-scale/angle/aspect template alignment + guarded ECC refinement
    against diffusion's rendered badge. Returns `(M_2x3, match_score, rendered_box)`.
    """
    H, W = gen_rgb.shape[:2]
    src_h, src_w = logo_rgba_arr.shape[:2]

    cloth_pixels = gen_rgb[cloth_mask]
    if cloth_pixels.shape[0] > 50:
        local_bg = np.median(cloth_pixels.astype(np.float32), axis=0)
    else:
        local_bg = np.array([200.0, 200.0, 200.0], dtype=np.float32)

    est_cx = float(np.clip(est["cx"], 12.0, W - 12.0))
    est_cy = float(np.clip(est["cy"], 12.0, H - 12.0))
    est_w = float(est["w"])
    est_h = float(est["h"])
    base_angle = float(est["angle_cw"])

    rad_x = max(est_w * 2.0, est["torso_w"] * 0.45, W * 0.28)
    rad_y = max(est_h * 2.0, est["torso_h"] * 0.40, H * 0.26)
    rx0 = max(0, int(round(est_cx - rad_x)))
    ry0 = max(0, int(round(est_cy - rad_y)))
    rx1 = min(W, int(round(est_cx + rad_x)))
    ry1 = min(H, int(round(est_cy + rad_y)))

    roi_w = rx1 - rx0
    roi_h = ry1 - ry0
    if roi_w < 24 or roi_h < 24:
        M_fallback = _build_affine_from_center(src_w, src_h, est_cx, est_cy, est_w, est_h, base_angle)
        box = (
            max(0, int(est_cx - est_w * 0.5)),
            max(0, int(est_cy - est_h * 0.5)),
            min(W, int(est_cx + est_w * 0.5)),
            min(H, int(est_cy + est_h * 0.5)),
        )
        return M_fallback, 0.0, box

    pyr = min(1.0, 440.0 / max(W, H))
    roi_patch = gen_rgb[ry0:ry1, rx0:rx1]
    ds_w = max(24, int(round(roi_w * pyr)))
    ds_h = max(24, int(round(roi_h * pyr)))
    roi_ds = cv2.resize(roi_patch, (ds_w, ds_h), interpolation=cv2.INTER_AREA).astype(np.float32)
    roi_gray = cv2.cvtColor(roi_ds.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    roi_grad = cv2.magnitude(
        cv2.Sobel(roi_gray, cv2.CV_32F, 1, 0, ksize=3),
        cv2.Sobel(roi_gray, cv2.CV_32F, 0, 1, ksize=3),
    )
    cloth_ds = cv2.resize(
        cloth_mask[ry0:ry1, rx0:rx1].astype(np.uint8), (ds_w, ds_h), interpolation=cv2.INTER_NEAREST
    ) > 0

    best_score = -1.0
    best_params = (est_cx, est_cy, est_w, est_h, base_angle)

    def _eval_candidate(cand_w_full: float, cand_h_full: float, cand_angle: float) -> None:
        nonlocal best_score, best_params
        tw = max(8, int(round(cand_w_full * pyr)))
        th = max(8, int(round(cand_h_full * pyr)))
        if tw >= ds_w - 2 or th >= ds_h - 2:
            return
        tpl_rgb, tpl_grad = _render_template_for_match(
            logo_rgba_arr, local_bg, tw, th, cand_angle, opacity
        )
        bh, bw = tpl_rgb.shape[:2]
        if bw >= ds_w - 1 or bh >= ds_h - 1 or float(np.std(tpl_rgb)) < 1.5:
            return

        ncc_c = _ncc_multichannel(roi_ds, tpl_rgb)
        if float(np.std(tpl_grad)) > 1.0:
            ncc_g = cv2.matchTemplate(roi_grad, tpl_grad, cv2.TM_CCOEFF_NORMED)
            score_map = 0.65 * ncc_c + 0.35 * ncc_g
        else:
            score_map = ncc_c

        ch0, ch1 = bh // 2, bh // 2 + score_map.shape[0]
        cw0, cw1 = bw // 2, bw // 2 + score_map.shape[1]
        center_valid = cloth_ds[ch0:ch1, cw0:cw1]
        if np.any(center_valid):
            score_map = np.where(center_valid, score_map, score_map - 0.35)

        _, max_val, _, max_loc = cv2.minMaxLoc(score_map)
        if max_val > best_score:
            best_score = float(max_val)
            match_cx = rx0 + (max_loc[0] + bw * 0.5) / pyr
            match_cy = ry0 + (max_loc[1] + bh * 0.5) / pyr
            best_params = (match_cx, match_cy, cand_w_full, cand_h_full, cand_angle)

    for s_mul in (0.26, 0.34, 0.44, 0.56, 0.68, 0.80, 0.92, 1.05, 1.20, 1.36):
        for d_ang in (-12.0, -6.0, 0.0, 6.0, 12.0):
            _eval_candidate(est_w * s_mul, est_h * s_mul, base_angle + d_ang)

    if best_score >= 0.28:
        _, _, cw0, ch0, ca0 = best_params
        for kx in (0.80, 0.88, 0.95, 1.00, 1.06):
            for d_ang in (-3.0, 0.0, 3.0):
                _eval_candidate(cw0 * kx, ch0, ca0 + d_ang)
        _, _, cw1, ch1, ca1 = best_params
        for fs in (0.94, 0.97, 1.0, 1.03, 1.06):
            _eval_candidate(cw1 * fs, ch1 * fs, ca1)

    if best_score < 0.34:
        M_fallback = _build_affine_from_center(src_w, src_h, est_cx, est_cy, est_w, est_h, base_angle)
        box = (
            max(0, int(round(est_cx - est_w * 0.5))),
            max(0, int(round(est_cy - est_h * 0.5))),
            min(W, int(round(est_cx + est_w * 0.5))),
            min(H, int(round(est_cy + est_h * 0.5))),
        )
        return M_fallback, max(0.0, best_score), box

    mcx, mcy, mw, mh, mang = best_params
    M_full = _build_affine_from_center(src_w, src_h, mcx, mcy, mw, mh, mang)

    box_pad = max(12, int(round(max(mw, mh) * 0.22)))
    bx0 = max(0, int(round(mcx - mw * 0.5 - box_pad)))
    by0 = max(0, int(round(mcy - mh * 0.5 - box_pad)))
    bx1 = min(W, int(round(mcx + mw * 0.5 + box_pad)))
    by1 = min(H, int(round(mcy + mh * 0.5 + box_pad)))

    if best_score >= 0.38 and (bx1 - bx0) >= 32 and (by1 - by0) >= 32:
        try:
            alpha = (logo_rgba_arr[:, :, 3:4].astype(np.float32) / 255.0) * float(np.clip(opacity, 0.1, 1.0))
            tpl_comp = logo_rgba_arr[:, :, :3].astype(np.float32) * alpha + local_bg.reshape(1, 1, 3) * (1.0 - alpha)
            tpl_gray = cv2.cvtColor(np.clip(tpl_comp, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
            tpl_gray = cv2.GaussianBlur(tpl_gray, (3, 3), 0)

            crop_gray = cv2.cvtColor(gen_rgb[by0:by1, bx0:bx1], cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
            crop_gray = cv2.GaussianBlur(crop_gray, (3, 3), 0)

            M_crop = M_full.copy()
            M_crop[0, 2] -= bx0
            M_crop[1, 2] -= by0

            criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 35, 1e-4)
            # findTransformECC(template=tpl_gray, input=crop_gray, warpMatrix=M): M maps tpl -> crop!
            M_test = M_crop.copy()
            ecc_cc, M_refined_crop = cv2.findTransformECC(
                tpl_gray,
                crop_gray,
                M_test,
                cv2.MOTION_AFFINE,
                criteria,
            )
            a, b = float(M_refined_crop[0, 0]), float(M_refined_crop[0, 1])
            c, d = float(M_refined_crop[1, 0]), float(M_refined_crop[1, 1])
            sx_init = math.hypot(float(M_crop[0, 0]), float(M_crop[1, 0]))
            sy_init = math.hypot(float(M_crop[0, 1]), float(M_crop[1, 1]))
            sx_new = math.hypot(a, c)
            sy_new = math.hypot(b, d)
            det = a * d - b * c
            if (
                ecc_cc > 0.35
                and det > 0
                and 0.80 <= (sx_new / max(1e-5, sx_init)) <= 1.25
                and 0.80 <= (sy_new / max(1e-5, sy_init)) <= 1.25
            ):
                src_center = np.array([[src_w * 0.5, src_h * 0.5, 1.0]], dtype=np.float32).T
                p_init = M_crop @ src_center
                p_new = M_refined_crop @ src_center
                if math.hypot(float(p_new[0, 0] - p_init[0, 0]), float(p_new[1, 0] - p_init[1, 0])) <= 0.18 * max(mw, mh):
                    M_full = M_refined_crop.copy()
                    M_full[0, 2] += bx0
                    M_full[1, 2] += by0
        except cv2.error:
            pass

    corners = np.array([[0, 0, 1], [src_w, 0, 1], [src_w, src_h, 1], [0, src_h, 1]], dtype=np.float32).T
    w_corners = M_full @ corners
    rx0_f = max(0, int(math.floor(float(w_corners[0].min()))))
    ry0_f = max(0, int(math.floor(float(w_corners[1].min()))))
    rx1_f = min(W, int(math.ceil(float(w_corners[0].max()))))
    ry1_f = min(H, int(math.ceil(float(w_corners[1].max()))))
    return M_full, best_score, (rx0_f, ry0_f, rx1_f, ry1_f)


def reproject_logo_onto_worn_garment(
    *,
    generated_pil: Image.Image,
    garment_pil: Image.Image,
    logo_pil: Image.Image | None = None,
    x_norm: float = 0.5,
    y_norm: float = 0.36,
    scale_norm: float = 0.28,
    rotation_deg: float = 0.0,
    opacity: float = 0.96,
    remove_white_bg: bool = True,
    blend_mode: str = "fabric_blend",
    preserve_logo: str = "auto",
    category: str = "upper_body",
    keypoints: dict | None = None,
    output_seg: Image.Image | np.ndarray | None = None,
    seg_schema: str = "schp",
) -> Image.Image:
    """
    Locate diffusion's rendered logo region on the worn garment and composite the
    exact high-resolution original logo with ghost-halo cleanup, 3D lighting transfer,
    and real body occluder preservation (hair/hands/arms/face).
    """
    p_mode = validate_preserve_logo_mode(preserve_logo)
    if p_mode == "false":
        return generated_pil

    valid_blend = validate_logo_blend_mode(blend_mode)
    garment_rgb = np.array(garment_pil.convert("RGB"), dtype=np.uint8)

    if logo_pil is not None:
        logo_rgba = prepare_crisp_logo_rgba(logo_pil, remove_white_bg=remove_white_bg)
    else:
        extracted = extract_isolated_flat_emblem(garment_pil, category=category)
        if extracted is None:
            return generated_pil
        logo_rgba, x_norm, y_norm, scale_norm = extracted
        rotation_deg = 0.0
        opacity = 1.0

    logo_arr = np.array(logo_rgba, dtype=np.uint8)
    src_h, src_w = logo_arr.shape[:2]
    if src_h < 4 or src_w < 4 or not np.any(logo_arr[:, :, 3] > 15):
        return generated_pil

    gen_rgb = np.array(generated_pil.convert("RGB"), dtype=np.uint8)
    H, W = gen_rgb.shape[:2]

    sh_top_y = None
    if keypoints and category in ("upper_body", "dresses"):
        pose_raw = keypoints.get("pose_keypoints_2d") or []
        if len(pose_raw) >= 16:
            pts = np.array(pose_raw, dtype=np.float32).reshape(-1, 2)
            sh_ys = [float(pts[idx][1] * (H / 512.0)) for idx in (2, 5) if pts[idx][0] > 1 and pts[idx][1] > 1]
            if sh_ys:
                sh_top_y = min(sh_ys)

    cloth_mask, occluder_mask = _build_wearable_and_occluder_masks(
        parse_map=output_seg,
        category=category,
        width=W,
        height=H,
        schema=seg_schema,
        shoulder_top_y=sh_top_y,
    )

    est = _estimate_logo_geometry(
        garment_rgb=garment_rgb,
        logo_w_src=src_w,
        logo_h_src=src_h,
        x_norm=x_norm,
        y_norm=y_norm,
        scale_norm=scale_norm,
        rotation_deg=rotation_deg,
        category=category,
        width_m=W,
        height_m=H,
        keypoints=keypoints,
        cloth_mask=cloth_mask,
    )

    M_full, match_score, (bx0, by0, bx1, by1) = _locate_rendered_logo(
        gen_rgb=gen_rgb,
        logo_rgba_arr=logo_arr,
        cloth_mask=cloth_mask,
        est=est,
        opacity=opacity,
    )

    det_scale = math.sqrt(max(1e-6, abs(float(M_full[0, 0] * M_full[1, 1] - M_full[0, 1] * M_full[1, 0]))))
    rgb_interp = cv2.INTER_AREA if det_scale < 0.9 else cv2.INTER_CUBIC
    warped_rgb = cv2.warpAffine(
        logo_arr[:, :, :3],
        M_full,
        (W, H),
        flags=rgb_interp,
        borderMode=cv2.BORDER_REPLICATE,
    )
    warped_alpha_u8 = cv2.warpAffine(
        logo_arr[:, :, 3],
        M_full,
        (W, H),
        flags=cv2.INTER_AREA if det_scale < 0.9 else cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )

    alpha_raw = (warped_alpha_u8.astype(np.float32) / 255.0) * float(np.clip(opacity, 0.05, 1.0))
    solid_mask = alpha_raw > 0.30
    if not np.any(solid_mask):
        return generated_pil

    canvas_f = gen_rgb.astype(np.float32)
    logo_rgb_f = warped_rgb.astype(np.float32)

    pad = max(12, int(round(max(bx1 - bx0, by1 - by0) * 0.14)))
    rx0 = max(0, bx0 - pad)
    ry0 = max(0, by0 - pad)
    rx1 = min(W, bx1 + pad)
    ry1 = min(H, by1 + pad)
    if match_score >= 0.30 and (rx1 - rx0) >= 8 and (ry1 - ry0) >= 8:
        sub_solid = solid_mask[ry0:ry1, rx0:rx1].astype(np.uint8)
        sub_cloth = cloth_mask[ry0:ry1, rx0:rx1]
        dilated = cv2.dilate(sub_solid, np.ones((11, 11), np.uint8), iterations=1) > 0
        halo_ring = dilated & (alpha_raw[ry0:ry1, rx0:rx1] < 0.45) & sub_cloth

        outer_clean = (cv2.dilate(dilated.astype(np.uint8), np.ones((17, 17), np.uint8)) > 0) & (~dilated) & sub_cloth
        if np.any(halo_ring) and np.sum(outer_clean) >= 20:
            sub_patch = gen_rgb[ry0:ry1, rx0:rx1]
            clean_med = np.median(sub_patch[outer_clean].astype(np.float32), axis=0)
            dist = np.linalg.norm(sub_patch.astype(np.float32) - clean_med, axis=2)

            # Use LAB chromatic distance for colorful prints so knit/crochet shadows around the logo are NOT blurred out
            logo_fg_px = logo_arr[logo_arr[:, :, 3] > 100][:, :3]
            logo_has_color = False
            if logo_fg_px.shape[0] > 10:
                logo_lab = cv2.cvtColor(logo_fg_px.reshape(-1, 1, 3), cv2.COLOR_RGB2LAB).astype(np.float32).reshape(-1, 3)
                chroma_mag = np.hypot(logo_lab[:, 1] - 128.0, logo_lab[:, 2] - 128.0)
                logo_has_color = float(np.percentile(chroma_mag, 85)) > 18.0

            if logo_has_color:
                patch_lab = cv2.cvtColor(sub_patch, cv2.COLOR_RGB2LAB).astype(np.float32)
                clean_lab = np.median(patch_lab[outer_clean], axis=0)
                chroma_diff = np.hypot(patch_lab[:, :, 1] - clean_lab[1], patch_lab[:, :, 2] - clean_lab[2])
                stray_print = (chroma_diff > 18.0) | (dist > 46.0)
            else:
                stray_print = dist > 34.0

            heal_mask = cv2.dilate((halo_ring & stray_print).astype(np.uint8), np.ones((3, 3), np.uint8)) * 255
            if np.any(heal_mask):
                sub_bgr = cv2.cvtColor(sub_patch, cv2.COLOR_RGB2BGR)
                healed = cv2.inpaint(sub_bgr, heal_mask, inpaintRadius=3, flags=cv2.INPAINT_TELEA)
                canvas_f[ry0:ry1, rx0:rx1] = cv2.cvtColor(healed, cv2.COLOR_BGR2RGB).astype(np.float32)

    if (rx1 - rx0) >= 8 and (ry1 - ry0) >= 8:
        sub_rgb = canvas_f[ry0:ry1, rx0:rx1]
        sub_gray = cv2.cvtColor(np.clip(sub_rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        sub_alpha = alpha_raw[ry0:ry1, rx0:rx1]
        sub_cloth = cloth_mask[ry0:ry1, rx0:rx1]

        exclude = cv2.dilate((sub_alpha > 0.08).astype(np.uint8), np.ones((11, 11), np.uint8), iterations=1) > 0
        clean_weight = (sub_cloth & (~exclude)).astype(np.float32)
        if float(np.sum(clean_weight)) >= 30.0:
            k = max(31, int(round(max(bx1 - bx0, by1 - by0) * 0.45)) | 1)
            k = min(k, 101)
            num = cv2.GaussianBlur(sub_gray * clean_weight, (k, k), 0)
            den = cv2.GaussianBlur(clean_weight, (k, k), 0)
            l_field = np.where(den > 1e-4, num / np.maximum(1e-4, den), np.median(sub_gray[clean_weight > 0]))
            med_l = max(28.0, float(np.median(sub_gray[clean_weight > 0])))
            ratio = l_field / med_l

            if valid_blend == "fabric_blend":
                shade = np.clip(ratio ** 0.70, 0.84, 1.06)[:, :, None]
                logo_rgb_f[ry0:ry1, rx0:rx1] = np.clip(logo_rgb_f[ry0:ry1, rx0:rx1] * shade, 0.0, 255.0)
            elif valid_blend == "puff":
                shade = np.clip(ratio ** 0.45, 0.90, 1.05)[:, :, None]
                logo_rgb_f[ry0:ry1, rx0:rx1] = np.clip(logo_rgb_f[ry0:ry1, rx0:rx1] * shade * 1.02, 0.0, 255.0)
                dx = max(1, (bx1 - bx0) // 90)
                dy = max(1, (by1 - by0) // 80)
                shifted = np.zeros_like(sub_alpha)
                if dy < shifted.shape[0] and dx < shifted.shape[1]:
                    shifted[dy:, dx:] = sub_alpha[:-dy, :-dx]
                drop = cv2.GaussianBlur(np.maximum(0.0, shifted - sub_alpha * 0.75), (5, 5), 0)[:, :, None] * 0.38
                drop *= sub_cloth[:, :, None].astype(np.float32)
                canvas_f[ry0:ry1, rx0:rx1] = canvas_f[ry0:ry1, rx0:rx1] * (1.0 - drop)

    final_alpha = alpha_raw.copy()
    if np.any(occluder_mask):
        occ_f = cv2.GaussianBlur(occluder_mask.astype(np.float32), (3, 3), 0)
        final_alpha = final_alpha * (1.0 - occ_f)

    if output_seg is not None:
        allow_soft = cv2.GaussianBlur((cloth_mask | solid_mask).astype(np.float32), (5, 5), 0)
        final_alpha = final_alpha * allow_soft

    alpha_3 = final_alpha[:, :, None]
    out = logo_rgb_f * alpha_3 + canvas_f * (1.0 - alpha_3)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGB")


def apply_tryon_logo_preservation(
    *,
    generated_pil: Image.Image,
    garment_pil: Image.Image,
    category: str,
    logo_spec: dict | None = None,
    keypoints: dict | None = None,
    parse_fn=None,
    progress_cb=None,
) -> Image.Image:
    """
    Shared try-on post-processor for both IDM-VTON and FASHN v1.5: avoids running output
    human parsing when no studio or isolated flat-emblem logo is present.
    """
    spec = logo_spec or {}
    p_mode = validate_preserve_logo_mode(spec.get("preserve_logo", "auto"))
    if p_mode == "false":
        return generated_pil

    logo_pil = spec.get("logo_pil")
    x_norm = float(spec.get("x_norm", 0.5))
    y_norm = float(spec.get("y_norm", 0.36))
    scale_norm = float(spec.get("scale_norm", 0.28))
    rotation_deg = float(spec.get("rotation_deg", 0.0))
    opacity = float(spec.get("opacity", 0.96))
    remove_white_bg = bool(spec.get("remove_white_bg", True))
    blend_mode = str(spec.get("blend_mode", "fabric_blend"))

    if logo_pil is None:
        extracted = extract_isolated_flat_emblem(garment_pil, category=category)
        if extracted is None:
            return generated_pil
        logo_pil, x_norm, y_norm, scale_norm = extracted
        rotation_deg = 0.0
        opacity = 1.0
        remove_white_bg = False

    if progress_cb is not None:
        progress_cb()

    output_seg = None
    seg_schema = "schp"
    if parse_fn is not None:
        output_seg, seg_schema = parse_fn(generated_pil)

    return reproject_logo_onto_worn_garment(
        generated_pil=generated_pil,
        garment_pil=garment_pil,
        logo_pil=logo_pil,
        x_norm=x_norm,
        y_norm=y_norm,
        scale_norm=scale_norm,
        rotation_deg=rotation_deg,
        opacity=opacity,
        remove_white_bg=remove_white_bg,
        blend_mode=blend_mode,
        preserve_logo=p_mode,
        category=category,
        keypoints=keypoints,
        output_seg=output_seg,
        seg_schema=seg_schema,
    )
