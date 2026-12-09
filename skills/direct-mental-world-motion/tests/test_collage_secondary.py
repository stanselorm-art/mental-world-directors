"""Independent pixel and invalid-input checks for secondary collage cuts.

All images are small local analytical fixtures. These tests prove renderer
behaviour and rejection of false source declarations, not creative acceptance.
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
from compositor.collage_secondary import prepare_secondary, render_secondary, exposure_controls
from compositor.collage_transitions import EXECUTION_OPERATIONS, field, world
from compositor.renderer import Renderer


class CollageSecondaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="collage-secondary-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        image = Image.new("RGBA", (64, 48), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((3, 3, 60, 44), fill=(20, 235, 70, 255))
        draw.rectangle((29, 8, 34, 39), fill="white")
        draw.rectangle((15, 21, 48, 26), fill="white")
        image.save(self.root / "hero.png")
        alternate = image.copy()
        ImageDraw.Draw(alternate).ellipse((22, 15, 42, 34), fill=(255, 180, 0, 255))
        alternate.save(self.root / "other.png")
        colors = [(180, 20, 30), (20, 50, 190), (170, 130, 20), (90, 20, 140),
                  (20, 140, 120), (120, 80, 20), (190, 70, 80), (40, 120, 180)]
        for i, color in enumerate(colors+colors[:4]):
            picture = Image.new("RGBA", (160, 120), (*color, 255))
            ImageDraw.Draw(picture).rectangle((8+i*3, 8, 20+i*3, 110), fill=(240, 240, 240, 255))
            picture.save(self.root / f"background-{i}.png")
        frame = Image.new("RGBA", (80, 64))
        ImageDraw.Draw(frame).rectangle((0, 0, 79, 63), outline=(230, 180, 40, 255), width=6)
        frame.save(self.root / "frame.png")

    @staticmethod
    def inert(present):
        return [{"id": "inert-"+role, "kind": "shape", "shape": "rectangle", "role": role,
                 "size": [1, 1], "fill": "black", "opacity": 0}
                for role in ("background", "midground", "foreground", "atmosphere") if role not in present]

    @staticmethod
    def image(name, path, size, role="midground", **extra):
        return {"id": name, "kind": "image", "path": path, "size": list(size),
                "role": role, "x": 80, "y": 60, **extra}

    def scene(self, name, params=None, *, fps=30, start=70, cut=90, end=150):
        shots = []
        for i in range(2):
            layers = [self.image("background", f"background-{i}.png", (160, 120), "background"),
                      self.image("hero", "hero.png", (64, 48)),
                      *self.inert({"background", "midground"})]
            shots.append({"id": "S"+str(i+1), "start_frame": 0 if i == 0 else cut,
                          "end_frame": cut if i == 0 else 190, "layers": layers})
        kind = sorted(EXECUTION_OPERATIONS[name])[0]
        item = {"from": "S1", "to": "S2", "type": kind, "start_frame": start,
                "cut_frame": cut, "end_frame": end,
                "execution": {"name": name, "parameters": params or {}}}
        if kind == "foreground_match_cut":
            item["seam"] = {"kind": "speed_blur", "outgoing_vector": [1, 0],
                            "incoming_vector": [1, 0], "distance_px": 5, "blur_px": 1}
        return {"schema": "mental-world-compositor/1", "width": 160, "height": 120,
                "fps": fps, "total_frames": 190, "seed": 71, "background": "#e8dfca",
                "motion_blur": {"subframes": 3, "shutter": .5}, "shots": shots,
                "transitions": [item]}

    def renderer(self, scene, scale=1):
        renderer = Renderer(scene, self.root, scale=scale)
        # Palette-only diagnostic fixture, attached after the production scene
        # validator. It exercises material role lookup without pretending this
        # tiny scene is a full Documentary Grade brand profile.
        renderer.profile = {"palette": {"paper": "#e8dfca", "paper_ink": "#18212b"}}
        return renderer

    @staticmethod
    def sample(renderer, frame):
        item = renderer.scene["transitions"][0]
        before, after = renderer.scene["shots"]
        return render_secondary(renderer, item, before, after, frame)

    def matched_scene(self, name):
        params = {"outgoing_layer": "hero", "incoming_layer": "hero", "blur_px": 0}
        if name == "match_zoom_out": params["frame_layer"] = "frame"
        scene = self.scene(name, params)
        if name == "rack_focus_punch_in":
            scene["shots"][0]["layers"][1]["scale"] = .70
            scene["shots"][1]["layers"][1]["scale"] = 1.4
        else:
            scene["shots"][0]["layers"][1]["scale"] = 2
            scene["shots"][1]["layers"].insert(2, self.image("frame", "frame.png", (80, 64), "foreground"))
        return scene

    def assert_associated(self, actual):
        self.assertTrue(np.all(np.isfinite(actual)))
        self.assertGreaterEqual(float(actual.min()), -1e-6)
        self.assertLessEqual(float(actual.max()), 1+1e-6)
        self.assertTrue(np.all(actual[..., :3] <= actual[..., 3:4]+1e-6))
        self.assertGreaterEqual(float(actual[..., 3].min()), 1-1/255)

    def test_real_matched_rack_has_one_pose_at_cut_and_exact_settled_handle(self):
        renderer = self.renderer(self.matched_scene("rack_focus_punch_in"))
        before = self.sample(renderer, 89.999)
        after = self.sample(renderer, 90.001)
        # Source cross is white; the different colored room cannot satisfy this
        # oracle. Its support reaches the same actual close-up on both sides.
        mask = lambda array: np.all(array[..., :3] > .95, axis=2)
        left, right = mask(before)[25:95, 35:125], mask(after)[25:95, 35:125]
        self.assertLess(np.count_nonzero(left ^ right), 8)
        np.testing.assert_array_equal(self.sample(renderer, 150), world(renderer, renderer.scene["shots"][1], 150))
        self.assertGreater(np.count_nonzero(mask(after)[25:95, 35:125]),
                           2*np.count_nonzero(mask(self.sample(renderer, 70))[25:95, 35:125]))

    def test_rack_rejects_different_source_and_false_closeup(self):
        scene = self.matched_scene("rack_focus_punch_in")
        scene["shots"][1]["layers"][1]["path"] = "other.png"
        with self.assertRaisesRegex(ValueError, "identical inventoried"):
            self.renderer(scene)
        scene = self.matched_scene("rack_focus_punch_in")
        scene["shots"][1]["layers"][1]["scale"] = .8
        with self.assertRaisesRegex(ValueError, "real authored"):
            self.renderer(scene)

    def test_zoom_out_uses_real_smaller_picture_and_surrounding_frame(self):
        renderer = self.renderer(self.matched_scene("match_zoom_out"))
        a, b = self.sample(renderer, 75), self.sample(renderer, 145)
        green = lambda value: (value[..., 1] > .65) & (value[..., 0] < .2) & (value[..., 2] < .5)
        self.assertGreater(np.count_nonzero(green(a)), 1.5*np.count_nonzero(green(b)))
        self.assertGreater(np.count_nonzero((b[..., 0] > .8) & (b[..., 1] > .6) & (b[..., 2] < .3)), 100)
        np.testing.assert_array_equal(self.sample(renderer, 150), world(renderer, renderer.scene["shots"][1], 150))
        scene = self.matched_scene("match_zoom_out")
        scene["shots"][1]["layers"][2]["size"] = [40, 32]
        with self.assertRaisesRegex(ValueError, "surround"):
            self.renderer(scene)

    def test_zoom_out_rejects_a_large_opaque_rectangle_called_a_frame(self):
        scene = self.matched_scene("match_zoom_out")
        scene["shots"][1]["layers"][2]["path"] = "background-0.png"
        scene["shots"][1]["layers"][2]["fit"] = "cover"
        renderer = self.renderer(scene)
        with self.assertRaisesRegex(ValueError, "enclosed transparent frame aperture"):
            self.sample(renderer, 100)

    def test_exponential_dive_enlarges_actual_anchor_without_empty_corners(self):
        renderer = self.renderer(self.scene("exponential_zoom_dive", {"anchor_layer": "hero", "blur_px": 0}))
        original, late = self.sample(renderer, 70), self.sample(renderer, 89)
        green = lambda a: (a[..., 1] > .7) & (a[..., 0] < .2) & (a[..., 2] < .5)
        self.assertGreater(np.count_nonzero(green(late)), 2*np.count_nonzero(green(original)))
        for frame in (71, 84, 89.7, 90, 100, 149.9): self.assert_associated(self.sample(renderer, frame))

    def test_exponential_dive_has_multiplicative_equal_time_scale_intervals(self):
        renderer = self.renderer(self.scene("exponential_zoom_dive", {"anchor_layer": "hero", "zoom": 2.4}))
        item = renderer.scene["transitions"][0]
        scales = [np.linalg.norm(exposure_controls(renderer, item, *renderer.scene["shots"], frame)[0][1][1]
                                 -exposure_controls(renderer, item, *renderer.scene["shots"], frame)[0][1][0])/160
                  for frame in (75, 80, 85)]
        np.testing.assert_allclose(scales, [2.4**.25, 2.4**.5, 2.4**.75], rtol=1e-10)
        self.assertAlmostEqual(scales[1]/scales[0], scales[2]/scales[1])

    def crumple_scene(self, *, transparent_lip=False):
        scene = self.scene("crumple_toss", {"container_back_layer": "container-back", "occluder_layer": "lip",
                           "opening_box": [100, 58, 60, 22], "landing_box": [110, 85, 35, 25]})
        back = {"id": "container-back", "kind": "shape", "role": "midground", "size": [70, 70],
                "shape": "rectangle", "box": [0, 0, 69, 69], "fill": "#142b38", "x": 130, "y": 85}
        layer = ({"id": "lip", "kind": "shape", "role": "foreground", "size": [60, 40],
                  "shape": "rectangle", "box": [0, 0, 59, 39], "fill": "#284f61", "x": 130, "y": 100}
                 if not transparent_lip else self.image("lip", "frame.png", (60, 40), "foreground", x=130, y=100))
        scene["shots"][1]["layers"][2:2] = [back, layer]
        return scene

    def test_crumple_has_five_real_states_and_lands_behind_actual_alpha(self):
        renderer = self.renderer(self.crumple_scene())
        pictures = [self.sample(renderer, frame) for frame in (70, 73, 76, 79, 82)]
        self.assertEqual(len({picture.tobytes() for picture in pictures}), 5)
        for picture in pictures: self.assert_associated(picture)
        landed = self.sample(renderer, 120)
        expected = world(renderer, renderer.scene["shots"][1], 120)
        np.testing.assert_array_equal(landed, expected)
        self.assertEqual(renderer._collage_evidence["S1/S2"]["final_unoccluded_alpha"], 0)
        self.assertGreaterEqual(renderer._collage_evidence["S1/S2"]["entry_ball_fraction_in_opening"], .99)

    def test_crumple_rejects_declared_rectangle_with_transparent_landing_hole(self):
        renderer = self.renderer(self.crumple_scene(transparent_lip=True))
        with self.assertRaisesRegex(ValueError, "actual incoming occluder alpha"):
            self.sample(renderer, 108)

    def test_crumple_rejects_no_container_back_or_blocked_opening(self):
        scene = self.crumple_scene()
        scene["transitions"][0]["execution"]["parameters"].pop("container_back_layer")
        with self.assertRaisesRegex(ValueError, "container back"):
            self.renderer(scene)
        scene = self.crumple_scene()
        lip = next(row for row in scene["shots"][1]["layers"] if row["id"] == "lip")
        lip.update(size=[60, 70], box=[0, 0, 59, 69], y=85)
        renderer = self.renderer(scene)
        with self.assertRaisesRegex(ValueError, "unobstructed opening"):
            self.sample(renderer, 108)

    def solid_worlds(self, name, params=None):
        scene = self.scene(name, params)
        for shot, color in zip(scene["shots"], ("#bd2434", "#2348bc")):
            shot["layers"] = [{"id": "field", "kind": "shape", "role": "background", "size": [160, 120],
                               "shape": "rectangle", "box": [0, 0, 159, 119], "fill": color, "x": 80, "y": 60}, *self.inert({"background"})]
        return scene

    def test_torn_and_brush_masks_have_distinct_spatial_ownership(self):
        torn = self.renderer(self.solid_worlds("torn_paper_expand", {"blur_px": 0}))
        brush = self.renderer(self.solid_worlds("brush_reveal"))
        a, b = self.sample(torn, 76), self.sample(brush, 76)
        self.assertFalse(np.array_equal(a, b))
        self.assertTrue(np.allclose(a[60, 80, :3], [35/255, 72/255, 188/255]))
        self.assertTrue(np.allclose(a[1, 80, :3], [189/255, 36/255, 52/255]))
        self.assertTrue(np.allclose(b[60, 1, :3], [35/255, 72/255, 188/255]))
        self.assertTrue(np.allclose(b[60, 155, :3], [189/255, 36/255, 52/255]))
        # Fine, irregular ownership edges are not a constant full-image blend.
        for picture in (a, b):
            colors = np.unique(np.round(picture[..., :3]*255).reshape(-1, 3), axis=0)
            self.assertGreater(len(colors), 2)
            self.assert_associated(picture)

    def test_burn_has_actual_ink_edge_and_irregular_clean_opening(self):
        renderer = self.renderer(self.solid_worlds("burnt_edge_reveal"))
        middle = self.sample(renderer, 112)
        self.assert_associated(middle)
        # Soot is lower-valued than either clean world; a plain crossfade can
        # never produce it. The clean incoming center also survives unchanged.
        self.assertGreater(np.count_nonzero(np.max(middle[..., :3], axis=2) < .3), 50)
        self.assertGreater(np.count_nonzero(np.all(np.isclose(middle[..., :3], [35/255, 72/255, 188/255]), axis=2)), 500)
        self.assertFalse(np.array_equal(middle, np.flip(middle, axis=1)))

    def test_page_flip_moves_one_hinged_plane_and_returns_clean_room(self):
        renderer = self.renderer(self.solid_worlds("page_flip"))
        candidates = [self.sample(renderer, frame) for frame in (71, 74, 75, 76, 77, 78)]
        red = np.array([189, 36, 52])/255
        blue = np.array([35, 72, 188])/255
        self.assertTrue(any(np.count_nonzero(np.all(np.isclose(p[..., :3], red), axis=2)) > 50 and
                            np.count_nonzero(np.all(np.isclose(p[..., :3], blue), axis=2)) > 50 for p in candidates))
        for picture in candidates: self.assert_associated(picture)
        np.testing.assert_array_equal(self.sample(renderer, 150), world(renderer, renderer.scene["shots"][1], 150))

    def test_match_position_checks_actual_projected_landmarks(self):
        params = {"outgoing_layer": "hero", "incoming_layer": "hero",
                  "outgoing_point": [.5, .5], "incoming_point": [.5, .5]}
        scene = self.scene("match_position_dissolve", params)
        scene["shots"][1]["layers"][1]["path"] = "other.png"
        scene["shots"][1]["layers"][1]["x"] = 82
        renderer = self.renderer(scene)
        self.assertEqual(renderer.scene["transitions"][0]["_collage"]["params"]["landmark_error_px"], 2)
        self.assert_associated(self.sample(renderer, 100))
        scene["shots"][1]["camera"] = {"x": -2}
        with self.assertRaisesRegex(ValueError, "two native pixels"):
            self.renderer(scene)

    def test_match_position_cannot_align_only_the_cut_and_drift_during_dissolve(self):
        scene = self.scene("match_position_dissolve", {"outgoing_layer": "hero", "incoming_layer": "hero",
                                                       "outgoing_point": [.5, .5], "incoming_point": [.5, .5]})
        scene["shots"][1]["layers"][1]["keyframes"] = [{"frame": 90, "x": 80}, {"frame": 110, "x": 100}]
        renderer = self.renderer(scene)
        with self.assertRaisesRegex(ValueError, "during the visible dissolve"):
            self.sample(renderer, 110)

    def montage_scene(self, cadence="fixed_six_frames", count=4):
        scene = self.scene("anchor_locked_montage", {"hero_layer": "hero", "outgoing_hero_layer": "hero",
                           "background_layers": ["bg"+str(i) for i in range(count)], "cadence": cadence})
        scene["shots"][1]["layers"] = [self.image("bg"+str(i), f"background-{i}.png", (160, 120), "background") for i in range(count)]
        scene["shots"][1]["layers"] += [self.image("hero", "hero.png", (64, 48)), *self.inert({"background", "midground"})]
        return scene

    def test_montage_changes_real_backdrops_and_keeps_identical_hero_pixels(self):
        renderer = self.renderer(self.montage_scene())
        frames = [self.sample(renderer, frame) for frame in (91, 97, 103, 109)]
        for picture in frames[1:]: np.testing.assert_array_equal(picture[50:70, 74:86], frames[0][50:70, 74:86])
        self.assertEqual(len({picture[10:30, 110:150].tobytes() for picture in frames}), 4)
        p = renderer.scene["transitions"][0]["_collage"]["params"]
        self.assertEqual(p["tick_frames"], [90, 96, 102, 108])
        self.assertEqual(renderer._collage_evidence["S1/S2"]["hero_source_frame"], 90)

    def test_accelerating_montage_uses_exact_rational_intervals(self):
        renderer = self.renderer(self.montage_scene("accelerating", 6))
        p = renderer.scene["transitions"][0]["_collage"]["params"]
        self.assertEqual(p["tick_frames"], [90, 101, 111, 119, 127, 133])
        self.assertEqual(p["interval_frames"], [11, 10, 8, 8, 6, 7])
        self.assertEqual(p["cadence_end_frame"], 140)
        self.assertNotEqual(p["interval_frames"], [6]*6)

    def test_montage_accepts_every_authored_source_that_fits_the_timeline(self):
        renderer = self.renderer(self.montage_scene(count=10))
        p = renderer.scene["transitions"][0]["_collage"]["params"]
        self.assertEqual(len(p["tick_frames"]), 10)
        self.assertEqual(p["cadence_end_frame"], 150)
        self.assert_associated(self.sample(renderer, 145))

    def test_montage_invariant_proof_is_cached_without_retaining_image_arrays(self):
        import compositor.collage_secondary as module
        renderer = self.renderer(self.montage_scene())
        with mock.patch.object(module, "layer_world", wraps=module.layer_world) as loader:
            for frame in (91, 92, 93): self.sample(renderer, frame)
        backgrounds = [call for call in loader.call_args_list if call.args[2].startswith("bg")]
        self.assertEqual(len(backgrounds), 7, "Four proof inputs once plus one actual selected backdrop per frame")
        self.assertEqual(len(renderer._secondary_proofs), 1)
        self.assertNotIn("array", repr(renderer._secondary_proofs).lower())

    def test_montage_rejects_duplicate_visible_backgrounds_and_moving_anchor(self):
        scene = self.montage_scene()
        scene["shots"][1]["layers"][1]["path"] = "background-0.png"
        renderer = self.renderer(scene)
        with self.assertRaisesRegex(ValueError, "distinct decoded visible pixels"):
            self.sample(renderer, 91)
        scene = self.montage_scene()
        scene["shots"][1]["layers"][4]["x"] = 81
        with self.assertRaisesRegex(ValueError, "registered pose"):
            self.renderer(scene)

    def transfer_scene(self):
        scene = self.scene("match_object_transfer")
        scene["shots"][0]["layers"][1]["x"] = 48
        scene["shots"][1]["layers"][1].update(x=112, rotation_y=20, perspective=400)
        scene["transitions"][0]["anchor_transfers"] = [{"outgoing_layer": "hero", "incoming_layer": "hero",
            "outgoing_object": "one paper marker", "incoming_object": "one paper marker", "mode": "same_object",
            "meaning": "The same marker moves into the next physical room."}]
        return scene

    def test_match_object_uses_one_actual_projective_registered_object(self):
        renderer = self.renderer(self.transfer_scene())
        middle = self.sample(renderer, 110)
        self.assert_associated(middle)
        green = (middle[..., 1] > .7) & (middle[..., 0] < .2)
        xs = np.where(green)[1]
        self.assertGreater(float(xs.mean()), 48)
        self.assertLess(float(xs.mean()), 112)
        self.assertLess(int(np.ptp(xs)), 64)
        scene = self.transfer_scene()
        scene["transitions"][0]["anchor_transfers"][0]["mode"] = "silhouette_morph"
        with self.assertRaisesRegex(ValueError, "cannot substitute"):
            self.renderer(scene)

    def test_match_object_seam_moves_real_context_without_resetting_registered_image(self):
        scenes = [self.transfer_scene(), self.transfer_scene()]
        scenes[0]["transitions"][0]["seam"]["distance_px"] = 4
        scenes[1]["transitions"][0]["seam"]["distance_px"] = 24
        renderers = [self.renderer(scene) for scene in scenes]
        pictures = [self.sample(renderer, 90) for renderer in renderers]
        corners = [exposure_controls(renderer, renderer.scene["transitions"][0], *renderer.scene["shots"], 90)[0][1]
                   for renderer in renderers]
        np.testing.assert_array_equal(*corners)
        # The opaque green part of the one real object stays registered while
        # the adjacent room pixels follow the changed speed-blur travel.
        green = np.array([20, 235, 70])/255
        masks = [np.all(np.isclose(picture[..., :3], green, atol=1/255), axis=2) for picture in pictures]
        self.assertGreater(np.count_nonzero(masks[0]), 500)
        np.testing.assert_array_equal(*masks)
        self.assertGreater(float(np.max(np.abs(pictures[0][0:20]-pictures[1][0:20]))), .1)

    def test_halftone_is_printed_for_exactly_three_master_frames(self):
        renderer = self.renderer(self.scene("halftone_print_in", {"cell_px": 8, "blur_px": 0}))
        original = world(renderer, renderer.scene["shots"][1], 90)
        phases = []
        for frame in (90, 91, 92):
            printed = self.sample(renderer, frame)
            phases.append(printed)
            self.assertFalse(np.array_equal(printed, original))
            colors = np.unique(np.round(printed[..., :3]*255).reshape(-1, 3), axis=0)
            if frame == 90: self.assertTrue(any(np.array_equal(row, [24, 33, 43]) for row in colors))
            self.assert_associated(printed)
        self.assertEqual(len({value.tobytes() for value in phases}), 3)
        np.testing.assert_array_equal(self.sample(renderer, 89.8), phases[0])
        np.testing.assert_array_equal(self.sample(renderer, 92.2), phases[2])
        for frame in (92.8, 93, 94):
            np.testing.assert_array_equal(self.sample(renderer, frame), world(renderer, renderer.scene["shots"][1], frame))

    def hard_beat_scene(self):
        scene = self.scene("hard_beat_cut", {"word_layer": "word"})
        scene["transitions"][0]["seam"] = {"kind": "dry", "word": "NOW", "syllable_frame": 90}
        scene["shots"][1]["layers"] = [{"id": "word", "kind": "text", "role": "foreground", "text": "NOW",
            "size": [150, 80], "font": str(ROOT / "assets/fonts/Lato-Bold.ttf"), "font_size": 32,
            "fill": "#18212b", "x": 80, "y": 60}, *self.inert({"foreground"})]
        return scene

    def test_hard_beat_holds_exactly_three_blank_paper_frames(self):
        renderer = self.renderer(self.hard_beat_scene())
        paper = field(renderer)
        for frame in (87, 88, 89, 88.2): np.testing.assert_array_equal(self.sample(renderer, frame), paper)
        self.assertFalse(np.array_equal(self.sample(renderer, 86), paper))
        self.assertFalse(np.array_equal(self.sample(renderer, 90), paper))
        # All three real temporal evaluations must select the same editorial
        # blank, rather than mixing old copy into a breath frame.
        picture = np.asarray(renderer.render(89, finishing=False))
        np.testing.assert_array_equal(picture, np.uint8(np.rint(paper[..., :3]*255)))

    def test_hard_beat_rejects_mismatched_word_or_extra_copy(self):
        scene = self.hard_beat_scene()
        scene["transitions"][0]["seam"]["word"] = "THEN"
        with self.assertRaisesRegex(ValueError, "exactly match"):
            self.renderer(scene)
        scene = self.hard_beat_scene()
        extra = deepcopy(scene["shots"][1]["layers"][0]); extra.update(id="extra", text="caption")
        scene["shots"][1]["layers"].append(extra)
        with self.assertRaisesRegex(ValueError, "other visible copy"):
            self.renderer(scene)

    def test_hard_beat_requires_visible_cut_word_and_no_second_object(self):
        scene = self.hard_beat_scene()
        scene["shots"][1]["layers"][0]["x"] = 400
        renderer = self.renderer(scene)
        with self.assertRaisesRegex(ValueError, "actually paint visible pixels"):
            self.sample(renderer, 90)
        scene = self.hard_beat_scene()
        scene["shots"][1]["layers"].append(self.image("other", "hero.png", (64, 48)))
        with self.assertRaisesRegex(ValueError, "unrelated visible object"):
            self.renderer(scene)

    def test_exposure_controls_are_native_at_preview_and_full_scale(self):
        scene = self.scene("exponential_zoom_dive", {"anchor_layer": "hero"})
        renderers = [self.renderer(scene, scale) for scale in (1, .5)]
        controls = [exposure_controls(renderer, renderer.scene["transitions"][0], *renderer.scene["shots"], 85)[0][1]
                    for renderer in renderers]
        np.testing.assert_allclose(*controls, atol=1e-8)
        for renderer in renderers:
            renderer.render(85, finishing=False)
            guard = renderer.frame_evidence["registered_exposure_guard"]
            self.assertIn("collage_execution", guard["requested_by_kind_px"])
            self.assertLessEqual(guard["effective_motion_bound_px"], 4+1e-5)

    def test_unknown_or_missing_authored_inputs_fail_before_render(self):
        scene = self.scene("brush_reveal", {"asset_path": "untracked.png"})
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            self.renderer(scene)
        for name, parameters in (("rack_focus_punch_in", {}), ("exponential_zoom_dive", {}),
                                 ("crumple_toss", {}), ("anchor_locked_montage", {})):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.renderer(self.scene(name, parameters))

    def test_same_object_rejects_actual_raster_changing_physical_presets(self):
        for preset in ("mask_reveal", "hand_follow_path", "stopmotion_bg_swap"):
            scene = self.matched_scene("rack_focus_punch_in")
            scene["shots"][0]["layers"][1]["physical_motion"] = {"preset": preset}
            item = scene["transitions"][0]
            with self.subTest(preset=preset), self.assertRaisesRegex(ValueError, "stable source raster"):
                prepare_secondary("rack_focus_punch_in", item["execution"]["parameters"], item=item,
                                  before=scene["shots"][0], after=scene["shots"][1], fps=30, width=160, height=120, profile=None)

    def test_all_thirteen_executions_render_through_the_real_temporal_entry(self):
        scenes = [
            (self.matched_scene("rack_focus_punch_in"), 89),
            (self.matched_scene("match_zoom_out"), 95),
            (self.scene("exponential_zoom_dive", {"anchor_layer": "hero"}), 85),
            (self.crumple_scene(), 96),
            (self.solid_worlds("torn_paper_expand"), 76),
            (self.solid_worlds("burnt_edge_reveal"), 112),
            (self.solid_worlds("brush_reveal"), 76),
            (self.solid_worlds("page_flip"), 76),
            (self.scene("match_position_dissolve", {"outgoing_layer": "hero", "incoming_layer": "hero",
                                                   "outgoing_point": [.5, .5], "incoming_point": [.5, .5]}), 100),
            (self.montage_scene(), 97),
            (self.transfer_scene(), 110),
            (self.scene("halftone_print_in"), 91),
            (self.hard_beat_scene(), 89),
        ]
        for scene, frame in scenes:
            name = scene["transitions"][0]["execution"]["name"]
            with self.subTest(execution=name):
                renderer = self.renderer(scene)
                image = renderer.render(frame, finishing=False)
                self.assertEqual(image.size, (160, 120))
                self.assertEqual(image.mode, "RGB")
                self.assertEqual(len(renderer.frame_evidence["sample_times"]), 3)
                record = renderer.frame_evidence["collage_executions"]["S1/S2"]
                self.assertEqual(record["name"], name)
                self.assertIn("parameters", record)
                if name == "crumple_toss": self.assertIn("entry_ball_fraction_in_opening", record)
                if name == "halftone_print_in": self.assertIn("print_phase", record)


if __name__ == "__main__":
    unittest.main()
