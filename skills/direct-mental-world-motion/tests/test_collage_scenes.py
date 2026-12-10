"""Mechanical native-plane checks. No creative verdict or audio claim."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT/"skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import build_profile
from compositor.collage_scenes import RECIPES, plane_inventory
from compositor.renderer import Renderer, fingerprint, scene_assets, project, premultiply, unpremultiply
from compositor.collage_transitions import resolved_execution
from export_native_plate import export_plate, render_plate_frame
from look_profile import load_profile, read_json
from test_image_sequence import sequence_fixture

W, H = 320, 180


def save(path, value):
    path.write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8")


def make_assets(root):
    root.mkdir(exist_ok=True, parents=True)
    for i in range(8):
        im = Image.new("RGBA", (W, H), (35+i*25, 48+i*15, 117-i*10, 255))
        draw = ImageDraw.Draw(im)
        draw.line((34+i*4, 10, 198, 172), fill=(245, 249, 213, 255), width=7)
        draw.rectangle((25+i*8, 26, 205+i*6, 70), outline=(172, 210, 184, 255), width=4)
        im.save(root/f"image-{i}.png")
    for name, box, colour in [("subject", (145, 26, 175, 164), "#de8636"),
                              ("near", (45, 28, 242, 179), "#244665"),
                              ("middle", (38, 60, 86, 172), "#69bbab")]:
        im = Image.new("RGBA", (W, H))
        ImageDraw.Draw(im).ellipse(box, fill=colour)
        im.save(root/(name+".png"))
    for i in range(5):
        im = Image.new("RGBA", (W, H))
        ImageDraw.Draw(im).polygon([(40+i*18, 18+i*12), (259-i*19, 37+i*10),
                                    (279-i*20, 128-i*6), (45+i*15, 157-i*11)],
                                   fill=(244-i*5, 232-i*8, 185-i*5, 255))
        im.save(root/f"fold-{i}.png")
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    d.rectangle((100, 95, 238, 178), fill="#243756")
    im.save(root/"back.png")
    d.rectangle((114, 105, 222, 124), fill=(0, 0, 0, 0))
    im.save(root/"front.png")


def entry(name, **overrides):
    images = [f"image-{i}.png" for i in range(8)]
    params = {
        "four_plane_diorama": dict(background=images[0], midground="middle.png",
                                   hero="subject.png", occluder="near.png"),
        "text_behind_subject": dict(subject="subject.png", text="SOURCE", font_size=54),
        "wrapped_text_ribbon": dict(subject="subject.png", text="SEEN HERE", font_size=12),
        "page_book_flip": dict(pages=images[:3], cover=images[-1]),
        "evidence_pinboard": dict(clippings=images[:3]),
        "museum_polaroid_reveal": dict(picture=images[0], caption="Early record", font_size=12,
                                        words=[dict(text="Early", start_frame=20, end_frame=26),
                                               dict(text="record", start_frame=26, end_frame=34)]),
        "crumple_toss": dict(states=[f"fold-{i}.png" for i in range(5)], front="front.png",
                             back="back.png", opening_box=[122, 108, 92, 12], landing_box=[133, 145, 70, 25]),
        "anchor_locked_montage": dict(backgrounds=images[:6], hero="subject.png", cadence="fixed_six_frames")
    }[name]
    return {"kind": "collage_scene", "id": "story", "recipe": name, "parameters": {**params, **overrides}}


def scene(recipe, *, profile="look_profile.json", total=60):
    # These analytical group tests isolate the recipe, not film semantics.
    empty = [{"kind": "shape", "id": "empty-"+role, "role": role, "size": [1, 1], "opacity": 0}
             for role in ("background", "midground", "foreground", "atmosphere")]
    out = {"schema": "mental-world-compositor/1", "width": W, "height": H,
           "fps": 30, "total_frames": total, "seed": 27, "motion_blur": {"subframes": 3, "shutter": .5},
           "shots": [{"id": "S1", "start_frame": 0, "end_frame": total, "layers": [recipe, *empty]}],
           "transitions": []}
    if profile is not None:
        out["look_profile"] = profile
    return out


def group(recipe, start=0, end=4):
    return {"schema": "documentary-native-plate/1", "kind": "group", "seed": 27,
            "look_profile": "look_profile.json", "fps": 30, "start_frame": start, "end_frame": end,
            "spec": {"size": [W, H], "layers": [recipe], "total_frames": 60}}


def by_name(renderer, name):
    return next(layer for layer in renderer.scene["shots"][0]["layers"] if layer["id"] == "story::"+name)


def make_profiles(root):
    profiles = {}
    for name, preset in (("northvale", "parchment_scrapbook"), ("voltcrate", "archival_crt")):
        kit = ROOT/"examples/documentary-demo/brands"/name/"brand_kit.json"
        path = root/name/"look_profile.json"
        build_profile(kit, output=path, project_bpm=read_json(kit)["sound"]["bpm"], collage_typography=True,
                      look_preset=preset, cadence="posterize_10")
        make_assets(path.parent)
        profiles[name] = load_profile(path)
    return profiles


class CollageSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.profiles = make_profiles(cls.root)
        cls.local = cls.root/"northvale"

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def renderer(self, name, **fields):
        return Renderer(scene(entry(name, **fields)), self.local)

    def test_all_eight_compile_real_planes_render_and_preserve_authoring(self):
        self.assertEqual(len(RECIPES), 8)
        for name in RECIPES:
            with self.subTest(recipe=name):
                raw = scene(entry(name)); original = deepcopy(raw)
                r = Renderer(raw, self.local)
                self.assertEqual(raw, original)
                rows = plane_inventory(r, "S1", 12)
                self.assertGreaterEqual(len(rows), 2)
                self.assertTrue(all(row["layer_id"].startswith("story::") for row in rows))
                self.assertFalse(any(item["kind"] == "collage_scene" for item in r.scene["shots"][0]["layers"]))
                result = r.render(12)
                self.assertEqual(result.size, (W, H))
                self.assertGreater(np.std(np.asarray(result)), 3)
                self.assertEqual(len(r.frame_evidence["sample_times"]), 3)
                for event in r.motion_events:
                    self.assertEqual(event["profile_sound"], r.profile["sound"])

    def test_text_is_behind_actual_cutout_not_a_title_on_top(self):
        r = self.renderer("text_behind_subject", background="image-0.png")
        shot = r.scene["shots"][0]
        actual = r.shot(shot, 4, transparent=True)
        title = r.shot(shot, 4, only_layer="story::title")
        person = r.shot(shot, 4, only_layer="story::subject")
        overlap = (title[..., 3] > .9) & (person[..., 3] == 1)
        self.assertGreater(overlap.sum(), 12)
        np.testing.assert_array_equal(actual[overlap], person[overlap])
        exposed = (title[..., 3] > .95) & (person[..., 3] == 0)
        self.assertGreater(exposed.sum(), 160)
        self.assertEqual(by_name(r, "title")["font_role"], "condensed_impact_caps")

    def test_ribbon_has_two_real_occlusion_sides_and_moving_masked_ink(self):
        r = self.renderer("wrapped_text_ribbon")
        shot = r.scene["shots"][0]
        layers = [layer["id"] for layer in shot["layers"] if "_recipe" in layer]
        self.assertEqual(layers, ["story::back", "story::subject", "story::front", "story::lettering"])
        face = r.shot(shot, 20, only_layer="story::front")
        behind = r.shot(shot, 20, only_layer="story::back")
        subject = r.shot(shot, 20, only_layer="story::subject")
        composed = r.shot(shot, 20, transparent=True, exclude_layer="story::lettering")
        for plane, expected in ((face, face), (behind, subject)):
            mask = (subject[..., 3] == 1) & (plane[..., 3] == 1)
            self.assertGreater(mask.sum(), 30)
            np.testing.assert_array_equal(composed[mask], expected[mask])
        a = r.shot(shot, 0, only_layer="story::lettering")
        b = r.shot(shot, 30, only_layer="story::lettering")
        self.assertGreater(np.count_nonzero(a != b), 40)
        self.assertFalse(np.any((b[..., 3] > .5) & (face[..., 3] == 0)))

    def test_diorama_four_depths_lens_crossing_and_distinct_source_actions(self):
        r = self.renderer("four_plane_diorama")
        layers = [by_name(r, name) for name in ("background", "midground", "hero", "occluder")]
        poses = [project(layer, {}, 0, W, H) for layer in layers]
        np.testing.assert_allclose([pose["depth_factor"] for pose in poses], [.45, 1, 1.8, 2.3])
        self.assertEqual([layer["_recipe"]["depth"]["source_action_weight"] for layer in layers], [1, 1.35, 1.8, 3.5])
        self.assertLess(poses[-1]["x"], 0)
        self.assertGreater(project(layers[-1], {}, 39, W, H)["x"], W)
        self.assertAlmostEqual(poses[-1]["focus_blur"], 18*H/720)
        r.render(12)
        self.assertGreater(r.frame_evidence["registered_exposure_guard"]["requested_motion_bound_px"], 0)

    def test_book_hinge_moves_true_projected_corners_and_fold_shading(self):
        r = self.renderer("page_book_flip")
        first = by_name(r, "page-0")
        a, b = [next(row for row in plane_inventory(r, "S1", stamp) if row["layer_id"] == first["id"])
                for stamp in (0, 3.5)]
        self.assertEqual(a["pose"]["pivot"], [0, .5])
        self.assertLess(b["pose"]["rotation_y"], -100)
        np.testing.assert_allclose(np.array(a["projected_corners"])[[0, 3]],
                                   np.array(b["projected_corners"])[[0, 3]])
        self.assertLess(b["projected_corners"][1][0], W/2)
        self.assertNotEqual(r.source(first, 0).tobytes(), r.source(first, 1.5).tobytes())
        self.assertEqual(len([e for e in r.motion_events if e["family"] == "page_flip"]), 4)
        self.assertEqual(r.motion_events[-1]["family"], "impact")
        self.assertGreater(np.max(np.abs(r.shot(r.scene["shots"][0], 2)-r.shot(r.scene["shots"][0], 3))), .1)

    def test_pinboard_draws_each_string_then_reverse_focus_is_measured(self):
        r = self.renderer("evidence_pinboard")
        first = by_name(r, "string-0")
        count = lambda stamp: np.count_nonzero(np.asarray(r.source(first, stamp))[..., 3])
        self.assertEqual(count(0), 0)
        self.assertGreater(count(25), count(6))
        self.assertGreater(count(6), 0)
        a, b = by_name(r, "clipping-0"), by_name(r, "clipping-2")
        self.assertLess(project(a, {}, 0, W, H)["focus_blur"], project(b, {}, 0, W, H)["focus_blur"])
        self.assertGreater(project(a, {}, 58, W, H)["focus_blur"], project(b, {}, 58, W, H)["focus_blur"])
        self.assertEqual(len([layer for layer in r.scene["shots"][0]["layers"] if "::pin-" in layer["id"]]), 3)

    def test_museum_zooms_one_real_picture_into_hollow_frame_and_cues_each_word(self):
        r = self.renderer("museum_polaroid_reveal")
        shot = r.scene["shots"][0]
        picture, caption = by_name(r, "picture"), by_name(r, "caption")
        landing = r.shot(shot, 20, only_layer="story::picture")[..., 3]
        frame = r.shot(shot, 20, only_layer="story::frame")[..., 3]
        self.assertEqual(np.min(r.shot(shot, 0, only_layer="story::picture")[..., 3]), 1)
        self.assertEqual(frame[H//2, W//2], 0)
        self.assertGreater(np.sum(frame == 1), 100)
        self.assertFalse(np.any((landing == 1) & (frame == 1)))
        self.assertGreater(project(picture, {}, 0, W, H)["scale"], project(picture, {}, 25, W, H)["scale"])
        counts = [np.count_nonzero(np.asarray(r.source(caption, stamp))[..., 3]) for stamp in (19, 20, 27)]
        self.assertEqual(counts[0], 0)
        self.assertGreater(counts[1], 0)
        self.assertGreater(counts[2], counts[1])

    def test_toss_passes_actual_opening_then_is_fully_behind_lip(self):
        r = self.renderer("crumple_toss"); shot = r.scene["shots"][0]
        last = by_name(r, "state-4")
        action = last["_recipe"]
        for tick in range(13):
            visible = [layer for layer in shot["layers"] if "::state-" in layer["id"]
                       and project(layer, {}, tick, W, H)["opacity"] > 0]
            self.assertEqual(len(visible), 1)
        at = action["entry"]
        centre = project(last, {}, at, W, H)
        self.assertTrue(122 < centre["x"] < 214 and 108 < centre["y"] < 120)
        through = r.shot(shot, at, transparent=True)
        blocked = r.shot(shot, at, transparent=True, exclude_layer=last["id"])
        self.assertGreater(np.abs(through-blocked)[108:120,122:214].sum(), 1)
        done = action["land"]
        np.testing.assert_array_equal(r.shot(shot, done), r.shot(shot, done, exclude_layer=last["id"]))
        with self.assertRaisesRegex(ValueError, "actual transparent opening"):
            self.renderer("crumple_toss", opening_box=[130, 135, 38, 7])

    def test_fixed_and_accelerating_montages_keep_hero_locked_and_real_backgrounds_distinct(self):
        for cadence, ticks in (("fixed_six_frames", [0,6,12,18,24,30]),
                               ("accelerating", [0,11,21,29,37,43])):
            with self.subTest(cadence=cadence):
                r = self.renderer("anchor_locked_montage", cadence=cadence)
                self.assertEqual([event["sync_frame"] for event in r.motion_events], ticks)
                shot = r.scene["shots"][0]
                hero = [r.shot(shot, tick, only_layer="story::hero").tobytes() for tick in ticks]
                self.assertEqual(len(set(hero)), 1)
                backgrounds = [r.shot(shot, tick, exclude_layers=["story::hero","story::reticle"]).tobytes()
                               for tick in ticks]
                self.assertEqual(len(set(backgrounds)), 6)
        with self.assertRaisesRegex(ValueError, "distinct source bytes"):
            self.renderer("anchor_locked_montage", backgrounds=["image-0.png"]*6)

    def test_rig_is_a_real_shared_pose_not_a_second_rasterization(self):
        recipe = entry("wrapped_text_ribbon")
        recipe["rig"] = {"keyframes": [{"frame": 0, "dx": -10, "scale": .9, "rotation": 0},
                                        {"frame": 20, "dx": 15, "scale": 1.1, "rotation": 15}]}
        r = Renderer(scene(recipe), self.local)
        for name in ("back", "front", "lettering"):
            pose = project(by_name(r, name), {}, 20, W, H)
            self.assertAlmostEqual(pose["rotation"], 15)
            self.assertAlmostEqual(pose["scale"], 1.1)
        for key, value in (("opacity", .5), ("rotation_y", 13), ("shear", .2)):
            invalid = deepcopy(recipe); invalid["rig"][key] = value
            with self.assertRaisesRegex(ValueError, "unsupported"):
                fingerprint(scene(invalid), self.local, 1, 3)

    def test_nested_sequence_pair_requires_actual_foreground_and_original_trim(self):
        key = self.profiles["northvale"]["_runtime"]["sha256"]
        first, _ = sequence_fixture(self.local, "fg", profile_sha=key)
        second, value = sequence_fixture(self.local, "bg", track="background", profile_sha=key)
        def sequence(path):
            return {"image_sequence": {"manifest": str(path), "start_frame": 0, "outside": "hold"}}
        raw = scene(entry("text_behind_subject", subject=sequence(first), background=sequence(second)))
        r = Renderer(raw, self.local)
        self.assertEqual(len(r.image_sequences.sequences), 2)
        self.assertEqual(len([p for p in scene_assets(raw, self.local) if p.parent in {first.parent, second.parent}]), 14)
        self.assertNotEqual(r.shot(r.scene["shots"][0], 0).tobytes(), r.shot(r.scene["shots"][0], 4).tobytes())
        value["source"]["asset_id"] = "different-origin"
        save(second, value)
        with self.assertRaisesRegex(ValueError, "same original source"):
            fingerprint(raw, self.local, 1, 3)
        with self.assertRaisesRegex(ValueError, "actual foreground"):
            self.renderer("text_behind_subject", subject=sequence(second))

    def test_normal_sources_and_geometry_are_checked_before_fingerprint(self):
        base = scene(entry("wrapped_text_ribbon"))
        before, info = fingerprint(base, self.local, 1, 3)
        self.assertIn(str(self.local/"subject.png"), info["assets"])
        edited = deepcopy(base)
        edited["shots"][0]["layers"][0]["parameters"]["subject"] = "near.png"
        self.assertNotEqual(before, fingerprint(edited, self.local, 1, 3)[0])
        for source in ["image-0.png", {"path": "subject.png", "unknown": 12}]:
            with self.assertRaises(ValueError):
                fingerprint(scene(entry("text_behind_subject", subject=source)), self.local, 1, 3)
        bad = deepcopy(base); bad["shots"][0]["camera"] = {"z": 1220}
        with self.assertRaisesRegex(ValueError, "camera projection plane"):
            fingerprint(bad, self.local, 1, 3)
        bad = deepcopy(base); bad["shots"][0]["layers"][1]["id"] = "story::front"
        with self.assertRaisesRegex(ValueError, "collide"):
            fingerprint(bad, self.local, 1, 3)

    def test_two_brand_transparent_tier_a_groups_equal_tier_b_exposure_before_master(self):
        signatures = []
        for brand, profile in self.profiles.items():
            with self.subTest(brand=brand):
                local = self.root/brand
                recipe = entry("wrapped_text_ribbon")
                spec = group(recipe)
                save(local/"plate.json", spec)
                r = Renderer(scene(recipe), local)
                with patch("compositor.renderer.finish_frame", side_effect=AssertionError("second finish")):
                    report = export_plate(local/"plate.json", local/"export")
                self.assertEqual(report["group"]["measured_alpha_extrema"], [0, 255])
                self.assertIn("Deferred", report["cadence"]["application"])
                actual = []
                for tick in range(4):
                    row = report["frames"][str(tick)]
                    times = r.sample_times(tick)
                    self.assertEqual(row["source_metadata"]["native_group"]["sample_times"], times)
                    with Image.open(local/"export"/row["file"]) as png:
                        expected = sum(r.shot(r.scene["shots"][0], time, transparent=True) for time in times)/len(times)
                        self.assertEqual(png.tobytes(), unpremultiply(expected).tobytes())
                        self.assertLessEqual(np.abs(premultiply(png)-expected).max()*255, 1.01)
                        actual.append(png.tobytes())
                self.assertNotEqual(actual[0], actual[1])
                self.assertEqual(r.render(0).tobytes(), r.render(1).tobytes())
                self.assertTrue(any("asset_pregrade" in row["metadata"]
                                    for row in report["frames"]["0"]["source_metadata"]["native_group"]["source_metadata"].values()))
                signatures.append(hashlib.sha256(actual[2]).hexdigest())
        self.assertNotEqual(*signatures)

    def test_scene_backed_group_preserves_depth_subset_and_rejects_flattening_across_subject(self):
        recipe = entry("text_behind_subject", background="image-0.png")
        raw = scene(recipe, profile=None)
        spec = group(recipe)
        spec["spec"] = {"scene": raw, "shot_id": "S1", "layer_ids": ["story::title", "story::subject"]}
        profile = self.profiles["northvale"]
        actual = render_plate_frame(spec, profile, 1)
        self.assertEqual(actual.getchannel("A").getextrema(), (0, 255))
        self.assertEqual([plane["id"] for plane in actual.info["native_group"]["planes"]], spec["spec"]["layer_ids"])
        spec["spec"]["layer_ids"] = ["story::background", "story::subject"]
        with self.assertRaisesRegex(ValueError, "intervening visible"):
            render_plate_frame(spec, profile, 1)
        spec["spec"]["layer_ids"] = ["story::title", "story"]
        with self.assertRaisesRegex(ValueError, "expanded planes"):
            render_plate_frame(spec, profile, 1)
        opaque = group(recipe, end=1)
        save(self.local/"opaque-group.json", opaque)
        with self.assertRaisesRegex(ValueError, "transparency"):
            export_plate(self.local/"opaque-group.json", self.local/"opaque-export")
        scene_spec = {**opaque, "kind": "scene", "spec": raw}
        complete = render_plate_frame(scene_spec, profile, 0)
        self.assertEqual(complete.getchannel("A").getextrema(), (255, 255))
        self.assertIn("Already finished", complete.info["native_scene"]["finishing_scope"])

    def test_explicit_namespaced_anchor_uses_existing_transition_resolution(self):
        recipe = entry("text_behind_subject", background="image-0.png")
        raw = scene(recipe, total=60)
        first = deepcopy(raw["shots"][0])
        first["end_frame"] = 30
        last = deepcopy(first); last.update(id="S2", start_frame=30, end_frame=60)
        raw["shots"] = [first, last]
        raw["transitions"] = [{"type": "dissolve", "from": "S1", "to": "S2", "start_frame": 24,
                               "cut_frame": 30, "end_frame": 38,
                               "execution": {"name": "match_position_dissolve", "parameters": {
                                   "outgoing_layer": "story::subject", "incoming_layer": "story::subject",
                                   "outgoing_point": [.5,.5], "incoming_point": [.5,.5]}}}]
        r = Renderer(raw, self.local)
        item = r.scene["transitions"][0]
        resolved = resolved_execution(item)
        record = resolved["execution"]
        from validate_shot_design import collage_contract
        boundary = {"id":"ledger-match", "operation":item["type"], "from":"S1","to":"S2",
                    "start_frame":24, "cut_frame":30, "end_frame":38, **resolved}
        operation, errors, _ = collage_contract(boundary, r.scene["shots"][1], Fraction(30), (W,H))
        self.assertEqual((operation, errors), ("dissolve", []))
        self.assertEqual([row["layer_id"] for row in record["parameters"]["source_layers"]], ["story::subject"]*2)
        self.assertAlmostEqual(record["parameters"]["landmark_error_px"], 0)
        source = next(row["source"] for row in plane_inventory(r, "S1", 30) if row["layer_id"] == "story::subject")
        self.assertEqual(source["sha256"], hashlib.sha256((self.local/"subject.png").read_bytes()).hexdigest())
        raw["transitions"][0]["execution"]["parameters"]["outgoing_layer"] = "story"
        with self.assertRaises(ValueError):
            fingerprint(raw, self.local, 1, 3)

    def test_portable_recipe_relocates_nested_list_masks_and_sequence_members(self):
        from test_documentary_export import export
        from types import SimpleNamespace
        import shutil
        # A separate miniature project avoids depending on test order or
        # reusing another test's export directory as editable source.
        with tempfile.TemporaryDirectory() as temporary:
            project_root = Path(temporary)/"production"
            shutil.copytree(self.local, project_root, ignore=shutil.ignore_patterns("fg", "bg", "*export*"))
            profile = project_root/"look_profile.json"
            manifest, value = sequence_fixture(project_root, "moving", profile_sha=hashlib.sha256(profile.read_bytes()).hexdigest())
            original = scene(entry("text_behind_subject", subject={"image_sequence":{
                "manifest":"moving/sequence.json", "start_frame":0, "outside":"hold"}}))
            original["shots"][0]["layers"].append({**entry("evidence_pinboard", clippings=[
                {"path":"image-0.png", "mask":"middle.png"}, "image-1.png", "image-2.png"]), "id":"files"})
            scene_path = project_root/"scene.json"; save(scene_path, original)
            audio = project_root/"master.wav"; audio.write_bytes(b"portable motion fixture")
            artifacts = {("ledger","scene"):scene_path, ("brand_look","look_profile"):profile, ("sound","master"):audio}
            files = {}
            for source in project_root.rglob("*"):
                if source.is_file():
                    key = source.relative_to(project_root).as_posix()
                    files[key] = {"path":key, "sha256":hashlib.sha256(source.read_bytes()).hexdigest(), "size_bytes":source.stat().st_size}
            project = SimpleNamespace(root=project_root, files=files, artifact=lambda stage,role:artifacts[(stage,role)])
            raw, report = export._portable_scene(project)
            portable = json.loads(raw)
            self.assertEqual(len(report["image_sequence_sources"]), 7)
            clips = portable["shots"][0]["layers"][-1]["parameters"]["clippings"]
            self.assertEqual(clips[0], {"path":"original/image-0.png", "mask":"original/middle.png"})
            self.assertEqual(clips[1], "original/image-1.png")
            bundle = Path(temporary)/"bundle"
            shutil.copytree(project_root, bundle/"original")
            a, b = Renderer(original, project_root), Renderer(portable, bundle)
            self.assertEqual(a.render(3).tobytes(), b.render(3).tobytes())
            files.pop("moving/"+value["frames"][-1]["path"])
            with self.assertRaisesRegex(ValueError, "unverified"):
                export._portable_scene(project)

    def test_real_flash_word_requires_one_visible_ink_cue_at_cut_only(self):
        raw = scene(entry("text_behind_subject"), total=24)
        first = raw["shots"][0]; first["end_frame"] = 12
        last = deepcopy(first); last.update(id="S2", start_frame=12, end_frame=24)
        last["layers"][0] = {"kind":"component", "id":"flash", "role":"foreground", "component":"flash_word",
                             "text":"NOW", "words":[{"text":"NOW","start_frame":12,"end_frame":18}],
                             "size":[W,H], "x":W/2, "y":H/2, "start_frame":12, "end_frame":24, "font_size":24}
        raw["shots"].append(last)
        raw["transitions"] = [{"type":"foreground_match_cut", "from":"S1","to":"S2",
                               "start_frame":8,"cut_frame":12,"end_frame":17,
                               "execution":{"name":"hard_beat_cut","parameters":{"word_layer":"flash"}},
                               "seam":{"kind":"dry","word":"NOW","syllable_frame":12}}]
        r = Renderer(raw, self.local)
        blanks = [r.render(t, finishing=False).tobytes() for t in (9,10,11)]
        self.assertEqual(len(set(blanks)), 1)
        self.assertNotEqual(r.render(12, finishing=False).tobytes(), blanks[0])
        evidence = next(iter(r.frame_evidence["collage_executions"].values()))
        self.assertGreater(evidence["word_layer_visible_pixels_at_cut"], 10)
        for changes in ({"climax": False}, {"words":[{"text":"NOW", "start_frame":13,"end_frame":18}]},
                        {"text":"NOT NOW"}, {"x":-148}):
            bad = deepcopy(raw); bad["shots"][1]["layers"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Renderer(bad, self.local).render(12)
        bad = deepcopy(raw)
        bad["shots"][1]["layers"].append({"kind":"text","id":"extra","role":"midground","text":"Also",
                                             "size":[W,H],"opacity":0,"keyframes":[{"frame":12,"opacity":1}]})
        with self.assertRaisesRegex(ValueError,"other visible copy"):
            Renderer(bad,self.local)


if __name__ == "__main__":
    unittest.main()
