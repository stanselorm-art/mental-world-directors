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
from PIL import Image, ImageColor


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
