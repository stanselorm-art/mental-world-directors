"""Actual local recipes, per-era assets, scene binding and retained legacy looks.

These checks measure code/artifact behavior. They do not award artistic scores
or replace cadence playback, full-film inspection or an approval decision.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import build_profile
from look_profile import (CRAFT, SCHEMA, ProfileError, load_profile, schema_errors,
                          semantic_leaves, validate_profile)
from validate_look_profile import repair_profile
from compositor.collage_looks import preset_bundle, profile_for_chapter
from compositor.finishing import DEFAULT_FINISHING, finish_frame
from compositor.profile_skin import bind_scene, profile_assets
from render_brand_board import board_image, thumbnail_mock


def era_kit():
    return {"name": "Original Era Study", "fictional": True, "look_preset": "era_split",
        "cadence": "posterize_12", "cadence_phase": 0,
        "era_split": {"chapters": [
            {"id": "archive", "start_frame": 0, "preset": "archival_crt", "boundary": None},
            {"id": "present", "start_frame": 30, "preset": "parchment_scrapbook",
             "boundary": {"from": "S1", "to": "S2", "motivation": "The archival record becomes present evidence"}}]}}


def scene(profile):
    shots = []
    for index, start in enumerate((0, 30)):
        layers = [{"id": role, "role": role, "kind": "shape", "size": [60, 40],
                   "shape": "ellipse", "x": 80, "y": 45, "z": z}
                  for role, z in (("background", 1800), ("midground", 0), ("foreground", -600), ("atmosphere", -700))]
        layers.append({"id": "source", "kind": "image", "role": "foreground", "path": "original.png",
                       "size": [40, 30], "x": 80, "y": 45, "z": -500})
        shots.append({"id": f"S{index+1}", "start_frame": start, "end_frame": start+30, "layers": layers})
    return {"schema": "mental-world-compositor/1", "width": 160, "height": 90, "fps": 30,
            "total_frames": 60, "seed": 19, "look_profile": profile, "shots": shots,
            "transitions": [{"from": "S1", "to": "S2", "type": "dissolve", "start_frame": 27,
                              "cut_frame": 30, "end_frame": 33}]}


class CollageLookProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = tempfile.TemporaryDirectory(prefix="collage-profile-suite-")
        cls.addClassCleanup(cls.suite.cleanup)
        cls.root = Path(cls.suite.name)
        cls.paths, cls.profiles = {}, {}
        for name in ("legacy", "archival_crt", "parchment_scrapbook", "cyanotype_blueprint", "broadsheet_microfilm", "war_room_telemetry", "era_split"):
            path = cls.root / name / "look_profile.json"
            if name == "legacy":
                profile = build_profile(output=path)
            else:
                kit = era_kit() if name == "era_split" else {"name": "Original Recipe Study", "fictional": True, "look_preset": name}
                profile = build_profile(kit, output=path)
            cls.paths[name], cls.profiles[name] = path, profile

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="collage-profile-case-")
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "look_profile.json"

    def clone(self, name):
        shutil.copytree(self.paths[name].parent, self.out.parent, dirs_exist_ok=True)
        return deepcopy(self.profiles[name])

    def write(self, profile):
        self.out.write_text(json.dumps(profile, indent=2) + "\n")

    def test_legacy_build_has_no_new_fields_or_active_material_and_same_grade(self):
        legacy = self.profiles["legacy"]
        self.assertFalse({"look_preset", "cadence", "cadence_phase", "preset_calibration", "era_split"} & set(legacy))
        self.assertNotIn("collage", legacy["finishing"])
        self.assertNotIn("soft_contrast", legacy["grade"]["parameters"])
        explicit = build_profile(output=self.out, look_preset=None, cadence=None, cadence_phase=None)
        self.assertEqual(legacy, explicit)
        # Verify exact bytes against this build, then all 33³ RGB nodes
        # against the pre-collage e9aef4c grid at 16 bits per channel.
        from make_brand_grade import read_cube
        grade = legacy["grade"]
        cube = read_cube(self.paths["legacy"].parent / grade["lut_path"], grade["lut_sha256"])
        self.assertEqual(cube["size"], 33)
        samples = np.rint(cube["table"] * 65535).astype("<u2").tobytes()
        self.assertEqual(hashlib.sha256(samples).hexdigest(),
                         "0c0de818a0f8e1f5823fe0efc06438eb49812c1be4e4421821a85c4f458e9c99")
        self.assertNotIn("collage", DEFAULT_FINISHING)
        plane = Image.new("RGB", (96, 64), (121, 150, 174))
        loaded = load_profile(self.paths["legacy"])
        self.assertEqual(finish_frame(plane, loaded["finishing"], frame=7, seed=11).tobytes(),
                         finish_frame(plane, loaded["finishing"], frame=7, seed=11, profile=loaded).tobytes())

    def test_all_presets_keep_identity_craft_and_have_real_distinct_finished_pixels(self):
        image = Image.fromarray(np.arange(96*64*3, dtype=np.uint8).reshape(64, 96, 3))
        pictures = []
        for name in self.paths:
            if name in {"legacy", "era_split"}:
                continue
            with self.subTest(preset=name):
                profile = load_profile(self.paths[name])
                self.assertEqual(profile["palette"], self.profiles["legacy"]["palette"])
                self.assertEqual(set(profile["brand_colors"]), set(self.profiles["legacy"]["brand_colors"]))
                self.assertEqual(profile["fonts"], self.profiles["legacy"]["fonts"])
                self.assertEqual(profile["craft"], CRAFT)
                self.assertEqual(profile["cadence"], "smooth")
                pictures.append(finish_frame(image, profile["finishing"], frame=0, seed=19, profile=profile).tobytes())
                evidence = profile["_runtime"]["validation"]["collage_grades"][0]
                self.assertTrue(evidence["asset_pregrade"]["passed"])
                self.assertLessEqual(evidence["asset_pregrade"]["maximum_delta_e"], 6)
                for row in evidence["contrast"]:
                    for key in ("before_grade", "after_numeric_grade", "after_lut", "after_asset_pregrade_numeric_master", "after_asset_pregrade_lut_master"):
                        self.assertGreaterEqual(row[key], 4.5)
        self.assertEqual(len(set(pictures)), 5)

    def test_supplied_edge_and_global_styles_win_with_explicit_centre_repair(self):
        kit = {"name": "Supplied Identity", "fictional": True, "look_preset": "archival_crt",
               "finishing": {"aberration_px": .35, "bloom": {"strength": .04}},
               "textures": {"surface": "metal"}}
        profile = build_profile(kit, output=self.out)
        self.assertEqual(profile["finishing"]["aberration_px"], .35)
        self.assertEqual(profile["finishing"]["collage"]["fringe_center_px"], .35)
        self.assertEqual(profile["finishing"]["bloom"]["strength"], .04)
        self.assertEqual(profile["textures"]["surface"], "metal")
        edge = next(row for row in profile["preset_calibration"]["values"] if row["path"] == "/finishing/aberration_px")
        self.assertEqual((edge["requested"], edge["applied"]), (1.7, .35))
        self.assertIn("original source request", edge["reason"])
        self.assertTrue(any(row["kind"] == "fringe_relation" for row in profile["adjustments"]))
        self.assertIn("Preserve the supplied edge amount", profile["provenance"]["/finishing/collage/fringe_center_px"]["reason"])

    def test_user_overrides_are_final_intent_and_recipe_requests_remain_visible(self):
        profile = build_profile({"name": "Explicit Choice", "fictional": True, "look_preset": "parchment_scrapbook"}, output=self.out,
            overrides=[{"pointer": "/grade_options/soft_contrast", "value": 1.08, "reason": "A gentler print curve"},
                       {"pointer": "/cadence", "value": "posterize_10", "reason": "A deliberate archival timing choice"}])
        self.assertEqual(profile["grade"]["options"]["soft_contrast"], 1.08)
        self.assertEqual(profile["cadence"], "posterize_10")
        cadence = next(row for row in profile["preset_calibration"]["values"] if row["path"] == "/cadence")
        self.assertEqual((cadence["requested"], cadence["applied"]), ("posterize_12", "posterize_10"))
        self.assertTrue(all(row["reason"] for row in profile["overrides"]))

    def test_cadence_alone_preserves_legacy_look_and_can_be_selected_by_cli_api(self):
        p = build_profile(output=self.out, cadence="posterize_12", cadence_phase=2)
        self.assertNotIn("look_preset", p)
        self.assertNotIn("collage", p["finishing"])
        for key in ("palette", "fonts", "textures", "finishing", "grade", "craft"):
            self.assertEqual(p[key], self.profiles["legacy"][key])
        self.assertEqual(p["cadence_phase"], 2)

    def test_independent_schema_recognizes_new_shapes_and_rejects_boolean_amounts(self):
        import jsonschema
        jsonschema.Draft202012Validator.check_schema(SCHEMA)
        for profile in self.profiles.values():
            jsonschema.validate(profile, SCHEMA)
            self.assertFalse(schema_errors(profile))
        invalid = deepcopy(self.profiles["parchment_scrapbook"])
        invalid["grade"]["parameters"]["soft_contrast"] = True
        self.assertTrue(schema_errors(invalid))
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(invalid, SCHEMA)

    def test_unknown_and_nonfinite_style_inputs_are_rejected_before_publication(self):
        for update in ({"look_preset": "unlicensed_unknown"}, {"cadence": "posterize_24"},
                       {"cadence_phase": True}, {"cadence_phase": -1},
                       {"finishing": {"collage": {"scanlines": {"depth": float("nan")}}}}):
            with self.subTest(update=update):
                with self.assertRaises((ProfileError, ValueError)):
                    build_profile({"name": "Invalid", "fictional": True, "look_preset": "archival_crt", **update}, output=self.out)
                self.assertFalse(self.out.exists())

    def test_pinned_calibration_source_requests_and_actual_values_are_rechecked(self):
        for change in ("source", "requested", "applied", "path"):
            profile = deepcopy(self.profiles["archival_crt"])
            calibration = profile["preset_calibration"]
            if change == "source":
                calibration["source"]["commit"] = "0" * 40
            elif change == "path":
                calibration["values"][0]["path"] = "/finishing/grain/strength"
            else:
                calibration["values"][0][change] = .1
            with self.subTest(change=change):
                report = validate_profile(profile, self.paths["archival_crt"].parent)
                self.assertFalse(report["passed"])
                self.assertTrue(any("calibration" in error for error in report["errors"]))

    def test_all_era_assets_are_independently_measured_and_fingerprinted(self):
        profile = load_profile(self.paths["era_split"])
        chapters = profile["era_split"]["chapters"]
        self.assertNotEqual(chapters[0]["grade"]["lut_sha256"], chapters[1]["grade"]["lut_sha256"])
        for key in ("textures", "finishing", "grade", "preset_calibration"):
            self.assertEqual(profile[key], chapters[0][key])
        assets = set(profile_assets(profile))
        for chapter in chapters:
            for field in ("lut_path", "preview_path", "report_path"):
                self.assertIn(self.paths["era_split"].parent / chapter["grade"][field], assets)
        measurements = profile["_runtime"]["validation"]
        self.assertEqual(len(measurements["collage_grades"]), 2)
        self.assertTrue(all(row["master"]["passed"] and row["asset_pregrade"]["passed"] for row in measurements["collage_grades"]))
        self.assertEqual(measurements["chapter_binding"]["status"], "requires_scene")
        self.assertEqual(set(profile["provenance"]), {p for p, _ in semantic_leaves(profile)})

    def test_later_era_asset_change_cannot_hide_behind_valid_opening_grade(self):
        profile = self.clone("era_split")
        grade = profile["era_split"]["chapters"][1]["grade"]
        path = self.out.parent / grade["lut_path"]
        path.write_bytes(path.read_bytes() + b"\n# changed bytes\n")
        report = validate_profile(profile, self.out.parent)
        self.assertFalse(report["passed"])
        self.assertTrue(any("/era_split/chapters/1/grade" in error and "SHA-256" in error for error in report["errors"]))

    def test_later_report_and_grade_identity_are_bound_even_with_updated_file_hash(self):
        profile = self.clone("era_split")
        grade = profile["era_split"]["chapters"][1]["grade"]
        path = self.out.parent / grade["report_path"]
        report = json.loads(path.read_text())
        report["look_preset"] = "archival_crt"
        path.write_text(json.dumps(report))
        grade["report_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        validated = validate_profile(profile, self.out.parent)
        self.assertFalse(validated["passed"])
        self.assertTrue(any("look_preset" in error for error in validated["errors"]))

    def test_era_chapter_authoring_rejects_unsafe_ids_and_false_boundaries(self):
        for field, value in (("id", "../escape"), ("id", "archive"), ("start_frame", 0),
                             ("start_frame", True), ("preset", "era_split"),
                             ("boundary", {"from": "S1", "to": "S1", "motivation": "Same shot"}),
                             ("boundary", {"from": "S1", "to": "S2", "motivation": " "})):
            kit = era_kit(); kit["era_split"]["chapters"][1][field] = value
            with self.subTest(field=field, value=value):
                with self.assertRaises(ProfileError):
                    build_profile(kit, output=self.out)
        kit = era_kit(); kit["era_split"]["chapters"][0]["boundary"] = {"from": "S0", "to": "S1", "motivation": "Not a real opening"}
        with self.assertRaises(ProfileError):
            build_profile(kit, output=self.out)

    def test_actual_scene_binding_preserves_source_chapter_and_rejects_wrong_timeline(self):
        profile = load_profile(self.paths["era_split"])
        effective, root = bind_scene(scene(profile), self.root)
        sources = [shot["layers"][-1]["_profile_look"] for shot in effective["shots"]]
        self.assertEqual([item["_active_chapter"] for item in sources], ["archive", "present"])
        self.assertEqual([item["look_preset"] for item in sources], ["archival_crt", "parchment_scrapbook"])
        self.assertNotEqual(sources[0]["grade"]["lut_sha256"], sources[1]["grade"]["lut_sha256"])
        self.assertNotIn("measurement", sources[0]["grade"]["asset_pregrade"])
        self.assertEqual(root["look_preset"], "era_split")
        for mutation in ("cut", "from", "gap", "no_transition"):
            value = scene(profile)
            if mutation == "cut": value["transitions"][0]["cut_frame"] = 31
            if mutation == "from": value["shots"][0]["id"] = "wrong"
            if mutation == "gap": value["shots"][0]["end_frame"] = 29
            if mutation == "no_transition": value["transitions"] = []
            with self.subTest(mutation=mutation):
                with self.assertRaisesRegex(ValueError, "Era"):
                    bind_scene(value, self.root)

    def test_chapter_overrides_and_explicit_global_override_precedence(self):
        kit = era_kit()
        kit["finishing"] = {"aberration_px": .2}
        kit["era_split"]["chapters"][1]["textures"] = {"surface": "velvet"}
        p = build_profile(kit, output=self.out, overrides=[{"pointer": "/finishing/grain/strength", "value": .011, "reason": "One approved grain amount across the film"}])
        self.assertEqual(p["era_split"]["chapters"][1]["textures"]["surface"], "velvet")
        self.assertTrue(all(c["finishing"]["aberration_px"] == .2 and c["finishing"]["grain"]["strength"] == .011 for c in p["era_split"]["chapters"]))

    def test_repair_writes_new_assets_for_every_chapter_and_preserves_originals(self):
        original = self.clone("era_split")
        original["era_split"]["chapters"][1]["finishing"]["grain"]["strength"] = .8
        self.write(original)
        before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in self.out.parent.rglob("*") if path.is_file()}
        output = self.out.parent / "repaired" / "look_profile.json"
        repaired = repair_profile(self.out, output)
        self.assertEqual(repaired["era_split"]["chapters"][1]["finishing"]["grain"]["strength"], .02)
        self.assertTrue(load_profile(output))
        for path, digest in before.items():
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
        for chapter in repaired["era_split"]["chapters"]:
            for field in ("lut_path", "preview_path", "report_path"):
                self.assertTrue((output.parent / chapter["grade"][field]).is_file())

    def test_repair_rejects_source_tampering_and_chapter_asset_changes(self):
        original = self.clone("era_split")
        original["era_split"]["chapters"][1]["preset_calibration"]["source"]["commit"] = "a" * 40
        self.write(original)
        with self.assertRaisesRegex(ProfileError, "beyond automatic"):
            repair_profile(self.out, self.out.parent / "failed" / "look_profile.json")
        original = deepcopy(self.profiles["era_split"])
        asset = self.out.parent / original["era_split"]["chapters"][1]["grade"]["preview_path"]
        asset.write_bytes(asset.read_bytes() + b"changed")
        self.write(original)
        with self.assertRaisesRegex(ProfileError, "grade assets changed"):
            repair_profile(self.out, self.out.parent / "failed" / "look_profile.json")

    def test_single_preset_repair_regenerates_real_pregrade_evidence_and_clamp_provenance(self):
        original = self.clone("archival_crt")
        original["finishing"]["aberration_px"] = .1
        self.write(original)
        input_sha = hashlib.sha256(self.out.read_bytes()).hexdigest()
        output = self.out.parent / "repaired" / "look_profile.json"
        repaired = repair_profile(self.out, output)
        self.assertEqual(repaired["finishing"]["collage"]["fringe_center_px"], .1)
        self.assertEqual(hashlib.sha256(self.out.read_bytes()).hexdigest(), input_sha)
        loaded = load_profile(output)
        self.assertTrue(loaded["_runtime"]["validation"]["collage_grades"][0]["asset_pregrade"]["passed"])
        self.assertIn("Preserve the supplied edge", repaired["provenance"]["/finishing/collage/fringe_center_px"]["reason"])
        self.assertTrue((output.parent / repaired["grade"]["report_path"]).is_file())

    def test_brand_board_records_both_actual_chapter_proofs_and_defers_approval(self):
        profile = load_profile(self.paths["era_split"])
        image, metadata = board_image(profile, seed=41)
        self.assertGreater(image.height, 3043)
        self.assertEqual(metadata["approval"], "pending_human_review")
        self.assertEqual(metadata["optional_look"]["look_preset"], "era_split")
        self.assertEqual(metadata["optional_look"]["cadence"], "posterize_12")
        self.assertEqual(metadata["optional_look"]["active_component_chapter"], "archive")
        proofs = metadata["optional_look"]["chapters"]
        self.assertEqual(len(proofs), 2)
        for index, proof in enumerate(proofs):
            active = profile_for_chapter(profile, proof["id"])
            expected = thumbnail_mock(active, seed=41+70+index)
            self.assertEqual(proof["proof_sha256"], hashlib.sha256(expected.tobytes()).hexdigest())
            x, y, width, height = proof["proof_box"]
            self.assertEqual(image.crop((x, y, x+width, y+height)).tobytes(), expected.tobytes())
            self.assertEqual(active["preset_calibration"]["preset"], proof["preset"])
        self.assertNotEqual(proofs[0]["proof_sha256"], proofs[1]["proof_sha256"])


if __name__ == "__main__":
    unittest.main()
