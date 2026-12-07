"""Executed grade/LUT checks, including an independent FFmpeg comparison."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from compositor.finishing import brand_drift
from make_brand_grade import (apply_cube, build_grade, derive_grade, generate_grade,
                             read_cube, verify_grade)


PALETTE = {"base": "#07382F", "ink": "#F2EAD6", "primary_accent": "#D1AE59",
           "secondary_accent": "#1D7769", "warning": "#C95A4B", "paper": "#E8DCC2",
           "paper_ink": "#17352D", "accent_ink": "#101C17"}
FONT = SCRIPTS / "compositor/examples/assets/DejaVuSans.ttf"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def affine_cube(path):
    # Independent, hand-written red-fastest fixture. Transform:
    # R'=0.7R, G'=0.1+0.8G, B'=0.2+0.6B.
    Path(path).write_text('TITLE "Independent asymmetric fixture"\nLUT_3D_SIZE 2\n'
        'DOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n'
        '0.0 0.1 0.2\n0.7 0.1 0.2\n0.0 0.9 0.2\n0.7 0.9 0.2\n'
        '0.0 0.1 0.8\n0.7 0.1 0.8\n0.0 0.9 0.8\n0.7 0.9 0.8\n')


class BrandGradeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="brand-grade-test-")
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_generate_writes_real_verified_artifacts_and_chart_pixels(self):
        record = generate_grade(PALETTE, self.root, font_path=FONT)
        self.assertTrue(record["measurement"]["passed"])
        self.assertEqual(record["numeric_drift"]["maximum_quantized_delta_e"],
                         brand_drift(list(PALETTE.values()), record["parameters"])["maximum_delta_e"])
        for key in ("lut", "preview", "report"):
            self.assertEqual(sha(self.root / record[key + "_path"]), record[key + "_sha256"])
        with Image.open(self.root / record["preview_path"]) as chart:
            for patch, boxes in zip(record["lut_drift"]["patches"], record["preview_layout"]["patch_boxes"]):
                for field, color in (("before_box", patch["before"]), ("after_box", patch["after"])):
                    x0, y0, x1, y1 = boxes[field]
                    expected = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
                    self.assertEqual(chart.getpixel(((x0 + x1) // 2, (y0 + y1) // 2)), expected)
        report = json.loads((self.root / record["report_path"]).read_text())
        self.assertNotIn("report_sha256", report)
        self.assertEqual(report["parameters"], record["parameters"])
        self.assertIn("spatial", report["measurement"]["scope"].lower())
        self.assertEqual(record["preview_font"]["sha256"], sha(FONT))

    def test_grade_strength_is_reduced_and_original_colors_are_protected(self):
        originals = ["#751633", "#3258B8", "#777777"]
        record = build_grade(PALETTE, self.root,
            {"strength": 1, "contrast": 1.25, "gamma": 1.2, "saturation": 1.25,
             "shadow_strength": 0.12, "highlight_strength": 0.12}, FONT, brand_colors=originals)
        self.assertLess(record["applied_strength"], record["requested_strength"])
        self.assertTrue(record["adjustments"])
        self.assertEqual(record["protected_original_hexes"], originals)
        self.assertEqual({p["source_hex"] for p in record["numeric_drift"]["patches"] if p["origin"] == "original_brand"}, set(originals))
        for route in ("numeric_drift", "lut_drift"):
            self.assertLessEqual(record[route]["maximum_delta_e"], 6)
            self.assertTrue(all(p["delta_e"] <= 6 and p["continuous_delta_e"] <= 6 for p in record[route]["patches"]))

    def test_palette_change_changes_parameters_and_exported_bytes(self):
        other = {**PALETTE, "base": "#191020", "paper": "#EBF1CC"}
        a = generate_grade(PALETTE, self.root / "one", options={"lut_size": 17})
        b = generate_grade(other, self.root / "two", options={"lut_size": 17})
        self.assertNotEqual(a["parameters"], b["parameters"])
        self.assertNotEqual(a["lut_sha256"], b["lut_sha256"])
        self.assertNotEqual(a["preview_sha256"], b["preview_sha256"])

    def test_generation_is_repeatable_across_directories(self):
        a = generate_grade(PALETTE, self.root / "one", font_path=FONT, options={"lut_size": 17})
        b = generate_grade(PALETTE, self.root / "two", font_path=FONT, options={"lut_size": 17})
        self.assertEqual(a, b)
        for key in ("lut_path", "preview_path", "report_path"):
            self.assertEqual((self.root / "one" / a[key]).read_bytes(), (self.root / "two" / b[key]).read_bytes())

    def test_zero_strength_is_identity_for_actual_export(self):
        record = generate_grade(PALETTE, self.root, options={"strength": 0, "lut_size": 17})
        values = np.random.default_rng(18).uniform(size=(13, 7, 3))
        cube = read_cube(self.root / record["lut_path"], record["lut_sha256"])
        np.testing.assert_allclose(apply_cube(values, cube), values, atol=2e-9)
        # The shared compositor uses float32; neutral grading is exactly
        # identity after 8-bit quantization, within float precision before it.
        self.assertEqual(record["numeric_drift"]["maximum_quantized_delta_e"], 0)
        self.assertLess(record["numeric_drift"]["maximum_continuous_delta_e"], 1e-4)
        self.assertLess(record["lut_drift"]["maximum_delta_e"], 1e-10)

    def test_asymmetric_fixture_has_correct_channel_order_and_interpolation(self):
        path = self.root / "fixture.cube"
        affine_cube(path)
        cube = read_cube(path)
        values = np.array([[0.25, 0.5, 0.75], [1, 0, 0.5], [0, 1, 1]])
        expected = np.array([[0.175, 0.5, 0.65], [0.7, 0.1, 0.5], [0, 0.9, 0.8]])
        np.testing.assert_allclose(apply_cube(values, cube), expected, atol=1e-12)

    def test_exported_lut_matches_independent_ffmpeg_trilinear_filter(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("An existing native FFmpeg is required for the independent LUT check")
        record = generate_grade(PALETTE, self.root, options={"contrast": 1.1, "saturation": 1.08, "lut_size": 17})
        values = np.array([[[12, 132, 211], [241, 87, 53], [111, 49, 191], [42, 213, 82]],
                           [[191, 233, 33], [250, 248, 245], [5, 17, 39], [127, 128, 129]]], dtype=np.uint8)
        source, target = self.root / "source.rgb", self.root / "target.rgb"
        source.write_bytes(values.tobytes())
        command = [ffmpeg, "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe", "-filter_threads", "1",
                   "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", "4x2", "-framerate", "1", "-i", str(source),
                   "-vf", f"lut3d=file={self.root / record['lut_path']}:interp=trilinear",
                   "-frames:v", "1", "-threads", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", str(target)]
        result = subprocess.run(command, capture_output=True, check=False, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        actual = np.frombuffer(target.read_bytes(), np.uint8).reshape(values.shape)
        expected = np.rint(apply_cube(values / 255, read_cube(self.root / record["lut_path"])) * 255).astype(np.uint8)
        self.assertLessEqual(int(np.abs(actual.astype(int) - expected.astype(int)).max()), 1)
        self.assertGreater(int(np.abs(actual.astype(int) - values.astype(int)).max()), 0)

    def test_modified_lut_hash_fails_and_numeric_lut_mismatch_does_not_pass(self):
        record = generate_grade(PALETTE, self.root, options={"lut_size": 17})
        path = self.root / record["lut_path"]
        parameters = deepcopy(record["parameters"])
        parameters["saturation"] = 1.02
        mismatch = verify_grade(PALETTE, parameters, path, record["lut_sha256"])
        self.assertFalse(mismatch["passed"])
        self.assertFalse(mismatch["lut_matches_parameters"])
        path.write_bytes(path.read_bytes() + b"# changed source\n")
        with self.assertRaisesRegex(ValueError, "SHA-256 changed"):
            read_cube(path, record["lut_sha256"])

    def test_malformed_lut_headers_rows_domain_and_nonfinite_data_fail(self):
        path = self.root / "fixture.cube"
        affine_cube(path)
        original = path.read_text()
        changed = [original.replace("LUT_3D_SIZE 2", "LUT_3D_SIZE 66"),
                   original.replace("DOMAIN_MAX 1 1 1", "DOMAIN_MAX 2 1 1"),
                   original.replace("0.0 0.1 0.2", "nan 0.1 0.2"),
                   original + "0 0 0\n", original.rsplit("\n", 2)[0] + "\n",
                   original.replace("LUT_3D_SIZE 2", "LUT_3D_SIZE 2\nLUT_3D_SIZE 2"),
                   original.replace("LUT_3D_SIZE 2", "LUT_1D_SIZE 2"),
                   original.replace("0.0 0.1 0.2", "0 0.1 2"),
                   original + "DOMAIN_MIN 0 0 0\n"]
        for index, text in enumerate(changed):
            with self.subTest(case=index):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    read_cube(path)

    def test_reader_refuses_remote_path_symlink_and_bad_expected_digest(self):
        path = self.root / "fixture.cube"
        affine_cube(path)
        link = self.root / "alias.cube"
        link.symlink_to(path)
        for source, expected in [("https://invalid.example/grade.cube", None), (link, None), (path, "bad")]:
            with self.subTest(source=str(source)):
                with self.assertRaises(ValueError):
                    read_cube(source, expected)

    def test_bad_palette_options_and_rgb_fail_without_artifacts(self):
        for palette, options in [({}, {}), ({"base": "red", "paper": "#FFFFFF"}, {}),
                                 (PALETTE, {"unknown": 1}), (PALETTE, {"strength": float("nan")}),
                                 (PALETTE, {"lut_size": True}), (PALETTE, {"lut_size": 2}),
                                 (PALETTE, {"contrast": 5}), (PALETTE, {"gamma": 0})]:
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    derive_grade(palette, options)
        path = self.root / "fixture.cube"
        affine_cube(path)
        cube = read_cube(path)
        for rgb in ([0, 1], [0, 1, float("nan")], [-0.1, 0, 0], [0, 1, 255]):
            with self.assertRaises(ValueError):
                apply_cube(rgb, cube)

    def test_existing_outputs_and_explicit_bad_font_are_preserved(self):
        sentinel = self.root / "brand_grade.png"
        sentinel.write_bytes(b"original")
        with self.assertRaises(ValueError):
            generate_grade(PALETTE, self.root)
        self.assertEqual(sentinel.read_bytes(), b"original")
        self.assertFalse((self.root / "brand_grade.cube").exists())
        with self.assertRaises(ValueError):
            generate_grade(PALETTE, self.root / "bad-font", font_path=self.root / "absent.ttf")
        self.assertFalse((self.root / "bad-font").exists())
        with self.assertRaises(ValueError):
            generate_grade(PALETTE, self.root / "path", name="../escape")

    def test_real_cli_generates_and_verifies_profile_font_identity(self):
        profile = {"schema": "documentary-look-profile/1", "palette": PALETTE, "brand_colors": list(PALETTE.values()),
                   "fonts": {"display": {"path": str(FONT), "sha256": sha(FONT)}},
                   "grade": {"options": {"lut_size": 17}}}
        path = self.root / "look_profile.json"
        path.write_text(json.dumps(profile))
        command = [sys.executable, str(SCRIPTS / "make_brand_grade.py"), "--profile", str(path), "--output-dir", str(self.root / "generated")]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(json.loads(result.stdout)["status"], "grade_created")
        bypass = subprocess.run(command + ["--font", str(FONT)], capture_output=True, text=True, timeout=30)
        self.assertEqual(bypass.returncode, 2)
        self.assertIn("recorded display font", json.loads(bypass.stdout)["message"])
        profile["fonts"]["display"]["sha256"] = "0" * 64
        path.write_text(json.dumps(profile))
        command[-1] = str(self.root / "changed-font")
        bad = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("font changed", json.loads(bad.stdout)["message"])
        self.assertFalse((self.root / "changed-font").exists())


if __name__ == "__main__":
    unittest.main()
