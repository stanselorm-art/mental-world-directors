"""Opt-in local CC0 selection, evidence integrity and source priority."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import wave

import numpy as np

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import cc0_sfx
import sfx_kit

BUNDLE = REPO / "assets" / "sfx" / "cc0"
FFMPEG = shutil.which("ffmpeg")
CORE = {"kit/whoosh.ogg", "kit/impact.ogg", "kit/riser.ogg", "kit/click.ogg"}


class LibraryFixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="cc0-source-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.inventory = self.make_library("library")

    def make_library(self, name):
        destination = self.root / name
        destination.mkdir()
        data = json.loads((BUNDLE / "inventory.json").read_text(encoding="utf-8"))
        data["assets"] = [asset for asset in data["assets"] if asset["path"] in CORE]
        for asset in data["assets"]:
            target = destination / asset["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(BUNDLE / asset["path"], target)
        shutil.copyfile(BUNDLE / "LICENSES.md", destination / "LICENSES.md")
        data["file_count"] = len(data["assets"])
        data["total_bytes"] = sum(asset["size_bytes"] for asset in data["assets"])
        data["family_aliases"] = {"whoosh": ["whoosh"], "riser": ["riser"],
                                  "impact": ["impact"], "mechanical_click": ["click"]}
        data["upstream_default_kit"] = [path for path in data["upstream_default_kit"] if path in CORE]
        path = destination / "inventory.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def change_inventory(self, operation, path=None):
        path = self.inventory if path is None else path
        data = json.loads(path.read_text(encoding="utf-8"))
        operation(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def document(self, **event):
        return {"schema": sfx_kit.SCHEMA, "fps": "30", "total_frames": 60,
                "sample_rate": 48000, "seed": 4,
                "events": [{"id": "event", "category": "whoosh", "visual_id": "S01.camera",
                            "start_seconds": ".2", "gain_db": -24, **event}]}

    def user_asset(self):
        location = self.root / "user-assets"
        location.mkdir()
        path = location / "authored.wav"
        t = np.arange(9600) / 48000
        raw = np.rint(.15 * np.sin(2 * np.pi * 600 * t) * 32767).astype("<i2").tobytes()
        with wave.open(str(path), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(48000)
            output.writeframes(raw)
        record = {"id": "owned-whoosh", "kind": "sfx", "category": "whoosh", "path": path.name,
                  "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                  "source": {"kind": "original_test_fixture", "creator": "Local test author",
                             "locator": "This test's authored sine fixture"},
                  "rights": {"status": "owned", "license": "Original test fixture",
                             "allows_derivatives": True, "allows_commercial": True, "attribution": "",
                             "owned_declaration": "I authored this test signal and permit its derivative and commercial use."}}
        manifest = location / "manifest.json"
        manifest.write_text(json.dumps({"schema": "mental-world-assets/1", "project_use": "commercial",
                                       "assets": [record]}))
        return manifest


class InventoryValidationTests(LibraryFixture):
    def test_explicit_aliases_choose_original_kit_and_unmapped_paper_returns_none(self):
        loaded = cc0_sfx.load_inventory(self.inventory)
        for family, expected in (("whoosh", "kit/whoosh.ogg"), ("impact", "kit/impact.ogg"),
                                 ("riser", "kit/riser.ogg"), ("mechanical_click", "kit/click.ogg")):
            with self.subTest(family=family):
                record, path = cc0_sfx.select_asset(loaded, family)
                self.assertEqual(record["path"], expected)
                self.assertEqual(path, self.inventory.parent / expected)
        self.assertIsNone(cc0_sfx.select_asset(loaded, "paper_rustle"))
        self.assertIsNone(cc0_sfx.select_asset(loaded, "page_turn"))

    def test_changed_audio_or_notice_is_rejected_before_synthesis(self):
        for index, relative in enumerate(("kit/whoosh.ogg", "LICENSES.md")):
            with self.subTest(relative=relative):
                inventory = self.make_library("changed-" + str(index))
                path = inventory.parent / relative
                raw = bytearray(path.read_bytes())
                raw[-1] ^= 1
                path.write_bytes(raw)
                with mock.patch.object(sfx_kit, "_components") as synth, self.assertRaisesRegex(ValueError, "hash changed"):
                    sfx_kit.render_events(self.document(), self.root / ("out-" + str(index)),
                                          cc0_inventory=inventory)
                synth.assert_not_called()

    def test_non_cc0_missing_evidence_and_bad_aliases_fail(self):
        changes = [
            lambda data: data["assets"][0]["rights"].update(license="CC-BY 4.0"),
            lambda data: data["assets"][0]["rights"].pop("evidence_sha256"),
            lambda data: data["family_aliases"].update(whoosh=["missing-category"]),
            lambda data: data["upstream_default_kit"].append("missing.ogg"),
            lambda data: data.update(runtime=[{"url": "https://example.invalid/clip.ogg"}]),
        ]
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                inventory = self.make_library("invalid-" + str(index))
                self.change_inventory(change, inventory)
                with self.assertRaises(ValueError):
                    cc0_sfx.load_inventory(inventory)

    def test_missing_audio_is_an_error_even_for_a_procedural_paper_event(self):
        (self.inventory.parent / "kit/whoosh.ogg").unlink()
        with mock.patch.object(sfx_kit, "_components") as synth, self.assertRaises(ValueError):
            sfx_kit.render_events(self.document(category="paper_rustle", duration=".1"),
                                  self.root / "missing", cc0_inventory=self.inventory)
        synth.assert_not_called()

    def test_evidence_cannot_escape_the_inventory_directory(self):
        shutil.copyfile(BUNDLE / "LICENSES.md", self.root / "outside-notice.md")
        def escape(data):
            data["license_evidence"]["path"] = "../outside-notice.md"
            for asset in data["assets"]:
                asset["rights"]["evidence_path"] = "../outside-notice.md"
        self.change_inventory(escape)
        with self.assertRaisesRegex(ValueError, "traversal"):
            cc0_sfx.load_inventory(self.inventory)

    def test_audio_symlink_escape_is_rejected_even_when_its_bytes_match(self):
        target = self.inventory.parent / "kit/whoosh.ogg"
        outside = self.root / "outside.ogg"
        shutil.copyfile(target, outside)
        target.unlink()
        try:
            target.symlink_to(outside)
        except OSError as exc:
            self.skipTest("This platform does not permit test symlinks: " + str(exc))
        with self.assertRaisesRegex(ValueError, "outside"):
            cc0_sfx.load_inventory(self.inventory)

    def test_mutating_loaded_metadata_cannot_change_the_on_disk_source_choice(self):
        loaded = cc0_sfx.load_inventory(self.inventory)
        loaded["data"]["family_aliases"]["whoosh"] = ["click"]
        loaded["assets"]["barty-kit-whoosh"]["rights"]["license"] = "invented"
        record, path = cc0_sfx.select_asset(loaded, "whoosh")
        self.assertEqual(record["path"], "kit/whoosh.ogg")
        self.assertEqual(record["rights"]["license"], "CC0 1.0")

    def test_manifest_and_selected_file_are_rechecked_after_loading(self):
        loaded = cc0_sfx.load_inventory(self.inventory)
        self.change_inventory(lambda data: data.update(scope="changed"))
        with self.assertRaisesRegex(ValueError, "changed after validation"):
            cc0_sfx.select_asset(loaded, "whoosh")
        second = self.make_library("second")
        loaded = cc0_sfx.load_inventory(second)
        path = second.parent / "kit/whoosh.ogg"
        path.write_bytes(path.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "byte count changed"):
            cc0_sfx.select_asset(loaded, "whoosh")


@unittest.skipUnless(FFMPEG, "Local FFmpeg is required to decode the original OGG fixtures")
class CC0EventTests(LibraryFixture):
    def render(self, name, *, inventory=True, document=None, **kwargs):
        return sfx_kit.render_events(self.document() if document is None else document, self.root / name,
                                     cc0_inventory=self.inventory if inventory else None, ffmpeg=FFMPEG, **kwargs)

    def test_validated_user_asset_takes_priority_and_no_option_preserves_synthesis(self):
        manifest = self.user_asset()
        user = self.render("user", asset_manifest=manifest)
        self.assertEqual(user["events"][0]["provenance"]["source"], "supplied_local_asset")
        self.assertEqual(user["events"][0]["provenance"]["asset_id"], "owned-whoosh")
        self.assertEqual(user["cc0_inventory"]["selected_assets"], [])
        original = self.render("original", inventory=False)
        self.assertEqual(original["events"][0]["provenance"]["source"], "procedural_local")
        self.assertNotIn("cc0_inventory", original)

    def test_mapped_cc0_records_full_source_and_category_provenance(self):
        report = self.render("mapped", document=self.document(category="mechanical_click"))
        provenance = report["events"][0]["provenance"]
        self.assertEqual(provenance["source"], "vendored_cc0_asset")
        self.assertEqual(provenance["asset_id"], "barty-kit-click")
        self.assertEqual(provenance["category_mapping"],
                         {"event_category": "mechanical_click", "inventory_category": "click"})
        self.assertEqual(provenance["rights"]["license"], "CC0 1.0")
        self.assertEqual(provenance["source_declaration"]["upstream_commit"],
                         "3d83d987d658601d8a1269eb691622bdcd427335")
        self.assertEqual(provenance["inventory_sha256"],
                         hashlib.sha256(self.inventory.read_bytes()).hexdigest())
        self.assertEqual(provenance["decode"]["decoder"], "ffmpeg")
        command = provenance["decode"]["command"]
        self.assertEqual(command[command.index("-protocol_whitelist") + 1], "file,pipe")
        self.assertEqual(report["listening_review"], "not_performed")

    def test_paper_remains_procedural_with_an_explicit_fallback_reason(self):
        report = self.render("paper", document=self.document(category="paper_rustle", duration=".2"))
        provenance = report["events"][0]["provenance"]
        self.assertEqual(provenance["source"], "procedural_local")
        self.assertIn("mapped vendored CC0 category", provenance["fallback_reason"])
        self.assertEqual(report["cc0_inventory"]["selected_assets"], [])

    def test_excerpt_start_duration_and_tail_clipping_remain_sample_evidence(self):
        report = self.render("tail", document=self.document(start_seconds="1.95", duration=".1",
                                                            source_start_seconds=".01"))
        event = report["events"][0]
        self.assertEqual(event["source_samples"], 4800)
        self.assertEqual(event["clipped_tail_samples"], 2400)
        self.assertEqual(report["sample_count"], 96000)
        self.assertEqual(event["provenance"]["decode"]["selected_start_seconds"], "1/100")
        self.assertEqual(event["provenance"]["decode"]["requested_duration_seconds"], "1/10")

    def test_placement_default_does_not_truncate_a_selected_cc0_file(self):
        decoded, _ = sfx_kit._asset_samples(self.inventory.parent / "kit/whoosh.ogg", ffmpeg=FFMPEG)
        document = self.document(visual_type="camera.whip_pan")
        report = self.render("whole-file", document=document)
        self.assertEqual(report["events"][0]["source_samples"], len(decoded))
        self.assertIsNone(report["events"][0]["provenance"]["decode"]["requested_duration_seconds"])

    def test_stale_user_source_is_not_bypassed_by_valid_cc0(self):
        manifest = self.user_asset()
        audio = manifest.parent / "authored.wav"
        audio.write_bytes(audio.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "hash changed"):
            self.render("bad-user", asset_manifest=manifest)

    def test_unknown_explicit_user_id_is_not_replaced_with_cc0(self):
        manifest = self.user_asset()
        with self.assertRaisesRegex(ValueError, "Unknown asset id"):
            self.render("missing-user", asset_manifest=manifest,
                        document=self.document(asset_id="does-not-exist"))

    def test_cc0_changed_after_decode_is_rejected_before_publication(self):
        actual = sfx_kit._asset_samples
        def tamper(path, **kwargs):
            result = actual(path, **kwargs)
            path.write_bytes(path.read_bytes() + b"changed after decode")
            return result
        with mock.patch.object(sfx_kit, "_asset_samples", side_effect=tamper):
            with self.assertRaisesRegex(ValueError, "byte count changed"):
                self.render("changed-after")
        self.assertFalse((self.root / "changed-after/cues.json").exists())
        self.assertFalse((self.root / "changed-after/sfx.wav").exists())

    def test_decoder_error_is_not_hidden_by_procedural_fallback(self):
        with mock.patch.object(sfx_kit, "_asset_samples", side_effect=ValueError("decode failed")):
            with mock.patch.object(sfx_kit, "_components") as synth, self.assertRaisesRegex(ValueError, "decode failed"):
                self.render("decoder-failure")
        synth.assert_not_called()

    def test_cli_accepts_the_inventory_without_network_or_extra_dependencies(self):
        event_path = self.root / "events.json"
        event_path.write_text(json.dumps(self.document(category="mechanical_click")))
        destination = self.root / "cli"
        command = [sys.executable, "-B", str(SCRIPTS / "sfx_kit.py"), "events", str(event_path),
                   "--output-dir", str(destination), "--cc0-inventory", str(self.inventory),
                   "--ffmpeg", FFMPEG]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((destination / "cues.json").read_text())
        self.assertEqual(report["events"][0]["provenance"]["source"], "vendored_cc0_asset")


if __name__ == "__main__":
    unittest.main()
