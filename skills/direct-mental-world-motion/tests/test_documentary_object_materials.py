"""Regressions for original prop alpha, spatial coverage and physical materials.

These checks exercise pixels and colour inputs. They do not assign an artistic
score or replace the final film's native-frame and motion review.
"""
from __future__ import annotations

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image, ImageColor, ImageDraw


REPO = Path(__file__).resolve().parents[3]
DEMO = REPO / "examples/documentary-demo"
sys.path.insert(0, str(REPO / "skills/direct-mental-world-motion/scripts"))
spec = importlib.util.spec_from_file_location("documentary_material_tests", DEMO / "procedural_objects.py")
objects = importlib.util.module_from_spec(spec)
spec.loader.exec_module(objects)


def profile(brand="northvale"):
    # These routines consume material/palette inputs only. No profile loading,
    # font availability or full production approval is asserted by this fixture.
    value = json.loads((DEMO / "brands" / brand / "brand_kit.json").read_text())
    catalog = json.loads((REPO / "assets/fonts/catalog.json").read_text())["fonts"]
    value["brand"] = {"name": value["name"]}
    value["_runtime"] = {
        "sha256": "material-unit-fixture",
        "fonts": {role: str(REPO / "assets/fonts" / catalog[key]["path"])
                  for role, key in value["fonts"].items()},
    }
    return value


