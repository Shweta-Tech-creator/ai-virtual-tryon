"""Programmatic flat-lay garment blueprints and seamless fabric quilting utilities."""

from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np
from PIL import Image

TARGET_GARMENT_TYPES = ("shirt", "tshirt", "pant", "shorts", "dress", "hoodie")

GARMENT_TO_TRYON_CATEGORY = {
    "shirt": "upper_body",
    "tshirt": "upper_body",
    "hoodie": "upper_body",
    "pant": "lower_body",
    "shorts": "lower_body",
    "dress": "dresses",
}

GARMENT_TYPE_LABELS = {
    "shirt": "button-down collared long-sleeve dress shirt",
    "tshirt": "relaxed crew-neck short-sleeve t-shirt",
    "pant": "tailored full-length straight-leg trousers pants",
    "shorts": "casual mid-thigh tailored shorts",
    "dress": "fitted-waist knee-length A-line dress",
    "hoodie": "heavyweight pullover hoodie with hood, drawstrings and kangaroo pocket",
}


@dataclass(frozen=True)
class GarmentBlueprint:
    garment_type: str
    mask: Image.Image          # 'L' 768x1024 (255 inside garment silhouette, 0 outside)
    control_image: Image.Image  # 'RGB' 768x1024 white Canny-like contours & seams on black
    shading_map: np.ndarray     # float32 (1024, 768) shading multipliers ~0.78..1.05
    prompt_suffix: str


def validate_redesign_garment_type(garment_type: str) -> str:
    clean = (garment_type or "").strip().lower().replace("-", "").replace("_", "")
    aliases = {
        "tshirts": "tshirt",
        "tee": "tshirt",
        "shirts": "shirt",
        "pants": "pant",
        "trouser": "pant",
        "trousers": "pant",
        "jeans": "pant",
        "short": "shorts",
        "dresses": "dress",
        "onepiece": "dress",
        "hoodies": "hoodie",
        "sweatshirt": "hoodie",
    }
    clean = aliases.get(clean, clean)
    if clean not in TARGET_GARMENT_TYPES:
        raise ValueError(
            f"Unsupported garment_type '{garment_type}'. Expected one of {TARGET_GARMENT_TYPES}."
        )
    return clean


def _poly(pts: list[tuple[int, int]]) -> np.ndarray:
    return np.array(pts, dtype=np.int32).reshape((-1, 1, 2))


def _draw_seam(edges: np.ndarray, pts: list[tuple[int, int]], thickness: int = 2, closed: bool = False) -> None:
    arr = np.array(pts, dtype=np.int32).reshape((-1, 1, 2))
    cv2.polylines(edges, [arr], isClosed=closed, color=255, thickness=thickness, lineType=cv2.LINE_AA)


