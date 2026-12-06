"""Pixel, color and alpha evidence for local materials and final finishing."""
from copy import deepcopy
import hashlib
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compositor.textures import texture, torn_paper_mask, apply_layer_effects, blur_rgba
from compositor.finishing import (DEFAULT_FINISHING, brand_drift, finish_frame, numeric_grade,
                                  resolved_settings, rgb_to_lab, srgb_to_linear, linear_to_srgb)


def quiet(**extra):
    settings = {"bloom": {"strength": 0}, "halation": {"strength": 0}, "vignette": {"strength": 0},
                "grain": {"strength": 0}, "sharpen": {"percent": 0}}
    settings.update(extra)
    return settings


class MaterialsTests(unittest.TestCase):
    def test_fixed_texture_hashes(self):
        expected = {
            "paper": "88ec3203f80eeea2f8443a2ca9cafdaca7036b297129c606151379128382d507",
            "card": "31a6cb9ebc3b22af44cf5c61ea7bc300363fb2808a30ef426ee08c92caa6b0f6",
            "halftone": "a2a900cd4c8d7dbb2c36d8f1b157772a473bbd70ae16d76f1e7237685825168a",
            "grain": "847ca8cc36ac5becf0ac08489b79315d37589fae504316d2e142a0ebca2ec9d4",
        }
        for name, digest in expected.items():
            with self.subTest(texture=name):
                actual = texture(name, (48, 32), seed=77, frame=4)
                self.assertEqual(actual.mode, "RGBA")
                self.assertEqual(hashlib.sha256(actual.tobytes()).hexdigest(), digest)

    def test_static_surfaces_do_not_crawl_and_grain_advances(self):
        for name in ("paper", "card", "halftone"):
            self.assertEqual(texture(name, (60, 40), seed=3, frame=1).tobytes(), texture(name, (60, 40), seed=3, frame=20).tobytes())
        a = texture("grain", (60, 40), seed=3, frame=1)
        self.assertNotEqual(a.tobytes(), texture("grain", a.size, seed=3, frame=2).tobytes())
        self.assertEqual(a.tobytes(), texture("grain", a.size, seed=3, frame=1).tobytes())

    def test_particles_and_leaks_address_global_frame(self):
        for kind in ("dust", "scratches", "light_leak"):
            with self.subTest(kind=kind):
                a = texture(kind, (120, 80), seed=41, frame=30)
                texture(kind, (120, 80), seed=41, frame=80)
                self.assertEqual(a.tobytes(), texture(kind, (120, 80), seed=41, frame=30).tobytes())
                self.assertNotEqual(a.tobytes(), texture(kind, (120, 80), seed=41, frame=70).tobytes())

    def test_alpha_blur_rejects_invisible_color_contamination(self):
        image = Image.new("RGBA", (64, 48), (255, 0, 255, 0))
        ImageDraw.Draw(image).rectangle([22, 14, 42, 34], fill=(255, 255, 255, 255))
        blurred = np.asarray(blur_rgba(image, 3))
        visible = blurred[..., 3] > 0
        self.assertTrue(np.any((blurred[..., 3] > 0) & (blurred[..., 3] < 255)))
        np.testing.assert_array_equal(blurred[..., :3][visible], np.full((int(visible.sum()), 3), 255, dtype=np.uint8))

    def test_torn_matte_keeps_center_and_changes_edges(self):
        mask = torn_paper_mask((96, 64), 7, {"margin": 5, "roughness": 2})
        self.assertEqual(mask.mode, "L")
        self.assertEqual(mask.getpixel((48, 32)), 255)
        self.assertLess(mask.getpixel((0, 0)), 255)
        self.assertEqual(mask.tobytes(), torn_paper_mask(mask.size, 7, {"margin": 5, "roughness": 2}).tobytes())
        self.assertNotEqual(mask.tobytes(), torn_paper_mask(mask.size, 8, {"margin": 5, "roughness": 2}).tobytes())

    def test_shadow_and_glows_preserve_canvas_and_subject(self):
        image = Image.new("RGBA", (96, 64))
        ImageDraw.Draw(image).rectangle([25, 15, 60, 45], fill="#d6a15f")
        output = apply_layer_effects(image, {"shadow": {"offset": [8, 5], "radius": 2, "opacity": .6},
            "outer_glow": {"radius": 2, "opacity": .1}, "inner_glow": {"radius": 2, "opacity": .2},
            "rim_light": {"offset": [2, 2], "opacity": .3}})
        self.assertEqual(output.size, image.size)
        self.assertEqual(output.getpixel((40, 30)), image.getpixel((40, 30)))
        self.assertGreater(output.getpixel((65, 30))[3], image.getpixel((65, 30))[3])
        self.assertEqual(output.getpixel((0, 0))[3], 0)

    def test_material_validation(self):
        for call in (lambda: texture("unknown", (4, 4), seed=0),
                     lambda: texture("paper", (0, 4), seed=0),
                     lambda: texture("paper", (4, 4), seed=True),
                     lambda: texture("paper", (4, 4), seed=0, options={"opacity": 2}),
                     lambda: apply_layer_effects(Image.new("RGBA", (4, 4)), {"unknown": {}})):
            with self.assertRaises(ValueError):
                call()


