"""Depth separation travels through the actual Aster Relay image plan."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / "examples/documentary-demo"
SCRIPTS = ROOT / "skills/direct-mental-world-motion/scripts"

# The older documentary-grade demo has a different sibling named demo_art.
modules = ("demo_art", "collage_props", "collage_images")
previous = {name: sys.modules.pop(name) for name in modules if name in sys.modules}
with mock.patch.object(sys, "path", [str(DEMO), str(SCRIPTS), *sys.path]):
    import collage_images as demo
    import collage_props as props
    from asset_manifest import file_sha256
for name in modules:
    sys.modules.pop(name, None)
sys.modules.update(previous)


class DemoDepthTests(unittest.TestCase):
    def test_market_planes_come_from_one_photo_in_either_request_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows = [row for row in demo.rows() if row["shot_id"] == "S08"]
            self.assertEqual(len(rows), 2)
            photo_hashes = set()
            for brand, order in (("northvale", rows), ("voltcrate", rows[::-1])):
                with self.subTest(brand=brand):
                    profile = demo.prepare_profile(root, brand)
                    project = root / brand / "procedural"
                    session = demo.session(project)
                    session.create_plan(order, look_profile=profile)
                    with mock.patch("collage_cutouts._optional_cv2", return_value=None):
                        plan = session.run_plan(look_profile=profile)
                    self.assertEqual(plan["status"], "complete")
                    directory = project / "procedural/s08-market"
                    layers = directory / "split25d"
                    proof = layers / "provenance.json"
                    report = json.loads(proof.read_text(encoding="utf8"))
                    self.assertEqual(report["mode"], "split25d")
                    self.assertEqual(report["details"]["inpaint"]["method"], "numpy_multiscale_diffusion")
                    self.assertEqual(report["manifest_sha256"], file_sha256(directory / "assets.json"))
                    photo = file_sha256(directory / "market.png")
                    self.assertNotIn(photo, photo_hashes)
                    photo_hashes.add(photo)
                    for item in plan["images"]:
                        role = item["request"]["procedural_recipe"]["role"]
                        name = "hero_cutout.png" if role == "hero" else "bg_clean_inpainted.png"
                        record = item["result"]["provenance"]
                        self.assertEqual(record["original"]["sha256"], file_sha256(layers / name))
                        self.assertEqual(record["rights"]["rights_evidence"]["sha256"], file_sha256(proof))
                        self.assertEqual(record["pregrade"]["application"], "already_applied")
                        with Image.open(record["output"]["path"]) as output, Image.open(layers / name) as source:
                            self.assertEqual(output.convert("RGBA").tobytes(), source.convert("RGBA").tobytes())
                    with (Image.open(layers / "hero_cutout.png") as front,
                          Image.open(directory / "cycles.png") as mask,
                          Image.open(layers / "bg_clean_inpainted.png") as back):
                        np.testing.assert_array_equal(np.asarray(front)[..., 3], np.asarray(mask))
                        foreground = np.asarray(front)[..., 3] == 255
                        delta = np.abs(np.asarray(front, dtype=float)[..., :3] - np.asarray(back))
                        self.assertGreater(np.count_nonzero(foreground & (delta.max(axis=2) > 16)), 5000)
                    # Either derivative must reject a replaced source before
                    # writing a new image from the existing separation.
                    (directory / "cycles.png").write_bytes(b"changed")
                    with self.assertRaisesRegex(ValueError, "mask changed"):
                        props.save_prop(plan["images"][0]["request"], profile, directory.parent / "copy.png")
                    self.assertFalse((directory.parent / "copy.png").exists())
            self.assertEqual(len(photo_hashes), 2)


if __name__ == "__main__":
    unittest.main()
