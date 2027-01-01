"""Clothing-agnostic image creation."""

import logging
import math
from typing import List, Optional

import numpy as np
from fashn_human_parser import BODY_COVERAGE_TO_LABELS, IDENTITY_LABELS, LABELS_TO_IDS

from ..utils.logger import setup_logger
from .masks import asymmetric_dilate_mask, create_bounded_mask, create_contour_following_mask, dilate_mask

# Re-export constants from fashn_human_parser for convenience
FASHN_LABELS_TO_IDS = LABELS_TO_IDS
BODY_COVERAGE_TO_FASHN_LABELS = BODY_COVERAGE_TO_LABELS
IDENTITY_FASHN_LABELS = tuple(IDENTITY_LABELS)


def _default(val, default_val):
    """Return val if not None, else default_val (or call it if callable)."""
    if val is not None:
        return val
    return default_val() if callable(default_val) else default_val


def _create_hybrid_contour_bounded_mask(
    contour_mask: np.ndarray,
    bounded_mask: np.ndarray,
    min_distance_threshold: float = 100.0,
    logger: Optional[logging.Logger] = None,
    baseline_height: float = 864.0,
) -> np.ndarray:
    """
    Create hybrid mask by removing over-aggressive bounded expansions.

    Combines contour-following and bounding-box masks, removing pixels from
    the bounded mask that are too far from the contour mask.

    Args:
        contour_mask: Precise contour-following mask
        bounded_mask: More aggressive bounded box mask
        min_distance_threshold: Max distance from contour for bounded pixels (at baseline height)
        logger: Optional logger instance
        baseline_height: Reference height for scaling threshold

    Returns:
        Hybrid mask with over-aggressive bounded pixels removed
    """
    import cv2

    logger = _default(logger, lambda: setup_logger("hybrid_mask"))

    # Scale threshold based on image height
    height_scale = contour_mask.shape[0] / baseline_height
    scaled_threshold = min_distance_threshold * height_scale

    if scaled_threshold <= 0:
        logger.debug("scaled_threshold<=0, returning pure contour mask")
        return contour_mask

    hybrid_mask = bounded_mask.copy()

    # Find pixels in bounded but not in contour (potential over-expansion)
    bounded_extra = bounded_mask & ~contour_mask

    if not np.any(bounded_extra):
        logger.debug("No extra pixels in bounded mask, returning bounded mask")
        return bounded_mask

    # Compute distance from bounded extra pixels to nearest contour mask pixel
    distance_from_contour = cv2.distanceTransform(
        (~contour_mask).astype(np.uint8), cv2.DIST_L2, 5
    )

    # Remove pixels too far from contour
    bounded_extra_coords = np.where(bounded_extra)
    extra_distances = distance_from_contour[bounded_extra]
    remove_mask = extra_distances > scaled_threshold
    remove_coords = (bounded_extra_coords[0][remove_mask], bounded_extra_coords[1][remove_mask])

    hybrid_mask[remove_coords] = False

    return hybrid_mask


def create_garment_image(
    img_np: np.ndarray,
    seg_pred: np.ndarray,
    labels_to_segment_indices: List[int],
    mask_value: int = 127,
    disable_masking: bool = False,
) -> np.ndarray:
    """
    Create garment image with optional masking.

    Masks out regions not belonging to the specified garment labels.

    Args:
        img_np: Input image array (will be modified in-place)
        seg_pred: Segmentation prediction array
        labels_to_segment_indices: List of label indices to keep
        mask_value: Value to fill masked regions (default: 127 gray)
        disable_masking: If True, return image unchanged

    Returns:
        Processed garment image array
    """
    if not disable_masking:
        selected_labels_mask = np.isin(seg_pred, labels_to_segment_indices)
        img_np[~selected_labels_mask] = mask_value

    return img_np


