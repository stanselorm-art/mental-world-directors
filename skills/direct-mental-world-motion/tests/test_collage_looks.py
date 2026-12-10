"""Measured preset pixels, saved LUTs and source-pregrade identities.

These are technical checks, not a visual acceptance or playback score.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from compositor.collage_looks import (PRESETS, PRE_GRADE_MARKER,
    apply_preset_material, grade_identity, optical_prepass, paper_finish,
    pregrade_asset, preset_bundle, profile_at_frame, profile_for_chapter,
    resolved_collage_settings, stamp_pregrade)
from compositor.finishing import DEFAULT_FINISHING, finish_frame, numeric_grade
from make_brand_grade import (apply_cube, derive_grade, generate_grade,
                             read_cube, verify_asset_pregrade, verify_grade)


def kit(name):
    return json.loads((ROOT / "examples/documentary-demo/brands" / name / "brand_kit.json").read_text())


def profile(preset="parchment_scrapbook", brand="northvale"):
    palette = kit(brand)["palette"]
    bundle = preset_bundle(preset, palette)
    grade = derive_grade(palette, preset=preset)
    return {"look_preset": preset, "palette": palette, "textures": bundle["textures"],
            "finishing": {**deepcopy(DEFAULT_FINISHING), **bundle["finishing"], "grade": grade["parameters"]},
            "grade": grade, "preset_calibration": bundle["preset_calibration"],
            "_runtime": {"sha256": "a"*64}}


def pixels(size=(63, 47)):
    x, y = np.meshgrid(np.arange(size[0]), np.arange(size[1]))
    return Image.fromarray(np.stack(((x*13+y*7)%256, (x*3+y*17)%256,
                                    (x*19+y*5)%256), axis=-1).astype(np.uint8), "RGB")


def material(preset, image, *, brand="northvale", **layer):
    return apply_preset_material(image, profile(preset, brand),
        layer={"id": "actual-source", "kind": "texture", "role": "background", **layer}, frame=0, seed=29)


class CollageLookTests(unittest.TestCase):
    def test_legacy_pixels_and_grade_record_match_pre_collage_golden(self):
        settings = {"grade": {"lift": [.01, -.005, .008], "gamma": [1.02, .99, 1.01],
                               "gain": [1.01, .98, 1.]}, "aberration_px": .7}
        actual = finish_frame(pixels(), settings, frame=13, seed=27)
        self.assertEqual(hashlib.sha256(actual.tobytes()).hexdigest(),
                         "ddf378bf8791bcbd105cfa67956b7ea2aca6ad8990a8bd7c13bf6c2765a1395e")
        record = derive_grade(kit("northvale")["palette"])
        # e9aef4c before collage. BLAS implementations vary in the last
        # floating-point digits of Delta E. Retain all fields and 9 decimals.
        def canonical_numbers(value):
            if isinstance(value, dict):
                return {k: canonical_numbers(v) for k, v in value.items()}
            if isinstance(value, list):
                return [canonical_numbers(v) for v in value]
            return round(value, 9) if isinstance(value, float) else value
        canonical = json.dumps(canonical_numbers(record), sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(),
                         "2040afeb267f46408d87392ddd6a2dad3f6b63cc354bc1a6ad63634976323182")
        self.assertNotIn("soft_contrast", record["options"])
        self.assertNotIn("collage", DEFAULT_FINISHING)

    def test_soft_curve_has_real_s_shape_and_normalized_endpoints(self):
        ramp = np.repeat(np.linspace(0, 1, 1001)[:, None], 3, axis=1)
        out = numeric_grade(ramp, {"soft_contrast": 1.12})[:, 0]
        np.testing.assert_array_equal(out[[0, 500, 1000]], [0, .5, 1])
        self.assertTrue(np.all(np.diff(out) > 0))
        self.assertLess(out[250], .25)
        self.assertGreater(out[750], .75)
        np.testing.assert_allclose(out, 1-out[::-1], atol=1e-7)
        np.testing.assert_array_equal(numeric_grade(ramp), numeric_grade(ramp, {"soft_contrast": 1}))
        self.assertAlmostEqual(float((out[501]-out[499])/.002), 1.12, places=3)
        for value in (True, float("nan"), .79, 1.26):
            with self.subTest(value=value), self.assertRaises(ValueError):
                numeric_grade(ramp, {"soft_contrast": value})

    def test_soft_curve_is_explicit_and_attenuates_with_complete_intent(self):
        palette = kit("northvale")["palette"]
        bundle = preset_bundle("parchment_scrapbook", palette)
        self.assertEqual(bundle["grade_options"]["contrast"], 1)
        record = derive_grade(palette, preset="parchment_scrapbook")
        self.assertEqual(record["options"]["soft_contrast"], 1.12)
        self.assertAlmostEqual(record["parameters"]["soft_contrast"],
                               1+.12*record["applied_strength"])
        overridden = derive_grade(palette, {"soft_contrast": 1.06}, preset="parchment_scrapbook")
        self.assertEqual(overridden["options"]["soft_contrast"], 1.06)
        zero = derive_grade(palette, {"strength": 0}, preset="parchment_scrapbook")
        np.testing.assert_array_equal(numeric_grade(np.array([[.1, .4, .8]]), zero["parameters"]),
                                      np.array([[.1, .4, .8]], dtype=np.float32))
        self.assertTrue(any(row["path"] == "grade.parameters.soft_contrast" for row in record["adjustments"]))

    def test_every_concrete_preset_records_clamps_and_uses_the_actual_brand(self):
        for name in PRESETS:
            if name == "era_split": continue
            for brand in ("northvale", "voltcrate"):
                with self.subTest(preset=name, brand=brand):
                    palette = kit(brand)["palette"]
                    bundle = preset_bundle(name, palette)
                    finish = bundle["finishing"]
                    self.assertEqual(finish["halation"]["color"], palette["paper"])
                    self.assertLessEqual(finish["aberration_px"], 1.5)
                    self.assertTrue(.8 <= finish["bloom"]["threshold"] <= .9)
                    self.assertTrue(.1 <= finish["vignette"]["strength"] <= .25)
                    self.assertTrue(.005 <= finish["grain"]["strength"] <= .02)
                    self.assertEqual(bundle["cadence"], "smooth")
                    self.assertEqual(bundle["preset_calibration"]["source"]["commit"],
                                     "c2c32f4f26680fad736008cfea066403c24473c7")
        crt = preset_bundle("archival_crt", kit("voltcrate")["palette"])
        rows = {row["path"]: row for row in crt["preset_calibration"]["values"]}
        self.assertEqual((rows["/finishing/aberration_px"]["requested"],
                          rows["/finishing/aberration_px"]["applied"]), (1.7, 1.5))
        self.assertLess(rows["/finishing/bloom/threshold"]["requested"], .8)
        with self.assertRaisesRegex(ValueError, "chapters"):
            preset_bundle("era_split", kit("northvale")["palette"])

    def test_real_luts_protect_two_brands_after_actual_quantized_asset_pregrade(self):
        with tempfile.TemporaryDirectory(prefix="collage-grade-pixels-") as temp:
            for brand in ("northvale", "voltcrate"):
                palette = kit(brand)["palette"]
                # Original source colours remain protected even if not palette roles.
                originals = [*palette.values(), "#2F5391", "#AB7272"]
                rgb = np.array([[int(value[i:i+2], 16) for i in (1, 3, 5)] for value in originals], np.uint8)
                for name in PRESETS:
                    if name == "era_split": continue
                    with self.subTest(brand=brand, preset=name):
                        folder = Path(temp) / brand / name
                        grade = generate_grade(palette, folder, preset=name, brand_colors=originals,
                                               options={"lut_size": 17})
                        actual = verify_asset_pregrade(palette, grade["parameters"], folder / grade["lut_path"],
                            grade["lut_sha256"], blend=grade["asset_pregrade"]["blend"], brand_colors=originals)
                        self.assertEqual(actual, grade["asset_pregrade"]["measurement"])
                        self.assertTrue(actual["passed"])
                        self.assertLessEqual(actual["maximum_delta_e"], 6)
                        self.assertTrue(verify_grade(palette, grade["parameters"], folder / grade["lut_path"],
                                                    grade["lut_sha256"], brand_colors=originals)["passed"])
                        prepared, receipt = pregrade_asset(Image.fromarray(rgb[None, ...], "RGB"),
                            {"look_preset": name, "grade": grade})
                        numeric = np.rint(np.clip(rgb/255*.82+numeric_grade(rgb/255, grade["parameters"])*.18, 0, 1)*255).astype(np.uint8)
                        np.testing.assert_array_equal(np.asarray(prepared)[0, :, :3], numeric)
                        self.assertEqual(receipt["lut_sha256"], grade["lut_sha256"])
                        cube = read_cube(folder / grade["lut_path"], grade["lut_sha256"])
                        actual_master = apply_cube(numeric/255, cube)
                        patches = {row["source_hex"]: row for row in actual["lut_drift"]["patches"]}
                        for source, value in zip(originals, actual_master):
                            hex_value = "#"+"".join(f"{n:02X}" for n in np.rint(value*255).astype(np.uint8))
                            self.assertEqual(hex_value, patches[source]["after"])
                        changed = deepcopy(grade["parameters"]); changed["gain"][0] *= .9
                        self.assertFalse(verify_asset_pregrade(palette, changed, folder / grade["lut_path"],
                                                              grade["lut_sha256"])["lut_matches_parameters"])

    def test_crt_scanline_frequency_is_soft_and_preview_is_area_integrated(self):
        cfg = {"scanlines": {"cycles_per_height": 238, "depth": .132}}
        full = optical_prepass(np.ones((1280, 12, 3), np.float32), cfg, scale=1, edge_fringe=0)
        signal = full[:, 0, 0]
        self.assertEqual(int(np.argmax(np.abs(np.fft.rfft(signal-signal.mean())))), 238)
        self.assertGreater(float(signal.min()), .86)
        self.assertLess(float(signal.max()), 1)
        preview = optical_prepass(np.ones((128, 12, 3), np.float32), cfg, scale=.1, edge_fringe=0)
        self.assertLess(float(np.ptp(preview)), float(np.ptp(full))*.15)
        self.assertAlmostEqual(float(preview.mean()), float(full.mean()), places=6)

    def test_crt_fringe_moves_red_left_blue_right_and_scales_native_pixels(self):
        source = np.zeros((41, 101, 3), np.float32); source[:, 50] = 1
        cfg = {"fringe_center_px": .55}
        def centre(channel):
            return float(np.dot(np.arange(101), channel)/channel.sum())
        full = optical_prepass(source, cfg, scale=1, edge_fringe=1.5)
        small = optical_prepass(source, cfg, scale=.5, edge_fringe=1.5)
        self.assertLess(centre(full[20, :, 0]), 50)
        self.assertGreater(centre(full[20, :, 2]), 50)
        self.assertAlmostEqual(50-centre(small[20, :, 0]), (50-centre(full[20, :, 0]))*.5, places=2)
        self.assertLessEqual(50-centre(full[0, :, 0]), 1.5)
        with self.assertRaisesRegex(ValueError, "Centre fringe"):
            optical_prepass(source, cfg, scale=1, edge_fringe=.1)

    def test_cyanotype_background_remains_dark_and_line_art_is_explicitly_inverted(self):
        dark = Image.new("RGBA", (80, 60), kit("northvale")["palette"]["base"])
        background = material("cyanotype_blueprint", dark)
        inverted = material("cyanotype_blueprint", dark, preset_material="line_art")
        self.assertLess(float(np.asarray(background)[..., :3].mean()), 65)
        self.assertGreater(float(np.asarray(inverted)[..., :3].mean()), 160)
        for size in ((1, 1), (1, 8), (8, 1)):
            with self.subTest(size=size):
                image = Image.new("RGBA", size, (30, 45, 28, 0))
                image.info["test-provenance"] = "retained"
                actual = material("cyanotype_blueprint", image)
                self.assertEqual(actual.getchannel("A").tobytes(), image.getchannel("A").tobytes())
                self.assertEqual(actual.info["test-provenance"], "retained")

    def test_newsprint_dark_ground_preserves_legibility_and_full_image_print_is_explicit(self):
        palette = kit("northvale")["palette"]
        source = Image.new("RGBA", (280, 160), palette["base"])
        roles = {"background_role": "base", "ink_role": "ink", "accent_role": "primary_accent"}
        background = material("broadsheet_microfilm", source, material_roles=roles)
        image_print = material("broadsheet_microfilm", source, material_roles=roles, preset_material="line_art")
        actual = np.asarray(background)[..., :3]
        self.assertLess(int(actual.max()), 70)
        self.assertGreater(float(np.asarray(image_print)[..., :3].mean()), float(actual.mean())+30)
        self.assertGreater(float(actual.std()), 0)
        from look_profile import contrast_ratio
        brightest = actual.reshape(-1, 3).max(axis=0)
        hex_value = "#"+"".join(f"{n:02X}" for n in brightest)
        self.assertGreaterEqual(contrast_ratio(palette["ink"], hex_value), 7)
        self.assertEqual(background.info["collage_material"]["palette_roles"], roles)
        for bad in ({"strength": 1}, {"background_role": "unavailable"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                material("broadsheet_microfilm", source, material_roles=bad)

    def test_newsprint_highlighter_only_multiplies_authored_region(self):
        source = Image.new("RGBA", (100, 80), kit("northvale")["palette"]["paper"])
        plain = np.asarray(material("broadsheet_microfilm", source))
        highlighted = np.asarray(material("broadsheet_microfilm", source, highlight_regions=[[.2, .25, .4, .5]]))
        np.testing.assert_array_equal(plain[:20], highlighted[:20])
        np.testing.assert_array_equal(plain[60:], highlighted[60:])
        self.assertTrue(np.any(plain[20:60, 20:60, :3] != highlighted[20:60, 20:60, :3]))
        self.assertTrue(np.all(highlighted[20:60, 20:60, :3] <= plain[20:60, 20:60, :3]))
        with self.assertRaises(ValueError):
            material("broadsheet_microfilm", source, highlight_regions=[[.9, .2, .4, .2]])

    def test_telemetry_uses_actual_brand_roles_without_repainting_foreground_or_logos(self):
        image = pixels((140, 90)).convert("RGBA")
        first = material("war_room_telemetry", image)
        second = material("war_room_telemetry", image, brand="voltcrate")
        self.assertNotEqual(first.tobytes(), second.tobytes())
        self.assertEqual(material("war_room_telemetry", image, role="foreground").tobytes(), image.tobytes())
        self.assertEqual(material("war_room_telemetry", image, asset_role="brand_logo").tobytes(), image.tobytes())
        self.assertEqual(first.info["collage_material"]["palette_roles"]["accent_role"], "primary_accent")

    def test_paper_multiply_is_reproducible_neutral_relief_and_needs_profile(self):
        active = profile(); rgb = np.full((75, 90, 3), .5, np.float32)
        cfg = active["finishing"]["collage"]
        result = paper_finish(rgb, cfg, active, seed=7)
        self.assertGreater(float(result.std()), .0001)
        np.testing.assert_array_equal(result, paper_finish(rgb, cfg, active, seed=7))
        np.testing.assert_array_equal(result[..., 0], result[..., 1])
        self.assertLessEqual(float(np.abs(result-rgb).max()), .025)
        with self.assertRaisesRegex(ValueError, "profile"):
            paper_finish(rgb, cfg, None, seed=7)

    def test_actual_preset_finish_requires_profile_and_grain_remains_deterministic(self):
        active = profile("archival_crt")
        with self.assertRaisesRegex(ValueError, "profile"):
            finish_frame(pixels(), active["finishing"], frame=1, seed=3)
        first = finish_frame(pixels(), active["finishing"], frame=1, seed=3, profile=active)
        second = finish_frame(pixels(), active["finishing"], frame=2, seed=3, profile=active)
        self.assertNotEqual(first.tobytes(), second.tobytes())
        self.assertEqual(first.tobytes(), finish_frame(pixels(), active["finishing"], frame=1, seed=3, profile=active).tobytes())

    def test_pregrade_persisted_marker_prevents_double_application_and_detects_tampering(self):
        active = profile(); original = pixels().convert("RGBA")
        prepared, receipt = pregrade_asset(original, active)
        self.assertNotEqual(prepared.tobytes(), original.tobytes())
        metadata = PngInfo(); metadata.add_text(PRE_GRADE_MARKER, prepared.info[PRE_GRADE_MARKER])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "prepared.png"; prepared.save(path, pnginfo=metadata)
            with Image.open(path) as opened: decoded = opened.convert("RGBA")
            again, observed = pregrade_asset(decoded, active)
            self.assertEqual(again.tobytes(), prepared.tobytes())
            self.assertEqual(observed["application"], "already_applied")
            self.assertEqual(observed["grade_identity"], grade_identity(active))
            changed = decoded.copy(); changed.putpixel((0, 0), (255, 0, 0, 255))
            with self.assertRaisesRegex(ValueError, "actual decoded source pixels"):
                pregrade_asset(changed, active)
            marker = json.loads(decoded.info[PRE_GRADE_MARKER]); marker["parameters"]["gain"][0] += .01
            decoded.info[PRE_GRADE_MARKER] = json.dumps(marker)
            with self.assertRaisesRegex(ValueError, "transform identity"):
                pregrade_asset(decoded, active)

    def test_pregrade_keeps_key_colour_alpha_and_explicit_cross_era_treatment(self):
        active = profile(); active["_active_chapter"] = "past"
        image = Image.new("RGBA", (8, 8), (128, 128, 128, 37)); image.putpixel((4, 4), (180, 93, 62, 180))
        prepared, receipt = pregrade_asset(image, active, preserve_neutral_key=True)
        self.assertEqual(prepared.getpixel((0, 0)), (128, 128, 128, 37))
        self.assertEqual(prepared.getpixel((4, 4))[3], 180)
        present = profile("archival_crt"); present["_active_chapter"] = "present"
        with self.assertRaisesRegex(ValueError, "different grade/chapter"):
            pregrade_asset(prepared, present)
        carried, preserved = pregrade_asset(prepared, present, existing="preserve_existing",
                                           reason="The archival document keeps its original paper treatment")
        self.assertEqual(carried.tobytes(), prepared.tobytes())
        self.assertEqual(preserved["grade_identity"], receipt["grade_identity"])
        self.assertEqual(preserved["requested_grade_identity"], grade_identity(present))
        self.assertEqual(preserved["chapter_id"], "past")
        stamped, _ = stamp_pregrade(carried, preserved)
        same, reused = pregrade_asset(stamped, present)
        self.assertEqual(same.tobytes(), prepared.tobytes())
        self.assertEqual(reused["application"], "preserved_existing_treatment")

    def test_chapter_selection_keeps_actual_child_calibration_lut_and_boundary(self):
        past, present = profile("archival_crt"), profile("parchment_scrapbook")
        chapters = []
        for index, child in enumerate((past, present)):
            chapters.append({"id": ("past", "present")[index], "start_frame": index*30,
                "preset": child["look_preset"], **{key: child[key] for key in ("textures", "finishing", "grade", "preset_calibration")},
                "boundary": None if index == 0 else {"from": "A", "to": "B", "motivation": "Archive becomes present evidence"}})
        chapters[1]["grade"]["lut_path"] = "present.cube"
        master = {**past, "look_preset": "era_split", "era_split": {"chapters": chapters},
                  "_runtime": {"root": "/tmp/grade-root", "sha256": "a"*64}}
        scene = {"total_frames": 60, "transitions": [{"from": "A", "to": "B", "cut_frame": 30}]}
        self.assertEqual(profile_at_frame(master, 29, scene)["_active_chapter"], "past")
        actual = profile_at_frame(master, 30, scene)
        self.assertEqual(actual["_runtime"]["lut_path"], "/tmp/grade-root/present.cube")
        self.assertEqual(actual["preset_calibration"]["preset"], "parchment_scrapbook")
        scene["transitions"][0]["cut_frame"] = 31
        with self.assertRaisesRegex(ValueError, "real authored adjacent scene cut"):
            profile_at_frame(master, 30, scene)
        with self.assertRaisesRegex(ValueError, "actual authored era chapter"):
            profile_for_chapter(master, "missing")

    def test_new_settings_reject_unknown_values_and_nonfinite_effects(self):
        for value in ({"unknown": 1}, {"pre_blur_px": float("nan")},
                      {"scanlines": {"depth": .16}}, {"paper_multiply": .19},
                      {"material": {"strength": True}}, {"material": {"kind": "invented"}}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                resolved_collage_settings(value)


if __name__ == "__main__":
    unittest.main()
