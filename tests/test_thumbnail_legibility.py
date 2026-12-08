"""Actual thumbnail pixels must support the saved evidence and small-size checks.

These fixtures do not use the packaging builder: they exercise the checker at
the exported-file boundary, including changed artwork with refreshed hashes.
Passing objective checks never records a human visual approval.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
FLYER_SCRIPTS = ROOT / "skills/design-mental-world-flyers/scripts"
MOTION_SCRIPTS = ROOT / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(FLYER_SCRIPTS))
sys.path.insert(0, str(MOTION_SCRIPTS))
from build_look_profile import build_profile
from look_profile import load_profile
from compositor.typography import render_type
from check_thumbnail import check_thumbnail


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ThumbnailLegibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="thumbnail-evidence-")
        cls.root = Path(cls.temporary.name)
        cls.profile_path = cls.root / "profile/look_profile.json"
        build_profile(kit={"name": "Original check fixture", "fictional": True}, output=cls.profile_path)
        cls.profile = load_profile(cls.profile_path)
        cls.other_profile = cls.root / "other/look_profile.json"
        build_profile(kit={"name": "Different expected film identity", "fictional": True,
                           "thumbnail": {"max_words": 2}}, output=cls.other_profile)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.directory = self.root / self.id().split(".")[-1]
        self.directory.mkdir()

    def write_manifest(self, manifest):
        path = self.directory / "thumbnail.json"
        path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return path

    def preview(self, master):
        role = self.profile["thumbnail"]["background_role"]
        result = Image.new("RGB", (168, 94), self.profile["palette"][role])
        # Explicit recorded dimensions, independent of the checker's own helper.
        result.paste(master.resize((167, 94), Image.Resampling.LANCZOS), (0, 0))
        result.save(self.directory / "preview.png")

    def fixture(self, *, font_size=144, headline="HIDDEN COST", text="HIDDEN\nCOST",
                size=(700, 430), position=(64, 120), padding=16):
        profile = self.profile
        palette = profile["palette"]
        role = profile["thumbnail"]["background_role"]
        master = Image.new("RGBA", (1280, 720), palette[role])
        hero = Image.new("RGBA", (260, 350))
        art = ImageDraw.Draw(hero)
        art.polygon([(12, 80), (210, 12), (249, 99), (240, 310), (44, 337)], fill=palette["paper"])
        art.line([(36, 88), (220, 32), (232, 291)], fill=palette["primary_accent"], width=16)
        hero_path = self.directory / "hero.png"
        hero.save(hero_path)
        master.alpha_composite(hero, (910, 210))
        font = Path(profile["_runtime"]["fonts"]["display"])
        spec = {"text": text, "size": list(size), "font": os.path.relpath(font, self.directory),
                "font_size": font_size, "color": palette[profile["thumbnail"]["text_role"]],
                "tracking": profile["component_skin"]["tracking"],
                "line_spacing": profile["component_skin"]["line_spacing"],
                "padding": padding, "align": "left", "vertical_align": "middle", "wrap": False}
        typed = render_type(spec, frame=0, fps=24, asset_root=self.directory)
        mask = Image.new("L", master.size)
        mask.paste(typed.getchannel("A"), position)
        mask_path = self.directory / "glyphs.png"
        mask.save(mask_path)
        master.alpha_composite(typed, position)
        master = master.convert("RGB")
        image_path = self.directory / "thumbnail.png"
        master.save(image_path)
        self.preview(master)
        manifest = {
            "schema": "documentary-thumbnail/1", "headline": headline, "visible_text": [headline],
            "profile": {"path": os.path.relpath(self.profile_path, self.directory), "sha256": sha(self.profile_path)},
            "image": {"path": "thumbnail.png", "sha256": sha(image_path), "size": [1280, 720]},
            "preview": {"path": "preview.png", "sha256": sha(self.directory / "preview.png"), "size": [168, 94],
                        "method": "contain_lanczos", "content_box": [0, 0, 167, 94]},
            "heroes": [{"id": "one-paper-object", "kind": "object", "path": "hero.png", "sha256": sha(hero_path),
                        "rights": {"status": "owned", "owned_declaration": "Original procedural test geometry"}}],
            "text_regions": [{"id": "headline", "text": text, "position": list(position), "font_role": "display",
                              "font_sha256": profile["fonts"]["display"]["sha256"], "spec": spec,
                              "mask": {"path": "glyphs.png", "sha256": sha(mask_path)}}]}
        self.write_manifest(manifest)
        return manifest

    def report(self, manifest, **kwargs):
        return check_thumbnail(self.write_manifest(manifest), self.directory / "thumbnail.png",
                               self.directory / "preview.png", **kwargs)

    def assert_invalid(self, report, phrase):
        self.assertEqual(report["status"], "invalid", report)
        self.assertTrue(any(phrase in error for error in report["errors"]), report["errors"])
        self.assertTrue(report["manual_review_required"])

    def test_real_files_pass_objective_checks_without_claiming_human_legibility(self):
        result = self.report(self.fixture(), profile_path=self.profile_path)
        self.assertEqual(result["status"], "valid", result["errors"])
        self.assertTrue(result["checks"]["images"]["preview_pixels_reproduced"])
        self.assertEqual(result["checks"]["copy"]["declared_word_count"], 2)
        region = result["checks"]["typography"]["regions"][0]
        self.assertGreater(region["minimum_preview_glyph_height"], 9)
        self.assertEqual([row["text"] for row in region["words"]], ["HIDDEN", "COST"])
        self.assertTrue(all(row["native_contrast"]["ratio"] >= 4.5 and row["preview_contrast"]["ratio"] >= 3 for row in region["words"]))
        self.assertEqual(result["manual_review"]["status"], "not_performed")
        self.assertIn("no optical text recognition", result["scope"])

    def test_changed_image_bytes_fail_even_when_geometry_is_unchanged(self):
        manifest = self.fixture()
        path = self.directory / "thumbnail.png"
        with Image.open(path) as opened:
            image = opened.copy()
        image.putpixel((1270, 700), (1, 2, 3))
        image.save(path)
        self.assert_invalid(self.report(manifest), "Thumbnail image bytes differ")

    def test_erased_actual_type_fails_contrast_even_with_fresh_image_and_preview_hashes(self):
        manifest = self.fixture()
        path = self.directory / "thumbnail.png"
        with Image.open(path) as opened:
            image = opened.copy()
        ImageDraw.Draw(image).rectangle((0, 0, 850, 719), fill=self.profile["palette"][self.profile["thumbnail"]["background_role"]])
        image.save(path)
        self.preview(image)
        manifest["image"]["sha256"] = sha(path)
        manifest["preview"]["sha256"] = sha(self.directory / "preview.png")
        self.assert_invalid(self.report(manifest), "local text contrast")

    def test_stale_preview_is_detected_after_a_master_edit_and_refreshed_master_hash(self):
        manifest = self.fixture()
        path = self.directory / "thumbnail.png"
        with Image.open(path) as opened:
            image = opened.copy()
        ImageDraw.Draw(image).rectangle((1100, 40, 1250, 180), fill=self.profile["palette"]["primary_accent"])
        image.save(path)
        manifest["image"]["sha256"] = sha(path)
        self.assert_invalid(self.report(manifest), "not the exact proportional reduction")

    def test_claimed_large_type_cannot_relabel_a_small_actual_glyph_mask(self):
        manifest = self.fixture(font_size=36)
        manifest["text_regions"][0]["spec"]["font_size"] = 144
        manifest["text_regions"][0]["claimed_preview_glyph_height"] = 24
        self.assert_invalid(self.report(manifest), "Glyph mask does not match")

    def test_accurately_recorded_tiny_text_still_fails_the_small_size_floor(self):
        manifest = self.fixture(font_size=36)
        self.assert_invalid(self.report(manifest), "smaller than 9px")

    def test_five_actually_rendered_words_are_rejected(self):
        manifest = self.fixture(font_size=104, headline="ONE TWO THREE FOUR FIVE", text="ONE TWO THREE\nFOUR FIVE", size=(1100, 430))
        self.assert_invalid(self.report(manifest), "2–4 visible words")

    def test_expected_film_profile_cannot_be_silently_replaced(self):
        manifest = self.fixture()
        self.assert_invalid(self.report(manifest, profile_path=self.other_profile), "Look profile bytes differ")

    def test_stricter_profile_word_budget_is_preserved(self):
        manifest = self.fixture(font_size=120, headline="HIDDEN REAL COST", text="HIDDEN\nREAL COST")
        manifest["profile"] = {"path": os.path.relpath(self.other_profile, self.directory), "sha256": sha(self.other_profile)}
        self.assert_invalid(self.report(manifest), "look profile max_words")

    def test_changed_font_file_is_not_accepted_as_the_profile_display_face(self):
        manifest = self.fixture()
        manifest["text_regions"][0]["spec"]["font"] = os.path.relpath(self.profile["_runtime"]["fonts"]["text"], self.directory)
        self.assert_invalid(self.report(manifest), "Declared text font bytes differ")

    def test_edge_crowding_uses_actual_reduced_glyph_bounds(self):
        manifest = self.fixture(position=(0, 0), padding=0)
        self.assert_invalid(self.report(manifest), "clear space")

    def test_missing_region_and_duplicate_json_fail_closed(self):
        manifest = self.fixture()
        malformed = deepcopy(manifest)
        malformed["text_regions"] = [None]
        self.assert_invalid(self.report(malformed), "exact text regions")
        path = self.write_manifest(manifest)
        path.write_text('{"schema":"documentary-thumbnail/1","schema":"duplicate"}')
        self.assert_invalid(check_thumbnail(path), "Duplicate JSON field")

    def test_cli_resolves_explicit_inputs_from_working_directory_and_writes_actual_report(self):
        manifest = self.fixture()
        relative = self.directory.relative_to(self.root)
        output = self.directory / "report.json"
        command = [sys.executable, "-B", str(FLYER_SCRIPTS / "check_thumbnail.py"),
                   "--manifest", str(relative / "thumbnail.json"), "--image", str(relative / "thumbnail.png"),
                   "--preview", str(relative / "preview.png"), "--output", str(relative / "report.json")]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        saved = json.loads(output.read_text())
        self.assertEqual(saved["status"], "valid")
        self.assertTrue(saved["manual_review_required"])
        before = sha(self.directory / "glyphs.png")
        refused = subprocess.run(command[:-1] + [str(relative / "glyphs.png")], cwd=self.root,
                                 capture_output=True, text=True, timeout=30)
        self.assertNotEqual(refused.returncode, 0)
        self.assertEqual(sha(self.directory / "glyphs.png"), before)


if __name__ == "__main__":
    unittest.main()
