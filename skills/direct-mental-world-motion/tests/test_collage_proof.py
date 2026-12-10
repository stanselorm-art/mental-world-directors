"""End-to-end review mechanics on local rasters and a real encoded movie."""
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "examples/documentary-demo"))
import collage_proof as proof
from build_look_profile import build_profile


def frame(scenes, i, *, size):
    image = Image.new("RGB", size, (22, i * 2, 65))
    ImageDraw.Draw(image).rectangle((i + 4, 8, i + 20, 75), (240, 241, 223))
    return image


class DemoProofTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = root = Path(cls.temp.name)
        profile = root / "look_profile.json"
        build_profile(output=profile)
        session = proof.ImageSession(root, generation_enabled=False)
        rows = [{"id": f"art-{i}", "shot_id": f"S{i}", "purpose": "cutout_object", "cutout_ready": True,
                 "aspect": "1:1", "size": [96, 96], "prompt": f"paper parcel {i}"} for i in range(3)]
        session.create_plan(rows, look_profile=profile)
        session.run_plan(look_profile=profile)
        cls.first = proof.gate1(root)
        cls.plan = {"fps": "30", "total_frames": 90, "width": 160, "height": 90,
                    "shots": [{"id": f"S{i}", "start_frame": i*30, "end_frame": (i+1)*30} for i in range(3)]}
        cls.scenes = {"cadence_clock": proof.Cadence("smooth", 0, Fraction(30), 90, (0, 30, 60)),
                      "transitions": [{"id": f"B{i}", "from": f"S{i}", "to": f"S{i+1}", "type": "wipe",
                          "execution": {"name": name}, "start_frame": i*30+22,
                          "cut_frame": (i+1)*30, "end_frame": (i+1)*30+16}
                          for i, name in enumerate(("torn_paper_rip", "z_rotation_sweep"))]}
        cls.second = proof.gate2(root, cls.plan, cls.scenes, render=frame)
        cmd = proof.tool_command(proof.resolve_tool("ffmpeg", required=True), [
            "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "160x90", "-framerate", "30",
            "-i", "-", "-threads", "1", "-filter_threads", "1", "-c:v", "mpeg4", "-pix_fmt", "yuv420p",
            str(root / "film.mp4")])
        subprocess.run(cmd, input=b"".join(frame(cls.scenes, i, size=(160, 90)).tobytes() for i in range(90)),
                       check=True, capture_output=True)
        cls.final = proof.gate3(root, cls.plan, cls.scenes, full=True)

    def test_formal_inventory_is_source_bound_but_unreviewed(self):
        for gate in ("gate1", "gate2", "gate3-native"):
            inventory = proof.read_json(self.root / gate / "inventory.json")
            self.assertEqual(inventory["status"], "awaiting_manual_inspection")
            self.assertNotIn("verdict", inventory)
            self.assertTrue(proof.collage_review.validate_evidence(self.root / gate / "evidence.json"))

    def test_all_assets_have_both_native_backgrounds(self):
        rows = [i for i in self.first["images"] if i["role"] == "asset_checker"]
        self.assertEqual(len(rows), 6)
        for i in range(3):
            self.assertEqual({r["variant"] for r in rows if r["asset_id"] == f"art-{i}"}, {"light", "dark"})

    def test_exact_clock_and_mechanism_frames(self):
        self.assertEqual(len(self.second["coverage"]["timestamp_frames"]), 24)
        coverage = self.final["coverage"]
        self.assertEqual(len(coverage["timestamp_frames"]), 24)
        self.assertEqual([s["frames"] for s in coverage["shots"]], [[0, 14, 29], [30, 44, 59], [60, 74, 89]])
        self.assertEqual([s["frames"] for s in coverage["showpieces"]], [[29, 34, 38, 46], [51, 56, 68, 76]])
        for group in coverage["showpieces"]:
            self.assertTrue(set(group["frames"]) <= set(self.second["coverage"]["timestamp_frames"]))
        report = proof.read_json(self.root / "gate3/motion.json")
        self.assertEqual(report["frame_count"], 90)
        self.assertEqual(report["cadence"]["phase_violations"], [])
        self.assertEqual(report["video_sha256"], proof.digest(self.root / "film.mp4"))

    def test_no_automatic_judgment_or_unrecorded_native_inspection(self):
        inventory = proof.read_json(self.root / "screening.json")
        self.assertTrue(all(row["scope"] == "reduced_sheet" for row in inventory["images"]))
        notes = proof.read_json(self.root / "screening-notes.json")
        self.assertIsNone(notes["verdict"])
        self.assertFalse(notes["acknowledgments"])
        with self.assertRaises(ValueError):
            proof.report(self.root)
        self.assertFalse((self.root / "screening-review.md").exists())

    def test_tampering_is_detected_and_existing_evidence_is_preserved(self):
        preview = self.root / proof.read_json(self.root / "screening.json")["images"][0]["file"]
        original = preview.read_bytes()
        try:
            preview.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                proof.report(self.root)
        finally:
            preview.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "preserved"):
            proof.gate1(self.root)


if __name__ == "__main__":
    unittest.main()
