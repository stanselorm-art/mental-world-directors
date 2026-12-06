"""Real-pixel and provenance regressions for the optional local still finisher.

These tests establish rendering/integrity behavior, never artistic acceptance or
automatic recognition of the declared thumbnail hero and visible text.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw, ImageOps


FLYER = Path(__file__).resolve().parents[1]
MOTION = FLYER.parent / "direct-mental-world-motion"
SCRIPT = FLYER / "scripts" / "finish_still.py"
SPEC = importlib.util.spec_from_file_location("test_local_flyer_finisher", SCRIPT)
finisher = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = finisher
SPEC.loader.exec_module(finisher)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def quiet(**changes):
    settings = {
        "bloom": {"strength": 0}, "halation": {"strength": 0},
        "vignette": {"strength": 0}, "grain": {"strength": 0},
        "aberration_px": 0, "sharpen": {"percent": 0}, "denoise": 0,
    }
    settings.update(changes)
    return settings


class StillFinishingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = finisher.load_shared_modules(MOTION)
        cls.companion_temp = tempfile.TemporaryDirectory(prefix="flyer-companion-")
        cls.alternate = Path(cls.companion_temp.name) / "local-motion"
        cls.alternate.mkdir()
        shutil.copy2(MOTION / "SKILL.md", cls.alternate / "SKILL.md")
        shutil.copytree(MOTION / "scripts", cls.alternate / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    @classmethod
    def tearDownClass(cls):
        cls.companion_temp.cleanup()

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="flyer-finish-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.base = self.root / "base.png"
        self.size = (192, 128)
        image = Image.new("RGB", self.size, (26, 39, 54))
        ImageDraw.Draw(image).rectangle((16, 12, 70, 40), fill=(180, 128, 50))
        image.save(self.base)
        for name in ("DejaVuSans.ttf", "DejaVuSerif-Bold.ttf"):
            shutil.copy2(MOTION / "scripts/compositor/examples/assets" / name,
                         self.root / name)
        self.config = {
            "schema": "mental-world-still/1", "size": list(self.size), "seed": 23,
            "brand_swatches": ["#1a2736", "#b48032", "#f6f1e7"],
            "finishing": quiet(), "layers": [],
        }
        self.config_path = self.root / "still.json"

    def write_config(self, data=None, name="still.json"):
        path = self.root / name
        path.write_text(json.dumps(self.config if data is None else data, indent=2) + "\n",
                        encoding="utf-8")
        return path

    def render(self, name="render", data=None, *, base=None, motion_skill=MOTION):
        config = self.write_config(data)
        out = self.root / name
        report = finisher.finish_still(base or self.base, config, out,
                                       motion_skill=motion_skill)
        return report, out

    def text_layer(self, **changes):
        layer = {
            "id": "headline", "type": "text", "position": [8, 68],
            "size": [176, 44], "text": "WORK", "font": "DejaVuSans.ttf",
            "font_size": 24, "color": "#f6f1e7", "padding": 4,
            "align": "left", "vertical_align": "middle", "wrap": False,
        }
        layer.update(changes)
        return layer

    def asset_record(self, path, asset_id, kind="photo"):
        return {
            "id": asset_id, "path": Path(path).relative_to(self.root).as_posix(),
            "kind": kind, "sha256": sha(path),
            "source": {"kind": "procedural_fixture", "creator": "Local test author",
                       "locator": "Locally authored diagnostic fixture, not historical evidence"},
            "rights": {"status": "owned", "license": "Original diagnostic artwork",
                       "allows_derivatives": True, "allows_commercial": True,
                       "attribution": "", "owned_declaration": "I created this diagnostic fixture and permit this test use."},
        }

    def font_asset(self):
        licence = self.root / "DejaVu-LICENSE.txt"
        shutil.copy2(MOTION / "scripts/compositor/examples/assets/DejaVu-LICENSE.txt", licence)
        record = self.asset_record(self.root / "DejaVuSans.ttf", "font", "font")
        record["source"] = {"kind": "bundled_licensed_font", "creator": "DejaVu font authors",
                            "locator": "Bundled DejaVuSans.ttf and its accompanying licence"}
        record["rights"] = {
            "status": "licensed", "license": "DejaVu and Bitstream Vera font licence",
            "allows_derivatives": True, "allows_commercial": True, "attribution": "",
            "evidence_path": licence.name, "evidence_sha256": sha(licence),
        }
        return record

    def test_shared_modules_are_actually_called_and_output_is_real(self):
        self.config["layers"] = [
            {"id": "paper", "type": "texture", "position": [96, 4],
             "size": [80, 48], "kind": "paper", "options": {"color": "#d7cbb8"}},
            self.text_layer(),
        ]
        modules = self.shared
        with patch.object(finisher, "load_shared_modules", return_value=modules), \
             patch.object(modules["textures"], "texture", wraps=modules["textures"].texture) as texture, \
             patch.object(modules["typography"], "render_type", wraps=modules["typography"].render_type) as render_type, \
             patch.object(modules["finishing"], "finish_frame", wraps=modules["finishing"].finish_frame) as finish:
            report, out = self.render()
        self.assertGreaterEqual(texture.call_count, 1)
        self.assertEqual(render_type.call_count, 1)
        self.assertEqual(finish.call_count, 1)
        self.assertEqual(report["status"], "rendered_review_required")
        self.assertIsNone(report["quality_pass"])
        with Image.open(out / "final.png") as actual, Image.open(self.base) as original:
            self.assertEqual(actual.size, self.size)
            self.assertEqual(actual.mode, "RGB")
            self.assertNotEqual(actual.tobytes(), original.tobytes())
            self.assertIn("srgb", actual.info)
        for name in ("textures", "typography", "finishing"):
            record = report["companion"]["modules"][name]
            self.assertEqual(Path(record["path"]).resolve(), Path(modules[name].__file__).resolve())
            self.assertEqual(record["sha256"], sha(record["path"]))

    def test_identity_stack_preserves_opaque_source_pixels(self):
        report, out = self.render()
        with Image.open(self.base) as original, Image.open(out / "final.png") as actual:
            np.testing.assert_array_equal(np.asarray(actual), np.asarray(original))
        self.assertTrue(report["brand_grade"]["passed"])
        self.assertEqual(report["brand_grade"]["maximum_delta_e"], 0)

    def test_same_seed_is_deterministic_and_changed_seed_changes_pixels(self):
        self.config["finishing"] = quiet(grain={"strength": .035})
        first, a = self.render("same-a")
        second, b = self.render("same-b")
        self.config["seed"] += 1
        _, c = self.render("changed")
        self.assertEqual(sha(a / "final.png"), sha(b / "final.png"))
        with Image.open(a / "final.png") as one, Image.open(c / "final.png") as two:
            self.assertNotEqual(one.tobytes(), two.tobytes())
        self.assertEqual(first["outputs"]["final"]["sha256"], second["outputs"]["final"]["sha256"])

    def test_exact_font_is_used_and_no_missing_font_fallback_occurs(self):
        self.config["layers"] = [self.text_layer()]
        first, sans = self.render("sans")
        self.config["layers"][0]["font"] = "DejaVuSerif-Bold.ttf"
        second, serif = self.render("serif")
        with Image.open(sans / "final.png") as one, Image.open(serif / "final.png") as two:
            self.assertNotEqual(one.tobytes(), two.tobytes())
        self.assertEqual(first["inputs"]["fonts"][0]["sha256"], sha(self.root / "DejaVuSans.ttf"))
        self.assertEqual(second["inputs"]["fonts"][0]["sha256"], sha(self.root / "DejaVuSerif-Bold.ttf"))
        self.config["layers"][0]["font"] = "missing-exact-font.ttf"
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.render("missing-font")
        self.assertFalse((self.root / "missing-font" / "final.png").exists())

    def test_text_overflow_fails_instead_of_shrinking_or_clipping(self):
        self.config["layers"] = [self.text_layer(size=[20, 20], font_size=36,
                                                 text="THIS DOES NOT FIT")]
        with self.assertRaisesRegex(ValueError, "(?i)overflow|fit|padding"):
            self.render("overflow")
        self.assertFalse((self.root / "overflow" / "final.png").exists())

    def test_brand_grade_drift_rejects_publication(self):
        self.config["finishing"] = quiet(grade={"saturation": 0})
        with self.assertRaisesRegex(ValueError, "(?i)brand|delta|grade"):
            self.render("bad-grade")
        self.assertFalse((self.root / "bad-grade" / "final.png").exists())

    def test_alpha_requires_an_explicit_opaque_matte_and_composites_once(self):
        transparent = self.root / "transparent.png"
        Image.new("RGBA", self.size, (240, 20, 10, 128)).save(transparent)
        with self.assertRaisesRegex(ValueError, "(?i)alpha|transparen|matte"):
            self.render("implicit-alpha", base=transparent)
        self.config["alpha"] = {"mode": "matte", "color": "#102030"}
        report, out = self.render("matted", base=transparent)
        with Image.open(transparent) as source, Image.open(out / "final.png") as actual:
            expected = Image.alpha_composite(Image.new("RGBA", self.size, "#102030"), source).convert("RGB")
            np.testing.assert_array_equal(np.asarray(actual), np.asarray(expected))
        self.assertEqual(report["canvas"]["size"], list(self.size))
        self.config["alpha"]["color"] = "#10203080"
        with self.assertRaisesRegex(ValueError, "(?i)opaque|alpha|matte"):
            self.render("translucent-matte", base=transparent)

    def test_source_dimensions_are_not_silently_resized(self):
        self.config["size"] = [384, 256]
        with self.assertRaisesRegex(ValueError, "(?i)size|dimension|resize"):
            self.render("resized")
        self.assertFalse((self.root / "resized" / "final.png").exists())

    def test_lab_icc_conversion_preserves_color_and_does_not_treat_a_as_alpha(self):
        try:
            from PIL import ImageCms
        except ImportError:
            self.skipTest("Pillow ImageCms is unavailable; ICC conversion cannot be verified")
        srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
        lab_profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("LAB"))
        with Image.open(self.base) as source:
            lab = ImageCms.profileToProfile(source, srgb, lab_profile, outputMode="LAB")
        expected = ImageCms.profileToProfile(lab, lab_profile, srgb, outputMode="RGB")
        source = self.root / "tagged-lab.tif"
        profile_bytes = lab_profile.tobytes()
        lab.save(source, icc_profile=profile_bytes)
        report, out = self.render("lab-to-srgb", base=source)
        with Image.open(out / "final.png") as actual:
            np.testing.assert_array_equal(np.asarray(actual), np.asarray(expected))
        self.assertEqual(report["canvas"]["original_mode"], "LAB")
        self.assertEqual(report["canvas"]["alpha_extrema"], [255, 255])
        self.assertEqual(report["canvas"]["source_icc_sha256"], hashlib.sha256(profile_bytes).hexdigest())
        self.assertIn("ICC converted", report["canvas"]["color_handling"])

    def test_unrelated_manifest_does_not_claim_rights_for_actual_base_and_font(self):
        other = self.root / "unrelated.png"
        Image.new("RGB", (12, 8), "orange").save(other)
        manifest = {"schema": "mental-world-assets/1", "project_use": "commercial",
                    "assets": [self.asset_record(other, "unrelated")]}
        path = self.write_config(manifest, "assets.json")
        self.config["asset_manifest"] = path.name
        self.config["layers"] = [self.text_layer()]
        report, _ = self.render("unrelated-permissions")
        self.assertEqual(report["source_rights"]["status"], "unverified_or_incomplete")
        self.assertEqual({item["role"] for item in report["source_rights"]["inputs"]}, {"base_image", "font"})
        self.assertTrue(all(item["status"] == "unverified" for item in report["source_rights"]["inputs"]))
        self.assertTrue(any("rights remain unverified" in warning for warning in report["warnings"]))
        manifest["assets"].extend([self.asset_record(self.base, "base"), self.font_asset()])
        self.write_config(manifest, "assets.json")
        covered, _ = self.render("matching-permissions")
        self.assertEqual(covered["source_rights"]["status"], "documented_permissions_checked")
        self.assertTrue(all(item["manifest_record"]["sha256"] == item["sha256"]
                            for item in covered["source_rights"]["inputs"]))

    def test_companion_selection_is_explicit_then_environment_then_repository(self):
        with patch.dict(os.environ, {"MOTION_SKILL_DIR": str(self.alternate)}):
            self.assertEqual(finisher.resolve_motion_skill(MOTION), MOTION.resolve())
            self.assertEqual(finisher.resolve_motion_skill(), self.alternate.resolve())
            report, _ = self.render("env-selected", motion_skill=None)
            self.assertEqual(Path(report["companion"]["path"]).resolve(), self.alternate.resolve())
            with self.assertRaises((ValueError, FileNotFoundError)):
                finisher.resolve_motion_skill(self.root / "missing-explicit")
        with patch.dict(os.environ, {}):
            os.environ.pop("MOTION_SKILL_DIR", None)
            self.assertEqual(finisher.resolve_motion_skill(), MOTION.resolve())
        with patch.dict(os.environ, {"MOTION_SKILL_DIR": str(self.root / "missing-env")}):
            with self.assertRaises((ValueError, FileNotFoundError)):
                finisher.resolve_motion_skill()

    def test_all_declared_source_and_output_hashes_match_actual_files(self):
        self.config["layers"] = [self.text_layer()]
        report, out = self.render()
        self.assertEqual(report["inputs"]["base_image"]["sha256"], sha(self.base))
        self.assertEqual(report["inputs"]["config"]["sha256"], sha(self.config_path))
        for group in (report["inputs"]["fonts"], list(report["companion"]["modules"].values())):
            for record in group:
                self.assertEqual(record["sha256"], sha(record["path"]))
        for record in report["outputs"].values():
            self.assertEqual(record["sha256"], sha(out / record["path"]))
        saved = json.loads((out / "finishing.json").read_text())
        self.assertEqual(saved, report)
        self.assertEqual(json.loads((out / "editable-spec.json").read_text())["schema"], "mental-world-still/1")

    def test_changed_input_during_finishing_cannot_publish_a_success(self):
        self.config["layers"] = [self.text_layer()]
        self.write_config()
        original_finish = self.shared["finishing"].finish_frame
        sources = {"base": self.base, "config": self.config_path,
                   "font": self.root / "DejaVuSans.ttf"}
        for label, source in sources.items():
            original_bytes = source.read_bytes()

            def mutate_after_pixels(*args, **kwargs):
                image = original_finish(*args, **kwargs)
                source.write_bytes(source.read_bytes() + b"changed-after-read")
                return image

            try:
                with self.subTest(source=label), \
                     patch.object(finisher, "load_shared_modules", return_value=self.shared), \
                     patch.object(self.shared["finishing"], "finish_frame", side_effect=mutate_after_pixels):
                    with self.assertRaisesRegex(ValueError, "(?i)changed|mutat|hash"):
                        self.render("mutated-" + label)
                self.assertFalse((self.root / ("mutated-" + label) / "final.png").exists())
            finally:
                source.write_bytes(original_bytes)

    def test_changed_shared_module_during_finishing_cannot_publish(self):
        modules = finisher.load_shared_modules(self.alternate)
        source = Path(modules["typography"].__file__)
        original_bytes = source.read_bytes()
        original_finish = modules["finishing"].finish_frame

        def mutate_module(*args, **kwargs):
            image = original_finish(*args, **kwargs)
            source.write_bytes(original_bytes + b"\n# changed during rendering\n")
            return image

        try:
            with patch.object(finisher, "load_shared_modules", return_value=modules), \
                 patch.object(modules["finishing"], "finish_frame", side_effect=mutate_module):
                with self.assertRaisesRegex(ValueError, "(?i)changed|mutat|hash"):
                    self.render("changed-module", motion_skill=self.alternate)
            self.assertFalse((self.root / "changed-module" / "final.png").exists())
        finally:
            source.write_bytes(original_bytes)

    def test_existing_output_and_input_aliases_are_never_overwritten(self):
        report, out = self.render()
        before = {path.relative_to(out): sha(path) for path in out.rglob("*") if path.is_file()}
        with self.assertRaises((ValueError, FileExistsError)):
            finisher.finish_still(self.base, self.config_path, out, motion_skill=MOTION)
        self.assertEqual(before, {path.relative_to(out): sha(path) for path in out.rglob("*") if path.is_file()})
        image_hash = sha(self.base)
        with self.assertRaises((ValueError, FileExistsError)):
            finisher.finish_still(self.base, self.config_path, self.base, motion_skill=MOTION)
        self.assertEqual(image_hash, sha(self.base))
        alias = self.root / "output-alias"
        try:
            alias.symlink_to(out, target_is_directory=True)
        except (OSError, NotImplementedError):
            return  # Native platform cannot create directory symlinks.
        with self.assertRaises((ValueError, FileExistsError)):
            finisher.finish_still(self.base, self.config_path, alias, motion_skill=MOTION)
        self.assertEqual(report["outputs"]["final"]["sha256"], sha(out / "final.png"))

    def thumbnail_config(self):
        image = Image.new("RGB", (1280, 720), "#172436")
        ImageDraw.Draw(image).ellipse((850, 180, 1170, 500), fill="#f3cf79")
        image.save(self.base)
        config = deepcopy(self.config)
        config["size"] = [1280, 720]
        config["layers"] = [self.text_layer(position=[60, 200], size=[700, 220],
                                             text="CLEAR WORK", font_size=84)]
        config["thumbnail"] = {
            "inventory_complete": True,
            "heroes": [{"id": "disc", "kind": "object", "description": "One golden disc on the right."}],
            "base_visible_text": [],
        }
        return config

    def test_thumbnail_has_native_geometry_and_contained_mobile_preview(self):
        report, out = self.render("thumbnail", self.thumbnail_config())
        recipe = report["thumbnail"]
        self.assertEqual(recipe["visible_word_count"], 2)
        self.assertEqual(recipe["preview"]["content_box"], [0, 0, 167, 94])
        self.assertEqual(recipe["readability"], "review_required")
        self.assertIsNone(report["quality_pass"])
        with Image.open(out / "final.png") as final, Image.open(out / "preview-168x94.png") as preview:
            self.assertEqual(final.size, (1280, 720))
            self.assertEqual(preview.size, (168, 94))
            contained = ImageOps.contain(final, (168, 94), method=Image.Resampling.LANCZOS)
            self.assertEqual(contained.size, (167, 94))
            np.testing.assert_array_equal(np.asarray(preview.crop((0, 0, 167, 94))), np.asarray(contained))

    def test_thumbnail_rejects_missing_or_multiple_heroes_and_extra_words(self):
        config = self.thumbnail_config()
        cases = []
        too_many = deepcopy(config)
        too_many["layers"][0]["text"] = "ONE TWO THREE FOUR FIVE"
        too_many["layers"][0]["font_size"] = 30
        cases.append(too_many)
        base_words = deepcopy(config)
        base_words["thumbnail"]["base_visible_text"] = ["THREE MORE WORDS"]
        cases.append(base_words)
        several = deepcopy(config)
        several["thumbnail"]["heroes"].append({"id": "other", "kind": "object", "description": "A second hero."})
        cases.append(several)
        no_hero = deepcopy(config)
        no_hero["thumbnail"]["heroes"] = []
        cases.append(no_hero)
        unknown_inventory = deepcopy(config)
        unknown_inventory["thumbnail"]["inventory_complete"] = False
        cases.append(unknown_inventory)
        for index, case in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(ValueError):
                self.render(f"invalid-thumbnail-{index}", case)
            self.assertFalse((self.root / f"invalid-thumbnail-{index}" / "final.png").exists())

    def test_thumbnail_recipe_rejects_other_matching_source_dimensions(self):
        config = self.thumbnail_config()
        with Image.open(self.base) as source:
            source.resize((640, 360)).save(self.root / "smaller.png")
        config["size"] = [640, 360]
        config["layers"][0].update(position=[20, 70], size=[300, 120], font_size=36)
        with self.assertRaisesRegex(ValueError, "(?i)1280|720|thumbnail"):
            self.render("wrong-thumbnail-size", config, base=self.root / "smaller.png")
        self.assertFalse((self.root / "wrong-thumbnail-size" / "final.png").exists())

    def test_person_hero_cannot_bypass_default_mode_or_documentary_evidence(self):
        config = self.thumbnail_config()
        config["thumbnail"]["heroes"] = [{"id": "person", "kind": "person", "description": "A declared person hero."}]
        with self.assertRaises(ValueError):
            self.render("person-default", config)
        config["style_mode"] = "documentary"
        with self.assertRaises(ValueError):
            self.render("person-without-evidence", config)

    def test_documentary_person_declarations_use_real_style_validator_and_label_inventory(self):
        # The disc pixels are intentionally not authenticated person imagery.
        # This fixture proves declared evidence binding, not visual recognition.
        config = self.thumbnail_config()
        config["layers"][0].update(text="Illustrative reconstruction", font_size=36)
        context = self.root / "context.txt"
        context.write_text("Synthetic identity/action declarations used only to test file bindings. "
                           "This is not evidence about an actual person or event.\n", encoding="utf-8")
        manifest = {"schema": "mental-world-assets/1", "project_use": "commercial",
                    "assets": [self.asset_record(self.base, "illustration"), self.font_asset()]}
        self.write_config(manifest, "assets.json")
        brief = {
            "schema": "mental-world-style-brief/1", "style_mode": "documentary",
            "inventory_complete": True,
            "documentary_opt_in": "The diagnostic explicitly selects documentary mode to test declaration bindings.",
            "subjects": [{"id": "person", "kind": "person", "identity": "real",
                          "description": "Synthetic person declaration fixture; no actual identity is established."}],
            "used_images": [{
                "id": "portrait", "asset_id": "illustration", "subject_ids": ["person"],
                "contains_real_people": True, "origin": "authored_illustration",
                "depiction": "nonphotographic", "treatment": "illustrative_reconstruction",
                "label": "Illustrative reconstruction", "rights_confirmed": True,
                "identity_confirmed": True, "actions_confirmed": True,
                "context": {"statement": "Fixture-only identity/action assertion; no historical claim is made.",
                            "source_asset_id": "illustration", "subject_ids": ["person"],
                            "evidence_path": context.name, "evidence_sha256": sha(context)},
            }],
        }
        self.write_config(brief, "style.json")
        config.update(style_mode="documentary", style_brief="style.json", asset_manifest="assets.json")
        config["thumbnail"]["heroes"] = [{
            "id": "declared-person", "kind": "person",
            "description": "A synthetic declaration fixture, not identity-authenticated imagery.",
            "subject_id": "person", "image_id": "portrait",
        }]
        validator = self.shared["style_mode"]
        with patch.object(finisher, "load_shared_modules", return_value=self.shared), \
             patch.object(validator, "validate_style_mode", wraps=validator.validate_style_mode) as validate:
            report, out = self.render("declared-documentary", config)
        self.assertEqual(validate.call_count, 1)
        self.assertEqual(report["style_validation"]["status"], "declarations_valid_review_required")
        self.assertEqual(report["style_validation"]["actual_visual_review"], "not_performed")
        self.assertEqual(report["style_validation"]["used_images"][0]["context"]["evidence_sha256"], sha(context))
        self.assertEqual(report["thumbnail"]["visible_word_count"], 2)
        self.assertEqual(report["thumbnail"]["readability"], "review_required")
        self.assertTrue((out / "final.png").is_file())
        config["layers"][0]["text"] = "Unlabeled portrait"
        with self.assertRaisesRegex(ValueError, "(?i)reconstruction label"):
            self.render("missing-reconstruction-label", config)

    def test_isolated_flyer_install_reports_missing_companion_without_acquisition(self):
        isolated = self.root / "isolated-flyer" / "scripts"
        isolated.mkdir(parents=True)
        shutil.copy2(SCRIPT, isolated / SCRIPT.name)
        self.write_config()
        env = dict(os.environ)
        env.pop("MOTION_SKILL_DIR", None)
        result = subprocess.run(
            [sys.executable, "-I", str(isolated / SCRIPT.name), "--image", str(self.base),
             "--config", str(self.config_path), "--out", str(self.root / "unavailable")],
            cwd=self.root, env=env, capture_output=True, text=True, timeout=20,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, "(?i)companion|motion.skill|motion skill")
        self.assertFalse((self.root / "unavailable").exists())


if __name__ == "__main__":
    unittest.main()
