"""Actual asset/state coverage, native snapshots, clock and reviewer binding."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import gate1_sheet as gate1
import collage_gate2 as gate2
from build_look_profile import build_profile
from collage_cutouts import process_cutout
from collage_review import validate_evidence
from compositor.collage_looks import PRE_GRADE_MARKER, pregrade_asset
from compositor.renderer import Renderer
from look_profile import load_profile
from tactile_props import build_props


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def asset_record(path, ident, root, kind="cutout"):
    return {"id": ident, "path": path.relative_to(root).as_posix(), "kind": kind, "sha256": sha(path),
        "source": {"kind": "procedural", "creator": "Original local fixture", "locator": "Geometric test artwork authored for this project"},
        "rights": {"status": "owned", "license": "LicenseRef-Original-Test", "attribution": "",
            "allows_derivatives": True, "allows_commercial": True,
            "owned_declaration": "This project authored and owns the exact schematic verification artwork."}}


def scene(profile, *, frames=60, fps=30, cut=None):
    shots = []
    bounds = [(0, frames)] if cut is None else [(0, cut), (cut, frames)]
    for number, (start, end) in enumerate(bounds, 1):
        moving = [{"frame": start, "x": 34}, {"frame": max(start + 1, end - 1), "x": 122}]
        layers = [
            {"id": "world", "kind": "shape", "role": "background", "shape": "rectangle", "size": [180, 110], "x": 80, "y": 45, "z": 0},
            {"id": "mechanism", "kind": "shape", "role": "midground", "shape": "ellipse", "size": [25, 23], "x": 34, "y": 50, "z": -10, "keyframes": moving},
            {"id": "message", "kind": "component", "component": "counter", "role": "foreground", "size": [320, 180], "scale": .4, "x": 80, "y": 40, "z": -20,
             "from": 0, "to": 42, "label": "UNITS", "font_size": 28, "label_size": 14, "start_frame": start, "end_frame": end},
            {"id": "air", "kind": "shape", "role": "atmosphere", "shape": "rectangle", "size": [6, 6], "opacity": 0, "z": -30},
        ]
        shots.append({"id": f"S{number}", "start_frame": start, "end_frame": end, "layers": layers})
    value = {"schema": "mental-world-compositor/1", "width": 160, "height": 90, "fps": str(fps),
             "total_frames": frames, "seed": 17, "look_profile": str(profile), "shots": shots,
             "motion_blur": {"subframes": 3, "shutter": .5}, "transitions": []}
    if cut is not None:
        value["transitions"] = [{"type": "foreground_match_cut", "from": "S1", "to": "S2",
                                  "start_frame": cut, "cut_frame": cut, "end_frame": cut}]
    return value


class CollageGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory(prefix="collage-gate-profiles-")
        cls.addClassCleanup(cls.shared.cleanup)
        root = Path(cls.shared.name)
        cls.profile_path = root / "smooth/look_profile.json"
        cls.cadence_path = root / "cadence/look_profile.json"
        cls.era_path = root / "era/look_profile.json"
        build_profile(output=cls.profile_path, look_preset="parchment_scrapbook")
        build_profile(output=cls.cadence_path, look_preset="parchment_scrapbook", cadence="posterize_12")
        build_profile({"name": "Original gate era test", "fictional": True, "look_preset": "era_split", "cadence": "posterize_12",
            "era_split": {"chapters": [
                {"id": "archive", "start_frame": 0, "preset": "archival_crt", "boundary": None},
                {"id": "present", "start_frame": 6, "preset": "parchment_scrapbook",
                 "boundary": {"from": "S1", "to": "S2", "motivation": "An illustrative archive becomes current evidence"}}]}}, output=cls.era_path)
        cls.profile = load_profile(cls.profile_path)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="collage-gate-case-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def standalone(self, count=1, *, size=(64, 48), opaque=False):
        entries, planned = [], []
        for index in range(count):
            image = Image.new("RGBA", size, (45, 80, 110, 255) if opaque else (0, 0, 0, 0))
            if not opaque:
                draw = ImageDraw.Draw(image)
                draw.rectangle((size[0] // 3, size[1] // 3, size[0] * 2 // 3, size[1] * 4 // 5), fill=(180, 90, 50, 255))
                draw.ellipse((size[0] // 3, 3, size[0] * 2 // 3, size[1] // 2), fill=(180, 90, 50, 160))
            path = self.root / f"asset-{index:03d}.png"; image.save(path)
            identity = f"original-{index:03d}"
            entries.append(asset_record(path, identity, self.root))
            planned.append({"id": identity, "kind": "prop", "status": "completed",
                "source": {"manifest": "assets.json", "asset_id": identity}, "profile_sha256": sha(self.profile_path)})
        write(self.root / "assets.json", {"schema": "mental-world-assets/1", "project_use": "commercial", "assets": entries})
        return self.plan(planned)

    def plan(self, assets):
        path = self.root / "gate1-plan.json"
        write(path, {"schema": gate1.PLAN_SCHEMA, "look_profile": {"path": str(self.profile_path), "sha256": sha(self.profile_path)}, "assets": assets})
        return path

    def package_entry(self, identity, kind, path):
        return {"id": identity, "kind": kind, "status": "completed", "receipt": {"path": str(path), "sha256": sha(path)}}

    def snapshots(self, *, name="gate2", frames=60, fps=30, profile=None, cut=None, landmarks=None, workers=1):
        path = self.root / f"{name}-scene.json"
        source = scene(profile or self.profile_path, frames=frames, fps=fps, cut=cut)
        write(path, source)
        landmark_path = None
        if landmarks is not None:
            landmark_path = self.root / f"{name}-landmarks.json"
            write(landmark_path, {"schema": gate2.LANDMARK_SCHEMA, "scene_sha256": sha(path), "timestamps": landmarks})
        out = self.root / name
        result = gate2.build_gate2(path, out, landmarks=landmark_path, workers=workers, columns=3, rows_per_page=2, tile_width=160, tile_height=90)
        return result, source, path, out

    def test_gate1_native_light_dark_preserve_original_pixels_alpha_and_aspect(self):
        plan = self.standalone(size=(97, 41)); source_path = self.root / "asset-000.png"; original_sha = sha(source_path)
        out = self.root / "gate1"; result = gate1.build_gate1(plan, out)
        inventory = json.loads((out / "asset_inventory.json").read_text())
        with Image.open(source_path) as opened: source = np.asarray(opened)
        panels = [row for row in result["images"] if row["scope"] == "native"]
        self.assertEqual(len(panels), 2)
        actual = {}
        for row in panels:
            with Image.open(out / row["file"]) as image:
                self.assertEqual(image.size, (97, 41)); actual[row["variant"]] = np.asarray(image)
            np.testing.assert_array_equal(actual[row["variant"]][source[..., 3] == 255], source[..., :3][source[..., 3] == 255])
        self.assertGreater(np.mean(actual["light"][source[..., 3] == 0]), np.mean(actual["dark"][source[..., 3] == 0]) + 100)
        y, x = np.argwhere(source[..., 3] == 160)[0]
        # The two composites differ only by checker contribution here. Squared
        # source alpha or a preparation grade would violate this difference.
        colours = result["metadata"]["checker_colours"]
        parity = ((x // 16) + (y // 16)) % 2
        expected = (np.array(colours["light"][parity]) - np.array(colours["dark"][parity])) * (1 - 160 / 255)
        np.testing.assert_allclose(actual["light"][y, x].astype(float) - actual["dark"][y, x], expected, atol=1)
        self.assertEqual(inventory["assets"][0]["alpha"]["alpha_sha256"], hashlib.sha256(source[..., 3].tobytes()).hexdigest())
        self.assertEqual(sha(source_path), original_sha)
        self.assertEqual(validate_evidence(out / "evidence.json")["gate"], "gate1")

    def test_gate1_paginates_every_asset_without_image_cap_or_sheet_only_claim(self):
        plan = self.standalone(13); out = self.root / "gate1"
        result = gate1.build_gate1(plan, out, columns=2, rows_per_page=2, tile_width=120, tile_height=80)
        native = [row for row in result["images"] if row["scope"] == "native"]
        sheets = [row for row in result["images"] if row["scope"] == "reduced_sheet"]
        self.assertEqual(len(native), 26); self.assertEqual(len(sheets), 7)
        self.assertEqual({cell["image_id"] for page in sheets for cell in page["cells"]}, {row["id"] for row in native})
        self.assertEqual(len(result["coverage"]["assets"]), 13)
        self.assertEqual(result["status"], "generated_review_required")
        self.assertEqual(result["metadata"]["inspection"], "unperformed")
        validate_evidence(out / "evidence.json")

    def test_gate1_real_cutout_and_tactile_receipts_expand_all_prepared_outputs(self):
        self.standalone(); manifest = self.root / "assets.json"
        cut = self.root / "cut"; props = self.root / "props"
        cut_report = process_cutout({"manifest": manifest, "asset_id": "original-000"}, cut, self.profile_path)
        prop_report = build_props(self.profile_path, props, [{"id": "frame", "kind": "museum_frame", "size": [128, 96]},
            {"id": "fold", "kind": "crumple_sprites", "size": [96, 96], "states": 4}])
        plan = self.plan([self.package_entry("hero", "cutout", cut / "provenance.json"), self.package_entry("objects", "prop", props / "props.json")])
        out = self.root / "gate1"; result = gate1.build_gate1(plan, out)
        expected = {"hero/" + name for name in cut_report["outputs"] if name not in {"checkerboard.png", "mask.png"}}
        expected.update("objects/" + row["path"] for job in prop_report["jobs"] for row in job["outputs"])
        self.assertEqual({row["id"] for row in result["coverage"]["assets"]}, expected)
        self.assertTrue(result["metadata"]["verified_auxiliary_exclusions"])
        validate_evidence(out / "evidence.json")

    def test_gate1_puppet_includes_every_real_part_and_sequence_state(self):
        self.standalone(size=(64, 48))
        directory = self.root / "puppet"
        process_cutout({"manifest": self.root / "assets.json", "asset_id": "original-000"}, directory, self.profile_path,
            mode="puppet_parts", erode_px=0, feather_px=0,
            parts=[{"id": "body", "part": "torso", "polygon": [[15, 20], [48, 20], [48, 45], [15, 45]], "pivot": [32, 30]},
                   {"id": "head", "part": "head", "polygon": [[15, 0], [48, 0], [48, 24], [15, 24]], "pivot": [32, 20], "parent": "body"}],
            animation={"kind": "two_step", "fps": 12, "duration_seconds": .5})
        plan = self.plan([self.package_entry("puppet", "cutout", directory / "provenance.json")])
        out = self.root / "gate1"; result = gate1.build_gate1(plan, out)
        ids = {row["id"] for row in result["coverage"]["assets"]}
        self.assertEqual(len([value for value in ids if "/puppet_frames/" in value]), 6)
        self.assertEqual(len([value for value in ids if "/parts/" in value]), 2)
        validate_evidence(out / "evidence.json")

    def test_gate1_opaque_and_rectangular_support_are_warnings_never_approval(self):
        plan = self.standalone(opaque=True); result = gate1.build_gate1(plan, self.root / "opaque")
        self.assertEqual(result["metadata"]["warnings"][0]["code"], "fully_opaque_rectangle")
        self.assertNotIn("quality_pass", result); self.assertEqual(result["status"], "generated_review_required")
        image = Image.new("RGBA", (64, 48)); ImageDraw.Draw(image).rectangle((12, 10, 50, 40), fill=(40, 70, 90, 255))
        image.save(self.root / "asset-000.png")
        document = json.loads((self.root / "assets.json").read_text()); document["assets"][0]["sha256"] = sha(self.root / "asset-000.png"); write(self.root / "assets.json", document)
        result = gate1.build_gate1(plan, self.root / "rectangle")
        self.assertEqual(result["metadata"]["warnings"][0]["code"], "rectangular_alpha_support")

    def test_gate1_refuses_uncompleted_or_duplicate_or_omitted_package_outputs(self):
        plan = self.standalone(); original = json.loads(plan.read_text())
        for change in (lambda p: p["assets"][0].update(status="planned"), lambda p: p["assets"].append(deepcopy(p["assets"][0]))):
            value = deepcopy(original); change(value); write(plan, value)
            with self.assertRaises(ValueError): gate1.build_gate1(plan, self.root / "bad")
        write(plan, original)
        directory = self.root / "cut"
        process_cutout({"manifest": self.root / "assets.json", "asset_id": "original-000"}, directory, self.profile_path)
        receipt = directory / "provenance.json"; data = json.loads(receipt.read_text()); data["outputs"].pop("drop_shadow.png"); write(receipt, data)
        plan = self.plan([self.package_entry("hero", "cutout", receipt)])
        with self.assertRaisesRegex(ValueError, "every actual prepared"): gate1.build_gate1(plan, self.root / "omission")

    def test_gate1_checks_actual_asset_receipt_and_profile_hashes_before_publish(self):
        plan = self.standalone(); original = json.loads(plan.read_text())
        changed = deepcopy(original); changed["look_profile"]["sha256"] = "a" * 64; write(plan, changed)
        with self.assertRaisesRegex(ValueError, "SHA-256"): gate1.build_gate1(plan, self.root / "bad-profile")
        write(plan, original); (self.root / "asset-000.png").write_bytes(b"changed source")
        with self.assertRaises(ValueError): gate1.build_gate1(plan, self.root / "bad-asset")
        self.assertFalse((self.root / "bad-asset").exists())

    def test_gate1_package_cannot_claim_another_profile_or_raster_shape(self):
        self.standalone(); directory = self.root / "cut"
        process_cutout({"manifest": self.root / "assets.json", "asset_id": "original-000"}, directory, self.profile_path)
        receipt = directory / "provenance.json"; original = json.loads(receipt.read_text())
        for label, change in [("profile", lambda d: d["profile"].update(profile_sha256="b" * 64)),
                              ("size", lambda d: d["outputs"]["cutout.png"].update(dimensions=[1, 1]))]:
            value = deepcopy(original); change(value); write(receipt, value)
            plan = self.plan([self.package_entry("hero", "cutout", receipt)])
            with self.subTest(label=label), self.assertRaises(ValueError): gate1.build_gate1(plan, self.root / label)

    def test_gate1_validates_pregrade_pixels_without_applying_another_grade(self):
        plan = self.standalone(); path = self.root / "asset-000.png"
        with Image.open(path) as original: prepared, _ = pregrade_asset(original.convert("RGBA"), self.profile)
        chunks = PngInfo(); chunks.add_text(PRE_GRADE_MARKER, prepared.info[PRE_GRADE_MARKER]); prepared.save(path, pnginfo=chunks)
        manifest = json.loads((self.root / "assets.json").read_text()); manifest["assets"][0]["sha256"] = sha(path); write(self.root / "assets.json", manifest)
        result = gate1.build_gate1(plan, self.root / "good")
        inventory = json.loads((self.root / "good/asset_inventory.json").read_text())
        self.assertTrue(inventory["assets"][0]["pregrade_receipt_verified"])
        before = np.asarray(prepared); row = next(row for row in result["images"] if row.get("variant") == "light")
        with Image.open(self.root / "good" / row["file"]) as view:
            np.testing.assert_array_equal(np.asarray(view)[before[..., 3] == 255], before[..., :3][before[..., 3] == 255])
        prepared.putpixel((30, 30), (1, 2, 3, 255)); prepared.save(path, pnginfo=chunks)
        manifest["assets"][0]["sha256"] = sha(path); write(self.root / "assets.json", manifest)
        with self.assertRaisesRegex(ValueError, "receipt"): gate1.build_gate1(plan, self.root / "stale")

    def test_gate1_rechecks_sources_and_does_not_publish_on_mutation(self):
        plan = self.standalone(); source = self.root / "asset-000.png"; original = gate1.record_image
        changed = False
        def mutate(*args, **kwargs):
            nonlocal changed
            result = original(*args, **kwargs)
            if not changed:
                source.write_bytes(b"changed during generation"); changed = True
            return result
        out = self.root / "mutation"
        with patch.object(gate1, "record_image", side_effect=mutate), self.assertRaisesRegex(ValueError, "SHA-256"):
            gate1.build_gate1(plan, out)
        self.assertFalse(out.exists())

    def test_gate1_preserves_existing_output_and_rejects_symlinks(self):
        plan = self.standalone(); out = self.root / "existing"; out.mkdir(); (out / "keep").write_text("preserve")
        with self.assertRaisesRegex(ValueError, "preserved"): gate1.build_gate1(plan, out)
        self.assertEqual((out / "keep").read_text(), "preserve")
        link = self.root / "plan-link.json"; link.symlink_to(plan)
        with self.assertRaisesRegex(ValueError, "nonsymlink"): gate1.build_gate1(link, self.root / "link")

    def test_gate1_reviewer_detects_removed_native_asset_or_changed_sheet(self):
        plan = self.standalone(2); out = self.root / "gate1"; gate1.build_gate1(plan, out)
        manifest = out / "evidence.json"; original = json.loads(manifest.read_text())
        value = deepcopy(original); removed = value["coverage"]["assets"].pop()
        value["images"] = [row for row in value["images"] if row.get("asset_id") != removed["id"] and row["scope"] != "reduced_sheet"]
        write(manifest, value)
        with self.assertRaises(ValueError): validate_evidence(manifest)
        write(manifest, original); sheet = next(row for row in original["images"] if row["scope"] == "reduced_sheet")
        (out / sheet["file"]).write_bytes(b"different supplied sheet")
        with self.assertRaises(ValueError): validate_evidence(manifest)

    def test_gate1_cli_emits_real_complete_evidence(self):
        plan = self.standalone(); out = self.root / "cli"
        command = [sys.executable, str(SCRIPTS / "gate1_sheet.py"), str(plan), "--out", str(out), "--columns", "1", "--rows-per-page", "1"]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["images"], 4)
        validate_evidence(out / "evidence.json")

    def test_gate2_selection_has_exact_distinct_count_and_all_short_frames(self):
        for total in (1, 2, 23, 24, 25, 301, 30000):
            frames = gate2.select_frames(total)
            self.assertEqual(len(frames), min(24, total)); self.assertEqual(frames, sorted(set(frames)))
            self.assertEqual(frames[0], 0); self.assertEqual(frames[-1], total - 1)
            if total <= 24: self.assertEqual(frames, list(range(total)))
        self.assertTrue({2, 3, 108}.issubset(gate2.select_frames(301, [2, 3, 108])))
        for total, values in ((False, []), (0, []), (50, [True]), (50, [50]), (50, [1, 1]), (50, list(range(25)))):
            with self.subTest(total=total, values=values), self.assertRaises(ValueError): gate2.select_frames(total, values)

    def test_gate2_renders_real_24_native_finished_frames_with_reviewer_binding(self):
        report, source, path, out = self.snapshots(frames=60)
        rows = [row for row in report["images"] if row["scope"] == "native"]
        self.assertEqual(len(rows), 24); self.assertEqual(len(list((out / "frames").glob("*.png"))), 24)
        self.assertFalse(list(out.rglob("*.mp4")))
        renderer = Renderer(source, path.parent)
        for row in (rows[0], rows[11], rows[-1]):
            expected = renderer.render(row["frames"][0])
            with Image.open(out / row["file"]) as actual:
                self.assertEqual(actual.size, (160, 90)); self.assertEqual(actual.tobytes(), expected.tobytes())
        self.assertEqual(report["metadata"]["inspection"], "unperformed")
        verified = validate_evidence(out / "evidence.json")
        self.assertEqual(verified["coverage"]["timestamp_frames"], gate2.select_frames(60))

    def test_gate2_authored_risk_frames_are_scene_bound_and_preserved(self):
        risks = [{"frame": 1, "reason": "Inspect initial nib contact", "shot_id": "S1"},
                 {"frame": 48, "reason": "Inspect settled numeral baseline", "shot_id": "S1"}]
        report, _, _, out = self.snapshots(frames=61, landmarks=risks)
        self.assertTrue({1, 48}.issubset(report["coverage"]["timestamp_frames"]))
        selection = {row["frame"]: row for row in report["metadata"]["selection"]}
        self.assertEqual(selection[1]["basis"], "authored_risk"); self.assertEqual(selection[48]["authored"], risks[1])
        validate_evidence(out / "evidence.json")

    def test_gate2_cadence_holds_finished_pixels_and_forces_cut_update(self):
        report, _, _, out = self.snapshots(frames=12, cut=6, profile=self.cadence_path)
        rows = {row["frames"][0]: row for row in report["images"] if row["scope"] == "native"}
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[0]["sha256"], rows[1]["sha256"])
        self.assertEqual(rows[1]["sha256"], rows[2]["sha256"])
        evidence = {row["frame"]: row["evidence"] for row in report["metadata"]["rendered_frames"]}
        self.assertEqual(evidence[2]["cadence"]["source_frame"], 0)
        self.assertEqual(evidence[6]["cadence"]["source_frame"], 6)
        self.assertTrue(evidence[6]["cadence"]["finishing_applied"])
        validate_evidence(out / "evidence.json")

    def test_gate2_actual_era_finish_and_source_clock_change_at_authored_cut(self):
        report, _, _, out = self.snapshots(frames=12, cut=6, profile=self.era_path)
        evidence = {row["frame"]: row["evidence"] for row in report["metadata"]["rendered_frames"]}
        self.assertEqual(evidence[5]["active_look"]["chapter"], "archive")
        self.assertEqual(evidence[6]["active_look"]["chapter"], "present")
        self.assertEqual(evidence[6]["source_frame"], 6)
        validate_evidence(out / "evidence.json")

    def test_gate2_parallel_and_serial_use_the_same_actual_finished_rasters(self):
        serial, source, _, first = self.snapshots(name="serial", frames=4)
        parallel, _, _, second = self.snapshots(name="parallel", frames=4, workers=2)
        serial_rows = [row["sha256"] for row in serial["images"] if row["scope"] == "native"]
        parallel_rows = [row["sha256"] for row in parallel["images"] if row["scope"] == "native"]
        self.assertEqual(serial_rows, parallel_rows)
        validate_evidence(first / "evidence.json"); validate_evidence(second / "evidence.json")

    def test_gate2_fractional_fps_uses_exact_frame_times(self):
        report, _, _, out = self.snapshots(frames=3, fps="30000/1001")
        self.assertEqual(report["coverage"]["fps"], "30000/1001")
        self.assertEqual(report["metadata"]["selection"][1]["time_seconds_exact"], "1001/30000")
        validate_evidence(out / "evidence.json")

    def test_gate2_rejects_wrong_scene_or_outside_shot_landmarks(self):
        path = self.root / "scene.json"; write(path, scene(self.profile_path, frames=8, cut=4))
        landmarks = self.root / "landmarks.json"
        baseline = {"schema": gate2.LANDMARK_SCHEMA, "scene_sha256": sha(path), "timestamps": [{"frame": 2, "reason": "Check contact", "shot_id": "S1"}]}
        changes = [lambda d: d.update(scene_sha256="a" * 64), lambda d: d["timestamps"][0].update(shot_id="S2"),
                   lambda d: d["timestamps"][0].update(reason=""), lambda d: d["timestamps"].append(deepcopy(d["timestamps"][0]))]
        for change in changes:
            value = deepcopy(baseline); change(value); write(landmarks, value)
            with self.assertRaises(ValueError): gate2.build_gate2(path, self.root / "bad", landmarks=landmarks)
        self.assertFalse((self.root / "bad").exists())

    def test_gate2_detects_scene_mutation_during_real_render_and_preserves_old_output(self):
        path = self.root / "scene.json"; value = scene(self.profile_path, frames=3); write(path, value)
        original = gate2.write_rendered_frame; mutated = False
        def mutate(*args, **kwargs):
            nonlocal mutated
            row = original(*args, **kwargs)
            if not mutated:
                changed = deepcopy(value); changed["seed"] = 91; write(path, changed); mutated = True
            return row
        out = self.root / "changed"
        with patch.object(gate2, "write_rendered_frame", side_effect=mutate), self.assertRaisesRegex(ValueError, "changed"):
            gate2.build_gate2(path, out)
        self.assertFalse(out.exists())
        out.mkdir(); (out / "keep").write_text("preserve")
        with self.assertRaisesRegex(ValueError, "preserved"): gate2.build_gate2(path, out)
        self.assertEqual((out / "keep").read_text(), "preserve")

    def test_gate2_reviewer_cannot_accept_changed_pixels_or_omitted_timestamp(self):
        report, _, _, out = self.snapshots(frames=3)
        manifest = out / "evidence.json"; value = deepcopy(report)
        value["coverage"]["timestamp_frames"].pop(); value["coverage"]["native_image_ids"].pop()
        value["images"] = [row for row in value["images"] if row["frames"] != [2] and row["scope"] != "reduced_sheet"]
        write(manifest, value)
        with self.assertRaises(ValueError): validate_evidence(manifest)
        write(manifest, report); native = next(row for row in report["images"] if row["scope"] == "native")
        (out / native["file"]).write_bytes(b"changed actual frame")
        with self.assertRaises(ValueError): validate_evidence(manifest)

    def test_gate2_refuses_to_invent_a_profile_for_legacy_scene(self):
        value = scene(self.profile_path, frames=3); value.pop("look_profile")
        value["shots"][0]["layers"][2] = {"id": "message", "kind": "shape", "role": "foreground", "shape": "rectangle", "size": [40, 30], "x": 80, "y": 40, "z": -20}
        # Existing Renderer behavior is still available and unchanged.
        self.assertEqual(Renderer(value, self.root).render(0).size, (160, 90))
        path = self.root / "legacy.json"; write(path, value)
        with self.assertRaisesRegex(ValueError, "actual validated look_profile"):
            gate2.build_gate2(path, self.root / "no-profile")

    def test_gate2_cli_emits_all_frames_of_a_short_scene(self):
        path = self.root / "scene.json"; write(path, scene(self.profile_path, frames=3))
        out = self.root / "cli"
        result = subprocess.run([sys.executable, str(SCRIPTS / "collage_gate2.py"), str(path), "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["timestamps"], 3)
        validate_evidence(out / "evidence.json")

    def test_input_json_does_not_silently_accept_duplicate_or_nonfinite_fields(self):
        path = self.root / "bad.json"
        path.write_text('{"schema":"one","schema":"two"}')
        with self.assertRaisesRegex(ValueError, "repeats"): gate1.read_json(path)
        path.write_text('{"number":NaN}')
        with self.assertRaises(ValueError): gate1.read_json(path)


if __name__ == "__main__":
    unittest.main()
