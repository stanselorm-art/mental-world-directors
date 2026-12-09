"""Actual alpha, raster identity, pose and exposure proofs for physical seams.

Small analytical fixtures establish implementation properties, never artistic
acceptance of a complete film or evidence that its sound was listened to.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

SCRIPTS = Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0, str(SCRIPTS))
from compositor.renderer import (Renderer, project, plane_matrix, projected_points,
                                 warp_plane, premultiply, fingerprint)
from compositor.transfers import (transfer_geometry, reading_surface_geometry,
                                  matrix_points)
from compositor.collage_transitions import (EXECUTION_OPERATIONS, prepare_scene,
    render_execution, enclosed_hole, seam_state, _silhouette, _portal_mask,
    _z_states, transform_plate, progress)


def layers(colour, width, height, *, hero_colour="white"):
    return [{"id": "ground", "kind": "shape", "role": "background", "size": [width, height],
             "shape": "rectangle", "box": [0, 0, width-1, height-1], "fill": colour,
             "x": width/2, "y": height/2, "z": 0},
            {"id": "context", "kind": "shape", "role": "midground", "size": [width//2, height//2],
             "shape": "rectangle", "fill": "#306040", "x": width*.25, "y": height*.65, "z": 0},
            {"id": "hero", "kind": "shape", "role": "foreground", "size": [width//5, height//3],
             "shape": "ellipse", "fill": hero_colour, "x": width*.72, "y": height*.42, "z": 0},
            {"id": "atmosphere", "kind": "shape", "role": "atmosphere", "size": [2, 2],
             "fill": "white", "opacity": 0}]


def scene(name=None, operation="wipe", parameters=None, *, width=160, height=90):
    spec = {"schema": "mental-world-compositor/1", "width": width, "height": height, "fps": 30,
            "total_frames": 90, "seed": 184, "background": "#142331",
            "motion_blur": {"subframes": 3, "shutter": .5},
            "finishing": {"grade": {"gain": [.8, .9, 1.1]}, "grain": {"strength": .023}},
            "shots": [{"id": "S1", "start_frame": 0, "end_frame": 30, "layers": layers("#b57b47", width, height)},
                      {"id": "S2", "start_frame": 30, "end_frame": 90, "layers": layers("#224b80", width, height, hero_colour="#e64e4b")}],
            "transitions": [{"id": "B1", "from": "S1", "to": "S2", "type": operation,
                             "start_frame": 22, "cut_frame": 30, "end_frame": 46}]}
    if name is not None: spec["transitions"][0]["execution"] = {"name": name, "parameters": deepcopy(parameters or {})}
    return spec


def seam():
    return {"kind": "speed_blur", "outgoing_vector": [1, .2], "incoming_vector": [2, .4],
            "outgoing_seconds": .22, "incoming_seconds": .25, "blur_px": 3, "distance_px": 12}


def torn_scene():
    spec = scene("torn_paper_rip", parameters={"incoming_hero_layer": "hero"})
    spec["shots"][1]["layers"][2]["physical_motion"] = {
        "preset": "rise_snap", "start_frame": 32, "settle_frame": 40,
        "residual": {"kind": "dramatic_hold", "reason": "A deliberate analytical hold isolates the tear endpoint"}}
    return spec


def pose(**values):
    return {"x": 80., "y": 45., "scale": 1., "scale_x": 1., "scale_y": 1.,
            "rotation": 0., "rotation_x": 0., "rotation_y": 0., "opacity": 1.,
            "focus_blur": 0., **values}


class PhysicalExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def portal_scene(self, *, hollow=True, end_scale=5.8):
        image = Image.new("RGBA", (180, 180)); draw = ImageDraw.Draw(image)
        draw.ellipse((1, 1, 178, 178), fill="#b49155")
        if hollow: draw.ellipse((30, 30, 150, 150), fill=(0, 0, 0, 0))
        image.save(self.root/"portal.png")
        spec = scene("portal_flythrough", "iris", {"portal_layer": "portal", "portal_end_scale": end_scale})
        spec["shots"][0]["layers"].append({"id": "portal", "kind": "image", "role": "foreground",
            "size": [180, 180], "path": "portal.png", "x": 80, "y": 45})
        return spec

    def silhouette_scene(self, alpha=255):
        image = Image.new("RGBA", (400, 220), (75, 92, 50, alpha)); image.save(self.root/"owner.png")
        spec = scene("silhouette_lens_wipe", "passing", {"layer": "owner", "cover_scale": 1,
            "incoming_role": "A real divider becomes the incoming scene's right-hand paper wing", "persists_until_frame": 70})
        spec["shots"][1]["layers"].append({"id": "owner", "kind": "image", "role": "foreground",
            "size": [400, 220], "path": "owner.png", "x": 80, "y": 45,
            "keyframes": [{"frame": 30, "x": 80, "scale": 1}, {"frame": 46, "x": 150, "scale": .20}]})
        return spec

    def test_exactly_seventeen_executions_keep_six_meanings(self):
        self.assertEqual(len(EXECUTION_OPERATIONS), 17)
        self.assertLessEqual(set().union(*EXECUTION_OPERATIONS.values()),
                            {"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"})
        spec = scene(); self.assertIs(prepare_scene(spec), spec)

    def test_tear_first_frame_is_actual_previous_finished_raster_and_random_access(self):
        renderer = Renderer(torn_scene(), self.root)
        first = renderer.render(30)
        evidence = deepcopy(renderer.frame_evidence["collage_executions"]["B1"])
        previous = renderer.render(29)
        self.assertEqual(first.tobytes(), previous.tobytes())
        self.assertEqual(evidence["snapshot_rgb_sha256"], hashlib.sha256(previous.tobytes()).hexdigest())
        self.assertTrue(evidence["exact_first_frame"])
        self.assertFalse(evidence["fibre_edges_visible"])
        self.assertEqual(evidence["snapshot_output_frame"], 29)
        second = renderer.render(31)
        self.assertNotEqual(second.tobytes(), first.tobytes())
        self.assertTrue(renderer.frame_evidence["collage_executions"]["B1"]["fibre_edges_visible"])
        self.assertEqual(renderer.render(30).tobytes(), first.tobytes())
        # Changing the finishing frame/grade would visibly alter this grain-
        # and colour-bearing raster. Reusing the raw shot is not equivalent.
        self.assertNotEqual(renderer.render(29, finishing=False).tobytes(), previous.tobytes())

    def test_tear_snapshot_uses_delivered_cadence_hook(self):
        class TwoFrameHolds(Renderer):
            def delivery_source_frame(self, output_frame):
                start = 0 if output_frame < 30 else 30
                return start+2*((output_frame-start)//2)
        renderer = TwoFrameHolds(torn_scene(), self.root)
        first = renderer.render(30)
        evidence = renderer.frame_evidence["collage_executions"]["B1"]
        self.assertEqual(evidence["snapshot_source_frame"], 28)
        self.assertEqual(first.tobytes(), renderer.render(29).tobytes())
        self.assertNotEqual(first.tobytes(), Renderer(torn_scene(), self.root).render(29).tobytes())

    def test_tear_finishes_before_window_exit_without_blank_texture_substitution(self):
        spec = torn_scene(); renderer = Renderer(spec, self.root)
        tear = renderer.render(45, finishing=False)
        # At this frame both original halves have left the delivered viewport.
        after = renderer.shot(renderer.scene["shots"][1], 45)
        expected = np.uint8(np.rint(after[..., :3]*255))
        np.testing.assert_array_equal(np.asarray(tear), expected)
        self.assertIn("collage_execution", renderer.frame_evidence["registered_exposure_guard"]["effective_by_kind_px"])

    def test_tear_rejects_false_hero_delay_and_copy_conflict(self):
        spec = torn_scene(); spec["shots"][1]["layers"][2]["physical_motion"]["start_frame"] = 38
        with self.assertRaisesRegex(ValueError, "real physical entrance"): Renderer(spec, self.root)
        spec = torn_scene(); spec["transitions"][0]["protected_layers"] = ["hero"]
        with self.assertRaisesRegex(ValueError, "protected-copy"): Renderer(spec, self.root)

    def test_showpiece_parameter_typos_and_false_resolved_values_fail(self):
        spec = torn_scene(); spec["transitions"][0]["execution"]["parameters"]["distnace_px"] = 99
        with self.assertRaisesRegex(ValueError, "Unknown torn_paper_rip"): Renderer(spec, self.root)
        spec = self.portal_scene(); spec["transitions"][0]["execution"]["parameters"]["inner_end_scale"] = .25
        with self.assertRaisesRegex(ValueError, "counter-scale"): Renderer(spec, self.root)

    def test_portal_counter_scale_and_real_aperture_takeover_are_exact(self):
        renderer = Renderer(self.portal_scene(), self.root)
        item = renderer.scene["transitions"][0]; before, after = renderer.scene["shots"]
        np.testing.assert_array_equal(render_execution(renderer, item, before, after, 22), renderer.shot(before, 22))
        for frame in (22, 24.5, 28.5, 30):
            actual = render_execution(renderer, item, before, after, frame)
            record = renderer._collage_evidence["B1"]
            self.assertAlmostEqual(record["outer_scale"]*record["inner_scale"], 1., places=14)
            self.assertAlmostEqual(record["effective_scale"], 1., places=14)
            if frame == 30:
                np.testing.assert_array_equal(actual, renderer.shot(after, 30))
                self.assertEqual(record["aperture_min_alpha"], 1.)
        # Incoming world stays in its actual viewport coordinates; the old
        # upstream 1.45 -> 1.42 mismatch cannot be expressed as a valid plan.
        spec = self.portal_scene(); spec["transitions"][0]["execution"]["parameters"]["incoming_start_scale"] = 1.42
        with self.assertRaisesRegex(ValueError, "exactly 1"): Renderer(spec, self.root)

    def test_portal_rejects_solid_object_and_insufficient_takeover_hole(self):
        for spec, message in ((self.portal_scene(hollow=False), "enclosed"),):
            renderer = Renderer(spec, self.root)
            with self.assertRaisesRegex(ValueError, message): renderer.render(28)
        spec = self.portal_scene(end_scale=1.01)
        with self.assertRaisesRegex(ValueError, "aperture at takeover"):
            Renderer(spec, self.root).render(30)

    def test_hole_flood_fill_retains_real_inner_transparency_only(self):
        alpha = np.zeros((30, 40), np.float32); alpha[3:27, 4:36] = 1.; alpha[9:21, 12:28] = 0
        hole = enclosed_hole(alpha)
        self.assertEqual(float(hole[0, 0]), 0); self.assertEqual(float(hole[15, 20]), 1)
        self.assertEqual(float(hole[5, 6]), 0)
        alpha[0:10, 18] = 0
        self.assertFalse(np.any(enclosed_hole(alpha)))

    def test_incoming_silhouette_is_opaque_and_matches_authored_exit_pose(self):
        renderer = Renderer(self.silhouette_scene(), self.root)
        item = renderer.scene["transitions"][0]; before, after = renderer.scene["shots"]
        entering, _ = _silhouette(renderer, item, after, 22)
        self.assertFalse(np.any(entering[..., 3]))
        covered, _ = _silhouette(renderer, item, after, 30)
        self.assertEqual(float(covered[..., 3].min()), 1.)
        renderer.render(30)
        self.assertEqual(renderer.frame_evidence["collage_executions"]["B1"]["cut_min_alpha"], 1.)
        ending, final_pose = _silhouette(renderer, item, after, 46)
        authored = renderer.shot(after, 46, only_layer="owner", transparent=True)
        np.testing.assert_allclose(ending, authored, atol=1/255)
        self.assertEqual(final_pose["x"], 150)
        self.assertTrue(np.any(authored[..., 3]))

    def test_silhouette_persistence_is_once_per_frozen_source_not_per_sample(self):
        spec = self.silhouette_scene(); renderer = Renderer(spec, self.root)
        with patch.object(renderer, "shot", wraps=renderer.shot) as draw:
            renderer.render(24); renderer.render(25); renderer.render(30)
        persistence = [call for call in draw.call_args_list
                       if call.kwargs.get("only_layer") == "owner" and call.args[1] >= 46]
        self.assertEqual([call.args[1] for call in persistence], list(range(46, 70)))
        record = renderer.frame_evidence["collage_executions"]["B1"]
        self.assertEqual(record["persistence_input_fingerprint"], renderer._collage_input_fingerprint)
        self.assertEqual(record["cut_delivery_exposure_min_alpha"], 1.)
        Image.new("RGBA", (400, 220), (75, 92, 50, 254)).save(self.root/"owner.png")
        changed = Renderer(spec, self.root)
        self.assertNotEqual(changed._collage_input_fingerprint, renderer._collage_input_fingerprint)
        with self.assertRaisesRegex(ValueError, "silhouette at cut"): changed.render(30)

    def test_translucent_or_disappearing_silhouette_cannot_claim_full_cover(self):
        with self.assertRaisesRegex(ValueError, "silhouette at cut"):
            Renderer(self.silhouette_scene(254), self.root).render(30)
        spec = self.silhouette_scene(); spec["shots"][1]["layers"][-1]["keyframes"][-1]["x"] = 1000
        with self.assertRaisesRegex(ValueError, "not visible"):
            Renderer(spec, self.root).render(32)
        # A hidden intermediate frame cannot be hidden by two visible ends.
        spec = self.silhouette_scene(); spec["shots"][1]["layers"][-1]["keyframes"] += [
            {"frame": 55, "opacity": 0}, {"frame": 56, "opacity": 1}]
        spec["shots"][1]["layers"][-1]["keyframes"][1]["opacity"] = 1
        with self.assertRaisesRegex(ValueError, "frame 55"):
            Renderer(spec, self.root).render(32)

    def test_z_sweep_has_real_opposite_rotations_and_no_empty_corners(self):
        for size in ((320, 180), (160, 90)):
            renderer = Renderer(scene("z_rotation_sweep", "dissolve", width=size[0], height=size[1]), self.root)
            item = renderer.scene["transitions"][0]; before, after = renderer.scene["shots"]
            for frame in (22, 25, 29.99, 30, 35, 45.99):
                actual = render_execution(renderer, item, before, after, frame)
                self.assertGreaterEqual(float(actual[..., 3].min()), 1-1e-7)
                left, right = _z_states(renderer, item, frame)
                self.assertLessEqual(left["rotation"], 0); self.assertGreaterEqual(right["rotation"], 0)
            renderer.render(28)
            self.assertLessEqual(renderer.frame_evidence["registered_exposure_guard"]["effective_motion_bound_px"], 4.)

    def test_speed_blur_vectors_match_and_actual_travel_does_not_reverse(self):
        spec = scene("z_rotation_sweep", "cut"); spec["transitions"][0]["seam"] = seam()
        renderer = Renderer(spec, self.root); item = renderer.scene["transitions"][0]
        self.assertEqual(item["type"], "foreground_match_cut")
        outgoing = [seam_state(item, f, "outgoing") for f in (24, 27, 29.9)]
        incoming = [seam_state(item, f, "incoming") for f in (30, 33, 37.5)]
        self.assertTrue(all(b["x"] > a["x"] for a,b in zip(outgoing, outgoing[1:])))
        self.assertTrue(all(b["x"] > a["x"] for a,b in zip(incoming, incoming[1:])))
        self.assertTrue(all(b["blur_px"] > a["blur_px"] for a,b in zip(outgoing, outgoing[1:])))
        self.assertTrue(all(b["blur_px"] < a["blur_px"] for a,b in zip(incoming, incoming[1:])))
        spec["transitions"][0]["seam"]["incoming_vector"] = [-1, -.2]
        with self.assertRaisesRegex(ValueError, "same direction"): Renderer(spec, self.root)

    def test_cut_seam_missing_zero_blur_or_too_short_fails(self):
        spec = scene("z_rotation_sweep", "foreground_match_cut")
        with self.assertRaisesRegex(ValueError, "needs its speed_blur"): Renderer(spec, self.root)
        spec["transitions"][0]["seam"] = seam(); spec["transitions"][0]["seam"]["blur_px"] = 0
        with self.assertRaisesRegex(ValueError, "outside"): Renderer(spec, self.root)
        spec["transitions"][0]["seam"] = seam(); spec["transitions"][0]["end_frame"] = 35
        with self.assertRaisesRegex(ValueError, "intervals"): Renderer(spec, self.root)

    def test_source_assets_and_execution_code_are_in_render_fingerprint(self):
        spec = self.portal_scene(); before, payload = fingerprint(spec, self.root, 1, 3)
        self.assertIn("collage_transitions.py", payload["code"])
        self.assertIn(str(self.root/"portal.png"), payload["assets"])
        with Image.open(self.root/"portal.png") as source: altered = source.copy()
        altered.putpixel((5, 5), (123, 55, 66, 255)); altered.save(self.root/"portal.png")
        after, _ = fingerprint(spec, self.root, 1, 3)
        self.assertNotEqual(before, after)


class ProjectiveRegistrationTests(unittest.TestCase):
    def test_tilted_protected_copy_keeps_actual_opaque_glyph_pixels(self):
        from test_compositor_transfers import RendererTransferTests
        fixture = RendererTransferTests(); fixture.setUp(); self.addCleanup(fixture.doCleanups)
        spec = fixture.surface_scene(component=True)
        for index, shot in enumerate(spec["shots"]):
            copy = next(row for row in shot["layers"] if row["id"] == "copy")
            copy.update(rotation_x=18 if index == 0 else -16, rotation_y=-25 if index == 0 else 30,
                        perspective=600, pivot=[.25, .7])
        renderer = Renderer(spec, fixture.root)
        for frame in (14, 15, 16, 18):
            owner = 0 if frame < 16 else 1
            for sample in renderer.sample_times(frame):
                copy = renderer.shot(renderer.scene["shots"][owner], sample,
                                     only_layers=["copy", "disclosure"], transparent=True)
                ink = (copy[..., 3] >= 1-1e-6) & np.all(copy[..., :3] <= .001, axis=2)
                self.assertGreater(int(ink.sum()), 8)
                actual = renderer.instantaneous(sample)
                np.testing.assert_allclose(actual[ink], copy[ink], atol=1/255)
            renderer.render(frame, finishing=False)
            self.assertLessEqual(renderer.frame_evidence["registered_exposure_guard"]["effective_motion_bound_px"], 4.)

    def test_registered_projective_endpoints_preserve_true_material_corners(self):
        a = pose(rotation_x=22, rotation_y=-35, rotation=7, pivot=[.2, .7], perspective=450, x=55)
        b = pose(rotation_x=-12, rotation_y=40, rotation=-9, pivot=[.8, .1], perspective=630, x=115)
        sizes = (100, 70), (75, 95); common = (100, 95)
        for u, original, size in ((0, a, sizes[0]), (1, b, sizes[1])):
            current = transfer_geometry(a, b, *sizes, common, u, u)
            corners = lambda extent: [[0, 0], [extent[0], 0], list(extent), [0, extent[1]]]
            np.testing.assert_allclose(projected_points(corners(common), current, common),
                                       projected_points(corners(size), original, size), atol=1e-10)
        middle = transfer_geometry(a, b, *sizes, common, .4, .4)
        self.assertNotEqual(middle["rotation_x"], 0)
        self.assertIn("pivot", middle)

    def test_projective_crop_preserves_every_source_pixel_mapping(self):
        original = pose(rotation_x=26, rotation_y=32, pivot=[.1, .8], perspective=800)
        size = (120, 80); box = (9, 11, 105, 71)
        cropped = Renderer.painted_surface_pose(original, size, box)
        coords = np.array([[0, 0], [96, 0], [96, 60], [0, 60], [48, 30]])
        np.testing.assert_allclose(projected_points(coords, cropped, (96, 60)),
                                   projected_points(coords+[9, 11], original, size), atol=1e-10)

    def test_projective_reading_union_encloses_real_owned_copy_and_is_continuous(self):
        a = pose(x=60, rotation_y=-28, rotation_x=16, perspective=450)
        b = pose(x=110, rotation_y=35, rotation_x=-12, perspective=650)
        sizes = (70, 45), (110, 60); common = (110, 60)
        corners = lambda extent: [[0, 0], [extent[0], 0], list(extent), [0, extent[1]]]
        middles = []
        for first_half in (True, False):
            for u in (0, .25, .75, 1):
                actual = reading_surface_geometry(a, b, *sizes, common, u, u, first_half, project_matrix=plane_matrix)
                self.assertIn("_plane_matrix", actual)
                owned, size = (a, sizes[0]) if first_half else (b, sizes[1])
                points = projected_points(corners(size), owned, size)
                inverse = np.linalg.inv(plane_matrix(actual, common))
                homogeneous = inverse@np.column_stack((points, np.ones(4))).T
                mapped = (homogeneous[:2]/homogeneous[2]).T
                self.assertTrue(np.all(mapped >= -1e-8)); self.assertTrue(np.all(mapped <= np.array(common)+1e-8))
                if first_half and u == 1 or not first_half and u == 0:
                    middles.append(projected_points(corners(common), actual, common))
        np.testing.assert_allclose(*middles, atol=1e-8)


class FinishedScenePlateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from build_look_profile import build_profile
        from look_profile import load_profile
        cls.temp = tempfile.TemporaryDirectory(); cls.root = Path(cls.temp.name)
        cls.path = cls.root/"look_profile.json"
        build_profile(kit={"schema": "documentary-brand-kit/1", "name": "Physical scene plate fixture", "fictional": True,
                           "fonts": {"display": "lato-bold", "text": "lato-regular", "numerals": "lato-bold"}},
                      output=cls.path)
        cls.profile = load_profile(cls.path)

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_finished_full_scene_plate_matches_native_and_retains_exact_tear(self):
        from export_native_plate import export_plate, native_scene_group
        with tempfile.TemporaryDirectory(dir=self.root) as directory:
            folder = Path(directory); image_path = folder/"object.png"
            Image.new("RGBA", (32, 30), "#908040").save(image_path)
            spec = torn_scene(); spec["shots"][0]["layers"][2].update(kind="image", path=folder.name+"/object.png")
            value = {"schema": "documentary-native-plate/1", "kind": "scene", "look_profile": "../look_profile.json",
                     "fps": 30, "start_frame": 29, "end_frame": 33, "spec": spec}
            specification = folder/"scene-plate.json"; specification.write_text(json.dumps(value))
            output = folder/"plates"; report = export_plate(specification, output)
            self.assertEqual(report["status"], "complete")
            self.assertIn("Opaque full composition", report["alpha"])
            self.assertIn("Already fully graded", report["finishing_scope"])
            self.assertIn(str(image_path), report["inputs"]["motion_assets"])
            self.assertIn("scripts/compositor/collage_transitions.py", report["inputs"]["code"])
            renderer = Renderer(native_scene_group(value, self.profile), self.root)
            decoded = {}
            for frame in range(29, 33):
                with Image.open(output/report["frames"][str(frame)]["file"]) as image:
                    decoded[frame] = image.tobytes()
                    self.assertEqual(image.getextrema()[3], (255, 255))
                    self.assertEqual(image.convert("RGB").tobytes(), renderer.render(frame).tobytes())
            self.assertEqual(decoded[29], decoded[30])
            record = report["frames"]["30"]["source_metadata"]["native_scene"]
            self.assertTrue(record["render_evidence"]["collage_executions"]["B1"]["exact_first_frame"])
            target = output/report["frames"]["31"]["file"]; preserved = target.read_bytes(); target.write_bytes(b"broken")
            export_plate(specification, output, resume=True)
            self.assertEqual(target.read_bytes(), preserved)
            checkpoint = (output/"plate_checkpoint.json").read_bytes()
            Image.new("RGBA", (32, 30), "#408090").save(image_path)
            with self.assertRaisesRegex(ValueError, "inputs changed"): export_plate(specification, output, resume=True)
            self.assertEqual((output/"plate_checkpoint.json").read_bytes(), checkpoint)

    def test_finished_scene_plate_rejects_second_profile_resizing_and_wrong_clock(self):
        from export_native_plate import validate_spec
        value = {"schema": "documentary-native-plate/1", "kind": "scene", "look_profile": "look_profile.json",
                 "fps": 30, "start_frame": 29, "end_frame": 33, "spec": torn_scene()}
        wrong = deepcopy(value); wrong["spec"]["look_profile"] = "other.json"
        with self.assertRaisesRegex(ValueError, "outer plate level"): validate_spec(wrong)
        wrong = deepcopy(value); wrong["canvas_size"] = [80, 45]
        with self.assertRaisesRegex(ValueError, "canvas_size"): validate_spec(wrong)
        wrong = deepcopy(value); wrong["fps"] = 24
        with self.assertRaisesRegex(ValueError, "FPS must match"): validate_spec(wrong)


if __name__ == "__main__":
    unittest.main()
