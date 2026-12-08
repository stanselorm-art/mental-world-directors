"""Pixel/geometry regressions for registered object and complete-copy transfers."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills/direct-mental-world-motion/scripts"))
from compositor.renderer import Renderer, associated_image, premultiply, validate_scene
from compositor.transfers import RegisteredMorph, sweep_plane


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
            a, b = renderer.instantaneous(16-.0001), renderer.instantaneous(16+.0001)
            self.assertLess(float(np.abs(a-b).max()), .001)
            np.testing.assert_allclose(renderer.instantaneous(16)[60, 80], [.5, 0, .5, 1], atol=1/255)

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
            before, after = renderer.instantaneous(16-.0001), renderer.instantaneous(16+.0001)
            self.assertLess(float(np.abs(before-after).max()), .001,
                            "The depth-order difference already includes both alpha coverages")
            expected = .5*alpha*(2-alpha)
            np.testing.assert_allclose(renderer.instantaneous(16)[60, 80],
                                       [expected, 0, expected, 1], atol=1/255)

    def test_wrong_ownership_duplicate_pairs_and_copy_morphs_are_rejected(self):
        for edit in (lambda item: item["anchor_transfers"][0].update(incoming_layer="missing"),
                     lambda item: item["anchor_transfers"].append(deepcopy(item["anchor_transfers"][0])),
                     lambda item: item["anchor_transfers"][0].update(outgoing_layer="copy"),
                     lambda item: item.update(type="iris")):
            scene = self.scene(); edit(scene["transitions"][0])
            with self.assertRaises(ValueError): validate_scene(scene)
        scene = self.scene()
        scene["shots"][0]["layers"][1]["blend_mode"] = "multiply"
        with self.assertRaisesRegex(ValueError, "normal alpha"): validate_scene(scene)


if __name__ == "__main__": unittest.main()
