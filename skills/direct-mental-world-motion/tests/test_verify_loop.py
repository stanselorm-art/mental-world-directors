"""Opt-in review extraction uses the exact encoded movie without granting a pass."""
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import quality_triage as triage

FFMPEG = shutil.which("ffmpeg")


@unittest.skipUnless(FFMPEG, "An installed local FFmpeg is required for native review-loop tests")
class VerifyLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="documentary verify loop-")
        cls.root = Path(cls.temp.name)
        cls.input_frames = cls.root / "input-frames"
        cls.input_frames.mkdir()
        cls.size = (192, 108)
        for frame in range(18):
            picture = Image.new("RGB", cls.size, (frame * 11, 40, 90))
            ImageDraw.Draw(picture).rectangle((frame * 8, 45, frame * 8 + 9, 75), fill=(240, 235, 230))
            picture.save(cls.input_frames / f"{frame:03d}.png")
        cls.video = cls.root / "final.mkv"
        subprocess.run([FFMPEG, "-v", "error", "-threads", "1", "-framerate", "24",
                        "-i", str(cls.input_frames / "%03d.png"), "-c:v", "ffv1", "-level", "3",
                        "-pix_fmt", "bgr0", "-threads:v", "1", str(cls.video)],
                       check=True, capture_output=True, timeout=30)
        # Minimal extraction ledger deliberately lacks artistic design evidence.
        # Its existing design gate must remain invalid even after extraction.
        cls.plan = {
            "schema": "mental-world-shot-design/1", "fps": 24, "total_frames": 18, "expected_shots": 3,
            "shots": [
                {"id": "opening", "start_frame": 0, "end_frame": 1},
                {"id": "change", "start_frame": 1, "end_frame": 8,
                 "action": {"start_frame": 2, "contact_frame": 3, "first_consequence_frame": 4,
                            "decisive_frame": 3, "settled_from_frame": 6}},
                {"id": "hold", "start_frame": 8, "end_frame": 18}],
            "boundaries": [
                {"id": "first", "from": "opening", "to": "change", "start_frame": 1, "cut_frame": 1, "end_frame": 2},
                {"id": "second", "from": "change", "to": "hold", "start_frame": 6, "cut_frame": 8, "end_frame": 10,
                 "handoff": {"frame": 9}}]}
        cls.manifest = cls.root / "ledger.json"
        cls.manifest.write_text(json.dumps(cls.plan), encoding="utf-8")
        cls.completed_output = cls.root / "complete.json"
        cls.report = triage.quality_triage(cls.video, cls.manifest, cls.completed_output, ffmpeg=FFMPEG, review_evidence=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def output(self, name):
        return self.root / f"{name}.json"

    def assert_failed(self, output):
        self.assertFalse(output.exists())
        self.assertFalse(output.with_suffix(".triage").exists())
        diagnostics = list(self.root.glob(output.with_suffix(".triage").name + ".failed-*/FAILED.json"))
        self.assertEqual(len(diagnostics), 1)
        self.assertEqual(json.loads(diagnostics[0].read_text())["status"], "failed")
        review = output.with_suffix(".review")
        self.assertFalse((review / "index.json").exists())
        self.assertTrue((review / "TRIAGE_FAILED.json").is_file())

    def tampered_extractor(self, change):
        original = triage.extract_review_frames

        def extract(args):
            index = original(args)
            change(args, index)
            (args.out / "index.json").write_text(json.dumps(index), encoding="utf-8")
            return index

        return extract

    def test_native_frames_complete_boundaries_and_live_final_paths(self):
        record = self.report["review_evidence"]
        index_path = self.completed_output.parent / record["index"]
        self.assertEqual(index_path, self.completed_output.with_suffix(".review") / "index.json")
        self.assertEqual(triage.digest(index_path), record["index_sha256"])
        index = json.loads(index_path.read_text())
        review = index_path.parent
        self.assertEqual((review / index["source"]["video"]).resolve(), self.video)
        self.assertEqual((review / index["source"]["manifest"]).resolve(), self.manifest)
        self.assertEqual(index["source"]["video_sha256"], triage.digest(self.video))
        self.assertEqual(index["source"]["manifest_sha256"], triage.digest(self.manifest))
        self.assertEqual(index["source"]["plan_sha256"], triage.plan_digest(self.plan))
        self.assertEqual(index["extraction"]["decoded_frames"], 18)
        self.assertTrue(index["extraction"]["full_resolution"])
        self.assertEqual((index["extraction"]["width"], index["extraction"]["height"]), self.size)
        frames = {row["frame"]: row for row in index["frames"]}
        self.assertEqual(len(frames), record["extracted_frames"])
        self.assertEqual(record["complete_boundary_windows"], 2)
        for boundary in self.plan["boundaries"]:
            self.assertTrue(set(range(boundary["start_frame"] - 1, boundary["end_frame"] + 1)) <= frames.keys())
        for shot in index["shots"]:
            self.assertGreaterEqual(len(shot["states"]), min(3, shot["end_frame_exclusive"] - shot["start_frame"]))
        for frame, row in frames.items():
            path = review / row["file"]
            self.assertEqual(triage.digest(path), row["sha256"])
            with Image.open(path) as actual, Image.open(self.input_frames / f"{frame:03d}.png") as expected:
                self.assertEqual(actual.size, self.size)
                self.assertEqual(actual.convert("RGB").tobytes(), expected.tobytes())
            self.assertEqual((self.manifest.parent / row["manifest_artifact"]["path"]).resolve(), path)
            self.assertNotIn(".processing-", row["manifest_artifact"]["path"])
            self.assertEqual(row["manifest_artifact"]["render_sha256"], triage.digest(self.video))
        for row in index["sheets"] + index["files"]:
            self.assertEqual(triage.digest(review / row["file"]), row["sha256"])
        self.assertTrue({"shot_samples", "boundary_samples", "global_overview"} <= {row["kind"] for row in index["sheets"]})
        self.assertTrue({"ffprobe.json", "ffmpeg_probe.json"} & {row["file"] for row in index["files"]})
        self.assertEqual(index["status"], "extracted_only")
        self.assertEqual(record["status"], "extracted_only")
        self.assertIsNone(self.report["quality_pass"])
        self.assertEqual(self.report["visual_review"], "not_performed")
        self.assertEqual(self.report["listening_review"], "not_performed")
        self.assertEqual(self.report["existing_shot_design_plan_gate"]["status"], "invalid")
        self.assertEqual(self.report["self_score_rubric"], "not_assigned_by_automated_triage")

    def test_default_does_not_extract_or_change_existing_gate(self):
        output = self.output("default")
        with mock.patch.object(triage, "extract_review_frames", side_effect=AssertionError("Unexpected extraction")) as extractor:
            report = triage.quality_triage(self.video, self.manifest, output, ffmpeg=FFMPEG)
        extractor.assert_not_called()
        self.assertNotIn("review_evidence", report)
        self.assertFalse(output.with_suffix(".review").exists())
        self.assertEqual(report["warnings"], self.report["warnings"])
        self.assertEqual(report["existing_shot_design_plan_gate"], self.report["existing_shot_design_plan_gate"])

    def test_cli_runs_the_optional_native_extractor(self):
        output = self.output("cli")
        result = subprocess.run([sys.executable, str(ROOT / "scripts" / "quality_triage.py"), str(self.video),
                                 str(self.manifest), "--output", str(output), "--ffmpeg", FFMPEG, "--review-evidence"],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(json.loads(result.stdout)["quality_pass"])
        self.assertEqual(json.loads(output.read_text())["review_evidence"]["status"], "extracted_only")

    def test_existing_review_files_directories_and_symlinks_are_preserved(self):
        for kind in ("empty", "populated", "file", "symlink"):
            with self.subTest(kind=kind):
                output = self.output("existing-" + kind)
                review = output.with_suffix(".review")
                if kind in ("empty", "populated"):
                    review.mkdir()
                    if kind == "populated":
                        (review / "index.json").write_text("prior evidence")
                elif kind == "file":
                    review.write_text("prior file")
                else:
                    review.symlink_to(self.root / "absent-target", target_is_directory=True)
                with mock.patch.object(triage, "_analyse", side_effect=AssertionError("Must reject before decode")) as analyse:
                    with self.assertRaisesRegex(ValueError, "new .review directory"):
                        triage.quality_triage(self.video, self.manifest, output, ffmpeg=FFMPEG, review_evidence=True)
                analyse.assert_not_called()
                self.assertFalse(output.exists())
                if kind == "empty": self.assertEqual(list(review.iterdir()), [])
                if kind == "populated": self.assertEqual((review / "index.json").read_text(), "prior evidence")
                if kind == "file": self.assertEqual(review.read_text(), "prior file")
                if kind == "symlink": self.assertTrue(review.is_symlink())

    def test_existing_report_cannot_be_overwritten(self):
        before = self.completed_output.read_bytes()
        with self.assertRaises(ValueError):
            triage.quality_triage(self.video, self.manifest, self.completed_output, ffmpeg=FFMPEG, review_evidence=True)
        self.assertEqual(self.completed_output.read_bytes(), before)

    def test_cleanup_failure_after_publication_keeps_valid_report_and_index(self):
        output = self.output("cleanup-warning")
        original = Path.unlink
        def fail_pending(path, *args, **kwargs):
            if path.name == "_report_pending.json":
                raise OSError("Injected cleanup failure after publication")
            return original(path, *args, **kwargs)
        stderr = io.StringIO()
        with mock.patch.object(Path, "unlink", fail_pending), redirect_stderr(stderr):
            report = triage.quality_triage(self.video, self.manifest, output, ffmpeg=FFMPEG, review_evidence=True)
        self.assertEqual(json.loads(output.read_text()), report)
        index_path = output.parent / report["review_evidence"]["index"]
        self.assertTrue(index_path.is_file())
        self.assertEqual(triage.digest(index_path), report["review_evidence"]["index_sha256"])
        self.assertFalse((index_path.parent / "TRIAGE_FAILED.json").exists())
        self.assertFalse((index_path.parent / "index.failed.json").exists())
        self.assertTrue((output.with_suffix(".triage") / "_report_pending.json").samefile(output))
        self.assertIn('"event": "triage_cleanup_warning"', stderr.getvalue())
        self.assertIsNone(report["quality_pass"])

    def test_tampered_frame_hash_fails_and_retains_diagnostics(self):
        output = self.output("frame-tamper")
        def change(args, index):
            with (args.out / index["frames"][0]["file"]).open("ab") as stream:
                stream.write(b"tampered")
        with mock.patch.object(triage, "extract_review_frames", side_effect=self.tampered_extractor(change)):
            with self.assertRaisesRegex(ValueError, "hash changed"):
                triage.quality_triage(self.video, self.manifest, output, ffmpeg=FFMPEG, review_evidence=True)
        self.assert_failed(output)
        self.assertTrue((output.with_suffix(".review") / "index.failed.json").is_file())

    def test_source_binding_path_escape_and_stale_manifest_path_fail(self):
        changes = {
            "source": lambda args, index: index["source"].update(video_sha256="0" * 64),
            "escape": lambda args, index: index["frames"][0].update(file="../input-frames/000.png"),
            "stale": lambda args, index: index["frames"][0]["manifest_artifact"].update(path="deleted.processing/frames/000.png")}
        for name, change in changes.items():
            with self.subTest(name=name):
                output = self.output("bad-" + name)
                with mock.patch.object(triage, "extract_review_frames", side_effect=self.tampered_extractor(change)):
                    with self.assertRaises(ValueError):
                        triage.quality_triage(self.video, self.manifest, output, ffmpeg=FFMPEG, review_evidence=True)
                self.assert_failed(output)

    def test_replaced_directory_is_not_used_for_report_or_failure_writes(self):
        output = self.output("directory-tamper")
        replacement = self.root / "unrelated-directory"
        replacement.mkdir()
        sentinel = replacement / "sentinel.txt"
        sentinel.write_text("preserve me")
        original = triage.extract_review_frames
        def extract(args):
            index = original(args)
            args.out.rename(args.out.with_suffix(".retained"))
            args.out.symlink_to(replacement, target_is_directory=True)
            return index
        with mock.patch.object(triage, "extract_review_frames", side_effect=extract):
            with self.assertRaisesRegex(ValueError, "directory was replaced"):
                triage.quality_triage(self.video, self.manifest, output, ffmpeg=FFMPEG, review_evidence=True)
        self.assertFalse(output.exists())
        self.assertEqual(list(replacement.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_text(), "preserve me")

    def test_mutated_final_movie_prevents_successful_publication(self):
        output = self.output("movie-tamper")
        video = self.root / "mutable-final.mkv"
        shutil.copyfile(self.video, video)
        def change(args, index):
            with args.video.open("ab") as stream:
                stream.write(b"changed after extraction")
        with mock.patch.object(triage, "extract_review_frames", side_effect=self.tampered_extractor(change)):
            with self.assertRaisesRegex(ValueError, "changed during triage"):
                triage.quality_triage(video, self.manifest, output, ffmpeg=FFMPEG, review_evidence=True)
        self.assert_failed(output)

    def test_review_option_requires_an_explicit_boolean(self):
        with self.assertRaisesRegex(ValueError, "must be a boolean"):
            triage.quality_triage(self.video, self.manifest, self.output("not-bool"), ffmpeg=FFMPEG, review_evidence="yes")


if __name__ == "__main__":
    unittest.main()