def _bridge_and_dilate_lower(
    base_mask: np.ndarray,
    lower_region: np.ndarray,
    y_start: int,
    height_scale: float,
    max_bridge_y: Optional[int] = None,
    skirt_flare_pad: int = 0,
) -> np.ndarray:
    """
    Fill inner-leg gaps row-by-row from y_start downward (optionally capped at max_bridge_y)
    across lower_region so wide/A-stance trousers or shorts merge into one continuous apron,
    close short vertical label holes, and expand strictly along silhouette contours without
    painting rectangular gray halos onto studio backgrounds or elbow gaps.
    """
    import cv2

    bridged = base_mask.copy()
    bridge_end = bridged.shape[0] - 1 if max_bridge_y is None else min(bridged.shape[0] - 1, int(max_bridge_y))
    for row_idx in np.where(lower_region.any(axis=1))[0]:
        if row_idx < y_start or row_idx > bridge_end:
            continue
        cols = np.where(lower_region[row_idx])[0]
        if cols.size >= 2:
            bridged[row_idx, int(cols[0]) : int(cols[-1]) + 1] = True

    v_close_h = max(15, int(round(72 * height_scale)) | 1)
    if y_start <= bridge_end < bridged.shape[0]:
        bridged[y_start : bridge_end + 1] = cv2.morphologyEx(
            bridged[y_start : bridge_end + 1].astype(np.uint8),
            cv2.MORPH_CLOSE,
            np.ones((v_close_h, 3), dtype=np.uint8),
        ).astype(bool)

    edge_pad = max(3, int(round(9 * height_scale)) | 1)
    contour_mask = dilate_mask(bridged, kernel=(edge_pad, edge_pad))
    if skirt_flare_pad > 0 and (y_start + int(round(32 * height_scale))) <= bridge_end:
        flare_top = y_start + int(round(32 * height_scale))
        flare_k = max(3, int(skirt_flare_pad) | 1)
        flare_band = dilate_mask(bridged[flare_top : bridge_end + 1], kernel=(edge_pad, flare_k))
        contour_mask[flare_top : bridge_end + 1] |= flare_band
    return asymmetric_dilate_mask(
        contour_mask,
        right=0,
        left=0,
        up=max(2, int(round(6 * height_scale))),
        down=max(2, int(round(6 * height_scale))),
    )


