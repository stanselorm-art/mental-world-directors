"""Exercise the two real documentary looks against the unchanged craft gates.

The fixture decodes its committed synthetic voice and authors all fifty scenes.
Native regression samples include negative controls for missing route copy and
overlapping dissolve words. Exhaustive final-film visual and listening review
belong to delivery, not to an automatic test's pass label.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import wave

import numpy as np
from PIL import Image


REPO = Path(__file__).resolve().parents[3]
DEMO = REPO / "examples/documentary-demo"
SCRIPTS = REPO / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))

from build_look_profile import build_profile
from compositor.renderer import Renderer, project
from compositor.transfers import plane_points
from look_profile import load_profile
from plan_timing import duration_fraction, half_up
from validate_choreography import validate as validate_choreography


def load_module(name, path):
    """Keep the earlier documentary-grade-demo's demo_plan import independent."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


art = load_module("documentary_integration_art_tests", DEMO / "demo_art.py")
with mock.patch.dict(sys.modules, {"demo_art": art}):
    plan_module = load_module("documentary_integration_plan_tests", DEMO / "demo_plan.py")
audio_module = load_module("documentary_integration_audio_tests", DEMO / "demo_audio.py")


@unittest.skipUnless(shutil.which("ffmpeg"), "The offline voice and exact SVG path need local FFmpeg")
class DocumentaryDemoIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="documentary-integration-tests-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.audio = audio_module.prepare_voice(cls.root / "voice")
        cls.brands = {}
        for name, bpm in (("northvale", 100), ("voltcrate", 140)):
            directory = cls.root / name
            profile_path = directory / "direction/look_profile.json"
            build_profile(DEMO / "brands" / name / "brand_kit.json", output=profile_path,
                          project_bpm=bpm)
            profile = load_profile(profile_path)
            plan, raw = plan_module.build_demo_plan(cls.audio, bpm=bpm)
            scene_root = directory / "scene"
            scene, records, assets = art.build_scene(plan, profile_path, scene_root)
            ledger, choreography, directed, reports = plan_module.build_manifests(
                plan, raw, scene, records, asset_root=scene_root)
            cls.brands[name] = {"profile": profile, "plan": plan, "raw": raw,
                               "scene": scene, "records": records, "assets": assets,
                               "ledger": ledger, "choreography": choreography,
                               "directed": directed, "reports": reports, "root": scene_root}

    def test_actual_unpadded_voice_and_both_formula_results(self):
        with wave.open(self.audio["voice_path"], "rb") as source:
            self.assertEqual((source.getframerate(), source.getnchannels(),
                              source.getsampwidth(), source.getnframes()),
                             (48000, 1, 3, 2_886_240))
        self.assertEqual(duration_fraction(self.audio["narration"]), Fraction(6013, 100))
        self.assertEqual(self.audio["padding_samples"], 0)
        self.assertFalse(self.audio["time_stretching"])
        self.assertFalse(self.audio["runtime_synthesis"])
        self.assertFalse(self.audio["network_used"])
        self.assertEqual(self.audio["listening_review"], "not_performed")
        script = (DEMO / "script.txt").read_bytes()
        self.assertEqual(len(script.decode().split()), 171)
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                plan = case["plan"]
                self.assertEqual(plan["formula"]["chosen_shots"], 50)
                self.assertEqual((plan["shot_count"], plan["total_frames"]), (50, 1444))
                self.assertEqual(plan["script"]["sha256"], hashlib.sha256(script).hexdigest())
                self.assertEqual(plan["narration"]["sha256"], self.audio["timing"]["voice_sha256"])
                self.assertEqual(plan["bpm"], case["profile"]["sound"]["bpm"])
                self.assertEqual(len(case["scene"]["transitions"]), 49)

    def test_real_word_windows_are_complete_and_identical_between_brands(self):
        left, right = (self.brands[name]["plan"] for name in ("northvale", "voltcrate"))
        original = json.loads((DEMO / "assets/voice/timing.json").read_text())["words"]
        self.assertEqual(left["words"], right["words"])
        self.assertEqual(left["timing_basis"], "synthetic_timing")
        self.assertEqual([i for shot in left["shots"] for i in shot["word_indices"]], list(range(171)))
        self.assertEqual(left["shots"][0]["start_frame"], 0)
        for shot_a, shot_b in zip(left["shots"], right["shots"]):
            self.assertEqual((shot_a["start_frame"], shot_a["end_frame"]),
                             (shot_b["start_frame"], shot_b["end_frame"]))
            if shot_a["id"] != "S01":
                source = original[shot_a["word_indices"][0]]
                self.assertEqual(shot_a["start_frame"], half_up(Fraction(str(source["start"])) * 24))
        for word, source in zip(left["words"], original):
            self.assertEqual((word["text"], word["start"], word["end"]),
                             (source["text"], source["start"], source["end"]))
            self.assertEqual(word["renderable_interval"], word["end_frame"] > word["start_frame"])
        self.assertEqual(left["shots"][-1]["end_frame"], 1444)

    def test_actual_plane_projection_meets_depth_ratios_in_every_tableau(self):
        for name, case in self.brands.items():
            scene = case["scene"]
            self.assertEqual(scene["motion_blur"], {"subframes": 3, "shutter": .5})
            components = {row["component"] for row in case["records"]}
            self.assertTrue({"title_sting", "chapter_card", "end_card"}.issubset(components))
            self.assertGreaterEqual(len(components - {"type", "title_sting", "chapter_card", "end_card"}), 4)
            for shot in scene["shots"]:
                with self.subTest(brand=name, shot=shot["id"]):
                    layers = {item["id"]: item for item in shot["layers"]}
                    self.assertEqual({item["role"] for item in layers.values()},
                                     {"background", "midground", "foreground", "atmosphere"})
                    camera = {"focal_length": shot["camera"]["focal_length"], "x": 0, "y": 0, "z": 0, "zoom": 1}
                    shifts = {}
                    for key in ("context", "hero", "information"):
                        a = project(layers[key], camera, shot["start_frame"], 1920, 1080)
                        b = project(layers[key], {**camera, "x": 12}, shot["start_frame"], 1920, 1080)
                        shifts[key] = abs(b["x"] - a["x"])
                    self.assertGreater(shifts["hero"], 0)
                    self.assertTrue(.3 <= shifts["context"] / shifts["hero"] <= .6)
                    self.assertTrue(1.6 <= shifts["information"] / shifts["hero"] <= 2.5)

    def test_original_art_bytes_are_bound_to_the_actual_profile(self):
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                entries = case["assets"]["assets"]
                self.assertEqual(len(entries), 100)
                self.assertEqual(len({entry["path"] for entry in entries}), 100)
                for entry in entries:
                    path = (case["root"] / entry["path"]).resolve()
                    self.assertTrue(path.is_relative_to(case["root"]))
                    self.assertEqual(entry["source"], "original_procedural")
                    self.assertEqual(entry["profile_sha256"], case["profile"]["_runtime"]["sha256"])
                    self.assertEqual(entry["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
                with Image.open(case["root"] / entries[0]["path"]) as image:
                    self.assertEqual(image.size, (900, 620))

    @staticmethod
    def painted_bounds(renderer, shot, layer, frame):
        """Measure the actual opaque artwork, excluding its cast shadow."""
        source = renderer.source(layer, frame)
        alpha = np.asarray(source)[..., 3]
        rows, columns = np.nonzero(alpha >= 250)
        if not len(rows):
            raise AssertionError("The reviewed subject must contain opaque material")
        left, top = int(columns.min()), int(rows.min())
        right, bottom = int(columns.max()) + 1, int(rows.max()) + 1
        transform = project(layer, shot["camera"], frame, 1920, 1080)
        corners = plane_points([[left, top], [right, top], [right, bottom],
                                [left, bottom]], transform, source.size)
        return (*corners.min(axis=0), *corners.max(axis=0))

    def test_component_material_edges_clear_the_persistent_disclosure(self):
        """Catch the observed paper/disclosure tangencies in actual sources."""
        for brand, case in self.brands.items():
            renderer = Renderer(case["scene"], case["root"])
            for shot in renderer.scene["shots"]:
                layers = {layer["id"]: layer for layer in shot["layers"]}
                if layers["information"]["kind"] != "component":
                    continue
                frame = (shot["start_frame"] + shot["end_frame"]) / 2
                card = self.painted_bounds(renderer, shot, layers["information"], frame)
                disclosure = self.painted_bounds(renderer, shot, layers["disclosure-backing"], frame)
                if card[0] < disclosure[2] and disclosure[0] < card[2]:
                    with self.subTest(brand=brand, shot=shot["id"]):
                        self.assertGreaterEqual(card[1] - disclosure[3], 12,
                                                "Paper and disclosure need visible separation")

    def test_reviewed_complete_subjects_keep_native_delivery_margins(self):
        """Focal wheels, book edges and paper figures must not be cropped.

        Oversized establishing scenery and intentionally occluded background
        props are outside this specific regression. These subjects were the
        actual clipped geometry found by the held-frame inspection.
        """
        selected = ((7, "hero"), (26, "hero"), (34, "hero"),
                    (35, "hero"), (46, "hero"), (48, "context"))
        for brand, case in self.brands.items():
            renderer = Renderer(case["scene"], case["root"])
            for index, identifier in selected:
                shot = renderer.scene["shots"][index]
                layer = next(row for row in shot["layers"] if row["id"] == identifier)
                frame = (case["records"][index]["action_end_frame"] + shot["end_frame"] - 1) / 2
                left, top, right, bottom = self.painted_bounds(renderer, shot, layer, frame)
                with self.subTest(brand=brand, shot=shot["id"], subject=identifier):
                    self.assertGreaterEqual(left, 16)
                    self.assertGreaterEqual(top, 16)
                    self.assertLessEqual(right, 1904)
                    self.assertLessEqual(bottom, 1064)

    def test_held_notice_and_ledger_stay_clear_of_reading_cards(self):
        """Detect the actual notice/card and ledger/card collisions in C1.

        Bounds come from the opaque artwork and the real camera projection,
        not authored layer rectangles or a repeated list of accepted poses.
        Check the held gap and quarter-frame entry/held/end margins for both
        brand profiles. A held-only margin check missed the first repair's
        clipped ledger entry.
        """
        for brand, case in self.brands.items():
            renderer = Renderer(case["scene"], case["root"])
            for index in (42, 46, 47):
                shot = renderer.scene["shots"][index]
                layers = {layer["id"]: layer for layer in shot["layers"]}
                held_start = case["records"][index]["action_end_frame"]
                for frame in np.arange(shot["start_frame"], shot["end_frame"], .25):
                    subject = self.painted_bounds(renderer, shot, layers["hero"], frame)
                    card = self.painted_bounds(renderer, shot, layers["information"], frame)
                    horizontal_gap = max(card[0] - subject[2], subject[0] - card[2])
                    vertical_gap = max(card[1] - subject[3], subject[1] - card[3])
                    with self.subTest(brand=brand, shot=shot["id"], frame=frame):
                        if frame >= held_start:
                            self.assertGreaterEqual(max(horizontal_gap, vertical_gap), 24,
                                                    "Focal prop and reading card need a visible background gap")
                        left, top, right, bottom = subject
                        self.assertGreaterEqual(left, 16)
                        self.assertGreaterEqual(top, 16)
                        self.assertLessEqual(right, 1904)
                        self.assertLessEqual(bottom, 1064)

    def test_full_plan_gates_carry_real_copy_and_all_prior_comparisons(self):
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                self.assertEqual({key: value["status"] for key, value in case["reports"].items()},
                                 {"timing": "valid", "shot_design": "valid", "choreography": "valid"})
                ledger = case["ledger"]
                self.assertEqual(sum(len(shot["audit"]["comparisons"]) for shot in ledger["shots"]), 1225)
                for hold in ledger["read_holds"]:
                    self.assertGreaterEqual(hold["end_frame"] - hold["start_frame"],
                                            plan_module.reading_frames(hold["text"]))
                self.assertEqual(case["reports"]["choreography"]["scope"], "declared_choreography_structure")
                self.assertIn("not an inspected", case["reports"]["choreography"]["limit"])
                self.assertTrue(all(shot["direction_status"] == "authored_plan_pending_final_visual_review"
                                    for shot in case["directed"]["shots"]))
                shots = case["scene"]["shots"]
                chart_a = next(layer for layer in shots[21]["layers"] if layer["id"] == "information")
                chart_b = next(layer for layer in shots[22]["layers"] if layer["id"] == "information")
                self.assertEqual(chart_a, chart_b)
                self.assertEqual(shots[21]["camera"], shots[22]["camera"])
                disclosure = next(layer for layer in shots[0]["layers"] if layer["id"] == "disclosure")
                self.assertTrue(all(next(layer for layer in shot["layers"] if layer["id"] == "disclosure") == disclosure
                                    and shot["camera"] == shots[0]["camera"] for shot in shots))
                cue_count = 0
                for shot in case["choreography"]["shots"]:
                    for cue in shot["word_cues"]:
                        cue_count += 1
                        self.assertEqual(cue["timing_basis"], "synthetic_timing")
                        self.assertEqual(shot["start_frame"] + cue["start_frame"], cue["source_start_frame"])
                        self.assertEqual(shot["start_frame"] + cue["end_frame"], cue["source_end_frame"])
                self.assertGreater(cue_count, 0)

    def test_measured_component_copy_is_the_copy_actually_rendered(self):
        for name, case in self.brands.items():
            renderer = Renderer(case["scene"], case["root"])
            for index in (20, 21):  # a counter and a labelled chart, not headline aliases
                with self.subTest(brand=name, shot=index + 1):
                    shot = renderer.scene["shots"][index]
                    content = next(layer for layer in shot["layers"] if layer["id"] == "information")
                    renderer.source(content, shot["end_frame"] - 1)
                    key = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
                    metadata = renderer.source_metadata[key]["metadata"]
                    actual = " ".join(region["text"] for region in metadata["text_regions"])
                    self.assertEqual(actual, case["records"][index]["visible_copy"])
                    self.assertNotEqual(actual, case["records"][index]["headline"])

    def test_all_route_propositions_are_printed_and_get_real_reading_holds(self):
        for name, case in self.brands.items():
            renderer = Renderer(case["scene"], case["root"])
            for index in (8, 29, 37, 41):
                with self.subTest(brand=name, shot=index + 1):
                    shot = renderer.scene["shots"][index]
                    content = next(layer for layer in shot["layers"] if layer["id"] == "information")
                    renderer.source(content, case["records"][index]["copy_start_frame"])
                    key = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
                    printed = [row["text"] for row in renderer.source_metadata[key]["metadata"]["text_regions"]]
                    self.assertEqual(printed, [case["records"][index]["headline"]])
                    hold = next(row for row in case["ledger"]["read_holds"] if row["id"] == shot["id"] + ":information")
                    self.assertEqual(hold["text"], " ".join(printed))
                    self.assertGreaterEqual(hold["end_frame"] - hold["start_frame"], plan_module.reading_frames(hold["text"]))

    def test_dissolve_copy_switches_whole_at_the_authored_cut(self):
        case = self.brands["northvale"]
        renderer = Renderer(case["scene"], case["root"])
        self.assertTrue(all(row["type"] == "dissolve" for row in renderer.scene["transitions"]))
        for index, boundary in enumerate(renderer.scene["transitions"]):
            if index == 21:  # exactly identical chart in the shared reading group
                continue
            before = renderer.scene["shots"][index]
            for layer in before["layers"]:
                if layer["id"] not in {"information", "information-backing"}:
                    continue
                with self.subTest(boundary=index + 1, layer=layer["id"]):
                    for sample in renderer.sample_times(boundary["cut_frame"] - 1):
                        self.assertEqual(project(layer, before["camera"], sample, 1920, 1080)["opacity"], 1)
                    for frame in range(boundary["cut_frame"], boundary["end_frame"]):
                        for sample in renderer.sample_times(frame):
                            self.assertEqual(project(layer, before["camera"], sample, 1920, 1080)["opacity"], 0)
        # Carried chart and disclosure remain fully visible through their handoff.
        for index, identifier in ((21, "information"), (11, "disclosure")):
            boundary = renderer.scene["transitions"][index]
            for shot in renderer.scene["shots"][index:index + 2]:
                layer = next(row for row in shot["layers"] if row["id"] == identifier)
                for frame in range(boundary["start_frame"], boundary["end_frame"]):
                    for sample in renderer.sample_times(frame):
                        self.assertEqual(project(layer, shot["camera"], sample, 1920, 1080)["opacity"], 1)

    def test_native_dissolve_contains_no_outgoing_glyphs_with_negative_control(self):
        from PIL import ImageFilter
        from compositor.renderer import warp_plane
        case = self.brands["northvale"]
        boundary = case["scene"]["transitions"][11]
        frame = boundary["cut_frame"]
        renderer = Renderer(case["scene"], case["root"])
        actual = np.asarray(renderer.render(frame))
        absent = Renderer(deepcopy(case["scene"]), case["root"])
        next(layer for layer in absent.scene["shots"][11]["layers"]
             if layer["id"] == "information")["_test_suppress_semantics"] = True
        original_source = absent.source
        def suppress_semantics(layer, time):
            # Preserve the outgoing material/geometry that the shared surface
            # still uses, while removing only that group's semantic pixels.
            if not layer.get("_test_suppress_semantics") or layer.get("kind") not in {"text", "component"}:
                return original_source(layer, time)
            if layer.get("kind") == "component" and layer.get("paper", True):
                return original_source({**layer, "kind": "texture", "animated": False,
                                        "_component_surface": layer}, time)
            return Image.new("RGBa", tuple(layer["size"]))
        with mock.patch.object(absent, "source", side_effect=suppress_semantics):
            np.testing.assert_array_equal(actual, np.asarray(absent.render(frame)))
            held = np.asarray(renderer.render(frame-1))
            missing = np.asarray(absent.render(frame-1))
            self.assertGreater(np.count_nonzero(np.any(held != missing, axis=2)), 1000)
        for delivered, owner in ((frame-1, 11), (frame, 12)):
            sample = renderer.sample_times(delivered)[1]
            shot = renderer.scene["shots"][owner]
            layer = next(row for row in shot["layers"] if row["id"] == "information")
            reference = renderer.shot(shot, sample, only_layers=["information", "information-backing"], transparent=True)
            content = {**layer, "paper": False} if layer.get("kind") == "component" else layer
            semantic = renderer.source(content, sample)
            authored = renderer.source(layer, sample)
            # A post-warp alpha of one can be a bicubic edge overshoot.
            # Use the fixed two-source-pixel support neighbourhood instead.
            coverage = ((np.asarray(semantic)[..., 3] == 255)
                        & (np.asarray(authored)[..., 3] == 255))
            core = Image.fromarray(np.uint8(coverage)*255).filter(ImageFilter.MinFilter(5))
            mask = warp_plane(Image.merge("RGBa", (core, core, core, core)),
                project(content, shot["camera"], sample, 1920, 1080), renderer.size, renderer.scale)
            self.assertIsNotNone(mask)
            plane, x, y = mask
            solid = np.zeros(reference.shape[:2], dtype=bool)
            solid[y:y+plane.shape[0], x:x+plane.shape[1]] = plane[..., 3] >= 1-1e-6
            solid &= reference[..., 3] >= 1-1e-6
            self.assertGreater(np.count_nonzero(solid), 100)
            observed = np.rint(renderer.instantaneous(sample)[solid]*255).astype(np.int16)
            expected = np.rint(reference[solid]*255).astype(np.int16)
            self.assertLessEqual(int(np.abs(observed-expected).max()), 1)
        broken = deepcopy(case["scene"])
        broken["transitions"][11]["protected_layers"] = [name for name in broken["transitions"][11]["protected_layers"]
                                                          if name not in {"information", "information-backing"}]
        for layer in broken["shots"][11]["layers"]:
            if layer["id"] in {"information", "information-backing"}:
                layer.pop("keyframes")
        overlapping = np.asarray(Renderer(broken, case["root"]).render(frame))
        self.assertGreater(np.count_nonzero(np.any(actual != overlapping, axis=2)), 1000)

    def test_native_map_label_changes_pixels_for_both_brands(self):
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                frame = case["records"][29]["copy_start_frame"]
                actual = np.asarray(Renderer(case["scene"], case["root"]).render(frame))
                broken = deepcopy(case["scene"])
                content = next(layer for layer in broken["shots"][29]["layers"] if layer["id"] == "information")
                content["title"] = ""
                missing = np.asarray(Renderer(broken, case["root"]).render(frame))
                self.assertGreater(np.count_nonzero(np.any(actual != missing, axis=2)), 1000)

    def test_copy_handoff_does_not_silently_replace_an_authored_curve(self):
        scene = deepcopy(self.brands["northvale"]["scene"])
        with self.assertRaisesRegex(ValueError, "explicitly reconciled information motion curve"):
            art.separate_transition_copy(scene)

    def test_native_wipe_seam_has_no_outgoing_card_or_glyphs(self):
        from PIL import ImageFilter
        from compositor.renderer import warp_plane
        case = self.brands["voltcrate"]
        boundary = case["scene"]["transitions"][11]
        self.assertEqual(boundary["type"], "wipe")
        frame = boundary["cut_frame"]
        renderer = Renderer(case["scene"], case["root"])
        actual = np.asarray(renderer.render(frame))
        absent = Renderer(deepcopy(case["scene"]), case["root"])
        next(layer for layer in absent.scene["shots"][11]["layers"]
             if layer["id"] == "information")["_test_suppress_semantics"] = True
        original_source = absent.source
        def suppress_semantics(layer, time):
            # A blank material can continue moving after copy ownership.
            # Retain that exact material and suppress only inactive content.
            if not layer.get("_test_suppress_semantics") or layer.get("kind") not in {"text", "component"}:
                return original_source(layer, time)
            if layer.get("kind") == "component" and layer.get("paper", True):
                return original_source({**layer, "kind": "texture", "animated": False,
                                        "_component_surface": layer}, time)
            return Image.new("RGBa", tuple(layer["size"]))
        before_frame = frame-1
        with mock.patch.object(absent, "source", side_effect=suppress_semantics):
            np.testing.assert_array_equal(actual, np.asarray(absent.render(frame)))
            held = np.asarray(renderer.render(before_frame))
            missing = np.asarray(absent.render(before_frame))
            self.assertGreater(np.count_nonzero(np.any(held != missing, axis=2)), 1000)
        for delivered, owner in ((before_frame, 11), (frame, 12)):
            sample = renderer.sample_times(delivered)[1]
            shot = renderer.scene["shots"][owner]
            layer = next(row for row in shot["layers"] if row["id"] == "information")
            reference = renderer.shot(shot, sample, only_layers=["information", "information-backing"], transparent=True)
            content = {**layer, "paper": False} if layer.get("kind") == "component" else layer
            semantic = renderer.source(content, sample)
            authored = renderer.source(layer, sample)
            # Keep the reference as the complete original authored source;
            # exclude the two-pixel bicubic support fringe before projection.
            coverage = ((np.asarray(semantic)[..., 3] == 255)
                        & (np.asarray(authored)[..., 3] == 255))
            core = Image.fromarray(np.uint8(coverage)*255).filter(ImageFilter.MinFilter(5))
            mask = warp_plane(Image.merge("RGBa", (core, core, core, core)),
                project(content, shot["camera"], sample, 1920, 1080), renderer.size, renderer.scale)
            self.assertIsNotNone(mask)
            plane, x, y = mask
            solid = np.zeros(reference.shape[:2], dtype=bool)
            solid[y:y+plane.shape[0], x:x+plane.shape[1]] = plane[..., 3] >= 1-1e-6
            solid &= reference[..., 3] >= 1-1e-6
            self.assertGreater(np.count_nonzero(solid), 100)
            observed = np.rint(renderer.instantaneous(sample)[solid]*255).astype(np.int16)
            expected = np.rint(reference[solid]*255).astype(np.int16)
            self.assertLessEqual(int(np.abs(observed-expected).max()), 1)
        broken = deepcopy(case["scene"])
        broken["transitions"][11]["protected_layers"] = [name for name in broken["transitions"][11]["protected_layers"]
                                                          if name not in {"information", "information-backing"}]
        for layer in broken["shots"][11]["layers"]:
            if layer["id"] in {"information", "information-backing"}:
                layer.pop("keyframes")
        # The profile's eased wipe has already passed this card at the
        # cut. Probe the preceding complete-copy hold, where removing its
        # protection must actually erase/slice the outgoing proposition.
        overlapping = np.asarray(Renderer(broken, case["root"]).render(before_frame))
        self.assertGreater(np.count_nonzero(np.any(held != overlapping, axis=2)), 1000)

    def test_native_finished_frames_resolve_distinct_real_brand_assets(self):
        pixels = []
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                renderer = Renderer(case["scene"], case["root"])
                frame = case["plan"]["shots"][21]["end_frame"] - 4
                image = renderer.render(frame)
                self.assertEqual((image.mode, image.size), ("RGB", (1920, 1080)))
                self.assertEqual(len(renderer.frame_evidence["sample_times"]), 3)
                self.assertEqual(renderer.profile["_runtime"]["sha256"], case["profile"]["_runtime"]["sha256"])
                self.assertEqual(renderer.scene["finishing"]["grade"], case["profile"]["grade"]["parameters"])
                content = next(layer for layer in renderer.scene["shots"][21]["layers"] if layer["id"] == "information")
                self.assertEqual(Path(content["font"]).resolve(), Path(case["profile"]["_runtime"]["fonts"]["numerals"]).resolve())
                pixels.append(np.asarray(image.resize((240, 135)), dtype=np.int16))
        self.assertGreater(float(np.mean(np.abs(pixels[0] - pixels[1]))), 7)

    def test_sound_cues_bind_real_reveals_settlements_and_word_intervals(self):
        for name, case in self.brands.items():
            with self.subTest(brand=name):
                plan = {**case["plan"], "scene": case["scene"], "art_direction": case["records"]}
                document, coverage = audio_module.make_events(plan, case["profile"])
                self.assertTrue(coverage["actual_scene_supplied"])
                self.assertEqual((coverage["camera_count"], coverage["hero_count"],
                                  coverage["graphic_count"], coverage["transition_count"]),
                                 (28, 50, 49, 49))
                self.assertEqual(coverage["held_camera_count"], 22)
                self.assertEqual(coverage["unverified_camera_count"], 0)
                held = {f"S{index:02d}" for index in [6, *range(12, 19),
                                                     *range(25, 35), *range(47, 51)]}
                self.assertEqual({row["shot"] for row in coverage["camera_states"]
                                  if row["status"] == "held"}, held)
                events = {item["id"]: item for item in document["events"]}
                self.assertEqual(len(events), len(document["events"]))
                self.assertEqual([item["shot"] for item in coverage["carried_components"]], ["S23"])
                self.assertNotIn("graphic-S23", events)
                expected_word_frames = []
                for shot, record in zip(case["scene"]["shots"], case["records"]):
                    sid = shot["id"]
                    content = next(layer for layer in shot["layers"] if layer["id"] == "information")
                    if sid in held:
                        self.assertNotIn("camera-" + sid, events)
                    else:
                        self.assertEqual(events["camera-" + sid]["cue_frame"], shot["start_frame"])
                    self.assertEqual(events["hero-" + sid]["cue_frame"], record["action_end_frame"])
                    if sid != "S23":
                        self.assertEqual(events["graphic-" + sid]["cue_frame"],
                                         content["end_frame"] - 1 if "end_frame" in content else shot["start_frame"])
                    expected_word_frames.extend(word["start_frame"] for word in content.get("words", []))
                actual_word_frames = [events[key]["cue_frame"] for key in coverage["event_ids"]["word_type"]]
                self.assertEqual(actual_word_frames, expected_word_frames)
                self.assertGreater(len(actual_word_frames), 0)
                for transition in case["scene"]["transitions"]:
                    key = "transition-" + transition["from"] + "-" + transition["to"]
                    self.assertEqual(events[key]["cue_frame"], transition["cut_frame"])
                    self.assertEqual(events[key]["visual_type"], "transition." + transition["type"])

    def test_camera_activity_detects_an_interior_return_and_preserves_silent_holds(self):
        for brand, case in self.brands.items():
            with self.subTest(brand=brand):
                shot = {"id": "camera-control", "start_frame": 0, "end_frame": 24,
                        "camera": {"keyframes": [{"frame": 0, "x": 0},
                                                  {"frame": 12, "x": 20},
                                                  {"frame": 23, "x": 0}]}}
                moving = audio_module.camera_activity(shot, case["profile"])
                self.assertEqual(moving["status"], "moving")
                self.assertEqual(moving["moving_properties"], ["x"])
                self.assertEqual(moving["cue_frame"], 0)
                # An interior subframe excursion must not disappear merely
                # because both surrounding half-frame samples are equal.
                shot["camera"]["keyframes"] = [{"frame": 0, "x": 0},
                                                {"frame": .125, "x": 20},
                                                {"frame": .25, "x": 0}]
                self.assertEqual(audio_module.camera_activity(shot, case["profile"])["status"], "moving")
                for row in shot["camera"]["keyframes"]:
                    row["x"] = 0
                held = audio_module.camera_activity(shot, case["profile"])
                self.assertEqual(held["status"], "held")
                self.assertIsNone(held["cue_frame"])
                document, coverage = audio_module.make_events(case["plan"], case["profile"])
                self.assertEqual(coverage["camera_count"], 0)
                self.assertEqual(coverage["unverified_camera_count"], 50)
                self.assertFalse(any(row["id"].startswith("camera-") for row in document["events"]))

    def test_changed_word_timestamps_or_copy_cannot_reuse_the_authored_plan(self):
        for field, replacement in (("start", .01), ("text", "invented")):
            with self.subTest(field=field):
                changed = deepcopy(self.audio)
                changed["timing"]["words"][0][field] = replacement
                with self.assertRaises(ValueError):
                    plan_module.build_demo_plan(changed, bpm=100)

    def test_same_duration_voice_substitution_is_rejected(self):
        changed = deepcopy(self.audio)
        target = self.root / "same-duration-substitution.wav"
        payload = bytearray(Path(self.audio["voice_path"]).read_bytes())
        payload[-3] ^= 1  # alter PCM, preserve the RIFF header and exact sample count
        target.write_bytes(payload)
        changed["voice_path"] = str(target)
        with self.assertRaisesRegex(ValueError, "exact measured voice bytes"):
            plan_module.build_demo_plan(changed, bpm=140)

    def test_changed_committed_timing_and_shortened_copy_fail_their_gates(self):
        bad_bundle = self.root / "changed-bundle"
        destination = bad_bundle / "assets/voice/timing.json"
        destination.parent.mkdir(parents=True)
        data = json.loads((DEMO / "assets/voice/timing.json").read_text())
        data["words"][0]["text"] = "Altered"
        destination.write_text(json.dumps(data))
        with mock.patch.object(audio_module, "DEMO", bad_bundle):
            with self.assertRaisesRegex(ValueError, "timing changed"):
                audio_module.load_voice_bundle()
        choreography = deepcopy(self.brands["northvale"]["choreography"])
        copy = next(item for item in choreography["shots"][0]["copy"] if item["id"] == "information")
        copy["end_frame"] = copy["start_frame"] + 1
        report = validate_choreography(choreography, expected_shots=50)
        self.assertEqual(report["status"], "invalid")
        self.assertTrue(report["errors"])


if __name__ == "__main__":
    unittest.main()
