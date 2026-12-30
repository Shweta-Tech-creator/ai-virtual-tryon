from PIL import Image

from config import settings


def run_openpose_keypoints(openpose_model, human_img: Image.Image) -> dict:
    """Extract OpenPose 18 body keypoints on 384x512 resized input matching app_VTON.py."""
    resized = human_img.resize((settings.preprocess_width, settings.preprocess_height), Image.LANCZOS)
    return openpose_model(resized)


def run_densepose_image(densepose_bundle: dict, human_img: Image.Image) -> Image.Image:
    """
    Generate DensePose dp_segm visualization using the startup-cached Detectron2 DefaultPredictor
    and ApplyNet ShowAction context, matching app_VTON.py lines 254-265 without reloading weights per request.
    """
    import torch
    from detectron2.data.detection_utils import convert_PIL_to_numpy, _apply_exif_orientation
    import apply_net

    predictor = densepose_bundle["predictor"]
    context = densepose_bundle["context"]

    human_img_arg = _apply_exif_orientation(
        human_img.resize((settings.preprocess_width, settings.preprocess_height), Image.LANCZOS)
    )
    human_img_bgr = convert_PIL_to_numpy(human_img_arg, format="BGR")

    with torch.no_grad():
        outputs = predictor(human_img_bgr)["instances"]
        pose_bgr = apply_net.ShowAction.execute_on_outputs(
            context,
            {"image": human_img_bgr},
            outputs,
        )

    pose_rgb = pose_bgr[:, :, ::-1]
    return Image.fromarray(pose_rgb).resize((settings.target_width, settings.target_height), Image.LANCZOS)
