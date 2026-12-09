"""Real local image-provider/renderer handoffs with per-era pregrade receipts."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageOps
from PIL.PngImagePlugin import PngInfo

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import build_profile
from look_profile import load_profile
from image_provider import ImageSession, CAPABILITY_SCHEMA, RESULT_SCHEMA
from compositor.collage_looks import (PRE_GRADE_MARKER, grade_identity, pregrade_asset,
                                    profile_for_chapter)
from compositor.renderer import Renderer


def capability(mode="callback"):
    return {"schema": CAPABILITY_SCHEMA, "providers": [{"id": "fixture", "kind": "host",
        "name": "Local test fixture callback", "available": True, "observed_in_session": True,
        "evidence": "The test supplies an existing local raster; no remote call or generation occurs",
        "mode": mode, "already_installed": True, "enabled": True, "paid": False}]}


def row(chapter, **changes):
    result = {"id": chapter, "shot_id": {"archive": "S1", "present": "S2"}.get(chapter, "S1"),
        "purpose": "cutout_object", "prompt": "an illustrative unbranded paper object",
        "aspect": "1:1", "size": [96, 96], "cutout_ready": True,
        "subject_kind": "fictional", "subject_type": "object", "look_chapter": chapter}
    result.update(changes)
    return result


class CollagePregradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory(prefix="collage-pregrade-profile-")
        cls.addClassCleanup(cls.shared.cleanup)
        cls.profile_path = Path(cls.shared.name) / "look/look_profile.json"
        brand = json.loads((ROOT / "examples/documentary-demo/brands/northvale/brand_kit.json").read_text())
        brand.update(look_preset="era_split", era_split={"chapters": [
            {"id": "archive", "start_frame": 0, "preset": "archival_crt", "boundary": None},
            {"id": "present", "start_frame": 30, "preset": "parchment_scrapbook",
             "boundary": {"from": "S1", "to": "S2", "motivation": "Past evidence becomes a present-day document"}}]})
        # Retain the real supplied-kit source bytes and relative-path root.
        kit_path = ROOT / "examples/documentary-demo/brands/northvale/brand_kit.json"
        temporary_kit = Path(cls.shared.name) / "kit"
        temporary_kit.mkdir()
        for name in (brand["logo"]["path"], brand["logo"]["license_path"]):
            (temporary_kit / name).write_bytes((kit_path.parent / name).read_bytes())
        (temporary_kit / "brand_kit.json").write_text(json.dumps(brand))
        build_profile(temporary_kit / "brand_kit.json", output=cls.profile_path, project_bpm=brand["sound"]["bpm"])
        cls.profile = load_profile(cls.profile_path)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="collage-pregrade-case-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        yy, xx = np.mgrid[:41, :63]
        rgba = np.stack(((xx*7+yy*11)%256, (xx*13+yy*3)%256,
                         (xx*3+yy*17)%256, np.full_like(xx, 255)), axis=-1).astype(np.uint8)
        rgba[:7, :9, :3] = 128
        rgba[33:, :7, 3] = 0
        self.raw = self.root / "original.png"
        Image.fromarray(rgba, "RGBA").save(self.raw)
        self.calls = []

    def adapter(self, request):
        self.calls.append(request["asset_id"])
        return {"path": str(self.raw), "provider_name": "Actual local raster fixture",
                "prompt_used": request["prompt_used"]}

    def session(self, name="project", *, mode="callback", adapter=None):
        return ImageSession(self.root / name, capability(mode),
                            {"fixture": adapter or self.adapter} if mode == "callback" else None)

    def test_era_requires_an_actual_authored_chapter(self):
        session = self.session()
        for chapter in (None, "invented"):
            with self.subTest(chapter=chapter), self.assertRaisesRegex(ValueError, "actual authored era chapter"):
                session.create_plan([row("archive", look_chapter=chapter)], look_profile=self.profile_path)
        with self.assertRaisesRegex(ValueError, "reason"):
            session.create_plan([row("present", pregrade_policy="preserve_existing")], look_profile=self.profile_path)
        self.assertFalse(self.calls)

    def test_pregrade_precedes_fit_and_saved_pixels_bind_actual_chapter_once(self):
        session = self.session(); original_sha = hashlib.sha256(self.raw.read_bytes()).hexdigest()
        plan = session.create_plan([row("archive"), row("present")], look_profile=self.profile_path)
        result = session.run_plan(look_profile=self.profile_path)
        self.assertEqual(result["status"], "complete")
        output_hashes = []
        for record in result["images"]:
            chapter = record["look_chapter"]
            active = profile_for_chapter(self.profile, chapter)
            request = next(item["request"] for item in plan["images"] if item["id"] == chapter)
            self.assertEqual(request["grade_identity"], grade_identity(active))
            provenance = record["result"]["provenance"]
            receipt = provenance["pregrade"]
            self.assertEqual(receipt["chapter_id"], chapter)
            self.assertEqual(receipt["lut_sha256"], active["grade"]["lut_sha256"])
            self.assertEqual(receipt["input_size"], [63, 41])
            self.assertEqual(receipt["output_size"], [96, 96])
            self.assertTrue(receipt["following_operations"])
            self.assertEqual(provenance["original"]["sha256"], original_sha)
            with Image.open(self.raw) as im:
                prepared, _ = pregrade_asset(im.convert("RGBA"), active, preserve_neutral_key=True)
            prepared = ImageOps.contain(prepared, (96, 96), Image.Resampling.LANCZOS)
            expected = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
            expected.alpha_composite(prepared, ((96-prepared.width)//2, (96-prepared.height)//2))
            with Image.open(record["result"]["path"]) as im:
                decoded = im.convert("RGBA")
            self.assertEqual(decoded.tobytes(), expected.tobytes())
            self.assertEqual(json.loads(decoded.info[PRE_GRADE_MARKER]), receipt)
            again, repeated = pregrade_asset(decoded, active)
            self.assertEqual(again.tobytes(), decoded.tobytes())
            self.assertEqual(repeated["application"], "already_applied")
            output_hashes.append(hashlib.sha256(decoded.tobytes()).hexdigest())
        self.assertEqual(len(set(output_hashes)), 2)
        self.assertEqual(hashlib.sha256(self.raw.read_bytes()).hexdigest(), original_sha)
        self.assertEqual(self.calls, ["archive", "present"])

    def test_reloaded_selected_profile_preserves_chapter_and_renderer_skips_second_grade(self):
        active = profile_for_chapter(self.profile, "present")
        session = self.session()
        result = session.request_image("cutout_object", "invented object", "1:1", [96, 96], True,
            active, session.root / "present.png", asset_id="present", shot_id="S2", subject_kind="fictional")
        self.assertEqual(result["provenance"]["pregrade"]["chapter_id"], "present")
        shots = []
        for index in range(2):
            layers = [{"id": role, "kind": "shape", "role": role, "size": [1, 1],
                       "x": 0, "y": 0, "z": z, "opacity": 0}
                      for role, z in (("background", 1800), ("midground", 0),
                                      ("foreground", -500), ("atmosphere", -600))]
            if index == 1:
                layers.append({"id": "prepared", "kind": "image", "role": "foreground",
                    "path": result["path"], "size": [96, 96], "x": 48, "y": 48, "z": -400})
            shots.append({"id": f"S{index+1}", "start_frame": index*30, "end_frame": (index+1)*30, "layers": layers})
        scene = {"schema": "mental-world-compositor/1", "width": 96, "height": 96, "fps": 30,
            "total_frames": 60, "seed": 7, "look_profile": str(self.profile_path), "shots": shots,
            "transitions": [{"from": "S1", "to": "S2", "type": "dissolve", "start_frame": 28,
                             "cut_frame": 30, "end_frame": 32}]}
        renderer = Renderer(scene, self.root)
        layer = next(item for item in renderer.scene["shots"][1]["layers"] if item["id"] == "prepared")
        source = renderer.source(layer, 31)
        with Image.open(result["path"]) as original:
            # Renderer source planes are associated-alpha RGBa, not straight
            # RGBA. The only pixel conversion here must be alpha packing.
            expected = np.asarray(original.convert("RGBA"), np.float32)/255
            expected[..., :3] *= expected[..., 3:4]
        self.assertEqual(source.mode, "RGBa")
        self.assertEqual(source.tobytes(), np.rint(expected*255).astype(np.uint8).tobytes())
        evidence = next(value["metadata"] for value in renderer.source_metadata.values()
                        if value["layer_id"] == "prepared")
        self.assertEqual(evidence["asset_pregrade"]["application"], "already_applied")
        self.assertEqual(evidence["asset_pregrade"]["chapter_id"], "present")

    def test_resume_keeps_real_outputs_and_does_not_regrade_or_recall_adapter(self):
        rows = [row("archive"), row("present")]
        session = self.session(); session.create_plan(rows, look_profile=self.profile_path)
        first = session.run_plan(look_profile=self.profile_path)
        identities = [record["result"]["provenance"]["output"] for record in first["images"]]
        resumed = self.session(); resumed.create_plan(rows, look_profile=self.profile_path)
        second = resumed.run_plan(look_profile=self.profile_path)
        self.assertEqual(self.calls, ["archive", "present"])
        self.assertEqual(identities, [record["result"]["provenance"]["output"] for record in second["images"]])
        changed = deepcopy(rows); changed[0]["look_chapter"] = "present"
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            resumed.create_plan(changed, look_profile=self.profile_path)

    def test_pending_handoff_uses_its_recorded_chapter_after_reload(self):
        session = self.session(mode="handoff")
        session.create_plan([row("present")], look_profile=self.profile_path)
        pending = session.run_plan(look_profile=self.profile_path)
        self.assertEqual(pending["status"], "awaiting_external_result")
        request = pending["images"][0]["request"]
        completed = self.session(mode="handoff").complete_handoff("present",
            {"schema": RESULT_SCHEMA, "request_sha256": request["request_sha256"], "path": str(self.raw),
             "prompt_used": request["prompt_used"], "provider_name": "Actual local handoff result"},
            look_profile=self.profile_path)
        self.assertEqual(completed["provenance"]["pregrade"]["chapter_id"], "present")
        self.assertEqual(completed["provenance"]["pregrade"]["look_preset"], "parchment_scrapbook")
        self.assertEqual(session.run_plan(look_profile=self.profile_path)["completed_images"], 1)

    def test_existing_different_treatment_fails_or_is_explicitly_preserved(self):
        archive = profile_for_chapter(self.profile, "archive")
        with Image.open(self.raw) as original:
            prepared, receipt = pregrade_asset(original.convert("RGBA"), archive, preserve_neutral_key=True)
        metadata = PngInfo(); metadata.add_text(PRE_GRADE_MARKER, prepared.info[PRE_GRADE_MARKER])
        already_prepared = self.root / "archival-source.png"; prepared.save(already_prepared, pnginfo=metadata)
        def adapter(request):
            return {"path": str(already_prepared), "prompt_used": request["prompt_used"],
                    "provider_name": "Local already-prepared test fixture"}
        blocked = self.session("blocked", adapter=adapter)
        blocked.create_plan([row("present", size=[63, 41], aspect="63:41")], look_profile=self.profile_path)
        with self.assertRaisesRegex(ValueError, "different grade/chapter"):
            blocked.run_plan(look_profile=self.profile_path)
        allowed = self.session("preserved", adapter=adapter)
        allowed.create_plan([row("present", size=[63, 41], aspect="63:41", pregrade_policy="preserve_existing",
            pregrade_reason="The evidence document carries its authored archival paper into the present")],
            look_profile=self.profile_path)
        record = allowed.run_plan(look_profile=self.profile_path)["images"][0]["result"]
        with Image.open(record["path"]) as opened:
            self.assertEqual(opened.convert("RGBA").tobytes(), prepared.tobytes())
            marker = json.loads(opened.info[PRE_GRADE_MARKER])
        self.assertEqual(marker["application"], "preserved_existing_treatment")
        self.assertEqual(marker["grade_identity"], receipt["grade_identity"])
        self.assertEqual(marker["chapter_id"], "archive")
        self.assertEqual(marker["requested_chapter_id"], "present")


if __name__ == "__main__":
    unittest.main()
