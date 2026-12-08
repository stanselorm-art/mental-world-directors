"""Documented rights, local path confinement and content-binding tests."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from asset_manifest import load_manifest, require_asset, file_sha256, confined_file


class AssetManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "assets"
        (self.root / "photos").mkdir(parents=True)
        (self.root / "licenses").mkdir()
        self.image = self.root / "photos" / "authored.png"
        Image.new("RGBA", (20, 12), (210, 160, 90, 255)).save(self.image)
        self.evidence = self.root / "licenses" / "permission.txt"
        self.evidence.write_text("Test fixture permission declaration: this authored image may be adapted and used commercially.\n")
        self.record = {
            "id": "authored", "path": "photos/authored.png", "kind": "photo", "sha256": file_sha256(self.image),
            "source": {"kind": "procedural", "creator": "Test fixture author", "locator": "Locally authored Pillow fixture"},
            "rights": {"status": "owned", "license": "Original work", "allows_derivatives": True, "allows_commercial": True,
                       "attribution": "", "owned_declaration": "I created this fixture and authorize its project use."},
        }
        self.data = {"schema": "mental-world-assets/1", "project_use": "commercial", "assets": [self.record]}
        self.manifest = self.root / "manifest.json"
        self.write()

    def tearDown(self):
        self.temp.cleanup()

    def write(self):
        self.manifest.write_text(json.dumps(self.data), encoding="utf-8")

    def licensed(self, status="licensed"):
        rights = self.record["rights"]
        rights.pop("owned_declaration", None)
        rights.update(status=status, license="Documented fixture permission", evidence_path="licenses/permission.txt", evidence_sha256=file_sha256(self.evidence), attribution="Fixture author")
        self.write()

    def test_owned_asset_contract_and_copied_record(self):
        loaded = load_manifest(self.manifest)
        record, path = require_asset(loaded, "authored", "photo")
        self.assertEqual(set(loaded), {"data", "path", "root", "sha256", "assets"})
        self.assertEqual(path, self.image)
        self.assertEqual(loaded["sha256"], file_sha256(self.manifest))
        record["rights"]["license"] = "mutated copy"
        self.assertEqual(require_asset(loaded, "authored")[0]["rights"]["license"], "Original work")

    def test_licensed_and_public_domain_require_local_evidence(self):
        for status in ("licensed", "public_domain"):
            with self.subTest(status=status):
                self.licensed(status)
                self.assertEqual(require_asset(load_manifest(self.manifest), "authored")[0]["rights"]["status"], status)
        self.record["rights"].pop("evidence_sha256")
        self.write()
        with self.assertRaises(ValueError):
            load_manifest(self.manifest)

    def test_unknown_missing_and_incompatible_permissions_fail(self):
        original = deepcopy(self.record)
        changes = [lambda r: r.pop("rights"), lambda r: r["rights"].update(status="unknown"),
                   lambda r: r["rights"].update(allows_derivatives=False), lambda r: r["rights"].update(allows_commercial=False),
                   lambda r: r["rights"].update(allows_derivatives=1), lambda r: r["rights"].update(license=""),
                   lambda r: r["rights"].pop("owned_declaration"), lambda r: r["rights"].pop("attribution"),
                   lambda r: r["source"].update(creator="")]
        for change in changes:
            self.data["assets"] = [deepcopy(original)]
            change(self.data["assets"][0]); self.write()
            with self.subTest(record=self.data["assets"][0]), self.assertRaises(ValueError):
                load_manifest(self.manifest)

    def test_noncommercial_permission_stays_distinct(self):
        self.data["project_use"] = "noncommercial"
        self.record["rights"]["allows_commercial"] = False
        self.write()
        self.assertEqual(load_manifest(self.manifest)["data"]["project_use"], "noncommercial")

    def test_stale_asset_and_proof_hashes_fail_at_use_time(self):
        self.licensed()
        loaded = load_manifest(self.manifest)
        self.evidence.write_text("Changed evidence")
        with self.assertRaisesRegex(ValueError, "hash changed"):
            require_asset(loaded, "authored")
        self.record["rights"]["evidence_sha256"] = file_sha256(self.evidence); self.write()
        loaded = load_manifest(self.manifest)
        Image.new("RGB", (20, 12), "red").save(self.image)
        with self.assertRaisesRegex(ValueError, "hash changed"):
            require_asset(loaded, "authored")
        with self.assertRaises(ValueError):
            load_manifest(self.manifest)

    def test_manifest_changes_and_memory_tampering_cannot_change_permission(self):
        loaded = load_manifest(self.manifest)
        loaded["assets"]["authored"]["rights"]["license"] = "not the file declaration"
        self.assertEqual(require_asset(loaded, "authored")[0]["rights"]["license"], "Original work")
        self.data["project_use"] = "noncommercial"; self.write()
        with self.assertRaisesRegex(ValueError, "manifest changed"):
            require_asset(loaded, "authored")

    def test_path_escape_forms_fail_on_any_host(self):
        for path in ("../outside.png", "photos/../photos/authored.png", "/tmp/image.png", "C:\\photos\\image.png",
                     "C:photos\\image.png", "\\\\server\\share\\image.png", "https://example.test/a.png", "file:///tmp/a.png", "photos/file.png:hidden", "~/a.png", " photos/authored.png"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                confined_file(self.root, path)
        self.assertEqual(confined_file(self.root, "photos\\authored.png"), self.image)

    def test_symlink_escape_fails_and_internal_link_is_confined(self):
        outside = Path(self.temp.name) / "outside.png"
        outside.write_bytes(self.image.read_bytes())
        escape = self.root / "photos" / "escape.png"
        escape.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "outside"):
            confined_file(self.root, "photos/escape.png")
        inside = self.root / "photos" / "inside.png"
        inside.symlink_to(self.image)
        self.assertEqual(confined_file(self.root, "photos/inside.png"), self.image)

    def test_evidence_path_escape_also_fails(self):
        self.licensed()
        outside = Path(self.temp.name) / "outside-license.txt"
        outside.write_bytes(self.evidence.read_bytes())
        self.record["rights"]["evidence_path"] = "../outside-license.txt"; self.write()
        with self.assertRaises(ValueError):
            load_manifest(self.manifest)

    def test_duplicate_id_unknown_kind_and_empty_document_fail(self):
        original = deepcopy(self.data)
        values = [dict(original, assets=original["assets"]*2), dict(original, assets=[]), dict(original, schema="unknown"),
                  dict(original, project_use="unspecified"), {"schema": "mental-world-assets/1"}]
        for data in values:
            self.data = data; self.write()
            with self.assertRaises(ValueError):
                load_manifest(self.manifest)
        self.data = original; self.data["assets"][0]["kind"] = "url"; self.write()
        with self.assertRaises(ValueError):
            load_manifest(self.manifest)

    def test_selecting_wrong_id_or_kind_fails(self):
        loaded = load_manifest(self.manifest)
        for asset_id, kind in (("absent", None), ("authored", "voice"), ("authored", "remote")):
            with self.assertRaises(ValueError):
                require_asset(loaded, asset_id, kind)

    def test_malformed_field_types_and_nonfinite_metadata_fail(self):
        original = deepcopy(self.data)
        for change in (lambda d: d.update(project_use=[]), lambda d: d["assets"][0].update(kind=[]),
                       lambda d: d["assets"][0]["rights"].update(status=[]),
                       lambda d: d["assets"][0].update(extra=float("nan"))):
            self.data = deepcopy(original); change(self.data); self.write()
            with self.assertRaises(ValueError):
                load_manifest(self.manifest)

    def test_symlink_loop_is_a_declared_validation_error(self):
        loop = self.root / "photos" / "loop.png"
        loop.symlink_to(loop)
        with self.assertRaises(ValueError):
            confined_file(self.root, "photos/loop.png")

    def test_extra_provenance_and_sfx_category_are_preserved(self):
        self.record.update(category="paper_rustle", freshness={"status": "original", "generation_run": "fixture-17"})
        self.write()
        selected, _ = require_asset(load_manifest(self.manifest), "authored")
        self.assertEqual(selected["category"], "paper_rustle")
        self.assertEqual(selected["freshness"]["generation_run"], "fixture-17")

    def test_cli_writes_verified_report_and_preserves_sources(self):
        report = self.root / "check.json"
        command = [sys.executable, str(SCRIPTS / "asset_manifest.py"), str(self.manifest), "--asset", "authored", "--kind", "photo", "--output", str(report)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        parsed = json.loads(result.stdout)
        self.assertEqual(parsed, json.loads(report.read_text()))
        self.assertEqual(parsed["validated_assets"], 1)
        self.assertIn("does not prove legal ownership", parsed["notice"])
        original = self.image.read_bytes()
        command[-1] = str(self.image)
        failure = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(failure.returncode, 2)
        self.assertEqual(self.image.read_bytes(), original)
        self.assertEqual(json.loads(failure.stderr)["status"], "error")


if __name__ == "__main__":
    unittest.main()
