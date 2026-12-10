"""Actual image bytes, provider fallback, rights and resumable handoff contracts."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import subprocess
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import build_profile
from image_provider import (ImageSession, ProviderRefused, CAPABILITY_SCHEMA, RESULT_SCHEMA,
    TEMPLATES, build_prompt, detect_providers, provider_order, register_web_image,
    request_image, fetch_web_image)
from asset_manifest import file_sha256


def record(path):
    return {"path": str(path), "sha256": file_sha256(path), "size_bytes": path.stat().st_size}


def capability(ident="host", kind="host", mode="callback", paid=False):
    return {"id": ident, "kind": kind, "name": "Explicit test capability", "available": True,
            "observed_in_session": True, "evidence": "Test harness explicitly supplies the callback/handoff",
            "mode": mode, "already_installed": True, "enabled": True, "paid": paid}


def manifest(*rows):
    return {"schema": CAPABILITY_SCHEMA, "providers": list(rows)}


class ImageProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory()
        cls.profile = Path(cls.shared.name) / "look/look_profile.json"
        build_profile(output=cls.profile)

    @classmethod
    def tearDownClass(cls):
        cls.shared.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.raw = self.base / "source.png"
        yy, xx = np.mgrid[:96, :96]
        array = np.stack((xx * 2 + 30, yy * 2 + 15, np.full_like(xx, 90)), axis=-1).astype(np.uint8)
        Image.fromarray(array).save(self.raw)
        self.license = self.base / "saved-license.txt"
        self.license.write_text("Fixture author permits reuse according to the accompanying exact licence declaration.\n")
        self.calls = []

    def web(self, name="CC0 1.0", **changes):
        data = {"source_page_url": "https://images.example.org/item/23", "direct_file_url": "https://images.example.org/23.png",
                "author": "Fixture author", "license_name": name, "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                "retrieved_at": "2026-12-09", "rights_evidence": record(self.license)}
        data.update(changes)
        return data

    def adapter(self, request):
        self.calls.append(request["asset_id"])
        return {"path": str(self.raw), "provider_name": "Observed fixture callback", "prompt_used": request["prompt_used"],
                "seed": 42, "generated_at": "2026-12-09T12:00:00+00:00"}

    def rows(self, count=3, **changes):
        rows = []
        for i in range(count):
            row = {"id": "image-" + str(i), "shot_id": "S" + str(i + 1), "purpose": "cutout_object",
                   "prompt": "an unbranded delivery parcel", "aspect": "1:1", "size": [96, 96], "cutout_ready": True,
                   "subject_kind": "fictional", "subject_type": "object"}
            row.update(changes); rows.append(row)
        return rows

    def session(self, caps=None, adapters=None, **options):
        return ImageSession(self.base / "project", caps, adapters, **options)

    def test_capability_detection_imports_without_imaging_dependencies(self):
        code = "import sys;sys.path.insert(0," + repr(str(SCRIPTS)) + ");import image_provider;assert 'numpy' not in sys.modules;assert 'PIL' not in sys.modules;assert image_provider.detect_providers()['providers'][-1]['available']"
        result = subprocess.run([sys.executable, "-B", "-S", "-c", code], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_provider_detection_never_invents_a_host_tool(self):
        rows = detect_providers()["providers"]
        self.assertEqual([p["id"] for p in rows if p["available"]], ["procedural"])
        caps = manifest(capability())
        self.assertFalse(detect_providers(caps)["providers"][0]["available"])
        self.assertTrue(detect_providers(caps, {"host": self.adapter})["providers"][0]["available"])
        caps["providers"][0]["observed_in_session"] = False
        self.assertFalse(detect_providers(caps, {"host": self.adapter})["providers"][0]["available"])

    def test_connector_and_local_require_installed_enabled_observation(self):
        for kind in ["connector", "local_model"]:
            for missing in ["already_installed", "enabled", "evidence"]:
                row = capability("optional", kind); row.pop(missing)
                self.assertFalse(detect_providers(manifest(row), {"optional": self.adapter})["providers"][0]["available"])

    def test_provider_order_depends_on_real_subject_and_generation_switch(self):
        self.assertEqual(provider_order(subject_kind="real")[:3], ["user", "web", "host"])
        self.assertEqual(provider_order(subject_kind="illustrative")[:3], ["user", "host", "web"])
        self.assertEqual(provider_order(generation_enabled=False), ["user", "web", "procedural"])

    def test_every_template_injects_palette_material_no_type_no_marks(self):
        for template in TEMPLATES:
            with self.subTest(template=template):
                result = build_prompt("texture", "a fictional object", "1:1", [96, 96], True, self.profile, template=template)
                for expected in ["No text", "no logos", "no trademarks", "#808080", "no cast shadow", "Brand palette roles", "Brand material", "Lighting colour coherence"]:
                    self.assertIn(expected, result["prompt"])
                self.assertEqual(result["look_profile_sha256"], file_sha256(self.profile))

    def test_all_seven_procedural_templates_produce_nonblank_real_files(self):
        session = self.session(generation_enabled=False)
        rows = [self.rows(1, template=t, purpose=t)[0] for t in TEMPLATES]
        for row, name in zip(rows, TEMPLATES): row["id"] = name
        session.create_plan(rows, look_profile=self.profile)
        result = session.run_plan(look_profile=self.profile)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["completed_images"], len(TEMPLATES))
        hashes = set()
        for row in result["images"]:
            p = Path(row["result"]["path"])
            hashes.add(file_sha256(p))
            with Image.open(p) as im:
                self.assertEqual(im.size, (96, 96))
                self.assertGreater(np.asarray(im)[..., :3].std(), 3)
            self.assertEqual(row["result"]["provider"], "procedural")
            self.assertEqual(row["result"]["provenance"]["gate1"], "unreviewed")
        self.assertEqual(len(hashes), len(TEMPLATES))

    def test_session_free_request_finishes_without_optional_tools(self):
        out = self.base / "direct" / "paper.png"
        result = request_image("texture", "invented paper", "1:1", [96, 96], False, self.profile, out)
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["provider"], "procedural")
        self.assertTrue((out.parent / "provenance.json").is_file())

    def test_relative_session_free_output_has_no_duplicated_directory(self):
        code = "import sys;sys.path.insert(0," + repr(str(SCRIPTS)) + ");from image_provider import request_image;from pathlib import Path;r=request_image('texture','paper','1:1',[32,32],False," + repr(str(self.profile)) + ",'direct/paper.png');assert Path(r['path'])==Path('direct/paper.png').absolute()"
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.base, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_halfway_rate_limit_preserves_every_row_and_reports_substitution(self):
        def limited(request):
            if len(self.calls) >= 2:
                raise ProviderRefused("Observed generation rate limit")
            return self.adapter(request)
        session = self.session(manifest(capability()), {"host": limited})
        session.create_plan(self.rows(5), look_profile=self.profile)
        result = session.run_plan(look_profile=self.profile)
        self.assertEqual(result["completed_images"], 5)
        self.assertTrue(all(r["status"] == "done" for r in result["images"]))
        self.assertEqual([r["result"]["provider"] for r in result["images"]], ["host", "host", "procedural", "procedural", "procedural"])
        self.assertEqual(len(result["substitutions"]), 3)
        self.assertTrue(all("rate limit" in row["reasons"][0] for row in result["substitutions"]))

    def test_many_plan_rows_all_complete_without_an_image_count_limit(self):
        session = self.session(generation_enabled=False)
        session.create_plan(self.rows(31), look_profile=self.profile)
        result = session.run_plan(look_profile=self.profile)
        self.assertEqual(result["completed_images"], 31)
        self.assertEqual(len(json.loads(session.provenance_path.read_text())["images"]), 31)

    def test_disabled_generation_does_not_call_present_adapter(self):
        session = self.session(manifest(capability()), {"host": self.adapter}, generation_enabled=False)
        session.create_plan(self.rows(2), look_profile=self.profile)
        result = session.run_plan(look_profile=self.profile)
        self.assertFalse(self.calls)
        self.assertTrue(all(r["result"]["provider"] == "procedural" for r in result["images"]))

    def test_real_subject_uses_cleared_web_before_generation(self):
        session = self.session(manifest(capability()), {"host": self.adapter})
        rows = self.rows(1, subject_kind="real", subject_type="place", web={"path": str(self.raw), "metadata": self.web()})
        session.create_plan(rows, look_profile=self.profile)
        result = session.run_plan(look_profile=self.profile)
        self.assertEqual(result["images"][0]["result"]["provider"], "provided_web")
        self.assertEqual(result["substitutions"], [])
        self.assertFalse(self.calls)

    def test_real_subjects_are_not_generated(self):
        for kind in ["person", "event", "document", "place", "object"]:
            session = ImageSession(self.base / kind, manifest(capability()), {"host": self.adapter})
            row = self.rows(1, subject_kind="real", subject_type=kind)[0]
            session.create_plan([row], look_profile=self.profile)
            result = session.run_plan(look_profile=self.profile)["images"][0]["result"]
            self.assertEqual(result["provider"], "procedural")
            self.assertTrue(result["provenance"]["on_screen_label_required"])
            self.assertIn("Illustrative reconstruction", (session.root / "CREDITS.md").read_text())
        self.assertFalse(self.calls)

    def test_generated_logo_request_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Logos"):
            request_image("cutout_object", "a company mark", "1:1", [96, 96], True, self.profile,
                          self.base / "logo.png", subject_type="logo")

    def test_user_asset_wins_and_is_reverified(self):
        asset_manifest = self.base / "assets.json"
        data = {"schema": "mental-world-assets/1", "project_use": "commercial", "assets": [{"id": "mine", "kind": "photo",
                "path": self.raw.name, "sha256": file_sha256(self.raw),
                "source": {"kind": "owned", "creator": "Fixture user", "locator": "Supplied directly"},
                "rights": {"status": "owned", "license": "Original work", "attribution": "Fixture user", "allows_derivatives": True,
                           "allows_commercial": True, "owned_declaration": "I own this source and approve adaptation."}}]}
        asset_manifest.write_text(json.dumps(data))
        session = self.session(manifest(capability()), {"host": self.adapter})
        session.create_plan(self.rows(1, supplied={"manifest": str(asset_manifest), "asset_id": "mine"}), look_profile=self.profile)
        result = session.run_plan(look_profile=self.profile)
        self.assertEqual(result["images"][0]["result"]["provider"], "user")
        self.assertFalse(self.calls)
        self.assertIn("Fixture user", (session.root / "CREDITS.md").read_text())

    def test_paid_calls_need_confirmation_of_complete_plan_count(self):
        caps = manifest(capability("connected", "connector", paid=True))
        session = self.session(caps, {"connected": self.adapter})
        session.create_plan(self.rows(2), look_profile=self.profile)
        result = session.run_plan(look_profile=self.profile)
        self.assertFalse(self.calls)
        self.assertIn("No paid call made", result["substitutions"][0]["reasons"][0])
        another = ImageSession(self.base / "confirmed", caps, {"connected": self.adapter})
        another.create_plan(self.rows(2), look_profile=self.profile)
        with self.assertRaises(ValueError):
            another.confirm_paid_images("connected", expected_image_count=1, actor="user", confirmation="Confirmed")
        another.confirm_paid_images("connected", expected_image_count=2, actor="user", confirmation="User explicitly confirmed two planned images with the existing provider.")
        self.assertEqual(another.run_plan(look_profile=self.profile)["completed_images"], 2)
        self.assertEqual(len(self.calls), 2)

    def test_ambiguous_cost_never_enables_an_existing_connector(self):
        for value in (None, 0, "true", "false"):
            with self.subTest(value=value):
                cap = capability("connected", "connector")
                if value is None:
                    cap.pop("paid")
                else:
                    cap["paid"] = value
                row = detect_providers(manifest(cap), {"connected": self.adapter})["providers"][0]
                self.assertFalse(row["available"])
                self.assertIn("paid", row["unavailable_reason"])
        self.assertFalse(self.calls)

    def test_paid_confirmation_does_not_cover_an_extra_or_changed_request(self):
        caps = manifest(capability("connected", "connector", paid=True))
        session = self.session(caps, {"connected": self.adapter})
        session.create_plan(self.rows(1), look_profile=self.profile)
        session.confirm_paid_images("connected", expected_image_count=1, actor="user",
                                    confirmation="Fixture approval for this one planned image.")
        for ident in ("image-0", "extra"):
            with self.subTest(ident=ident), self.assertRaisesRegex(ValueError, "approved image plan"):
                session.request_image("texture", "different paper", "1:1", [96, 96], False,
                                      self.profile, "images/" + ident + ".png", asset_id=ident, shot_id="S1")
        self.assertFalse(self.calls)
        session.run_plan(look_profile=self.profile)
        self.assertEqual(self.calls, ["image-0"])

    def test_changing_provider_identity_invalidates_paid_confirmation(self):
        cap = capability("connected", "connector", paid=True)
        session = self.session(manifest(cap), {"connected": self.adapter})
        session.create_plan(self.rows(1), look_profile=self.profile)
        session.confirm_paid_images("connected", expected_image_count=1, actor="user",
                                    confirmation="Fixture approval for this one planned image.")
        cap["name"] = "Different provider under the old id"
        resumed = self.session(manifest(cap), {"connected": self.adapter})
        result = resumed.run_plan(look_profile=self.profile)
        self.assertFalse(self.calls)
        self.assertEqual(result["images"][0]["result"]["provider"], "procedural")

    def test_refused_handoff_followed_by_web_completion_updates_substitutions(self):
        session = self.session(manifest(capability(mode="handoff"), capability("web", "web", mode="handoff")))
        session.create_plan(self.rows(1), look_profile=self.profile)
        row = session.run_plan(look_profile=self.profile)["images"][0]
        info = dict(schema=RESULT_SCHEMA, request_sha256=row["request"]["request_sha256"])
        # The refused host can disappear between handing off and resuming.
        session = self.session(manifest(capability("web", "web", mode="handoff")))
        session.complete_handoff(row["id"], dict(info, status="refused", reason="Test rate limit"),
                                 look_profile=self.profile)
        session.complete_handoff(row["id"], dict(info, path=str(self.raw), rights=self.web()),
                                 look_profile=self.profile)
        plan = json.loads(session.plan_path.read_text())
        self.assertEqual(plan["status"], "complete")
        self.assertEqual(plan["substitutions"], [{"id": row["id"], "provider": "web",
                                                   "reasons": ["Test rate limit"]}])

    def test_handoff_cannot_change_provider_or_skip_web_rights(self):
        session = self.session(manifest(capability("web", "web", mode="handoff")))
        session.create_plan(self.rows(1), look_profile=self.profile)
        row = session.run_plan(look_profile=self.profile)["images"][0]
        path = session.root / "handoffs/image-0.request.json"
        pending = json.loads(path.read_text())
        pending["provider"]["kind"] = "host"
        path.write_text(json.dumps(pending))
        result = dict(schema=RESULT_SCHEMA, request_sha256=row["request"]["request_sha256"],
                      prompt_used=row["request"]["prompt_used"], path=str(self.raw))
        with self.assertRaisesRegex(ValueError, "Handoff"):
            session.complete_handoff(row["id"], result, look_profile=self.profile)
        self.assertFalse(session.provenance_path.exists())

    def test_resume_restores_lost_records_and_rejects_conflicting_records(self):
        session = self.session(manifest(capability()), {"host": self.adapter})
        session.create_plan(self.rows(2), look_profile=self.profile)
        session.run_plan(look_profile=self.profile)
        credits = session.root / "CREDITS.md"
        before = {path: path.read_bytes() for path in (credits, session.provenance_path)}
        for path in before:
            path.unlink()
        session.run_plan(look_profile=self.profile)
        for path, content in before.items():
            self.assertEqual(path.read_bytes(), content)
            path.write_bytes(content.replace(b"Observed fixture callback", b"Incorrect attribution"))
            with self.assertRaisesRegex(ValueError, "conflicts"):
                session.run_plan(look_profile=self.profile)
            self.assertIn(b"Incorrect attribution", path.read_bytes())
            path.write_bytes(content)
        self.assertEqual(self.calls, ["image-0", "image-1"])

    def test_watermarked_stock_fails_before_download(self):
        for field in ("watermarked", "watermarked_stock", "has_watermark"):
            with self.subTest(field=field), patch("image_provider.build_opener") as opened:
                with self.assertRaisesRegex(ValueError, "Watermarked"):
                    fetch_web_image(self.web(**{field: True}), self.base / "preview.png")
                opened.assert_not_called()

    def test_cc_25_keeps_obligations_and_rejects_lookalike_hosts(self):
        for name in ("CC BY-SA 2.5", "https://creativecommons.org/licenses/by-sa/2.5/"):
            rights = register_web_image(self.raw, metadata=self.web(name))["rights"]
            self.assertEqual(rights["license"]["name"], "CC-BY-SA-2.5")
            self.assertTrue(rights["license"]["share_alike"])
        for name in ("CC BY-NC 2.5", "CC BY-ND 2.5", "https://fakecreativecommons.org/licenses/by/2.5/",
                     "https://example.org/publicdomain/zero/1.0/"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                register_web_image(self.raw, metadata=self.web(name), edits=["grade"])

    def test_handoff_is_pending_until_exact_actual_result_arrives(self):
        session = self.session(manifest(capability(mode="handoff")))
        session.create_plan(self.rows(1), look_profile=self.profile)
        pending = session.run_plan(look_profile=self.profile)
        self.assertEqual(pending["status"], "awaiting_external_result")
        self.assertEqual(pending["completed_images"], 0)
        self.assertFalse(session.provenance_path.exists())
        req = pending["images"][0]["result"]["request"]
        result = {"schema": RESULT_SCHEMA, "request_sha256": req["request_sha256"], "path": str(self.raw),
                  "prompt_used": req["prompt_used"], "provider_name": "Actual host handoff fixture"}
        bad = deepcopy(result); bad["request_sha256"] = "0" * 64
        with self.assertRaises(ValueError): session.complete_handoff("image-0", bad, look_profile=self.profile)
        completed = session.complete_handoff("image-0", result, look_profile=self.profile)
        self.assertEqual(completed["status"], "done")
        self.assertEqual(session.run_plan(look_profile=self.profile)["completed_images"], 1)

    def test_handoff_refusal_completes_with_recorded_fallback(self):
        session = self.session(manifest(capability(mode="handoff")))
        session.create_plan(self.rows(1), look_profile=self.profile)
        row = session.run_plan(look_profile=self.profile)["images"][0]
        refusal = {"schema": RESULT_SCHEMA, "request_sha256": row["request"]["request_sha256"],
                   "status": "refused", "reason": "Host tool refused this request"}
        result = session.complete_handoff(row["id"], refusal, look_profile=self.profile)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["substitutions"][0]["provider"], "procedural")

    def test_handoff_content_edit_cannot_keep_the_old_request_hash(self):
        session = self.session(manifest(capability(mode="handoff")))
        session.create_plan(self.rows(1), look_profile=self.profile)
        session.run_plan(look_profile=self.profile)
        path = session.root / "handoffs/image-0.request.json"
        d = json.loads(path.read_text()); d["request"]["prompt_used"] += " changed"; path.write_text(json.dumps(d))
        with self.assertRaisesRegex(ValueError, "content changed"):
            session.complete_handoff("image-0", {}, look_profile=self.profile)

    def test_generated_result_must_record_exact_prompt(self):
        def bad(request): return {"path": str(self.raw), "prompt_used": "different"}
        session = self.session(manifest(capability()), {"host": bad})
        session.create_plan(self.rows(1), look_profile=self.profile)
        with self.assertRaisesRegex(ValueError, "exact executed prompt"):
            session.run_plan(look_profile=self.profile)

    def test_original_bytes_remain_exact_before_pregrade(self):
        before = file_sha256(self.raw)
        session = self.session(manifest(capability()), {"host": self.adapter})
        session.create_plan(self.rows(1), look_profile=self.profile)
        p = session.run_plan(look_profile=self.profile)["images"][0]["result"]["provenance"]
        self.assertEqual(p["original"]["sha256"], before)
        self.assertEqual(file_sha256(self.raw), before)
        self.assertTrue(Path(p["original"]["path"]).is_file())
        self.assertEqual(p["pregrade"]["blend"], .18)
        self.assertTrue(p["pregrade"]["master_grade_still_required"])

    def test_generated_input_reuse_requires_explicit_approval(self):
        session = self.session()
        with self.assertRaisesRegex(ValueError, "reuse"):
            session.create_plan(self.rows(1, input_images=[str(self.raw)]), look_profile=self.profile)
        result = session.create_plan(self.rows(1, input_images=[str(self.raw)], reuse_approved=True), look_profile=self.profile)
        self.assertEqual(result["images"][0]["request"]["input_images"][0]["sha256"], file_sha256(self.raw))

    def test_resume_verifies_bytes_and_does_not_repeat_generation(self):
        session = self.session(manifest(capability()), {"host": self.adapter})
        rows = self.rows(2)
        session.create_plan(rows, look_profile=self.profile)
        first = session.run_plan(look_profile=self.profile)
        self.assertEqual(len(self.calls), 2)
        resumed = self.session(manifest(capability()), {"host": self.adapter})
        resumed.create_plan(rows, look_profile=self.profile)
        resumed.run_plan(look_profile=self.profile)
        self.assertEqual(len(self.calls), 2)
        Path(first["images"][0]["result"]["path"]).write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            resumed.run_plan(look_profile=self.profile)

    def test_changed_plan_is_not_silently_reauthored_on_resume(self):
        session = self.session()
        rows = self.rows(2); session.create_plan(rows, look_profile=self.profile)
        rows[0]["prompt"] = "different subject"
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            session.create_plan(rows, look_profile=self.profile)

    def test_allowed_web_licences_and_owned_site_need_real_local_evidence(self):
        names = ["CC0 1.0", "Public domain", "CC BY 4.0", "CC BY-SA 4.0", "Unsplash", "Pexels", "Pixabay"]
        for name in names:
            with self.subTest(name=name):
                result = register_web_image(self.raw, metadata=self.web(name), edits=["grade"])
                self.assertEqual(result["source"]["sha256"], file_sha256(self.raw))
        owned = self.web("User-owned", user_owned=True, owner_declaration="The user says these are their own site images and approves this use.")
        self.assertEqual(register_web_image(self.raw, metadata=owned)["rights"]["license"]["name"], "User-owned")

    def test_missing_or_restrictive_rights_are_rejected(self):
        for name in ["", "All rights reserved", "Unknown", "CC BY-NC 4.0", "CC BY-ND 4.0"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                register_web_image(self.raw, metadata=self.web(name), edits=["grade"])
        for field in ["rights_evidence", "author", "source_page_url", "license_url", "retrieved_at"]:
            meta = self.web(); meta.pop(field)
            with self.subTest(field=field), self.assertRaises(ValueError):
                register_web_image(self.raw, metadata=meta)
        with self.assertRaises(ValueError):
            register_web_image(self.raw, metadata=self.web(editorial_only=True))

    def test_nc_and_nd_conditions_do_not_grant_broader_use(self):
        self.assertTrue(register_web_image(self.raw, metadata=self.web("CC BY-NC 4.0"), project_use="noncommercial")["rights"]["license"]["nc"])
        self.assertTrue(register_web_image(self.raw, metadata=self.web("CC BY-ND 4.0"), edits=[])["rights"]["license"]["nd"])
        session = self.session()
        session.create_plan(self.rows(1, web={"path": str(self.raw), "metadata": self.web("CC BY-ND 4.0")}), look_profile=self.profile)
        with self.assertRaisesRegex(ValueError, "No-derivatives"):
            session.run_plan(look_profile=self.profile)

    def test_archive_item_requires_explicit_matching_licence_field(self):
        meta = self.web(source_page_url="https://archive.org/details/item")
        with self.assertRaisesRegex(ValueError, "explicit matching"):
            register_web_image(self.raw, metadata=meta)
        meta["archive_license_field"] = "CC BY 4.0"
        with self.assertRaises(ValueError): register_web_image(self.raw, metadata=meta)
        meta["archive_license_field"] = "https://creativecommons.org/publicdomain/zero/1.0/"
        self.assertEqual(register_web_image(self.raw, metadata=meta)["provider"], "web")

    def test_private_people_and_advertising_public_figures_need_correct_rights(self):
        with self.assertRaises(ValueError): register_web_image(self.raw, metadata=self.web(identifiable_private_person=True))
        with self.assertRaisesRegex(ValueError, "release"):
            register_web_image(self.raw, metadata=self.web(identifiable_public_figure=True, usage_context="advertising"))
        released = self.web(identifiable_public_figure=True, usage_context="advertising", release_evidence=record(self.license))
        self.assertEqual(register_web_image(self.raw, metadata=released)["provider"], "web")
        documentary = self.web(identifiable_public_figure=True, usage_context="documentary")
        self.assertEqual(register_web_image(self.raw, metadata=documentary)["provider"], "web")

    def test_rights_evidence_change_is_detected(self):
        meta = self.web(); self.license.write_text("Changed permission record")
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            register_web_image(self.raw, metadata=meta)

    def test_attribution_and_share_alike_credits_include_every_source(self):
        session = self.session()
        rows = self.rows(2)
        for row, name in zip(rows, ["CC BY 4.0", "CC BY-SA 4.0"]):
            row["web"] = {"path": str(self.raw), "metadata": self.web(name)}
        session.create_plan(rows, look_profile=self.profile); session.run_plan(look_profile=self.profile)
        credits = (session.root / "CREDITS.md").read_text()
        self.assertIn("image-0", credits); self.assertIn("image-1", credits)
        self.assertEqual(credits.count("Include this author"), 2)
        self.assertIn("Share-alike applies", credits)
        self.assertEqual(credits.count("Fixture author"), 2)

    def test_public_web_urls_reject_local_and_embedded_credentials(self):
        for url in ["file:///tmp/image.png", "https://localhost/img.png", "http://127.0.0.1/img.png", "https://name:secret@example.org/image.png"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                register_web_image(self.raw, metadata=self.web(direct_file_url=url))

    def test_optional_fetch_uses_saved_rights_and_real_downloaded_bytes(self):
        raw = self.raw.read_bytes()
        class Response(io.BytesIO):
            url = "https://images.example.org/23.png"
        class Opener:
            def open(inner, request, timeout): return Response(raw)
        with patch("image_provider.build_opener", return_value=Opener()):
            out = self.base / "sourced/download.png"
            result = fetch_web_image(self.web(), out)
        self.assertEqual(file_sha256(out), file_sha256(self.raw))
        self.assertEqual(result["source"]["sha256"], file_sha256(out))
        with patch("image_provider.build_opener", return_value=Opener()), self.assertRaisesRegex(ValueError, "byte budget"):
            fetch_web_image(self.web(), self.base / "oversize.png", byte_budget=8)
        self.assertFalse((self.base / "oversize.png").exists())

    def test_derived_outputs_cannot_escape_project(self):
        session = self.session()
        with self.assertRaisesRegex(ValueError, "inside their project"):
            session.create_plan(self.rows(1, out_path="../escape.png"), look_profile=self.profile)


if __name__ == "__main__":
    unittest.main()