class FinishingTests(unittest.TestCase):
    def test_color_space_reference_values(self):
        values = rgb_to_lab(np.array([[1., 1., 1.], [0, 0, 0], [1, 0, 0]]))
        np.testing.assert_allclose(values[0], [100, 0, 0], atol=.001)
        np.testing.assert_allclose(values[1], [0, 0, 0], atol=.001)
        np.testing.assert_allclose(values[2], [53.2408, 80.0925, 67.2032], atol=.001)
        samples = np.linspace(0, 1, 100)
        np.testing.assert_allclose(linear_to_srgb(srgb_to_linear(samples)), samples, atol=1e-12)

    def test_identity_brand_grade_is_exact_and_scoped(self):
        result = brand_drift(["#192c35", "#d6a15f", "#ece2d0"], {})
        self.assertTrue(result["passed"])
        self.assertEqual(result["maximum_delta_e"], 0)
        self.assertIn("quantized", result["scope"])
        for patch in result["patches"]:
            self.assertEqual(patch["before"], patch["after"])

    def test_changed_grade_fails_and_uses_delivered_quantization(self):
        self.assertFalse(brand_drift(["#d6a15f"], {"saturation": 0})["passed"])
        colors = np.array([[214, 161, 95]], np.float32)/255
        grade = {"gamma": [1.01, 1.01, 1.01]}
        expected = np.uint8(np.rint(numeric_grade(colors, grade)*255))[0]
        report = brand_drift(["#d6a15f"], grade)
        self.assertEqual(report["patches"][0]["after"], "#"+"".join(f"{x:02X}" for x in expected))

    def test_disabled_stack_is_pixel_identity(self):
        data = np.random.Generator(np.random.PCG64(8)).integers(0, 256, (30, 40, 3), dtype=np.uint8)
        image = Image.fromarray(data, "RGB")
        self.assertEqual(finish_frame(image, quiet(), frame=0, seed=0).tobytes(), image.tobytes())

    def test_fixed_finish_hash_and_frame_determinism(self):
        image = Image.new("RGB", (48, 32), "#52667b")
        result = finish_frame(image, {}, frame=4, seed=77)
        self.assertEqual(hashlib.sha256(result.tobytes()).hexdigest(), "af9b5504f8689cc37c8534ac9a18f56c85fc433fe43f97c71bee17d60b41018a")
        self.assertEqual(result.tobytes(), finish_frame(image, {}, frame=4, seed=77).tobytes())
        self.assertNotEqual(result.tobytes(), finish_frame(image, {}, frame=5, seed=77).tobytes())

    def test_vignette_attenuates_corners_without_crushing_center(self):
        image = Image.new("RGB", (101, 101), (200, 200, 200))
        result = finish_frame(image, quiet(vignette={"strength": .2, "roundness": 1}), frame=0, seed=0)
        self.assertEqual(result.getpixel((50, 50)), (200, 200, 200))
        self.assertEqual(result.getpixel((0, 0)), (160, 160, 160))

    def test_bloom_is_highlight_localized(self):
        image = Image.new("RGB", (80, 80), "black")
        ImageDraw.Draw(image).rectangle([36, 36, 44, 44], fill="white")
        result = finish_frame(image, quiet(bloom={"threshold": .8, "strength": .2, "radius": 3}), frame=0, seed=0)
        self.assertGreater(result.getpixel((32, 40))[0], 0)
        self.assertEqual(result.getpixel((0, 0)), (0, 0, 0))

    def test_optional_atmosphere_and_subpixel_preview_effects(self):
        image = Image.new("RGB", (96, 54), "#404040")
        settings = quiet(delivery_scale=.25, aberration_px=1.5,
                         dust={"count": 12, "radius": 1}, light_leak={"radius": .4, "strength": .1})
        result = finish_frame(image, settings, frame=13, seed=20)
        self.assertEqual(result.size, image.size)
        self.assertNotEqual(result.tobytes(), image.tobytes())
        self.assertEqual(result.tobytes(), finish_frame(image, settings, frame=13, seed=20).tobytes())

    def test_limits_and_unknown_parameters_are_rejected(self):
        image = Image.new("RGB", (8, 8), "gray")
        for settings in ({"aberration_px": 1.501}, {"vignette": {"strength": .3}},
                         {"vignette": {"strength": .08}}, {"grade": {"gamma": 0}},
                         {"typo": 1}, {"grain": {"strenth": .01}}, {"grade": {"gain": float("nan")}}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                finish_frame(image, settings, frame=0, seed=0)
        with self.assertRaises(ValueError):
            brand_drift(["#ffffff80"], {})

    def test_defaults_cannot_be_mutated_by_project(self):
        original = deepcopy(DEFAULT_FINISHING)
        settings = resolved_settings({"grade": {"saturation": .9}})
        settings["grade"]["lift"][0] = .5
        self.assertEqual(DEFAULT_FINISHING, original)


if __name__ == "__main__":
    unittest.main()
