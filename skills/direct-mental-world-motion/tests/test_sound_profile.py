"""Profile propagation is checked on rendered samples, not just JSON fields."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from sound_profile import colour_layers, resolve_mix_gains
import sfx_kit


class SoundCharacterTests(unittest.TestCase):
    def sound(self, **changes):
        return {"sfx_pitch": 1, "sfx_brightness": .5, "reverb_delay_ms": 0,
                "reverb_decay": 0, **changes}

    def test_pitch_changes_measured_frequency_and_reports_real_duration(self):
        rate = 48000
        t = np.arange(rate) / rate
        source = np.sin(2 * np.pi * 400 * t).astype(np.float32)
        lanes, report = colour_layers({"sfx": source}, self.sound(sfx_pitch=1.5), rate)
        self.assertEqual(len(lanes["sfx"]), 32000)
        spectrum = np.abs(np.fft.rfft(lanes["sfx"]))
        frequency = np.fft.rfftfreq(len(lanes["sfx"]), 1 / rate)[spectrum.argmax()]
        self.assertAlmostEqual(frequency, 600, delta=2)
        self.assertEqual(report["pitched_samples"], len(lanes["sfx"]))

    def test_brightness_changes_high_frequency_energy(self):
        source = np.random.default_rng(6).normal(0, .1, 48000)
        dark, _ = colour_layers({"sfx": source}, self.sound(sfx_brightness=0), 48000)
        bright, _ = colour_layers({"sfx": source}, self.sound(sfx_brightness=1), 48000)
        power = lambda x: np.abs(np.fft.rfft(x["sfx"]))[8000:16000].sum()
        self.assertGreater(power(bright), power(dark) * 30)

    def test_finite_reflections_extend_stereo_lanes_without_clipping(self):
        source = np.zeros((4800, 2), np.float32)
        source[100] = [.5, -.5]
        lanes, report = colour_layers({"sfx": source, "sub": source * .2},
                                     self.sound(reverb_delay_ms=50, reverb_decay=.5), 48000)
        self.assertEqual(lanes["sfx"].shape, (9600, 2))
        self.assertEqual(lanes["sub"].shape, lanes["sfx"].shape)
        self.assertGreater(abs(lanes["sfx"][2500, 0]), .05)
        self.assertLess(np.max(np.abs(lanes["sfx"])), .5)
        self.assertEqual(report["reflection_tail_samples"], 4800)

    def test_profile_owns_mix_gains_and_legacy_defaults_are_preserved(self):
        expected = {"voice": 0, "music": -12, "sfx": -3, "ambience": -18}
        self.assertEqual(resolve_mix_gains({}), expected)
        sound = {name + "_gain_db": value - 2 for name, value in expected.items()}
        self.assertEqual(resolve_mix_gains({}, sound), {k: v - 2 for k, v in expected.items()})
        with self.assertRaisesRegex(ValueError, "conflicts"):
            resolve_mix_gains({"music": -6}, sound)


class RenderedProfileTests(unittest.TestCase):
    def test_profile_changes_real_events_and_keeps_actual_peak_on_cue(self):
        from build_look_profile import build_profile

        repo = SCRIPTS.parents[2]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profiles = []
            for brand in ("northvale", "voltcrate"):
                destination = root / brand / "look_profile.json"
                build_profile(kit=repo / "examples/documentary-demo/brands" / brand / "brand_kit.json",
                              output=destination, font_catalog=repo / "assets/fonts/catalog.json",
                              project_bpm=100 if brand == "northvale" else 140)
                profiles.append(destination)
            document = {"schema": sfx_kit.SCHEMA, "fps": "24", "total_frames": 72,
                        "sample_rate": 48000, "seed": 3,
                        "events": [{"id": "click", "visual_id": "counter", "category": "mechanical_click",
                                    "cue_frame": 24, "duration": .15, "gain_db": -15, "anchor": "peak"}]}
            results = [sfx_kit.render_events(document, root / f"out-{i}", look_profile=path)
                       for i, path in enumerate(profiles)]
            self.assertNotEqual(results[0]["files"]["sfx"]["sha256"], results[1]["files"]["sfx"]["sha256"])
            for result in results:
                self.assertEqual(result["events"][0]["peak_target_error_samples"], 0)
                self.assertEqual(result["sample_count"], 144000)
                self.assertIn("brand_sound", result["events"][0]["provenance"])
                self.assertIn("look_profile", result)


if __name__ == "__main__":
    unittest.main()
