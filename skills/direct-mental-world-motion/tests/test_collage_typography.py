"""Actual licensed faces, optional seven-role profiles and board specimens."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import DEFAULT_CATALOG, DEFAULT_COLLAGE_CATALOG, build_profile
from compositor.collage_typography import (COLLAGE_FONT_ROLES, GUIDANCE, check_font_record,
    inspect_font, role_compatible, role_settings, typography_defaults)
from compositor.profile_skin import profile_assets, skin_type
from compositor.typography import render_type
from look_profile import FONT_ROLES, SCHEMA, load_profile, read_json, schema_errors, semantic_leaves, validate_profile
from render_brand_board import board_image
from validate_look_profile import repair_profile


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


class CollageTypographyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="licensed collage typography-")
        cls.root = Path(cls.temporary.name)
        cls.base = read_json(DEFAULT_CATALOG)
        cls.catalog = read_json(DEFAULT_COLLAGE_CATALOG)
        cls.kits = {name: ROOT / "examples/documentary-demo/brands" / name / "brand_kit.json" for name in ("northvale", "voltcrate")}
        cls.profiles, cls.paths = {}, {}
        for name, kit in cls.kits.items():
            path = cls.root / name / "look_profile.json"
            build_profile(kit, output=path, project_bpm=read_json(kit)["sound"]["bpm"], collage_typography=True)
            cls.profiles[name] = load_profile(path)
            cls.paths[name] = path
        cls.old = cls.root / "legacy" / "look_profile.json"
        build_profile(cls.kits["northvale"], output=cls.old, project_bpm=100)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.work = tempfile.TemporaryDirectory(prefix="role-contract-")
        self.addCleanup(self.work.cleanup)
        self.tmp = Path(self.work.name)

    def copied(self, name="northvale"):
        root = self.tmp / name
        shutil.copytree(self.paths[name].parent, root)
        path = root / "look_profile.json"
        return path, read_json(path)

    def test_actual_role_assets_and_notices_are_exact_and_not_guessed_from_names(self):
        for role, identity in self.catalog["defaults"].items():
            record = self.catalog["fonts"][identity]
            meta = check_font_record(record, DEFAULT_COLLAGE_CATALOG.parent, role, fallback=True)
            self.assertTrue(role_compatible(role, meta))
            self.assertEqual(meta["sha256"], record["sha256"])
            self.assertEqual(meta["font_version"], record["font_version"])
            self.assertIn("Open Font License", meta["license_text"])
            self.assertEqual(record["license"], "OFL-1.1")
        mono = inspect_font(DEFAULT_COLLAGE_CATALOG.parent / self.catalog["fonts"]["dm-mono-regular"]["path"])
        self.assertTrue(mono["monospace"])
        self.assertEqual(len(set(mono["measured_advances_64px"].values())), 1)
        ordinary = inspect_font(DEFAULT_CATALOG.parent / self.base["fonts"]["lato-regular"]["path"])
        self.assertFalse(role_compatible("typewriter_mono", ordinary))
        italic = inspect_font(DEFAULT_COLLAGE_CATALOG.parent / self.catalog["fonts"]["liberation-serif-italic"]["path"])
        self.assertTrue(italic["italic"])
        self.assertLess(italic["italic_angle"], 0)
        condensed = inspect_font(DEFAULT_COLLAGE_CATALOG.parent / self.catalog["fonts"]["barlow-condensed-bold"]["path"])
        self.assertEqual((condensed["width_class"], condensed["weight_class"]), (3, 700))

    def test_real_profiles_preserve_all_base_faces_palette_and_measured_grade(self):
        old = load_profile(self.old)
        active = self.profiles["northvale"]
        self.assertEqual(set(old["fonts"]), set(FONT_ROLES))
        self.assertNotIn("collage_typography", old)
        self.assertEqual(set(active["fonts"]), set(FONT_ROLES) | set(COLLAGE_FONT_ROLES))
        for role in FONT_ROLES:
            self.assertEqual(old["fonts"][role], active["fonts"][role])
        for field in ("palette", "brand_colors", "grade", "finishing", "sound", "craft"):
            self.assertEqual(old[field], active[field])
        self.assertEqual(Path(old["_runtime"]["lut_path"]).read_bytes(), Path(active["_runtime"]["lut_path"]).read_bytes())
        for profile in self.profiles.values():
            self.assertTrue(profile["_runtime"]["validation"]["grade"]["passed"])
            self.assertEqual(set(profile["provenance"]), {pointer for pointer, _ in semantic_leaves(profile)})
            self.assertEqual(set(profile["_runtime"]["validation"]["collage_typography"]["roles"]), set(COLLAGE_FONT_ROLES))
            self.assertEqual(profile["collage_typography"], typography_defaults())
            assets = set(profile_assets(profile))
            for role in COLLAGE_FONT_ROLES:
                record = profile["fonts"][role]
                self.assertIn(Path(profile["_runtime"]["fonts"][role]), assets)
                self.assertIn(Path(profile["_runtime"]["root"]) / record["license_path"], assets)

    def test_existing_brand_face_reused_with_its_actual_non_ofl_grant(self):
        profile = self.profiles["voltcrate"]
        for role in ("headline_sans", "condensed_impact_caps"):
            decision = profile["source_resolution"]["collage_font_resolution"][role]
            self.assertEqual(decision["method"], "reuse_compatible_bound_brand_face")
            self.assertEqual(profile["fonts"][role]["license"], "Apache-2.0")
            self.assertEqual(profile["fonts"][role]["sha256"], profile["fonts"]["display"]["sha256"])
            self.assertEqual(profile["fonts"][role]["license_sha256"], profile["fonts"]["display"]["license_sha256"])
        fallback = {row["role"] for row in profile["source_resolution"]["font_substitutions"]}
        self.assertEqual(fallback, {"editorial_serif_italic", "typewriter_mono"})
        for role in fallback:
            self.assertEqual(profile["fonts"][role]["license"], "OFL-1.1")

    def test_explicit_licensed_face_beats_an_already_compatible_base_face(self):
        kit_path = self.kits["voltcrate"]
        kit = read_json(kit_path)
        for file in ("logo.svg", "NOTICE.txt"):
            shutil.copyfile(kit_path.parent / file, self.tmp / file)
        kit.update(collage_typography=True)
        kit["fonts"]["condensed_impact_caps"] = "barlow-condensed-bold"
        altered = self.tmp / "kit.json"
        write(altered, kit)
        path = self.tmp / "brand" / "look_profile.json"
        build_profile(altered, output=path, project_bpm=140)
        profile = load_profile(path)
        self.assertEqual(profile["fonts"]["condensed_impact_caps"]["family"], "Barlow Condensed")
        self.assertEqual(profile["fonts"]["display"]["family"], "Open Sans Condensed")
        self.assertEqual(profile["source_resolution"]["collage_font_resolution"]["condensed_impact_caps"]["method"], "explicit_brand_role")

    def test_explicit_incompatible_face_and_unopted_roles_fail_rather_than_fake_the_style(self):
        for kit, message in (({"name": "Fixture", "fonts": {"typewriter_mono": "dm-mono-regular"}}, "opt-in"),
                             ({"name": "Fixture", "collage_typography": True, "fonts": {"editorial_serif_italic": "yrsa-bold"}}, "actual traits"),
                             ({"name": "Fixture", "collage_typography": True, "fonts": {"typewriter_mono": "lato-regular"}}, "actual traits"),
                             ({"name": "Fixture", "collage_typography": 1}, "boolean")):
            with self.subTest(kit=kit):
                with self.assertRaisesRegex(ValueError, message):
                    build_profile(kit, output=self.tmp / "look_profile.json")
                self.assertFalse((self.tmp / "look_profile.json").exists())

    def test_real_font_substitution_is_recorded_and_eligible_fallback_is_required(self):
        catalog = deepcopy(self.catalog)
        for name, row in catalog["fonts"].items():
            # Make a deliberately incomplete user-supplied catalogue with no
            # real italic serif. Do not relabel the original font or its grant.
            if name == "liberation-serif-italic":
                continue
            for key in ("path", "license_path"):
                src = DEFAULT_COLLAGE_CATALOG.parent / row[key]
                dest = self.tmp / row[key]
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
        catalog["fonts"].pop("liberation-serif-italic")
        catalog["defaults"]["editorial_serif_italic"] = "lato-bold"
        path = self.tmp / "custom-catalog.json"
        write(path, catalog)
        with self.assertRaisesRegex(ValueError, "No verified local OFL face"):
            build_profile(output=self.tmp / "look_profile.json", collage_typography=True, collage_font_catalog=path)

    def test_provider_false_family_version_and_notice_tampering_are_rejected(self):
        for field in ("family", "font_version", "license_sha256"):
            row = deepcopy(self.catalog["fonts"]["dm-mono-regular"])
            row[field] = "not-the-actual-value"
            with self.assertRaises(ValueError):
                check_font_record(row, DEFAULT_COLLAGE_CATALOG.parent, "typewriter_mono", fallback=True)
        path, profile = self.copied()
        font = profile["fonts"]["editorial_serif_italic"]
        notice = path.parent / font["license_path"]
        notice.write_bytes(notice.read_bytes() + b"amended")
        with self.assertRaisesRegex(ValueError, "licence|changed"):
            load_profile(path)
        with self.assertRaisesRegex(ValueError, "changed"):
            repair_profile(path, self.tmp / "repaired.json")

    def test_validation_requires_all_role_evidence_and_actual_measured_traits(self):
        path, profile = self.copied()
        for key in ("missing_role", "hidden_typography", "wrong_selected_hash", "false_advance", "dropped_substitution", "fake_method"):
            with self.subTest(key=key):
                changed = deepcopy(profile)
                record = changed["source_resolution"]["collage_font_resolution"]["typewriter_mono"]
                if key == "missing_role":
                    del changed["fonts"]["typewriter_mono"]
                elif key == "hidden_typography":
                    del changed["collage_typography"]
                elif key == "wrong_selected_hash":
                    record["selected_sha256"] = "0" * 64
                elif key == "false_advance":
                    record["actual_traits"]["measured_advances_64px"]["i"] += 1
                    # Change both declarations so comparison with real bytes,
                    # rather than duplicate-declaration equality, catches it.
                    for row in changed["source_resolution"]["font_substitutions"]:
                        if row["role"] == "typewriter_mono":
                            row["actual_traits"] = deepcopy(record["actual_traits"])
                elif key == "dropped_substitution":
                    changed["source_resolution"]["font_substitutions"] = []
                else:
                    record["method"] = "silent_system_fallback"
                report = validate_profile(changed, path.parent)
                self.assertFalse(report["passed"])
                self.assertTrue(report["errors"])

    def test_role_resolution_cannot_relabel_automatic_substitution_as_a_supplied_face(self):
        path, profile = self.copied()
        for tamper in ("false_explicit", "wrong_catalog_id", "removed_catalog", "removed_opt_in"):
            with self.subTest(tamper=tamper):
                changed = deepcopy(profile)
                sources = changed["source_resolution"]
                record = sources["collage_font_resolution"]["typewriter_mono"]
                if tamper == "false_explicit":
                    record["method"] = "explicit_brand_role"
                    sources["font_substitutions"] = [row for row in sources["font_substitutions"]
                                                    if row["role"] != "typewriter_mono"]
                elif tamper == "wrong_catalog_id":
                    record["selected_id"] = "lato-bold"
                    for row in sources["font_substitutions"]:
                        if row["role"] == "typewriter_mono":
                            row["selected_id"] = "lato-bold"
                else:
                    drop = "collage-font-catalog" if tamper == "removed_catalog" else "explicit-render-choices"
                    sources["snapshots"] = [item for item in sources["snapshots"] if item["kind"] != drop]
                report = validate_profile(changed, path.parent)
                self.assertFalse(report["passed"])
                self.assertIn("/source_resolution/collage_font_resolution", " ".join(report["errors"]))

    def test_monotype_and_serif_do_not_rely_on_optional_fonttools(self):
        source = """import importlib.abc,sys,runpy