def _build_full_dress_agnostic_mask(
    mask: np.ndarray,
    seg_pred: np.ndarray,
    labels_ids_dict: dict[str, int],
    height_scale: float,
) -> np.ndarray:
    """
    Build a dress-friendly agnostic mask for `body_coverage == "full"`:
      1) Bridges crop-top / bare midriff / shorts waist gaps cleanly and gives torso
         ~16px horizontal dress room without bleeding into open bent-elbow windows.
      2) Shapes lower garment + thighs down to knee level (`max_bridge_y`) with a
         monotonically flaring A-line bell so slim thighs/shorts never pinch an
         A-line dress into a short mini-skort, while separated ankles and outer
         studio walls stay untouched.
    """
    import cv2

    h, w = seg_pred.shape[:2]
    torso_core = np.isin(
        seg_pred,
        [
            labels_ids_dict["top"],
            labels_ids_dict["dress"],
            labels_ids_dict["skirt"],
            labels_ids_dict["pants"],
            labels_ids_dict["belt"],
            labels_ids_dict["torso"],
        ],
    )
    arms_mask = (seg_pred == labels_ids_dict["arms"]) & mask

    # Close narrow horizontal/vertical creases inside midriff & waist without bridging out to elbows
    waist_close_v = max(11, int(round(28 * height_scale)) | 1)
    waist_close_h = max(7, int(round(15 * height_scale)) | 1)
    torso_closed = cv2.morphologyEx(
        torso_core.astype(np.uint8),
        cv2.MORPH_CLOSE,
        np.ones((waist_close_v, waist_close_h), dtype=np.uint8),
    ).astype(bool)

    torso_h_pad = max(11, int(round(31 * height_scale)) | 1)
    edge_pad = max(3, int(round(9 * height_scale)) | 1)

    upper_cloth_mask = np.isin(seg_pred, [labels_ids_dict["top"], labels_ids_dict["dress"]])
    lower_cloth_mask = np.isin(
        seg_pred,
        [labels_ids_dict["skirt"], labels_ids_dict["pants"], labels_ids_dict["belt"]],
    )
    upper_rows = np.where(upper_cloth_mask.sum(axis=1) >= 6)[0]
    lower_rows = np.where(lower_cloth_mask.sum(axis=1) >= 6)[0]

    # Bridge any exposed midriff / belly gap even if FashnHumanParser labeled bare stomach as background (0)
    if len(upper_rows) and len(lower_rows):
        y_gap_top = int(upper_rows[-1])
        y_gap_bot = int(lower_rows[0])
        gap_h = y_gap_bot - y_gap_top
        if -4 <= gap_h <= max(40, int(round(0.22 * h))):
            u_band = upper_rows[upper_rows >= max(0, y_gap_top - max(8, int(round(14 * height_scale))))]
            l_band = lower_rows[lower_rows <= min(h - 1, y_gap_bot + max(8, int(round(14 * height_scale))))]
            u_lefts, u_rights = [], []
            for ry in u_band:
                cols = np.where(upper_cloth_mask[ry])[0]
                if cols.size >= 4:
                    u_lefts.append(float(cols[0]))
                    u_rights.append(float(cols[-1]))
            l_lefts, l_rights = [], []
            for ry in l_band:
                cols = np.where(lower_cloth_mask[ry])[0]
                if cols.size >= 4:
                    l_lefts.append(float(cols[0]))
                    l_rights.append(float(cols[-1]))
            if u_lefts and l_lefts:
                x_ul, x_ur = float(np.median(u_lefts)), float(np.median(u_rights))
                x_ll, x_lr = float(np.median(l_lefts)), float(np.median(l_rights))
                r_start = max(0, y_gap_top - max(3, int(round(6 * height_scale))))
                r_end = min(h - 1, y_gap_bot + max(3, int(round(6 * height_scale))))
                span = max(1, r_end - r_start)
                for ry in range(r_start, r_end + 1):
                    t = (ry - r_start) / float(span)
                    lx = max(0, int(math.floor((1.0 - t) * x_ul + t * x_ll)))
                    rx = min(w - 1, int(math.ceil((1.0 - t) * x_ur + t * x_lr)))
                    if rx >= lx:
                        torso_closed[ry, lx : rx + 1] = True

    torso_dilated = dilate_mask(torso_closed, kernel=(edge_pad, torso_h_pad))
    arm_pad = max(5, int(round(17 * height_scale)) | 1)
    arms_dilated = dilate_mask(arms_mask, kernel=(edge_pad, arm_pad))
    upper_and_core = torso_dilated | arms_dilated | dilate_mask(mask, kernel=(edge_pad, edge_pad))

    lower_region = np.isin(
        seg_pred,
        [
            labels_ids_dict["skirt"],
            labels_ids_dict["pants"],
            labels_ids_dict["belt"],
            labels_ids_dict["dress"],
            labels_ids_dict["legs"],
        ],
    )

    lower_rows = np.where(lower_cloth_mask.sum(axis=1) >= 8)[0]
    leg_rows = np.where((seg_pred == labels_ids_dict["legs"]).sum(axis=1) >= 8)[0]
    dress_rows = np.where((seg_pred == labels_ids_dict["dress"]).sum(axis=1) >= 8)[0]
    if len(lower_rows):
        y_start = int(lower_rows[0])
    elif len(leg_rows):
        y_start = int(leg_rows[0])
    elif len(dress_rows):
        y_start = int(dress_rows[0] + 0.45 * (dress_rows[-1] - dress_rows[0]))
    else:
        y_start = h

    cloth_only_rows = np.where(
        np.isin(
            seg_pred,
            [labels_ids_dict["skirt"], labels_ids_dict["pants"], labels_ids_dict["dress"]],
        ).any(axis=1)
    )[0]
    y_cloth_bot = int(cloth_only_rows[-1]) if len(cloth_only_rows) else y_start
    y_leg_bot = int(leg_rows[-1]) if len(leg_rows) else y_cloth_bot
    bridge_end = min(
        h - 1,
        max(y_cloth_bot, y_start + int(round(0.72 * max(0, y_leg_bot - y_start)))),
    )

    lower_apron = mask.copy()
    if y_start <= bridge_end:
        span_h = max(1, bridge_end - y_start)
        hip_end = min(bridge_end, y_start + max(10, int(round(0.20 * span_h))))
        hip_widths = []
        hip_centers = []
        for ry in range(y_start, hip_end + 1):
            cols = np.where(lower_region[ry])[0]
            if cols.size >= 4:
                hip_widths.append(float(cols[-1] - cols[0] + 1))
                hip_centers.append(0.5 * (cols[0] + cols[-1]))

        if hip_widths:
            hip_half_w = 0.5 * float(np.percentile(hip_widths, 75))
            cx_hip = float(np.median(hip_centers))
        else:
            hip_half_w = 24.0 * height_scale
            cx_hip = 0.5 * w

        for ry in range(y_start, bridge_end + 1):
            cols = np.where(lower_region[ry])[0]
            if cols.size >= 2:
                rl, rr = float(cols[0]), float(cols[-1])
                row_cx = 0.65 * (0.5 * (rl + rr)) + 0.35 * cx_hip
                row_hw = 0.5 * (rr - rl + 1.0)
            else:
                row_cx = cx_hip
                row_hw = hip_half_w

            t = (ry - y_start) / float(span_h)
            flare_out = (16.0 + 44.0 * t) * height_scale
            flare_cap = 32.0 * height_scale if hip_half_w > 56.0 * height_scale else 58.0 * height_scale
            target_hw = max(
                row_hw + 5.0 * height_scale,
                min(hip_half_w + flare_out, row_hw + flare_cap),
            )
            lx = max(0, int(math.floor(row_cx - target_hw)))
            rx = min(w - 1, int(math.ceil(row_cx + target_hw)))
            lower_apron[ry, lx : rx + 1] = True

        v_close_h = max(15, int(round(72 * height_scale)) | 1)
        lower_apron[y_start : bridge_end + 1] = cv2.morphologyEx(
            lower_apron[y_start : bridge_end + 1].astype(np.uint8),
            cv2.MORPH_CLOSE,
            np.ones((v_close_h, 5), dtype=np.uint8),
        ).astype(bool)

    combined = upper_and_core | lower_apron
    return asymmetric_dilate_mask(
        combined,
        right=0,
        left=0,
        up=max(4, int(round(10 * height_scale))),
        down=max(2, int(round(6 * height_scale))),
    )


