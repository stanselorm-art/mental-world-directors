"""Real two-brand static packages, portable sources and preservation failures."""
from __future__ import annotations

from copy import deepcopy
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
from PIL import Image, ImageOps


REPO = Path(__file__).resolve().parents[3]
MOTION = REPO / "skills/direct-mental-world-motion"
DEMO = REPO / "examples/documentary-demo"
sys.path.insert(0, str(MOTION / "scripts"))
from build_look_profile import build_profile
from look_profile import load_profile


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load("documentary_packaging_builder_tests", REPO / "skills/design-mental-world-flyers/scripts/make_thumbnail.py")
checker = load("documentary_packaging_checker_tests", REPO / "skills/design-mental-world-flyers/scripts/check_thumbnail.py")
flyer_checker = load("documentary_packaging_flyer_tests", REPO / "skills/design-mental-world-flyers/scripts/check_flyer.py")
art = load("documentary_packaging_art_tests", DEMO / "demo_art.py")


def brief_for(path):
    return {"concepts": [
        {"id": "hidden-cost", "headline": "THE HIDDEN COST", "proposition": "The hidden cost behind a simple delivery promise", "composition": "hero_right"},
        {"id": "broken-promise", "headline": "ONE BROKEN PROMISE", "proposition": "One missed promise can undermine the whole company", "composition": "hero_left"},
        {"id": "success-hides", "headline": "WHAT SUCCESS HIDES", "proposition": "A successful-looking metric conceals customer harm", "composition": "hero_center"}],
        "recommended_concept": "hidden-cost",
        "hero": {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "source": "original_procedural",
                 "rights": "Original project artwork", "kind": "object", "visible_text": []},
        "flyer": {"title": "The Promise of Tomorrow", "subtitle": "A fictional documentary about the price of a promise.",
                  "footer": "ASTER RELAY / FICTIONAL STORY"}}