class GeometryStudio(objects.Studio):
    """Record the actual drawn primitives for attachment/coverage checks."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.polygons = []
        self.strokes = []

    def polygon(self, points, role="paper", **options):
        self.polygons.append((points, role, options))
        return super().polygon(points, role, **options)

    def line(self, points, role="paper_ink", **options):
        self.strokes.append((points, role, options))
        return super().line(points, role, **options)


class DocumentaryObjectMaterialsTests(unittest.TestCase):
    def test_translucent_details_preserve_opaque_material_coverage(self):
        source = profile()
        studio = objects.Studio((160, 100), source, 31, cutout=True)
        studio.image = Image.new("RGBA", studio.size, ImageColor.getrgb(source["palette"]["paper"]) + (255,))
        before = np.asarray(studio.image).copy()
        studio.line([(.12, .20), (.88, .72)], "paper_ink", width=12, opacity=.20)
        after = np.asarray(studio.image)
        self.assertTrue(np.all(after[..., 3] == 255))
        changed = np.any(before[..., :3] != after[..., :3], axis=2)
        self.assertGreater(int(changed.sum()), 100)
        self.assertLess(int(changed.sum()), after.shape[0] * after.shape[1] // 10)

    def test_thin_diagonal_has_fractional_coverage_at_requested_size(self):
        studio = objects.Studio((180, 124), profile(), 9, cutout=True)
        studio.line([(.12, .23), (.86, .71)], "primary_accent", width=3)
        result = studio.finish()
        alpha = np.asarray(result)[..., 3]
        self.assertEqual(result.size, (180, 124))
        self.assertEqual(result.info["source_samples"], 3)
        self.assertGreater(len(np.unique(alpha[(alpha > 0) & (alpha < 255)])), 30)
        # The normalized endpoints still map to their requested output region.
        y, x = np.nonzero(alpha > 40)
        self.assertLessEqual(abs(float(x.min()) - .12 * 180), 2)
        self.assertLessEqual(abs(float(x.max()) - .86 * 180), 2)
        self.assertLessEqual(abs(float(y.min()) - .23 * 124), 2)
        self.assertLessEqual(abs(float(y.max()) - .71 * 124), 2)

    def test_hidden_colours_do_not_contaminate_filtered_cutout_edges(self):
        source = profile("voltcrate")
        studio = objects.Studio((160, 100), source, 4, cutout=True)
        studio.line([(.12, .23), (.86, .71)], "primary_accent", width=7)
        clean = np.asarray(studio.finish()).copy()
        poisoned = np.asarray(studio.image).copy()
        poisoned[poisoned[..., 3] == 0, :3] = ImageColor.getrgb(source["palette"]["warning"])
        studio.image = Image.fromarray(poisoned, "RGBA")
        np.testing.assert_array_equal(np.asarray(studio.finish()), clean)

    def test_face_orientation_controls_light_before_texture(self):
        source = profile()
        source["textures"]["strength"] = 0
        means = []
        for normal in ((0, -.88, .48), (.82, .08, .56)):
            studio = objects.Studio((160, 100), source, 8, cutout=True)
            studio.polygon([(.15, .15), (.85, .15), (.85, .85), (.15, .85)],
                           "paper", normal=normal, edge=False)
            pixels = np.asarray(studio.finish())[25:75, 40:120, :3]
            means.append(float(pixels.mean()))
        self.assertGreater(means[0] - means[1], 20)

    def test_rounded_normals_add_vertical_light_roll_without_changing_coverage(self):
        for brand in ("northvale", "voltcrate"):
            source = profile(brand)
            source["textures"]["strength"] = 0
            images = []
            for curvature in (.9, (.9, 1.3)):
                studio = objects.Studio((180, 124), source, 8, cutout=True)
                studio.ellipse((.15, .1, .85, .9), "secondary_accent", edge=False,
                               material="metal", curvature=curvature)
                images.append(np.asarray(studio.finish()))
            with self.subTest(brand=brand):
                np.testing.assert_array_equal(images[0][..., 3], images[1][..., 3])
                # Compare interior bands, away from silhouettes and edge blur.
                differences = [float(a[28:39, 65:115, :3].mean()
                                     - a[85:96, 65:115, :3].mean()) for a in images]
                self.assertGreater(differences[1] - differences[0], 4)

    def test_bridge_cable_ends_touch_the_actual_deck(self):
        studio = GeometryStudio((300, 207), profile(), 12, cutout=True)
        studio.route(29, bridge=True)
        deck = Image.new("L", studio.size)
        drawing = ImageDraw.Draw(deck)
        for points, role, options in studio.polygons:
            # Select the wide structural planes, not the river or pylons.
            if role == studio.exposed and max(p[0] for p in points) - min(p[0] for p in points) > .6:
                drawing.polygon([studio.xy(p) for p in points], fill=255)
        cables = [points for points, role, options in studio.strokes
                  if role == "secondary_accent"]
        self.assertEqual(len(cables), 4)
        for cable in cables:
            with self.subTest(anchor=cable[-1]):
                self.assertEqual(deck.getpixel(studio.xy(cable[-1])), 255,
                                 "A structural cable must terminate on its deck")
        self.assertEqual(deck.getpixel(studio.xy((.86, .30))), 0,
                         "The original floating far-right anchor is outside the deck")

    def test_authored_cloth_relief_models_light_without_random_texture_or_alpha_loss(self):
        for brand in ("northvale", "voltcrate"):
            source = profile(brand)
            source["textures"]["strength"] = 0
            def render(folds=(), seed=8, shadow_opacity=.18):
                changed = deepcopy(source)
                changed["component_skin"]["shadow_opacity"] = shadow_opacity
                studio = objects.Studio((180, 124), changed, seed, cutout=True)
                studio.polygon([(.1, .1), (.9, .1), (.9, .9), (.1, .9)], "paper",
                               edge=False, material="cloth", folds=folds)
                return np.asarray(studio.finish())
            folds = ((.5, .12, .075, .08),)
            flat, raised = render(), render(folds)
            with self.subTest(brand=brand):
                np.testing.assert_array_equal(flat[..., 3], raised[..., 3])
                # Across the crease, normals produce a lit ridge and shaded
                # trough even when every profile texture contribution is zero.
                flat_row = flat[52:72, 40:140, :3].mean(axis=(0, 2))
                raised_row = raised[52:72, 40:140, :3].mean(axis=(0, 2))
                self.assertGreater(float(raised_row.std() - flat_row.std()), 2)
                np.testing.assert_array_equal(raised, render(folds, seed=93))
                stronger = render(folds, shadow_opacity=.4)
                np.testing.assert_array_equal(raised[..., 3], stronger[..., 3])
                self.assertGreater(float(np.abs(raised[35:90, 40:140, :3].astype(float)
                                                - stronger[35:90, 40:140, :3]).mean()), .1)

    def test_bicycle_saddle_and_carrier_are_connected_to_the_frame(self):
        studio = GeometryStudio((300, 207), profile(), 12, cutout=True)
        studio.bicycle()
        strokes = Image.new("L", studio.size)
        drawing = ImageDraw.Draw(strokes)
        for points, role, options in studio.strokes:
            drawing.line([studio.xy(p) for p in points], fill=255,
                         width=max(1, round(options.get("width", 2) * studio.unit)),
                         joint="curve")
        # Foremost bike: these are existing authored saddle/rack/frame points.
        # Flood its painted frame rather than treating proximity as attachment.
        offset, scale = .02, .87
        height = .40 + (1 - scale) * .07
        def point(x, y):
            return studio.xy((offset + x * scale, height + y * scale))
        self.assertEqual(strokes.getpixel(point(.32, .09)), 255)
        ImageDraw.floodfill(strokes, point(.32, .09), 128)
        self.assertEqual(strokes.getpixel(point(.32, .06)), 128,
                         "The saddle must join the seat tube")
        self.assertEqual(strokes.getpixel(point(.11, .17)), 128,
                         "The carrier must join its stays and frame")

    def test_material_improvements_do_not_depend_on_company_name(self):
        source = profile("voltcrate")
        renamed = deepcopy(source)
        renamed["name"] = "Unrelated company"
        renamed["brand"]["name"] = "Unrelated company"
        for kind in ("clock", "people", "bridge", "bicycle"):
            with self.subTest(kind=kind):
                a = objects.render_object(kind, source, size=(180, 124), cutout=True)
                b = objects.render_object(kind, renamed, size=(180, 124), cutout=True)
                self.assertEqual(a.tobytes(), b.tobytes())

    def test_profile_material_and_shadow_parameters_change_real_pixels(self):
        source = profile()
        glossy = deepcopy(source)
        glossy["textures"].update(paper_kind="glossy", strength=.10)
        first = np.asarray(objects.render_object("parcel", source, size=(180,124), cutout=True))
        second = np.asarray(objects.render_object("parcel", glossy, size=(180,124), cutout=True))
        self.assertGreater(np.abs(first[..., :3].astype(float)-second[..., :3]).mean(), .1)
        np.testing.assert_array_equal(first[..., 3], second[..., 3])
        alphas = []
        for amount in (.1, .4):
            changed = deepcopy(source)
            changed["component_skin"]["shadow_opacity"] = amount
            studio = objects.Studio((180,124), changed, 3, cutout=True)
            studio.shadow([(.2,.3),(.7,.2),(.8,.7),(.3,.8)], opacity=.30)
            alphas.append(float(np.asarray(studio.finish())[...,3].sum()))
        self.assertGreater(alphas[1], alphas[0] * 2.5)

    def test_all_authored_families_render_deterministically_and_keep_size(self):
        kinds=("parcel","parcel_stack","clock","dashboard","ledger","checklist",
               "notice","ticket","warehouse","market","shelf","bicycle","districts",
               "route","bridge","people","handshake","envelope","coins","stamp",
               "barrier","rain")
        source=profile()
        for kind in kinds:
            with self.subTest(kind=kind):
                a=objects.render_object(kind,source,variant=17,size=(180,124),cutout=True)
                b=objects.render_object(kind,source,variant=17,size=(180,124),cutout=True)
                self.assertEqual(a.size,(180,124))
                self.assertEqual(a.mode,"RGBA")
                self.assertEqual(a.info["profile_sha256"],"material-unit-fixture")
                self.assertIsNotNone(a.getbbox())
                self.assertEqual(a.tobytes(),b.tobytes())
        printed=objects.render_object("ledger",source,size=(180,124),cutout=False)
        self.assertEqual(printed.size,(180,124))
        self.assertGreater(np.asarray(printed)[...,3].mean(),245)


if __name__ == "__main__":
    unittest.main()
