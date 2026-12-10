"""Real file/encoded-frame integrity and parser tests; no visual approvals.

All opened notes in this module are explicitly synthetic declarations used to
test the parser. They are not records of a human or agent inspecting the fixture.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collage_review as review


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def source(role, path):
    return {"role": role, "path": str(path), "sha256": review.digest(path)}


def raster(root, ident, frame, *, role="keyframe", size=(64, 40), asset_id=None, variant=None):
    image = Image.new("RGB", size, (38, 48, 66))
    draw = ImageDraw.Draw(image)
    x = 4 + (0 if frame is None else frame) % (size[0] - 16)
    draw.rectangle((x, 8, x + 10, 25), fill=(190, 230, 105))
    draw.text((3, 28), ident[:9], fill=(240, 238, 224))
    path = root / (ident + ".png")
    image.save(path)
    row = {"id": ident, "file": path.name, "sha256": review.digest(path), "width": size[0], "height": size[1],
           "role": role, "scope": "native", "frames": [] if frame is None else [frame], "cells": []}
    if asset_id is not None:
        row.update(asset_id=asset_id, variant=variant)
    return row


def sheet(root, rows, ident="overview", role="overview_sheet"):
    tile = (32, 20)
    image = Image.new("RGB", (tile[0] * len(rows), tile[1]), (230, 230, 230))
    cells = []
    for index, row in enumerate(rows):
        with Image.open(root / row["file"]) as native:
            image.paste(native.resize(tile), (index * tile[0], 0))
        cells.append({"image_id": row["id"], "sha256": row["sha256"],
                      "frame": row["frames"][0] if row["frames"] else None,
                      "box": [index * tile[0], 0, (index + 1) * tile[0], tile[1]]})
    path = root / (ident + ".jpg")
    image.save(path, quality=94)
    return {"id": ident, "file": path.name, "sha256": review.digest(path), "width": image.width, "height": image.height,
            "role": role, "scope": "reduced_sheet", "frames": sorted({frame for row in rows for frame in row["frames"]}), "cells": cells}


def gate2_fixture(root, *, total=31, authored=None):
    scene = {"width": 64, "height": 40, "fps": 30, "total_frames": total,
             "shots": [{"id": "S01", "start_frame": 0, "end_frame": total}]}
    scene_path = root / "scene.json"
    write(scene_path, scene)
    sources = [source("scene", scene_path)]
    frames = review.timestamp_frames(total)
    if authored is not None:
        # Exercise the actual producer's selection implementation, not a test
        # copy of the consumer algorithm.
        from collage_gate2 import select_frames
        frames = select_frames(total, authored)
        landmark_path = root / "landmarks.json"
        write(landmark_path, {"schema": "documentary-gate2-landmarks/1", "scene_sha256": review.digest(scene_path),
                             "timestamps": [{"frame": frame, "reason": "Synthetic fixture contact risk", "shot_id": "S01"} for frame in authored]})
        sources.append(source("authored_landmarks", landmark_path))
    rows = [raster(root, "frame-" + str(frame), frame) for frame in frames]
    data = {"schema": review.EVIDENCE_SCHEMA, "gate": "gate2", "status": "generated_review_required",
            "created_utc": datetime.now(timezone.utc).isoformat(), "scope": "Synthetic fixture images, not a reviewed film.",
            "sources": sources, "coverage": {"total_frames": total, "fps": "30", "timestamp_frames": frames,
                                               "native_image_ids": [row["id"] for row in rows]},
            "images": rows + [sheet(root, rows)], "metadata": {"fixture_only": True}}
    path = root / "evidence.json"
    write(path, data)
    return path, data


def gate1_fixture(root):
    assets, rows, coverage = [], [], []
    for number in range(2):
        identity = "source-state-" + str(number)
        asset = Image.new("RGBA", (64, 40), (0, 0, 0, 0))
        ImageDraw.Draw(asset).ellipse((12, 4, 46, 36), fill=(150 + number * 50, 180, 90, 255))
        path = root / (identity + ".png")
        asset.save(path)
        assets.append({"id": identity, "path": str(path), "sha256": review.digest(path)})
        pair = {"id": identity}
        for variant in ("light", "dark"):
            ident = identity + "-" + variant
            row = raster(root, ident, None, role="asset_checker", asset_id=identity, variant=variant)
            base = Image.new("RGB", asset.size, (220, 220, 220) if variant == "light" else (40, 40, 40))
            draw = ImageDraw.Draw(base)
            for y in range(0, 40, 8):
                for x in range(0, 64, 8):
                    if (x // 8 + y // 8) % 2:
                        draw.rectangle((x, y, x + 7, y + 7), fill=(180, 180, 180) if variant == "light" else (75, 75, 75))
            base.paste(asset, (0, 0), asset)
            base.save(root / row["file"])
            row["sha256"] = review.digest(root / row["file"])
            rows.append(row)
            pair[variant + "_image_id"] = ident
        coverage.append(pair)
    inventory = root / "asset_inventory.json"
    write(inventory, {"schema": "documentary-collage-gate1-inputs/1", "assets": assets})
    data = {"schema": review.EVIDENCE_SCHEMA, "gate": "gate1", "status": "generated_review_required",
            "created_utc": datetime.now(timezone.utc).isoformat(), "scope": "Synthetic checker composites; no visual review.",
            "sources": [source("asset_inventory", inventory)], "coverage": {"assets": coverage},
            "images": rows + [sheet(root, rows, role="asset_sheet")]}
    path = root / "evidence.json"
    write(path, data)
    return path, data


def synthetic_notes(inventory_path, inventory):
    notes = review.review_template(inventory_path, reviewer="Synthetic parser-test declarations; not an actual visual review")
    now = datetime.now(timezone.utc)
    notes.update(judged_utc=(now + timedelta(seconds=1)).isoformat(), verdict="PASS",
                 verdict_reason="Exercise valid report plumbing only; no film or artistic acceptance is asserted.")
    notes["acknowledgments"] = [{"image_id": row["id"], "sha256": row["sha256"], "scope": row["scope"],
                                "frames": row["frames"], "opened_utc": now.isoformat(),
                                "method": "Synthetic test record; no actual reviewer opening is claimed",
                                "observation": "Synthetic literal observation for this parser fixture only."}
                               for row in inventory["images"]]
    return notes


class CollageReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="collage review-")
        self.root = Path(self.temp.name)
        self.evidence, self.data = gate2_fixture(self.root)
        self.inventory_path = self.root / "review-inventory.json"
        self.inventory = review.build_inventory(self.evidence, self.inventory_path)
        self.notes = synthetic_notes(self.inventory_path, self.inventory)
        self.notes_path = self.root / "notes.json"
        self.report_path = self.root / "report.md"

    def tearDown(self):
        self.temp.cleanup()

    def put(self, notes=None, report=None):
        value = self.notes if notes is None else notes
        write(self.notes_path, value)
        self.report_path.write_text(review.format_report(value) if report is None else report, encoding="utf-8")

    def validate(self):
        return review.validate_review(self.inventory_path, self.notes_path, self.report_path)

    def issue(self, severity="MINOR"):
        image = next(row for row in self.inventory["images"] if row["scope"] == "native")
        return {"id": "F01", "severity": severity, "image_ids": [image["id"]], "frames": image["frames"],
                "observation": "Synthetic test defect with an exact source frame.", "fix": "Adjust the authored fixture contact position."}

    def test_inventory_and_template_never_create_visual_acknowledgments(self):
        template = review.review_template(self.inventory_path)
        self.assertEqual(template["acknowledgments"], [])
        self.assertIsNone(template["judged_utc"])
        self.assertIsNone(template["verdict"])
        self.assertEqual(self.inventory["status"], "awaiting_manual_inspection")
        self.assertNotIn("opened", json.dumps(self.inventory))
        self.put(template)
        with self.assertRaises(ValueError):
            self.validate()

    def test_complete_literal_report_roundtrips_with_separate_acceptance_scope(self):
        self.notes["strengths"] = [{"image_ids": [self.inventory["images"][0]["id"]], "frames": [0],
                                    "observation": "Synthetic Unicode check: café, №7 and a literal | separator."}]
        self.put()
        result = self.validate()
        self.assertEqual(result["status"], "valid_report")
        self.assertEqual(result["image_coverage"], {"required": 25, "manually_acknowledged": 25,
                                                   "native": 24, "reduced_sheets": 1, "complete": True})
        self.assertEqual(result["native_design_gate"], "separate_required")
        self.assertEqual(result["continuous_playback"], "unverified_by_this_report")
        self.assertEqual(result["listening"], "unverified_by_this_report")
        self.assertEqual(review.parse_report(self.report_path.read_text()), self.notes)

    def test_native_image_opening_cannot_be_replaced_by_its_sheet(self):
        self.notes["acknowledgments"].pop(0)
        self.put()
        with self.assertRaisesRegex(ValueError, "Unopened/unacknowledged"):
            self.validate()

    def test_every_declared_sheet_also_needs_an_opening(self):
        self.notes["acknowledgments"] = [row for row in self.notes["acknowledgments"] if row["scope"] == "native"]
        self.put()
        with self.assertRaisesRegex(ValueError, "overview"):
            self.validate()

    def test_acknowledgments_require_exact_hash_scope_and_integer_frames(self):
        for field, value in (("sha256", "0" * 64), ("scope", "reduced_sheet"), ("frames", [False])):
            with self.subTest(field=field):
                altered = deepcopy(self.notes)
                altered["acknowledgments"][0][field] = value
                self.put(altered)
                with self.assertRaises(ValueError):
                    self.validate()

    def test_duplicate_or_unknown_acknowledgments_are_rejected(self):
        for unknown in (False, True):
            altered = deepcopy(self.notes)
            if unknown:
                altered["acknowledgments"][0]["image_id"] = "not-provided"
            else:
                altered["acknowledgments"].append(deepcopy(altered["acknowledgments"][0]))
            self.put(altered)
            with self.assertRaisesRegex(ValueError, "Unknown or repeated"):
                self.validate()

    def test_opening_after_judgment_and_blank_observation_are_rejected(self):
        altered = deepcopy(self.notes)
        altered["acknowledgments"][0]["opened_utc"] = (datetime.fromisoformat(altered["judged_utc"]) + timedelta(seconds=1)).isoformat()
        self.put(altered)
        with self.assertRaisesRegex(ValueError, "after the authored judgment"):
            self.validate()
        altered["acknowledgments"][0] = deepcopy(self.notes["acknowledgments"][0])
        altered["acknowledgments"][0]["observation"] = " "
        self.put(altered)
        with self.assertRaisesRegex(ValueError, "nonblank"):
            self.validate()

    def test_critical_blocks_pass_and_authored_fail_is_preserved(self):
        self.notes["findings"] = [self.issue("CRITICAL")]
        self.put()
        with self.assertRaisesRegex(ValueError, "zero CRITICAL"):
            self.validate()
        self.notes["verdict"] = "FAIL"
        self.put()
        result = self.validate()
        self.assertEqual(result["verdict"], "FAIL")
        self.assertEqual(result["finding_counts"]["CRITICAL"], 1)

    def test_minor_pass_remains_explicit_and_micro_fix_may_be_null(self):
        self.notes["findings"] = [self.issue("MINOR")]
        micro = self.issue("MICRO-POLISH")
        micro.update(id="F02", fix=None)
        self.notes["findings"].append(micro)
        self.put()
        result = self.validate()
        self.assertEqual(result["finding_counts"], {"CRITICAL": 0, "MINOR": 1, "MICRO-POLISH": 1})
        self.assertNotIn("scores", result)

    def test_critical_and_minor_require_one_line_fixes(self):
        for severity in ("CRITICAL", "MINOR"):
            for fix in (None, "", "first line\nsecond line"):
                with self.subTest(severity=severity, fix=fix):
                    altered = deepcopy(self.notes)
                    issue = self.issue(severity)
                    issue["fix"] = fix
                    altered.update(findings=[issue], verdict="FAIL")
                    self.put(altered)
                    with self.assertRaises(ValueError):
                        self.validate()

    def test_finding_cannot_cite_unseen_ids_or_unrepresented_frames(self):
        for change in ({"image_ids": ["unknown"]}, {"frames": [999]}, {"frames": []}, {"severity": "WARNING"}):
            altered = deepcopy(self.notes)
            issue = self.issue()
            issue.update(change)
            altered["findings"] = [issue]
            self.put(altered)
            with self.assertRaises(ValueError):
                self.validate()

    def test_exact_final_line_cannot_have_appended_text_spaces_or_extra_verdict(self):
        valid = review.format_report(self.notes)
        for text in (valid + "extra commentary\n", valid + "\n", valid.replace("VERDICT: PASS", "VERDICT: PASS "),
                     valid.replace("VERDICT: PASS", "VERDICT: pass"), valid.replace("## Findings", "VERDICT: PASS\n## Findings")):
            with self.subTest(text=text[-50:]):
                with self.assertRaises(ValueError):
                    review.parse_report(text)

    def test_report_cannot_drop_or_change_authored_findings(self):
        self.notes["findings"] = [self.issue()]
        changed = deepcopy(self.notes)
        changed["findings"] = []
        self.put(report=review.format_report(changed))
        with self.assertRaisesRegex(ValueError, "notes disagree"):
            self.validate()

    def test_duplicate_json_fields_and_nonfinite_values_are_rejected(self):
        path = self.root / "ambiguous.json"
        for raw in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'):
            path.write_text(raw)
            with self.assertRaises(ValueError):
                review.read_json(path)
        text = review.format_report(self.notes)
        # Duplicate metadata cannot hide a different source identity.
        text = text.replace('"reviewer":', '"reviewer":"unseen", "reviewer":', 1)
        with self.assertRaises(ValueError):
            review.parse_report(text)

    def test_changed_image_source_or_inventory_cannot_reuse_prior_notes(self):
        self.put()
        paths = [self.root / self.data["images"][0]["file"], self.root / "scene.json", self.inventory_path]
        for path in paths:
            original = path.read_bytes()
            try:
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    self.validate()
            finally:
                path.write_bytes(original)

    def test_missing_file_and_symlink_or_escape_image_paths_fail(self):
        altered = deepcopy(self.data)
        victim = self.root / altered["images"][0]["file"]
        original = victim.read_bytes()
        victim.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            review.validate_evidence(self.evidence)
        victim.write_bytes(original)
        link = self.root / "linked.png"
        link.symlink_to(victim)
        for value in (str(victim), "../" + victim.name, "linked.png"):
            altered["images"][0]["file"] = value
            path = self.root / "bad-evidence.json"
            write(path, altered)
            with self.assertRaises(ValueError):
                review.validate_evidence(path)

    def test_sheet_cells_must_bind_real_native_hash_frame_and_bounds(self):
        for change in ({"sha256": "0" * 64}, {"frame": 999}, {"box": [0, 0, 100000, 200]}, {"image_id": "overview"}):
            altered = deepcopy(self.data)
            altered["images"][-1]["cells"][0].update(change)
            path = self.root / "bad-cell.json"
            write(path, altered)
            with self.assertRaises(ValueError):
                review.validate_evidence(path)

    def test_native_dimensions_and_snapshot_coverage_are_required(self):
        for change in ("dimensions", "timestamp", "scope", "count"):
            altered = deepcopy(self.data)
            if change == "dimensions":
                altered["images"][0]["width"] += 1
            elif change == "timestamp":
                altered["coverage"]["timestamp_frames"][0] = True
            elif change == "scope":
                altered["images"][0]["scope"] = "preview_counts_as_native"
            else:
                altered["coverage"]["native_image_ids"].pop()
            path = self.root / "bad-coverage.json"
            write(path, altered)
            with self.assertRaises(ValueError):
                review.validate_evidence(path)

    def test_verified_file_changed_mid_validation_is_rejected(self):
        original = review._image_records
        scene = self.root / "scene.json"
        before = scene.read_bytes()
        def change_after_images(*args, **kwargs):
            rows = original(*args, **kwargs)
            scene.write_bytes(before + b" ")
            return rows
        with mock.patch.object(review, "_image_records", side_effect=change_after_images):
            with self.assertRaisesRegex(ValueError, "changed during verification"):
                review.validate_evidence(self.evidence)

    def test_outputs_preserve_existing_evidence(self):
        original = self.inventory_path.read_bytes()
        with self.assertRaisesRegex(ValueError, "previous evidence is preserved"):
            review.build_inventory(self.evidence, self.inventory_path)
        self.assertEqual(self.inventory_path.read_bytes(), original)

    def test_cli_without_optional_image_analysis_dependencies(self):
        guard = """import importlib.abc,runpy,sys
