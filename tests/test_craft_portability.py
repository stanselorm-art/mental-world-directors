"""Keep independent frame measurement and malformed-ledger checks usable in Tier B."""
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/direct-mental-world-motion/scripts"))

import deliver
from media_tools import resolve_tool
from presenter import media
from validate_shot_design import SCHEMA, validate


class Portability(unittest.TestCase):
    def test_ffmpeg_alone_checks_fractional_picture_clock(self):
        rate = Fraction(30000,1001)
        with tempfile.TemporaryDirectory() as folder:
            movie = Path(folder)/"source.mkv"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi",
                "-i",f"testsrc2=size=160x90:rate={rate}","-frames:v","11",
                "-c:v","ffv1","-threads","1",str(movie)],check=True)
            def ffmpeg_only(name, **kwargs):
                return None if name == "ffprobe" else resolve_tool(name, **kwargs)
            with patch.object(media, "resolve_tool", side_effect=ffmpeg_only):
                result = media.probe(movie)
                self.assertEqual(result["frames"],11)
                self.assertAlmostEqual(result["duration"],11/float(rate))
                self.assertEqual(deliver.probe(movie),(11,rate,160,90))

    def test_irregular_timestamps_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            movie = Path(folder)/"gaps.mkv"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi",
                "-i","testsrc2=size=160x90:rate=30:duration=1",
                "-vf","select=not(eq(n\\,4))","-fps_mode","passthrough",
                "-c:v","ffv1","-threads","1",str(movie)],check=True)
            with self.assertRaisesRegex(ValueError,"constant frame rate"):
                media.ffmpeg_probe(movie)

    def test_invalid_edit_fields_produce_structured_failures(self):
        basic = dict(schema=SCHEMA, fps=30, total_frames=30, expected_shots=1)
        for invalid in [{"shots":5},{"shots":[None],"film_decisions":{}},
                        {"shots":[{"cues":[["bad"]]}]}, {"film_decisions":None, "shots":[]}]:
            with self.subTest(invalid=invalid):
                result = validate({**basic,**invalid})
                self.assertEqual(result["status"], "invalid")
                self.assertTrue(result["errors"])


if __name__=="__main__":
    unittest.main()
