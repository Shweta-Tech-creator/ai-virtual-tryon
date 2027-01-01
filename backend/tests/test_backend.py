import ast
import io
from pathlib import Path
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import config  # noqa: E402
import database  # noqa: E402
import image_storage  # noqa: E402
import main  # noqa: E402
from garment_processing import prepare_garment_inputs, resolve_engine, resolve_segmentation_free  # noqa: E402
from human_parsing import extend_dress_skirt_mask, extend_untucked_upper_mask, refine_upper_shoulder_mask  # noqa: E402
from preprocessing import preprocess_person_image, stitch_generated_result  # noqa: E402


def _make_png_bytes(width: int = 240, height: int = 320, color=(40, 80, 120)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


class BackendApiTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp_path = Path(self._tmp.name)
        self._orig = {
            "uploads_dir": config.settings.uploads_dir,
            "results_dir": config.settings.results_dir,
            "masks_dir": config.settings.masks_dir,
            "videos_dir": config.settings.videos_dir,
            "tmp_dir": config.settings.tmp_dir,
            "db_path": config.settings.db_path,
        }
        object.__setattr__(config.settings, "uploads_dir", tmp_path / "uploads")
        object.__setattr__(config.settings, "results_dir", tmp_path / "results")
        object.__setattr__(config.settings, "masks_dir", tmp_path / "masks")
        object.__setattr__(config.settings, "videos_dir", tmp_path / "videos")
        object.__setattr__(config.settings, "tmp_dir", tmp_path / "tmp")
        object.__setattr__(config.settings, "db_path", tmp_path / "test.db")
        image_storage.ALLOWED_KINDS["uploads"] = config.settings.uploads_dir
        image_storage.ALLOWED_KINDS["results"] = config.settings.results_dir
        image_storage.ALLOWED_KINDS["masks"] = config.settings.masks_dir
        image_storage.ALLOWED_KINDS["videos"] = config.settings.videos_dir

    def tearDown(self):
        for key, val in self._orig.items():
            object.__setattr__(config.settings, key, val)
        image_storage.ALLOWED_KINDS["uploads"] = config.settings.uploads_dir
        image_storage.ALLOWED_KINDS["results"] = config.settings.results_dir
        image_storage.ALLOWED_KINDS["masks"] = config.settings.masks_dir
        image_storage.ALLOWED_KINDS["videos"] = config.settings.videos_dir
        self._tmp.cleanup()

    def test_all_backend_and_core_python_files_parse_cleanly(self):
        core_files = [
            BACKEND_DIR / "idm_vton_core" / "src" / "tryon_pipeline.py",
            BACKEND_DIR / "idm_vton_core" / "src" / "unet_hacked_tryon.py",
            BACKEND_DIR / "idm_vton_core" / "src" / "unet_hacked_garmnet.py",
            BACKEND_DIR / "idm_vton_core" / "utils_mask.py",
            BACKEND_DIR / "idm_vton_core" / "apply_net.py",
            BACKEND_DIR / "idm_vton_core" / "preprocess" / "humanparsing" / "run_parsing.py",
            BACKEND_DIR / "idm_vton_core" / "preprocess" / "openpose" / "run_openpose.py",
            BACKEND_DIR / "fashn_vton_core" / "fashn_vton" / "pipeline.py",
            BACKEND_DIR / "fashn_vton_core" / "fashn_vton" / "tryon_mmdit.py",
            BACKEND_DIR / "fashn_vton_core" / "fashn_vton" / "dwpose" / "wholebody.py",
            BACKEND_DIR / "fashn_vton_core" / "fashn_human_parser" / "parser.py",
        ]
        py_files = list(BACKEND_DIR.glob("*.py")) + core_files
        self.assertGreater(len(py_files), 15)
        for py_file in py_files:
            source = py_file.read_text(encoding="utf-8")
            ast.parse(source, filename=str(py_file))

    def test_health_reports_honest_hardware_status(self):
        with TestClient(main.app) as client:
            resp = client.get("/health")
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["model_id"], "yisol/IDM-VTON")
            self.assertEqual(data["fashn_model_id"], "fashn-ai/fashn-vton-1.5")
            self.assertIn("hardware", data)
            self.assertIn("checkpoints", data)
            self.assertIn("CC BY-NC-SA 4.0", data["license"])
            self.assertIn("FASHN VTON v1.5", data["license"])
            if not data["hardware"]["cuda_available"]:
                self.assertFalse(data["inference_ready"])
                self.assertGreater(len(data["hardware"]["blocking_reasons"]), 0)

    def test_try_on_and_video_validation_and_honest_unavailable_without_gpu(self):
        with TestClient(main.app) as client:
            png = _make_png_bytes()
            bad_cat = client.post(
                "/api/v1/try-on",
                data={"category": "shoes", "garment_description": "sneakers"},
                files={
                    "person_image": ("person.png", png, "image/png"),
                    "garment_image": ("garment.png", png, "image/png"),
                },
            )
            self.assertEqual(bad_cat.status_code, 422)

            bad_img = client.post(
                "/api/v1/try-on",
                data={"category": "upper_body", "garment_description": "black shirt"},
                files={
                    "person_image": ("person.png", b"not-an-image", "image/png"),
                    "garment_image": ("garment.png", png, "image/png"),
                },
            )
            self.assertEqual(bad_img.status_code, 400)

            health = client.get("/health").json()
            if not health["inference_ready"]:
                resp = client.post(
                    "/api/v1/try-on",
                    data={
                        "category": "upper_body",
                        "garment_description": "Black oversized cotton shirt with full sleeves.",
                    },
                    files={
                        "person_image": ("person.png", png, "image/png"),
                        "garment_image": ("garment.png", png, "image/png"),
                    },
                )
                self.assertEqual(resp.status_code, 503)
                detail = resp.json()["detail"]
                self.assertIn("blocking_reasons", detail)

            if not health.get("fashn_ready"):
                f_resp = client.post(
                    "/api/v1/try-on",
                    data={
                        "category": "lower_body",
                        "engine": "auto",
                        "garment_description": "Black pleated mini skirt.",
                    },
                    files={
                        "person_image": ("person.png", png, "image/png"),
                        "garment_image": ("garment.png", png, "image/png"),
                    },
                )
                self.assertEqual(f_resp.status_code, 503)
                self.assertIn("FASHN VTON v1.5", f_resp.json()["detail"]["message"])

            # Seed a stored result to test results, gallery, save, video 503, and delete
            database.save_tryon_result(
                result_id="res_api_1",
                user_id="local_atelier_user",
                person_image_id="p1",
                garment_id="g1",
                person_file="p1.png",
                garment_file="g1.png",
                result_file="r1.png",
                mask_file="m1.png",
                category="upper_body",
                garment_description="White round-neck half-sleeve T-shirt.",
                denoise_steps=30,
                seed=42,
            )
            r_resp = client.get("/api/v1/results/res_api_1")
            self.assertEqual(r_resp.status_code, 200)
            self.assertEqual(r_resp.json()["result_id"], "res_api_1")

            if not health["video_ready"]:
                v_resp = client.post(
                    "/api/v1/video/generate",
                    json={"result_id": "res_api_1", "prompt": "Walk like a fashion runway model."},
                )
                self.assertEqual(v_resp.status_code, 503)

    def test_preprocessing_and_garment_prompts(self):
        wide_person = Image.new("RGB", (1200, 900), (200, 180, 160))
        model_input, stitch = preprocess_person_image(wide_person, auto_crop=True)
        self.assertEqual(model_input.size, (768, 1024))
        self.assertTrue(stitch.enabled)
        stitched = stitch_generated_result(model_input, stitch)
        self.assertEqual(stitched.size, stitch.final_background.size)

        garment = Image.new("RGB", (500, 500), (15, 15, 15))
        prep = prepare_garment_inputs(
            garment,
            "upper_body",
            "Black oversized cotton shirt with full sleeves.",
        )
        self.assertEqual(prep.garment_image.size, (768, 1024))
        self.assertEqual(
            prep.model_prompt,
            "model is wearing Black oversized cotton shirt with full sleeves.",
        )
        self.assertEqual(
            prep.cloth_prompt,
            "a photo of Black oversized cotton shirt with full sleeves.",
        )
        self.assertEqual(resolve_engine("lower_body", "auto"), "fashn_vton_1_5")
        self.assertEqual(resolve_engine("upper_body", "auto"), "idm_vton")
        self.assertEqual(resolve_engine("dresses", "auto"), "fashn_vton_1_5")
        self.assertEqual(resolve_engine("dresses", "idm_vton"), "idm_vton")
        self.assertEqual(resolve_engine("lower_body", "idm_vton"), "idm_vton")
        self.assertEqual(resolve_engine("upper_body", "fashn_vton_1_5"), "fashn_vton_1_5")
        self.assertTrue(resolve_segmentation_free("lower_body", "auto"))
        self.assertTrue(resolve_segmentation_free("dresses", "auto"))
        self.assertTrue(resolve_segmentation_free("upper_body", "auto"))
        self.assertTrue(resolve_segmentation_free("lower_body", "true"))
        self.assertFalse(resolve_segmentation_free("lower_body", "false"))

        import numpy as np

        fashn_core_dir = str(Path(__file__).resolve().parents[1] / "fashn_vton_core")
        if fashn_core_dir not in sys.path:
            sys.path.insert(0, fashn_core_dir)

        from fashn_human_parser import LABELS_TO_IDS
        from fashn_vton.preprocessing.agnostic import create_clothing_agnostic_image
        from fashn_vton_service import should_use_maskless_dress, should_use_maskless_lower_body

        person_seg = np.zeros((100, 100), dtype=np.int32)
        person_seg[30:50, 35:65] = LABELS_TO_IDS["pants"]  # hips span=30, fg=30
        person_seg[50:90, 35:45] = LABELS_TO_IDS["pants"]  # slim right calf
        person_seg[50:90, 55:65] = LABELS_TO_IDS["pants"]  # slim left calf (calf_fg=20 < 30)

        wide_seg = np.zeros((100, 100), dtype=np.int32)
        wide_seg[30:50, 40:60] = LABELS_TO_IDS["pants"]    # narrow hips span=20, fg=20
        wide_seg[50:90, 26:44] = LABELS_TO_IDS["pants"]    # wide right palazzo bell (18px)
        wide_seg[50:90, 56:74] = LABELS_TO_IDS["pants"]    # wide left palazzo bell (18px, fg=36, span=48)

        cargo_pants_seg = np.zeros((120, 80), dtype=np.int32)
        cargo_pants_seg[10:105, 20:60] = LABELS_TO_IDS["pants"]
        self.assertTrue(
            should_use_maskless_lower_body(
                person_seg=person_seg,
                garment_seg=cargo_pants_seg,
                garment_description="Fashion lower-body garment",
            )
        )

        skirt_seg = np.zeros((120, 80), dtype=np.int32)
        skirt_seg[15:75, 18:62] = LABELS_TO_IDS["skirt"]
        # Slim/straight pants + skirt stays maskless (avoids 127-gray background halo)
        self.assertTrue(
            should_use_maskless_lower_body(
                person_seg=person_seg,
                garment_seg=skirt_seg,
                garment_description="Fashion lower-body garment",
            )
        )
        # Wide flared palazzo trousers + skirt engages masked trouser erasure
        self.assertFalse(
            should_use_maskless_lower_body(
                person_seg=wide_seg,
                garment_seg=skirt_seg,
                garment_description="Fashion lower-body garment",
            )
        )
        # Wearing pants/jeans or wide trousers under 'dresses' engages masked outfit erasure
        self.assertFalse(should_use_maskless_dress(person_seg=person_seg))
        self.assertFalse(should_use_maskless_dress(person_seg=wide_seg))
        shorts_person = np.zeros((100, 100), dtype=np.int32)
        shorts_person[15:40, 38:62] = LABELS_TO_IDS["top"]
        shorts_person[40:50, 38:62] = LABELS_TO_IDS["pants"]  # small shorts on full-body photo
        shorts_person[50:90, 38:48] = LABELS_TO_IDS["legs"]
        shorts_person[50:90, 52:62] = LABELS_TO_IDS["legs"]
        # Wearing shorts + top must erase existing shorts/top so the dress skirt does not split
        self.assertFalse(should_use_maskless_dress(person_seg=shorts_person))

        unclothed_silhouette = np.zeros((100, 100), dtype=np.int32)
        unclothed_silhouette[15:45, 38:62] = LABELS_TO_IDS["torso"]
        unclothed_silhouette[45:90, 38:48] = LABELS_TO_IDS["legs"]
        self.assertTrue(should_use_maskless_dress(person_seg=unclothed_silhouette))
        self.assertFalse(
            should_use_maskless_lower_body(
                person_seg=wide_seg,
                garment_seg=cargo_pants_seg,
                garment_description="Black pleated skirt",
            )
        )

        # Studio image with diagonal leg silhouette: verify old trousers are erased without
        # creating a huge (>36px) mask loop in the empty studio wall.
        studio_seg = np.zeros((576, 576), dtype=np.int32)
        studio_seg[120:260, 240:340] = LABELS_TO_IDS["top"]
        for row in range(260, 500):
            studio_seg[row, 250:282] = LABELS_TO_IDS["pants"]
            x_right = 295 + int((row - 260) * 0.25)
            studio_seg[row, x_right : x_right + 30] = LABELS_TO_IDS["pants"]

        studio_img = np.full((576, 576, 3), 214, dtype=np.uint8)
        agnostic = create_clothing_agnostic_image(
            img_np=studio_img,
            seg_pred=studio_seg,
            labels_to_segment_indices=[5, 6, 7],
            body_coverage="lower",
            disable_masking=False,
        )
        self.assertEqual(int(agnostic[360, 260, 0]), 127)
        self.assertEqual(int(agnostic[450, 200, 0]), 214)
        self.assertEqual(int(agnostic[320, 420, 0]), 214)

    def test_fashn_lower_body_masking_erases_pants_and_protects_hands_and_feet(self):
        import numpy as np

        fashn_root = BACKEND_DIR / "fashn_vton_core"
        if str(fashn_root) not in sys.path:
            sys.path.insert(0, str(fashn_root))
        from fashn_vton.preprocessing.agnostic import create_clothing_agnostic_image

        img = np.full((864, 576, 3), 220, dtype=np.uint8)  # bright studio wall background
        # Wide A-stance trousers: narrow waist/hips (x=220..355), wider flared calves (x=175..235 and x=340..400)
        img[350:470, 220:355] = 20
        img[470:780, 175:235] = 20
        img[470:780, 340:400] = 20
        img[360:400, 175:200] = 190  # skin hand on hip
        img[790:850, 170:405] = 15   # black boots/feet

        seg = np.zeros((864, 576), dtype=np.uint8)
        seg[350:470, 220:355] = 6  # pants hips
        seg[470:780, 175:235] = 6  # right trouser leg
        seg[470:780, 340:400] = 6  # left trouser leg
        seg[360:400, 175:200] = 13  # hand near waist
        seg[790:850, 170:405] = 15  # feet

        ca = create_clothing_agnostic_image(
            img_np=img.copy(),
            seg_pred=seg,
            labels_to_segment_indices=[5, 6, 7],
            body_coverage="lower",
            disable_masking=False,
        )
        # Both trouser legs AND the inter-leg gap are 127-gray so wide pants don't regenerate
        self.assertEqual(int(ca[560, 205, 0]), 127)
        self.assertEqual(int(ca[560, 290, 0]), 127)
        self.assertEqual(int(ca[560, 370, 0]), 127)
        # Tight ~4px anti-alias trouser edge is masked without painting 20px+ gray halos on studio wall
        self.assertEqual(int(ca[560, 172, 0]), 127)
        self.assertEqual(int(ca[560, 403, 0]), 127)
        self.assertEqual(int(ca[560, 150, 0]), 220)
        self.assertEqual(int(ca[560, 425, 0]), 220)
        # Outer wall far beside narrow hips remains untouched (no rectangular wall wings)
        self.assertEqual(int(ca[400, 130, 0]), 220)
        self.assertEqual(int(ca[550, 110, 0]), 220)
        # Hands and feet remain protected
        self.assertEqual(int(ca[380, 185, 0]), 190)
        self.assertEqual(int(ca[820, 285, 0]), 15)

        # Regression: when FashnHumanParser mislabels middle dark trousers as dress (4) / top bleed (3),
        # convexHull + below-waist dress inclusion must still mask thighs/calves while preserving tank top above waist
        img_mis = img.copy()
        img_mis[230:340, 240:335] = 25  # black tank top above waist
        seg_mis = np.zeros((864, 576), dtype=np.uint8)
        seg_mis[230:340, 240:335] = 3   # top above waist
        seg_mis[350:395, 225:350] = 7   # belt at waist
        seg_mis[395:450, 245:330] = 3   # top bleeding onto black high-waisted trouser front
        seg_mis[450:710, 185:240] = 4   # right leg mislabeled as dress
        seg_mis[450:710, 335:390] = 4   # left leg mislabeled as dress
        seg_mis[710:780, 175:235] = 6   # right ankle cuff as pants
        seg_mis[710:780, 340:400] = 6   # left ankle cuff as pants
        seg_mis[790:850, 170:405] = 15  # feet

        ca_mis = create_clothing_agnostic_image(
            img_np=img_mis,
            seg_pred=seg_mis,
            labels_to_segment_indices=[5, 6, 7],
            body_coverage="lower",
            disable_masking=False,
        )
        self.assertEqual(int(ca_mis[280, 285, 0]), 25)   # tank top above waist stays intact
        self.assertEqual(int(ca_mis[420, 285, 0]), 127)  # top bleed below belt erased cleanly
        self.assertEqual(int(ca_mis[580, 210, 0]), 127)  # dress-mislabeled middle thigh/shin erased
        self.assertEqual(int(ca_mis[580, 290, 0]), 127)  # inter-leg gap bridged cleanly
        self.assertEqual(int(ca_mis[400, 145, 0]), 220)  # outer wall beside narrow hips untouched
        self.assertEqual(int(ca_mis[820, 285, 0]), 15)   # shoes untouched

    def test_fashn_full_dress_masking_erases_top_and_trousers_without_arm_wall_halo(self):
        import numpy as np

        fashn_root = BACKEND_DIR / "fashn_vton_core"
        if str(fashn_root) not in sys.path:
            sys.path.insert(0, str(fashn_root))
        from fashn_vton.preprocessing.agnostic import create_clothing_agnostic_image

        img = np.full((864, 576, 3), 210, dtype=np.uint8)  # background wall
        img[220:350, 240:336] = 20   # black tank top
        img[235:320, 180:200] = 195  # bent bare arms / elbows on hips
        img[235:320, 376:396] = 195
        img[320:360, 210:235] = 190  # hands on hips
        img[320:360, 341:366] = 190
        img[350:780, 215:280] = 20   # wide black trouser right leg
        img[350:780, 296:361] = 20   # wide black trouser left leg
        img[790:850, 210:365] = 15   # black boots

        seg = np.zeros((864, 576), dtype=np.uint8)
        seg[220:350, 240:336] = 3   # top
        seg[235:320, 180:200] = 12  # arms (bent elbows)
        seg[235:320, 376:396] = 12  # arms
        seg[320:360, 210:235] = 13  # hands
        seg[320:360, 341:366] = 13  # hands
        seg[350:780, 215:280] = 6   # pants right
        seg[350:780, 296:361] = 6   # pants left
        seg[790:850, 210:365] = 15  # feet

        ca = create_clothing_agnostic_image(
            img_np=img.copy(),
            seg_pred=seg,
            labels_to_segment_indices=[3, 4, 5, 6, 7, 10],
            body_coverage="full",
            disable_masking=False,
        )
        # Tank top, both trouser legs, and inter-leg gap are erased cleanly to 127 gray
        self.assertEqual(int(ca[280, 288, 0]), 127)
        self.assertEqual(int(ca[580, 245, 0]), 127)
        self.assertEqual(int(ca[580, 288, 0]), 127)
        self.assertEqual(int(ca[580, 330, 0]), 127)
        # Background window between bent elbows and torso + outer wall remain untouched (no bbox halo)
        self.assertEqual(int(ca[280, 215, 0]), 210)
        self.assertEqual(int(ca[280, 360, 0]), 210)
        self.assertEqual(int(ca[580, 150, 0]), 210)
        # Hands on hips and boots stay protected
        self.assertEqual(int(ca[340, 222, 0]), 190)
        self.assertEqual(int(ca[820, 288, 0]), 15)

        # Full-body outdoor portrait with tiny denim shorts (<2% of total pixels):
        # should_use_maskless_dress MUST still return False so shorts don't cut open the dress skirt!
        import fashn_vton_service

        seg_outdoor = np.zeros((864, 576), dtype=np.uint8)
        seg_outdoor[90:155, 268:308] = 1     # face
        seg_outdoor[190:260, 256:320] = 3    # small crop top
        seg_outdoor[260:290, 260:316] = 16   # bare exposed midriff torso between crop top and shorts
        seg_outdoor[290:360, 250:326] = 6    # mini denim shorts (~1.1% total)
        seg_outdoor[360:770, 252:282] = 14   # right bare leg
        seg_outdoor[360:770, 294:324] = 14   # left bare leg (separated ankles)
        seg_outdoor[770:820, 250:326] = 15   # heels
        self.assertFalse(fashn_vton_service.should_use_maskless_dress(seg_outdoor))

        img_outdoor = np.full((864, 576, 3), 215, dtype=np.uint8)
        img_outdoor[260:290, 260:316] = 185  # bare midriff skin
        img_outdoor[290:360, 250:326] = 45   # dark blue denim shorts
        ca_out = create_clothing_agnostic_image(
            img_np=img_outdoor,
            seg_pred=seg_outdoor,
            labels_to_segment_indices=[3, 4, 5, 6, 7, 10],
            body_coverage="full",
            disable_masking=False,
        )
        # Bare midriff, shorts, and thigh/knee inner-leg gap are bridged cleanly into 127 gray
        self.assertEqual(int(ca_out[275, 250, 0]), 127)
        self.assertEqual(int(ca_out[330, 288, 0]), 127)
        self.assertEqual(int(ca_out[480, 288, 0]), 127)
        # Knee-height lower skirt fans into a generous A-line bell wider than slim thighs (x=208..368)
        self.assertEqual(int(ca_out[560, 208, 0]), 127)
        self.assertEqual(int(ca_out[560, 368, 0]), 127)
        # Patio gap between separated ankles below knees (~y=720) & shoes remain untouched
        self.assertEqual(int(ca_out[720, 288, 0]), 215)
        self.assertEqual(int(ca_out[795, 288, 0]), 215)

        # Even if FashnHumanParser mislabels exposed bare belly between crop-top and shorts as 0 (background),
        # the midriff waist column must still bridge cleanly into 127 gray so no bare belly gap splits the dress!
        seg_belly_bg = seg_outdoor.copy()
        seg_belly_bg[260:290, 260:316] = 0
        ca_belly = create_clothing_agnostic_image(
            img_np=img_outdoor.copy(),
            seg_pred=seg_belly_bg,
            labels_to_segment_indices=[3, 4, 5, 6, 7, 10],
            body_coverage="full",
            disable_masking=False,
        )
        self.assertEqual(int(ca_belly[275, 288, 0]), 127)
        self.assertEqual(int(ca_belly[275, 262, 0]), 127)

        # DWPose normalized candidate dict converts cleanly to OpenPose (384, 512) pixels
        dwpose = {
            "bodies": {
                "candidate": np.array(
                    [
                        [0.5, 0.14] if i == 0 else (
                            [0.42, 0.24] if i == 2 else (
                                [0.58, 0.24] if i == 5 else (
                                    [0.45, 0.48] if i == 8 else (
                                        [0.55, 0.48] if i == 11 else [-1.0, -1.0]
                                    )
                                )
                            )
                        )
                        for i in range(18)
                    ],
                    dtype=np.float32,
                )
            }
        }
        op = fashn_vton_service._dwpose_to_openpose_keypoints(dwpose)
        self.assertIsNotNone(op)
        pts = op["pose_keypoints_2d"]
        self.assertAlmostEqual(pts[2 * 2], 0.42 * 384.0, places=2)
        self.assertAlmostEqual(pts[5 * 2 + 1], 0.24 * 512.0, places=2)
        self.assertAlmostEqual(pts[11 * 2 + 1], 0.48 * 512.0, places=2)

    def test_refine_upper_shoulder_mask_covers_sleeveless_shoulder_skin(self):
        import numpy as np

        parse_arr = np.zeros((512, 384), dtype=np.uint8)
        # Bare shoulder arms=14/15 + neck=18 around trapezius above tank-top
        parse_arr[110:155, 115:165] = 14
        parse_arr[110:155, 220:270] = 15
        parse_arr[105:140, 170:215] = 18
        # Hair=2 on inner shoulder edge and face=11 above must remain protected
        parse_arr[60:110, 170:215] = 11
        parse_arr[90:150, 160:170] = 2
        model_parse = Image.fromarray(parse_arr)

        # Base mask simulates utils_mask missing shoulder skin strips between hair and deltoids
        base_mask = Image.fromarray(np.zeros((512, 384), dtype=np.uint8))
        pts = [[0.0, 0.0]] * 18
        pts[1] = [192.0, 120.0]  # neck
        pts[2] = [130.0, 145.0]  # right shoulder
        pts[3] = [110.0, 235.0]  # right elbow
        pts[4] = [105.0, 320.0]  # right wrist (far below shoulder)
        pts[5] = [254.0, 145.0]  # left shoulder
        pts[6] = [274.0, 235.0]  # left elbow
        pts[7] = [279.0, 320.0]  # left wrist

        refined = np.array(
            refine_upper_shoulder_mask(
                base_mask,
                "upper_body",
                model_parse,
                {"pose_keypoints_2d": [c for pt in pts for c in pt]},
            )
        )
        # Bare shoulder strips are now masked (255), while face & hair stay unmasked (0)
        self.assertEqual(int(refined[125, 140]), 255)
        self.assertEqual(int(refined[125, 245]), 255)
        self.assertEqual(int(refined[80, 192]), 0)
        self.assertEqual(int(refined[120, 165]), 0)

    def test_extend_untucked_upper_mask_covers_high_waist_and_skips_cropped_prompt(self):
        import numpy as np

        parse_arr = np.zeros((512, 384), dtype=np.uint8)
        # Crop top ends at y=195; high-waisted jeans span y=200..430
        parse_arr[140:195, 145:240] = 4
        parse_arr[200:430, 140:245] = 6
        model_parse = Image.fromarray(parse_arr)

        base_arr = np.zeros((512, 384), dtype=np.uint8)
        base_arr[140:195, 145:240] = 255
        base_mask = Image.fromarray(base_arr)

        pts = [[0.0, 0.0]] * 18
        pts[2] = [140.0, 130.0]   # right shoulder
        pts[5] = [244.0, 130.0]   # left shoulder
        pts[8] = [165.0, 255.0]   # right hip
        pts[11] = [219.0, 255.0]  # left hip
        kp = {"pose_keypoints_2d": [c for pt in pts for c in pt]}

        extended = np.array(
            extend_untucked_upper_mask(
                base_mask,
                "upper_body",
                model_parse,
                kp,
                garment_description="Charcoal grey button-up shirt worn untucked",
                allow_untucked=True,
            )
        )
        # Waistband region at y=220..260 is now unmasked (255), while lower jeans stay untouched (0)
        self.assertEqual(int(extended[230, 192]), 255)
        self.assertEqual(int(extended[258, 192]), 255)
        self.assertEqual(int(extended[340, 192]), 0)

        cropped = np.array(
            extend_untucked_upper_mask(
                base_mask,
                "upper_body",
                model_parse,
                kp,
                garment_description="Green ribbed crop top",
                allow_untucked=True,
            )
        )
        self.assertEqual(int(cropped[230, 192]), 0)

        # Waist-up cropped shot where OpenPose hips [8]/[11] are cut off off-frame
        waist_up_parse = np.zeros((512, 384), dtype=np.uint8)
        waist_up_parse[240:400, 120:265] = 4  # crop top ends at y=400
        waist_up_parse[405:512, 115:270] = 6  # high-waisted jeans visible at y=405..512
        waist_up_mask = np.zeros((512, 384), dtype=np.uint8)
        waist_up_mask[240:400, 120:265] = 255
        wu_pts = [[0.0, 0.0]] * 18
        wu_pts[2] = [110.0, 235.0]  # right shoulder
        wu_pts[5] = [274.0, 235.0]  # left shoulder (sh_w=164 -> est_hip ~ 478)
        wu_extended = np.array(
            extend_untucked_upper_mask(
                Image.fromarray(waist_up_mask),
                "upper_body",
                Image.fromarray(waist_up_parse),
                {"pose_keypoints_2d": [c for pt in wu_pts for c in pt]},
                garment_description="Fashion upper-body garment",
                allow_untucked=True,
            )
        )
        self.assertEqual(int(wu_extended[440, 192]), 255)
        self.assertEqual(int(wu_extended[508, 192]), 0)

    def test_database_and_gallery_lifecycle(self):
        database.init_db()
        database.save_tryon_result(
            result_id="res_test_1",
            user_id="local_atelier_user",
            person_image_id="p1",
            garment_id="g1",
            person_file="p1.png",
            garment_file="g1.png",
            result_file="r1.png",
            mask_file="m1.png",
            category="upper_body",
            garment_description="White round-neck half-sleeve T-shirt.",
            denoise_steps=30,
            seed=42,
        )
        gallery = database.list_gallery()
        self.assertEqual(len(gallery), 1)
        self.assertFalse(gallery[0]["is_saved"])

        updated = database.set_result_saved("res_test_1", True)
        self.assertTrue(updated["is_saved"])
        self.assertEqual(len(database.list_gallery(saved_only=True)), 1)

        deleted = database.delete_result("res_test_1")
        self.assertIsNotNone(deleted)
        self.assertEqual(database.list_gallery(), [])

    def test_wan_video_worker_geometry_and_frame_snapping(self):
        import video_generation
        import wan_video_worker

        w, h = wan_video_worker._snap_dimensions(768, 1024)
        self.assertEqual((w, h), (704, 928))
        self.assertEqual(w % 32, 0)
        self.assertEqual(h % 32, 0)

        w_land, h_land = wan_video_worker._snap_dimensions(1280, 720)
        self.assertEqual(w_land % 32, 0)
        self.assertEqual(h_land % 32, 0)
        self.assertGreater(w_land, h_land)

        self.assertEqual(wan_video_worker._snap_num_frames(49), 49)
        self.assertEqual(wan_video_worker._snap_num_frames(50), 49)
        self.assertEqual(wan_video_worker._snap_num_frames(33), 33)
        self.assertEqual((wan_video_worker._snap_num_frames(40) - 1) % 4, 0)
        self.assertEqual(wan_video_worker._prompt_clean("  Walk   like &amp; pose  "), "Walk like & pose")
        self.assertIn("preserve exact face identity", wan_video_worker._build_fashion_prompt("Walk forward"))
        self.assertTrue(callable(video_generation._resolve_wan_model_source))

    def test_idm_vton_service_reloads_when_unloaded_for_fashn(self):
        import contextlib
        import types
        from unittest import mock

        import idm_vton_service

        database.init_db()
        job_id = "job_reload_idm_1"
        database.create_job(job_id, "try_on", "Queued", engine="yisol/IDM-VTON")

        reloaded = {"called": False}

        def fake_prepare():
            reloaded["called"] = True
            # Verify reload succeeded then abort before GPU pipeline tensors run
            fake_registry.loaded = True
            fake_registry.pipe = object()
            database.request_job_cancel(job_id)

        fake_registry = types.SimpleNamespace(
            loaded=False,
            pipe=None,
            unloaded_for_fashn=True,
            load_error=None,
            gpu_lock=contextlib.nullcontext(),
            prepare_for_inference=fake_prepare,
        )

        # Fake torch / torchvision / util.pipeline imports inside _run_tryon_pipeline_job
        fake_util_pipeline = types.SimpleNamespace(torch_gc=lambda: None)
        fake_util_pkg = types.SimpleNamespace(pipeline=fake_util_pipeline)
        with (
            mock.patch.object(idm_vton_service, "model_registry", fake_registry),
            mock.patch.dict(
                sys.modules,
                {
                    "torch": types.SimpleNamespace(),
                    "torchvision": types.SimpleNamespace(transforms=types.SimpleNamespace()),
                    "util": fake_util_pkg,
                    "util.pipeline": fake_util_pipeline,
                },
            ),
        ):
            idm_vton_service._run_tryon_pipeline_job(
                job_id=job_id,
                user_id="u1",
                person_image_id="p1",
                garment_image_id="g1",
                garment_id="gar1",
                person_file="p1.png",
                garment_file="g1.png",
                person_pil=Image.new("RGB", (128, 128), (200, 200, 200)),
                garment_pil=Image.new("RGB", (128, 128), (20, 20, 20)),
                category="upper_body",
                garment_description="Black t-shirt",
                denoise_steps=20,
                seed=42,
                randomize_seed=False,
                auto_mask=True,
                auto_crop=True,
                allow_untucked=True,
            )

        self.assertTrue(reloaded["called"])
        job = database.get_job(job_id)
        self.assertNotIn("pipeline is not loaded", job.get("error") or "")

    def test_extend_dress_skirt_mask_bridges_jeans_gap_and_protects_shoes_and_hands(self):
        import numpy as np

        parse_arr = np.zeros((512, 384), dtype=np.uint8)
        parse_arr[115:165, 145:240] = 4   # crop top
        # exposed belly midriff at y=165..210 stays 0/skin
        parse_arr[210:445, 138:178] = 6   # right blue jeans leg
        parse_arr[210:445, 206:246] = 6   # left blue jeans leg (28px gap x=178..206 between legs)
        parse_arr[445:468, 145:172] = 12  # right shin/ankle above sneaker
        parse_arr[445:468, 212:238] = 13  # left shin/ankle above sneaker
        parse_arr[468:500, 142:176] = 9   # right white sneaker
        parse_arr[468:500, 210:244] = 10  # left white sneaker
        parse_arr[45:105, 168:216] = 11   # head/face

        base_mask = np.zeros((512, 384), dtype=np.uint8)
        base_mask[115:165, 145:240] = 255
        base_mask[210:445, 138:178] = 255
        base_mask[210:445, 206:246] = 255

        pts = [[0.0, 0.0]] * 18
        pts[2] = [142.0, 118.0]  # r_shoulder
        pts[3] = [115.0, 185.0]  # r_elbow
        pts[4] = [112.0, 250.0]  # r_wrist beside hip
        pts[5] = [242.0, 118.0]  # l_shoulder
        pts[6] = [268.0, 185.0]  # l_elbow
        pts[7] = [272.0, 250.0]  # l_wrist beside hip
        pts[8] = [156.0, 225.0]  # r_hip
        pts[11] = [228.0, 225.0]  # l_hip

        out = np.array(
            extend_dress_skirt_mask(
                Image.fromarray(base_mask),
                "dresses",
                Image.fromarray(parse_arr),
                {"pose_keypoints_2d": [c for pt in pts for c in pt]},
                garment_description="One-piece fashion dress",
            )
        )
        # Inter-leg gap at thigh & shin is filled (no jumpsuit leg split)
        self.assertEqual(int(out[290, 192]), 255)
        self.assertEqual(int(out[410, 192]), 255)
        # Midriff belly between crop top & jeans is bridged into dress torso
        self.assertEqual(int(out[185, 192]), 255)
        # Shins above sneakers are masked so knee/midi dresses can render bare lower legs
        self.assertEqual(int(out[455, 160]), 255)
        self.assertEqual(int(out[455, 192]), 255)
        # White sneakers, hands near hips, and head stay unmasked
        self.assertEqual(int(out[485, 160]), 0)
        self.assertEqual(int(out[250, 112]), 0)
        self.assertEqual(int(out[75, 192]), 0)

        # Explicit jumpsuit request skips inter-leg skirt apron bridging
        js = np.array(
            extend_dress_skirt_mask(
                Image.fromarray(base_mask),
                "dresses",
                Image.fromarray(parse_arr),
                {"pose_keypoints_2d": [c for pt in pts for c in pt]},
                garment_description="Black fitted jumpsuit",
            )
        )
        self.assertEqual(int(js[410, 192]), 0)

    def test_garment_templates_and_fabric_quilting_all_shapes(self):
        import numpy as np
        from garment_templates import (
            TARGET_GARMENT_TYPES,
            build_garment_blueprint,
            enforce_studio_background,
            prepare_fabric_redesign_inputs,
            validate_redesign_garment_type,
        )

        self.assertEqual(validate_redesign_garment_type("T-Shirts"), "tshirt")
        self.assertEqual(validate_redesign_garment_type("trousers"), "pant")
        self.assertEqual(validate_redesign_garment_type("hoodies"), "hoodie")
        with self.assertRaises(ValueError):
            validate_redesign_garment_type("hat")

        # Build patterned crimson plaid source fabric
        fabric = np.full((120, 120, 3), [175, 30, 42], dtype=np.uint8)
        fabric[::16, :, :] = [20, 20, 28]
        fabric[:, ::16, :] = [20, 20, 28]
        src_pil = Image.fromarray(fabric)

        for gtype in TARGET_GARMENT_TYPES:
            bp = build_garment_blueprint(gtype)
            self.assertEqual(bp.mask.size, (768, 1024))
            self.assertEqual(bp.control_image.size, (768, 1024))
            mask_arr = np.array(bp.mask)
            self.assertGreater(int(np.sum(mask_arr > 0)), 50_000)
            init_img, _, prompt, _ = prepare_fabric_redesign_inputs(src_pil, gtype)
            self.assertEqual(init_img.size, (768, 1024))
            self.assertIn("white studio background", prompt)
            # Outer top-left corner stays crisp studio white, interior picks fabric tones
            init_arr = np.array(init_img)
            self.assertGreater(int(init_arr[10, 10, 0]), 240)
            polished = enforce_studio_background(Image.new("RGB", (768, 1024), (100, 100, 100)), bp)
            self.assertGreater(int(np.array(polished)[5, 5, 0]), 240)

        light_grey = Image.fromarray(np.full((120, 120, 3), [196, 198, 202], dtype=np.uint8))
        _, _, lg_prompt, lg_neg = prepare_fabric_redesign_inputs(light_grey, "dress")
        self.assertIn("maintaining authentic", lg_prompt)
        self.assertIn("two-piece", lg_neg)

    def test_logo_compositor_and_redesign_compose_endpoints(self):
        import io
        import numpy as np
        from fastapi.testclient import TestClient
        from logo_compositor import composite_logo_on_garment
        import main

        cloth = Image.new("RGB", (300, 400), (22, 34, 62))  # navy cloth
        # Red circle emblem inside a solid white square (corners inside bbox must become transparent)
        logo_arr = np.full((100, 100, 3), 252, dtype=np.uint8)
        yy, xx = np.ogrid[:100, :100]
        circle = ((yy - 50) ** 2 + (xx - 50) ** 2) <= 42 ** 2
        logo_arr[circle] = [210, 35, 45]
        logo = Image.fromarray(logo_arr)

        for mode in ("normal", "fabric_blend", "puff"):
            out = composite_logo_on_garment(
                garment_pil=cloth,
                logo_pil=logo,
                x_norm=0.5,
                y_norm=0.4,
                scale_norm=0.4,
                remove_white_bg=True,
                blend_mode=mode,
            )
            arr = np.array(out)
            # Center (y=160, x=150) picks up the red emblem while transparent corners (y=104, x=94) stay navy
            self.assertGreater(int(arr[160, 150, 0]), 160)
            self.assertLess(int(arr[104, 94, 0]), 60)

        with TestClient(main.app) as client:
            h_resp = client.get("/health")
            self.assertEqual(h_resp.status_code, 200)
            self.assertIn("redesign_ready", h_resp.json())
            self.assertIn("redesign_weights", h_resp.json()["checkpoints"])

            buf_c, buf_l = io.BytesIO(), io.BytesIO()
            cloth.save(buf_c, format="PNG")
            logo.save(buf_l, format="PNG")
            comp_resp = client.post(
                "/api/v1/garment/compose-logo",
                data={"x_norm": "0.5", "y_norm": "0.4", "scale_norm": "0.35", "blend_mode": "puff"},
                files={
                    "garment_image": ("cloth.png", buf_c.getvalue(), "image/png"),
                    "logo_image": ("logo.png", buf_l.getvalue(), "image/png"),
                },
            )
            self.assertEqual(comp_resp.status_code, 200)
            self.assertIn("/api/v1/files/uploads/custom_cloth_", comp_resp.json()["image_url"])

            red_resp = client.post(
                "/api/v1/garment/redesign",
                data={"garment_type": "hoodie"},
                files={"garment_image": ("cloth.png", buf_c.getvalue(), "image/png")},
            )
            if not h_resp.json()["redesign_ready"]:
                self.assertEqual(red_resp.status_code, 503)

            vid_resp = client.post(
                "/api/v1/video/generate-from-image",
                data={"prompt": "360 spin"},
                files={"image": ("cloth.png", buf_c.getvalue(), "image/png")},
            )
            if not h_resp.json()["video_ready"]:
                self.assertEqual(vid_resp.status_code, 503)

    def test_redesign_worker_diffusers_025_compatibility(self):
        from types import SimpleNamespace
        from garment_redesign_worker import (
            build_controlnet_img2img_pipeline,
            run_controlnet_redesign_pipeline,
        )

        # Simulate diffusers 0.25.1 pipeline lacking feature_extractor/image_encoder/__call__ ip_adapter_image
        class LegacyPipe025:
            def __init__(
                self,
                vae,
                text_encoder,
                text_encoder_2,
                tokenizer,
                tokenizer_2,
                unet,
                controlnet,
                scheduler,
                requires_aesthetics_score=False,
                force_zeros_for_empty_prompt=True,
                add_watermarker=None,
            ):
                self.vae = vae
                self.unet = unet
                self.controlnet = controlnet
                self.called_kwargs = None

            def __call__(
                self,
                prompt,
                negative_prompt,
                image,
                control_image,
                strength,
                controlnet_conditioning_scale,
                guidance_scale,
                num_inference_steps,
                generator,
                callback=None,
                callback_steps=1,
            ):
                self.called_kwargs = {
                    "strength": strength,
                    "callback": callback,
                    "callback_steps": callback_steps,
                }
                if callback:
                    callback(0, 0, None)
                return SimpleNamespace(images=[Image.new("RGB", (64, 64), (10, 20, 30))])

        fake_torch = SimpleNamespace(
            cuda=SimpleNamespace(is_available=lambda: False, empty_cache=lambda: None),
            Generator=lambda device="cpu": SimpleNamespace(manual_seed=lambda s: f"gen-{device}-{s}"),
        )
        pipe = build_controlnet_img2img_pipeline(
            LegacyPipe025,
            vae="vae",
            text_encoder="te1",
            text_encoder_2="te2",
            tokenizer="tok1",
            tokenizer_2="tok2",
            unet="unet",
            controlnet="cn",
            scheduler="sched",
            feature_extractor="fe",
            image_encoder="ie",
        )
        self.assertEqual(pipe.feature_extractor, "fe")
        self.assertEqual(pipe.image_encoder, "ie")

        out = run_controlnet_redesign_pipeline(
            pipe,
            ip_adapter_dir="/tmp/ip",
            prompt="hoodie",
            negative_prompt="bad",
            init_img=Image.new("RGB", (64, 64)),
            control_image=Image.new("RGB", (64, 64)),
            source_pil=Image.new("RGB", (64, 64)),
            garment_type="hoodie",
            total_steps=20,
            seed=42,
            device="cpu",
            torch_module=fake_torch,
        )
        self.assertEqual(out.size, (64, 64))
        self.assertEqual(pipe.called_kwargs["strength"], 0.52)
        self.assertIsNotNone(pipe.called_kwargs["callback"])

        # Also simulate newer/IP-Adapter pipeline where load_ip_adapter raises or succeeds with fallback
        class ModernPipeWithFailingIP:
            model_cpu_offload_seq = "text_encoder->text_encoder_2->unet->vae"

            def __init__(self, **kwargs):
                self.init_kwargs = kwargs
                self.feature_extractor = kwargs.get("feature_extractor")
                self.image_encoder = kwargs.get("image_encoder")
                self.ip_loaded = False
                self.unloaded = False

            def load_ip_adapter(self, path, subfolder="", weight_name="", image_encoder_folder="image_encoder"):
                self.ip_loaded = True
                assert image_encoder_folder is None

            def set_ip_adapter_scale(self, scale):
                self.scale = scale

            def unload_ip_adapter(self):
                self.unloaded = True

            def __call__(
                self,
                prompt,
                negative_prompt,
                image,
                control_image,
                strength,
                controlnet_conditioning_scale,
                guidance_scale,
                num_inference_steps,
                generator,
                ip_adapter_image=None,
                callback_on_step_end=None,
            ):
                if ip_adapter_image is not None:
                    raise RuntimeError("simulated ip_adapter mismatch")
                return SimpleNamespace(images=[Image.new("RGB", (64, 64), (40, 50, 60))])

        modern_pipe = build_controlnet_img2img_pipeline(
            ModernPipeWithFailingIP,
            vae="vae",
            text_encoder="te1",
            text_encoder_2="te2",
            tokenizer="tok1",
            tokenizer_2="tok2",
            unet="unet",
            controlnet="cn",
            scheduler="sched",
            feature_extractor="fe",
            image_encoder="ie",
        )
        out2 = run_controlnet_redesign_pipeline(
            modern_pipe,
            ip_adapter_dir="/tmp/ip",
            prompt="shirt",
            negative_prompt="bad",
            init_img=Image.new("RGB", (64, 64)),
            control_image=Image.new("RGB", (64, 64)),
            source_pil=Image.new("RGB", (64, 64)),
            garment_type="shirt",
            total_steps=20,
            seed=7,
            device="cpu",
            torch_module=fake_torch,
        )
        self.assertTrue(modern_pipe.ip_loaded)
        self.assertTrue(modern_pipe.unloaded)
        self.assertEqual(out2.size, (64, 64))

    def test_inprocess_redesign_and_prepare_redesign_environment(self):
        import importlib.util
        from types import ModuleType, SimpleNamespace
        from unittest.mock import patch

        import model_loader
        from garment_redesign_worker import run_inprocess_redesign

        class _TrackDevice:
            def __init__(self, name: str):
                self.name = name
                self.device = "cuda"
                self.history = []

            def to(self, dev, dtype=None):
                self.device = str(dev)
                self.history.append(self.device)
                return self

        class _FakeTorch:
            float16 = "fp16"
            float32 = "fp32"

            def __init__(self, free_gb: float):
                self._free_gb = free_gb
                self.cuda = SimpleNamespace(
                    is_available=lambda: True,
                    empty_cache=lambda: None,
                    ipc_collect=lambda: None,
                    mem_get_info=lambda: (int(self._free_gb * (1024**3)), int(15.0 * (1024**3))),
                )

            def Generator(self, device="cpu"):
                return SimpleNamespace(manual_seed=lambda s: f"gen-{device}-{s}")

        # 1. Verify prepare_redesign_environment keeps IDM-VTON resident when free VRAM >= 8.8 GiB
        reg = model_loader.IDMVTONModelRegistry()
        reg.loaded = True
        reg.pipe = SimpleNamespace(
            vae=_TrackDevice("vae"),
            image_encoder=_TrackDevice("image_encoder"),
            text_encoder=_TrackDevice("text_encoder"),
            text_encoder_2=_TrackDevice("text_encoder_2"),
        )
        reg.openpose_model = SimpleNamespace(
            preprocessor=SimpleNamespace(body_estimation=SimpleNamespace(model=_TrackDevice("openpose")))
        )
        reg.densepose_bundle = {"predictor": SimpleNamespace(model=_TrackDevice("densepose"))}

        fake_torch_ok = _FakeTorch(free_gb=10.2)
        with (
            patch.dict(sys.modules, {"torch": fake_torch_ok}),
            patch.object(reg, "refresh_hardware_status", return_value={"hardware": {"available_ram_gb": 6.5}}),
        ):
            kept = reg.prepare_redesign_environment()
        self.assertTrue(kept)
        self.assertTrue(reg.loaded)
        self.assertIsNotNone(reg.pipe)
        self.assertEqual(reg.pipe.vae.device, "cpu")
        self.assertEqual(reg.pipe.image_encoder.device, "cpu")
        self.assertEqual(reg.pipe.text_encoder.device, "cpu")
        self.assertEqual(reg.pipe.text_encoder_2.device, "cpu")
        self.assertEqual(reg.openpose_model.preprocessor.body_estimation.model.device, "cpu")
        self.assertEqual(reg.densepose_bundle["predictor"].model.device, "cpu")

        # Low-VRAM fallback (< 8.8 GiB free) unloads IDM-VTON
        fake_torch_low = _FakeTorch(free_gb=6.0)
        with (
            patch.dict(sys.modules, {"torch": fake_torch_low}),
            patch.object(reg, "refresh_hardware_status", return_value={"hardware": {"available_ram_gb": 6.5}}),
        ):
            kept_low = reg.prepare_redesign_environment()
        self.assertFalse(kept_low)
        self.assertFalse(reg.loaded)
        self.assertIsNone(reg.pipe)
        self.assertTrue(reg.unloaded_for_fashn)

        # 2. Verify run_inprocess_redesign reuses shared encoders and swaps CLIP encoders off GPU cleanly
        te1 = _TrackDevice("te1")
        te2 = _TrackDevice("te2")
        ie = _TrackDevice("ie")
        vae = _TrackDevice("vae")
        shared_pipe = SimpleNamespace(
            scheduler=SimpleNamespace(config={"num_train_timesteps": 1000}),
            vae=vae,
            text_encoder=te1,
            text_encoder_2=te2,
            tokenizer="tok1",
            tokenizer_2="tok2",
            image_encoder=ie,
            feature_extractor="fe",
        )
        encode_prompt_devices = []

        class _FakeUNet:
            @classmethod
            def from_pretrained(cls, *args, **kwargs):
                return _TrackDevice("sdxl_unet")

        class _FakeControlNet:
            @classmethod
            def from_pretrained(cls, *args, **kwargs):
                return _TrackDevice("controlnet")

        class _FakeScheduler:
            @classmethod
            def from_config(cls, cfg):
                return SimpleNamespace(config=cfg)

        class _FakeInProcessPipe:
            model_cpu_offload_seq = "text_encoder->text_encoder_2->unet->vae"

            def __init__(self, **kwargs):
                self.vae = kwargs.get("vae")
                self.text_encoder = kwargs.get("text_encoder")
                self.text_encoder_2 = kwargs.get("text_encoder_2")
                self.feature_extractor = kwargs.get("feature_extractor")
                self.image_encoder = kwargs.get("image_encoder")

            def encode_prompt(self, *args, **kwargs):
                encode_prompt_devices.append((self.text_encoder.device, self.text_encoder_2.device))
                return "embeds"

            def load_ip_adapter(self, path, subfolder="", weight_name="", image_encoder_folder=None):
                assert image_encoder_folder is None

            def set_ip_adapter_scale(self, scale):
                self.scale = scale

            def __call__(self, **kwargs):
                self.encode_prompt()
                return SimpleNamespace(images=[Image.new("RGB", (768, 1024), (80, 90, 100))])

        events = []
        extra_modules = {}
        if importlib.util.find_spec("transformers") is None:
            fake_transformers = ModuleType("transformers")
            fake_transformers.CLIPImageProcessor = lambda **kw: "clip_proc"
            extra_modules["transformers"] = fake_transformers

        with patch.dict(sys.modules, extra_modules):
            out = run_inprocess_redesign(
                shared_pipe=shared_pipe,
                sdxl_unet_dir=self._tmp.name,
                controlnet_dir=self._tmp.name,
                ip_adapter_dir=self._tmp.name,
                source_pil=Image.new("RGB", (256, 256), (30, 60, 120)),
                garment_type="hoodie",
                style_note="minimal monochrome",
                steps=22,
                seed=42,
                progress_cb=lambda pct, msg: events.append((pct, msg)),
                pipeline_cls=_FakeInProcessPipe,
                unet_cls=_FakeUNet,
                controlnet_cls=_FakeControlNet,
                scheduler_cls=_FakeScheduler,
                torch_module=fake_torch_ok,
            )

        self.assertEqual(out.size, (768, 1024))
        # Studio backdrop outside garment silhouette is forced clean white
        self.assertGreaterEqual(min(out.getpixel((5, 5))), 245)
        self.assertEqual(encode_prompt_devices, [("cuda", "cuda")])
        self.assertEqual(te1.device, "cpu")
        self.assertEqual(te2.device, "cpu")
        self.assertEqual(ie.device, "cpu")
        self.assertTrue(any(pct == 16 for pct, _ in events))
        self.assertTrue(any(pct == 95 for pct, _ in events))

        # Also verify shared_pipe pre-encoding offloads CLIP before loading UNet/ControlNet onto GPU
        class _FakeTensor:
            def __init__(self, tag: str, device: str = "cuda"):
                self.tag = tag
                self.device = device

            def to(self, device=None, dtype=None):
                return _FakeTensor(self.tag, str(device))

        pre_encode_log = []
        unet_load_devices = []

        class _CheckOffloadUNet:
            @classmethod
            def from_pretrained(cls, *args, **kwargs):
                unet_load_devices.append((te1.device, te2.device))
                return _TrackDevice("sdxl_unet")

        class _FakePreEncodePipe:
            model_cpu_offload_seq = "text_encoder->text_encoder_2->unet->vae"

            def __init__(self, **kwargs):
                pass

            def __call__(
                self,
                prompt_embeds=None,
                negative_prompt_embeds=None,
                pooled_prompt_embeds=None,
                negative_pooled_prompt_embeds=None,
                **kwargs,
            ):
                assert prompt_embeds is not None
                assert negative_prompt_embeds is not None
                assert pooled_prompt_embeds is not None
                assert negative_pooled_prompt_embeds is not None
                pre_encode_log.append((prompt_embeds.device, te1.device, te2.device))
                return SimpleNamespace(images=[Image.new("RGB", (768, 1024), (80, 90, 100))])

        def _shared_encode(prompt, prompt_2=None, device=None, **kwargs):
            pre_encode_log.append(("encode", str(device), te1.device, te2.device))
            return (
                _FakeTensor("pe", str(device)),
                _FakeTensor("npe", str(device)),
                _FakeTensor("ppe", str(device)),
                _FakeTensor("nppe", str(device)),
            )

        shared_pipe.encode_prompt = _shared_encode
        with patch.dict(sys.modules, extra_modules):
            out_pre = run_inprocess_redesign(
                shared_pipe=shared_pipe,
                sdxl_unet_dir=self._tmp.name,
                controlnet_dir=self._tmp.name,
                ip_adapter_dir=self._tmp.name,
                source_pil=Image.new("RGB", (256, 256), (30, 60, 120)),
                garment_type="dress",
                style_note="",
                steps=20,
                seed=7,
                pipeline_cls=_FakePreEncodePipe,
                unet_cls=_CheckOffloadUNet,
                controlnet_cls=_FakeControlNet,
                scheduler_cls=_FakeScheduler,
                torch_module=fake_torch_ok,
            )
        self.assertEqual(out_pre.size, (768, 1024))
        self.assertEqual(unet_load_devices, [("cpu", "cpu")])
        self.assertEqual(pre_encode_log[0], ("encode", "cuda", "cuda", "cuda"))
        self.assertEqual(pre_encode_log[1], ("cuda", "cpu", "cpu"))

        # Verify diffusers-style positional encode_prompt(prompt, prompt_2, device, ...) & _execution_device pinning
        pos_pipe_log = []

        class _DiffusersPositionalPipe:
            def __init__(self, **kwargs):
                self.text_encoder = kwargs.get("text_encoder")
                self.text_encoder_2 = kwargs.get("text_encoder_2")

            @property
            def device(self):
                return self.text_encoder.device

            @property
            def _execution_device(self):
                return self.device

            def encode_prompt(self, prompt, prompt_2=None, device=None, num_images_per_prompt=1, **kwargs):
                pos_pipe_log.append(("enc", str(device), self.text_encoder.device))
                return "ok"

            def __call__(self, prompt, negative_prompt=None, **kwargs):
                pos_pipe_log.append(("exec", str(self._execution_device)))
                # Pass device positionally just like diffusers 0.25.1 ControlNet.__call__!
                self.encode_prompt(prompt, prompt, self._execution_device)
                return SimpleNamespace(images=[Image.new("RGB", (768, 1024), (80, 90, 100))])

        shared_no_pre = SimpleNamespace(
            scheduler=SimpleNamespace(config={"num_train_timesteps": 1000}),
            vae=vae,
            text_encoder=te1,
            text_encoder_2=te2,
            tokenizer="tok1",
            tokenizer_2="tok2",
            image_encoder=ie,
            feature_extractor="fe",
        )
        with patch.dict(sys.modules, extra_modules):
            out_pos = run_inprocess_redesign(
                shared_pipe=shared_no_pre,
                sdxl_unet_dir=self._tmp.name,
                controlnet_dir=self._tmp.name,
                ip_adapter_dir=self._tmp.name,
                source_pil=Image.new("RGB", (256, 256), (30, 60, 120)),
                garment_type="dress",
                style_note="",
                steps=20,
                seed=7,
                pipeline_cls=_DiffusersPositionalPipe,
                unet_cls=_FakeUNet,
                controlnet_cls=_FakeControlNet,
                scheduler_cls=_FakeScheduler,
                torch_module=fake_torch_ok,
            )
        self.assertEqual(out_pos.size, (768, 1024))
        self.assertEqual(pos_pipe_log, [("exec", "cuda"), ("enc", "cuda", "cuda")])
        self.assertEqual(te1.device, "cpu")
        self.assertEqual(te2.device, "cpu")

    def test_logo_reprojector_preserves_crisp_emblem_and_api_validation(self):
        import cv2
        import numpy as np
        from PIL import ImageDraw

        from logo_compositor import composite_logo_on_garment
        from logo_reprojector import (
            apply_tryon_logo_preservation,
            extract_isolated_flat_emblem,
            reproject_logo_onto_worn_garment,
        )

        # 1. Plain & multi-color striped shirts must NOT trigger false emblem extraction
        plain_shirt = Image.new("RGB", (384, 512), (250, 250, 250))
        ImageDraw.Draw(plain_shirt).rectangle((80, 70, 304, 460), fill=(195, 200, 205))
        self.assertIsNone(extract_isolated_flat_emblem(plain_shirt, "upper_body"))

        striped_shirt = plain_shirt.copy()
        d_str = ImageDraw.Draw(striped_shirt)
        for sx in range(85, 300, 26):
            d_str.rectangle((sx, 75, sx + 12, 455), fill=(35, 65, 130))
        self.assertIsNone(extract_isolated_flat_emblem(striped_shirt, "upper_body"))

        # 2. Isolated crisp badge on flat shirt -> extracted + locked onto blurry worn output
        logo = Image.new("RGBA", (140, 140), (0, 0, 0, 0))
        d_l = ImageDraw.Draw(logo)
        d_l.rectangle((10, 10, 130, 130), fill=(20, 22, 26, 255))
        d_l.rectangle((35, 52, 105, 88), fill=(240, 165, 35, 255))

        comp_flat = composite_logo_on_garment(
            garment_pil=plain_shirt,
            logo_pil=logo,
            x_norm=0.62,
            y_norm=0.40,
            scale_norm=0.26,
            remove_white_bg=False,
        )
        extracted = extract_isolated_flat_emblem(comp_flat, "upper_body")
        self.assertIsNotNone(extracted)

        # Simulate worn model chest with slightly blurred & shifted badge
        worn = Image.new("RGB", (384, 512), (245, 245, 245))
        ImageDraw.Draw(worn).rectangle((70, 90, 314, 480), fill=(188, 194, 200))
        blur_badge = logo.resize((88, 88))
        worn.paste(blur_badge, (195, 175), blur_badge)
        worn_blurred = Image.fromarray(cv2.GaussianBlur(np.array(worn), (9, 9), 3.0))

        # Include upper hair occluder overlapping top edge of chest, AND an interior "head=11" false label
        seg = np.zeros((512, 384), dtype=np.uint8)
        seg[90:480, 70:314] = 4  # upper_clothes
        seg[40:185, 220:260] = 2  # real hair extending down over top-center of badge
        seg[210:235, 230:250] = 11  # printed portrait false head label isolated inside torso

        restored = reproject_logo_onto_worn_garment(
            generated_pil=worn_blurred,
            garment_pil=comp_flat,
            logo_pil=logo,
            x_norm=0.62,
            y_norm=0.40,
            scale_norm=0.26,
            remove_white_bg=False,
            blend_mode="normal",
            category="upper_body",
            output_seg=seg,
            seg_schema="schp",
        )
        self.assertEqual(restored.size, (384, 512))
        # Center of badge (239, 219) has crisp gold pixel restored (even with isolated interior label 11)
        crisp_px = restored.getpixel((239, 219))
        self.assertGreater(crisp_px[0], 210)
        self.assertLess(crisp_px[2], 70)
        # Real hair pixel at (239, 178) stays protected (grey shirt/hair pixel, not black/gold sticker)
        hair_px = restored.getpixel((239, 178))
        self.assertGreater(hair_px[2], 140)

        # 3. apply_tryon_logo_preservation skips parse_fn on plain shirts & invokes it when badge is attached
        parse_calls = []
        noop = apply_tryon_logo_preservation(
            generated_pil=worn_blurred,
            garment_pil=plain_shirt,
            category="upper_body",
            parse_fn=lambda img: (parse_calls.append(img.size) or (seg, "schp")),
        )
        self.assertEqual(noop, worn_blurred)
        self.assertEqual(len(parse_calls), 0)

        prog_calls = []
        with_logo = apply_tryon_logo_preservation(
            generated_pil=worn_blurred,
            garment_pil=comp_flat,
            category="upper_body",
            logo_spec={"logo_pil": logo, "x_norm": 0.62, "y_norm": 0.40, "scale_norm": 0.26},
            parse_fn=lambda img: (parse_calls.append(img.size) or (seg, "schp")),
            progress_cb=lambda: prog_calls.append("ok"),
        )
        self.assertEqual(len(parse_calls), 1)
        self.assertEqual(prog_calls, ["ok"])
        self.assertGreater(with_logo.getpixel((239, 219))[0], 200)

        # 4. API endpoints preserve transparent PNG alpha & validate preserve_logo
        client = TestClient(main.app)
        buf_p = io.BytesIO()
        plain_shirt.save(buf_p, format="PNG")
        buf_logo_rgba = io.BytesIO()
        logo.save(buf_logo_rgba, format="PNG")

        bad_resp = client.post(
            "/api/v1/try-on",
            data={"category": "upper_body", "preserve_logo": "bogus"},
            files={
                "person_image": ("person.png", buf_p.getvalue(), "image/png"),
                "garment_image": ("shirt.png", buf_p.getvalue(), "image/png"),
                "logo_image": ("logo.png", buf_logo_rgba.getvalue(), "image/png"),
            },
        )
        self.assertEqual(bad_resp.status_code, 422)

        small_logo = io.BytesIO()
        Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(small_logo, format="PNG")
        tiny_resp = client.post(
            "/api/v1/try-on",
            data={"category": "upper_body", "preserve_logo": "auto"},
            files={
                "person_image": ("person.png", buf_p.getvalue(), "image/png"),
                "garment_image": ("shirt.png", buf_p.getvalue(), "image/png"),
                "logo_image": ("tiny.png", small_logo.getvalue(), "image/png"),
            },
        )
        self.assertEqual(tiny_resp.status_code, 400)

        # 5. A-line dress chest logo reprojection with DWPose keypoints places badge on bodice, not throat
        from garment_templates import build_garment_blueprint
        from logo_reprojector import _estimate_logo_geometry

        dress_bp = build_garment_blueprint("dress")
        dress_flat = np.full((1024, 768, 3), 250, dtype=np.uint8)
        dress_flat[np.array(dress_bp.mask) > 0] = [195, 198, 204]
        cloth_m = np.zeros((512, 384), dtype=bool)
        cloth_m[120:220, 152:232] = True   # bodice
        cloth_m[220:420, 120:264] = True   # flared dress skirt
        kp_dress = [0.0] * 36
        kp_dress[2 * 2], kp_dress[2 * 2 + 1] = 152.0, 125.0
        kp_dress[5 * 2], kp_dress[5 * 2 + 1] = 232.0, 125.0
        kp_dress[8 * 2], kp_dress[8 * 2 + 1] = 160.0, 235.0
        kp_dress[11 * 2], kp_dress[11 * 2 + 1] = 224.0, 235.0
        est_d = _estimate_logo_geometry(
            garment_rgb=dress_flat,
            logo_w_src=80,
            logo_h_src=80,
            x_norm=0.50,
            y_norm=0.28,
            scale_norm=0.14,
            rotation_deg=0.0,
            category="dresses",
            width_m=384,
            height_m=512,
            keypoints={"pose_keypoints_2d": kp_dress},
            cloth_mask=cloth_m,
        )
        self.assertGreater(est_d["cy"], 158.0)
        self.assertLess(est_d["cy"], 195.0)
        self.assertAlmostEqual(est_d["cx"], 192.0, delta=6.0)

        # 6. Detached black stock footer strip separated below even a thin flower emblem is stripped cleanly
        from logo_compositor import _strip_detached_footer_banner

        flower_with_footer = np.full((240, 200, 4), (0, 0, 0, 0), dtype=np.uint8)
        flower_with_footer[10:42, 82:124] = [225, 30, 40, 255]    # flower head (~1344 px)
        flower_with_footer[42:118, 97:103] = [60, 160, 40, 255]   # thin stem (~456 px < footer area!)
        flower_with_footer[222:236, 4:196] = [12, 12, 14, 255]    # black watermark footer bar (~2688 px)
        cleaned_flower = _strip_detached_footer_banner(Image.fromarray(flower_with_footer, mode="RGBA"))
        self.assertLess(cleaned_flower.height, 120)
        self.assertEqual(cleaned_flower.width, 42)


if __name__ == "__main__":
    unittest.main()