class NoOptional(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  if fullname.split('.')[0] in {'cv2','scipy','skimage','requests','onnxruntime','rembg'}:
   raise AssertionError('optional dependency imported: '+fullname)
sys.meta_path.insert(0,NoOptional())
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
        output = self.root / "cli-inventory.json"
        result = subprocess.run([sys.executable, "-B", "-c", guard, str(ROOT / "scripts/collage_review.py"),
                                 "inventory", str(self.evidence), "--out", str(output)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(review.read_json(output)["status"], "awaiting_manual_inspection")

    def test_report_cli_preserves_manual_fail_exit_and_receipt(self):
        self.notes.update(findings=[self.issue("CRITICAL")], verdict="FAIL")
        write(self.notes_path, self.notes)
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/collage_review.py"), "report",
                                 str(self.inventory_path), str(self.notes_path), "--out", str(self.report_path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = self.root / "validation.json"
        result = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/collage_review.py"), "validate",
                                 str(self.inventory_path), str(self.notes_path), str(self.report_path), "--out", str(receipt)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(review.read_json(receipt)["verdict"], "FAIL")


class AuthoritativeCoverageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="collage gate coverage-")
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_gate1_all_declared_asset_states_and_both_checker_variants(self):
        path, data = gate1_fixture(self.root)
        result = review.validate_evidence(path)
        self.assertEqual(len(result["images"]), 5)
        self.assertEqual({tuple(row["frames"]) for row in result["images"]}, {()})
        # Removing the same asset from both coverage and all related images
        # cannot evade the separate frozen input inventory.
        missing = data["coverage"]["assets"].pop()["id"]
        data["images"] = [row for row in data["images"] if row.get("asset_id") != missing and row["scope"] == "native"]
        write(path, data)
        with self.assertRaisesRegex(ValueError, "every authoritative input"):
            review.validate_evidence(path)

    def test_gate1_real_source_change_is_rejected_even_when_composites_survive(self):
        path, data = gate1_fixture(self.root)
        inventory_path = self.root / "inventory.json"
        review.build_inventory(path, inventory_path)
        actual = self.root / "source-state-0.png"
        image = Image.open(actual).convert("RGBA")
        image.putpixel((0, 0), (255, 0, 0, 255))
        image.save(actual)
        with self.assertRaisesRegex(ValueError, "changed evidence"):
            review.review_template(inventory_path)

    def test_gate1_notes_do_not_invent_movie_frame_numbers(self):
        path, _ = gate1_fixture(self.root)
        inventory_path = self.root / "inventory.json"
        inventory = review.build_inventory(path, inventory_path)
        notes = synthetic_notes(inventory_path, inventory)
        image = inventory["images"][0]
        notes["findings"] = [{"id": "A01", "severity": "MINOR", "image_ids": [image["id"]], "frames": [],
                               "observation": "Synthetic asset-state edge issue.", "fix": "Correct the alpha edge of the named asset state."}]
        notes_path, report_path = self.root / "notes.json", self.root / "report.md"
        write(notes_path, notes)
        review.write_report(inventory_path, notes_path, report_path)
        self.assertEqual(review.validate_review(inventory_path, notes_path, report_path)["gate"], "gate1")
        notes["findings"][0]["frames"] = [0]
        write(notes_path, notes)
        with self.assertRaisesRegex(ValueError, "exact frame numbers"):
            review.write_report(inventory_path, notes_path, self.root / "bad-report.md")

    def test_real_authored_gate2_selection_and_short_film_are_accepted(self):
        for total, authored in ((80, [1, 11, 17, 64]), (5, [1, 3])):
            part = self.root / str(total)
            part.mkdir()
            path, data = gate2_fixture(part, total=total, authored=authored)
            result = review.validate_evidence(path)
            self.assertTrue(set(authored) <= set(result["coverage"]["timestamp_frames"]))
            self.assertEqual(len(result["coverage"]["timestamp_frames"]), min(24, total))
            self.assertEqual(result["coverage"], data["coverage"])

    def test_stale_authored_scene_binding_and_omitted_contact_are_rejected(self):
        path, data = gate2_fixture(self.root, total=80, authored=[1, 11, 64])
        landmark_path = self.root / "landmarks.json"
        authored = review.read_json(landmark_path)
        authored["scene_sha256"] = "0" * 64
        write(landmark_path, authored)
        data["sources"][1]["sha256"] = review.digest(landmark_path)
        write(path, data)
        with self.assertRaisesRegex(ValueError, "different scene"):
            review.validate_evidence(path)
        authored["scene_sha256"] = data["sources"][0]["sha256"]
        write(landmark_path, authored)
        data["sources"][1]["sha256"] = review.digest(landmark_path)
        data["coverage"]["timestamp_frames"] = review.timestamp_frames(80)
        write(path, data)
        with self.assertRaisesRegex(ValueError, "omitted an authored risk"):
            review.validate_evidence(path)


@unittest.skipUnless(shutil.which("ffmpeg"), "Actual encoded evidence fixture requires local FFmpeg")
class FinalMovieEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import collage_gate3
        cls.temp = tempfile.TemporaryDirectory(prefix="collage final movie review-")
        cls.root = Path(cls.temp.name)
        frames = cls.root / "frames"
        frames.mkdir()
        for number in range(65):
            image = Image.new("RGB", (96, 64), (30 + number, 40, 70))
            draw = ImageDraw.Draw(image)
            draw.rectangle((number % 64, 18, number % 64 + 12, 37), fill=(220, 225, 70))
            draw.text((3, 4), f"F{number}", fill="white")
            image.save(frames / f"{number:04d}.png")
        cls.movie = cls.root / "actual-final.mp4"
        command = [shutil.which("ffmpeg"), "-hide_banner", "-loglevel", "error", "-threads", "1", "-filter_threads", "1",
                   "-framerate", "10", "-i", str(frames / "%04d.png"), "-c:v", "libx264", "-crf", "0",
                   "-threads", "1", "-pix_fmt", "yuv420p", str(cls.movie)]
        subprocess.run(command, check=True, capture_output=True)
        names = sorted(review.SHOWPIECES)
        cls.plan = {"schema": "mental-world-shot-design/1", "fps": 10, "total_frames": 65, "expected_shots": 5,
                    "shots": [{"id": f"S{i+1:02}", "start_frame": i * 13, "end_frame": (i + 1) * 13} for i in range(5)],
                    "boundaries": [{"id": f"B{i+1:02}", "from": f"S{i+1:02}", "to": f"S{i+2:02}",
                                    "start_frame": (i + 1) * 13 - 2, "cut_frame": (i + 1) * 13,
                                    "end_frame": (i + 1) * 13 + 6, "execution": {"name": names[i]}}
                                   for i in range(4)]}
        cls.plan_path = cls.root / "plan.json"
        write(cls.plan_path, cls.plan)
        cls.out = cls.root / "review"
        collage_gate3.build_gate3(cls.movie, cls.plan_path, cls.out, full_shots=["S02"], ffmpeg=shutil.which("ffmpeg"))
        cls.evidence = cls.out / "evidence.json"
        cls.data = review.read_json(cls.evidence)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def changed(self, name, data):
        path = self.out / (name + ".json")
        write(path, data)
        return path

    def test_actual_encoded_gate3_roundtrip_keeps_all_native_and_reduced_scopes(self):
        result = review.validate_evidence(self.evidence)
        self.assertEqual(len(result["coverage"]["shots"]), 5)
        self.assertEqual(len(result["coverage"]["showpieces"]), 4)
        self.assertEqual(len(result["coverage"]["timestamp_frames"]), 24)
        self.assertTrue(any(row["role"] == "native_navigation" for row in result["images"]))
        native = {row["frames"][0] for row in result["images"] if row["scope"] == "native"}
        self.assertTrue(set(range(13, 26)) <= native)
        for boundary in self.plan["boundaries"]:
            self.assertTrue(set(range(boundary["start_frame"] - 1, boundary["end_frame"] + 1)) <= native)

    def test_showpiece_or_shot_strip_cannot_be_omitted(self):
        for category in ("showpieces", "shots"):
            data = deepcopy(self.data)
            lost = data["coverage"][category].pop()
            data["images"] = [row for row in data["images"] if row["id"] != lost["image_id"]]
            with self.assertRaisesRegex(ValueError, "cover every"):
                review.validate_evidence(self.changed("missing-" + category, data))

    def test_original_native_navigation_cannot_be_hidden(self):
        data = deepcopy(self.data)
        data["images"] = [row for row in data["images"] if row["role"] != "native_navigation"]
        with self.assertRaisesRegex(ValueError, "Every supplied native navigation"):
            review.validate_evidence(self.changed("missing-navigation", data))

    def test_native_full_boundary_cannot_be_replaced_by_four_thumbnails(self):
        data = deepcopy(self.data)
        native_path = self.out / "native/index.json"
        index = review.read_json(native_path)
        boundary = next(row for row in self.plan["boundaries"] if row["execution"]["name"] == "torn_paper_rip")
        lost = boundary["start_frame"]
        self.assertNotIn(lost, review.showpiece_frames(boundary, self.plan["fps"]))
        index["frames"] = [row for row in index["frames"] if row["frame"] != lost]
        index["extraction"]["selected_frames"] -= 1
        altered_index = self.out / "native/altered-index.json"
        write(altered_index, index)
        for row in data["sources"]:
            if row["role"] == "native_index":
                row.update(path=str(altered_index), sha256=review.digest(altered_index))
        data["coverage"]["native_index_sha256"] = review.digest(altered_index)
        with self.assertRaisesRegex(ValueError, "full boundary windows"):
            review.validate_evidence(self.changed("missing-native-window-frame", data))

    def test_real_source_movie_hash_change_rejects_the_existing_inventory(self):
        data = deepcopy(self.data)
        for row in data["sources"]:
            if row["role"] == "movie":
                row["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "changed evidence"):
            review.validate_evidence(self.changed("wrong-final-movie", data))


if __name__ == "__main__":
    unittest.main()
