"""Real EXIF/ICC raster pixels, JSON checkpoints and unchanged source binding."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageCms, PngImagePlugin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compositor.cli import frame_name, render_project, write_rendered_frame
from compositor.renderer import Renderer, open_local_image, source_metadata_evidence


def image_scene(filename):
    layers = [
        {"id": "background", "role": "background", "kind": "shape", "size": [64, 48],
         "shape": "rectangle", "fill": "#143542", "x": 32, "y": 24},
        {"id": "raster", "role": "midground", "kind": "image", "path": filename,
         "x": 32, "y": 24, "opacity": .8,
         "keyframes": [{"frame": 0, "rotation": -7}, {"frame": 5, "rotation": 9}]},
        {"id": "foreground", "role": "foreground", "kind": "shape", "size": [10, 8],
         "shape": "ellipse", "fill": "#ffeedd80", "x": 42, "y": 32, "z": -300},
        {"id": "atmosphere", "role": "atmosphere", "kind": "shape", "size": [64, 48],
         "shape": "rectangle", "fill": "#ffffff04", "x": 32, "y": 24, "z": -200},
    ]
    return {"schema": "mental-world-compositor/1", "width": 64, "height": 48, "fps": 24,
            "total_frames": 6, "seed": 17, "motion_blur": {"subframes": 3, "shutter": .5},
            "shots": [{"id": "S1", "start_frame": 0, "end_frame": 6, "layers": layers}],
            "transitions": []}


class RasterMetadataEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        yy, xx = np.mgrid[:18, :30]
        pixels = np.stack((xx * 8, yy * 13, (xx * 7 + yy * 5) % 256,
                           80 + ((xx + yy) * 5) % 176), axis=2).astype(np.uint8)
        self.original_image = Image.fromarray(pixels, "RGBA")
        self.exif = Image.Exif()
        self.exif[274] = 6  # Actual decoder must rotate this asymmetric raster clockwise.
        self.exif[270] = "Original metadata fixture"
        self.icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        self.source = self.root / "source.png"
        self.save_source("Original fixture")
        self.original_source_bytes = self.source.read_bytes()
        self.scene = image_scene(self.source.name)
        self.scene_path = self.root / "scene.json"
        self.scene_path.write_text(json.dumps(self.scene))

    def tearDown(self):
        self.temporary.cleanup()

    def save_source(self, description):
        text = PngImagePlugin.PngInfo()
        text.add_text("Description", description)
        self.original_image.save(self.source, exif=self.exif, icc_profile=self.icc,
                                 dpi=(72, 72), pnginfo=text)

    def assert_binary_record(self, record, payload, kind="bytes"):
        self.assertEqual(record, {"representation": "binary_metadata_sha256", "type": kind,
                                  "byte_length": len(payload),
                                  "sha256": hashlib.sha256(payload).hexdigest()})

    def raster_metadata(self, records):
        return next(row["metadata"] for row in records.values() if row["layer_id"] == "raster")

    def test_recursive_binary_evidence_preserves_useful_values_and_original_containers(self):
        mutable = bytearray(b"original mutable bytes")
        view = memoryview(b"retained view")
        original = {"text": "Keep this description", "dpi": (72.0, 72.0),
                    "nested": [{"exif": b"binary EXIF", "mutable": mutable}, (view, None, True, 3)]}
        evidence = source_metadata_evidence(original)
        self.assertEqual(evidence["text"], original["text"])
        self.assertEqual(evidence["dpi"], original["dpi"])
        self.assertEqual(evidence["nested"][1][1:], (None, True, 3))
        self.assert_binary_record(evidence["nested"][0]["exif"], b"binary EXIF")
        self.assert_binary_record(evidence["nested"][0]["mutable"], mutable, "bytearray")
        self.assert_binary_record(evidence["nested"][1][0], view, "memoryview")
        json.dumps(evidence, allow_nan=False)
        self.assertIs(original["nested"][0]["mutable"], mutable)
        self.assertIs(original["nested"][1][0], view)
        mutable[:] = b"changed externally"
        self.assert_binary_record(evidence["nested"][0]["mutable"], b"original mutable bytes", "bytearray")

    def test_actual_png_metadata_diagnostics_preserve_image_info_pixels_and_orientation(self):
        with Image.open(self.source) as encoded:
            self.assertIsInstance(encoded.info["exif"], bytes)
            self.assertEqual(encoded.info["icc_profile"], self.icc)
            self.assertEqual(encoded.getexif()[274], 6)
        decoded = open_local_image(self.source)
        expected = self.original_image.transpose(Image.Transpose.ROTATE_270)
        self.assertEqual(decoded.size, (18, 30))
        self.assertEqual(decoded.tobytes(), expected.tobytes())
        self.assertNotIn(274, decoded.getexif())
        original_info = deepcopy(decoded.info)
        original_pixels = decoded.tobytes()
        renderer = Renderer(self.scene, self.root)
        with patch("compositor.renderer.open_local_image", return_value=decoded):
            renderer.source(self.scene["shots"][0]["layers"][1], 0)
        metadata = self.raster_metadata(renderer.source_metadata)
        self.assert_binary_record(metadata["exif"], original_info["exif"])
        self.assert_binary_record(metadata["icc_profile"], original_info["icc_profile"])
        self.assertEqual(metadata["Description"], original_info["Description"])
        self.assertEqual(metadata["dpi"], original_info["dpi"])
        self.assertEqual(decoded.info, original_info)
        self.assertEqual(decoded.tobytes(), original_pixels)
        self.assertEqual(self.source.read_bytes(), self.original_source_bytes)
        json.dumps(renderer.source_metadata, allow_nan=False)

    def test_diagnostic_encoding_has_exact_pixel_equivalence_to_unsummarized_metadata(self):
        for fit in (None, "contain", "cover", "stretch"):
            with self.subTest(fit=fit):
                scene = deepcopy(self.scene)
                if fit:
                    scene["shots"][0]["layers"][1].update(size=[26, 22], fit=fit)
                current = Renderer(scene, self.root)
                actual = [current.render(frame).tobytes() for frame in (0, 3, 5)]
                json.dumps(current.frame_evidence, allow_nan=False)
                # Identity evidence reproduces the pre-fix metadata path while
                # retaining the exact same decode, temporal samples and finish.
                with patch("compositor.renderer.source_metadata_evidence", side_effect=lambda value: value):
                    previous = Renderer(scene, self.root)
                    expected = [previous.render(frame).tobytes() for frame in (0, 3, 5)]
                self.assertEqual(actual, expected)
                with self.assertRaises(TypeError):
                    json.dumps(previous.frame_evidence, allow_nan=False)
        self.assertEqual(self.source.read_bytes(), self.original_source_bytes)

    def test_real_checkpoint_serializes_binary_metadata_and_resumes_without_rewriting_frames(self):
        output = self.root / "partial"
        partial = render_project(self.scene_path, output, end=2, chunk_frames=1)
        self.assertEqual(partial["status"], "incomplete")
        first_frames = {frame: (output / frame_name(frame)).read_bytes() for frame in (0, 1)}
        checkpoint = json.loads((output / "checkpoint.json").read_text())
        self.assertEqual(checkpoint["completed_frame_count"], 2)
        decoded_info = open_local_image(self.source).info
        for records in (checkpoint["source_metadata"], checkpoint["frames"]["0"]["evidence"]["source_metadata"]):
            metadata = self.raster_metadata(records)
            self.assert_binary_record(metadata["exif"], decoded_info["exif"])
            self.assert_binary_record(metadata["icc_profile"], decoded_info["icc_profile"])
        with patch("compositor.cli.write_rendered_frame", wraps=write_rendered_frame) as writer:
            completed = render_project(self.scene_path, output, resume=True, chunk_frames=1)
        self.assertEqual([call.args[2] for call in writer.call_args_list], [2, 3, 4, 5])
        self.assertEqual(completed["status"], "complete")
        self.assertEqual(completed["completed_frame_count"], 6)
        for frame, content in first_frames.items():
            self.assertEqual((output / frame_name(frame)).read_bytes(), content)
        self.assertEqual(json.loads((output / "checkpoint.json").read_text()),
                         json.loads((output / "render_manifest.json").read_text()))
        self.assertEqual(self.source.read_bytes(), self.original_source_bytes)

    def test_parallel_binary_metadata_checkpoint_matches_serial_pixels_and_evidence(self):
        serial = render_project(self.scene_path, self.root / "serial", chunk_frames=1)
        parallel = render_project(self.scene_path, self.root / "parallel", workers=2, chunk_frames=1)
        self.assertEqual(serial["frames"], parallel["frames"])
        self.assertEqual(serial["source_metadata"], parallel["source_metadata"])
        for frame in range(6):
            self.assertEqual((self.root / "serial" / frame_name(frame)).read_bytes(),
                             (self.root / "parallel" / frame_name(frame)).read_bytes())

    def test_metadata_only_source_change_still_invalidates_resume_without_touching_checkpoint(self):
        output = self.root / "stale"
        render_project(self.scene_path, output, end=1)
        original_checkpoint = (output / "checkpoint.json").read_bytes()
        original_pixels = open_local_image(self.source).tobytes()
        self.save_source("A different source description")
        self.assertNotEqual(self.source.read_bytes(), self.original_source_bytes)
        self.assertEqual(open_local_image(self.source).tobytes(), original_pixels)
        with self.assertRaisesRegex(ValueError, "Inputs changed"):
            render_project(self.scene_path, output, resume=True)
        self.assertEqual((output / "checkpoint.json").read_bytes(), original_checkpoint)


if __name__ == "__main__":
    unittest.main()
