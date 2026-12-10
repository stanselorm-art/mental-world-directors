"""Measure encoded movies when only the local FFmpeg executable is available."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

DEMO = Path(__file__).resolve().parents[3] / "examples/documentary-demo"
sys.path.insert(0, str(DEMO))
import collage_meter as meter


@unittest.skipUnless(meter.resolve_tool("ffmpeg"), "FFmpeg is required for actual movie verification")
class MovieMeterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        cls.root = Path(cls.work.name)
        cls.ffmpeg = str(Path(meter.resolve_tool("ffmpeg", required=True)).resolve())
        cls.movie = cls.clip("known level")

    @classmethod
    def clip(cls, name, *, duration=1, channels=2, level=7.1, rate=30, size="1920x1080"):
        path = cls.root / (name + ".mp4")
        subprocess.run([cls.ffmpeg, "-v", "error", "-nostdin",
                        "-f", "lavfi", "-i", f"color=c=blue:s={size}:r={rate}:d=1",
                        "-f", "lavfi", "-i", f"sine=f=1000:r=48000:d={duration}",
                        "-c:v", "libx264", "-threads", "1", "-preset", "ultrafast",
                        "-c:a", "aac", "-b:a", "192k", "-af", f"volume={level}dB",
                        "-ac", str(channels), str(path)], timeout=30, check=True, capture_output=True)
        return path

    def test_complete_decode_with_no_probe_or_path(self):
        environment = {"PATH": str(self.root), "FFMPEG_PATH": self.ffmpeg}
        with patch.dict(os.environ, environment):
            os.environ.pop("FFPROBE_PATH", None)
            os.environ.pop("FFPROBE", None)
            self.assertIsNone(meter.resolve_tool("ffprobe"))
            result = meter.movie_report(self.movie, 30)
        self.assertEqual((result["frames"], result["fps"], result["resolution"]), (30, 30, [1920, 1080]))
        self.assertEqual(result["audio"], "AAC stereo 48 kHz")
        self.assertLessEqual(abs(result["verification"]["audio_tail_samples"]), 1600)
        self.assertAlmostEqual(result["encoded_audio"]["integrated_lufs"], -14, delta=.5)
        self.assertLess(result["encoded_audio"]["true_peak_dbtp"], -1)
        self.assertEqual(result["sha256"], meter.file_sha256(self.movie))
        self.assertEqual(result["listening_review"], "pending")
        json.dumps(result, allow_nan=False)

    def test_checks_actual_number_of_frames_resolution_and_rate(self):
        with self.assertRaisesRegex(ValueError, "decoded 30 frames"):
            meter.movie_report(self.movie, 29)
        with self.assertRaisesRegex(ValueError, "geometry"):
            meter.movie_report(self.clip("small", size="640x360"), 30)
        with self.assertRaisesRegex(ValueError, "frame rate"):
            meter.movie_report(self.clip("wrong clock", rate=24), 24)

    def test_rejects_short_audio_mono_and_quiet_input(self):
        with self.assertRaisesRegex(ValueError, "differ by over a frame"):
            meter.movie_report(self.clip("truncated", duration=.6), 30)
        with self.assertRaisesRegex(ValueError, "stereo"):
            meter.movie_report(self.clip("mono", channels=1), 30)
        with self.assertRaisesRegex(ValueError, "loudness"):
            meter.movie_report(self.clip("quiet", level=-8), 30)

    def test_nonfinite_or_clipping_measurements_fail(self):
        for peak in ("nan", "-inf", "-0.9"):
            with self.assertRaisesRegex(ValueError, "true peak"):
                meter._levels(json.dumps(dict(input_i="-14", input_tp=peak, input_lra="1", input_thresh="-24")))
