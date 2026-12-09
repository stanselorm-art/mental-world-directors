"""Actual encoded-film warnings, exact source receipts and narrow layout rules.

The intentionally deficient fixtures test detection/integrity, not art quality.
No network, generator, optional Node runtime or new dependency is required.
"""
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import collage_triage as collage
import quality_triage as triage
from compositor.cli import render_project
from compositor.physical_motion import prepare_scene
from quality_metrics import motion_difference
from test_shot_design import manifest as design_fixture

FFMPEG = shutil.which("ffmpeg")
FONT = ROOT / "scripts/compositor/examples/assets/DejaVuSans.ttf"


def plan(total=30, fps=5):
    data = design_fixture()
    data.update(fps=fps, total_frames=total, expected_shots=1)
    data["shots"] = data["shots"][:1]
    data["shots"][0].update(start_frame=0, end_frame=total)
    data["boundaries"], data["read_holds"] = [], []
    return data


def scene(font):
    layers = [
        {"id": "backdrop", "role": "background", "kind": "shape", "shape": "rectangle", "size": [320, 180],
         "box": [0, 0, 319, 179], "fill": "#eeeeee", "x": 160, "y": 90},
        {"id": "card", "role": "midground", "kind": "shape", "size": [236, 100], "x": 168, "y": 91,
         "primitives": [{"shape": "rectangle", "box": [0, 0, 235, 99], "fill": "#fafafa"},
                        {"shape": "rectangle", "box": [0, 0, 7, 99], "fill": "#146882"}]},
        {"id": "pill", "role": "foreground", "kind": "shape", "size": [80, 22], "x": 55, "y": 20,
         "shape": "rounded_rectangle", "box": [0, 0, 79, 21], "radius": 11, "fill": "#146882"},
        {"id": "wall", "role": "foreground", "kind": "text", "size": [218, 80], "x": 172, "y": 92,
         "font": str(font), "font_size": 14, "padding": 3, "color": "#202020",
         "text": "This card carries a complete sentence. Another sentence makes the paragraph longer."},
        {"id": "footer", "role": "foreground", "kind": "text", "size": [276, 20], "x": 160, "y": 167,
         "font": str(font), "font_size": 10, "padding": 1, "color": "#202020", "text": "Source: diagnostic fixture only"},
        {"id": "air", "role": "atmosphere", "kind": "shape", "size": [2, 2], "opacity": 0, "fill": "#000000"},
    ]
    return {"schema": "mental-world-compositor/1", "width": 320, "height": 180, "fps": 5,
            "total_frames": 30, "seed": 17, "background": "#eeeeee", "transitions": [],
            "motion_blur": {"subframes": 1, "shutter": .5},
            "finishing": {"grain": {"strength": 0}, "vignette": {"strength": 0},
                          "bloom": {"strength": 0}, "halation": {"strength": 0}, "sharpen": {"percent": 0}},
            "shots": [{"id": "S01", "start_frame": 0, "end_frame": 30, "hero_layer": "card", "layers": layers}]}


