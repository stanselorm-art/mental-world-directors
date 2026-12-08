"""Word-cue handoffs keep their contrast while physical motion keeps blur.

These are small native pixel regressions for the documentary clock. The full
demo's first-held headline and chart pixels are covered separately by
test_documentary_readability.py. Legacy no-profile fractional cues are
deliberately retained.
"""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills/direct-mental-world-motion/scripts"))

from build_look_profile import build_profile
from compositor.components import render_component
from compositor.profile_skin import skin_type
from compositor.renderer import Renderer, source_clock
from compositor.typography import render_type
from look_profile import load_profile


class DocumentaryTemporalTypeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="documentary-temporal-type-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.profile_path = cls.root / "direction/look_profile.json"
        build_profile(ROOT / "examples/documentary-demo/brands/voltcrate/brand_kit.json",
                      output=cls.profile_path, project_bpm=140)
        cls.profile = load_profile(cls.profile_path)

    def headline(self):
        return {"id": "headline", "kind": "text", "role": "foreground",
                "size": [560, 150], "x": 320, "y": 180, "z": 0,
                "text": "THE PROMISE", "font_role": "display", "font_size": 70,
                "padding": 12, "vertical_align": "middle", "reveal_words": True,
                "words": [{"text": "THE", "start_frame": 10, "end_frame": 12},
                          {"text": "PROMISE", "start_frame": 12, "end_frame": 20}]}

    def scene(self):
        layers = [{"id": "backdrop", "kind": "shape", "role": "background",
                   "size": [640, 360], "x": 320, "y": 180, "z": 0,
                   "shape": "rectangle", "fill_role": "base"},
                  {"id": "object", "kind": "shape", "role": "midground",
                   "size": [24, 24], "x": 570, "y": 300, "z": 0,
                   "shape": "ellipse", "fill_role": "primary_accent"},
                  self.headline(),
                  {"id": "air", "kind": "shape", "role": "atmosphere",
                   "size": [30, 30], "x": 50, "y": 70, "z": 0,
                   "shape": "ellipse", "fill_role": "ink", "opacity": .1}]
        return {"schema": "mental-world-compositor/1", "width": 640, "height": 360,
                "fps": 24, "total_frames": 24, "seed": 17,
                "look_profile": str(self.profile_path),
                "motion_blur": {"subframes": 3, "shutter": .5},
                "shots": [{"id": "S01", "start_frame": 0, "end_frame": 24,
                           "camera": {"keyframes": [{"frame": 0, "x": -80},
                                                      {"frame": 23, "x": 80}]},
                           "layers": layers}], "transitions": []}

    def test_inverse_block_handoff_keeps_one_cue_state_across_exposure(self):
        renderer = Renderer(self.scene(), self.root)
        images = [render_type(self.headline(), frame=time, fps=24,
                              asset_root=self.root, look_profile=self.profile)
                  for time in renderer.sample_times(12)]
        self.assertEqual(len(images), 3)
        self.assertEqual(len({image.tobytes() for image in images}), 1,
                         "The shutter must not average opposite glyph/block colours")
        for image in images:
            self.assertEqual([row["highlighted"] for row in image.info["words"]], [False, True])
            self.assertEqual([row["visible"] for row in image.info["words"]], [True, True])

    def test_legacy_fractional_word_intervals_remain_half_open(self):
        legacy = skin_type(self.headline(), self.profile)
        legacy.pop("_profile_bound")
        images = [render_type(legacy, frame=time, fps=24, asset_root=self.root)
                  for time in (12 - 1/6, 12)]
        self.assertEqual([row["highlighted"] for row in images[0].info["words"]], [True, False])
        self.assertEqual([row["highlighted"] for row in images[1].info["words"]], [False, True])
        self.assertNotEqual(images[0].tobytes(), images[1].tobytes())

    def test_word_start_and_end_cache_phases_use_the_same_cue_clock(self):
        renderer = Renderer(self.scene(), self.root)
        layer = next(row for row in renderer.scene["shots"][0]["layers"] if row["id"] == "headline")
        self.assertEqual(source_clock(layer, 10 - 1/6, 24), (True, "static"))
        self.assertEqual(source_clock(layer, 20 - 1/6, 24), (False, "words_after"))
        renderer.render(9, finishing=False)  # Prime the invisible-word cache.
        for frame in (10, 12, 20, 10):
            with self.subTest(frame=frame):
                actual = renderer.render(frame, finishing=False)
                fresh = Renderer(self.scene(), self.root).render(frame, finishing=False)
                self.assertEqual(actual.tobytes(), fresh.tobytes())

    def test_camera_still_uses_three_distinct_subframe_exposures(self):
        renderer = Renderer(self.scene(), self.root)
        times = renderer.sample_times(12)
        self.assertEqual(len(set(times)), 3)
        arrays = [renderer.instantaneous(time) for time in times]
        self.assertGreater(len({array.tobytes() for array in arrays}), 1,
                           "Discrete cue protection cannot freeze physical motion")
        expected = np.uint8(np.rint(np.clip(sum(arrays)[..., :3] / 3, 0, 1) * 255))
        np.testing.assert_array_equal(np.asarray(renderer.render(12, finishing=False)), expected)
        centre = np.uint8(np.rint(np.clip(renderer.instantaneous(12)[..., :3], 0, 1) * 255))
        self.assertFalse(np.array_equal(expected, centre), "Motion blur must remain visible")

    def test_component_word_handoff_uses_the_same_documentary_clock(self):
        spec = self.headline()
        spec.update(component="document_callout", size=[640, 240], font_size=60,
                    start_frame=0, end_frame=24)
        images = [render_component(spec, frame=time, fps=24, seed=17,
                                   asset_root=self.root, look_profile=self.profile)
                  for time in (12 - 1/6, 12, 12 + 1/6)]
        self.assertEqual(len({image.tobytes() for image in images}), 1)
        for image in images:
            rows = image.info["text_regions"][0]["words"]
            self.assertEqual([row["highlighted"] for row in rows], [False, True])

    def test_counter_intermediate_value_has_one_sharp_numeral_per_exposure(self):
        """Reproduce the B20/B23 intermediate-count shutter windows directly."""
        for start, end_value, label in ((605, 12, "DISTRICTS"), (690, 100, "COMPLETED")):
            spec = {"component": "counter", "size": [700, 390], "font_size": 158,
                    "label_size": 32, "from": 0, "to": end_value, "label": label,
                    "start_frame": start, "end_frame": start+3}
            frames = [start+1-1/6, start+1, start+1+1/6]
            images = [render_component(spec, frame=frame, fps=24, seed=17,
                                       asset_root=self.root, look_profile=self.profile)
                      for frame in frames]
            with self.subTest(final_value=end_value):
                self.assertEqual(len({image.tobytes() for image in images}), 1)
                self.assertEqual(len({image.info["display_text"] for image in images}), 1)
                self.assertTrue(all(image.info["numeral_frame"] == start+1 for image in images))
                self.assertGreater(len({image.info["progress"] for image in images}), 1,
                                   "Continuous animation diagnostics must retain the physical clock")
                self.assertNotEqual(images[0].info["display_text"], str(end_value))

    def test_counter_card_still_has_physical_camera_blur(self):
        scene = self.scene()
        layer = next(row for row in scene["shots"][0]["layers"] if row["id"] == "headline")
        layer.clear()
        layer.update(id="counter", kind="component", role="foreground", component="counter",
                     size=[560, 150], x=320, y=180, font_size=70,
                     start_frame=10, end_frame=13, **{"from": 0, "to": 100})
        renderer = Renderer(scene, self.root)
        arrays = [renderer.instantaneous(time) for time in renderer.sample_times(11)]
        self.assertGreater(len({array.tobytes() for array in arrays}), 1)
        expected = np.uint8(np.rint(np.clip(sum(arrays)[..., :3]/3, 0, 1)*255))
        np.testing.assert_array_equal(np.asarray(renderer.render(11, finishing=False)), expected)

    def test_one_frame_counter_cache_uses_the_same_centre_clock_as_its_digits(self):
        scene = self.scene()
        layer = next(row for row in scene["shots"][0]["layers"] if row["id"] == "headline")
        layer.clear()
        layer.update(id="counter", kind="component", role="foreground", component="counter",
                     size=[560, 150], x=320, y=180, font_size=70,
                     start_frame=10, end_frame=11, **{"from": 0, "to": 100})
        renderer = Renderer(scene, self.root)
        bound = next(row for row in renderer.scene["shots"][0]["layers"] if row["id"] == "counter")
        self.assertEqual(source_clock(bound, 10-1/6, 24), (False, "data_after"))
        for frame in (9, 10, 8, 11, 10):
            self.assertEqual(renderer.render(frame, finishing=False).tobytes(),
                             Renderer(scene, self.root).render(frame, finishing=False).tobytes())


if __name__ == "__main__":
    unittest.main()
