"""Pixel regressions for motion omitted by the original anchor-only guard.

The independent line/card fixtures isolate the opening entry and the large
blank-surface trails observed in native documentary frames 2, 362, 552, 1024
and 1048. Full authored-scene encoded proofs remain a separate visual gate;
these tests do not infer aesthetic acceptance from a geometry measurement.
"""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills/direct-mental-world-motion/scripts"))
from compositor.renderer import Renderer, project
from compositor.transfers import plane_points


MOTION = {"easing": "ease_in_out_quint", "speed": .75, "overshoot": 0}


class VisibleExposureTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="visible-exposure-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        source = Image.new("RGBA", (160, 110))
        draw = ImageDraw.Draw(source)
        draw.rectangle((10, 8, 145, 100), outline="white", width=1)
        for x in (35, 46, 63, 80, 102):
            draw.line((x, 28, x, 86), fill="white", width=1)
        source.save(self.root / "marked-plane.png")
        Image.new("RGBA", (8, 8), "white").save(self.root / "anchor.png")

    @staticmethod
    def inert_roles(present):
        # Keep the production schema intact while isolating one moving plane.
        return [{"id": "inert-"+role, "role": role, "kind": "shape", "size": [1, 1],
                 "shape": "rectangle", "fill": "black", "opacity": 0}
                for role in ("background", "midground", "foreground", "atmosphere")
                if role not in present]

    def entry_scene(self):
        # The real S01 entry lasts four frames and moves (62,-38) while
        # scaling .94 -> 1. Its marked edge is the independent pixel oracle.
        return {"schema": "mental-world-compositor/1", "width": 360,
                "height": 220, "fps": 24, "total_frames": 8,
                "background": "black", "motion_blur": {"subframes": 3, "shutter": .5},
                "shots": [{"id": "S01", "start_frame": 0, "end_frame": 8,
                           "layers": [{"id": "hero", "role": "midground", "kind": "image",
                                       "path": "marked-plane.png", "size": [160, 110],
                                       "_profile_motion": MOTION,
                                       "keyframes": [{"frame": 0, "x": 148, "y": 148, "scale": .94},
                                                     {"frame": 4, "x": 210, "y": 110, "scale": 1}]},
                                      *self.inert_roles({"midground"})]}]}

    @staticmethod
    def fixed_shutter(renderer, frame, width=.5):
        """Actual old exposure pixels, leaving geometry/compositing untouched."""
        count = renderer.subframes
        times = [frame+((i+.5)/count-.5)*width for i in range(count)]
        renderer._exposure_bin = width/count
        try:
            samples = [renderer.instantaneous(time) for time in times]
        finally:
            renderer._exposure_bin = 0
        return np.uint8(np.rint(np.clip(sum(samples)[..., :3]/count, 0, 1)*255))

    def assert_real_samples(self, renderer, frame, actual):
        times = renderer.frame_evidence["sample_times"]
        self.assertEqual(len(set(times)), renderer.subframes)
        self.assertGreater(times[-1]-times[0], 0)
        renderer._exposure_bin = renderer._effective_shutter/renderer.subframes
        try:
            samples = [renderer.instantaneous(time) for time in times]
        finally:
            renderer._exposure_bin = 0
        # Distinct subpixel poses can quantize to the same 8-bit edge row.
        # render_sampled checks every actual evaluation time independently.
        self.assertGreaterEqual(len({sample.tobytes() for sample in samples}), 3)
        expected = np.uint8(np.rint(np.clip(sum(samples)[..., :3]/len(times), 0, 1)*255))
        np.testing.assert_array_equal(actual, expected)
        centre = np.uint8(np.rint(np.clip(renderer.instantaneous(frame)[..., :3], 0, 1)*255))
        self.assertFalse(np.array_equal(actual, centre), "A sharp centre image is not a real multi-time exposure")

    def render_sampled(self, renderer, frame):
        with mock.patch.object(renderer, "instantaneous", wraps=renderer.instantaneous) as instantaneous:
            picture = np.asarray(renderer.render(frame, finishing=False))
        self.assertEqual([call.args[0] for call in instantaneous.call_args_list],
                         renderer.frame_evidence["sample_times"])
        self.assertEqual(len(instantaneous.call_args_list), renderer.subframes)
        return picture

    def test_opening_entry_retains_real_samples_without_separated_marked_edges(self):
        for count in (3, 5):
            with self.subTest(samples=count):
                renderer = Renderer(self.entry_scene(), self.root, subframes=count)
                actual = self.render_sampled(renderer, 2)
                self.assert_real_samples(renderer, 2, actual)
                old = self.fixed_shutter(renderer, 2)
                self.assertGreater(np.count_nonzero(old[..., 0] > 10),
                                   1.4*np.count_nonzero(actual[..., 0] > 10),
                                   "The original half-frame exposure must reproduce separated line copies")
                info = renderer.frame_evidence["registered_exposure_guard"]
                self.assertEqual(info["registered_windows"], [])
                self.assertGreater(info["requested_motion_bound_px"], 20)
                self.assertLessEqual(info["effective_motion_bound_px"], 4)
                self.assertEqual(info["requested_limiting_control"]["kind"], "projected_layer")

    def test_camera_and_unpaired_plane_motion_are_measured(self):
        for movement in ("camera_translation", "camera_rotation", "camera_zoom", "unpaired_layer"):
            with self.subTest(movement=movement):
                scene = self.entry_scene()
                shot = scene["shots"][0]
                hero = shot["layers"][0]
                if movement.startswith("camera_"):
                    hero.pop("keyframes"); hero.update(x=180, y=110)
                    field, a, b = {"camera_translation": ("x", -35, 35),
                                   "camera_rotation": ("rotation", -35, 35),
                                   "camera_zoom": ("zoom", .65, 1.5)}[movement]
                    shot["camera"] = {"_profile_motion": MOTION,
                                      "keyframes": [{"frame": 0, field: a}, {"frame": 4, field: b}]}
                else:
                    shot["end_frame"] = 4
                    second = deepcopy(shot); second.update(id="S02", start_frame=4, end_frame=8)
                    scene["shots"].append(second)
                    for member in scene["shots"]:
                        member["layers"].append({"id": "anchor", "role": "midground", "kind": "image",
                                                 "path": "anchor.png", "size": [8, 8], "x": 330, "y": 190})
                    scene["transitions"] = [{"from": "S01", "to": "S02", "type": "dissolve",
                                              "start_frame": 1, "cut_frame": 4, "end_frame": 7,
                                              "anchor_transfers": [{"outgoing_layer": "anchor", "incoming_layer": "anchor",
                                                                   "mode": "same_object", "outgoing_object": "pin",
                                                                   "incoming_object": "pin", "meaning": "One stationary pin remains visible."}]}]
                renderer = Renderer(scene, self.root)
                actual = np.asarray(renderer.render(2, finishing=False))
                old = self.fixed_shutter(renderer, 2)
                self.assertGreater(np.count_nonzero(old[..., 0] > 10),
                                   1.2*np.count_nonzero(actual[..., 0] > 10))
                self.assertLessEqual(renderer._exposure_guard["effective_motion_bound_px"], 4)
                self.assertGreater(renderer._exposure_guard["requested_by_kind_px"]["projected_layer"], 4)

    def surface_scene(self):
        def rectangle(name, size, x, y, color):
            return {"id": name, "kind": "shape", "role": "foreground", "size": list(size),
                    "shape": "rectangle", "box": [0, 0, size[0]-1, size[1]-1],
                    "fill": color, "x": x, "y": y}
        shots = []
        for index, (size, y) in enumerate((((80, 35), 300), ((550, 200), 120))):
            shots.append({"id": "S"+str(index+1), "start_frame": index*16, "end_frame": (index+1)*16,
                          "layers": [{"id": "anchor", "role": "midground", "kind": "image",
                                      "path": "anchor.png", "size": [8, 8], "x": 620, "y": 340},
                                     rectangle("copy-backing", size, 320, y, "white"),
                                     rectangle("copy", (24, 10), 320, y, "red"),
                                     *self.inert_roles({"midground", "foreground"})]})
        return {"schema": "mental-world-compositor/1", "width": 640, "height": 360,
                "fps": 24, "total_frames": 32, "background": "black",
                "motion_blur": {"subframes": 3, "shutter": .5}, "shots": shots,
                "transitions": [{"from": "S1", "to": "S2", "type": "dissolve",
                                 "start_frame": 10, "cut_frame": 16, "end_frame": 22,
                                 "_profile_motion": MOTION, "protected_layers": ["copy-backing", "copy"],
                                 "protected_surface_handoff": True,
                                 "anchor_transfers": [{"outgoing_layer": "anchor", "incoming_layer": "anchor",
                                                      "mode": "same_object", "outgoing_object": "pin",
                                                      "incoming_object": "pin", "meaning": "The pin has no movement or material change."}]}]}

    @staticmethod
    def edge_positions(picture, first, last):
        # A single physical white panel on black: measured native image
        # gradients, independent of the guard's corner/footprint calculations.
        column = picture[first:last, 320, 1].astype(float)
        return np.flatnonzero(np.abs(np.diff(column)) >= 12)+first

    def test_blank_surface_growth_and_settlement_have_one_narrow_edge(self):
        for count in (3, 5):
            for frame, first, last, glyph_y in ((13, 20, 270, 300), (19, 220, 340, 120)):
                with self.subTest(samples=count, frame=frame):
                    renderer = Renderer(self.surface_scene(), self.root, subframes=count)
                    actual = self.render_sampled(renderer, frame)
                    self.assert_real_samples(renderer, frame, actual)
                    old = self.fixed_shutter(renderer, frame)
                    old_edges = self.edge_positions(old, first, last)
                    new_edges = self.edge_positions(actual, first, last)
                    self.assertGreaterEqual(len(old_edges), count)
                    self.assertGreater(int(np.ptp(old_edges)), 12,
                                       "Stationary anchor controls must reproduce the broad old backing trail")
                    self.assertGreater(len(new_edges), 0)
                    self.assertLessEqual(int(np.ptp(new_edges)), 5,
                                         "The visible backing edge must fit one narrow sampled footprint")
                    glyph = actual[glyph_y-4:glyph_y+4, 310:330]
                    np.testing.assert_array_equal(glyph, np.broadcast_to([255, 0, 0], glyph.shape))
                    info = renderer.frame_evidence["registered_exposure_guard"]
                    self.assertEqual(info["requested_limiting_control"]["kind"], "protected_surface")
                    self.assertLessEqual(info["effective_motion_bound_px"], 4)

    def test_prepared_surface_pixels_are_not_rasterized_per_geometry_probe(self):
        renderer = Renderer(self.surface_scene(), self.root)
        with mock.patch.object(renderer, "source", wraps=renderer.source) as source:
            renderer.sample_times(13)
        backing_calls = [call for call in source.call_args_list if call.args[0]["id"] == "copy-backing"]
        self.assertEqual(len(backing_calls), 2, "Only the two actual surface inputs may be decoded for probing")
        self.assertGreater(len(renderer._exposure_guard["probe_times"]), 3)
        self.assertTrue(renderer._exposure_guard["applied"])

    def test_inactive_shots_and_zero_opacity_do_not_change_a_static_exposure(self):
        scene = self.entry_scene()
        visible = scene["shots"][0]["layers"][0]
        hidden = deepcopy(visible); hidden.update(id="hidden", opacity=0)
        visible.pop("keyframes"); visible.update(x=180, y=110)
        scene["shots"][0]["layers"].append(hidden)
        unrelated = deepcopy(scene["shots"][0]); unrelated.update(id="S02", start_frame=8, end_frame=16)
        unrelated["layers"] = [deepcopy(hidden), *self.inert_roles({"midground"})]
        unrelated["layers"][0]["opacity"] = 1
        scene["shots"].append(unrelated); scene["total_frames"] = 16
        scene["transitions"] = [{"from": "S01", "to": "S02", "type": "foreground_match_cut",
                                 "start_frame": 8, "cut_frame": 8, "end_frame": 8}]
        renderer = Renderer(scene, self.root)
        times = renderer.sample_times(2)
        self.assertEqual(times, [2+((i+.5)/3-.5)*.5 for i in range(3)])
        self.assertFalse(renderer._exposure_guard["applied"])
        self.assertEqual(renderer._exposure_guard["effective_motion_bound_px"], 0)

    def test_native_motion_limit_does_not_weaken_at_preview_scale(self):
        for scene, frame in ((self.entry_scene(), 2), (self.surface_scene(), 13)):
            native = Renderer(scene, self.root, scale=1)
            preview = Renderer(scene, self.root, scale=.5)
            self.assertEqual(native.sample_times(frame), preview.sample_times(frame))
            self.assertEqual(native._exposure_guard["effective_motion_bound_px"],
                             preview._exposure_guard["effective_motion_bound_px"])

    def depth_exchange_scene(self):
        # The cut selects S2, but the registered overlap can still select the
        # S1 ordered world, including its independently moving red foreground.
        for name, color in (("a", (0, 60, 0, 255)), ("b", (0, 0, 60, 255))):
            Image.new("RGBA", (400, 220), color).save(self.root/(name+".png"))
        shots = []
        for index in (0, 1):
            layers = [{"id": name, "role": "midground", "kind": "image", "path": name+".png",
                       "size": [400, 220], "x": 200, "y": 120, "z": z}
                      for name, z in (("a", 0 if index == 0 else 100),
                                      ("b", 100 if index == 0 else 0))]
            if index == 0:
                layers.append({"id": "opposite-world-bar", "role": "foreground", "kind": "shape",
                               "size": [3, 140], "shape": "rectangle", "box": [0, 0, 2, 139],
                               "fill": "red", "z": -100, "y": 120,
                               "keyframes": [{"frame": 17, "x": 120, "easing": "linear"},
                                             {"frame": 19, "x": 520, "easing": "linear"}]})
            shots.append({"id": "S"+str(index+1), "start_frame": index*16,
                          "end_frame": (index+1)*16, "layers": layers+self.inert_roles({"midground"})})
        return {"schema": "mental-world-compositor/1", "width": 400, "height": 240,
                "fps": 24, "total_frames": 32, "background": "black", "shots": shots,
                "motion_blur": {"subframes": 3, "shutter": .5},
                "transitions": [{"from": "S1", "to": "S2", "type": "foreground_match_cut",
                                 "start_frame": 10, "cut_frame": 16, "end_frame": 22, "easing": "linear",
                                 "anchor_transfers": [{"outgoing_layer": name, "incoming_layer": name,
                                                      "mode": "same_object", "outgoing_object": name,
                                                      "incoming_object": name, "meaning": "Two opaque planes exchange depth."}
                                                     for name in ("a", "b")]}]}

    def test_foreground_depth_overlap_measures_the_visible_opposite_world(self):
        for count in (3, 5):
            with self.subTest(samples=count):
                renderer = Renderer(self.depth_exchange_scene(), self.root, subframes=count)
                picture = self.render_sampled(renderer, 18)
                columns = np.flatnonzero(picture[120, :, 0] > 10)
                bands = np.split(columns, np.flatnonzero(np.diff(columns) > 1)+1)
                self.assertGreater(len(columns), 0, "The opposite-world bar is actually visible in the delivered pixels")
                self.assertEqual(len(bands), 1, "Unmeasured opposite-world motion produces separated red bands")
                self.assertLessEqual(int(np.ptp(columns)), 7)
                before = renderer.scene["shots"][0]
                bar = next(row for row in before["layers"] if row["id"] == "opposite-world-bar")
                points = [plane_points([[0, 0], [3, 0], [3, 140], [0, 140]],
                                       project(bar, before.get("camera", {}), time, 400, 240), (3, 140))
                          for time in renderer.frame_evidence["sample_times"]]
                self.assertLessEqual(float(np.linalg.norm(np.ptp(np.stack(points), axis=0), axis=1).max()), 4)
                self.assertEqual(renderer._exposure_guard["requested_limiting_control"]["layer"], "opposite-world-bar")

    def test_foreground_cut_without_strict_depth_exchange_keeps_one_world(self):
        for depths in ((0, 100), (0, 0)):
            with self.subTest(incoming_depths=depths):
                scene = self.depth_exchange_scene()
                for name, z in zip(("a", "b"), depths):
                    next(row for row in scene["shots"][1]["layers"] if row["id"] == name)["z"] = z
                renderer = Renderer(scene, self.root)
                picture = np.asarray(renderer.render(18, finishing=False))
                self.assertEqual(int(picture[..., 0].max()), 0, "The discarded world's bar must stay invisible")
                self.assertEqual(renderer._effective_shutter, .5,
                                 "An invisible discarded world cannot shorten the real exposure")


if __name__ == "__main__":
    unittest.main()
