"""Native-pixel regressions for copy and exposed cutout linework.

These checks reproduce the actual S04 cream-on-paper failure and the S08 dark
bicycle failure. They measure the fully finished frame against a separately
rendered background at solid glyph/stroke pixels, not palette declarations.
They are narrow readability checks, not an artistic or listening approval.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image, ImageColor

REPO = Path(__file__).resolve().parents[3]
DEMO = REPO / "examples/documentary-demo"
SCRIPTS = REPO / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))

from build_look_profile import build_profile
from compositor.components import render_component
from compositor.renderer import Renderer, associated_image, premultiply, project, warp_plane
from look_profile import load_profile


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


art = module("documentary_readability_art", DEMO / "demo_art.py")
with mock.patch.dict(sys.modules, {"demo_art": art}):
    planning = module("documentary_readability_plan", DEMO / "demo_plan.py")
audio = module("documentary_readability_audio", DEMO / "demo_audio.py")


def luminance(rgb):
    rgb = np.asarray(rgb, dtype=np.float32) / 255
    linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    return linear @ np.array([.2126, .7152, .0722])


def pixel_contrast(image, background, mask):
    foreground, ground = luminance(image)[mask], luminance(background)[mask]
    return (np.maximum(foreground, ground) + .05) / (np.minimum(foreground, ground) + .05)


class DocumentaryMaterialRecessionTests(unittest.TestCase):
    def test_native_material_recession_preserves_alpha_and_solid_occlusion(self):
        # Native prop dimensions; use edge/shadow/interior samples deliberately,
        # so a replacement global opacity would fail this regression.
        source = Image.new("RGBA", (900, 620), (220, 185, 110, 255))
        alpha = np.full((620, 900), 255, dtype=np.uint8)
        alpha[:, :80] = 0
        alpha[:, 80:120] = 128
        source.putalpha(Image.fromarray(alpha))
        for brand in ("northvale", "voltcrate"):
            profile = json.loads((DEMO / "brands" / brand / "brand_kit.json").read_text())
            with self.subTest(brand=brand):
                context = art.recede_material(source, profile, .65)
                hero = art.recede_material(source, profile, .23)
                np.testing.assert_array_equal(np.asarray(context)[..., 3], alpha)
                np.testing.assert_array_equal(np.asarray(hero)[..., 3], alpha)
                self.assertEqual(context.size, (900, 620))
                backdrops = [Image.new("RGBA", source.size, profile["palette"][role])
                             for role in ("primary_accent", "secondary_accent")]
                over = [np.asarray(Image.alpha_composite(backdrop, context)) for backdrop in backdrops]
                np.testing.assert_array_equal(over[0][alpha == 255], over[1][alpha == 255])
                self.assertTrue(np.any(over[0][alpha == 0] != over[1][alpha == 0]))
                base = np.array(ImageColor.getrgb(profile["palette"]["base"]), dtype=float)
                original_distance = np.linalg.norm(np.array(source.getpixel((400, 300))[:3]) - base)
                hero_distance = np.linalg.norm(np.array(hero.getpixel((400, 300))[:3]) - base)
                context_distance = np.linalg.norm(np.array(context.getpixel((400, 300))[:3]) - base)
                self.assertLess(context_distance, hero_distance)
                self.assertLess(hero_distance, original_distance)
                self.assertGreater(context_distance, original_distance * .4)

    def test_material_recession_obeys_profile_light_strength_and_base(self):
        source = Image.new("RGBA", (900, 620), (240, 240, 240, 255))
        profile = json.loads((DEMO / "brands/northvale/brand_kit.json").read_text())
        low = deepcopy(profile)
        low["component_skin"]["shadow_opacity"] = .1
        high = deepcopy(profile)
        high["component_skin"]["shadow_opacity"] = .8
        low_pixel = np.array(art.recede_material(source, low, .65).getpixel((400, 300))[:3])
        high_pixel = np.array(art.recede_material(source, high, .65).getpixel((400, 300))[:3])
        base = np.array(ImageColor.getrgb(profile["palette"]["base"]))
        self.assertGreater(np.linalg.norm(high_pixel - base), np.linalg.norm(low_pixel - base))
        changed = deepcopy(low)
        changed["palette"]["base"] = profile["palette"]["secondary_accent"]
        self.assertNotEqual(art.recede_material(source, changed, .65).tobytes(),
                            art.recede_material(source, low, .65).tobytes())
        self.assertEqual(art.recede_material(source, profile, 0).tobytes(), source.tobytes())
        with self.assertRaises(ValueError):
            art.recede_material(source, profile, 1.1)


@unittest.skipUnless(shutil.which("ffmpeg"), "The committed voice fixture needs local FFmpeg")
class DocumentaryReadabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="documentary-readability-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        voice = audio.prepare_voice(cls.root / "voice")
        cls.cases = {}
        cls.images = {}
        for brand, bpm in (("northvale", 100), ("voltcrate", 140)):
            profile_path = cls.root / brand / "look/look_profile.json"
            build_profile(DEMO / "brands" / brand / "brand_kit.json", output=profile_path, project_bpm=bpm)
            profile = load_profile(profile_path)
            plan, raw = planning.build_demo_plan(voice, bpm=bpm)
            root = cls.root / brand / "scene"
            scene, records, assets = art.build_scene(plan, profile_path, root)
            _, _, _, reports = planning.build_manifests(plan, raw, scene, records, asset_root=root)
            cls.cases[brand] = dict(profile=profile, scene=scene, root=root,
                                    records=records, reports=reports, assets=assets)

    def finished(self, brand, frame, *, backing=True, glyphs=True, hero=True,
                 bright_context=None):
        key = (brand, frame, backing, glyphs, hero, bright_context)
        if key not in self.images:
            case = self.cases[brand]
            renderer = Renderer(case["scene"], case["root"])
            for shot in renderer.scene["shots"]:
                if bright_context and shot["start_frame"] <= frame < shot["end_frame"]:
                    # Keep a controlled bright context under the actual copy,
                    # independent of the current illustration's negative space.
                    # Its palette and projection come from the real scene.
                    index = next(i for i, layer in enumerate(shot["layers"])
                                 if layer["id"] == bright_context + "-backing")
                    paper = deepcopy(shot["layers"][index])
                    width, height = paper["size"]
                    # This fixture is inserted after bind_scene(), so use the
                    # resolved profile colour as well as its semantic role.
                    ink = case["profile"]["palette"]["ink"]
                    paper.update(id="readability-control-" + bright_context, fill_role="ink", fill=ink,
                                 primitives=[{"shape": "rectangle", "fill_role": "ink",
                                              "fill": ink,
                                              "box": [0, 0, width - 1, height - 1]}])
                    shot["layers"].insert(index, paper)
                if not backing:
                    shot["layers"] = [layer for layer in shot["layers"] if not layer["id"].endswith("-backing")]
                if not hero:
                    shot["layers"] = [layer for layer in shot["layers"] if layer["id"] != "hero"]
                if not glyphs:
                    for layer in shot["layers"]:
                        if layer.get("kind") == "text":
                            layer["color"] = [0, 0, 0, 0]
                            # Fill an active block's glyphs with its own colour,
                            # retaining the actual highlight background below.
                            if layer.get("highlight", {}).get("style") == "block":
                                layer["highlight"]["text_color"] = layer["highlight"]["color"]
            self.images[key] = np.asarray(renderer.render(frame))
        return self.images[key]

    def glyph_mask(self, brand, frame, identifier):
        case = self.cases[brand]
        renderer = Renderer(case["scene"], case["root"])
        shot = next(shot for shot in renderer.scene["shots"] if shot["start_frame"] <= frame < shot["end_frame"])
        layer = next(layer for layer in shot["layers"] if layer["id"] == identifier)
        layer.pop("words", None); layer.pop("highlight", None)
        layer["color"] = [255, 255, 255, 255]
        alpha = np.mean([renderer.shot(shot, time, only_layer=identifier)[..., 3]
                         for time in renderer.sample_times(frame)], axis=0)
        # Exclude raster/warp antialias fringes; measure actual solid glyph ink.
        return alpha >= .99

    def test_native_headline_and_disclosure_remain_readable_over_prints(self):
        for brand in self.cases:
            for frame, identifier in ((103, "information"), (104, "information"),
                                      (105, "information"), (66, "disclosure"),
                                      (76, "disclosure"), (105, "disclosure")):
                with self.subTest(brand=brand, frame=frame, layer=identifier):
                    mask = self.glyph_mask(brand, frame, identifier)
                    self.assertGreater(np.count_nonzero(mask), 150)
                    contrast = pixel_contrast(self.finished(brand, frame),
                                              self.finished(brand, frame, glyphs=False), mask)
                    self.assertGreaterEqual(float(contrast.min()), 4.5)
        # A controlled bright paper plane reproduces the original failure even
        # when the authored art moves away from the copy. Removing only the
        # matte must fail; retaining it must protect the same finished pixels.
        mask = self.glyph_mask("northvale", 105, "information")
        contrast = pixel_contrast(self.finished("northvale", 105, backing=False, bright_context="information"),
                                  self.finished("northvale", 105, backing=False, glyphs=False, bright_context="information"), mask)
        self.assertLess(float(np.quantile(contrast, .01)), 3)
        protected = pixel_contrast(self.finished("northvale", 105, bright_context="information"),
                                   self.finished("northvale", 105, glyphs=False, bright_context="information"), mask)
        self.assertGreaterEqual(float(protected.min()), 4.5)
        for brand in self.cases:
            mask = self.glyph_mask(brand, 76, "disclosure")
            contrast = pixel_contrast(self.finished(brand, 76, backing=False, bright_context="disclosure"),
                                      self.finished(brand, 76, backing=False, glyphs=False, bright_context="disclosure"), mask)
            self.assertLess(float(contrast.min()), 4.5)
            protected = pixel_contrast(self.finished(brand, 76, bright_context="disclosure"),
                                       self.finished(brand, 76, glyphs=False, bright_context="disclosure"), mask)
            self.assertGreaterEqual(float(protected.min()), 4.5)

    def test_chart_value_glyphs_stay_fixed_through_first_held_exposures(self):
        """Moving bars must not move their final values during a reading hold.

        Read the real scene's label boxes and pixels at all three shutter
        samples of frames 630 and 631. Camera blur remains a separate spatial
        operation; the chart bars must still produce different source pixels.
        """
        for brand, case in self.cases.items():
            with self.subTest(brand=brand):
                renderer = Renderer(case["scene"], case["root"])
                shot = renderer.scene["shots"][21]
                layer = next(item for item in shot["layers"] if item["id"] == "information")
                self.assertEqual(layer["component"], "data_chart")
                first = case["records"][21]["copy_start_frame"]
                self.assertEqual(first, shot["start_frame"])
                times = [sample for frame in (first, first+1) for sample in renderer.sample_times(frame)]
                self.assertEqual(len(set(times)), 6)
                images = [render_component(layer, frame=time, fps=24,
                                           seed=case["scene"]["seed"], asset_root=case["root"])
                          for time in times]
                self.assertGreater(len({image.tobytes() for image in images}), 1,
                                   "The animated bars must retain subframe motion")
                regions = [{row["text"]: row for row in image.info["text_regions"]}
                           for image in images]
                for value in ("1", "12"):
                    boxes = [row[value]["box"] for row in regions]
                    self.assertTrue(all(box == boxes[0] for box in boxes),
                                    f"{value} moves while its value is held for reading")
                    x, y, width, height = boxes[0]
                    patches = [image.crop((x, y, x + width, y + height)).tobytes()
                               for image in images]
                    self.assertEqual(len(set(patches)), 1,
                                     f"{value} changes pixels inside its fixed reading box")

    def test_incoming_copy_and_surface_have_one_complete_exposure_at_the_cut(self):
        """World dissolves/wipes cannot fade or splice a new proposition.

        Evaluate every actual shutter sample at every ordinary handoff, not
        only the integer cut. The complete proposition switches above the
        continuing world morph; the continuously carried chart is exempt.
        """
        for brand, case in self.cases.items():
            renderer = Renderer(case["scene"], case["root"])
            for index, boundary in enumerate(renderer.scene["transitions"]):
                if index == 21:
                    continue
                shot = renderer.scene["shots"][index + 1]
                for layer in shot["layers"]:
                    if layer["id"] not in {"information", "information-backing"}:
                        continue
                    with self.subTest(brand=brand, boundary=index + 1, layer=layer["id"]):
                        for frame in range(boundary["start_frame"], boundary["cut_frame"]):
                            for sample in renderer.sample_times(frame):
                                self.assertEqual(project(layer, shot["camera"], sample, 1920, 1080)["opacity"], 0)
                        for sample in renderer.sample_times(boundary["cut_frame"]):
                            self.assertEqual(project(layer, shot["camera"], sample, 1920, 1080)["opacity"], 1)
                record = case["records"][index + 1]
                if record["timed_words"]:
                    first = record["timed_words"][0]
                    self.assertLessEqual(record["copy_start_frame"] - first["start_frame"],
                                         case["profile"]["craft"]["word_cue_tolerance_frames"])
                    self.assertLess(record["copy_start_frame"], first["end_frame"],
                                    "The first highlighted word must still be on screen during its cue")

    def test_physical_context_and_title_hero_keep_opaque_materials(self):
        for brand, case in self.cases.items():
            for shot in case["scene"]["shots"]:
                with self.subTest(brand=brand, shot=shot["id"]):
                    for layer in shot["layers"]:
                        if layer["id"] not in {"hero", "context"}:
                            continue
                        self.assertEqual(layer.get("opacity", 1), 1)
                        image = Image.open(case["root"] / layer["path"]).convert("RGBA")
                        self.assertEqual(image.size, (900, 620))
                        # Rain/cloud miniatures are intentionally translucent
                        # media; solid object faces must still be opaque.
                        if not Path(layer["path"]).stem.endswith("-rain"):
                            self.assertGreater(np.count_nonzero(np.asarray(image)[..., 3] == 255), 100)
                        if layer["id"] == "context":
                            self.assertGreater(layer["focus_blur"], 1)

    def test_documented_transition_defects_have_no_partial_incoming_pixels(self):
        """Reproduce the actual shared-route/hidden/recovery/end-card cases.

        Suppressing incoming semantic pixels must leave the complete finished
        frame unchanged before ownership. Its actual blank material, geometry,
        masks and backing still participate in the surface handoff. Removing
        entry protection must expose blended/sliced content, and the incoming
        content must demonstrably change pixels once it owns the frame.
        """
        from PIL import ImageFilter
        for brand, case in self.cases.items():
            for incoming in (11, 38, 44, 49):
                boundary = case["scene"]["transitions"][incoming - 1]
                frame = boundary["cut_frame"] - 1
                actual = Renderer(case["scene"], case["root"])
                absent = Renderer(deepcopy(case["scene"]), case["root"])
                next(layer for layer in absent.scene["shots"][incoming]["layers"]
                     if layer["id"] == "information")["_test_suppress_semantics"] = True
                original_source = absent.source
                def suppress_semantics(layer, time):
                    # Internal blank-surface textures pass through untouched.
                    # No layer, backing or authored geometry is removed.
                    if not layer.get("_test_suppress_semantics") or layer.get("kind") not in {"text", "component"}:
                        return original_source(layer, time)
                    if layer.get("kind") == "component" and layer.get("paper", True):
                        return original_source({**layer, "kind": "texture", "animated": False,
                                                "_component_surface": layer}, time)
                    return Image.new("RGBa", tuple(layer["size"]))
                broken = deepcopy(case["scene"])
                broken["transitions"][incoming-1]["protected_layers"] = [name for name in broken["transitions"][incoming-1]["protected_layers"]
                    if name not in {"information", "information-backing"}]
                for layer in broken["shots"][incoming]["layers"]:
                    if layer["id"] in {"information", "information-backing"}:
                        curve = layer["keyframes"][2:]
                        if curve:
                            layer["keyframes"] = curve
                        else:
                            layer.pop("keyframes")
                unprotected = Renderer(broken, case["root"])
                with self.subTest(brand=brand, incoming=case["scene"]["shots"][incoming]["id"]):
                    protected = np.asarray(actual.render(frame))
                    with mock.patch.object(absent, "source", side_effect=suppress_semantics):
                        np.testing.assert_array_equal(protected, np.asarray(absent.render(frame)))
                        settled = boundary["cut_frame"]
                        self.assertGreater(np.count_nonzero(np.any(np.asarray(actual.render(settled)) != np.asarray(absent.render(settled)), axis=2)), 1000)
                    self.assertGreater(np.count_nonzero(np.any(protected != np.asarray(unprotected.render(frame)), axis=2)), 1000)
                    for delivered, owner in ((frame, incoming-1), (settled, incoming)):
                        sample = actual.sample_times(delivered)[1]  # actual centre of three samples
                        shot = actual.scene["shots"][owner]
                        layer = next(row for row in shot["layers"] if row["id"] == "information")
                        reference = actual.shot(shot, sample, only_layers=["information", "information-backing"], transparent=True)
                        content = {**layer, "paper": False} if layer.get("kind") == "component" else layer
                        semantic = actual.source(content, sample)
                        authored = actual.source(layer, sample)
                        # Bicubic overshoot can make a fringe's warped alpha
                        # reach one. Require a two-source-pixel fully opaque
                        # neighbourhood, independently of candidate RGB.
                        coverage = ((np.asarray(semantic)[..., 3] == 255)
                                    & (np.asarray(authored)[..., 3] == 255))
                        core = Image.fromarray(np.uint8(coverage)*255).filter(ImageFilter.MinFilter(5))
                        mask = warp_plane(Image.merge("RGBa", (core, core, core, core)),
                            project(content, shot["camera"], sample, 1920, 1080), actual.size, actual.scale)
                        self.assertIsNotNone(mask)
                        plane, x, y = mask
                        solid = np.zeros(reference.shape[:2], dtype=bool)
                        solid[y:y+plane.shape[0], x:x+plane.shape[1]] = plane[..., 3] >= 1-1e-6
                        solid &= reference[..., 3] >= 1-1e-6
                        self.assertGreater(np.count_nonzero(solid), 100)
                        # Expected pixels remain the complete original
                        # authored card/type/backing. Compare rounded bytes
                        # to keep the one-level tolerance free of float drift.
                        observed = np.rint(actual.instantaneous(sample)[solid]*255).astype(np.int16)
                        expected = np.rint(reference[solid]*255).astype(np.int16)
                        self.assertLessEqual(int(np.abs(observed-expected).max()), 1)

    def test_persistent_disclosure_is_identical_across_the_actual_transition(self):
        for brand, case in self.cases.items():
            with self.subTest(brand=brand):
                renderer = Renderer(case["scene"], case["root"])
                before, after = renderer.scene["shots"][1:3]
                frame = 66
                mask = self.glyph_mask(brand, frame, "disclosure")
                # Both complete tableaux have different props. Their opaque
                # disclosure region must nonetheless contain the same pixels.
                np.testing.assert_array_equal(renderer.shot(before, frame)[mask],
                                              renderer.shot(after, frame)[mask])
                self.assertEqual({key: value["status"] for key, value in case["reports"].items()},
                                 {"timing": "valid", "shot_design": "valid", "choreography": "valid"})
                record = case["records"][3]
                self.assertLessEqual(record["copy_start_frame"], 105)
                self.assertGreater(record["copy_end_frame"], 105)
                self.assertEqual(record["timed_words"], [
                    {"text": "THE", "start_frame": 101, "end_frame": 103},
                    {"text": "PROMISE", "start_frame": 103, "end_frame": 115}])

    def test_native_cutout_bicycle_wheels_have_visible_contrast(self):
        for brand, case in self.cases.items():
            with self.subTest(brand=brand):
                profile = case["profile"]
                renderer = Renderer(case["scene"], case["root"])
                shot = renderer.scene["shots"][7]
                layer = next(layer for layer in shot["layers"] if layer["id"] == "hero")
                # Contrast against the adjacent backing is a settled-object
                # measurement. A fractional sample may still be in a transfer
                # even when the integer frame equals that transfer's end.
                frame = next(frame for frame in range(case["records"][7]["action_end_frame"],
                                                       shot["end_frame"])
                             if all(not boundary["start_frame"] <= sample < boundary["end_frame"]
                                    for sample in renderer.sample_times(frame)
                                    for boundary in renderer.scene["transitions"]))
                asset = next(item for item in case["assets"]["assets"]
                             if item["path"] == layer["path"])
                variant = asset["continuous_object_variant"]
                dark_profile = deepcopy(profile)
                dark_profile["palette"]["ink"] = profile["palette"]["paper_ink"]
                # Identify the ink before the source's spatial antialiasing.
                # Promoting every changed output RGB value to opaque coverage
                # incorrectly includes barely covered rim/spoke fringes.
                studio = sys.modules["documentary_procedural_objects"].Studio
                finish = studio.finish
                native = []
                def capture_native(instance):
                    native.append(np.asarray(instance.image).copy())
                    return finish(instance)
                with mock.patch.object(studio, "finish", capture_native):
                    repaired = art.prop("bicycle", profile, variant=variant, cutout=True)
                    previous = art.prop("bicycle", dark_profile, variant=variant, cutout=True)
                with Image.open(case["root"] / layer["path"]) as actual_source:
                    np.testing.assert_array_equal(np.asarray(repaired), np.asarray(actual_source.convert("RGBA")))
                delta = np.any(native[0][..., :3] != native[1][..., :3], axis=2)
                # The regression concerns the exposed rightmost wheel against
                # the scene base. Derive its ellipse from bicycle() geometry.
                # The former x > .62 region also sampled overlapping larger
                # wheels over the market; removing the whole hero is not their
                # adjacent backing. Do not claim that broader region passes.
                offset, scale = .47, .51
                cx = offset + .66 * scale
                cy = .40 + (1 - scale) * .07 + .39 * scale
                rx, ry = .13 * scale, .19 * scale
                yy, xx = np.indices(delta.shape, dtype=np.float32)
                wheel = (((xx / delta.shape[1] - cx) / rx) ** 2
                         + ((yy / delta.shape[0] - cy) / ry) ** 2) <= 1
                coverage = Image.fromarray(np.uint8(delta & wheel) * 255, "L")
                coverage = coverage.resize(repaired.size, Image.Resampling.LANCZOS)
                source = Image.new("RGBA", repaired.size, (255, 255, 255, 0))
                source.putalpha(coverage)
                source = source.resize(tuple(layer["size"]), Image.Resampling.LANCZOS)
                samples = []
                for time in renderer.sample_times(frame):
                    transform = project(layer, shot["camera"], time, 1920, 1080)
                    plane, x, y = warp_plane(associated_image(premultiply(source)), transform, (1920, 1080))
                    alpha = np.zeros((1080, 1920), np.float32)
                    alpha[y:y+plane.shape[0], x:x+plane.shape[1]] = plane[..., 3]
                    samples.append(alpha)
                mask = np.mean(samples, axis=0) >= .99
                self.assertGreater(np.count_nonzero(mask), 300)
                contrast = pixel_contrast(self.finished(brand, frame),
                                          self.finished(brand, frame, hero=False), mask)
                self.assertGreaterEqual(float(np.quantile(contrast, .01)), 3)
                # The actual old dark-ink choice must still fail the same
                # geometric samples and 3:1 gate after all final finishing.
                old_path = self.root / (brand + "-original-dark-bicycle.png")
                previous.save(old_path)
                old_scene = deepcopy(case["scene"])
                old_hero = next(layer for layer in old_scene["shots"][7]["layers"]
                                if layer["id"] == "hero")
                old_hero["path"] = str(old_path)
                old_frame = np.asarray(Renderer(old_scene, case["root"]).render(frame))
                old_contrast = pixel_contrast(old_frame, self.finished(brand, frame, hero=False), mask)
                self.assertLess(float(np.quantile(old_contrast, .01)), 3)

    def test_cutout_strokes_change_without_recolouring_paper_face_details(self):
        for brand, case in self.cases.items():
            profile = case["profile"]
            alternate = deepcopy(profile)
            alternate["palette"]["ink"] = profile["palette"]["paper_ink"]
            for kind in ("bicycle", "people", "bridge", "route", "shelf", "barrier"):
                with self.subTest(brand=brand, kind=kind):
                    a = np.asarray(art.prop(kind, profile, cutout=True))
                    b = np.asarray(art.prop(kind, alternate, cutout=True))
                    self.assertGreater(np.count_nonzero(np.any(a != b, axis=2)), 50)
                    # The paper-print version must keep its original dark ink.
                    np.testing.assert_array_equal(np.asarray(art.prop(kind, profile)),
                                                  np.asarray(art.prop(kind, alternate)))
            for kind in ("clock", "ticket", "ledger", "parcel", "envelope"):
                with self.subTest(brand=brand, paper_face=kind):
                    np.testing.assert_array_equal(np.asarray(art.prop(kind, profile, cutout=True)),
                                                  np.asarray(art.prop(kind, alternate, cutout=True)))


if __name__ == "__main__":
    unittest.main()