class Guard(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  if fullname.split('.')[0] in {'fontTools','cv2','scipy','requests','onnxruntime'}:
   raise AssertionError('Unexpected optional dependency:'+fullname)
sys.meta_path.insert(0,Guard());sys.argv=sys.argv[1:];sys.path.insert(0,str(__import__('pathlib').Path(sys.argv[0]).parent));runpy.run_path(sys.argv[0],run_name='__main__')
"""
        output = self.tmp / "cli" / "look_profile.json"
        command = [sys.executable, "-B", "-c", source, str(SCRIPTS / "build_look_profile.py"),
                   "--kit", str(self.kits["northvale"]), "--bpm", "100", "--collage-typography", "--output", str(output)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(load_profile(output)["fonts"]), 7)

    def test_real_repair_rebundles_all_seven_licensed_faces(self):
        path, profile = self.copied()
        profile["palette"]["ink"] = profile["palette"]["base"]
        write(path, profile)
        repaired = self.tmp / "repaired" / "fixed.json"
        repair_profile(path, repaired)
        loaded = load_profile(repaired)
        self.assertEqual(len(loaded["fonts"]), 7)
        for role in loaded["fonts"]:
            before, after = profile["fonts"][role], loaded["fonts"][role]
            self.assertEqual(before["sha256"], after["sha256"])
            self.assertEqual(before["license_sha256"], after["license_sha256"])
            self.assertTrue(Path(loaded["_runtime"]["fonts"][role]).is_relative_to(repaired.parent))
        self.assertTrue(loaded["_runtime"]["validation"]["grade"]["passed"])

    def test_scaled_guidance_uses_real_master_short_edge_not_the_local_title_plane(self):
        profile = self.profiles["northvale"]
        for role in COLLAGE_FONT_ROLES:
            for usage, limits in GUIDANCE[role]["size_ranges_px"].items():
                landscape = role_settings(profile, role, canvas_size=[1920, 1080], usage=usage)
                portrait = role_settings(profile, role, canvas_size=[1080, 1920], usage=usage)
                self.assertEqual(landscape["size_guidance_px"], [value * 1.5 for value in limits])
                self.assertEqual(landscape["size_guidance_px"], portrait["size_guidance_px"])
                self.assertEqual(landscape["font"], profile["_runtime"]["fonts"][role])
                self.assertEqual(landscape["line_spacing"], profile["component_skin"]["line_spacing"])
                self.assertEqual(landscape["typography_role_evidence"]["profile_sha256"], profile["_runtime"]["sha256"])
        spec = skin_type({"size": [450, 96], "padding": 8, "text": "An authored name", "font_role": "headline_sans",
                          "master_size": [1920, 1080], "typography_usage": "headline", "font_size": 27}, profile)
        self.assertAlmostEqual(spec["tracking"], 27 * .04)
        self.assertEqual(spec["text"], "An authored name")
        self.assertEqual(spec["size_guidance_px"], [39.0, 66.0])
        self.assertEqual(render_type(spec, frame=0, fps=30, asset_root=profile["_runtime"]["root"]).info["font_path"], spec["font"])

    def test_no_implicit_opt_in_master_size_or_role_usage(self):
        with self.assertRaisesRegex(ValueError, "not enabled"):
            role_settings(load_profile(self.old), "typewriter_mono", canvas_size=[1920, 1080], usage="archival")
        profile = self.profiles["northvale"]
        for size, usage in (([720, True], "archival"), ([0, 1280], "archival"), ([1920, 1080], "stamp")):
            with self.assertRaises(ValueError):
                role_settings(profile, "typewriter_mono", canvas_size=size, usage=usage)
        with self.assertRaisesRegex(ValueError, "master_size"):
            skin_type({"text": "Not a whole master", "size": [250, 80], "font_role": "typewriter_mono"}, profile)

    def test_opted_in_board_has_complete_genuine_font_specimens_and_no_approval(self):
        profile = self.profiles["voltcrate"]
        board, report = board_image(profile)
        specimens = report["collage_typography"]["specimens"]
        self.assertEqual({row["role"] for row in specimens}, set(COLLAGE_FONT_ROLES))
        self.assertEqual(report["approval"], "pending_human_review")
        for row in specimens:
            role = row["role"]
            self.assertEqual(row["font_path"], profile["_runtime"]["fonts"][role])
            self.assertEqual(sha(row["font_path"]), row["font_sha256"])
            x, y, width, height = row["box"]
            self.assertLessEqual(x + width, board.width)
            self.assertLessEqual(y + height, board.height)
            self.assertTrue(row["words"])
            self.assertEqual(row["text"].split(), [word["text"] for word in row["words"]])
            extrema = board.crop((x, y, x + width, y + height)).getextrema()
            self.assertTrue(any(hi - lo > 40 for lo, hi in extrema))
        self.assertEqual(len(report["components"]), 12)

    def test_schema_rejects_partial_roles_and_changed_guidance(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("Optional independent Draft 2020-12 checker unavailable; production uses the local validator")
        validator = jsonschema.Draft202012Validator(SCHEMA)
        jsonschema.Draft202012Validator.check_schema(SCHEMA)
        profile = read_json(self.paths["northvale"])
        validator.validate(profile)
        validator.validate(read_json(self.old))
        partial = deepcopy(profile)
        del partial["fonts"]["headline_sans"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(partial)
        old = read_json(self.old)
        old["fonts"]["headline_sans"] = profile["fonts"]["headline_sans"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(old)
        profile["collage_typography"]["roles"]["headline_sans"]["size_ranges_px"]["headline"] = [1, 2]
        self.assertTrue(schema_errors(profile))
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(profile)

    def test_non_ofl_local_face_is_not_automatically_selected_as_a_fallback(self):
        record = self.base["fonts"]["open-sans-condensed-bold"]
        with self.assertRaisesRegex(ValueError, "OFL-1.1"):
            check_font_record(record, DEFAULT_CATALOG.parent, "condensed_impact_caps", fallback=True)
        self.assertEqual(check_font_record(record, DEFAULT_CATALOG.parent, "condensed_impact_caps")["family"], "Open Sans Condensed")

    def test_no_silent_substitution_when_altered_font_claims_look_valid(self):
        path, profile = self.copied()
        role = "typewriter_mono"
        record = profile["fonts"][role]
        other = profile["fonts"]["text"]
        target = path.parent / record["path"]
        target.write_bytes((path.parent / other["path"]).read_bytes())
        record["sha256"] = sha(target)
        decision = profile["source_resolution"]["collage_font_resolution"][role]
        decision["selected_sha256"] = record["sha256"]
        for row in profile["source_resolution"]["font_substitutions"]:
            if row["role"] == role:
                row["selected_sha256"] = record["sha256"]
        report = validate_profile(profile, path.parent)
        self.assertFalse(report["passed"])
        self.assertTrue(any("actual supplied file" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
