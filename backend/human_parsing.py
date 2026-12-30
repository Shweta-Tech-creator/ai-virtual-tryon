import re
import cv2
import numpy as np
from PIL import Image

from config import settings

_CROPPED_OR_TUCKED_RE = re.compile(
    r"\b(crop|cropped|tuck|tucked|bralette|bikini|sports bra|tube top|bustier|corset|midriff)\b",
    re.IGNORECASE,
)

_JUMPSUIT_DESC_RE = re.compile(
    r"\b(jumpsuits?|rompers?|playsuits?|overalls?|dungarees?)\b",
    re.IGNORECASE,
)


def refine_upper_shoulder_mask(
    mask: Image.Image,
    category: str,
    model_parse: Image.Image,
    keypoints: dict,
) -> Image.Image:
    """
    Fix IDM-VTON upstream utils_mask shoulder cutouts on sleeveless/tank-top photos.

    Upstream utils_mask classifies any `arms` (14/15) pixels outside the narrow
    shoulder->elbow->wrist cylinder as `hands` and pins them unmasked. On
    sleeveless tops, bare trapezius/collarbone shoulder skin falls above the
    shoulder keypoint cylinder and gets left as exposed skin patches next to collars.
    Recover upper-shoulder `arms`/`neck` pixels above mid-upper-arm (while protecting
    wrists, hair, face, and lower garments) before resizing to 768x1024.
    """
    if category not in ("upper_body", "dresses"):
        return mask

    pose_raw = keypoints.get("pose_keypoints_2d") or []
    pose_data = np.array(pose_raw, dtype=np.float32).reshape(-1, 2) if len(pose_raw) >= 16 else np.empty((0, 2))
    if len(pose_data) < 8:
        return mask

    neck = pose_data[1]
    shoulder_r, elbow_r, wrist_r = pose_data[2], pose_data[3], pose_data[4]
    shoulder_l, elbow_l, wrist_l = pose_data[5], pose_data[6], pose_data[7]

    valid_shoulders = [p for p in (shoulder_r, shoulder_l) if p[0] > 1 and p[1] > 1]
    if not valid_shoulders:
        return mask

    w, h = mask.size  # 384x512 from get_mask_location
    parse_array = np.array(model_parse.resize((w, h), Image.NEAREST))

    scale_x = w / 384.0
    scale_y = h / 512.0

    shoulder_top_y = min(p[1] * scale_y for p in valid_shoulders)
    shoulder_bot_y = max(p[1] * scale_y for p in valid_shoulders)
    neck_y = neck[1] * scale_y if (neck[0] > 1 and neck[1] > 1) else shoulder_top_y

    valid_elbows = [p for p in (elbow_r, elbow_l) if p[0] > 1 and p[1] > 1]
    if valid_elbows:
        elbow_avg_y = sum(p[1] * scale_y for p in valid_elbows) / len(valid_elbows)
        y_bot = min(h, int(max(shoulder_bot_y + 32 * scale_y, (shoulder_bot_y + elbow_avg_y) * 0.55)))
    else:
        y_bot = min(h, int(shoulder_bot_y + 52 * scale_y))
    y_top = max(0, int(min(neck_y, shoulder_top_y) - 36 * scale_y))

    xs = [p[0] * scale_x for p in valid_shoulders]
    x_min = max(0, int(min(xs) - 70 * scale_x))
    x_max = min(w, int(max(xs) + 70 * scale_x))

    # Never unmask real hands/wrists if raised near shoulders
    wrist_protect = np.zeros((h, w), dtype=np.uint8)
    for wrist in (wrist_r, wrist_l):
        if wrist[0] > 1 and wrist[1] > 1:
            cv2.circle(
                wrist_protect,
                (int(round(wrist[0] * scale_x)), int(round(wrist[1] * scale_y))),
                max(20, int(round(58 * scale_y))),
                255,
                -1,
            )

    # Recover bare shoulder/collarbone skin (`arms` 14/15 and `neck` 18) plus neck->shoulder bridge
    shoulder_zone = np.zeros((h, w), dtype=np.uint8)
    shoulder_zone[y_top:y_bot, x_min:x_max] = 1

    recoverable_skin = np.isin(parse_array, [14, 15, 18]) & (shoulder_zone > 0)

    clavicle_bridge = np.zeros((h, w), dtype=np.uint8)
    if neck[0] > 1 and neck[1] > 1:
        nx, ny = int(round(neck[0] * scale_x)), int(round(neck[1] * scale_y))
        bridge_thick = max(16, int(round(44 * scale_y)))
        for sh in valid_shoulders:
            sx, sy = int(round(sh[0] * scale_x)), int(round(sh[1] * scale_y))
            cv2.line(clavicle_bridge, (nx, ny), (sx, sy), 255, thickness=bridge_thick)

    shoulder_recovery = ((recoverable_skin.astype(np.uint8) * 255) | clavicle_bridge)
    shoulder_recovery = cv2.dilate(shoulder_recovery, np.ones((7, 7), np.uint8), iterations=2)

    # Never overwrite hair, face/head, hats, accessories, lower-body garments, or hands
    protected = np.isin(parse_array, [1, 2, 3, 5, 6, 9, 10, 11, 16]) | (wrist_protect > 0)
    mask_np = np.array(mask, dtype=np.uint8)
    updated = np.where((shoulder_recovery > 0) & (~protected), 255, mask_np)
    return Image.fromarray(updated.astype(np.uint8))