def build_garment_blueprint(garment_type: str, width: int = 768, height: int = 1024) -> GarmentBlueprint:
    """Create crisp 768x1024 silhouette mask, ControlNet seam/edge map, and soft 3D fold shading."""
    gtype = validate_redesign_garment_type(garment_type)
    mask = np.zeros((height, width), dtype=np.uint8)
    edges = np.zeros((height, width), dtype=np.uint8)
    shadow_acc = np.zeros((height, width), dtype=np.float32)

    cx = width // 2

    if gtype == "tshirt":
        # Crew-neck relaxed boxy T-shirt centered nicely
        outer = [
            (cx - 88, 178), (cx - 190, 210), (cx - 302, 355), (cx - 232, 438),
            (cx - 168, 378), (cx - 176, 848), (cx + 176, 848), (cx + 168, 378),
            (cx + 232, 438), (cx + 302, 355), (cx + 190, 210), (cx + 88, 178),
        ]
        cv2.fillPoly(mask, [_poly(outer)], 255)
        # Scooped front neck cutout stays lightly shaded inside collar
        cv2.ellipse(mask, (cx, 178), (82, 42), 0, 0, 180, 255, -1)
        # Silhouette contour
        _draw_seam(edges, outer, thickness=3, closed=True)
        # Ribbed crew neck collar band
        cv2.ellipse(edges, (cx, 178), (84, 52), 0, 0, 180, 255, 3, cv2.LINE_AA)
        cv2.ellipse(edges, (cx, 178), (74, 38), 0, 0, 180, 255, 2, cv2.LINE_AA)
        # Sleeve seams & bottom stitch
        _draw_seam(edges, [(cx - 186, 212), (cx - 168, 378)], thickness=2)
        _draw_seam(edges, [(cx + 186, 212), (cx + 168, 378)], thickness=2)
        _draw_seam(edges, [(cx - 174, 832), (cx + 174, 832)], thickness=2)
        # Neck interior shadow
        cv2.ellipse(shadow_acc, (cx, 178), (80, 46), 0, 0, 180, 0.22, -1)

    elif gtype == "shirt":
        # Long-sleeve button-down dress shirt with pointed collar, cuffs, curved hem
        outer = [
            (cx - 76, 152), (cx - 184, 196), (cx - 328, 695), (cx - 266, 725),
            (cx - 172, 358), (cx - 168, 864), (cx - 90, 882), (cx, 888),
            (cx + 90, 882), (cx + 168, 864), (cx + 172, 358), (cx + 266, 725),
            (cx + 328, 695), (cx + 184, 196), (cx + 76, 152),
        ]
        cv2.fillPoly(mask, [_poly(outer)], 255)
        _draw_seam(edges, outer, thickness=3, closed=True)
        # Pointed collar flaps
        _draw_seam(edges, [(cx - 76, 152), (cx - 95, 224), (cx - 16, 238), (cx, 192)], thickness=3)
        _draw_seam(edges, [(cx + 76, 152), (cx + 95, 224), (cx + 16, 238), (cx, 192)], thickness=3)
        # Placket + buttons
        _draw_seam(edges, [(cx - 14, 212), (cx - 14, 884)], thickness=2)
        _draw_seam(edges, [(cx + 14, 212), (cx + 14, 884)], thickness=2)
        for by in range(258, 840, 108):
            cv2.circle(edges, (cx, by), 7, 255, 2, cv2.LINE_AA)
        # Armholes & sleeve cuffs
        _draw_seam(edges, [(cx - 182, 198), (cx - 172, 358)], thickness=2)
        _draw_seam(edges, [(cx + 182, 198), (cx + 172, 358)], thickness=2)
        _draw_seam(edges, [(cx - 318, 660), (cx - 258, 688)], thickness=2)
        _draw_seam(edges, [(cx + 318, 660), (cx + 258, 688)], thickness=2)
        cv2.ellipse(shadow_acc, (cx, 165), (68, 34), 0, 0, 180, 0.24, -1)

    elif gtype == "hoodie":
        # Heavyweight hoodie with hood above shoulders, drawcords, ribbed cuffs, kangaroo pocket
        outer = [
            (cx - 102, 194), (cx - 200, 228), (cx - 332, 685), (cx - 266, 712),
            (cx - 178, 390), (cx - 188, 858), (cx + 188, 858), (cx + 178, 390),
            (cx + 266, 712), (cx + 332, 685), (cx + 200, 228), (cx + 102, 194),
        ]
        hood = [
            (cx - 102, 194), (cx - 118, 128), (cx - 72, 74), (cx, 64),
            (cx + 72, 74), (cx + 118, 128), (cx + 102, 194),
        ]
        cv2.fillPoly(mask, [_poly(outer)], 255)
        cv2.fillPoly(mask, [_poly(hood)], 255)
        _draw_seam(edges, outer, thickness=3, closed=True)
        _draw_seam(edges, hood, thickness=3, closed=False)
        # Hood neckline overlap + drawstrings
        cv2.ellipse(edges, (cx, 178), (94, 62), 0, 0, 180, 255, 3, cv2.LINE_AA)
        _draw_seam(edges, [(cx - 28, 222), (cx - 32, 355)], thickness=3)
        _draw_seam(edges, [(cx + 28, 222), (cx + 32, 355)], thickness=3)
        # Ribbed waist band & sleeve cuffs
        _draw_seam(edges, [(cx - 186, 800), (cx + 186, 800)], thickness=2)
        _draw_seam(edges, [(cx - 318, 642), (cx - 254, 668)], thickness=2)
        _draw_seam(edges, [(cx + 318, 642), (cx + 254, 668)], thickness=2)
        # Kangaroo pocket
        pocket = [
            (cx - 108, 620), (cx - 144, 715), (cx - 134, 790),
            (cx + 134, 790), (cx + 144, 715), (cx + 108, 620),
        ]
        _draw_seam(edges, pocket, thickness=2, closed=True)
        cv2.ellipse(shadow_acc, (cx, 160), (76, 54), 0, 0, 360, 0.25, -1)
        cv2.fillPoly(shadow_acc, [_poly(pocket)], 0.08)

    elif gtype == "pant":
        # Tailored full-length straight/wide-leg trousers cleanly framed on 768x1024
        outer = [
            (cx - 136, 132), (cx + 136, 132), (cx + 162, 310), (cx + 182, 902),
            (cx + 42, 902), (cx, 412), (cx - 42, 902), (cx - 182, 902),
            (cx - 162, 310),
        ]
        cv2.fillPoly(mask, [_poly(outer)], 255)
        _draw_seam(edges, outer, thickness=3, closed=True)
        # Waistband + fly + side pockets
        _draw_seam(edges, [(cx - 140, 178), (cx + 140, 178)], thickness=3)
        _draw_seam(edges, [(cx, 178), (cx, 355)], thickness=2)
        _draw_seam(edges, [(cx - 142, 200), (cx - 104, 305)], thickness=2)
        _draw_seam(edges, [(cx + 142, 200), (cx + 104, 305)], thickness=2)
        for lx in (-98, -42, 42, 98):
            _draw_seam(edges, [(cx + lx, 134), (cx + lx, 176)], thickness=2)
        # Soft center crease down each pant leg
        _draw_seam(edges, [(cx - 88, 280), (cx - 112, 892)], thickness=1)
        _draw_seam(edges, [(cx + 88, 280), (cx + 112, 892)], thickness=1)

    elif gtype == "shorts":
        # Crisp mid-thigh casual shorts centered vertically
        outer = [
            (cx - 154, 240), (cx + 154, 240), (cx + 184, 410), (cx + 210, 695),
            (cx + 38, 705), (cx, 510), (cx - 38, 705), (cx - 210, 695),
            (cx - 184, 410),
        ]
        cv2.fillPoly(mask, [_poly(outer)], 255)
        _draw_seam(edges, outer, thickness=3, closed=True)
        _draw_seam(edges, [(cx - 158, 294), (cx + 158, 294)], thickness=3)
        _draw_seam(edges, [(cx, 294), (cx, 468)], thickness=2)
        _draw_seam(edges, [(cx - 160, 320), (cx - 118, 430)], thickness=2)
        _draw_seam(edges, [(cx + 160, 320), (cx + 118, 430)], thickness=2)
        _draw_seam(edges, [(cx - 206, 672), (cx - 42, 680)], thickness=2)
        _draw_seam(edges, [(cx + 206, 672), (cx + 42, 680)], thickness=2)

    elif gtype == "dress":
        # Continuous fitted-waist A-line knee-length one-piece dress (soft curves, no horizontal waist cut line)
        outer = [
            (cx - 82, 148), (cx - 142, 166), (cx - 182, 200), (cx - 206, 260),
            (cx - 148, 302), (cx - 104, 286), (cx - 102, 418), (cx - 172, 650),
            (cx - 232, 872), (cx - 110, 886), (cx, 890), (cx + 110, 886),
            (cx + 232, 872), (cx + 172, 650), (cx + 102, 418), (cx + 104, 286),
            (cx + 148, 302), (cx + 206, 260), (cx + 182, 200), (cx + 142, 166),
            (cx + 82, 148), (cx + 54, 194), (cx, 222), (cx - 54, 194),
        ]
        cv2.fillPoly(mask, [_poly(outer)], 255)
        _draw_seam(edges, outer, thickness=2, closed=True)
        # Continuous princess seams & subtle vertical drape folds (zero horizontal belt bar)
        _draw_seam(edges, [(cx - 54, 198), (cx - 64, 418), (cx - 138, 872)], thickness=1)
        _draw_seam(edges, [(cx + 54, 198), (cx + 64, 418), (cx + 138, 872)], thickness=1)
        for px0, px1 in ((-22, -52), (22, 52)):
            _draw_seam(edges, [(cx + px0, 420), (cx + px1, 872)], thickness=1)
            cv2.line(shadow_acc, (cx + px0, 420), (cx + px1, 872), 0.06, 6)
        cv2.ellipse(shadow_acc, (cx, 178), (62, 40), 0, 0, 180, 0.14, -1)

    # Smooth 3D cylindrical volume shading inside the garment mask (bright center -> soft side falloff)
    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    max_d = max(1.0, float(dist.max()))
    norm_d = np.clip(dist / max_d, 0.0, 1.0)
    cylinder = 0.84 + 0.20 * np.sqrt(norm_d)
    shadow_blur = cv2.GaussianBlur(shadow_acc, (31, 31), 0)
    shading = np.clip(cylinder - shadow_blur, 0.72, 1.05).astype(np.float32)

    edges_rgb = np.stack([edges, edges, edges], axis=-1)
    return GarmentBlueprint(
        garment_type=gtype,
        mask=Image.fromarray(mask, mode="L"),
        control_image=Image.fromarray(edges_rgb, mode="RGB"),
        shading_map=shading,
        prompt_suffix=GARMENT_TYPE_LABELS[gtype],
    )


