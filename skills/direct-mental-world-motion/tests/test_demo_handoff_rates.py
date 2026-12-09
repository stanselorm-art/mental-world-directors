"""Dimensional checks for new demo ledgers; historical evidence stays intact."""
from fractions import Fraction
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills/direct-mental-world-motion/scripts"))
from compositor.renderer import project


def load_module(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    specification.loader.exec_module(module)
    return module


# The older documentary-grade example also has a demo_plan.py. Do not replace
# or depend on its module binding when all repository tests share one process.
art = load_module("collage_handoff_art_tests", ROOT / "examples/documentary-demo/demo_art.py")
with mock.patch.dict(sys.modules, {"demo_art": art}):
    plan = load_module("collage_handoff_plan_tests", ROOT / "examples/documentary-demo/demo_plan.py")
handoff_state = plan.handoff_state


class HandoffRateTests(unittest.TestCase):
    def test_physical_translation_scale_and_rotation_have_per_second_units(self):
        # Independently authored 100-frame move: 400 px horizontally, -100 px
        # vertically, doubled size and 30 degrees of turn. Native project()
        # supplies the actual sampled geometry, rather than a fabricated pose.
        width, height, source_width = 1000, 500, 100
        layer = {"x": 300, "y": 300, "scale": 1, "rotation": 0,
                 "easing": "linear", "keyframes": [
                     {"frame": 0, "x": 300, "y": 300, "scale": 1, "rotation": 0},
                     {"frame": 100, "x": 700, "y": 200, "scale": 2, "rotation": 30}]}
        def pose(frame):
            value = project(layer, {}, frame, width, height)
            return {"x": value["x"]/width, "y": value["y"]/height,
                    "scale": value["scale"]*source_width/width,
                    "rotation": value["rotation"], "opacity": value["opacity"]}
        for fps in (24, 30, Fraction(30000, 1001)):
            with self.subTest(fps=str(fps)):
                actual = handoff_state(pose, 31, fps)
                seconds = float(Fraction(100) / fps)
                for key, change in (("vx", .4), ("vy", -.2),
                                    ("scale_rate", .1), ("omega", 30)):
                    self.assertAlmostEqual(actual[key], change/seconds, places=9)
                for key in ("x", "y", "scale", "rotation", "opacity"):
                    self.assertEqual(actual[key], pose(31)[key])

    def test_static_pose_has_zero_rates_and_does_not_mutate_input(self):
        original = {"x": .3, "y": .7, "scale": 1.2, "rotation": -14, "opacity": 1}
        actual = handoff_state(lambda frame: original, 10, "30000/1001")
        self.assertEqual({key: actual[key] for key in ("vx", "vy", "scale_rate", "omega")},
                         {"vx": 0, "vy": 0, "scale_rate": 0, "omega": 0})
        self.assertNotIn("vx", original)

    def test_invalid_rate_does_not_produce_mislabelled_velocity(self):
        def unused(frame):
            self.fail("An invalid clock must fail before sampling a pose")
        for rate in (0, -30, "nan", "inf", True):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                handoff_state(unused, 10, rate)


if __name__ == "__main__":
    unittest.main()
