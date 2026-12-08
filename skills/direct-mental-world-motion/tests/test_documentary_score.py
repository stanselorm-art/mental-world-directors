"""Real score samples must reflect brand sound and editorial chapter cues."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import build_profile
from look_profile import load_profile
from make_documentary_score import synthesize_score


class DocumentaryScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        repo = SCRIPTS.parents[2]
        cls.profiles = {}
        for name, bpm in (("northvale", 100), ("voltcrate", 140)):
            path = cls.root / name / "look_profile.json"
            build_profile(kit=repo / "examples/documentary-demo/brands" / name / "brand_kit.json",
                          output=path, project_bpm=bpm)
            cls.profiles[name] = load_profile(path)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def render(self, name="northvale", **kwargs):
        options = {"total_frames": 96, "fps": 24,
                   "chapters": [{"id": "opening", "start_frame": 0, "energy": .4},
                                {"id": "reveal", "start_frame": 48, "energy": .8}]}
        return synthesize_score(self.profiles[name], **{**options, **kwargs})

    def test_both_brands_have_equal_picture_length_and_distinct_real_sound(self):
        a, ra = self.render(); b, rb = self.render("voltcrate")
        self.assertEqual(a.shape, (192000, 2)); self.assertEqual(b.shape, a.shape)
        self.assertFalse(np.array_equal(a, b))
        self.assertEqual((ra["bpm"], rb["bpm"]), (100, 140))
        self.assertNotEqual(ra["genre_vocabulary"], rb["genre_vocabulary"])
        self.assertNotEqual(ra["instrument_mapping"], rb["instrument_mapping"])
        for values in (a, b):
            self.assertTrue(np.isfinite(values).all())
            self.assertAlmostEqual(float(abs(values).max()), .5, places=5)
            self.assertGreater(float(np.sqrt(np.mean(values * values))), .01)

    def test_authored_drop_is_silent_in_actual_samples_and_retains_exact_clock(self):
        data, report = self.render(drop_frames=[[30, 42]])
        self.assertTrue(np.array_equal(data[60000:84000], np.zeros((24000, 2))))
        self.assertGreater(float(abs(data[40000:50000]).max()), .001)
        self.assertEqual(report["music_drops"][0]["start_sample"], 60000)

    def test_repeated_score_is_sample_identical_and_tracks_real_chapters(self):
        first, a = self.render(seed=18); again, b = self.render(seed=18)
        self.assertTrue(np.array_equal(first, again))
        self.assertEqual(a["events"], b["events"])
        self.assertEqual({e["chapter"] for e in a["events"]}, {"opening", "reveal", "title_sting"})

    def test_invalid_editorial_clock_is_rejected(self):
        for options in ({"total_frames": 0}, {"chapters": []}, {"sting_frame": 96},
                        {"drop_frames": [[40, 20]]}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.render(**options)


if __name__ == "__main__":
    unittest.main()
