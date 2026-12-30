from dataclasses import dataclass
from PIL import Image

from config import settings

VALID_CATEGORIES = ("upper_body", "lower_body", "dresses")
VALID_ENGINES = ("auto", "idm_vton", "fashn_vton_1_5")
VALID_GARMENT_PHOTO_TYPES = ("auto", "flat-lay", "model")
VALID_SEGMENTATION_FREE = ("auto", "true", "false")

FASHN_CATEGORY_MAP = {
    "upper_body": "tops",
    "lower_body": "bottoms",
    "dresses": "one-pieces",
}

DEFAULT_CATEGORY_DESCRIPTIONS = {
    "upper_body": "fashion upper-body garment",
    "lower_body": "fashion lower-body garment",
    "dresses": "fashion dress",
}


@dataclass
class PreparedGarment:
    garment_image: Image.Image
    category: str
    description: str
    model_prompt: str
    cloth_prompt: str
    negative_prompt: str


def validate_category(category: str) -> str:
    clean = (category or "").strip()
    if clean not in VALID_CATEGORIES:
        raise ValueError(f"Unsupported garment category '{category}'. Expected one of {VALID_CATEGORIES}.")
    return clean


def validate_engine(engine: str) -> str:
    clean = (engine or "auto").strip().lower()
    if clean not in VALID_ENGINES:
        raise ValueError(f"Unsupported try-on engine '{engine}'. Expected one of {VALID_ENGINES}.")
    return clean


def resolve_engine(category: str, requested_engine: str) -> str:
    """Route lower_body and dresses to FASHN VTON v1.5 by default when engine='auto'."""
    valid_cat = validate_category(category)
    valid_engine = validate_engine(requested_engine)
    if valid_engine == "auto":
        return "fashn_vton_1_5" if valid_cat in ("lower_body", "dresses") else "idm_vton"
    return valid_engine


def validate_garment_photo_type(photo_type: str) -> str:
    clean = (photo_type or "auto").strip().lower()
    if clean not in VALID_GARMENT_PHOTO_TYPES:
        raise ValueError(
            f"Unsupported garment_photo_type '{photo_type}'. Expected one of {VALID_GARMENT_PHOTO_TYPES}."
        )
    return clean


def resolve_segmentation_free(category: str, value: str | None = "auto") -> bool:
    """
    Default to maskless generation (segmentation_free=True, official FASHN v1.5 default)
    when set to 'auto'. For lower_body try-ons in 'auto' mode, fashn_vton_service
    selectively disables maskless mode only when replacing long trousers with a shorter
    skirt or shorts.
    """
    validate_category(category)
    clean = (value or "auto").strip().lower()
    if clean not in VALID_SEGMENTATION_FREE:
        raise ValueError(
            f"Unsupported segmentation_free '{value}'. Expected one of {VALID_SEGMENTATION_FREE}."
        )
    if clean == "true":
        return True
    if clean == "false":
        return False
    return True


def prepare_garment_inputs(
    garment_img: Image.Image,
    category: str,
    garment_description: str,
) -> PreparedGarment:
    valid_cat = validate_category(category)
    desc = (garment_description or "").strip() or DEFAULT_CATEGORY_DESCRIPTIONS[valid_cat]
    resized = garment_img.convert("RGB").resize(
        (settings.target_width, settings.target_height),
        Image.LANCZOS,
    )
    return PreparedGarment(
        garment_image=resized,
        category=valid_cat,
        description=desc,
        model_prompt=f"model is wearing {desc}",
        cloth_prompt=f"a photo of {desc}",
        negative_prompt="monochrome, lowres, bad anatomy, worst quality, low quality",
    )