def create_clothing_agnostic_image(
    img_np: np.ndarray,
    seg_pred: np.ndarray,
    labels_to_segment_indices: List[int],
    body_coverage: str,
    mask_value: int = 127,
    disable_masking: bool = False,
    min_distance_threshold: float = 100.0,
    baseline_height: float = 864.0,
    mask_limbs: bool = True,
    logger: Optional[logging.Logger] = None,
    person_pose: Optional[dict] = None,
) -> np.ndarray:
    """
    Create clothing-agnostic image using FASHN v1.5's trained 127-gray sentinel mask.

    For `body_coverage == "lower"` and `body_coverage == "full"`, bridges inner-leg gaps
    across lower garments/legs row-by-row and dilates tightly along body contours instead of
    drawing rectangular bounding boxes that paint 127-gray halos near elbows or studio walls.
    """
    _ = person_pose
    logger = _default(logger, lambda: setup_logger("clothing_agnostic"))

    if disable_masking:
        return img_np

    height_scale = seg_pred.shape[0] / baseline_height
    logger.debug(f"Height scale factor: {height_scale:.3f} (height: {seg_pred.shape[0]})")

    labels_ids_dict = FASHN_LABELS_TO_IDS.copy()
    if mask_limbs:
        if body_coverage in ("full", "upper"):
            labels_to_segment_indices += [labels_ids_dict["arms"], labels_ids_dict["torso"]]
        if body_coverage in ("full", "lower"):
            labels_to_segment_indices += [labels_ids_dict["legs"]]

    mask = np.isin(seg_pred, labels_to_segment_indices)
    lower_cloth_mask = np.isin(
        seg_pred,
        [labels_ids_dict["skirt"], labels_ids_dict["pants"], labels_ids_dict["belt"]],
    )
    if body_coverage == "lower":
        # Dark top + wide dark trousers often cause FashnHumanParser to label calves/thighs as "dress".
        # Capture any "dress" pixels at or below the waist anchor so the trousers are fully erased.
        lower_rows = np.where(lower_cloth_mask.sum(axis=1) >= 8)[0]
        y_waist_anchor = int(lower_rows[0]) if len(lower_rows) else int(round(0.45 * seg_pred.shape[0]))
        dress_mask = seg_pred == labels_ids_dict["dress"]
        if np.any(dress_mask):
            ys_grid = np.arange(seg_pred.shape[0])[:, None]
            mask = mask | (dress_mask & (ys_grid >= y_waist_anchor))

    if not np.any(mask):
        return img_np

    scaled_buffer_kernel = max(1, int(4 * height_scale))
    buffer_mask = dilate_mask(mask, kernel=(scaled_buffer_kernel, scaled_buffer_kernel))

    if body_coverage == "lower":
        ca_mask = _bridge_and_dilate_lower(mask, mask, y_start=0, height_scale=height_scale)
    elif body_coverage == "full":
        ca_mask = _build_full_dress_agnostic_mask(
            mask=mask,
            seg_pred=seg_pred,
            labels_ids_dict=labels_ids_dict,
            height_scale=height_scale,
        )
    else:
        bounded_mask = create_bounded_mask(mask)
        scaled_brush_radius = max(1, int(18 * height_scale))
        contour_mask = create_contour_following_mask(mask, brush_radius=scaled_brush_radius)
        ca_mask = _create_hybrid_contour_bounded_mask(
            contour_mask, bounded_mask, logger=logger, min_distance_threshold=min_distance_threshold
        )
        ca_mask = asymmetric_dilate_mask(
            ca_mask,
            right=int(33 * height_scale),
            left=int(33 * height_scale),
            up=int(16 * height_scale),
            down=int(16 * height_scale),
        )

    identity_ids = [labels_ids_dict[label] for label in IDENTITY_FASHN_LABELS]
    if body_coverage == "upper":
        identity_ids.append(labels_ids_dict["legs"])
    elif body_coverage == "lower":
        identity_ids.append(labels_ids_dict["arms"])

    exclusion_mask = np.isin(seg_pred, identity_ids)
    if body_coverage in ("full", "upper", "lower"):
        hands_mask = seg_pred == labels_ids_dict["hands"]
        exclusion_mask = exclusion_mask | hands_mask
    if body_coverage in ("full", "lower"):
        feet_mask = seg_pred == labels_ids_dict["feet"]
        exclusion_mask = exclusion_mask | feet_mask
        if body_coverage == "lower":
            # Protect the upper garment strictly above the waist so dark-outfit "top" bleed onto
            # high-waisted pants never blocks erasing existing pants below the waistline.
            lower_rows = np.where(lower_cloth_mask.sum(axis=1) >= 8)[0]
            all_rows = np.where(mask.sum(axis=1) >= 8)[0]
            y_top_limit = (
                int(lower_rows[0])
                if len(lower_rows)
                else (int(all_rows[0]) if len(all_rows) else int(np.where(mask)[0].min()))
            )
            top_mask = seg_pred == labels_ids_dict["top"]
            if np.any(top_mask):
                ys_grid = np.arange(seg_pred.shape[0])[:, None]
                exclusion_mask = exclusion_mask | (
                    top_mask & (ys_grid <= y_top_limit + max(2, int(3 * height_scale)))
                )

    if body_coverage in ("lower", "full"):
        # Guarantee detected clothes/legs erase cleanly while hands, feet, face, hair stay protected
        final_mask = (mask | buffer_mask | ca_mask) & ~exclusion_mask
    else:
        final_mask = buffer_mask | (ca_mask & ~exclusion_mask)
    img_np[final_mask] = mask_value

    return img_np