class TailAndSourceMathTests(unittest.TestCase):
    def tail(self, arrays):
        shot = {"start_frame": 0, "end_frame": len(arrays)}
        meter = collage.TailMotion(shot, Fraction(10), .003)
        previous = None
        for frame, rgb in enumerate(arrays):
            meter.observe(frame, rgb, previous is not None and np.array_equal(rgb, previous))
            previous = rgb
        result = meter.result()
        self.assertIsNone(meter.anchor)
        self.assertIsNone(meter.previous)
        return result

    def test_signature_matches_existing_noise_resistant_metric(self):
        rng = np.random.default_rng(21)
        a = rng.integers(0, 256, (180, 320, 3), dtype=np.uint8)
        b = np.roll(a, 2, axis=1)
        difference = float(np.mean(np.abs(collage.structural_signature(a)-collage.structural_signature(b)), dtype=np.float64))
        self.assertAlmostEqual(difference, motion_difference(a, b), places=7)

    def test_last_40_percent_rounding_single_frame_and_incomplete_observation(self):
        result = self.tail([np.zeros((40, 64, 3), np.uint8) for _ in range(13)])
        self.assertEqual((result["start_frame"], result["end_frame_exclusive"], result["frame_count"]), (7, 13, 6))
        self.assertTrue(result["exactly_static"])
        one = self.tail([np.zeros((40, 64, 3), np.uint8)])
        self.assertEqual(one["status"], "unverified")
        self.assertFalse(one["structurally_static"])
        incomplete = collage.TailMotion({"start_frame": 0, "end_frame": 10}, Fraction(10), .003)
        with self.assertRaisesRegex(ValueError, "full shot tail"):
            incomplete.result()

    def test_cumulative_anchor_catches_slow_motion_that_pair_threshold_misses(self):
        arrays = [np.full((40, 64, 3), 100 + i//2, np.uint8) for i in range(50)]
        # Alternate one-code-value changes are individually below 0.003 only
        # after averaging the changed half of the image, but accumulate.
        for image in arrays:
            image[:, 32:] = 100
        result = self.tail(arrays)
        self.assertLess(result["maximum_difference"], .003)
        self.assertGreater(result["maximum_anchor_difference"], .003)
        self.assertFalse(result["structurally_static"])

    def test_all_authored_text_is_checked_even_if_not_visible_at_sample(self):
        value = scene(FONT)
        value["shots"][0]["layers"][3]["opacity"] = 0
        report = collage.inspect_layout({"scene": value})
        wall = next(w for w in report["warnings"] if w["code"] == "multi_sentence_text_wall")
        self.assertEqual(wall["source_visible_sample_frames"], [])
        self.assertIn("not pixel", wall["basis"])
        self.assertTrue(any(l["layer_id"] == "wall" for l in report["shots"][0]["uninspected_layers"]))

    def test_geometry_kicker_and_line_sidebar_need_no_violation_labels(self):
        value = scene(FONT)
        layers = value["shots"][0]["layers"]
        layers[1]["primitives"][1] = {"shape": "line", "points": [[3, 0], [3, 99]], "stroke_width": 6, "fill": "#146882"}
        layers[2]["shape"] = "ellipse"  # no pill heuristic for circles
        layers.extend([
            {"id": "small-label", "role": "foreground", "kind": "text", "size": [110, 16], "x": 170, "y": 20,
             "font": str(FONT), "font_size": 10, "text": "ISSUE TWO"},
            {"id": "big-headline", "role": "foreground", "kind": "text", "size": [180, 30], "x": 170, "y": 45,
             "font": str(FONT), "font_size": 22, "text": "The cost"}])
        warnings = collage.inspect_layout({"scene": value})["warnings"]
        self.assertTrue(any(w["code"] == "boxed_ui_side_border" and w["layer_id"] == "card" for w in warnings))
        kicker = [w for w in warnings if w["code"] == "pill_or_kicker_badge"]
        self.assertEqual({w["layer_id"] for w in kicker}, {"small-label"})
        self.assertEqual(kicker[0]["headline_layer"], "big-headline")

    def test_projected_source_motion_includes_camera_and_layer_hold_is_scoped(self):
        value = scene(FONT)
        shot = value["shots"][0]
        shot["camera"] = {"keyframes": [{"frame": 0, "x": 0}, {"frame": 29, "x": 12}], "easing": "linear"}
        shot["layers"][1]["physical_motion"] = {"preset": "rise_snap", "start_frame": 0, "settle_frame": 5,
            "residual": {"kind": "dramatic_hold", "end_frame": 29, "reason": "Pause on this single explanatory card while the camera moves"}}
        report = collage.inspect_layout({"scene": prepare_scene(value)})
        card = next(row for row in report["shots"][0]["source_tail_motion"]["layers"] if row["layer_id"] == "card")
        self.assertTrue(card["full_tail_frame_coverage"])
        self.assertTrue(card["projected_motion_detected"])
        self.assertGreater(card["maximum_corner_displacement_px"], 1)
        self.assertEqual(report["dramatic_holds"][0]["end_frame"], 30)
        self.assertIn("This layer only", report["dramatic_holds"][0]["scope"])


@unittest.skipUnless(FFMPEG and FONT.is_file(), "Existing local FFmpeg and bundled licensed diagnostic font are required")
class EncodedCollageTriageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="collage triage-")
        cls.root = Path(cls.temp.name)
        shutil.copyfile(FONT, cls.root / "font.ttf")
        cls.scene = scene(cls.root / "font.ttf")
        cls.scene_path = cls.root / "scene.json"
        cls.scene_path.write_text(json.dumps(cls.scene))
        cls.plan = plan()
        cls.plan_path = cls.root / "plan.json"
        cls.plan_path.write_text(json.dumps(cls.plan))
        with redirect_stdout(io.StringIO()):
            cls.render = render_project(cls.scene_path, cls.root / "render", encode_video=True, ffmpeg=FFMPEG)
        cls.movie = Path(cls.render["encode"]["path"])
        cls.receipt_path = cls.root / "render/checkpoint.json"
        cls.report = triage.quality_triage(cls.movie, cls.plan_path, cls.root / "report.json", ffmpeg=FFMPEG,
                                         scene=cls.scene_path, render_manifest=cls.receipt_path)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def evidence(self, scene_path=None, receipt=None, movie=None, encode=None):
        target = movie or self.movie
        return collage.load_scene_evidence(scene_path or self.scene_path, receipt or self.receipt_path, encode,
            video=target, movie_hash=triage.digest(target), plan=self.plan, size=(320, 180), fps=Fraction(5))

    def test_actual_compositor_receipt_exposes_all_six_patterns_without_self_tags(self):
        self.assertEqual(self.report["scene_evidence"]["status"], "source_chain_hash_verified")
        expected = {"boxed_ui_side_border", "pill_or_kicker_badge", "multi_sentence_text_wall",
                    "source_footer_strip", "flat_untextured_background", "static_hold_over_four_seconds"}
        self.assertTrue(expected <= {w["code"] for w in self.report["warnings"]})
        self.assertIn("last_40_percent_static", {w["code"] for w in self.report["warnings"]})
        self.assertIsNone(self.report["quality_pass"])
        self.assertEqual(self.report["existing_final_gates"], "not_run_or_overridden_by_triage")
        self.assertEqual(self.report["decode"]["decoded_frames"], 30)
        self.assertEqual(self.report["shots"][0]["tail_motion"]["frame_count"], 12)
        self.assertEqual(self.report["scene_evidence"]["assets_verified"], 1)

    def test_pipeline_separate_encode_receipt_binds_exact_checkpoint(self):
        picture = deepcopy(self.render)
        picture.pop("encode")
        checkpoint = self.root / "picture-only-checkpoint.json"
        checkpoint.write_text(json.dumps(picture))
        encoded = {**self.render["encode"], "picture_checkpoint_sha256": triage.digest(checkpoint)}
        path = self.root / "finish-encode.json"; path.write_text(json.dumps(encoded))
        self.assertEqual(self.evidence(receipt=checkpoint, encode=path)["status"], "source_chain_hash_verified")
        encoded["picture_checkpoint_sha256"] = "0"*64
        path.write_text(json.dumps(encoded))
        with self.assertRaisesRegex(ValueError, "exact picture checkpoint"):
            self.evidence(receipt=checkpoint, encode=path)

    def test_different_path_cannot_claim_exact_movie_source_chain_even_with_identical_bytes(self):
        other = self.root / "same-bytes-different-movie.mp4"
        shutil.copyfile(self.movie, other)
        with self.assertRaisesRegex(ValueError, "different movie path"):
            self.evidence(movie=other)
        other_scene = self.root / "same-scene-elsewhere.json"
        shutil.copyfile(self.scene_path, other_scene)
        with self.assertRaisesRegex(ValueError, "different scene path"):
            self.evidence(scene_path=other_scene)

    def test_changed_scene_asset_receipt_clock_and_incomplete_frame_inventory_are_rejected(self):
        def omit_font(r):
            r["inputs"]["assets"] = {}
            r["fingerprint"] = hashlib.sha256(json.dumps(r["inputs"], sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
        for index, (change, message) in enumerate([
            (lambda r: r.update(fingerprint="0"*64), "fingerprint"),
            (lambda r: r.update(status="incomplete"), "complete native"),
            (lambda r: r.update(fps="6"), "geometry or clock"),
            (lambda r: r["frames"].pop("29"), "every native"),
            (lambda r: r["encode"].update(sha256="0"*64), "actual current movie"),
            (omit_font, "inventory differs"),
        ]):
            value = deepcopy(self.render); change(value)
            path = self.root / f"bad-receipt-{index}.json"; path.write_text(json.dumps(value))
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, message):
                self.evidence(receipt=path)
        altered = deepcopy(self.scene); altered["shots"][0]["layers"][3]["text"] = "Changed wording"
        self.scene_path.write_text(json.dumps(altered))
        try:
            with self.assertRaisesRegex(ValueError, "immutable input scene"):
                self.evidence()
        finally:
            self.scene_path.write_text(json.dumps(self.scene))
        font = self.root / "font.ttf"; original = font.read_bytes()
        font.write_bytes(original + b"changed")
        try:
            with self.assertRaisesRegex(ValueError, "asset changed"):
                self.evidence()
        finally:
            font.write_bytes(original)

    def test_scene_inputs_are_rechecked_after_decode_before_report_publication(self):
        original = triage._analyse
        def changed(*args, **kwargs):
            result = original(*args, **kwargs)
            self.scene_path.write_text(json.dumps({**self.scene, "seed": 83}))
            return result
        output = self.root / "source-change.json"
        try:
            with patch.object(triage, "_analyse", side_effect=changed), self.assertRaisesRegex(ValueError, "evidence changed during triage"):
                triage.quality_triage(self.movie, self.plan_path, output, ffmpeg=FFMPEG,
                                     scene=self.scene_path, render_manifest=self.receipt_path)
        finally:
            self.scene_path.write_text(json.dumps(self.scene))
        self.assertFalse(output.exists())

    def test_no_source_inventory_remains_unverified_and_requires_complete_optional_pair(self):
        result = triage.quality_triage(self.movie, self.plan_path, self.root / "legacy-no-source.json", ffmpeg=FFMPEG)
        self.assertEqual(result["scene_evidence"]["status"], "unverified")
        self.assertEqual(result["annotated_checks"]["collage_layout"]["status"], "unverified")
        self.assertNotIn("boxed_ui_side_border", {w["code"] for w in result["warnings"]})
        with self.assertRaisesRegex(ValueError, "both scene and render_manifest"):
            collage.load_scene_evidence(self.scene_path, None, None, video=self.movie,
                movie_hash=triage.digest(self.movie), plan=self.plan, size=(320,180), fps=Fraction(5))

    def test_reasoned_exact_tail_hold_only_suppresses_the_new_tail_warning(self):
        annotations = {"schema": triage.ANNOTATIONS_SCHEMA, "video_sha256": triage.digest(self.movie),
            "plan_sha256": triage.plan_digest(self.plan), "fps": "5", "total_frames": 30,
            "dramatic_holds": [{"id": "specific-pause", "shot_id": "S01", "start_frame": 18, "end_frame": 30,
                                "reason": "Leave the just-disclosed diagnostic conclusion still for the final phrase"}]}
        path = self.root / "hold-annotations.json"; path.write_text(json.dumps(annotations))
        result = triage.quality_triage(self.movie, self.plan_path, self.root / "hold.json", annotations=path, ffmpeg=FFMPEG)
        codes = {w["code"] for w in result["warnings"]}
        self.assertNotIn("last_40_percent_static", codes)
        self.assertIn("static_hold_over_four_seconds", codes)
        self.assertIn("structurally_frozen_run", codes)
        self.assertEqual(result["shots"][0]["tail_motion"]["dramatic_hold"]["status"], "authored_exception_requires_review")
        self.assertIsNone(result["quality_pass"])
        for index, change in enumerate([
            lambda d: d["dramatic_holds"][0].update(reason="  "),
            lambda d: d["dramatic_holds"][0].update(shot_id="S02"),
            lambda d: d["dramatic_holds"][0].update(end_frame=31),
            lambda d: d["dramatic_holds"][0].update(start_frame=True),
        ]):
            data = deepcopy(annotations); change(data); path.write_text(json.dumps(data))
            with self.subTest(index=index), self.assertRaises(ValueError):
                triage._annotations(path, triage.digest(self.movie), triage.plan_digest(self.plan), Fraction(5), self.plan, (320,180))
        short = deepcopy(annotations); short["dramatic_holds"][0]["end_frame"] = 29
        tail = deepcopy(self.report["shots"])
        warnings = collage.motion_findings(tail, short["dramatic_holds"], fps=Fraction(5), flat_threshold=.2, long_hold_seconds=4)
        self.assertIn("last_40_percent_static", {w["code"] for w in warnings})

    def test_real_encoded_grain_only_tail_warns_while_structural_drift_does_not(self):
        reports = {}
        for mode in ("grain", "drift"):
            directory = self.root / mode; directory.mkdir()
            for frame in range(30):
                rng = np.random.default_rng(frame)
                array = np.clip(180 + rng.integers(-2, 3, (180,320,3)), 0, 255).astype(np.uint8)
                image = Image.fromarray(array)
                x = 80 + (frame*5 if mode == "drift" else min(frame, 10)*5)
                ImageDraw.Draw(image).rectangle((x, 25, x+50, 154), fill=(20,40,60))
                image.save(directory / f"{frame:03}.png")
            movie = directory / "film.mkv"
            subprocess.run([FFMPEG, "-v", "error", "-threads", "1", "-framerate", "5", "-i", str(directory / "%03d.png"),
                "-fps_mode", "passthrough", "-c:v", "ffv1", "-pix_fmt", "bgr0", "-threads:v", "1", str(movie)],
                capture_output=True, check=True, timeout=30)
            reports[mode] = triage.quality_triage(movie, self.plan_path, directory / "triage.json", ffmpeg=FFMPEG)
        grain = reports["grain"]["shots"][0]["tail_motion"]
        self.assertEqual(grain["identical_pairs"], 0)
        self.assertFalse(grain["exactly_static"])
        self.assertTrue(grain["structurally_static"])
        self.assertIn("last_40_percent_static", {w["code"] for w in reports["grain"]["warnings"]})
        self.assertFalse(reports["drift"]["shots"][0]["tail_motion"]["structurally_static"])
        self.assertNotIn("last_40_percent_static", {w["code"] for w in reports["drift"]["warnings"]})


if __name__ == "__main__":
    unittest.main()