def _extract_fabric_sample_and_color(source_pil: Image.Image) -> tuple[np.ndarray, str, bool]:
    """
    Crop the interior fabric swatch from an uploaded garment or cloth photo and estimate
    its dominant color words & whether it contains a texture/pattern.
    """
    rgb = np.array(source_pil.convert("RGB"), dtype=np.uint8)
    h, w = rgb.shape[:2]

    # Identify non-background pixels (ignore pure white/near-white studio backgrounds)
    max_c = rgb.max(axis=2)
    min_c = rgb.min(axis=2)
    sat = max_c - min_c
    fg = (max_c < 242) | (sat > 20)
    if float(fg.mean()) < 0.06:
        fg = np.ones((h, w), dtype=bool)

    ys, xs = np.where(fg)
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    # Focus on the center 55% of the foreground bbox to capture clean fabric interior without hems
    bw = max(16, x1 - x0)
    bh = max(16, y1 - y0)
    cy0 = y0 + int(0.22 * bh)
    cy1 = y0 + int(0.76 * bh)
    cx0 = x0 + int(0.22 * bw)
    cx1 = x0 + int(0.78 * bw)
    crop = rgb[cy0:cy1, cx0:cx1]
    if crop.size < 64:
        crop = rgb[y0 : y1 + 1, x0 : x1 + 1]

    # Build a mirror-tiled swatch so repeating fabric fills cleanly without border seams
    swatch = cv2.resize(crop, (192, 192), interpolation=cv2.INTER_AREA)
    mir_h = np.concatenate([swatch, swatch[:, ::-1, :]], axis=1)
    seamless_tile = np.concatenate([mir_h, mir_h[::-1, :, :]], axis=0)  # 384x384

    # Estimate dominant color description
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    med_rgb = np.median(crop.reshape(-1, 3), axis=0)
    med_v = float(np.median(hsv[:, :, 2]))
    med_s = float(np.median(hsv[:, :, 1]))
    med_h = float(np.median(hsv[:, :, 0])) * 2.0  # 0..360 deg

    std_luma = float(np.std(cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)))
    is_patterned = std_luma >= 22.0 or float(np.std(hsv[:, :, 0])) >= 18.0

    if med_v < 52:
        color_desc = "deep charcoal black" if med_v > 28 else "jet black"
    elif med_s < 32:
        if med_v > 210:
            color_desc = "crisp off-white"
        elif med_v > 145:
            color_desc = "light heather grey"
        else:
            color_desc = "medium slate grey"
    else:
        if med_h < 15 or med_h >= 340:
            hue_name = "red"
        elif med_h < 38:
            hue_name = "orange terracotta"
        elif med_h < 65:
            hue_name = "warm yellow mustard"
        elif med_h < 160:
            hue_name = "green"
        elif med_h < 200:
            hue_name = "teal cyan"
        elif med_h < 252:
            hue_name = "navy blue" if med_v < 115 else "blue"
        elif med_h < 292:
            hue_name = "purple violet"
        else:
            hue_name = "pink magenta"
        if med_v < 95 and "navy" not in hue_name:
            color_desc = f"dark {hue_name}"
        elif med_v > 195 and med_s < 110:
            color_desc = f"pastel {hue_name}"
        else:
            color_desc = hue_name

    if med_rgb.size == 0:
        color_desc = "neutral"

    return seamless_tile, color_desc, is_patterned