def extend_untucked_upper_mask(
    mask: Image.Image,
    category: str,
    model_parse: Image.Image,
    keypoints: dict,
    *,
    garment_description: str = "",
    allow_untucked: bool = True,
) -> Image.Image:
    """
    Extend IDM-VTON's upper_body inpaint mask down to natural hip/hem level when wearing a
    shirt/T-shirt over a crop top or high-waisted bottoms so the waistband doesn't force the
    new garment to appear tucked in.
    """
    if category != "upper_body" or not allow_untucked:
        return mask
    if garment_description and _CROPPED_OR_TUCKED_RE.search(garment_description):
        return mask

    pose_raw = keypoints.get("pose_keypoints_2d") or []
    pose_data = np.array(pose_raw, dtype=np.float32).reshape(-1, 2) if len(pose_raw) >= 24 else np.empty((0, 2))
    if len(pose_data) < 12:
        return mask

    shoulder_r, shoulder_l = pose_data[2], pose_data[5]
    wrist_r, wrist_l = pose_data[4], pose_data[7]
    hip_r, hip_l = pose_data[8], pose_data[11]

    valid_shoulders = [p for p in (shoulder_r, shoulder_l) if p[0] > 1 and p[1] > 1]
    if not valid_shoulders:
        return mask

    w, h = mask.size  # 384x512 from get_mask_location
    parse_array = np.array(model_parse.resize((w, h), Image.NEAREST))

    scale_x = w / 384.0
    scale_y = h / 512.0

    sh_xs = [p[0] * scale_x for p in valid_shoulders]
    sh_cx = sum(sh_xs) / len(sh_xs)
    shoulder_y = sum(p[1] * scale_y for p in valid_shoulders) / len(valid_shoulders)
    sh_w = abs(sh_xs[0] - sh_xs[1]) if len(valid_shoulders) == 2 else max(52.0 * scale_x, w * 0.32)

    valid_hips = [p for p in (hip_r, hip_l) if p[0] > 1 and p[1] > 1]
    if valid_hips:
        hip_y = sum(p[1] * scale_y for p in valid_hips) / len(valid_hips)
        torso_len = hip_y - shoulder_y
        if torso_len < 30.0 * scale_y:
            return mask
        hp_xs = [p[0] * scale_x for p in valid_hips]
        hp_cx = sum(hp_xs) / len(hp_xs)
        hp_w = abs(hp_xs[0] - hp_xs[1]) if len(valid_hips) == 2 else sh_w * 0.85
        target_hem_y = min(h, int(round(hip_y + 0.14 * torso_len)))
    else:
        # Waist-up / hip-cropped framing: estimate hip line via shoulder width when bottoms are visible
        lower_ys, lower_xs = np.where(np.isin(parse_array[int(max(0, shoulder_y)) :, :], [5, 6, 8]))
        if lower_ys.size == 0:
            return mask
        pants_top_y = float(int(max(0, shoulder_y)) + int(lower_ys.min()))
        torso_len = max(sh_w * 1.48, 70.0 * scale_y)
        est_hip_y = shoulder_y + torso_len
        hp_cx = float(np.median(lower_xs)) if lower_xs.size > 0 else sh_cx
        hp_w = sh_w * 0.90
        raw_hem_y = int(round(est_hip_y + 0.14 * torso_len))
        margin = int(round(12.0 * scale_y))
        if raw_hem_y >= h - margin and pants_top_y < h - int(round(36.0 * scale_y)):
            target_hem_y = h - margin
        else:
            target_hem_y = min(h, raw_hem_y)

    upper_bridge_y = max(0, int(round(shoulder_y + 0.25 * torso_len)))
    if target_hem_y <= upper_bridge_y:
        return mask

    body_w = max(sh_w, hp_w * 1.15, 42.0 * scale_x)

    top_half = body_w * 0.58
    bot_half = body_w * 0.88

    torso_poly = np.zeros((h, w), dtype=np.uint8)
    pts = np.array(
        [
            [int(round(max(0, sh_cx - top_half))), upper_bridge_y],
            [int(round(min(w - 1, sh_cx + top_half))), upper_bridge_y],
            [int(round(min(w - 1, hp_cx + bot_half))), target_hem_y],
            [int(round(max(0, hp_cx - bot_half))), target_hem_y],
        ],
        dtype=np.int32,
    )
    cv2.fillConvexPoly(torso_poly, pts, 255)

    # Also cover high-waisted pants/skirt/belt pixels inside hip span down to target_hem_y
    torso_band = np.zeros((h, w), dtype=np.uint8)
    x0 = max(0, int(round(hp_cx - body_w * 0.98)))
    x1 = min(w, int(round(hp_cx + body_w * 0.98)))
    torso_band[upper_bridge_y:target_hem_y, x0:x1] = 1
    lower_waist = np.isin(parse_array, [4, 5, 6, 7, 8, 18]) & (torso_band > 0)

    ext_mask = cv2.dilate(torso_poly | (lower_waist.astype(np.uint8) * 255), np.ones((5, 5), np.uint8), iterations=1)

    # Protect face, hair, hats, shoes, legs below hips, bags, and actual hands near wrists
    wrist_core = np.zeros((h, w), dtype=np.uint8)
    wrist_halo = np.zeros((h, w), dtype=np.uint8)
    for wrist in (wrist_r, wrist_l):
        if wrist[0] > 1 and wrist[1] > 1:
            wx, wy = int(round(wrist[0] * scale_x)), int(round(wrist[1] * scale_y))
            cv2.circle(wrist_core, (wx, wy), max(12, int(round(20 * scale_y))), 255, -1)
            cv2.circle(wrist_halo, (wx, wy), max(18, int(round(46 * scale_y))), 255, -1)

    wrist_protect = (wrist_core > 0) | ((wrist_halo > 0) & np.isin(parse_array, [14, 15]))
    protected = np.isin(parse_array, [1, 2, 3, 9, 10, 11, 12, 13, 16]) | wrist_protect
    mask_np = np.array(mask, dtype=np.uint8)
    updated = np.where((ext_mask > 0) & (~protected), 255, mask_np)
    return Image.fromarray(updated.astype(np.uint8))


