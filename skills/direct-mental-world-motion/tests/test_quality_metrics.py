"""Concrete pixel fixtures for warning metrics, not proxies for aesthetic review."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from quality_metrics import frame_metrics, luminance, logo_clearspace, motion_difference, relative_luminance, text_contrast


class PictureMetricsTests(unittest.TestCase):
    def test_picture_luma_is_encoded_domain_and_clamped_by_valid_inputs(self):
        for color, expected in [([255, 0, 0], .2126), ([0, 255, 0], .7152), ([0, 0, 255], .0722), ([255, 255, 255], 1)]:
            image = np.full((12, 16, 3), color, np.uint8)
            with self.subTest(color=color):
                self.assertAlmostEqual(frame_metrics(image)["mean_luminance"], expected, places=6)
        gray = np.full((12, 16, 3), .25, np.float32)
        self.assertAlmostEqual(frame_metrics(gray)["mean_luminance"], .25, places=7)
        self.assertLess(float(relative_luminance([.25, .25, .25])), .06)

    def test_black_frame_and_cut_jump_are_measured_without_inventing_fade_intent(self):
        black = np.zeros((40, 60, 3), np.uint8)
        white = np.full_like(black, 255)
        midpoint = np.full_like(black, 128)
        dark = frame_metrics(black)
        bright = frame_metrics(white)
        self.assertEqual(dark["mean_luminance"], 0)
        self.assertEqual(bright["mean_luminance"], 1)
        self.assertGreater(bright["mean_luminance"] - dark["mean_luminance"], .25)
        self.assertGreater(motion_difference(black, midpoint), .4)
        self.assertNotIn("intentional_fade", dark)

    def test_raw_grain_does_not_certify_structural_texture(self):
        flat = np.full((128, 192, 3), .5, np.float32)
        rng = np.random.default_rng(1027)
        grain = np.clip(flat + rng.normal(0, .02, (128, 192, 1)), 0, 1).astype(np.float32)
        flat_metrics, grain_metrics = frame_metrics(flat), frame_metrics(grain)
        self.assertEqual(flat_metrics["near_flat_fraction"], 1)
        self.assertEqual(flat_metrics["raw_near_flat_fraction"], 1)
        self.assertGreater(grain_metrics["near_flat_fraction"], .95)
        self.assertLess(grain_metrics["raw_near_flat_fraction"], .05)
        self.assertGreater(grain_metrics["high_frequency_only_fraction"], .95)

    def test_structured_material_texture_differs_from_flat_field(self):
        x = np.arange(192)
        pattern = .5 + .1 * np.sin(2 * np.pi * x / 12)
        texture = np.broadcast_to(pattern[None, :, None], (128, 192, 3)).astype(np.float32)
        result = frame_metrics(texture)
        self.assertLess(result["near_flat_fraction"], .1)
        self.assertGreater(result["mean_structural_tile_std"], .04)

    def test_tile_fraction_is_weighted_by_real_pixel_area(self):
        image = np.full((32, 48, 3), .5, np.float32)
        x = np.arange(16)
        image[:, 32:] = (.5 + .15 * np.sin(2 * np.pi * x / 8))[None, :, None]
        result = frame_metrics(image)
        self.assertEqual(result["pixel_count"], 32 * 48)
        self.assertEqual(result["tile_count"], 2)
        self.assertAlmostEqual(result["near_flat_fraction"], 2 / 3, places=6)

    def test_structural_motion_ignores_fine_grain_but_detects_real_displacement(self):
        first = np.full((288, 512, 3), .3, np.float32)
        first[90:170, 110:210] = .9
        moved = np.full_like(first, .3)
        moved[90:170, 126:226] = .9
        rng = np.random.default_rng(122)
        grain1 = np.clip(first + rng.normal(0, .02, first.shape), 0, 1).astype(np.float32)
        grain2 = np.clip(first + rng.normal(0, .02, first.shape), 0, 1).astype(np.float32)
        self.assertEqual(motion_difference(first, first), 0)
        self.assertLess(motion_difference(grain1, grain2), .003)
        self.assertGreater(motion_difference(first, moved), .006)

    def test_chromatic_change_is_not_hidden_by_similar_luma(self):
        red = np.full((50, 80, 3), [255, 0, 0], np.uint8)
        green = np.full_like(red, [0, 76, 0])
        self.assertLess(abs(frame_metrics(red)["mean_luminance"] - frame_metrics(green)["mean_luminance"]), .001)
        self.assertGreater(motion_difference(red, green), .3)

    def test_invalid_pixels_dimensions_and_nonopaque_inputs_fail(self):
        invalid = [np.zeros((0, 3, 3), np.uint8), np.full((3, 3, 3), np.nan), np.full((3, 3, 3), 2., np.float32), np.zeros((3, 3, 3), bool)]
        for image in invalid:
            with self.assertRaises(ValueError):
                frame_metrics(image)
        with self.assertRaisesRegex(ValueError, "Composite transparent"):
            frame_metrics(Image.new("RGBA", (5, 5), (255, 255, 255, 128)))
        with self.assertRaisesRegex(ValueError, "identical native dimensions"):
            motion_difference(np.zeros((5, 5, 3), np.uint8), np.zeros((5, 6, 3), np.uint8))
        with self.assertRaises(ValueError):
            frame_metrics(np.zeros((5, 5, 3), np.uint8), flat_std_threshold=True)


class ContrastTests(unittest.TestCase):
    def fixture(self, ink=(0, 0, 0), background=(255, 255, 255)):
        image = np.full((32, 48, 3), background, np.uint8)
        foreground = np.zeros((32, 48), bool)
        foreground[10:22, 15:33] = True
        image[foreground] = ink
        background_mask = np.zeros_like(foreground)
        background_mask[5:27, 10:38] = True
        background_mask &= ~foreground
        return image, foreground, background_mask

    def test_actual_masked_black_and_white_has_ratio_21(self):
        image, foreground, background = self.fixture()
        result = text_contrast(image, region=[0, 0, 48, 32], foreground_mask=foreground, background_mask=background)
        self.assertEqual(result["status"], "measured")
        self.assertEqual(result["ratio"], 21)
        self.assertFalse(result["below_threshold"])
        self.assertFalse(result["declared_ink_used"])

    def test_body_threshold_is_not_rounded_up(self):
        for ink, below in [((119, 119, 119), True), ((118, 118, 118), False)]:
            image, foreground, background = self.fixture(ink)
            result = text_contrast(image, region=[0, 0, 48, 32], foreground_mask=foreground, background_mask=background)
            with self.subTest(ink=ink):
                self.assertEqual(result["threshold"], 4.5)
                self.assertEqual(result["below_threshold"], below)
        self.assertGreater(text_contrast(image, region=[0, 0, 48, 32], foreground_mask=foreground, background_mask=background)["ratio"], 4.5)

    def test_large_type_uses_three_and_remains_a_declared_size(self):
        for ink, below in [((148, 148, 148), False), ((149, 149, 149), True)]:
            image, foreground, background = self.fixture(ink)
            result = text_contrast(image, region=[0, 0, 48, 32], foreground_mask=foreground, background_mask=background, text_size="large")
            with self.subTest(ink=ink):
                self.assertEqual(result["threshold"], 3)
                self.assertEqual(result["below_threshold"], below)
                self.assertTrue(any("caller declaration" in item for item in result["limitations"]))

    def test_actual_pixels_override_an_optimistic_ink_declaration(self):
        image, foreground, background = self.fixture((150, 150, 150))
        result = text_contrast(image, region=[0, 0, 48, 32], foreground_mask=foreground,
                               background_mask=background, ink_rgb="#000000")
        self.assertTrue(result["below_threshold"])
        self.assertEqual(result["status"], "measured")
        self.assertFalse(result["declared_ink_used"])

    def test_local_background_variation_cannot_be_hidden_by_its_average(self):
        image, foreground, background = self.fixture()
        image[5:9, 10:38] = (5, 5, 5)
        result = text_contrast(image, region=[0, 0, 48, 32], foreground_mask=foreground, background_mask=background)
        self.assertLess(result["ratio"], 1.1)
        self.assertTrue(result["below_threshold"])

    def test_foreground_only_derives_a_local_ring_and_excludes_alpha_fringe(self):
        image, foreground, _ = self.fixture()
        mask = foreground.astype(np.uint8) * 255
        mask[9, 15:33] = 64
        image[9, 15:33] = 190
        result = text_contrast(image, region=[5, 4, 38, 24], foreground_mask=mask)
        self.assertEqual(result["status"], "measured")
        self.assertEqual(result["ratio"], 21)
        self.assertEqual(result["foreground_pixels"], int(foreground.sum()))
        self.assertIn("derived local background ring", result["method"])

    def test_missing_masks_are_unverified_and_declared_ink_is_only_heuristic(self):
        image = np.full((12, 18, 3), 255, np.uint8)
        missing = text_contrast(image, region=[0, 0, 18, 12])
        self.assertEqual(missing["status"], "unverified")
        self.assertIsNone(missing["ratio"])
        self.assertIsNone(missing["below_threshold"])
        declared = text_contrast(image, region=[0, 0, 18, 12], ink_rgb="#000000")
        self.assertEqual(declared["status"], "heuristic")
        self.assertEqual(declared["ratio"], 21)
        self.assertEqual(declared["ink_match_pixels"], 0)
        self.assertTrue(any("does not establish that text was rendered" in item for item in declared["limitations"]))

    def test_empty_masks_do_not_become_passing_measurements(self):
        image, foreground, background = self.fixture()
        result = text_contrast(image, region=[0, 0, 48, 32], foreground_mask=np.zeros_like(foreground), background_mask=background)
        self.assertEqual(result["status"], "unverified")
        self.assertIsNone(result["ratio"])
        result = text_contrast(image, region=[15, 10, 18, 12], foreground_mask=foreground)
        self.assertEqual(result["status"], "unverified")

    def test_bad_geometry_or_masks_fail_explicitly(self):
        image, foreground, _ = self.fixture()
        bad = [lambda: text_contrast(image, region=[-1, 0, 10, 10], ink_rgb="#fff000"),
               lambda: text_contrast(image, region=[0, 0, 10.0, 10], ink_rgb="#fff000"),
               lambda: text_contrast(image, region=[0, 0, 48, 32], foreground_mask=foreground, background_mask=foreground),
               lambda: text_contrast(image, region=[0, 0, 48, 32], foreground_mask=np.ones((2, 3))),
               lambda: text_contrast(image, region=[0, 0, 48, 32], ink_rgb=[True, 0, 0]),
               lambda: text_contrast(image, region=[0, 0, 48, 32], text_size="heading")]
        for call in bad:
            with self.assertRaises(ValueError):
                call()


class LogoClearspaceTests(unittest.TestCase):
    def test_intersection_is_measured_and_edge_touching_is_allowed(self):
        result = logo_clearspace([20, 20, 20, 10], clearspace=10,
                                 obstacles=[{"id": "headline", "box": [49, 20, 5, 5]}, {"id": "touch", "box": [50, 20, 8, 8]}], frame_size=[100, 80])
        self.assertEqual(result["status"], "measured")
        self.assertEqual(result["expanded_box"], [10, 10, 40, 30])
        self.assertEqual(len(result["intersections"]), 1)
        self.assertEqual(result["intersections"][0]["obstacle_id"], "headline")
        self.assertEqual(result["intersections"][0]["area_pixels"], 5)

    def test_required_margin_outside_frame_is_flagged(self):
        result = logo_clearspace([2, 20, 20, 10], clearspace=[10, 3, 5, 3], obstacles=[], frame_size=[100, 80])
        self.assertTrue(result["violation"])
        self.assertEqual(result["violations"], [{"kind": "frame_edge", "edge": "left", "outside_pixels": 8}])

    def test_missing_obstacle_inventory_is_unverified(self):
        result = logo_clearspace([20, 20, 20, 10], clearspace=5, obstacles=None, frame_size=[100, 80])
        self.assertEqual(result["status"], "unverified")
        self.assertIsNone(result["violation"])
        self.assertTrue(any("caller-supplied" in item for item in result["limitations"]))

    def test_invalid_rectangles_and_boolean_parameters_fail(self):
        cases = [dict(logo_box=[0, 0, -1, 3], clearspace=1, obstacles=[], frame_size=[100, 80]),
                 dict(logo_box=[0, 0, 1, 3], clearspace=True, obstacles=[], frame_size=[100, 80]),
                 dict(logo_box=[0, 0, 1, 3], clearspace=1, obstacles=[], frame_size=[True, 80]),
                 dict(logo_box=[0, 0, 1, 3], clearspace=1, obstacles=[[float("nan"), 0, 5, 5]], frame_size=[100, 80])]
        for arguments in cases:
            with self.assertRaises(ValueError):
                logo_clearspace(**arguments)


if __name__ == "__main__":
    unittest.main()
