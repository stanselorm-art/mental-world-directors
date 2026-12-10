"""Actual tactile pixels, source integrity, physical apertures and brand treatment."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0, str(SCRIPTS))
import tactile_props as props
from asset_manifest import file_sha256
from build_look_profile import build_profile
from look_profile import load_profile
from compositor.collage_looks import PRE_GRADE_MARKER, pregrade_asset
from compositor.renderer import composite, premultiply, unpremultiply


def source_manifest(root, path, *, name="photo", status="owned", source_kind="owned"):
    evidence = root/(name+"-rights.txt")
    evidence.write_text("Original local synthetic verification artwork; derivative project use is authorized.\n")
    rights = {"status": status, "license": "LicenseRef-Original-Fixture", "attribution": "Original local fixture",
              "allows_derivatives": True, "allows_commercial": True,
              "evidence_path": evidence.name, "evidence_sha256": file_sha256(evidence)}
    if status == "owned":
        rights["owned_declaration"] = "The fixture author owns and authorizes this exact synthetic input."
    manifest = root/(name+"-manifest.json")
    manifest.write_text(json.dumps({"schema": "mental-world-assets/1", "project_use": "commercial", "assets": [
        {"id": name, "kind": "photo", "path": path.name, "sha256": file_sha256(path),
         "source": {"kind": source_kind, "creator": "Local fixture author", "locator": "Original local test input"},
         "rights": rights}]}))
    return {"manifest": str(manifest), "asset_id": name}


def write_profile(root, brand, preset, *, eras=None):
    original = ROOT/"examples/documentary-demo/brands"/brand
    kit = json.loads((original/"brand_kit.json").read_text())
    if preset:
        kit["look_preset"] = preset
    if eras:
        kit["era_split"] = {"chapters": eras}
    directory = root/"kit"
    directory.mkdir(parents=True)
    for key in ("path", "license_path"):
        relative = kit["logo"][key]
        (directory/relative).write_bytes((original/relative).read_bytes())
    path = directory/"brand_kit.json"
    path.write_text(json.dumps(kit))
    output = root/"look/look_profile.json"
    build_profile(path, output=output, project_bpm=kit["sound"]["bpm"])
    return load_profile(output)


def complete_jobs(photo_source, diagram_source):
    return [
        {"id": "photo-card", "kind": "polaroid", "size": [400, 480], "source": photo_source,
         "caption": "An original study", "tag": "ILLUSTRATIVE MATERIAL"},
        {"id": "sheets", "kind": "stopmotion_sheets", "size": [384, 512], "topic": "Invented delivery notes"},
        {"id": "frame", "kind": "museum_frame", "size": [320, 240]},
        {"id": "ribbons", "kind": "sculptural_ribbon", "size": [384, 216]},
        *[{"id": variant, "kind": "occluder_window", "variant": variant, "size": [256, 320]}
          for variant in ("mailbox", "safe", "bin", "folder", "silo")],
        {"id": "crumple", "kind": "crumple_sprites", "size": [256, 256], "states": 5},
        *[{"id": kind, "kind": "texture", "texture": kind, "size": [128, 128]}
          for kind in ("matte_paper", "chalk_dust", "halftone")],
        {"id": "diagrams", "kind": "diagram_variants", "size": [200, 160], "source": diagram_source}]


class TactilePropsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory(prefix="tactile-rebuilt-suite-")
        cls.addClassCleanup(cls.shared.cleanup)
        cls.root = Path(cls.shared.name)
        cls.profiles = {
            "northvale": write_profile(cls.root/"northvale", "northvale", "parchment_scrapbook"),
            "voltcrate": write_profile(cls.root/"voltcrate", "voltcrate", "archival_crt"),
            "legacy": write_profile(cls.root/"legacy", "northvale", None)}
        yy, xx = np.mgrid[:120, :160]
        photo = np.stack((40+xx, 30+yy, 70+(xx+yy)%90), axis=-1).astype(np.uint8)
        cls.photo = cls.root/"photo.png"
        Image.fromarray(photo, "RGB").save(cls.photo)
        cls.source = source_manifest(cls.root, cls.photo)
        diagram = Image.new("RGBA", (200, 160), "white")
        draw = ImageDraw.Draw(diagram)
        draw.rectangle([25, 30, 165, 130], outline="black", width=3)
        draw.ellipse([63, 55, 123, 115], outline="black", width=3)
        draw.line([(0, 80), (199, 80)], fill="black", width=2)
        cls.diagram = cls.root/"diagram.png"
        diagram.save(cls.diagram)
        cls.diagram_source = source_manifest(cls.root, cls.diagram, name="diagram",
            status="public_domain", source_kind="public_domain_archive")
        cls.jobs = complete_jobs(cls.source, cls.diagram_source)
        cls.output = cls.root/"complete"
        cls.report = props.build_props(cls.profiles["northvale"], cls.output, cls.jobs, seed=771)
        cls.rows = {row["id"]: row for row in cls.report["jobs"]}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="tactile-rebuilt-case-")
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def raster(self, ident, role):
        item = next(row for row in self.rows[ident]["outputs"] if row["role"] == role)
        with Image.open(self.output/item["path"]) as opened:
            return opened.copy()

    def test_all_families_make_actual_hash_bound_outputs_without_visual_approval(self):
        self.assertEqual({row["kind"] for row in self.report["jobs"]}, set(props.KINDS))
        self.assertEqual(self.report["status"], "generated_review_required")
        self.assertIsNone(self.report["quality_pass"])
        self.assertEqual(self.report["manual_review"], "not_performed")
        for job in self.report["jobs"]:
            self.assertEqual(job["gate1"], "unreviewed")
            for item in job["outputs"]:
                path = self.output/item["path"]
                self.assertEqual(file_sha256(path), item["sha256"])
                with Image.open(path) as opened:
                    self.assertEqual(list(opened.size), job["size"])
                    self.assertEqual(opened.mode, item["mode"])
                    if opened.mode == "RGBA":
                        self.assertGreater(float(np.asarray(opened)[..., :3].std()), 1)
                        again, receipt = pregrade_asset(opened.convert("RGBA"), self.profiles["northvale"])
                        self.assertEqual(again.tobytes(), opened.tobytes())
                        self.assertEqual(receipt["application"], "already_applied")
        self.assertEqual((self.output/"UPSTREAM_LICENSE.txt").read_bytes(),
                         (ROOT/"third_party/documentary-collage-motion/LICENSE").read_bytes())

    def test_polaroid_retains_original_bytes_and_complete_exact_brand_type(self):
        meta = self.rows["photo-card"]["geometry_and_provenance"]
        self.assertEqual((self.output/meta["source"]["original"]["path"]).read_bytes(), self.photo.read_bytes())
        self.assertEqual(meta["captions"][1]["text"], "An original study")
        self.assertEqual(meta["captions"][1]["font_sha256"], self.profiles["northvale"]["fonts"]["display"]["sha256"])
        self.assertFalse(meta["source_cropped"])
        x, y, w, h = meta["photo_box"]
        image = np.asarray(self.raster("photo-card", "polaroid"))
        self.assertGreater(float(image[y:y+h, x:x+w, :3].std()), 15)
        self.assertGreater(float(image[-60:, :, :3].std()), 20)
        treatments = self.rows["photo-card"]["outputs"][0]["pregrade"]["composition_treatments"]
        self.assertEqual(treatments[1]["role"], "authorized_source")

    def test_four_rotated_sheets_are_distinct_and_have_no_transparent_rotation_corners(self):
        row = self.rows["sheets"]
        self.assertEqual(len(row["outputs"]), 4)
        meta = row["geometry_and_provenance"]["sheets"]
        self.assertEqual([r["style"] for r in meta], ["broadsheet", "ledger", "broadsheet", "ledger"])
        self.assertEqual([r["rotation_degrees"] > 0 for r in meta], [False, True, False, True])
        self.assertEqual(len({r["sha256"] for r in row["outputs"]}), 4)
        self.assertEqual(len({r["masthead"] for r in meta}), 4)
        for entry, output in zip(meta, row["outputs"]):
            self.assertTrue(entry["illustrative"])
            self.assertFalse(entry["real_publication"])
            self.assertTrue("FICTIONAL" in entry["masthead"] or "ILLUSTRATIVE" in entry["masthead"])
            with Image.open(self.output/output["path"]) as image:
                self.assertEqual(image.getchannel("A").getextrema(), (255, 255))
                corners = np.asarray(image)[[0, 0, -1, -1], [0, -1, 0, -1], :3]
                self.assertTrue(np.all(corners.sum(axis=1) > 40))

    def test_museum_frame_has_hollow_pixels_lit_moulding_mount_fillet_and_mitres(self):
        image = np.asarray(self.raster("frame", "frame"))
        aperture = np.asarray(self.raster("frame", "aperture_mask")) > 0
        self.assertTrue(np.all(image[aperture, 3] == 0))
        self.assertTrue(np.all(image[~aperture, 3] == 255))
        meta = self.rows["frame"]["geometry_and_provenance"]
        self.assertGreater(meta["mitre_pixels"], 20)
        self.assertTrue(all(value > 0 for value in meta["edge_sectors"]))
        border = meta["border_px"]
        luma = image[:border, 60:250, :3].astype(float)@np.array([.2126, .7152, .0722])
        self.assertGreater(float(np.ptp(luma)), 10)
        at = max(3, border//2)
        self.assertLess(float(image[at, at, :3].mean()), float(image[at, at+4, :3].mean()))
        self.assertGreater(float(np.abs(image[2, 160, :3].astype(int)-image[-3, 160, :3]).mean()), 1)

    def test_ribbons_have_curved_silhouettes_specular_variation_and_nonzero_ao(self):
        for index in range(1, 4):
            shell = np.asarray(self.raster("ribbons", f"shell_{index:02d}"))
            ao = np.asarray(self.raster("ribbons", f"ao_{index:02d}"))
            self.assertGreater(int(ao.max()), 0)
            self.assertTrue(np.any(shell[..., 3] == 0))
            self.assertTrue(np.any(shell[..., 3] == 255))
            bounds = [np.flatnonzero(shell[:, x, 3] > 0)[0] for x in range(0, shell.shape[1], 32) if np.any(shell[:, x, 3])]
            self.assertGreater(max(bounds)-min(bounds), 15)
            self.assertGreater(float(np.ptp(shell[shell[..., 3] == 255, :3])), 10)
        self.assertEqual(self.raster("ribbons", "background").getchannel("A").getextrema(), (255, 255))

    def test_all_five_occluders_reveal_an_object_in_the_opening_and_hide_it_at_landing(self):
        for name in ("mailbox", "safe", "bin", "folder", "silo"):
            with self.subTest(variant=name):
                back, front = self.raster(name, "prop_back"), self.raster(name, "prop_front")
                hole = np.asarray(self.raster(name, "opening_mask")) > 0
                self.assertTrue(np.all(np.asarray(front)[hole, 3] == 0))
                self.assertTrue(np.all(np.asarray(back)[hole, 3] == 255))
                meta = self.rows[name]["geometry_and_provenance"]
                visible = []
                for key in ("opening_box", "landing_box"):
                    x, y, w, h = meta[key]
                    moving = Image.new("RGBA", back.size)
                    ImageDraw.Draw(moving).ellipse([x+1, y+1, x+w-2, y+h-2], fill=(255, 0, 255, 255))
                    actual = Image.alpha_composite(Image.alpha_composite(back, moving), front)
                    visible.append(actual.getpixel((x+w//2, y+h//2)))
                self.assertEqual(visible[0], (255, 0, 255, 255))
                self.assertNotEqual(visible[1], (255, 0, 255, 255))
                self.assertGreater(meta["landing_box"][1], meta["opening_box"][1]+meta["opening_box"][3])

    def test_five_crumple_states_compact_and_gain_actual_crease_relief(self):
        meta = self.rows["crumple"]["geometry_and_provenance"]
        areas = [r["visible_area_pixels"] for r in meta["states"]]
        self.assertEqual(len(areas), 5)
        self.assertTrue(all(a > b for a, b in zip(areas, areas[1:])))
        images = [self.raster("crumple", f"state_{n:02d}") for n in range(1, 6)]
        self.assertEqual(len({image.tobytes() for image in images}), 5)
        self.assertEqual(self.raster("crumple", "crease_01").getextrema(), (0, 0))
        self.assertGreater(self.raster("crumple", "crease_05").getextrema()[1], 200)
        last = np.asarray(images[-1])
        alpha = last[..., 3] > 128
        self.assertGreater(float(last[alpha, :3].std()), 12)
        self.assertLess(np.count_nonzero(alpha), areas[0]*.55)

    def test_four_state_source_crumple_preserves_alpha_as_paper_and_original_aspect(self):
        image = self.work/"transparent.png"
        original = Image.new("RGBA", (120, 60), (0, 0, 0, 0))
        ImageDraw.Draw(original).rectangle([40, 15, 79, 44], fill=(35, 85, 60, 255))
        original.save(image)
        result = props.build_props(self.profiles["northvale"], self.work/"folds",
            [{"id": "folds", "kind": "crumple_sprites", "size": [128, 128], "states": 4,
              "source": source_manifest(self.work, image)}])
        row = result["jobs"][0]
        self.assertEqual(row["geometry_and_provenance"]["source_box"], [0, 32, 128, 64])
        record = next(r for r in row["outputs"] if r["role"] == "state_01")
        with Image.open(self.work/"folds"/record["path"]) as raster:
            self.assertGreater(np.asarray(raster)[40, 35, :3].mean(), 160)
            self.assertLess(np.asarray(raster)[64, 64, :3].mean(), 100)
            self.assertEqual(raster.getpixel((35, 40))[3], 255)
        self.assertEqual(record["pregrade"]["composition_treatments"][1]["role"], "authorized_source")

    def test_voronoi_is_never_used_for_flat_materials(self):
        with patch.object(props, "_voronoi_creases", side_effect=AssertionError("Voronoi used outside a crumple")):
            result = props.build_props(self.profiles["northvale"], self.work/"no-cells",
                [{"id": "paper", "kind": "texture", "size": [96, 96]},
                 {"id": "dust", "kind": "texture", "texture": "chalk_dust", "size": [96, 96]},
                 {"id": "frame", "kind": "museum_frame", "size": [96, 96]},
                 {"id": "ribbon", "kind": "sculptural_ribbon", "size": [96, 64]}])
        self.assertEqual(len(result["jobs"]), 4)

    def test_halftone_is_exact_five_pixel_period_correct_opacity_and_actual_multiply(self):
        overlay = self.raster("halftone", "halftone")
        alpha = np.asarray(overlay.getchannel("A"))
        np.testing.assert_array_equal(alpha[:, 5:], alpha[:, :-5])
        np.testing.assert_array_equal(alpha[5:], alpha[:-5])
        self.assertEqual(int(alpha.max()), round(.22*255))
        self.assertEqual(self.rows["halftone"]["geometry_and_provenance"]["blend_mode"], "multiply")
        background = Image.new("RGBA", overlay.size, (200, 170, 140, 255))
        actual = unpremultiply(composite(premultiply(background), premultiply(overlay), "multiply"))
        self.assertTrue(np.all(np.asarray(actual)[..., :3] <= np.asarray(background)[..., :3]))
        self.assertTrue(np.any(np.asarray(actual)[..., :3] < np.asarray(background)[..., :3]))
        for opacity in (.19, .25):
            with self.assertRaisesRegex(ValueError, "opacity"):
                props.build_props(self.profiles["northvale"], self.work/str(opacity),
                    [{"id": "dots", "kind": "texture", "texture": "halftone", "opacity": opacity}])

    def test_three_diagram_variants_keep_authorized_source_structure_and_proof(self):
        meta = self.rows["diagrams"]["geometry_and_provenance"]
        self.assertEqual((self.output/meta["source"]["original"]["path"]).read_bytes(), self.diagram.read_bytes())
        self.assertEqual(len(meta["variants"]), 3)
        paper = np.asarray(self.raster("diagrams", "ink_on_parchment"))
        chalk = np.asarray(self.raster("diagrams", "chalk_on_board"))
        faint = np.asarray(self.raster("diagrams", "faint_ink_overlay"))
        self.assertLess(paper[80, 40, :3].mean(), paper[20, 40, :3].mean())
        self.assertGreater(chalk[80, 40, :3].mean(), chalk[20, 40, :3].mean())
        self.assertGreater(faint[80, 40, 3], 0)
        self.assertEqual(faint[20, 40, 3], 0)
        self.assertEqual(faint[..., 3].max(), round(.22*255))
        for evidence in meta["source"]["rights_evidence"]:
            self.assertEqual(file_sha256(self.output/evidence["path"]), evidence["sha256"])

    def test_unapproved_diagram_rights_and_changed_source_bytes_fail(self):
        image = self.work/"diagram.png"
        image.write_bytes(self.diagram.read_bytes())
        source = source_manifest(self.work, image, source_kind="commercial_archive", status="licensed")
        with self.assertRaisesRegex(ValueError, "user-supplied.*public-domain"):
            props.build_props(self.profiles["northvale"], self.work/"unapproved",
                [{"id": "diagram", "kind": "diagram_variants", "source": source}])
        image.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "hash changed"):
            props.build_props(self.profiles["northvale"], self.work/"changed",
                [{"id": "card", "kind": "polaroid", "caption": "Actual copy", "source": source}])
        self.assertFalse((self.work/"changed").exists())

    def test_same_seed_repeats_bytes_while_actual_brand_changes_pixels_and_fonts(self):
        jobs = [{"id": "frame", "kind": "museum_frame", "size": [128, 128]},
                {"id": "paper", "kind": "texture", "size": [96, 96]}]
        results = [props.build_props(self.profiles[brand], self.work/name, jobs, seed=61)
                   for name, brand in (("first", "northvale"), ("repeat", "northvale"), ("other", "voltcrate"))]
        identity = lambda value: [entry["sha256"] for job in value["jobs"] for entry in job["outputs"] if entry["mode"] == "RGBA"]
        self.assertEqual(identity(results[0]), identity(results[1]))
        self.assertNotEqual(identity(results[0]), identity(results[2]))
        self.assertNotEqual(self.profiles["northvale"]["fonts"]["display"]["sha256"], self.profiles["voltcrate"]["fonts"]["display"]["sha256"])

    def marked_source(self):
        with Image.open(self.photo) as opened:
            prepared, receipt = pregrade_asset(opened.convert("RGBA"), self.profiles["voltcrate"])
        image = self.work/"prepared.png"
        metadata = PngInfo()
        metadata.add_text(PRE_GRADE_MARKER, prepared.info[PRE_GRADE_MARKER])
        prepared.save(image, pnginfo=metadata)
        return source_manifest(self.work, image), receipt

    def test_different_existing_treatment_needs_explicit_preservation_and_stays_recorded(self):
        source, old = self.marked_source()
        job = {"id": "preserved", "kind": "polaroid", "size": [400, 480], "caption": "Original treatment", "source": source}
        for brand in ("northvale", "legacy"):
            with self.assertRaisesRegex(ValueError, "different grade/chapter"):
                props.build_props(self.profiles[brand], self.work/(brand+"-blocked"), [job])
        job["source"].update(pregrade_policy="preserve_existing", pregrade_reason="The archival plate keeps its actual original preparation")
        for brand in ("northvale", "legacy"):
            result = props.build_props(self.profiles[brand], self.work/brand, [job])
            receipt = result["jobs"][0]["outputs"][0]["pregrade"]
            source_receipt = receipt["composition_treatments"][1]["receipt"]
            self.assertEqual(source_receipt["grade_identity"], old["grade_identity"])
            self.assertEqual(source_receipt["application"], "preserved_existing_treatment")

    def test_forged_pregrade_marker_is_rejected_before_derivative_work(self):
        source, _ = self.marked_source()
        image = self.work/"prepared.png"
        with Image.open(image) as opened:
            edited = opened.convert("RGBA")
        metadata = PngInfo()
        metadata.add_text(PRE_GRADE_MARKER, edited.info[PRE_GRADE_MARKER])
        edited.putpixel((3, 3), (255, 0, 0, 255))
        edited.save(image, pnginfo=metadata)
        source = source_manifest(self.work, image)
        with self.assertRaisesRegex(ValueError, "actual decoded source pixels"):
            props.build_props(self.profiles["northvale"], self.work/"forged",
                [{"id": "card", "kind": "polaroid", "caption": "Actual source", "source": source}])
        self.assertFalse((self.work/"forged").exists())

    def test_source_is_revalidated_after_generation_before_publication(self):
        image = self.work/"original.png"
        image.write_bytes(self.photo.read_bytes())
        source = source_manifest(self.work, image)
        original_generator = props._GENERATORS["polaroid"]
        def changing(*args):
            result = original_generator(*args)
            image.write_bytes(b"changed during generation")
            return result
        with patch.dict(props._GENERATORS, {"polaroid": changing}), self.assertRaisesRegex(ValueError, "hash changed"):
            props.build_props(self.profiles["northvale"], self.work/"race",
                [{"id": "card", "kind": "polaroid", "caption": "Exact source", "source": source}])
        self.assertFalse((self.work/"race").exists())

    def test_era_requires_actual_chapter_and_records_its_own_grade(self):
        profile = write_profile(self.work/"era", "northvale", "era_split", eras=[
            {"id": "archive", "start_frame": 0, "preset": "archival_crt", "boundary": None},
            {"id": "present", "start_frame": 30, "preset": "parchment_scrapbook",
             "boundary": {"from": "S1", "to": "S2", "motivation": "Historical evidence becomes a current illustrative study"}}])
        jobs = [{"id": "paper", "kind": "texture", "size": [64, 64]}]
        with self.assertRaisesRegex(ValueError, "actual authored era chapter"):
            props.build_props(profile, self.work/"missing-era", jobs)
        report = props.build_props(profile, self.work/"present", jobs, chapter="present")
        self.assertEqual(report["look_profile"]["chapter"], "present")
        self.assertEqual(report["jobs"][0]["outputs"][0]["pregrade"]["chapter_id"], "present")

    def test_all_planned_jobs_complete_without_an_image_count_cap(self):
        jobs = [{"id": f"paper-{n}", "kind": "texture", "size": [32, 32]} for n in range(29)]
        result = props.build_props(self.profiles["northvale"], self.work/"many", jobs)
        self.assertEqual(len(result["jobs"]), len(jobs))
        self.assertTrue(all((self.work/"many"/row["outputs"][0]["path"]).is_file() for row in result["jobs"]))

    def test_invalid_states_brand_constants_and_existing_outputs_fail(self):
        with self.assertRaisesRegex(ValueError, "exists"):
            props.build_props(self.profiles["northvale"], self.output, self.jobs)
        for states in (3, 6, True):
            with self.assertRaisesRegex(ValueError, "exactly 4 or 5"):
                props.build_props(self.profiles["northvale"], self.work/str(states),
                    [{"id": "folds", "kind": "crumple_sprites", "states": states}])
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            props.build_props(self.profiles["northvale"], self.work/"color",
                [{"id": "frame", "kind": "museum_frame", "color": "#FF0000"}])

    def test_cli_works_with_optional_heavy_modules_blocked(self):
        spec = self.work/"jobs.json"
        spec.write_text(json.dumps([{"id": "paper", "kind": "texture", "size": [64, 64]}]))
        arguments = ["--profile", self.profiles["northvale"]["_runtime"]["profile_path"],
                     "--spec", str(spec), "--out", str(self.work/"cli")]
        code = "\n".join([
            "import sys,importlib.abc", "class NoHeavy(importlib.abc.MetaPathFinder):",
            "    def find_spec(self,fullname,path=None,target=None):",
            "        if fullname.split('.')[0] in {'cv2','scipy','skimage','rembg','onnxruntime','requests'}: raise AssertionError('Unexpected optional dependency: '+fullname)",
            "sys.meta_path.insert(0,NoHeavy())", "sys.path.insert(0,"+repr(str(SCRIPTS))+")",
            "import tactile_props", "raise SystemExit(tactile_props.main("+repr(arguments)+"))"])
        result = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "generated_review_required")


if __name__ == "__main__":
    unittest.main()
