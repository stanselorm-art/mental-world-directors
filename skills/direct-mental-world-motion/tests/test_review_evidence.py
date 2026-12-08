"""Focused integration checks for portable frame selection and fail-closed evidence."""
from __future__ import annotations

from fractions import Fraction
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
from unittest import mock

from PIL import Image, ImageDraw

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "extract_review_evidence.py"
spec = importlib.util.spec_from_file_location("extract_review_evidence", SCRIPT)
helper = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(helper)


@unittest.skipUnless(shutil.which("ffmpeg"), "Local FFmpeg required; FFprobe is optional")
class ReviewEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="motion-evidence-test-")
        cls.root = Path(cls.temp.name)
        inputs = cls.root / "source"
        inputs.mkdir()
        for frame in range(18):
            image = Image.new("RGB", (320, 180), (frame * 13, 40, 90))
            ImageDraw.Draw(image).rectangle((frame * 12, 60, frame * 12 + 8, 110), fill="white")
            image.save(inputs / f"frame_{frame:03d}.png")
        cls.video = cls.root / "landscape.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-framerate", "24", "-i", str(inputs / "frame_%03d.png"),
                        "-c:v", "ffv1", "-level", "3", "-pix_fmt", "bgr0", "-threads", "1", str(cls.video)], check=True, capture_output=True)
        cls.plan = {
            "schema": "mental-world-shot-design/1", "fps": 24, "total_frames": 18, "expected_shots": 3,
            "shots": [
                {"id": "opening", "start_frame": 0, "end_frame": 1},
                {"id": "phase-two", "start_frame": 1, "end_frame": 8,
                 "action": {"start_frame": 2, "contact_frame": 3, "first_consequence_frame": 4,
                            "decisive_frame": 3, "settled_from_frame": 6, "settled_frame": 6}},
                {"id": "settle", "start_frame": 8, "end_frame": 18}
            ],
            "boundaries": [
                {"id": "cut-a", "from": "opening", "to": "phase-two", "start_frame": 1, "cut_frame": 1, "end_frame": 2},
                {"id": "cut-b", "from": "phase-two", "to": "settle", "start_frame": 6, "cut_frame": 8, "end_frame": 10,
                 "handoff": {"frame": 9}}
            ]}
        cls.manifest = cls.root / "manifest.json"
        cls.manifest.write_text(json.dumps(cls.plan), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_helper(self, out, *options, manifest=None):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.video), str(manifest or self.manifest),
                               "--out", str(out), "--max-edge", "160", *options], capture_output=True, text=True)

    def test_decoder_releases_its_pipe_on_success_and_failed_frame_audit(self):
        command = ["ffmpeg", "-hide_banner", "-nostdin", "-i", str(self.video),
                   "-vf", "showinfo@decoded,showinfo@selected", "-f", "null", "-"]
        original = subprocess.Popen
        children = []

        def start(*args, **kwargs):
            child = original(*args, **kwargs)
            children.append(child)
            return child

        with mock.patch.object(helper.subprocess, "Popen", side_effect=start):
            decoded, selected, _, _ = helper.decode_and_extract(
                command, self.root / "pipe-success.log", 18, (320, 180))
            self.assertEqual((len(decoded), len(selected)), (18, 18))
            with self.assertRaisesRegex(ValueError, "dimensions"):
                helper.decode_and_extract(command, self.root / "pipe-failure.log", 18, (640, 360))
        self.assertEqual(len(children), 2)
        for child in children:
            self.assertIsNotNone(child.poll())
            self.assertTrue(child.stderr.closed)

    def test_exact_frame_mapping_landscape_short_shots_and_sheets(self):
        before = hashlib.sha256(self.video.read_bytes()).hexdigest()
        out = self.root / "valid"
        result = self.run_helper(out, "--full-shots", "phase-two", "--extra-frames", "15")
        self.assertEqual(result.returncode, 0, result.stderr)
        index = json.loads((out / "index.json").read_text())
        self.assertEqual(index["status"], "extracted_only")
        self.assertEqual(index["extraction"]["decoded_frames"], 18)
        self.assertEqual(index["source"]["fps"], "24")
        self.assertEqual((index["extraction"]["width"], index["extraction"]["height"]), (160, 90))
        self.assertEqual(index["source"]["video_sha256"], before)
        self.assertEqual(hashlib.sha256(self.video.read_bytes()).hexdigest(), before)
        records = {row["frame"]: row for row in index["frames"]}
        self.assertTrue(set(range(1, 8)) <= records.keys())
        self.assertTrue(set(range(0, 3)) | set(range(5, 11)) <= records.keys())
        self.assertIn(15, records)
        self.assertEqual({row["frame"] for row in index["shots"][0]["states"]}, {0})
        roles = {role["state"]: state["frame"] for state in index["shots"][1]["states"] for role in state["roles"]}
        self.assertEqual(roles["declared_action_contact"], 3)
        self.assertEqual(roles["declared_action_first_consequence"], 4)
        self.assertGreaterEqual(len({row["frame"] for row in index["shots"][2]["states"]}), 3)
        self.assertEqual(index["shots"][2]["sampling_basis"], "generic_nominal_samples")
        self.assertFalse(any("settled" in row["state"] for row in index["shots"][2]["states"]))
        audit = json.loads((out / "decode_audit.json").read_text())
        for frame, record in records.items():
            path = out / record["file"]
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), record["sha256"])
            with Image.open(path) as image:
                self.assertEqual(image.size, (160, 90))
                # An independent frame-content oracle catches off-by-one selection.
                self.assertLessEqual(max(abs(a - b) for a, b in zip(image.getpixel((2, 2)), (frame * 13, 40, 90))), 4)
            artifact = record["manifest_artifact"]
            self.assertEqual((self.manifest.parent / artifact["path"]).resolve(), path.resolve())
            self.assertEqual(artifact["render_sha256"], before)
            self.assertEqual(artifact["frame"], frame)
            self.assertEqual(audit["selected"][record["selected_output_index"]]["pts"], audit["decoded"][frame]["pts"])
        full_cells = [cell for sheet in index["sheets"] if sheet["kind"] == "full_shot" for cell in sheet["cells"]]
        self.assertEqual([cell["frame"] for cell in full_cells], list(range(1, 8)))
        for sheet in index["sheets"]:
            self.assertEqual(hashlib.sha256((out / sheet["file"]).read_bytes()).hexdigest(), sheet["sha256"])
            for cell in sheet["cells"]:
                self.assertEqual(cell["file"], records[cell["frame"]]["file"])
        self.assertFalse((out / "_INCOMPLETE.json").exists())
        self.assertFalse((out / "FAILED.json").exists())

    def test_invalid_full_shot_and_explicit_frame_bounds_are_rejected(self):
        cases = [("--full-shots", "missing"), ("--extra-frames=-1",), ("--extra-frames", "18"), ("--extra-frames", "2.5")]
        for ordinal, options in enumerate(cases):
            with self.subTest(options=options):
                out = self.root / f"bad-request-{ordinal}"
                result = self.run_helper(out, *options)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(out.exists(), result.stderr)

    def test_full_resolution_preserves_pixels_and_complete_boundary_windows(self):
        out = self.root / "native-png"
        result = self.run_helper(out, "--full-resolution")
        self.assertEqual(result.returncode, 0, result.stderr)
        index = json.loads((out / "index.json").read_text())
        self.assertTrue(index["extraction"]["full_resolution"])
        self.assertEqual((index["extraction"]["width"], index["extraction"]["height"]), (320, 180))
        records = {row["frame"]: row for row in index["frames"]}
        for boundary in self.plan["boundaries"]:
            self.assertTrue(set(range(boundary["start_frame"] - 1, boundary["end_frame"] + 1)) <= records.keys())
        for shot in index["shots"]:
            self.assertGreaterEqual(len(shot["states"]), min(3, shot["end_frame_exclusive"] - shot["start_frame"]))
        for frame, record in records.items():
            self.assertTrue(record["file"].endswith(".png"))
            with Image.open(out / record["file"]) as image, Image.open(self.root / "source" / f"frame_{frame:03d}.png") as original:
                self.assertEqual(image.size, (320, 180))
                self.assertEqual(image.convert("RGB").tobytes(), original.tobytes())
        self.assertEqual(index["status"], "extracted_only")
        self.assertTrue(all(sheet["file"].endswith(".jpg") for sheet in index["sheets"]))

    def test_native_extraction_works_with_no_ffprobe_or_path_tools(self):
        out = self.root / "native-without-probe"
        env = {key: value for key, value in os.environ.items() if key not in ("FFPROBE", "FFPROBE_PATH", "FFMPEG", "FFMPEG_PATH")}
        env["PATH"] = str(self.root / "empty-tool-path")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.video), str(self.manifest),
             "--out", str(out), "--full-resolution", "--ffmpeg", str(Path(shutil.which("ffmpeg")).resolve())],
            capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        index = json.loads((out / "index.json").read_text())
        self.assertEqual(index["source"]["measurement"]["tool"], "ffmpeg")
        self.assertEqual(index["extraction"]["decoded_frames"], 18)
        for record in index["frames"]:
            with Image.open(out / record["file"]) as actual, Image.open(self.root / "source" / f"frame_{record['frame']:03d}.png") as expected:
                self.assertEqual(actual.convert("RGB").tobytes(), expected.tobytes())
        self.assertEqual(index["status"], "extracted_only")

    def test_existing_evidence_is_never_overwritten(self):
        out = self.root / "previous-evidence"
        out.mkdir()
        sentinel = out / "index.json"
        sentinel.write_text("original evidence", encoding="utf-8")
        result = self.run_helper(out)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sentinel.read_text(), "original evidence")
        self.assertEqual(list(out.iterdir()), [sentinel])

    def test_media_fps_and_actual_decoded_count_must_match(self):
        fps_plan = dict(self.plan, fps=25)
        fps_manifest = self.root / "bad-fps.json"
        fps_manifest.write_text(json.dumps(fps_plan), encoding="utf-8")
        fps_out = self.root / "bad-fps"
        result = self.run_helper(fps_out, manifest=fps_manifest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("differs from manifest FPS", result.stderr)
        self.assertFalse(fps_out.exists())
        count_plan = json.loads(json.dumps(self.plan))
        count_plan["total_frames"] = 19
        count_plan["shots"][-1]["end_frame"] = 19
        count_manifest = self.root / "bad-count.json"
        count_manifest.write_text(json.dumps(count_plan), encoding="utf-8")
        count_out = self.root / "bad-count"
        result = self.run_helper(count_out, manifest=count_manifest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Actually decoded 18 frames", result.stderr)
        self.assertTrue((count_out / "FAILED.json").exists())
        self.assertTrue((count_out / "_INCOMPLETE.json").exists())
        self.assertFalse((count_out / "index.json").exists())

    def test_selected_pts_must_correspond_to_requested_global_frame(self):
        decoded = [{"n": i, "pts": i} for i in range(3)]
        # Both sequences are internally monotonic, but selection is shifted.
        selected = [{"n": 0, "pts": 0}, {"n": 1, "pts": 1}]
        with self.assertRaisesRegex(ValueError, "does not match requested decoded frame"):
            helper.validate_decode(decoded, selected, [1, 2], 3, Fraction(24), Fraction(1, 24), Fraction(24))

    def test_coarse_time_base_cannot_hide_a_whole_frame_slip(self):
        decoded = [{"n": i, "pts": pts} for i, pts in enumerate([0, 2, 3])]
        with self.assertRaisesRegex(ValueError, "constant-FPS timeline"):
            helper.validate_decode(decoded, [], [], 3, Fraction(30), Fraction(1, 30), Fraction(30))

    def test_relative_pts_allows_rounding_of_both_clock_values(self):
        # A constant 30 FPS source beginning at 2.4ms, quantized to 1ms ticks.
        decoded = [{"n": i, "pts": pts} for i, pts in enumerate([2, 36, 69, 102])]
        helper.validate_decode(decoded, [], [], 4, Fraction(30), Fraction(1, 1000), Fraction(30))

    def test_causal_landmarks_and_terminal_one_frame_boundary_fail_closed(self):
        bad_contact = json.loads(json.dumps(self.plan))
        bad_contact["shots"][1]["action"]["contact_frame"] = 5
        contact_manifest = self.root / "bad-contact.json"
        contact_manifest.write_text(json.dumps(bad_contact), encoding="utf-8")
        result = self.run_helper(self.root / "bad-contact", manifest=contact_manifest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("chronological order", result.stderr)
        self.assertFalse((self.root / "bad-contact").exists())
        terminal = dict(self.plan, expected_shots=2, shots=[
            {"id": "long", "start_frame": 0, "end_frame": 17},
            {"id": "one-frame-tail", "start_frame": 17, "end_frame": 18}],
            boundaries=[{"id": "cut", "from": "long", "to": "one-frame-tail",
                         "start_frame": 16, "cut_frame": 17, "end_frame": 18}])
        terminal_manifest = self.root / "bad-terminal.json"
        terminal_manifest.write_text(json.dumps(terminal), encoding="utf-8")
        result = self.run_helper(self.root / "bad-terminal", manifest=terminal_manifest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unavailable before/after frame", result.stderr)
        self.assertFalse((self.root / "bad-terminal").exists())


if __name__ == "__main__":
    unittest.main()
