"""Exercise the actual delivery clock, synthesized and decoded PCM and placements."""
from fractions import Fraction
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import wave

import numpy as np

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(SKILL.parents[1] / "examples" / "documentary-demo"))
from build_look_profile import build_profile
from compositor.cadence import Cadence
from compositor.collage_graphics import COLLAGE_COMPONENTS
import demo_audio
import sfx_kit as kit


class CollageSoundTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def test_real_pcm_for_every_material(self):
        names = {"paper_rip", "brass_clank", "stamp_slam", "pen_scratch", "page_flip",
                 "paper_crinkle", "zipper", "marker_slash", "typewriter_click", "soft_ui_pop",
                 "low_thud", "burn_crackle", "coin", "sonar"}
        self.assertEqual(names, set(kit.FOLEY_PARAMETERS))
        waves = set()
        for name in sorted(names):
            with self.subTest(name=name):
                take = kit.generate_sound(name, ".175", seed=41)
                np.testing.assert_array_equal(take, kit.generate_sound(name, ".175", seed=41))
                self.assertEqual(take.shape, (8400,))
                self.assertTrue(np.isfinite(take).all())
                self.assertTrue(.01 < max(abs(take)) < 1)
                self.assertEqual((take[0], take[-1]), (0, 0))
                waves.add(take.tobytes())
                self.assertTrue(np.any(kit.generate_sound(name, .005, sample_rate=8000)))
        self.assertEqual(len(waves), len(names))
        rows = kit.collage_events([{"id": name, "family": name, "start_frame": 30 * i}
                                   for i, name in enumerate(sorted(names))], 30, 30 * len(names))
        report = kit.render_events({"schema": kit.SCHEMA, "fps": 30, "total_frames": 30 * len(names),
                                    "events": rows}, self.root / "buses")
        with wave.open(str(self.root / "buses" / "sfx.wav"), "rb") as bus:
            self.assertEqual((bus.getnchannels(), bus.getsampwidth(), bus.getframerate()), (2, 3, 48000))
            for i, cue in enumerate(report["events"]):
                self.assertEqual(cue["start_sample"], i * 48000)
                self.assertTrue(any(bus.readframes(48000)))
        sub, params = kit._components("low_thud", 1, 48000, 2, {})
        self.assertEqual((params["frequency_start"], params["frequency_end"]), (140, 38))
        # Inspect zero crossings of the actual protected bass lane.
        signs = np.signbit(sub["sub"])
        periods = np.diff(np.flatnonzero(signs[:-1] & ~signs[1:]))
        self.assertGreater(48000 / periods[0], 130)
        self.assertAlmostEqual(48000 / periods[-1], 38, delta=.25)

    def test_suggestions_leave_score_and_brand_unchanged(self):
        for preset, note in (("archival_crt", "piano"), ("parchment_scrapbook", "jazz")):
            profile = {"look_preset": preset, "sound": {"bpm": 147, "genre": "ambient"}}
            record = kit.sound_identity(profile)
            self.assertIn(note, record.pop("optional_music_suggestion")["direction"])
            self.assertEqual(record, {"bpm": 147, "genre": "ambient"})
            self.assertEqual(profile["sound"], record)

    def test_delivery_cadence_and_lead(self):
        clock = Cadence("posterize_10", 0, Fraction(30), 32, (0, 16))
        rows = kit.collage_events([
            dict(id="clamp", family="snap", peak_speed_frame=0),
            dict(id="pan", family="whoosh", peak_speed_frame=4),
            dict(id="ink", family="pen_scratch", start_frame=8, end_frame=15),
            dict(id="rip", family="tear", start_frame=12, end_frame=22),
            dict(id="metal", family="impact", start_frame=25),
        ], 30, 32, clock)
        self.assertEqual([r["cue_frame"] for r in rows], [0, 4, 9, 12, 15, 16, 19, 25])
        self.assertEqual(rows[2]["duration"], .2)
        self.assertEqual(rows[-1]["category"], "low_thud")
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        for bad in ([dict(id="bad", family="missing", start_frame=2)],
                    [dict(id="x", family="soft_ui_pop", start_frame=3)] * 2,
                    [dict(id="x", family="coin", start_frame=-1)]):
            with self.assertRaises(ValueError):
                kit.collage_events(bad, 30, 32)
        with self.assertRaises(ValueError):
            kit.collage_events([], 24, 32, clock)

    def test_eight_graphic_placements_and_step_replacement(self):
        profile = self.root / "look_profile.json"
        build_profile(output=profile)
        self.assertEqual({f"graphic.{component}" for component in COLLAGE_COMPONENTS},
                         set(kit.COLLAGE_PLACEMENTS))
        for component in sorted(COLLAGE_COMPONENTS):
            plan = dict(fps=30, total_frames=60, words=[], shots=[
                dict(start_frame=0, end_frame=60, id="S01", component=component)])
            document, coverage = demo_audio.make_events(plan, profile)
            self.assertEqual(coverage["graphic_count"], 1)
            result = kit.render_events(document, self.root / component, look_profile=profile)
            self.assertEqual(result["events"][-1]["visual_type"], "graphic." + component)
        plan["shots"][0]["component"] = "typewriter_selection"
        plan["motion_events"] = [
            dict(shot_id="S01", component="typewriter_selection", family="typewriter_click",
                 start_frame=f, id=f"letter-{f}") for f in (3, 6, 9)]
        document, coverage = demo_audio.make_events(plan, profile)
        self.assertEqual(len(coverage["event_ids"]["foley"]), 3)
        self.assertNotIn("graphic-S01", [r["id"] for r in document["events"]])
        self.assertEqual([r["cue_frame"] for r in document["events"][1:]], [3, 6, 9])

    @unittest.skipUnless(shutil.which("ffmpeg"), "Local FFmpeg is needed to decode the bundled narration")
    def test_voice_preserves_timing_at_both_rates(self):
        old = demo_audio.prepare_voice(self.root / "old")
        new = demo_audio.prepare_voice(self.root / "new", fps=30)
        self.assertEqual(old["decoded_pcm_sha256"], new["decoded_pcm_sha256"])
        for report, rate in ((old, 24), (new, 30)):
            for word in report["timing"]["words"]:
                self.assertEqual(word["start_frame"], demo_audio.half_up(Fraction(str(word["start"])) * rate))
