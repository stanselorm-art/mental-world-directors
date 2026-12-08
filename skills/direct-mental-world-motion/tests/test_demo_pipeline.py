"""Exercise the offline demo's real preparation and bounded render checkpoint.

These tests establish file/timing/gate behavior. They cannot certify beauty,
authentic voice performance, or the final film's visual/listening acceptance.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import wave

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
DEMO = REPO / "examples/documentary-grade-demo"
MOTION = REPO / "skills/direct-mental-world-motion"
sys.path.insert(0, str(DEMO))
spec = importlib.util.spec_from_file_location("northline_run_demo_tests", DEMO / "run_demo.py")
runner = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = runner
spec.loader.exec_module(runner)
import demo_plan

FFMPEG = shutil.which("ffmpeg")


class DemoProtectionTests(unittest.TestCase):
    def test_leaf_and_parent_symlinks_cannot_hide_behind_resolution(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"; source.mkdir()
            actual = source / "asset.bin"; actual.write_bytes(b"owned source")
            leaf = root / "leaf.bin"
            parent = root / "linked-parent"
            try:
                leaf.symlink_to(actual)
                parent.symlink_to(source, target_is_directory=True)
            except OSError:
                self.skipTest("This host does not permit local symlink creation")
            record = {"path": "leaf.bin", "sha256": runner.digest(actual)}
            with self.assertRaisesRegex(ValueError, "symlink"):
                runner.verify_records([record], root=root)
            with self.assertRaisesRegex(ValueError, "symlink"):
                runner.verify_records([{**record, "path": "linked-parent/asset.bin"}], root=root)
            with self.assertRaisesRegex(ValueError, "symlink"):
                runner.write_json(parent / "should-not-exist.json", {"x": 1})
            self.assertFalse((source / "should-not-exist.json").exists())

    def test_artifact_escape_and_changed_source_bytes_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            project = root / "project"; project.mkdir()
            original = root / "source"; original.write_bytes(b"original")
            record = {"path": str(original), "sha256": runner.digest(original)}
            runner.verify_records([record])
            with self.assertRaisesRegex(ValueError, "escapes"):
                runner.verify_records([{**record, "path": "../source"}], root=project)
            original.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "changed"):
                runner.verify_records([record])

    def test_source_directories_are_never_output_targets(self):
        for output in (DEMO / "forbidden-test-output", MOTION / "forbidden-test-output"):
            with self.subTest(output=output):
                with self.assertRaisesRegex(ValueError, "separate project output"):
                    runner.prepare_project(output, motion_skill=MOTION)
                self.assertFalse(output.exists())

    def test_cli_rejects_conflicting_scopes_before_creating_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "project"
            result = subprocess.run([sys.executable, str(DEMO / "run_demo.py"), "--out", str(output),
                                     "--prepare-only", "--preview"], capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertIn("different execution scopes", result.stderr)
            self.assertFalse(output.exists())


class DemoReviewAudioTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="Northline review sound ")
        self.addCleanup(self.temporary.cleanup)
        self.out = Path(self.temporary.name) / "project"
        self.source = self.out / "audio-cues"
        self.source.mkdir(parents=True)
        self.review = self.out / "review"
        files = {}
        for index, name in enumerate(("sfx", "sub", "ambience")):
            path = self.source / (name + ".wav")
            with wave.open(str(path), "wb") as stream:
                stream.setparams((2, 3, 48000, 2000, "NONE", "not compressed"))
                stream.writeframes(bytes([index, 0, 0]) * 4000)
            files[name] = {"path": str(path), "sha256": runner.digest(path), "sample_peak": index / 2 ** 23}
        self.cues = {
            "schema": "mental-world-sfx-cues/1", "fps": "24", "total_frames": 1,
            "sample_rate": 48000, "sample_count": 2000, "files": files,
            "events": [{"id": "test-hit", "category": "mechanical_click", "start_sample": 0, "end_sample_exclusive": 2000}],
        }
        self.cue_path = self.source / "cues.json"
        runner.write_json(self.cue_path, self.cues)
        self.audio = {"cue_report_path": str(self.cue_path)}

    def test_review_local_buses_pass_real_annotation_confinement(self):
        runner.companion(MOTION)
        from quality_triage import _annotations
        record = runner.review_sound_buses(self.out, self.review, self.audio)
        copied = runner.read_json(self.review / record["path"])
        self.assertEqual((self.review / "sfx-cues-source.json").read_bytes(), self.cue_path.read_bytes())
        self.assertEqual(copied["events"], self.cues["events"])
        for name, original in self.cues["files"].items():
            relocated = copied["files"][name]
            self.assertEqual(relocated["path"], "audio-buses/" + name + ".wav")
            self.assertEqual(runner.digest(self.review / relocated["path"]), original["sha256"])
        annotations = {"schema": "mental-world-quality-annotations/1", "video_sha256": "a" * 64,
                       "plan_sha256": "b" * 64, "fps": "24", "total_frames": 1, "sfx_cues": record}
        runner.write_json(self.review / "annotations.json", annotations)
        result = _annotations(self.review / "annotations.json", "a" * 64, "b" * 64, Fraction(24),
                              {"total_frames": 1, "shots": [], "boundaries": []}, (1920, 1080))
        self.assertEqual(result["sfx"]["status"], "authored_cues_hash_verified")
        self.assertEqual(result["sfx"]["discrete_events"], 1)
        self.assertEqual(runner.review_sound_buses(self.out, self.review, self.audio), record)

    def test_changed_copied_bus_is_rejected_without_overwriting_it(self):
        runner.review_sound_buses(self.out, self.review, self.audio)
        target = self.review / "audio-buses/sub.wav"
        target.write_bytes(b"changed retained review bus")
        with self.assertRaisesRegex(ValueError, "Existing review copy changed"):
            runner.review_sound_buses(self.out, self.review, self.audio)
        self.assertEqual(target.read_bytes(), b"changed retained review bus")

    def test_changed_source_bus_is_rejected_before_review_creation(self):
        (self.source / "sfx.wav").write_bytes(b"changed source")
        with self.assertRaisesRegex(ValueError, "source audio bus hash changed"):
            runner.review_sound_buses(self.out, self.review, self.audio)
        self.assertFalse(self.review.exists())

    def test_external_bus_cannot_be_imported_by_rewriting_a_cue_path(self):
        external = Path(self.temporary.name) / "unrelated.wav"
        external.write_bytes(b"unrelated file")
        self.cues["files"]["ambience"] = {"path": str(external), "sha256": runner.digest(external)}
        runner.write_json(self.cue_path, self.cues)
        with self.assertRaisesRegex(ValueError, "must belong to this project"):
            runner.review_sound_buses(self.out, self.review, self.audio)
        self.assertFalse(self.review.exists())


@unittest.skipUnless(FFMPEG, "Actual offline preparation needs the existing local FFmpeg executable")
class DemoPreparedIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="Northline full preparation ")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.out = Path(cls.temporary.name) / "project"
        cls.state = runner.prepare_project(cls.out, motion_skill=MOTION, ffmpeg=FFMPEG)

    def read(self, path):
        return runner.read_json(self.out / path)

    def test_real_preparation_measures_unpadded_voice_and_unchanged_formula(self):
        plan = self.read("demo-plan.json")
        self.assertEqual(plan["narration"]["duration_fraction"], {"numerator": 2903, "denominator": 200})
        self.assertEqual((plan["formula"]["bpm"], plan["formula"]["rounded_shots"], plan["shot_count"]), (140, 12, 12))
        self.assertEqual(plan["total_frames"], 349)
        self.assertEqual(plan["timing_basis"], "synthetic_timing")
        self.assertEqual(len(plan["words"]), 40)
        self.assertEqual([shot["start_frame"] for shot in plan["shots"]] + [349], list(demo_plan.BOUNDS))
        with wave.open(str(self.out / "audio-source/narration.wav"), "rb") as stream:
            self.assertEqual((stream.getframerate(), stream.getnframes()), (48000, 696720))
        self.assertEqual(self.state["tier"], "B")
        self.assertFalse((self.out / "assets/plates-3d").exists())
        self.assertIn("optional tool versions", self.read("environment.json")["demo_probe_scope"])

    def test_all_existing_plan_gates_and_all_prior_families_are_real(self):
        reports = self.read("plan-validation.json")
        self.assertEqual({key: value["status"] for key, value in reports.items()},
                         {"timing": "valid", "shot_design": "valid", "choreography": "valid"})
        ledger = self.read("shot-ledger.json")
        self.assertEqual(sum(len(shot["audit"]["comparisons"]) for shot in ledger["shots"]), 66)
        self.assertEqual(ledger["shots"][4]["audit"]["closest_prior"], "S03")
        self.assertIn("S03", ledger["shots"][4]["audit"]["same_motif_prior"])
        self.assertIn("S08", ledger["shots"][8]["audit"]["same_motif_prior"])
        self.assertEqual({row["operation"] for row in ledger["boundaries"]},
                         {"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"})
        self.assertNotIn("evidence", ledger)
        self.assertFalse((self.out / "review/report.json").exists())
        self.assertEqual(self.read("style-frames/index.json")["status"], "rendered_review_required")
        self.assertIsNone(self.read("style-frames/index.json")["quality_pass"])

    def test_actual_native_style_frames_have_distinct_compositions(self):
        records = self.read("style-frames/index.json")["frames"]
        self.assertEqual([item["frame"] for item in records], [18, 135, 260])
        pixels = []
        for item in records:
            path = self.out / item["path"]
            self.assertEqual(runner.digest(path), item["sha256"])
            with Image.open(path) as image:
                self.assertEqual((image.mode, image.size), ("RGB", (1920, 1080)))
                pixels.append(np.asarray(image.resize((96, 54)), dtype=np.float32))
        self.assertGreater(float(np.abs(pixels[0] - pixels[1]).mean()), 5)
        self.assertGreater(float(np.abs(pixels[1] - pixels[2]).mean()), 5)

    def test_actual_four_stems_loudness_and_reconstruction_report(self):
        audio = self.read("audio-summary.json")
        report = runner.read_json(audio["mix_report_path"])
        self.assertEqual(len(audio["stems"]), 4)
        for path in audio["stems"].values():
            with wave.open(str(path), "rb") as stream:
                self.assertEqual((stream.getframerate(), stream.getnchannels(), stream.getnframes()), (48000, 2, 698000))
        self.assertEqual(report["status"], "technical_pass_human_review_required")
        self.assertTrue(report["reconstruction"]["premaster_pcm_bit_exact"])
        self.assertTrue(report["reconstruction"]["master_pcm_bit_exact"])
        self.assertTrue(report["mastering"]["passed"])
        for key in ("pcm_measurement", "aac_measurement"):
            measurement = report["mastering"][key]
            self.assertLessEqual(abs(measurement["integrated_lufs"] + 14), 1)
            self.assertLessEqual(measurement["true_peak_upper_bound_dbtp"], -1)

    def test_every_camera_action_transition_and_word_cue_has_explicit_sound(self):
        event_data = self.read("sfx-events.json")
        events = event_data["events"]
        camera = [event for event in events if event.get("visual_type", "").startswith("camera.")]
        self.assertEqual(len(camera), 12)
        self.assertEqual({event["visual_id"] for event in camera}, {f"S{i:02d}:camera" for i in range(1, 13)})
        self.assertTrue(all(event["category"] == "paper_rustle" and event["gain_db"] == -36 for event in camera))
        self.assertEqual(len([event for event in events if event["id"].startswith("mechanism-")]), 12)
        self.assertEqual(len([event for event in events if event["id"].startswith("transition-")]), 11)
        art = self.read("art-direction.json")
        copy_cues = [cue["highlight_frame"] for shot in art["shot_records"] for copy in shot["visible_copy"] for cue in copy["word_cues"]]
        self.assertEqual([event["cue_frame"] for event in events if event["id"].startswith("type-")], copy_cues)

    def test_plan_rejects_invented_word_times_and_same_length_audio_substitution(self):
        prepared = self.read("audio-source/source-report.json")
        changed = deepcopy(prepared)
        changed["timing"]["words"][0]["start"] += .01
        with self.assertRaisesRegex(ValueError, "actual synthesis timings"):
            demo_plan.build_demo_plan(changed, motion_skill=MOTION, script_path=self.out / "script.txt", ffmpeg=FFMPEG)
        changed = deepcopy(prepared)
        changed["timing"]["voice_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "exact bytes"):
            demo_plan.build_demo_plan(changed, motion_skill=MOTION, script_path=self.out / "script.txt", ffmpeg=FFMPEG)
        changed = deepcopy(prepared)
        changed["timing"]["timing_basis"] = "audio_alignment"
        with self.assertRaisesRegex(ValueError, "synthetic_timing"):
            demo_plan.build_demo_plan(changed, motion_skill=MOTION, script_path=self.out / "script.txt", ffmpeg=FFMPEG)

    def test_resume_rechecks_sources_and_preserves_existing_work(self):
        before = runner.digest(self.out / "scene.json")
        with mock.patch("audio_demo.prepare_audio", side_effect=AssertionError("Resume must reuse checked prepared audio")):
            resumed = runner.prepare_project(self.out, resume=True, motion_skill=MOTION, ffmpeg=FFMPEG)
        self.assertEqual(resumed["prepared_artifacts"], self.state["prepared_artifacts"])
        with self.assertRaisesRegex(ValueError, "already exists"):
            runner.prepare_project(self.out, motion_skill=MOTION, ffmpeg=FFMPEG)
        self.assertEqual(runner.digest(self.out / "scene.json"), before)
        path = self.out / "word-timing.json"
        original = path.read_bytes()
        try:
            path.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "changed"):
                runner.prepare_project(self.out, resume=True, motion_skill=MOTION, ffmpeg=FFMPEG)
        finally:
            path.write_bytes(original)

    def test_real_bounded_preview_resume_preserves_saved_global_frame(self):
        state = deepcopy(self.state)
        first = runner.render_project_passes(self.out, state, preview=True, pass_seconds=1,
                                             chunk_frames=1, max_passes=1, ffmpeg=FFMPEG)
        self.assertEqual(first["status"], "incomplete")
        self.assertGreater(first["completed_frame_count"], 0)
        self.assertLess(first["completed_frame_count"], 349)
        frame = self.out / "preview/frames/frame_00000000.png"
        first_hash = runner.digest(frame)
        with Image.open(frame) as image:
            self.assertEqual(image.size, (480, 270))
        second = runner.render_project_passes(self.out, state, preview=True, pass_seconds=1,
                                              chunk_frames=1, max_passes=1, ffmpeg=FFMPEG)
        self.assertGreater(second["completed_frame_count"], first["completed_frame_count"])
        self.assertEqual(runner.digest(frame), first_hash)
        self.assertFalse((self.out / "film.mp4").exists())

    def test_twelve_pngs_without_blender_artifacts_are_not_tier_a(self):
        scene = self.read("scene.json")
        heroes = self.read("art-metadata.json")["heroes"]
        inputs = {"heroes": heroes}
        directory = Path(self.temporary.name) / "unproved-plates"
        directory.mkdir()
        texture = directory / "material.png"
        Image.new("RGB", (8, 8), "white").save(texture)
        rows = [{"shot_id": hero["shot_id"], "motif": hero["motif"], "path": hero["shot_id"] + ".png",
                 "sha256": "0" * 64, "size": hero["size"], "bbox": hero["bbox"], "anchor": hero["anchor"]} for hero in heroes]
        manifest = {"schema": "mental-world-demo-3d-plates/1", "status": "rendered_review_required", "project_root": str(directory),
                    "inputs": inputs, "fingerprint": hashlib.sha256(json.dumps(inputs, sort_keys=True, allow_nan=False).encode()).hexdigest(),
                    "plates": rows, "texture": {"path": texture.name, "sha256": runner.digest(texture)}}
        with self.assertRaisesRegex(ValueError, "3D plate record"):
            runner._apply_plates(self.out, scene, manifest)

    def test_committed_scene_and_ledger_reproduce_generated_authored_plan(self):
        self.assertEqual(runner.read_json(DEMO / "scene.json"), self.read("scene.json"))
        self.assertEqual(runner.read_json(DEMO / "shot-ledger.json"), self.read("shot-ledger.json"))


if __name__ == "__main__":
    unittest.main()