def extend_dress_skirt_mask(
    mask: Image.Image,
    category: str,
    model_parse: Image.Image,
    keypoints: dict,
    *,
    garment_description: str = "",
) -> Image.Image:
    """
    Convert split-leg pants/jeans + crop-top inpaint masks into one continuous dress apron
    when category='dresses'.

    Upstream utils_mask only masks individual `pants`/`upper_clothes` regions, leaving an
    unmasked triangular background gap between pant legs and unmasked shins/midriff—causing
    IDM-VTON to synthesize a two-legged jumpsuit instead of a one-piece dress.
    """
    if category != "dresses":
        return mask
    if garment_description and _JUMPSUIT_DESC_RE.search(garment_description):
        return mask

    w, h = mask.size  # 384x512 from get_mask_location
    parse_array = np.array(model_parse.resize((w, h), Image.NEAREST))
    mask_np = np.array(mask, dtype=np.uint8)

    scale_x = w / 384.0
    scale_y = h / 512.0

    pose_raw = keypoints.get("pose_keypoints_2d") or []
    pose_data = np.array(pose_raw, dtype=np.float32).reshape(-1, 2) if len(pose_raw) >= 24 else np.empty((0, 2))

    # 1) Protect head, hair, hats, accessories, shoes, and hands/extended fingertips near wrists
    wrist_protect = np.zeros((h, w), dtype=np.uint8)
    if len(pose_data) >= 8:
        for wrist_idx, elbow_idx in ((4, 3), (7, 6)):
            wrist = pose_data[wrist_idx]
            elbow = pose_data[elbow_idx]
            if wrist[0] > 1 and wrist[1] > 1:
                wx = wrist[0] * scale_x
                wy = wrist[1] * scale_y
                cv2.circle(
                    wrist_protect,
                    (int(round(wx)), int(round(wy))),
                    max(14, int(round(24 * scale_y))),
                    255,
                    -1,
                )
                if elbow[0] > 1 and elbow[1] > 1:
                    ex, ey = elbow[0] * scale_x, elbow[1] * scale_y
                    palm_x = wx + 0.35 * (wx - ex)
                    palm_y = wy + 0.35 * (wy - ey)
                    cv2.circle(
                        wrist_protect,
                        (int(round(np.clip(palm_x, 0, w - 1))), int(round(np.clip(palm_y, 0, h - 1)))),
                        max(12, int(round(20 * scale_y))),
                        255,
                        -1,
                    )

    protected = np.isin(parse_array, [1, 2, 3, 9, 10, 11, 16]) | (wrist_protect > 0)

    # 2) Identify lower garment + exposed leg region (`skirt`, `pants`, `dress`, `belt`, `left_leg`, `right_leg`)
    lower_cloth_only = np.isin(parse_array, [5, 6, 7, 8])
    lower_all = np.isin(parse_array, [5, 6, 7, 8, 12, 13])

    valid_shoulders = []
    valid_hips = []
    if len(pose_data) >= 12:
        valid_shoulders = [p for p in (pose_data[2], pose_data[5]) if p[0] > 1 and p[1] > 1]
        valid_hips = [p for p in (pose_data[8], pose_data[11]) if p[0] > 1 and p[1] > 1]

    cloth_rows = np.where(lower_cloth_only.any(axis=1))[0]
    all_lower_rows = np.where(lower_all.any(axis=1))[0]
    if all_lower_rows.size == 0:
        return mask

    if cloth_rows.size > 0:
        y_waist_start = int(cloth_rows[0])
    elif valid_hips:
        y_waist_start = max(0, int(round(min(p[1] * scale_y for p in valid_hips) - 18 * scale_y)))
    else:
        y_waist_start = int(all_lower_rows[0])

    shoe_rows = np.where(np.isin(parse_array, [9, 10]).any(axis=1))[0]
    y_lower_bot = int(all_lower_rows[-1])
    if shoe_rows.size > 0:
        y_shoes_top = int(shoe_rows[0])
        if y_shoes_top > y_waist_start + int(round(24 * scale_y)):
            y_lower_bot = max(y_lower_bot, y_shoes_top - 1)
            y_lower_bot = min(y_lower_bot, int(all_lower_rows[-1]) + int(round(12 * scale_y)))

    # 3) Bridge exposed bare midriff (e.g., crop top above high-waisted jeans) into the dress torso
    apron = np.zeros((h, w), dtype=np.uint8)
    upper_rows = np.where(np.isin(parse_array, [4, 7]).any(axis=1))[0]
    if valid_shoulders:
        sh_xs = [p[0] * scale_x for p in valid_shoulders]
        sh_cx = sum(sh_xs) / len(sh_xs)
        sh_y = sum(p[1] * scale_y for p in valid_shoulders) / len(valid_shoulders)
        sh_w = abs(sh_xs[0] - sh_xs[1]) if len(valid_shoulders) == 2 else max(48.0 * scale_x, w * 0.28)
        y_top_torso = int(round(sh_y + 0.18 * sh_w))
    elif upper_rows.size > 0:
        up_cols = np.where(np.isin(parse_array[upper_rows[0]], [4, 7]))[0]
        sh_cx = float(np.mean(up_cols)) if up_cols.size else w * 0.5
        sh_w = max(48.0 * scale_x, float(up_cols[-1] - up_cols[0] + 1) * 0.85 if up_cols.size else w * 0.28)
        y_top_torso = int(upper_rows[0])
    else:
        sh_cx = w * 0.5
        sh_w = w * 0.28
        y_top_torso = max(0, y_waist_start - int(round(80 * scale_y)))

    if valid_hips:
        hp_xs = [p[0] * scale_x for p in valid_hips]
        hp_cx = sum(hp_xs) / len(hp_xs)
        hp_w = max(abs(hp_xs[0] - hp_xs[1]) * 1.45 if len(valid_hips) == 2 else sh_w * 0.95, sh_w * 0.85)
    elif cloth_rows.size > 0:
        hip_sample_rows = cloth_rows[: max(1, min(15, cloth_rows.size))]
        hip_cols = [np.where(lower_cloth_only[r])[0] for r in hip_sample_rows]
        hip_widths = [int(c[-1] - c[0] + 1) for c in hip_cols if c.size >= 2]
        hp_w = float(np.median(hip_widths)) if hip_widths else sh_w * 0.95
        hp_cx = float(np.median([0.5 * (c[0] + c[-1]) for c in hip_cols if c.size >= 2])) if hip_widths else sh_cx
    else:
        hp_cx = sh_cx
        hp_w = sh_w * 0.95

    if y_waist_start > y_top_torso:
        torso_pts = np.array(
            [
                [int(round(max(0, sh_cx - sh_w * 0.56))), y_top_torso],
                [int(round(min(w - 1, sh_cx + sh_w * 0.56))), y_top_torso],
                [int(round(min(w - 1, hp_cx + max(sh_w, hp_w) * 0.58))), y_waist_start + int(round(12 * scale_y))],
                [int(round(max(0, hp_cx - max(sh_w, hp_w) * 0.58))), y_waist_start + int(round(12 * scale_y))],
            ],
            dtype=np.int32,
        )
        cv2.fillConvexPoly(apron, torso_pts, 255)

    # 4) Fill row-by-row across BOTH legs + inner-leg gap with an A-line dress skirt envelope
    span_h = max(1, y_lower_bot - y_waist_start)
    base_skirt_w = max(hp_w, sh_w * 0.92)
    for y in range(max(0, y_waist_start), min(h, y_lower_bot + 1)):
        cols = np.where(lower_all[y])[0]
        if cols.size == 0:
            continue
        x_l = int(cols[0])
        x_r = int(cols[-1])
        frac = min(1.0, max(0.0, (y - y_waist_start) / float(span_h)))
        # Ensure skinny/straight jeans don't pinch the dress apron above knees; flare smoothly down to ~70% length
        flare_factor = 1.0 + 0.20 * min(1.0, frac / 0.72)
        min_w = base_skirt_w * flare_factor
        cx = 0.5 * (x_l + x_r)
        if (x_r - x_l + 1) < min_w and frac <= 0.85:
            x_l = min(x_l, int(round(cx - 0.5 * min_w)))
            x_r = max(x_r, int(round(cx + 0.5 * min_w)))
        x_l = max(0, x_l - int(round(6 * scale_x)))
        x_r = min(w - 1, x_r + int(round(6 * scale_x)))
        # Respect wrist/hand cutouts on row y so skirt flare never erases arms resting by the hips
        allowed_cols = np.where(wrist_protect[y, x_l : x_r + 1] == 0)[0]
        if allowed_cols.size > 0:
            apron[y, x_l + allowed_cols] = 255

    # Close any vertical 1-2 row holes and smooth boundary
    apron = cv2.morphologyEx(apron, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    apron = cv2.dilate(apron, np.ones((5, 5), np.uint8), iterations=1)

    updated = np.where((apron > 0) & (~protected), 255, mask_np)
    return Image.fromarray(updated.astype(np.uint8))


def run_human_parsing(parsing_model, human_img: Image.Image) -> tuple[Image.Image, object]:
    """Run SCHP ATR + LIP ONNX human parsing at 384x512 matching app_VTON.py."""
    resized = human_img.resize((settings.preprocess_width, settings.preprocess_height), Image.LANCZOS)
    return parsing_model(resized)


def compute_clothing_mask(
    *,
    category: str,
    model_parse: Image.Image,
    keypoints: dict,
    human_img: Image.Image,
    auto_mask: bool = True,
    garment_description: str = "",
    allow_untucked: bool = True,
) -> tuple[Image.Image, Image.Image]:
    """Generate binary inpaint mask (768x1024) and gray preview mask via utils_mask.get_mask_location."""
    import torch
    from torchvision import transforms
    from torchvision.transforms.functional import to_pil_image
    from utils_mask import get_mask_location

    tensor_transform = transforms.Compose(
        [
            transforms.ToTensor(),
            transforms.Normalize([0.5], [0.5]),
        ]
    )

    if auto_mask:
        mask, _ = get_mask_location("hd", category, model_parse, keypoints)
        mask = refine_upper_shoulder_mask(mask, category, model_parse, keypoints)
        mask = extend_untucked_upper_mask(
            mask,
            category,
            model_parse,
            keypoints,
            garment_description=garment_description,
            allow_untucked=allow_untucked,
        )
        mask = extend_dress_skirt_mask(
            mask,
            category,
            model_parse,
            keypoints,
            garment_description=garment_description,
        )
        mask = mask.resize((settings.target_width, settings.target_height), Image.NEAREST)
    else:
        mask = Image.new("L", (settings.target_width, settings.target_height), 0)

    mask_gray_tensor = (1 - transforms.ToTensor()(mask)) * tensor_transform(human_img)
    mask_gray = to_pil_image((mask_gray_tensor + 1.0) / 2.0)
    return mask, mask_gray
