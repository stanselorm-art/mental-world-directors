"""Real local profile builds: source truth, identity, rights and craft boundaries."""
from copy import deepcopy
import colorsys
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import build_profile, DEFAULT_CATALOG
from look_profile import (CRAFT, SCHEMA, ProfileError, color_rgb, contrast_ratio,
    load_profile, repair_style, schema_errors, semantic_leaves, strict_json_loads,
    tint_for_contrast, validate_profile)
from validate_look_profile import repair_profile


class LookProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite_tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.suite_tmp.name)
        cls.path = cls.root / "neutral" / "look_profile.json"
        cls.base = build_profile(output=cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.suite_tmp.cleanup()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output = Path(self.tmp.name) / "look_profile.json"

    def clone(self):
        shutil.copytree(self.path.parent, self.output.parent, dirs_exist_ok=True)
        return deepcopy(self.base)

    def write(self, value):
        self.output.write_text(json.dumps(value, indent=2) + "\n")

    def test_complete_neutral_profile_real_assets_and_provenance(self):
        profile = load_profile(self.path)
        self.assertEqual(profile["brand"]["identity_source"], "neutral_default")
        self.assertEqual(profile["craft"], CRAFT)
        self.assertEqual(set(profile["provenance"]), {p for p, _ in semantic_leaves(profile)})
        self.assertTrue(profile["_runtime"]["validation"]["grade"]["passed"])
        for font in profile["fonts"].values():
            self.assertEqual(font["license"], "OFL-1.1")
            self.assertTrue((self.path.parent / font["license_path"]).is_file())
        self.assertEqual(profile["_runtime"]["sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_independent_standard_schema_and_boolean_rejection(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("Optional independent JSON Schema checker is not installed; production uses the tested local validator")
        jsonschema.Draft202012Validator.check_schema(SCHEMA)
        jsonschema.validate(self.base, SCHEMA)
        for pointer in (("motion", "speed"), ("sound", "bpm"), ("component_skin", "padding")):
            invalid = deepcopy(self.base)
            invalid[pointer[0]][pointer[1]] = True
            self.assertTrue(schema_errors(invalid))
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(invalid, SCHEMA)

    def test_kit_wins_over_unconfirmed_descriptor_and_retains_originals(self):
        kit = {"name": "Approved Kit", "fictional": True, "palette": {"primary_accent": "#AF40A9", "ink": "#252A31"}}
        result = build_profile(kit, {"name": "Unconfirmed Real Company"}, output=self.output)
        self.assertTrue(result["source_resolution"]["descriptor_ignored"])
        self.assertEqual(result["source_resolution"]["original_palette"], kit["palette"])
        self.assertEqual(result["palette"]["primary_accent"], kit["palette"]["primary_accent"])
        self.assertIn("#252A31", result["brand_colors"])
        self.assertNotEqual(result["palette"]["ink"], "#252A31")
        self.assertEqual(result["provenance"]["/palette/primary_accent"]["kind"], "kit")
        self.assertTrue(load_profile(self.output))

    def test_named_company_and_unconfirmed_descriptor_cannot_invent_identity(self):
        for descriptor in ({"name": "Actual Company"}, {"name": "Example", "archetypes": ["Ruler", "Sage", "Caregiver"], "worlds": ["Neutral"], "journey": "Institutionalized"}):
            with self.subTest(descriptor=descriptor):
                with self.assertRaisesRegex(ProfileError, "unconfirmed"):
                    build_profile(descriptor=descriptor, output=self.output)
        self.assertFalse(self.output.exists())

    def test_company_subject_requires_creator_brand(self):
        with self.assertRaisesRegex(ProfileError, "creator/channel"):
            build_profile(descriptor={"subject_company": "Actual Company", "name": "Actual Company", "confirmed": True}, output=self.output)

    @unittest.skipUnless(shutil.which("node"), "Real Node reference is optional; Python-only runtime builds have dedicated coverage")
    def test_actual_unchanged_node_engine_palette_exactness_and_font_evidence(self):
        descriptor = {"name": "Confirmed Fiction", "fictional": True, "confirmed": True, "archetypes": ["Magician", "Ruler", "Outlaw"], "worlds": ["Sci-Fi"], "journey": "Rites of Passage"}
        actual = subprocess.run(["node", str(SCRIPTS / "brand_engine_cli.cjs"), "-"], input=json.dumps(descriptor), text=True, capture_output=True, check=True)
        engine = json.loads(actual.stdout)
        profile = build_profile(descriptor=descriptor, output=self.output)
        expected = {item["key"]: item["hex"] for item in engine["palette"]["colours"]}
        for role, original in (("base", "black"), ("primary_accent", "primary"), ("secondary_accent", "secondary"), ("warning", "tertiary"), ("paper", "white")):
            self.assertEqual(profile["palette"][role], expected[original])
        snapshot = next(s for s in profile["source_resolution"]["snapshots"] if s["kind"] == "brand-engine-result")
        self.assertEqual(json.loads((self.output.parent / snapshot["path"]).read_text()), engine)
        self.assertTrue(profile["source_resolution"]["font_substitutions"])
        for font in profile["fonts"].values():
            self.assertEqual(font["license"], "OFL-1.1")

    def font_matching_kit(self):
        return {"name": "Complete Palette", "fictional": True,
                "archetypes": ["Everyman", "Sage", "Lover"], "worlds": ["Neutral"],
                "journey": "Rites of Passage", "palette": deepcopy(self.base["palette"])}

    def custom_font_catalog(self):
        directory = Path(self.tmp.name) / "font-catalog"
        shutil.copytree(DEFAULT_CATALOG.parent, directory)
        catalog = json.loads(DEFAULT_CATALOG.read_text())
        catalog["defaults"].update(display="yrsa-bold", numerals="yrsa-bold")
        path = directory / "catalog.json"
        path.write_text(json.dumps(catalog) + "\n")
        return path

    def test_complete_palette_matches_missing_fonts_without_changing_palette_or_grade(self):
        kit = self.font_matching_kit()
        catalog = self.custom_font_catalog()
        profile = build_profile(kit, output=self.output, font_catalog=catalog)
        selected = {row["role"]: row["selected_id"] for row in profile["source_resolution"]["font_substitutions"]}
        self.assertEqual(selected, {"display": "lato-bold", "text": "lato-regular", "numerals": "lato-bold"})
        for row in profile["source_resolution"]["font_substitutions"]:
            self.assertEqual(row["engine_evidence"]["match"]["tier"], "exact")
            self.assertEqual(row["engine_evidence"]["match"]["assignedOrderedArchetypes"], kit["archetypes"])
            self.assertEqual(profile["fonts"][row["role"]]["license"], "OFL-1.1")
        self.assertEqual(profile["palette"], kit["palette"])
        self.assertEqual(profile["brand_colors"], list(dict.fromkeys(kit["palette"].values())))
        self.assertEqual(profile["source_resolution"]["original_palette"], kit["palette"])
        self.assertTrue(all(profile["provenance"]["/palette/" + role]["kind"] == "kit" for role in kit["palette"]))
        self.assertTrue(load_profile(self.output))

        control_path = Path(self.tmp.name) / "explicit" / "look_profile.json"
        control = build_profile({**kit, "fonts": selected}, output=control_path, font_catalog=catalog)
        self.assertEqual(profile["grade"]["parameters"], control["grade"]["parameters"])
        self.assertEqual((self.output.parent / profile["grade"]["lut_path"]).read_bytes(),
                         (control_path.parent / control["grade"]["lut_path"]).read_bytes())
        snapshots = {row["kind"]: row for row in profile["source_resolution"]["snapshots"]}
        self.assertNotIn("brand-engine-result", snapshots)
        evidence = snapshots["brand-engine-font-result"]
        evidence_path = self.output.parent / evidence["path"]
        self.assertEqual(hashlib.sha256(evidence_path.read_bytes()).hexdigest(), evidence["sha256"])
        for key, name in (("engine_sha256", "brand_engine_cli.cjs"), ("engine_core_sha256", "brand_engine.cjs")):
            self.assertEqual(profile["source_resolution"][key], hashlib.sha256((SCRIPTS / name).read_bytes()).hexdigest())
        evidence_path.write_text("{}\n")
        self.assertFalse(validate_profile(profile, self.output.parent)["passed"])

    def test_complete_palette_preserves_supplied_font_and_matches_only_missing_roles(self):
        kit = {**self.font_matching_kit(), "fonts": {"display": "open-sans-condensed-bold", "numerals": None}}
        profile = build_profile(kit, output=self.output, font_catalog=self.custom_font_catalog())
        supplied = json.loads(DEFAULT_CATALOG.read_text())["fonts"][kit["fonts"]["display"]]
        self.assertEqual(profile["fonts"]["display"]["sha256"], supplied["sha256"])
        self.assertEqual(profile["fonts"]["display"]["license_sha256"], supplied["license_sha256"])
        self.assertEqual(profile["fonts"]["display"]["license"], "Apache-2.0")
        self.assertEqual(profile["provenance"]["/fonts/display/path"]["kind"], "kit")
        selected = {row["role"]: row["selected_id"] for row in profile["source_resolution"]["font_substitutions"]}
        self.assertEqual(selected, {"text": "lato-regular", "numerals": "lato-bold"})
        self.assertTrue(all(profile["provenance"]["/fonts/" + role + "/path"]["kind"] == "substitution" for role in selected))
        self.assertTrue(load_profile(self.output))

    def test_complete_palette_with_all_fonts_does_not_require_engine(self):
        kit = {**self.font_matching_kit(), "fonts": {"display": "yrsa-bold", "text": "lato-regular", "numerals": "yrsa-bold"}}
        with patch("build_look_profile._run_engine", side_effect=AssertionError("Supplied palette and fonts need no engine")):
            profile = build_profile(kit, output=self.output)
        self.assertEqual(profile["source_resolution"]["font_substitutions"], [])
        self.assertNotIn("engine_input", profile["source_resolution"])
        self.assertEqual(profile["fonts"]["display"]["family"], "Yrsa")
        self.assertEqual(profile["palette"], kit["palette"])

    def test_complete_palette_without_descriptor_keeps_disclosed_neutral_fonts(self):
        complete = self.font_matching_kit()
        for omitted in ("archetypes", "worlds", "journey"):
            with self.subTest(omitted=omitted):
                kit = {key: value for key, value in complete.items() if key != omitted}
                with patch("build_look_profile._run_engine", side_effect=AssertionError("Do not invent a missing kit descriptor")):
                    profile = build_profile(kit, {**complete, "confirmed": True},
                                            output=Path(self.tmp.name) / omitted / "look_profile.json")
                self.assertTrue(profile["source_resolution"]["descriptor_ignored"])
                self.assertTrue(all(row["method"] == "explicit neutral OFL catalog default"
                                    for row in profile["source_resolution"]["font_substitutions"]))
                self.assertNotIn("engine_input", profile["source_resolution"])

    def test_complete_palette_font_matching_error_does_not_publish_neutral_substitute(self):
        with patch("build_look_profile._run_engine", side_effect=ProfileError("Engine unavailable")):
            with self.assertRaisesRegex(ProfileError, "Engine unavailable"):
                build_profile(self.font_matching_kit(), output=self.output)
        self.assertFalse(self.output.exists())
        self.assertFalse((self.output.parent / "look_profile.assets").exists())

    def test_contrast_repair_preserves_float_hue_and_records_quantization(self):
        before, background = "#698980", "#718A86"
        after, delta = tint_for_contrast(before, background)
        self.assertGreaterEqual(contrast_ratio(after, background), 4.5)
        hue, lightness, saturation = colorsys.rgb_to_hls(*color_rgb(before))
        self.assertAlmostEqual(delta["hue_degrees"], hue * 360)
        self.assertAlmostEqual(delta["saturation"], saturation)
        self.assertAlmostEqual(delta["lightness_before"], lightness)
        self.assertLess(delta["quantized_hue_delta_degrees"], 2)
        self.assertNotEqual(before, after)

    def test_mid_luminance_accent_uses_real_minimum_when_headroom_is_impossible(self):
        kit = {"name": "Midtone", "fictional": True, "palette": {"primary_accent": "#757575", "accent_ink": "#757575"}}
        profile = build_profile(kit, output=self.output)
        self.assertGreaterEqual(contrast_ratio(profile["palette"]["accent_ink"], profile["palette"]["primary_accent"]), 4.5)
        adjustment = next(row for row in profile["adjustments"] if row.get("pointer") == "/palette/accent_ink")
        self.assertEqual(adjustment["minimum"], 4.5)
        self.assertTrue(load_profile(self.output))

    def test_no_grain_override_is_clamped_and_full_reason_retained(self):
        profile = build_profile(output=self.output, overrides=[{"pointer": "/finishing/grain/strength", "value": 0, "reason": "User asked for a very clean image"}])
        self.assertEqual(profile["finishing"]["grain"]["strength"], .005)
        self.assertEqual(profile["overrides"][0]["requested"], 0)
        self.assertEqual(profile["overrides"][0]["result"], .005)
        self.assertTrue(profile["overrides"][0]["constrained"])
        self.assertTrue(any(x.get("pointer") == "/finishing/grain/strength" for x in profile["adjustments"]))
        self.assertIn("clamped", profile["provenance"]["/finishing/grain/strength"]["reason"])

    def test_palette_override_records_source_and_keeps_original_hex(self):
        kit = {"name": "Palette Test", "fictional": True, "palette": {"primary_accent": "#B79551"}}
        result = build_profile(kit, output=self.output, overrides=[{"pointer": "/palette/primary_accent", "value": "#B5D46E", "reason": "Explicit requested accent"}])
        self.assertIn("#B79551", result["brand_colors"])
        self.assertIn("#B5D46E", result["brand_colors"])
        self.assertEqual(result["provenance"]["/palette/primary_accent"]["kind"], "user_answer")
        self.assertEqual(result["palette"]["primary_accent"], "#B5D46E")

    def test_craft_override_and_independent_grade_override_refused(self):
        for pointer in ("/craft/depth_layers_minimum", "/finishing/grade/gamma", "/sound/bpm"):
            with self.subTest(pointer=pointer):
                with self.assertRaises(ProfileError):
                    build_profile(output=self.output, overrides=[{"pointer": pointer, "value": 1, "reason": "Invalid request"}])
        invalid = deepcopy(self.base)
        invalid["craft"]["depth_layers_minimum"] = 1
        self.assertFalse(validate_profile(invalid, self.path.parent)["passed"])

    def test_unknown_missing_and_nonfinite_fields_rejected(self):
        cases = []
        invalid = deepcopy(self.base); invalid["motion"]["mystery"] = 1; cases.append(invalid)
        invalid = deepcopy(self.base); del invalid["palette"]["ink"]; cases.append(invalid)
        invalid = deepcopy(self.base); invalid["finishing"]["grain"]["strength"] = float("nan"); cases.append(invalid)
        invalid = deepcopy(self.base); invalid["source_resolution"]["untrusted"] = float("inf"); cases.append(invalid)
        for invalid in cases:
            with self.subTest(invalid=invalid.get("motion")):
                self.assertFalse(validate_profile(invalid, self.path.parent)["passed"])
        with self.assertRaises(ProfileError):
            strict_json_loads('{"schema":"x","schema":"y"}')
        with self.assertRaises(ProfileError):
            strict_json_loads('{"number":NaN}')

    def test_per_leaf_provenance_is_required(self):
        invalid = deepcopy(self.base)
        del invalid["provenance"]["/sound/sting_notes/1"]
        report = validate_profile(invalid, self.path.parent)
        self.assertFalse(report["passed"])
        self.assertTrue(any("/sound/sting_notes/1" in e for e in report["errors"]))

    def test_font_notice_and_font_bytes_are_both_bound(self):
        for field in ("path", "license_path"):
            with self.subTest(field=field):
                directory = Path(self.tmp.name) / field
                shutil.copytree(self.path.parent, directory)
                profile = deepcopy(self.base)
                (directory / profile["fonts"]["text"][field]).write_bytes(b"modified")
                self.assertFalse(validate_profile(profile, directory)["passed"])

    def test_empty_font_licence_and_unavailable_font_fail(self):
        invalid = deepcopy(self.base); invalid["fonts"]["display"]["license"] = ""
        self.assertFalse(validate_profile(invalid, self.path.parent)["passed"])
        with self.assertRaisesRegex(ProfileError, "Unknown local font"):
            build_profile({"name": "Bad Font", "fonts": {"display": "not-installed"}}, output=self.output)

    def test_profile_resource_traversal_and_symlink_escape_fail(self):
        for value in ("../outside.ttf", "/tmp/outside.ttf", "https://invalid.example/font.ttf", "C:\\font.ttf"):
            invalid = deepcopy(self.base); invalid["fonts"]["text"]["path"] = value
            self.assertFalse(validate_profile(invalid, self.path.parent)["passed"])
        profile = self.clone()
        font = self.output.parent / profile["fonts"]["text"]["path"]
        font.unlink(); font.symlink_to(self.path.parent / profile["fonts"]["text"]["path"])
        self.assertFalse(validate_profile(profile, self.output.parent)["passed"])

    def test_grade_asset_tamper_and_numeric_lut_disagreement_fail(self):
        profile = self.clone()
        lut = self.output.parent / profile["grade"]["lut_path"]
        lut.write_bytes(lut.read_bytes() + b"\n# unexpected edit\n")
        self.assertFalse(validate_profile(profile, self.output.parent)["passed"])
        invalid = deepcopy(self.base); invalid["finishing"]["grade"]["saturation"] = .5
        self.assertFalse(validate_profile(invalid, self.path.parent)["passed"])

    def test_source_snapshot_tamper_fails(self):
        profile = self.clone()
        source = self.output.parent / profile["source_resolution"]["snapshots"][0]["path"]
        source.write_text("{}")
        self.assertFalse(validate_profile(profile, self.output.parent)["passed"])

    def test_real_demo_kits_are_distinct_exact_and_licensed(self):
        profiles = []
        for name, bpm in (("northvale", 100), ("voltcrate", 140)):
            kit_path = ROOT / "examples/documentary-demo/brands" / name / "brand_kit.json"
            kit = json.loads(kit_path.read_text())
            target = Path(self.tmp.name) / name / "look_profile.json"
            profile = build_profile(kit_path, output=target, project_bpm=bpm)
            loaded = load_profile(target)
            self.assertEqual(loaded["palette"], kit["palette"])
            self.assertEqual(loaded["source_resolution"]["brand_role"], "creator")
            self.assertEqual(Path(loaded["_runtime"]["logo_path"]).read_bytes(), (kit_path.parent / kit["logo"]["path"]).read_bytes())
            if name == "voltcrate":
                self.assertEqual(loaded["fonts"]["display"]["license"], "Apache-2.0")
                self.assertEqual(loaded["finishing"]["dust"]["color"], loaded["palette"]["ink"])
            profiles.append(profile)
        for field in ("palette", "fonts", "textures", "finishing", "motion", "sound"):
            self.assertNotEqual(profiles[0][field], profiles[1][field])
        self.assertEqual(profiles[0]["craft"], profiles[1]["craft"])

    def test_project_bpm_cannot_be_changed_by_brand_defaults(self):
        with self.assertRaisesRegex(ProfileError, "project BPM"):
            build_profile({"name": "Tempo", "sound": {"bpm": 100}}, output=self.output)
        profile = build_profile({"name": "Tempo", "sound": {"bpm": 100}}, output=self.output, project_bpm=100)
        self.assertEqual(profile["sound"]["bpm"], 100)

    def test_safe_overwrite_refuses_unrecorded_assets(self):
        self.clone()
        build_profile(output=self.output, overwrite=True)
        unrecorded = self.output.parent / "look_profile.assets" / "keep-my-file.txt"
        unrecorded.write_text("User file")
        with self.assertRaisesRegex(ProfileError, "unrecorded"):
            build_profile(output=self.output, overwrite=True)
        self.assertEqual(unrecorded.read_text(), "User file")

    def test_repair_writes_new_profile_and_complete_grade_evidence(self):
        profile = self.clone()
        profile["palette"]["ink"] = "#253038"
        profile["finishing"]["grain"]["strength"] = 0
        self.write(profile)
        before = self.output.read_bytes()
        target = self.output.parent / "repaired" / "look_profile.json"
        repaired = repair_profile(self.output, target)
        self.assertEqual(self.output.read_bytes(), before)
        self.assertGreaterEqual(repaired["finishing"]["grain"]["strength"], .005)
        self.assertTrue(load_profile(target))
        self.assertGreater(repaired["source_resolution"]["repair"]["changes"], 0)

    def test_original_kit_metadata_cannot_discard_an_approved_colour(self):
        kit = {"name": "Original Truth", "palette": {"primary_accent": "#DAAA53"}}
        profile = build_profile(kit, output=self.output)
        profile["source_resolution"]["original_palette"] = {}
        report = validate_profile(profile, self.output.parent)
        self.assertFalse(report["passed"])
        self.assertTrue(any("exact supplied kit snapshot" in error for error in report["errors"]))

    def test_effect_shapes_and_snapshot_shape_fail_before_runtime(self):
        invalid = deepcopy(self.base)
        invalid["finishing"]["light_leak"] = {"color": "#FFFFFF", "strength": .1, "opacity": 1, "center": [.5, .5], "radius": 0, "drift_px_per_frame": .1}
        self.assertFalse(validate_profile(invalid, self.path.parent)["passed"])
        invalid = deepcopy(self.base); invalid["source_resolution"]["snapshots"] = True
        self.assertFalse(validate_profile(invalid, self.path.parent)["passed"])

    def test_real_cli_build_and_validate(self):
        run = subprocess.run([sys.executable, str(SCRIPTS / "build_look_profile.py"), "--output", str(self.output)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        checked = subprocess.run([sys.executable, str(SCRIPTS / "validate_look_profile.py"), str(self.output)], capture_output=True, text=True)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertTrue(json.loads(checked.stdout)["passed"])
        self.assertFalse("_runtime" in json.loads(self.output.read_text()))


if __name__ == "__main__":
    unittest.main()