@unittest.skipUnless(shutil.which("ffmpeg"), "Exact vector logo rendering requires local FFmpeg/librsvg")
class DocumentaryPackagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="documentary-packaging-tests-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.brands = {}
        for name, bpm in (("northvale", 100), ("voltcrate", 140)):
            parent = cls.root / name
            profile_path = parent / "direction/look_profile.json"
            build_profile(DEMO / "brands" / name / "brand_kit.json", output=profile_path, project_bpm=bpm)
            profile = load_profile(profile_path)
            hero = parent / "parcel.png"
            art.prop("parcel", profile, cutout=True).save(hero)
            brief = brief_for(hero)
            output = parent / "package"
            result = builder.build_package(brief, profile_path, output, motion_skill=MOTION)
            cls.brands[name] = {"root": output, "profile": profile, "profile_path": profile_path,
                               "hero": hero, "brief": brief, "result": result}

    def test_all_six_real_previews_pass_independent_pixel_and_glyph_checks(self):
        for name, case in self.brands.items():
            root = case["root"]
            for concept in case["result"]["concepts"]:
                with self.subTest(brand=name, concept=concept["id"]):
                    checked = checker.check_thumbnail(root / concept["manifest"],
                        root / concept["image"], root / concept["preview"], profile_path=root / "direction/look_profile.json")
                    self.assertEqual(checked["status"], "valid", checked["errors"])
                    self.assertTrue(checked["manual_review_required"])
                    self.assertEqual(checked["manual_review"]["status"], "not_performed")
                    with Image.open(root / concept["image"]) as large, Image.open(root / concept["preview"]) as small:
                        self.assertEqual(large.size, (1280, 720))
                        self.assertEqual(small.size, (168, 94))
                        reduced = ImageOps.contain(large, (168, 94), Image.Resampling.LANCZOS)
                        self.assertEqual(small.crop((0, 0, 167, 94)).tobytes(), reduced.tobytes())

    def test_exact_editable_flyers_pass_source_fonts_and_real_pixel_contrast(self):
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                root = case["root"]
                report = flyer_checker.check(root / "flyer-layout.json", root / "flyer.png", root / "flyer.svg")
                self.assertEqual(report["status"], "passed", report["errors"])
                self.assertTrue(all(item["matched"] for item in report["checks"]["copy"]["items"]))
                self.assertTrue(all(item["matched_svg_face"] for item in report["checks"]["fonts"]["declared_files"]))
                saved = json.loads((root / "flyer-check.json").read_text())
                measurements = saved["checks"]["actual_native_glyph_contrast"]
                self.assertEqual({row["id"] for row in measurements}, {"title", "subtitle", "footer"})
                self.assertTrue(all(row["status"] == "measured" and row["ratio"] >= 4.5 for row in measurements))
                with Image.open(root / "flyer.png") as image:
                    self.assertEqual((image.mode, image.size), ("RGB", (1080, 1350)))
                svg = ET.fromstring((root / "flyer.svg").read_text())
                text = {element.attrib["id"]: " ".join("".join(element.itertext()).split())
                        for element in svg.iter() if element.tag.endswith("}text")}
                self.assertEqual(text, case["brief"]["flyer"])
                self.assertIn("editable pre-finish composition", (root / "flyer.svg").read_text())

    def test_profile_font_logo_notices_and_original_hero_are_byte_identical(self):
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                root, profile = case["root"], case["profile"]
                self.assertEqual((root / "direction/look_profile.json").read_bytes(), case["profile_path"].read_bytes())
                copied = load_profile(root / "direction/look_profile.json")
                self.assertEqual(copied["_runtime"]["sha256"], profile["_runtime"]["sha256"])
                original_root = Path(profile["_runtime"]["root"])
                for path in profile["_runtime"]["assets"]:
                    relative = Path(path).relative_to(original_root)
                    self.assertEqual((root / "direction" / relative).read_bytes(), Path(path).read_bytes())
                self.assertEqual((root / "assets/hero.png").read_bytes(), case["hero"].read_bytes())
                self.assertTrue((root / "SOURCE_NOTES.md").is_file())
                self.assertEqual(case["result"]["profile_sha256"], profile["_runtime"]["sha256"])
                self.assertEqual(case["result"]["hero"]["rights_archive"], "Object hero source and rights declaration are bundled")

    def test_actual_subtitles_balance_without_changing_copy_font_or_spacing(self):
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                manifest = json.loads((case["root"] / "flyer-layout.json").read_text())
                subtitle = next(row for row in manifest["text_regions"] if row["id"] == "subtitle")
                layout = subtitle["paragraph_layout"]
                self.assertEqual(layout["status"], "balanced_line_breaks")
                self.assertTrue(layout["normalized_copy_preserved"])
                self.assertEqual(" ".join(subtitle["text"].split()), case["brief"]["flyer"]["subtitle"])
                self.assertEqual(subtitle["spec"]["font_size"], 40)
                self.assertEqual(layout["font_size_preserved"], 40)
                self.assertEqual(subtitle["line_count"], 2)
                self.assertGreaterEqual(len(layout["lines"][-1].split()), 2)
                for key in ("tracking", "line_spacing"):
                    self.assertEqual(subtitle["spec"][key], case["profile"]["component_skin"][key])
                self.assertEqual(subtitle["font_sha256"], case["profile"]["fonts"]["text"]["sha256"])

    def test_deliberate_line_breaks_are_preserved_and_impossible_reflow_is_refused(self):
        _, modules = builder.shared_modules(MOTION)
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                manifest = json.loads((case["root"] / "flyer-layout.json").read_text())
                record = next(row for row in manifest["text_regions"] if row["id"] == "subtitle")
                spec = deepcopy(record["spec"])
                spec["text"] = "A fictional documentary about the price of a\npromise."
                raster = modules["type"].render_type(spec, frame=0, fps=24, asset_root=case["root"])
                balanced, actual, report = builder.balance_paragraph(spec, raster, modules["type"], case["root"])
                self.assertEqual(balanced, spec)
                self.assertEqual(actual.tobytes(), raster.tobytes())
                self.assertEqual(report["status"], "unchanged")
                self.assertIn("Explicit", report["reason"])
                short = {**spec, "text": "tomorrow tomorrow tomorrow", "size": [200, 240]}
                raster = modules["type"].render_type(short, frame=0, fps=24, asset_root=case["root"])
                with self.assertRaisesRegex(ValueError, "same-size reflow"):
                    builder.balance_paragraph(short, raster, modules["type"], case["root"])

    def test_three_propositions_have_different_geometry_and_recommended_aliases(self):
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                result, root = case["result"], case["root"]
                self.assertEqual(len({row["proposition"] for row in result["concepts"]}), 3)
                self.assertEqual(len({row["mechanism"]["kind"] for row in result["concepts"]}), 3)
                hero_boxes = []
                for row in result["concepts"]:
                    manifest = json.loads((root / row["manifest"]).read_text())
                    hero_boxes.append(tuple(manifest["hero_transform"]["box"]))
                    self.assertEqual(len(manifest["heroes"]), 1)
                    self.assertEqual(manifest["brand_settings"]["motion"], case["profile"]["motion"])
                    self.assertEqual(manifest["brand_settings"]["sound"], case["profile"]["sound"])
                self.assertEqual(len(set(hero_boxes)), 3)
                chosen = next(row for row in result["concepts"] if row["id"] == result["recommended_concept"])
                self.assertEqual((root / "thumbnail.png").read_bytes(), (root / chosen["image"]).read_bytes())
                self.assertEqual((root / "thumbnail-168x94.png").read_bytes(), (root / chosen["preview"]).read_bytes())
                self.assertEqual(result["status"], "rendered_review_required")
                self.assertIsNone(result["quality_pass"])
                self.assertEqual(result["manual_review"]["status"], "not_performed")

    def test_the_two_profiles_change_actual_pixels_and_exact_font_assets(self):
        cases = [self.brands[name] for name in ("northvale", "voltcrate")]
        self.assertNotEqual(cases[0]["profile"]["fonts"]["display"]["sha256"], cases[1]["profile"]["fonts"]["display"]["sha256"])
        for name in ("thumbnail.png", "flyer.png"):
            arrays = []
            for case in cases:
                with Image.open(case["root"] / name) as image:
                    arrays.append(np.asarray(image.resize((160, 160)), dtype=np.int16))
            self.assertGreater(float(np.mean(np.abs(arrays[0] - arrays[1]))), 7)

    def test_packaged_sources_reproduce_identical_pixels_after_relocation(self):
        source = self.brands["northvale"]["root"]
        relocated = self.root / "relocated-inputs"
        shutil.copytree(source, relocated)
        output = self.root / "reproduced"
        result = builder.build_package(relocated / "brief.json", relocated / "direction/look_profile.json", output, motion_skill=MOTION)
        for name in ("thumbnail.png", "thumbnail-168x94.png", "flyer.png"):
            self.assertEqual((output / name).read_bytes(), (source / name).read_bytes())
        self.assertEqual(result["profile_sha256"], self.brands["northvale"]["result"]["profile_sha256"])
        report = checker.check_thumbnail(output / "thumbnail-hidden-cost.json")
        self.assertEqual(report["status"], "valid", report["errors"])

    def test_existing_outputs_and_sources_are_preserved(self):
        case = self.brands["northvale"]
        before = {path.relative_to(case["root"]): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in case["root"].rglob("*") if path.is_file()}
        with self.assertRaisesRegex(ValueError, "Output already exists"):
            builder.build_package(case["brief"], case["profile_path"], case["root"])
        after = {path.relative_to(case["root"]): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in case["root"].rglob("*") if path.is_file()}
        self.assertEqual(before, after)

    def test_wrong_hero_hash_repeated_proposition_and_excess_copy_are_refused(self):
        case = self.brands["northvale"]
        wrong_hash = deepcopy(case["brief"]); wrong_hash["hero"]["sha256"] = "0" * 64
        repeated = deepcopy(case["brief"]); repeated["concepts"][1]["proposition"] = repeated["concepts"][0]["proposition"]
        excessive = deepcopy(case["brief"]); excessive["concepts"][0]["headline"] = "FIVE WORDS ARE TOO MANY"
        embedded = deepcopy(case["brief"]); embedded["hero"]["visible_text"] = ["Extra copy"]
        for index, value in enumerate((wrong_hash, repeated, excessive, embedded)):
            with self.subTest(case=index):
                destination = self.root / ("refused-" + str(index))
                with self.assertRaises(ValueError):
                    builder.build_package(value, case["profile_path"], destination)
                self.assertFalse(destination.exists())

    def test_person_requires_bound_authorized_source_and_paths_stay_local(self):
        case = self.brands["northvale"]
        person = deepcopy(case["brief"]); person["hero"]["kind"] = "person"
        with self.assertRaises(ValueError):
            builder.build_package(person, case["profile_path"], self.root / "unverified-person")
        for value in ("https://example.invalid/hero.png", "//server/share/hero.png", "\\\\server\\share\\hero.png"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    builder.local(value)
        alias = self.root / "hero-symlink.png"
        try:
            alias.symlink_to(case["hero"])
        except OSError:
            self.skipTest("This host does not permit symlink creation")
        with self.assertRaisesRegex(ValueError, "symlink"):
            builder.local(alias)


if __name__ == "__main__":
    unittest.main()
