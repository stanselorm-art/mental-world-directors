"""Style declarations and evidence bindings, not image/identity authentication.

Tiny locally drawn fixtures stand in for raster inputs. Their successful
validation deliberately does not claim the pixels depict a real person.
"""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate_style_mode as style
from asset_manifest import file_sha256


class StyleModeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="style mode tests-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "images").mkdir()
        (self.root / "evidence").mkdir()
        self.photo = self.root / "images" / "source.png"
        self.cutout = self.root / "images" / "cutout.png"
        self.artwork = self.root / "images" / "illustration.png"
        for path, color in ((self.photo, "navy"), (self.cutout, "green"), (self.artwork, "orange")):
            Image.new("RGBA", (16, 12), color).save(path)
        self.proof = self.root / "evidence" / "context.txt"
        self.proof.write_text("Unit-test context declaration fixture. This is not evidence about an actual person or event.\n")
        self.license = self.root / "evidence" / "permission.txt"
        self.license.write_text("The fixture author permits this locally authored test artwork to be adapted and distributed.\n")
        self.assets = {"schema": "mental-world-assets/1", "project_use": "commercial", "assets": [
            self.asset("source", self.photo, "photo", "user_supplied"),
            self.asset("cutout", self.cutout, "cutout", "locally_prepared_cutout"),
            self.asset("illustration", self.artwork, "photo", "procedural_illustration"),
        ]}
        self.manifest = self.root / "manifest.json"
        self.save_manifest()
        self.mental = {"schema": style.SCHEMA, "inventory_complete": True,
                       "subjects": [{"id": "order", "kind": "object", "description": "An inanimate order ticket"}],
                       "used_images": []}
        self.documentary = {"schema": style.SCHEMA, "style_mode": "documentary", "inventory_complete": True,
            "documentary_opt_in": "Existing brief explicitly selects documentary mode for the supplied portrait.",
            "subjects": [{"id": "person", "kind": "person", "description": "Declared test person, not a claim about the fixture pixels", "identity": "real"}],
            "used_images": [{"id": "portrait-use", "asset_id": "source", "subject_ids": ["person"],
                "contains_real_people": True, "origin": "camera_original", "depiction": "photographic", "treatment": "source_image",
                "rights_confirmed": True, "identity_confirmed": True, "actions_confirmed": True,
                "context": {"statement": "The test declaration identifies the pictured person and supports the described standing pose; this is a test assertion, not an actual historical claim.",
                            "source_asset_id": "source", "subject_ids": ["person"], "evidence_path": "evidence/context.txt",
                            "evidence_sha256": file_sha256(self.proof)}}]}

    def asset(self, asset_id, path, kind, source_kind):
        return {"id": asset_id, "path": path.relative_to(self.root).as_posix(), "kind": kind,
                "sha256": file_sha256(path), "source": {"kind": source_kind, "creator": "Fixture author", "locator": "Local test fixture"},
                "rights": {"status": "owned", "license": "Fixture permission", "allows_derivatives": True,
                           "allows_commercial": True, "attribution": "", "owned_declaration": "I created this fixture and authorize its use."}}

    def save_manifest(self):
        self.manifest.write_text(json.dumps(self.assets), encoding="utf-8")

    def validate(self, brief):
        return style.validate_style_mode(brief, asset_manifest=self.manifest)

    def test_omitted_mode_preserves_inanimate_default_without_assets(self):
        original = deepcopy(self.mental)
        report = style.validate_style_mode(self.mental)
        self.assertEqual(report["style_mode"], "mental_world")
        self.assertEqual(report["mode_source"], "default")
        self.assertEqual(report["status"], "declarations_valid_review_required")
        self.assertEqual(report["actual_visual_review"], "not_performed")
        self.assertFalse(report["ordinary_broll_allowed"])
        self.assertFalse(report["other_rules_changed"])
        self.assertEqual(self.mental, original)

    def test_unknown_mode_and_incomplete_inventory_do_not_pass(self):
        for value in ("Documentary", "cinematic", "", None, True, []):
            data = deepcopy(self.mental); data["style_mode"] = value
            with self.subTest(mode=value), self.assertRaises(ValueError):
                style.validate_style_mode(data)
        for missing in ("schema", "subjects", "used_images", "inventory_complete"):
            data = deepcopy(self.mental); data.pop(missing)
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                style.validate_style_mode(data)
        for change in ({"subjects": []}, {"inventory_complete": False}, {"inventory_complete": 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                style.validate_style_mode({**self.mental, **change})

    def test_default_rejects_real_and_fictional_human_subjects(self):
        for identity in ("real", "fictional"):
            data = deepcopy(self.mental)
            data["subjects"] = [{"id": "human", "kind": "person", "description": "A human subject", "identity": identity}]
            with self.assertRaisesRegex(ValueError, "inanimate subjects only"):
                self.validate(data)

    def test_existing_documentary_opt_in_is_recorded_without_new_approval(self):
        report = self.validate(self.documentary)
        self.assertEqual(report["documentary_opt_in"], self.documentary["documentary_opt_in"])
        self.assertEqual(report["mode_source"], "explicit")
        for value in (None, "", False):
            data = deepcopy(self.documentary); data["documentary_opt_in"] = value
            with self.assertRaises(ValueError):
                self.validate(data)

    def test_real_photo_binds_assets_rights_and_context_without_authenticity_claim(self):
        report = self.validate(self.documentary)
        image = report["used_images"][0]
        self.assertEqual(image["sha256"], file_sha256(self.photo))
        self.assertEqual(image["context"]["evidence_sha256"], file_sha256(self.proof))
        self.assertEqual(image["raster"]["size"], [16, 12])
        self.assertEqual(image["source"]["kind"], "user_supplied")
        self.assertIn("No automatic visual recognition", report["notice"])
        self.assertEqual(report["actual_visual_review"], "not_performed")

    def test_legitimate_acquisition_kinds_are_not_replaced_by_origin_enum(self):
        for kind in ("user_supplied", "licensed_stock", "archive_scan", "original_camera_photograph"):
            self.assets["assets"][0]["source"]["kind"] = kind; self.save_manifest()
            self.assertEqual(self.validate(self.documentary)["used_images"][0]["source"]["kind"], kind)

    def test_each_real_person_image_requires_confirmed_rights_identity_actions(self):
        for field in ("rights_confirmed", "identity_confirmed", "actions_confirmed"):
            for value in (False, "yes", 1, None):
                data = deepcopy(self.documentary); data["used_images"][0][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.validate(data)
        data = deepcopy(self.documentary)
        second = deepcopy(data["used_images"][0]); second["id"] = "another-use"; second.pop("rights_confirmed")
        data["used_images"].append(second)
        with self.assertRaises(ValueError):
            self.validate(data)

    def test_unknown_rights_and_stale_source_or_context_hashes_fail(self):
        self.assets["assets"][0]["rights"]["status"] = "unknown"; self.save_manifest()
        with self.assertRaises(ValueError):
            self.validate(self.documentary)
        self.assets["assets"][0]["rights"]["status"] = "owned"; self.save_manifest()
        original = self.photo.read_bytes()
        Image.new("RGBA", (16, 12), "red").save(self.photo)
        with self.assertRaisesRegex(ValueError, "hash changed"):
            self.validate(self.documentary)
        self.photo.write_bytes(original)
        self.proof.write_text("Changed context proof")
        with self.assertRaisesRegex(ValueError, "context evidence hash changed"):
            self.validate(self.documentary)

    def test_context_cannot_escape_or_bind_another_person_or_source(self):
        changes = [{"source_asset_id": "illustration"}, {"subject_ids": []}, {"subject_ids": ["other"]},
                   {"evidence_path": "../outside.txt"}, {"evidence_path": "https://example.test/context"},
                   {"evidence_sha256": "0" * 64}]
        for change in changes:
            data = deepcopy(self.documentary); data["used_images"][0]["context"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.validate(data)
        data = deepcopy(self.documentary)
        data["used_images"][0]["context"].update(evidence_path="images/source.png", evidence_sha256=file_sha256(self.photo))
        with self.assertRaisesRegex(ValueError, "separate record"):
            self.validate(data)

    def test_cutout_requires_verified_original_photo_and_original_context(self):
        data = deepcopy(self.documentary)
        image = data["used_images"][0]
        image.update(asset_id="cutout", origin="photographic_cutout", original_asset_id="source")
        report = self.validate(data)
        self.assertEqual(report["used_images"][0]["original"]["sha256"], file_sha256(self.photo))
        image.pop("original_asset_id")
        with self.assertRaises(ValueError):
            self.validate(data)
        image["original_asset_id"] = "illustration"
        with self.assertRaisesRegex(ValueError, "contradicts"):
            self.validate(data)

    def test_generated_photographic_claims_cannot_be_rescued_by_a_label(self):
        for kind in ("procedural", "ai_generated", "synthetic_render", "deepfake", "authored_illustration"):
            self.assets["assets"][0]["source"]["kind"] = kind; self.save_manifest()
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "contradicts"):
                self.validate(self.documentary)
        data = deepcopy(self.documentary)
        data["used_images"][0].update(asset_id="illustration", origin="authored_illustration", treatment="illustrative_reconstruction", label="Illustrative reconstruction")
        data["used_images"][0]["context"]["source_asset_id"] = "illustration"
        with self.assertRaisesRegex(ValueError, "fabricated photographs"):
            self.validate(data)

    def illustration_brief(self):
        data = deepcopy(self.documentary)
        data["used_images"][0].update(asset_id="illustration", origin="authored_illustration", depiction="nonphotographic",
                                     treatment="illustrative_reconstruction", label="Illustrative reconstruction — drawn from the supplied account")
        data["used_images"][0]["context"]["source_asset_id"] = "illustration"
        return data

    def test_truthful_nonphotographic_real_person_illustration_is_allowed(self):
        report = self.validate(self.illustration_brief())
        image = report["used_images"][0]
        self.assertEqual(image["origin"], "authored_illustration")
        self.assertEqual(image["depiction"], "nonphotographic")
        self.assertIn("Illustrative reconstruction", image["label"])
        self.assertTrue(image["actions_confirmed"])

    def test_unlabeled_or_unsupported_real_person_reconstruction_is_rejected(self):
        for change in ({"label": "Archive"}, {"label": ""}, {"actions_confirmed": False},
                       {"identity_confirmed": False}, {"treatment": "source_image"}):
            data = self.illustration_brief(); data["used_images"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.validate(data)

    def test_missing_image_record_unknown_ids_and_false_inventory_cannot_pass(self):
        data = deepcopy(self.documentary); data["used_images"] = []
        with self.assertRaisesRegex(ValueError, "corresponding used image"):
            self.validate(data)
        for change in ({"contains_real_people": False}, {"subject_ids": []}, {"subject_ids": ["missing"]},
                       {"asset_id": "missing"}, {"contains_real_people": "yes"}):
            data = deepcopy(self.documentary); data["used_images"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.validate(data)
        data = deepcopy(self.documentary); data["used_images"][0]["identity_altered"] = True
        with self.assertRaisesRegex(ValueError, "unknown fields"):
            self.validate(data)

    def test_asset_must_be_a_real_readable_still_raster_for_people(self):
        self.photo.write_text("not an image")
        self.assets["assets"][0]["sha256"] = file_sha256(self.photo); self.save_manifest()
        with self.assertRaisesRegex(ValueError, "readable still raster"):
            self.validate(self.documentary)

    def test_context_changes_during_validation_are_rechecked(self):
        real_context = style._context
        def change_after_check(*args, **kwargs):
            result = real_context(*args, **kwargs)
            self.proof.write_text("Changed after first context check")
            return result
        with mock.patch.object(style, "_context", side_effect=change_after_check):
            with self.assertRaisesRegex(ValueError, "Context evidence changed during"):
                self.validate(self.documentary)

    def test_real_cli_and_output_sources_are_preserved(self):
        brief = self.root / "brief.json"
        brief.write_text(json.dumps(self.documentary), encoding="utf-8")
        output = self.root / "report.json"
        command = [sys.executable, str(ROOT / "scripts" / "validate_style_mode.py"), str(brief),
                   "--assets", str(self.manifest), "--output", str(output)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), json.loads(output.read_text()))
        for target in (brief, self.manifest, self.photo, self.proof, output):
            before = target.read_bytes()
            result = subprocess.run([*command[:-1], str(target)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(target.read_bytes(), before)
        link = self.root / "report-link.json"; link.symlink_to(self.proof)
        result = subprocess.run([*command[:-1], str(link)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertTrue(link.is_symlink())


if __name__ == "__main__":
    unittest.main()
