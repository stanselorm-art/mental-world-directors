"""Real FFmpeg evidence extraction with FFprobe absent from the process PATH."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "extract_review_evidence.py"
FFMPEG = shutil.which("ffmpeg")


@unittest.skipUnless(FFMPEG, "FFmpeg required for real fallback integration")
class VideoFallbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="motion-no-ffprobe-")
        cls.root = Path(cls.temp.name)
        for frame in range(12):
            Image.new("RGB", (160, 90), (frame * 17, 40, 90)).save(cls.root / f"input_{frame:03d}.png")
        cls.movie = cls.root / "test.mkv"
        subprocess.run([FFMPEG, "-v", "error", "-threads", "1", "-framerate", "24", "-i", str(cls.root / "input_%03d.png"),
                        "-c:v", "ffv1", "-level", "3", "-pix_fmt", "bgr0", "-threads", "1", str(cls.movie)], check=True, capture_output=True)
        cls.plan = {"schema": "mental-world-shot-design/1", "fps": 24, "total_frames": 12, "expected_shots": 2,
                    "shots": [{"id": "before", "start_frame": 0, "end_frame": 6},
                              {"id": "after", "start_frame": 6, "end_frame": 12}],
                    "boundaries": [{"id": "join", "from": "before", "to": "after", "start_frame": 4,
                                    "cut_frame": 6, "end_frame": 8}]}
        cls.env = dict(os.environ)
        cls.env["PATH"] = ""
        for key in ("FFPROBE", "FFPROBE_PATH", "FFMPEG", "FFMPEG_PATH"):
            cls.env.pop(key, None)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def extract(self, label, *, plan=None, movie=None):
        manifest = self.root / f"{label}.json"
        manifest.write_text(json.dumps(plan or self.plan), encoding="utf-8")
        output = self.root / label
        result = subprocess.run([sys.executable, str(SCRIPT), str(movie or self.movie), str(manifest),
                                 "--out", str(output), "--ffmpeg", FFMPEG, "--max-edge", "160"],
                                env=self.env, capture_output=True, text=True)
        return result, output

    def test_exact_pixels_pts_boundary_windows_and_method_without_ffprobe(self):
        result, output = self.extract("valid")
        self.assertEqual(result.returncode, 0, result.stderr)
        index = json.loads((output / "index.json").read_text())
        self.assertEqual(index["source"]["measurement"]["tool"], "ffmpeg")
        self.assertEqual(index["extraction"]["decoded_frames"], 12)
        self.assertTrue((output / "ffmpeg_probe.json").is_file())
        self.assertFalse((output / "ffprobe.json").exists())
        commands = json.loads((output / "commands.json").read_text())
        self.assertIsNone(commands["ffprobe_argv"])
        self.assertEqual(commands["probe_method"], "ffmpeg")
        records = {record["frame"]: record for record in index["frames"]}
        self.assertTrue(set(range(3, 9)) <= records.keys())
        audit = json.loads((output / "decode_audit.json").read_text())
        for frame, record in records.items():
            with Image.open(output / record["file"]) as image:
                self.assertLessEqual(max(abs(a - b) for a, b in zip(image.getpixel((2, 2)), (frame * 17, 40, 90))), 4)
            self.assertEqual(audit["selected"][record["selected_output_index"]]["pts"], audit["decoded"][frame]["pts"])

    def test_fallback_does_not_waive_actual_decoded_frame_count(self):
        plan = copy.deepcopy(self.plan)
        plan["total_frames"] = 13
        plan["shots"][-1]["end_frame"] = 13
        result, output = self.extract("wrong-count", plan=plan)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Actually decoded 12 frames", result.stderr)
        self.assertTrue((output / "FAILED.json").exists())
        self.assertFalse((output / "index.json").exists())

    def test_fallback_does_not_waive_exact_frame_rate(self):
        plan = dict(self.plan, fps=25)
        result, output = self.extract("wrong-rate", plan=plan)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Decoded frame rate 24 differs from manifest 25", result.stderr)
        self.assertTrue((output / "FAILED.json").exists())
        self.assertFalse((output / "index.json").exists())

    def test_fallback_rejects_non_square_pixels_before_extraction(self):
        movie = self.root / "non-square.mkv"
        subprocess.run([FFMPEG, "-v", "error", "-i", str(self.movie), "-vf", "setsar=2/1", "-c:v", "ffv1",
                        "-threads", "1", str(movie)], check=True, capture_output=True)
        result, output = self.extract("non-square", movie=movie)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-square pixels", result.stderr)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
