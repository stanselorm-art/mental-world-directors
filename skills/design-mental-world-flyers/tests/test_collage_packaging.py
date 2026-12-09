"""Exercise the real collage profile through native thumbnail and flyer output."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageFilter


REPO = Path(__file__).resolve().parents[3]
MOTION = REPO / "skills/direct-mental-world-motion"
DEMO = REPO / "examples/documentary-demo"
sys.path.insert(0, str(MOTION / "scripts"))
from build_look_profile import build_profile
from look_profile import load_profile
from compositor.collage_looks import profile_at_frame


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


packaging = load("collage_packaging_integration", REPO / "skills/design-mental-world-flyers/scripts/make_thumbnail.py")
art = load("collage_packaging_original_art", DEMO / "demo_art.py")


@unittest.skipUnless(shutil.which("ffmpeg"), "Exact local vector logo rendering requires FFmpeg")
class CollagePackagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="collage-packaging-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.cases = []
        for name, bpm, preset in (("northvale", 100, "broadsheet_microfilm"),
                                  ("voltcrate", 140, "archival_crt")):
            source = DEMO / "brands" / name
            kit = json.loads((source / "brand_kit.json").read_text())
            kit.update(look_preset=preset, cadence="posterize_12", cadence_phase=1)
            directory = cls.root / name
            kit_directory = directory / "kit"
            kit_directory.mkdir(parents=True)
            for key in ("path", "license_path"):
                relative = kit["logo"][key]
                (kit_directory / relative).write_bytes((source / relative).read_bytes())
            kit_path = kit_directory / "brand_kit.json"
            kit_path.write_text(json.dumps(kit, indent=2) + "\n")
            profile_path = directory / "direction/look_profile.json"
            build_profile(kit_path, output=profile_path, project_bpm=bpm)
            profile = load_profile(profile_path)
            hero = directory / "parcel.png"
            art.prop("parcel", profile, cutout=True).save(hero)
            brief = {"concepts": [
                {"id": "hidden-cost", "headline": "THE HIDDEN COST", "proposition": "A promise conceals its cost", "composition": "hero_right"},
                {"id": "broken-promise", "headline": "ONE BROKEN PROMISE", "proposition": "An interrupted commitment separates people", "composition": "hero_left"},
                {"id": "success-hides", "headline": "WHAT SUCCESS HIDES", "proposition": "Growth obscures the supporting structure", "composition": "hero_center"}],
                "recommended_concept": "hidden-cost",
                "hero": {"path": str(hero), "sha256": hashlib.sha256(hero.read_bytes()).hexdigest(),
                    "source": "Original procedural parcel authored by this repository", "rights": "Original project artwork",
                    "kind": "object", "visible_text": []},
                "flyer": {"title": "The Promise of Tomorrow", "subtitle": "A fictional documentary about the price of a promise.",
                    "footer": "ASTER RELAY / FICTIONAL STORY"}}
            output = directory / "package"
            report = packaging.build_package(brief, profile_path, output, motion_skill=MOTION)
            cls.cases.append({"name": name, "preset": preset, "profile": profile, "root": output, "report": report})

    def test_native_packages_keep_measured_glyph_contrast_under_real_preset_finish(self):
        for case in self.cases:
            with self.subTest(brand=case["name"]):
                root, report = case["root"], case["report"]
                self.assertEqual(len(report["concepts"]), 3)
                self.assertTrue(all(row["check_status"] == "valid" for row in report["concepts"]))
                checks = json.loads((root / "flyer-check.json").read_text())
                self.assertEqual(checks["status"], "passed")
                for row in checks["checks"]["actual_native_glyph_contrast"]:
                    self.assertEqual(row["status"], "measured")
                    self.assertGreaterEqual(row["ratio"], 4.5)
                layout = json.loads((root / "flyer-layout.json").read_text())
                _, modules = packaging.shared_modules(MOTION)
                svg = ET.fromstring((root / "flyer.svg").read_text())
                filters = {element.attrib["id"]: element for element in svg.iter()
                           if element.tag.endswith("}filter")}
                for region in layout["text_regions"]:
                    # The contrast mask is still the exact original glyph
                    # raster, never eroded or swapped for favorable pixels.
                    plane = modules["type"].render_type(region["spec"], frame=0, fps=24, asset_root=root)
                    expected = Image.new("L", (1080, 1350))
                    expected.paste(plane.getchannel("A"), tuple(region["position"]))
                    with Image.open(root / region["mask"]["path"]) as recorded:
                        self.assertEqual(recorded.tobytes(), expected.tobytes())
                    support = region.get("optical_underprint")
                    if case["preset"] == "archival_crt":
                        self.assertIsNotNone(support)
                        self.assertFalse(support["glyph_mask_changed"])
                        self.assertEqual(support["color"], case["profile"]["palette"][support["color_role"]])
                        dilation = expected.filter(ImageFilter.MaxFilter(2*support["radius_px"]+1))
                        with Image.open(root / support["support_mask"]["path"]) as stored:
                            self.assertEqual(stored.tobytes(), dilation.tobytes())
                        # The editable filter follows the live SVG text after
                        # changes; the underprint is not a stale text bitmap.
                        self.assertIn("flyer-"+region["id"]+"-underprint", filters)
                    else:
                        self.assertIsNone(support)
                self.assertIsNone(report["quality_pass"])
                self.assertEqual(report["manual_review"]["status"], "not_performed")

    def test_saved_outputs_use_the_actual_shared_optical_finish_once(self):
        _, modules = packaging.shared_modules(MOTION)
        for case in self.cases:
            profile = profile_at_frame(load_profile(case["root"] / "direction/look_profile.json"), 0)
            for stem in ("thumbnail-hidden-cost", "flyer"):
                with self.subTest(brand=case["name"], output=stem):
                    with Image.open(case["root"] / (stem + "-prefinish.png")) as image:
                        actual = modules["finish"].finish_frame(image.convert("RGB"), profile["finishing"],
                            frame=0, seed=packaging.SEED, profile=profile)
                    with Image.open(case["root"] / (stem + ".png")) as saved:
                        self.assertEqual(saved.convert("RGB").tobytes(), actual.tobytes())
                    svg = (case["root"] / (stem + ".svg")).read_text()
                    self.assertIn(case["preset"], svg)
            recorded = case["report"]["companion"]["modules"]["looks"]
            self.assertEqual(recorded["sha256"], hashlib.sha256(Path(modules["looks"].__file__).read_bytes()).hexdigest())

    def test_newsprint_material_respects_the_thumbnail_dark_role(self):
        case = self.cases[0]
        # The general newsprint preset uses paper as a film background. Static
        # packaging explicitly uses the profile's dark thumbnail role instead;
        # applying the paper-role ground here would destroy light-title contrast.
        profile = case["profile"]
        self.assertEqual(profile["finishing"]["collage"]["material"]["background_role"], "paper")
        with Image.open(case["root"] / "assets/thumbnail-hidden-cost-background.png") as image:
            values = np.asarray(image.convert("RGB"), dtype=np.float64) / 255
        linear = np.where(values <= .04045, values / 12.92, ((values + .055) / 1.055) ** 2.4)
        luminance = linear @ np.array([.2126, .7152, .0722])
        self.assertLess(float(np.mean(luminance)), .18)
        self.assertEqual(case["report"]["brand_settings"]["palette"], profile["palette"])


if __name__ == "__main__":
    unittest.main()