def prepare_fabric_redesign_inputs(
    source_pil: Image.Image,
    garment_type: str,
    style_note: str = "",
) -> tuple[Image.Image, GarmentBlueprint, str, str]:
    """
    Generate a shaded fabric-quilted initial image + ControlNet blueprint + SDXL prompt
    ready for StableDiffusionXLControlNetImg2ImgPipeline + IP-Adapter-Plus.
    """
    blueprint = build_garment_blueprint(garment_type)
    tile, color_desc, is_patterned = _extract_fabric_sample_and_color(source_pil)

    h, w = blueprint.shading_map.shape
    reps_y = (h + tile.shape[0] - 1) // tile.shape[0]
    reps_x = (w + tile.shape[1] - 1) // tile.shape[1]
    tiled = np.tile(tile, (reps_y, reps_x, 1))[:h, :w].astype(np.float32)

    shading = blueprint.shading_map
    if color_desc in ("light heather grey", "medium slate grey", "crisp off-white") or color_desc.startswith("pastel "):
        # Avoid over-brightening light/grey fabrics so they retain distinct tone & texture against studio white
        shading = np.clip(shading * 0.88, 0.68, 0.94).astype(np.float32)

    shaded = np.clip(tiled * shading[:, :, None], 0, 255)
    mask_alpha = cv2.GaussianBlur(np.array(blueprint.mask, dtype=np.float32) / 255.0, (9, 9), 0)[:, :, None]
    studio_bg = np.full((h, w, 3), 247.0, dtype=np.float32)
    composed = shaded * mask_alpha + studio_bg * (1.0 - mask_alpha)
    init_img = Image.fromarray(np.clip(composed, 0, 255).astype(np.uint8), mode="RGB")

    pattern_phrase = "preserving exact fabric pattern, motif, weave and texture" if is_patterned else "rich realistic woven cloth texture and subtle seams"
    tone_clause = (
        f", maintaining authentic medium-value {color_desc} color clearly distinct from background without bleaching white"
        if color_desc in ("light heather grey", "medium slate grey", "crisp off-white") or color_desc.startswith("pastel ")
        else ""
    )
    dress_clause = (
        ", continuous full-length one-piece dress silhouette with natural waist seam"
        if blueprint.garment_type == "dress"
        else ""
    )
    extra = (style_note or "").strip()
    extra_clause = f", {extra}" if extra else ""
    prompt = (
        f"Clean studio flat-lay product photograph of one {color_desc} {blueprint.prompt_suffix}, "
        f"{pattern_phrase}{tone_clause}{dress_clause}{extra_clause}, neatly tailored on pure white studio background, sharp stitching, high detail, 8k fashion catalog"
    )
    negative_prompt = (
        "person, human body, model wearing, mannequin head, hands, legs, multiple clothes, collage, "
        "two-piece, crop top and skirt, thick black belt, washed out bleached white, "
        "blurry, distorted seams, dark background, text watermark, low quality"
    )
    return init_img, blueprint, prompt, negative_prompt


def enforce_studio_background(generated_pil: Image.Image, blueprint: GarmentBlueprint) -> Image.Image:
    """Keep SDXL studio garment shading near seams while keeping outer studio backdrop crisp white."""
    gen_rgb = np.array(generated_pil.convert("RGB").resize(blueprint.mask.size, Image.LANCZOS), dtype=np.float32)
    mask_np = np.array(blueprint.mask, dtype=np.uint8)
    dilated = cv2.dilate(mask_np, np.ones((21, 21), np.uint8), iterations=1)
    alpha = cv2.GaussianBlur(dilated.astype(np.float32) / 255.0, (19, 19), 0)[:, :, None]
    studio_bg = np.full_like(gen_rgb, 248.0)
    blended = gen_rgb * alpha + studio_bg * (1.0 - alpha)
    return Image.fromarray(np.clip(blended, 0, 255).astype(np.uint8), mode="RGB")
