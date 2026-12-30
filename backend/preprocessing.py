from dataclasses import dataclass
from PIL import Image

from config import settings


@dataclass
class StitchMetadata:
    enabled: bool
    final_background: Image.Image | None = None
    left_final: int = 0
    top_final: int = 0
    crop_size: tuple[int, int] = (settings.target_width, settings.target_height)


def preprocess_person_image(
    human_img_orig: Image.Image,
    auto_crop: bool = True,
) -> tuple[Image.Image, StitchMetadata]:
    """
    Matches FurkanGozukara/IDM-VTON app_VTON.py auto_crop_upload + start_tryon stitching prep:
    - Crops to centered 3:4 portrait aspect ratio and resizes to 768x1024 when auto_crop=True.
    - Stores scaled original background & crop coordinates so generated 768x1024 output
      can be stitched cleanly back onto the full frame without altering outside regions.
    """
    orig = human_img_orig.convert("RGB")
    if not auto_crop:
        resized = orig.resize((settings.target_width, settings.target_height), Image.LANCZOS)
        return resized, StitchMetadata(enabled=False)

    orig_w, orig_h = orig.size
    target_width = int(min(orig_w, orig_h * (3 / 4)))
    target_height = int(min(orig_h, orig_w * (4 / 3)))
    left_orig = (orig_w - target_width) / 2
    top_orig = (orig_h - target_height) / 2
    right_orig = (orig_w + target_width) / 2
    bottom_orig = (orig_h + target_height) / 2

    cropped_img = orig.crop((left_orig, top_orig, right_orig, bottom_orig))
    model_input_img = cropped_img.resize(
        (settings.target_width, settings.target_height),
        Image.LANCZOS,
    )

    scale_factor = settings.target_height / orig_h
    final_w = max(1, int(orig_w * scale_factor))
    final_h = settings.target_height
    final_background = orig.resize((final_w, final_h), Image.LANCZOS)

    left_final = int(left_orig * scale_factor)
    top_final = int(top_orig * scale_factor)
    crop_width_final = max(1, int(target_width * scale_factor))
    crop_height_final = max(1, int(target_height * scale_factor))

    return model_input_img, StitchMetadata(
        enabled=True,
        final_background=final_background,
        left_final=left_final,
        top_final=top_final,
        crop_size=(crop_width_final, crop_height_final),
    )


def stitch_generated_result(generated_img: Image.Image, stitch: StitchMetadata) -> Image.Image:
    if not stitch.enabled or stitch.final_background is None:
        return generated_img
    final_img = stitch.final_background.copy()
    gen_resized = generated_img.resize(stitch.crop_size, Image.LANCZOS)
    final_img.paste(gen_resized, (stitch.left_final, stitch.top_final))
    return final_img
