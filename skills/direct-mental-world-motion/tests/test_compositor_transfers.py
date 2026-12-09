"""Pixel/geometry regressions for registered object and complete-copy transfers."""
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
from compositor.renderer import Renderer, associated_image, premultiply, validate_scene, project, warp_plane
from compositor.transfers import RegisteredMorph, sweep_plane, ownership_mask


class RegisteredMorphTests(unittest.TestCase):
    def sources(self):
        a, b = Image.new("RGBA", (80, 60)), Image.new("RGBA", (80, 60))
        ImageDraw.Draw(a).rectangle((8, 10, 70, 50), fill=(230, 190, 85, 255))
        ImageDraw.Draw(b).ellipse((24, 6, 58, 54), fill=(230, 190, 85, 255))
        return [associated_image(premultiply(image)) for image in (a, b)]

    def test_exact_endpoints_and_one_opaque_intermediate_silhouette(self):
        a, b = self.sources(); morph = RegisteredMorph(a, b)
        self.assertEqual(morph.render(0).tobytes(), a.tobytes())
        self.assertEqual(morph.render(1).tobytes(), b.tobytes())
        middle = np.asarray(morph.render(.5))
        self.assertEqual(int(middle[30, 40, 3]), 255)
        occupied = np.flatnonzero(middle[30, :, 3] >= 250)
        self.assertGreater(len(occupied), 30)
        self.assertTrue(np.all(np.diff(occupied) == 1))
        # Registered outlines really move. A plain same-position crossfade
        # leaves the rectangle's outer region at half opacity instead.
        crossfade = (np.asarray(a, dtype=float)+np.asarray(b, dtype=float))/2
        self.assertEqual(int(middle[30, 10, 3]), 0)
        self.assertGreater(crossfade[30, 10, 3], 120)
        self.assertEqual(int(middle[30, 20, 3]), 255)
        self.assertLess(crossfade[30, 20, 3], 200)

    def test_hidden_rgb_cannot_leak_and_sources_are_not_mutated(self):
        a, b = self.sources(); originals = (a.tobytes(), b.tobytes())
        morph = RegisteredMorph(a, b)
        for u in (.1, .25, .5, .75, .9):
            pixels = np.asarray(morph.render(u))
            self.assertTrue(np.all(pixels[..., :3] <= pixels[..., 3:4]))
        self.assertEqual(originals, (a.tobytes(), b.tobytes()))
        with self.assertRaises(ValueError): morph.render(1.1)
        with self.assertRaisesRegex(ValueError, "visible alpha"):
            RegisteredMorph(Image.new("RGBa", (20, 20)), b)

    def test_registered_material_has_one_owner_away_from_a_one_pixel_seam(self):
        a, b = Image.new("RGBA", (80, 60)), Image.new("RGBA", (80, 60))
        ImageDraw.Draw(a).rectangle((8, 10, 70, 50), fill=(255, 0, 0, 255))
        ImageDraw.Draw(b).rectangle((8, 10, 70, 50), fill=(0, 0, 255, 255))
        sources = [associated_image(premultiply(image)) for image in (a, b)]
        for direction, incoming_point, outgoing_point in (("right", (20, 30), (60, 30)),
                                                          ("left", (60, 30), (20, 30)),
                                                          ("down", (40, 20), (40, 40)),
                                                          ("up", (40, 40), (40, 20))):
            middle = np.asarray(RegisteredMorph(*sources, direction=direction).render(.5))
            x, y = incoming_point; np.testing.assert_array_equal(middle[y, x], [0, 0, 255, 255])
            x, y = outgoing_point; np.testing.assert_array_equal(middle[y, x], [255, 0, 0, 255])
            strip = middle[30, 10:69] if direction in {"left", "right"} else middle[12:49, 40]
            self.assertLessEqual(np.count_nonzero((strip[:, 0] > 0) & (strip[:, 2] > 0)), 1,
                                 "Unrelated internal detail must not dissolve across the whole body")
            # The old all-over blend is deliberately different at both sample
            # points, so an opaque-silhouette-only regression cannot pass.
            blended = np.asarray(Image.blend(*sources, .5))
            self.assertFalse(np.array_equal(middle[30, 20], blended[30, 20]))

    def test_single_material_ownership_preserves_translucency_and_holes(self):
        a = Image.new("RGBA", (80, 60), (255, 0, 0, 96))
        b = Image.new("RGBA", (80, 60), (0, 0, 255, 180))
        ImageDraw.Draw(b).rectangle((15, 20, 25, 40), fill=(0, 0, 0, 0))
        sources = [associated_image(premultiply(image)) for image in (a, b)]
        middle = np.asarray(RegisteredMorph(*sources).render(.5))
        np.testing.assert_array_equal(middle[30, 10], [0, 0, 180, 180])
        np.testing.assert_array_equal(middle[30, 20], [0, 0, 0, 0])
        np.testing.assert_array_equal(middle[30, 60], [96, 0, 0, 96])
        self.assertTrue(np.all(middle[..., :3] <= middle[..., 3:4]))

    def test_same_object_keeps_registered_detail_when_shadow_support_changes(self):
        a = Image.new("RGBA", (80, 60))
        b = Image.new("RGBA", (80, 60), (30, 30, 30, 32))
        for image in (a, b):
            draw = ImageDraw.Draw(image)
            draw.rectangle((10, 10, 70, 50), fill=(210, 120, 20, 255))
            draw.line((60, 10, 60, 50), fill=(255, 255, 255, 255), width=1)
        sources = [associated_image(premultiply(image)) for image in (a, b)]
        middle = np.asarray(RegisteredMorph(*sources, mode="same_object").render(.5))
        np.testing.assert_array_equal(middle[:, 55:], np.asarray(sources[0])[:, 55:],
                                      "A new shadow hull cannot stretch the unchanged object's detail")
        deformed = np.asarray(RegisteredMorph(*sources, mode="silhouette_morph").render(.5))
        self.assertFalse(np.array_equal(middle[:, 55:], deformed[:, 55:]))

    def test_ownership_masks_have_exact_endpoints_and_reject_unknown_direction(self):
        for direction in ("left", "right", "up", "down"):
            np.testing.assert_array_equal(ownership_mask((19, 11), 0, direction), 0)
            np.testing.assert_array_equal(ownership_mask((19, 11), 1, direction), 1)
        with self.assertRaisesRegex(ValueError, "direction"): ownership_mask((19, 11), .5, "spiral")
        with self.assertRaisesRegex(ValueError, "progress"): ownership_mask((19, 11), float("nan"))

    def test_exposure_bin_sweep_fills_fast_edge_coverage_without_moving_its_centre(self):
        plane = np.zeros((50, 50, 4), np.float32)
        plane[10:40, 20] = 1
        blurred, x, y = sweep_plane((plane, 20, 10), 18, 0, (120, 90))
        row = blurred[35-y, :, 3]
        visible = np.flatnonzero(row > .02)
        self.assertGreater(len(visible), 15)
        self.assertTrue(np.all(np.diff(visible) == 1))
        centre = float(np.sum((np.arange(len(row))+x)*row)/row.sum())
        self.assertAlmostEqual(centre, 40, delta=.15)
        self.assertAlmostEqual(float(blurred[..., 3].sum()), 30, delta=1)
        self.assertTrue(np.all(blurred[..., :3] <= blurred[..., 3:4]))

    def test_translucent_material_and_edge_support_are_not_dropped_or_stretched(self):
        a, b = Image.new("RGBA", (120, 100)), Image.new("RGBA", (120, 100))
        draw = ImageDraw.Draw(a)
        draw.line((20, 10, 80, 15), fill=(230, 190, 85, 255), width=2)
        draw.polygon([(10, 50), (110, 55), (90, 85), (15, 80)], fill=(130, 170, 150, 140))
        ImageDraw.Draw(b).ellipse((30, 15, 90, 90), fill=(230, 190, 85, 255))
        sources = [associated_image(premultiply(image)) for image in (a, b)]
        morph = RegisteredMorph(*sources)
        self.assertGreaterEqual(morph.guides[0]["bottom"], 85)
        middle = np.asarray(morph.render(.5))
        self.assertGreater(int(middle[65:85, :, 3].sum()), 10_000)
        self.assertFalse(np.any(middle[92:, :, 3] > 4),
                         "Real support cannot become a distant rectangular ribbon")
        self.assertEqual(morph.render(0).tobytes(), sources[0].tobytes())
        self.assertEqual(morph.render(1).tobytes(), sources[1].tobytes())
        isolated = Image.new("RGBA", (40, 40)); isolated.putpixel((20, 20), (255, 255, 255, 255))
        packed = associated_image(premultiply(isolated))
        self.assertEqual(RegisteredMorph(packed, packed).render(.5).tobytes(), packed.tobytes())


class RendererTransferTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="registered-transfer-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name, shape in (("out.png", "rectangle"), ("in.png", "ellipse")):
            image = Image.new("RGBA", (40, 40))
            getattr(ImageDraw.Draw(image), shape)((5, 5, 34, 34), fill="white")
            image.save(self.root/name)

    def scene(self, operation="dissolve"):
        shots = []
        for index in range(2):
            def shape(identifier, role, size, x, y, fill):
                return dict(id=identifier, kind="shape", role=role, size=size,
                            x=x, y=y, fill=fill, shape="rectangle", box=[0, 0, size[0]-1, size[1]-1])
            shots.append({"id": f"S{index+1}", "start_frame": index*16,
                          "end_frame": (index+1)*16, "layers": [
                shape("background", "background", [160, 90], 80, 45, "#00000000"),
                dict(id="object", kind="image", role="midground", path="in.png" if index else "out.png",
                     size=[40, 40], x=125 if index else 35, y=60),
                shape("copy", "foreground", [32, 12], 80, 20, "#00ff00" if index else "#ff0000"),
                shape("disclosure", "foreground", [100, 4], 80, 5, "#ffffff"),
                shape("air", "atmosphere", [5, 5], 150, 10, "#00000000")]})
        return {"schema": "mental-world-compositor/1", "width": 160, "height": 90,
                "fps": 24, "total_frames": 32, "background": "#000000",
                "motion_blur": {"subframes": 3, "shutter": .5}, "shots": shots,
                "transitions": [{"from": "S1", "to": "S2", "type": operation,
                    "start_frame": 10, "cut_frame": 16, "end_frame": 22,
                    "protected_layers": ["copy", "disclosure"],
                    "anchor_transfers": [{"outgoing_layer": "object", "incoming_layer": "object",
                        "mode": "silhouette_morph", "meaning": "An authored rectangular body becomes a circular body."}]}]}

    def test_midpoint_has_one_full_coverage_body_instead_of_two_ghosts(self):
        renderer = Renderer(self.scene(), self.root)
        pixels = renderer.instantaneous(16)
        np.testing.assert_allclose(pixels[60, 80], [1, 1, 1, 1], atol=1/255)
        np.testing.assert_allclose(pixels[60, 35, :3], [0, 0, 0])
        np.testing.assert_allclose(pixels[60, 125, :3], [0, 0, 0])
        broken = self.scene(); broken["transitions"][0].pop("anchor_transfers")
        broken["transitions"][0].pop("protected_layers")
        ghosts = Renderer(broken, self.root).instantaneous(16)
        self.assertAlmostEqual(float(ghosts[60, 35, 0]), .5)
        self.assertAlmostEqual(float(ghosts[60, 125, 0]), .5)

    def test_exact_geometry_and_picture_at_each_world_endpoint(self):
        renderer = Renderer(self.scene(), self.root)
        item = renderer.scene["transitions"][0]; before, after = renderer.scene["shots"]
        for frame, shot in ((10, before), (22, after)):
            geometry, _, _ = renderer.transfer(item, item["anchor_transfers"][0], before, after, frame, pixels=False)
            self.assertEqual(geometry["x"], 35 if frame == 10 else 125)
            self.assertEqual(geometry["y"], 60)
            np.testing.assert_allclose(renderer.instantaneous(frame), renderer.shot(shot, frame), atol=1/255)

    def test_differently_sized_planes_keep_exact_world_extent_at_endpoints(self):
        scene = self.scene()
        left, right = [next(row for row in shot["layers"] if row["id"] == "object")
                       for shot in scene["shots"]]
        left.update(size=[60, 42], scale=.7, scale_x=.9, rotation=-13)
        right.update(size=[36, 28], scale=1.1, scale_y=.8, rotation=7)
        renderer = Renderer(scene, self.root)
        item = renderer.scene["transitions"][0]; before, after = renderer.scene["shots"]
        for frame, shot in ((10, before), (22, after)):
            # Resizing to a common morph grid is allowed one associated-alpha
            # interpolation tolerance. The actual projected support must not
            # jump when the ordinary shot takes ownership at either endpoint.
            actual = renderer.instantaneous(frame)
            direct = renderer.shot(shot, frame)
            self.assertLess(float(np.mean(np.abs(actual-direct))), .001)
            actual_support = np.where(actual[35:, :, 0] > .5)
            direct_support = np.where(direct[35:, :, 0] > .5)
            self.assertEqual((actual_support[1].min(), actual_support[1].max()),
                             (direct_support[1].min(), direct_support[1].max()))

    def test_copy_is_whole_at_every_shutter_sample_of_the_cut(self):
        for operation in ("dissolve", "wipe", "foreground_match_cut"):
            renderer = Renderer(self.scene(operation), self.root)
            for frame, rgb in ((15, [1, 0, 0]), (16, [0, 1, 0])):
                for sample in renderer.sample_times(frame):
                    pixels = renderer.instantaneous(sample)
                    np.testing.assert_array_equal(pixels[20, 80, :3], rgb)
                    np.testing.assert_array_equal(pixels[5, 80, :3], [1, 1, 1])
            self.assertGreater(len(set(renderer.sample_times(16))), 1)
            self.assertLess(min(renderer.sample_times(16)), 16,
                            "Continuous transfers retain physical exposure across the cut")
        broken = self.scene(); broken["transitions"][0]["protected_layers"] = []
        wrong = Renderer(broken, self.root).instantaneous(16)
        np.testing.assert_array_equal(wrong[20, 80, :3], [.5, .5, 0])

    def test_random_frame_order_has_identical_pixels(self):
        renderer = Renderer(self.scene(), self.root)
        for frame in (18, 12, 16, 10, 21, 16):
            self.assertEqual(renderer.render(frame, finishing=False).tobytes(),
                             Renderer(self.scene(), self.root).render(frame, finishing=False).tobytes())

    def surface_scene(self, *, component=False):
        scene = self.scene()
        scene["transitions"][0]["protected_surface_handoff"] = True
        for index, shot in enumerate(scene["shots"]):
            layer = next(row for row in shot["layers"] if row["id"] == "copy")
            layer.update(x=115 if index else 45, y=25, z=-20)
            if component:
                layer.update(kind="component", component="document_callout", size=[60, 40],
                             text="NEW" if index else "OLD", font=str(ROOT/"assets/fonts/Lato-Bold.ttf"),
                             font_size=14, label_size=8, padding=5, color="#000000", accent="#000000",
                             paper_color="#eeeeee", texture_strength=0, start_frame=0, end_frame=32)
            else:
                backing = dict(id="copy-backing", kind="shape", role="foreground", size=[50, 30],
                               x=layer["x"], y=25, z=-10, shape="rectangle", box=[0, 0, 49, 29], fill="#eeeeee")
                shot["layers"].append(backing)
        if not component: scene["transitions"][0]["protected_layers"].append("copy-backing")
        return scene

    def test_single_surface_keeps_owned_glyph_pose_and_inactive_copy_absent(self):
        for component in (False, True):
            scene = self.surface_scene(component=component)
            renderer = Renderer(scene, self.root)
            protected = scene["transitions"][0]["protected_layers"]
            for centre in (14, 15, 16, 18):
                for sample in renderer.sample_times(centre):
                    owner = 0 if centre < 16 else 1
                    copy = renderer.shot(renderer.scene["shots"][owner], sample,
                                         only_layers=protected, transparent=True)
                    actual = renderer.instantaneous(sample)
                    opaque = copy[..., 3] >= 1-1e-6
                    if component:
                        # The material can stretch as its one plane grows;
                        # full-coverage glyph pixels must retain their exact
                        # authored position and contrast. Edge reconstruction
                        # on separately composited associated alpha may differ
                        # from the old flattened card's bicubic edge pixels.
                        opaque &= np.all(copy[..., :3] <= .001, axis=2)
                        self.assertGreater(int(opaque.sum()), 10)
                    np.testing.assert_allclose(actual[opaque], copy[opaque], atol=1/255 if component else 1e-6)
                    changed = deepcopy(scene)
                    inactive = next(row for row in changed["shots"][1-owner]["layers"] if row["id"] == "copy")
                    inactive.update(text="BAD") if component else inactive.update(fill="#0000ff")
                    np.testing.assert_array_equal(actual, Renderer(changed, self.root).instantaneous(sample),
                                                  "The moving adjacent plane must contain no inactive words or graphics")
            without = deepcopy(scene); without["transitions"][0]["protected_surface_handoff"] = False
            self.assertGreater(float(np.abs(renderer.instantaneous(14)-Renderer(without, self.root).instantaneous(14)).sum()), 100,
                               "The control must observe a real moving blank surface")
            for frame, shot in ((10, renderer.scene["shots"][0]), (22, renderer.scene["shots"][1])):
                np.testing.assert_allclose(renderer.instantaneous(frame), renderer.shot(shot, frame), atol=1/255)

    def test_single_surface_fills_union_without_a_retired_material_card(self):
        scene = self.surface_scene(component=True)
        incoming = next(row for row in scene["shots"][1]["layers"] if row["id"] == "copy")
        incoming.update(kind="shape", size=[32, 12], shape="rectangle", box=[0, 0, 31, 11], fill="#ffffff")
        scene["shots"][1]["layers"].append(dict(id="copy-backing", kind="shape", role="foreground",
            size=[50, 30], x=115, y=25, z=-10, shape="rectangle", box=[0, 0, 49, 29], fill="#002040"))
        scene["transitions"][0]["protected_layers"].append("copy-backing")
        renderer = Renderer(scene, self.root)
        at_cut = renderer.instantaneous(15.5)
        # This is the former cream card's centre, now the one incoming-owned
        # material. A retiring blank cream card reproduces the native defect.
        np.testing.assert_allclose(at_cut[25, 45, :3], [0, 32/255, 64/255], atol=1/255)
        np.testing.assert_allclose(at_cut[25, 115, :3], [1, 1, 1], atol=1/255)
        # One connected surface encloses both original reading footprints;
        # two separately moving cards leave a gap here.
        np.testing.assert_allclose(at_cut[35, 30:135, :3], np.tile([0, 32/255, 64/255], (105, 1)), atol=1/255)

    def test_blank_backing_footprints_are_continuous_at_editorial_handoff(self):
        scene = self.surface_scene()
        renderer = Renderer(scene, self.root)
        before = renderer.instantaneous(15.5-.00001)
        after = renderer.instantaneous(15.5+.00001)
        # Exclude the two exact copy footprints: content changes editorially,
        # while the surrounding surfaces must already occupy both positions.
        copies = [renderer.shot(shot, 15.5, only_layer="copy", transparent=True)
                  for shot in renderer.scene["shots"]]
        outside_copy = ((copies[0][10:40, :, 3] == 0) & (copies[1][10:40, :, 3] == 0))
        delta = np.abs(before[10:40]-after[10:40])
        self.assertLess(float(delta[outside_copy].max()), 2/255)
        scene["transitions"][0]["protected_surface_handoff"] = False
        broken = Renderer(scene, self.root)
        jump = np.abs(broken.instantaneous(15.5-.00001)[10:40]-broken.instantaneous(15.5+.00001)[10:40])
        self.assertGreater(float(jump[outside_copy].max()), .9)

    def test_painted_surface_crop_preserves_real_origin_and_fractional_pose(self):
        source = Image.new("RGBA", (80, 40))
        ImageDraw.Draw(source).rectangle((0, 9, 56, 31), fill=(20, 50, 90, 160))
        source = associated_image(premultiply(source))
        transform = dict(x=91.25, y=35.5, scale=.9, scale_x=1.2, scale_y=.7,
                         rotation=17, opacity=.8, focus_blur=0)
        cropped, pose = Renderer.painted_surface(source, transform)
        self.assertEqual(cropped.size, (59, 27))
        self.assertNotEqual((pose["x"], pose["y"]), (transform["x"], transform["y"]))
        def canvas(image, geometry):
            pixels = np.zeros((90, 160, 4), np.float32)
            plane, x, y = warp_plane(image, geometry, (160, 90), 1)
            pixels[y:y+plane.shape[0], x:x+plane.shape[1]] = plane
            return pixels
        np.testing.assert_allclose(canvas(cropped, pose), canvas(source, transform), atol=2/255)
        with self.assertRaisesRegex(ValueError, "painted alpha"):
            Renderer.painted_surface(Image.new("RGBa", (80, 40)), transform)

    def test_transparent_canvas_padding_cannot_remove_whole_word_backing(self):
        scene = self.surface_scene(); scene["background"] = "#ffffff"
        for index, shot in enumerate(scene["shots"]):
            text = next(row for row in shot["layers"] if row["id"] == "copy")
            text.update(kind="text", size=[80, 40], x=45 if index else 110, y=25,
                        text="WORDS" if index else "BIG WORD", font=str(ROOT/"assets/fonts/Lato-Bold.ttf"),
                        font_size=12, padding=[4, 6], vertical_align="middle", color="#ffffff", z=0)
            backing = next(row for row in shot["layers"] if row["id"] == "copy-backing")
            backing.update(size=[80, 40], x=text["x"], y=text["y"], box=[0, 5, 64, 34], fill="#000000", z=0)
            # Ensure backing renders first when both planes share exact pose.
            shot["layers"].remove(backing); shot["layers"].insert(0, backing)
        renderer = Renderer(scene, self.root)
        for centre in (14, 15, 16, 18):
            owner = renderer.scene["shots"][0 if centre < 16 else 1]
            text = next(row for row in owner["layers"] if row["id"] == "copy")
            for sample in renderer.sample_times(centre):
                expected = renderer.shot(owner, sample, only_layers=["copy-backing", "copy"], transparent=True)
                actual = renderer.instantaneous(sample)
                source = renderer.source(text, sample)
                mask = renderer.reading_protection(text, source)
                plane, x, y = warp_plane(mask, project(text, {}, sample, 160, 90), (160, 90), 1)
                selected = plane[..., 3] == 1
                reference = expected[y:y+plane.shape[0], x:x+plane.shape[1]]
                selected &= reference[..., 3] == 1
                self.assertGreater(int(selected.sum()), 450)
                np.testing.assert_allclose(actual[y:y+plane.shape[0], x:x+plane.shape[1]][selected],
                                           reference[selected], atol=1/255)
                # Include counters, spaces and the full baseline row, not
                # just the white ink that could remain legible by accident.
                self.assertGreater(int(np.count_nonzero(np.all(reference[selected, :3] == 0, axis=1))), 150)

    def test_blank_material_reaches_incoming_colour_before_copy_handoff(self):
        scene = self.surface_scene()
        old, new = [next(row for row in shot["layers"] if row["id"] == "copy-backing")
                    for shot in scene["shots"]]
        old["fill"], new["fill"] = "#ffffff", "#002040"
        for shot in scene["shots"]:
            next(row for row in shot["layers"] if row["id"] == "copy").update(box=[2, 2, 29, 9], z=0)
            next(row for row in shot["layers"] if row["id"] == "copy-backing")["z"] = 0
        renderer = Renderer(scene, self.root)
        almost = renderer.instantaneous(15.5-.00001)
        handed = renderer.instantaneous(15.5+.00001)
        # Blank corners change before the cut, while the entire old graphic
        # and a padded original-material region still hold until ownership.
        np.testing.assert_allclose(almost[36, 30, :3], [0, 32/255, 64/255], atol=1/255)
        np.testing.assert_allclose(almost[25, 45, :3], [1, 0, 0], atol=1/255)
        np.testing.assert_allclose(almost[25, 30, :3], [1, 1, 1], atol=1/255)
        np.testing.assert_allclose(handed[25, 115, :3], [0, 1, 0], atol=1/255)
        # Outside both padded semantic regions there is no large light-to-
        # dark field switch at the editorial boundary.
        outside = np.ones((30, 160), bool)
        for shot in renderer.scene["shots"]:
            layer = next(row for row in shot["layers"] if row["id"] == "copy")
            source = renderer.source(layer, 15.5)
            mask = renderer.reading_protection(layer, source)
            plane, x, y = warp_plane(mask, project(layer, {}, 15.5, 160, 90), (160, 90), 1)
            support = np.zeros((90, 160), bool)
            support[y:y+plane.shape[0], x:x+plane.shape[1]] = plane[..., 3] > 0
            outside &= ~support[10:40]
        self.assertLess(float(np.abs(almost[10:40]-handed[10:40])[outside].max()), 2/255)

    def test_semantic_material_replacement_keeps_original_translucent_alpha(self):
        material = np.full((10, 10, 4), [0, 0, .5, .5], np.float32)
        original = np.full((6, 6, 4), [.3, 0, 0, .3], np.float32)
        protection = np.ones((4, 4, 4), np.float32)
        combined, x, y = Renderer.protect_material((material, 0, 0), (original, 2, 2), (protection, 3, 3))
        self.assertEqual((x, y), (0, 0))
        np.testing.assert_array_equal(combined[3:7, 3:7], original[1:5, 1:5])
        np.testing.assert_array_equal(combined[0:2], material[0:2])
        # Source-over would inflate .3 alpha to .65 and retain blue beneath
        # the owned red region, reproducing a second physical sheet.
        self.assertAlmostEqual(float(combined[4, 4, 3]), .3)
        self.assertEqual(float(combined[4, 4, 2]), 0)

    def test_surface_handoff_rejects_only_the_owned_partial_component_opacity(self):
        for frame, owner in ((14, 0), (16, 1)):
            scene = self.surface_scene(component=True)
            partial = deepcopy(scene)
            layer = next(row for row in partial["shots"][owner]["layers"] if row["id"] == "copy")
            layer["opacity"] = .5
            with self.assertRaisesRegex(ValueError, "currently owned component opacity"):
                Renderer(partial, self.root).instantaneous(frame)
            # A fully absent group is valid. The unsupported case is two
            # separately composited fractional versions of a flattened card.
            layer["opacity"] = 0
            Renderer(partial, self.root).instantaneous(frame)
            inactive = deepcopy(scene)
            next(row for row in inactive["shots"][1-owner]["layers"] if row["id"] == "copy")["opacity"] = .5
            np.testing.assert_array_equal(Renderer(inactive, self.root).instantaneous(frame),
                                          Renderer(scene, self.root).instantaneous(frame))

    def test_paperless_component_with_independent_backing_keeps_partial_opacity(self):
        scene = self.surface_scene(component=True)
        scene["transitions"][0]["protected_layers"].append("copy-backing")
        for shot in scene["shots"]:
            layer = next(row for row in shot["layers"] if row["id"] == "copy")
            # Keep this independent backing below the fixture's disclosure.
            layer.update(paper=False, opacity=.5, y=30)
            shot["layers"].append(dict(id="copy-backing", kind="shape", role="foreground",
                size=[60, 40], x=layer["x"], y=layer["y"], z=-10, shape="rectangle",
                box=[0, 0, 59, 39], fill="#eeeeee"))
        renderer = Renderer(scene, self.root)
        for frame, owner in ((14, 0), (16, 1)):
            reference = renderer.shot(renderer.scene["shots"][owner], frame,
                only_layers=["copy", "copy-backing"], transparent=True)
            solid = reference[..., 3] >= 1-1e-6
            self.assertGreater(np.count_nonzero(solid), 100)
            # These are independently authored planes, so the original
            # fractional glyph/backing composition remains well-defined.
            np.testing.assert_allclose(renderer.instantaneous(frame)[solid], reference[solid], atol=1/255)

    def test_surface_handoff_retains_fractional_motion_and_random_access(self):
        scene = self.surface_scene()
        renderer = Renderer(scene, self.root)
        samples = [renderer.instantaneous(time)[10:40] for time in renderer.sample_times(14)]
        self.assertEqual(len(samples), 3)
        self.assertEqual(len({sample.tobytes() for sample in samples}), 3)
        for frame in (18, 14, 16, 14):
            self.assertEqual(renderer.render(frame, finishing=False).tobytes(),
                             Renderer(scene, self.root).render(frame, finishing=False).tobytes())

    def test_slow_and_static_registered_exposures_keep_the_requested_shutter(self):
        for movement in (0, 1):
            scene = self.scene()
            for index, shot in enumerate(scene["shots"]):
                next(row for row in shot["layers"] if row["id"] == "object").update(path="out.png", x=80+movement*index)
            scene["transitions"][0]["anchor_transfers"][0].update(mode="same_object", outgoing_object="prop", incoming_object="prop")
            renderer = Renderer(scene, self.root)
            times = renderer.sample_times(16)
            self.assertEqual(times, [16+((i+.5)/3-.5)*.5 for i in range(3)])
            self.assertFalse(renderer._exposure_guard["applied"])
            self.assertEqual(renderer._exposure_guard["effective_shutter_frames"], .5)
            self.assertLess(renderer._exposure_guard["effective_motion_bound_px"], 1)

    def test_motion_bound_detects_rotation_scale_deformation_and_material_seam(self):
        Image.new("RGBA", (40, 40), "red").save(self.root/"red.png")
        Image.new("RGBA", (40, 40), "blue").save(self.root/"blue.png")
        for mode in ("rotation", "scale", "deformation", "material_seam"):
            scene = self.scene()
            objects = [next(row for row in shot["layers"] if row["id"] == "object") for shot in scene["shots"]]
            for layer in objects: layer.update(x=80, y=60, path="out.png")
            pair = scene["transitions"][0]["anchor_transfers"][0]
            pair.update(mode="same_object", outgoing_object="prop", incoming_object="prop")
            if mode == "rotation": objects[0]["rotation"], objects[1]["rotation"] = -120, 120
            elif mode == "scale": objects[0]["scale"], objects[1]["scale"] = .1, 4
            elif mode == "deformation":
                for layer in objects: layer["size"] = [100, 100]
                objects[1]["path"] = "in.png"; pair["mode"] = "silhouette_morph"
            else:
                for layer, path in zip(objects, ("red.png", "blue.png")): layer.update(size=[100, 100], path=path)
            renderer = Renderer(scene, self.root)
            times = renderer.sample_times(16)
            self.assertEqual(len(set(times)), 3)
            info = renderer._exposure_guard
            self.assertGreater(info["requested_motion_bound_px"], 4, mode)
            self.assertLessEqual(info["effective_motion_bound_px"], 4, mode)
            self.assertGreater(info["effective_shutter_frames"], 0)
            self.assertLess(info["effective_shutter_frames"], .5)
            self.assertEqual(times[1], 16)

    def test_bounded_exposure_removes_repeated_rotation_edges_with_real_samples(self):
        image = Image.new("RGBA", (40, 40))
        ImageDraw.Draw(image).line((20, 2, 20, 37), fill="white", width=1)
        image.save(self.root/"line.png")
        scene = self.scene()
        for index, shot in enumerate(scene["shots"]):
            next(row for row in shot["layers"] if row["id"] == "object").update(
                path="line.png", x=80, y=60, rotation=140 if index else -140,
                scale=2.2 if index else .65)
        scene["transitions"][0]["anchor_transfers"][0].update(mode="same_object", outgoing_object="line", incoming_object="line")
        for count in (3, 5):
            renderer = Renderer(scene, self.root, subframes=count)
            actual = np.asarray(renderer.render(16, finishing=False))
            times = renderer.frame_evidence["sample_times"]
            self.assertEqual(len(set(times)), count)
            samples = [renderer.instantaneous(time) for time in times]
            self.assertEqual(len({sample.tobytes() for sample in samples}), count)
            expected = np.uint8(np.rint(np.clip(sum(samples)[..., :3]/count, 0, 1)*255))
            np.testing.assert_array_equal(actual, expected)
            self.assertFalse(np.array_equal(actual, np.uint8(np.rint(renderer.instantaneous(16)[..., :3]*255))),
                             "The guard cannot replace the real exposure with a sharp centre image")
            # Reproduce the previous fixed-shutter path. Its centre has no
            # translation, so the old translation-only sweep cannot connect
            # the changing rotation/scale edges.
            renderer._exposure_bin = .5/count
            try:
                old = sum(renderer.instantaneous(16+((i+.5)/count-.5)*.5) for i in range(count))/count
            finally: renderer._exposure_bin = 0
            old_support = np.count_nonzero(old[40:80, :, 0] > .04)
            new_support = np.count_nonzero(actual[40:80, :, 0] > round(.04*255))
            self.assertGreater(old_support, new_support*1.5,
                               "The uncontrolled shutter must reproduce separated repeated line coverage")
            self.assertLessEqual(renderer.frame_evidence["registered_exposure_guard"]["effective_motion_bound_px"], 4)

    def test_an_unresolvable_exposure_fails_instead_of_claiming_zero_motion(self):
        renderer = Renderer(self.scene(), self.root)
        with mock.patch("compositor.renderer.REGISTERED_EXPOSURE_LIMIT_PX", 0):
            with self.assertRaisesRegex(ValueError, "zero or duplicate"):
                renderer.sample_times(16)
        with mock.patch("compositor.renderer.plane_points", return_value=np.full((4, 2), np.nan)):
            with self.assertRaisesRegex(ValueError, "could not be bounded"):
                Renderer(self.scene(), self.root).sample_times(16)

    def test_carried_groups_disclosures_and_paperless_components_have_no_bridge(self):
        for variant in ("carried", "paperless", "disclosure"):
            scene = self.surface_scene(component=variant == "paperless")
            if variant == "carried":
                for name in ("copy", "copy-backing"):
                    old = next(row for row in scene["shots"][0]["layers"] if row["id"] == name)
                    scene["shots"][1]["layers"] = [deepcopy(old) if row["id"] == name else row
                                                  for row in scene["shots"][1]["layers"]]
            elif variant == "paperless":
                for shot in scene["shots"]:
                    next(row for row in shot["layers"] if row["id"] == "copy")["paper"] = False
            else:
                for shot in scene["shots"]:
                    shot["layers"] = [row for row in shot["layers"] if row["id"] != "disclosure"]
                    for row in shot["layers"]:
                        if row["id"] in {"copy", "copy-backing"}: row["id"] = row["id"].replace("copy", "disclosure")
                scene["transitions"][0]["protected_layers"] = ["disclosure", "disclosure-backing"]
            enabled = Renderer(scene, self.root)
            disabled = deepcopy(scene); disabled["transitions"][0]["protected_surface_handoff"] = False
            for frame in (14, 16, 18):
                np.testing.assert_array_equal(enabled.instantaneous(frame), Renderer(disabled, self.root).instantaneous(frame))

    def test_untransferred_front_occluder_keeps_its_depth_through_the_window(self):
        scene = self.scene()
        for shot in scene["shots"]:
            shot["layers"].append(dict(id="front-occluder", kind="shape", role="foreground",
                                       size=[140, 8], x=80, y=60, z=-100,
                                       shape="rectangle", box=[0, 0, 139, 7], fill="#0000ff"))
        renderer = Renderer(scene, self.root)
        for frame, x in ((10, 35), (16, 80), (22, 125)):
            np.testing.assert_array_equal(renderer.instantaneous(frame)[60, x, :3], [0, 0, 1])

    def test_opaque_depth_exchange_has_no_sort_discontinuity(self):
        for filename, color in (("red.png", "red"), ("blue.png", "blue")):
            image = Image.new("RGBA", (40, 40)); ImageDraw.Draw(image).rectangle((5, 5, 34, 34), fill=color)
            image.save(self.root/filename)
        for operation in ("dissolve", "wipe", "foreground_match_cut"):
            scene = self.scene(operation)
            for index, shot in enumerate(scene["shots"]):
                a = next(row for row in shot["layers"] if row["id"] == "object")
                a.update(path="red.png", x=80, z=100 if index else 0)
                b = deepcopy(a); b.update(id="other", path="blue.png", z=0 if index else 100)
                for layer in (a, b):
                    factor = 1200/(1200+layer["z"])
                    layer.update(scale=1/factor, y=45+(60-45)/factor)
                shot["layers"].append(b)
            scene["transitions"][0]["anchor_transfers"] = [
                dict(outgoing_layer=name, incoming_layer=name, mode="same_object",
                     outgoing_object=name, incoming_object=name,
                     meaning="The two physical forms exchange depth ownership without changing their projected geometry.")
                for name in ("object", "other")]
            renderer = Renderer(scene, self.root)
            renderer.sample_times(16)
            self.assertTrue(renderer._exposure_guard["applied"], "A stationary depth seam still has real screen-space motion")
            self.assertLessEqual(renderer._exposure_guard["effective_motion_bound_px"], 4)
            a, b = renderer.instantaneous(16-.000001), renderer.instantaneous(16+.000001)
            self.assertLess(float(np.abs(a-b).max()), .001)
            middle = renderer.instantaneous(16)
            np.testing.assert_allclose(middle[60, 70], [0, 0, 1, 1], atol=1/255)
            np.testing.assert_allclose(middle[60, 90], [1, 0, 0, 1], atol=1/255)
            row = middle[60, 67:93]
            self.assertLessEqual(np.count_nonzero((row[:, 0] > .01) & (row[:, 2] > .01)), 1,
                                 "A depth swap must not make opaque objects mutually translucent")

    def test_translucent_depth_exchange_does_not_apply_coverage_twice(self):
        alpha = 140/255
        for filename, color in (("red.png", (255, 0, 0, 140)), ("blue.png", (0, 0, 255, 140))):
            Image.new("RGBA", (40, 40), color).save(self.root/filename)
        for operation in ("dissolve", "wipe", "foreground_match_cut"):
            scene = self.scene(operation)
            for index, shot in enumerate(scene["shots"]):
                a = next(row for row in shot["layers"] if row["id"] == "object")
                a.update(path="red.png", x=80, z=100 if index else 0)
                b = deepcopy(a); b.update(id="other", path="blue.png", z=0 if index else 100)
                for layer in (a, b):
                    factor = 1200/(1200+layer["z"])
                    layer.update(scale=1/factor, y=45+(60-45)/factor)
                shot["layers"].append(b)
            scene["transitions"][0]["anchor_transfers"] = [
                dict(outgoing_layer=name, incoming_layer=name, mode="same_object",
                     outgoing_object=name, incoming_object=name,
                     meaning="Translucent physical surfaces exchange depth continuously.")
                for name in ("object", "other")]
            renderer = Renderer(scene, self.root)
            before, after = renderer.instantaneous(16-.000001), renderer.instantaneous(16+.000001)
            self.assertLess(float(np.abs(before-after).max()), .001,
                            "The depth-order difference already includes both alpha coverages")
            expected = .5*alpha*(2-alpha)
            np.testing.assert_allclose(renderer.instantaneous(16)[60, 80],
                                       [expected, 0, expected, 1], atol=1/255)
            np.testing.assert_allclose(renderer.instantaneous(16)[60, 70],
                                       [alpha*(1-alpha), 0, alpha, 1], atol=1/255)
            np.testing.assert_allclose(renderer.instantaneous(16)[60, 90],
                                       [alpha, 0, alpha*(1-alpha), 1], atol=1/255)

    def test_wrong_ownership_duplicate_pairs_and_copy_morphs_are_rejected(self):
        for edit in (lambda item: item["anchor_transfers"][0].update(incoming_layer="missing"),
                     lambda item: item["anchor_transfers"].append(deepcopy(item["anchor_transfers"][0])),
                     lambda item: item["anchor_transfers"][0].update(outgoing_layer="copy"),
                     lambda item: item.update(type="iris"),
                     lambda item: item.update(direction="spiral"),
                     lambda item: item.update(protected_surface_handoff="yes"),
                     lambda item: item.update(protected_surface_handoff=True, protected_layers=[])):
            scene = self.scene(); edit(scene["transitions"][0])
            with self.assertRaises(ValueError): validate_scene(scene)
        scene = self.scene()
        scene["shots"][0]["layers"][1]["blend_mode"] = "multiply"
        with self.assertRaisesRegex(ValueError, "normal alpha"): validate_scene(scene)


if __name__ == "__main__": unittest.main()
