"""Real encoded-frame triage and evidence integrity; never aesthetic approval."""
from copy import deepcopy
from fractions import Fraction
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import quality_triage as triage

FFMPEG = shutil.which("ffmpeg")


class StreamingClockTests(unittest.TestCase):
    def feed(self, pts, time_base, fps):
        audit = triage._DecodeAudit(Fraction(fps), len(pts), (160, 96))
        output = io.StringIO()
        audit.observe(f"[showinfo@triage] config in time_base: {time_base}, frame_rate: {fps}/1\n", output)
        for n, value in enumerate(pts):
            audit.observe(f"[showinfo@triage] n: {n} pts: {value} pts_time: 0 fmt:rgb24 sar:1/1 s:160x96\n", output)
        return audit.finish(len(pts))

    def test_whole_frame_timestamp_slip_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "constant-FPS timeline"):
            self.feed([0, 2, 3], "1/30", 30)

    def test_quantized_relative_clock_phase_still_passes(self):
        result = self.feed([2, 36, 69, 102], "1/1000", 30)
        self.assertTrue(result["every_pts_checked"])
        self.assertEqual(result["pts_tolerance_seconds"], "1001/1000000")

    def test_nonmonotonic_and_wrong_sar_fail(self):
        with self.assertRaises(ValueError): self.feed([0, 0, 2], "1/30", 30)
        audit = triage._DecodeAudit(Fraction(30), 1, (160, 96))
        journal = io.StringIO()
        audit.observe("[showinfo@triage] config in time_base: 1/30, frame_rate: 30/1", journal)
        with self.assertRaisesRegex(ValueError, "SAR"):
            audit.observe("[showinfo@triage] n:0 pts:0 pts_time:0 sar:2/1 s:160x96", journal)


@unittest.skipUnless(FFMPEG, "A local FFmpeg executable is required for final-movie triage tests.")
class QualityTriageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="quality triage tests-")
        cls.root = Path(cls.temp.name)
        cls.frames = cls.root / "frames"; cls.frames.mkdir()
        cls.size, cls.fps, cls.total = (160, 96), 10, 80
        fg = Image.new("L", cls.size, 0)
        ImageDraw.Draw(fg).text((12, 14), "LOW", fill=255)
        fg.save(cls.root / "foreground.png")
        bg = Image.new("L", cls.size, 0)
        ImageDraw.Draw(bg).rectangle((8, 8, 71, 39), fill=255)
        blocked = np.asarray(fg.filter(ImageFilter.MaxFilter(5))) > 0
        bg_array = np.asarray(bg).copy(); bg_array[blocked] = 0
        Image.fromarray(bg_array).save(cls.root / "background.png")
        for n in range(cls.total):
            if n < 20:
                image = Image.new("RGB", cls.size, (2, 2, 2))
                ImageDraw.Draw(image).rectangle((n * 3, 60, n * 3 + 7, 74), fill=(12, 12, 12))
            else:
                # Moving grain must not disguise a frozen layout.
                rng = np.random.default_rng(n)
                array = np.clip(230 + rng.integers(-2, 3, (96, 160, 3)), 0, 255).astype(np.uint8)
                image = Image.fromarray(array)
                image.paste((225, 225, 225), (0, 0), fg)
                draw = ImageDraw.Draw(image)
                draw.rectangle((120, 60, 139, 79), fill=(20, 70, 90))
                draw.rectangle((142, 65, 148, 75), fill=(20, 20, 20))
            image.save(cls.frames / f"{n:03}.png")
        cls.video = cls.root / "movie.mkv"
        cls.encode(cls.video)
        spec = importlib.util.spec_from_file_location("triage_design_fixture", ROOT / "tests" / "test_shot_design.py")
        fixture = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixture)
        cls.plan = fixture.manifest()
        cls.plan.update(fps=10, total_frames=80, expected_shots=2)
        cls.plan["shots"] = cls.plan["shots"][:2]
        cls.plan["shots"][0].update(start_frame=0, end_frame=20)
        cls.plan["shots"][1].update(start_frame=20, end_frame=80)
        cls.plan["boundaries"] = cls.plan["boundaries"][:1]
        cls.plan["boundaries"][0].update(start_frame=18, cut_frame=20, end_frame=22)
        cls.plan["boundaries"][0]["handoff"]["frame"] = 20
        cls.manifest = cls.root / "plan.json"
        cls.manifest.write_text(json.dumps(cls.plan))
        cls.annotation_data = {
            "schema": triage.ANNOTATIONS_SCHEMA, "video_sha256": triage.digest(cls.video),
            "plan_sha256": triage.plan_digest(cls.plan), "fps": "10", "total_frames": 80,
            "intentional_fades": [{"id": "short-fade", "start_frame": 0, "end_frame": 3, "reason": "Declared three-frame opening fade; does not excuse the rest of the dark shot"}],
            "motivated_cuts": [],
            "text_regions": [{"id": "low-copy", "frame": 30, "region": [8, 8, 64, 32], "text_size": "body",
                              "foreground_mask": {"path": "foreground.png", "sha256": triage.digest(cls.root / "foreground.png")},
                              "background_mask": {"path": "background.png", "sha256": triage.digest(cls.root / "background.png")}}],
            "logo_regions": [{"id": "mark", "frame": 30, "box": [120, 60, 20, 20], "clearspace": 8,
                              "obstacles": [{"id": "crowding", "box": [142, 65, 7, 11]}], "obstacles_complete": True}],
            "meaningful_visual_events": [{"id": "opening", "shot_id": "S01", "frame": 0, "new_information": "The unit is represented by a moving dark marker"},
                                         {"id": "contrast", "shot_id": "S02", "frame": 20, "new_information": "The bright diagram creates a different comparison"}],
            "sfx_events": [{"id": "bed", "frame": 0, "category": "room_tone", "visual_id": "opening", "purpose": "Authored bed declaration, not audio detection", "discrete_event": False}]
        }
        cls.annotations = cls.root / "annotations.json"
        cls.annotations.write_text(json.dumps(cls.annotation_data))
        cls.output = cls.root / "report.json"
        cls.report = triage.quality_triage(cls.video, cls.manifest, cls.output, annotations=cls.annotations, ffmpeg=FFMPEG)

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    @classmethod
    def encode(cls, destination, extra=(), codec="ffv1"):
        command = [FFMPEG, "-v", "error", "-threads", "1", "-framerate", "10", "-i", str(cls.frames / "%03d.png"),
                   *extra, "-fps_mode", "passthrough", "-c:v", codec, "-pix_fmt", "bgr0" if codec == "ffv1" else "yuv420p", "-threads:v", "1", str(destination)]
        subprocess.run(command, capture_output=True, check=True, timeout=30)

    def new_output(self, name): return self.root / (name + ".json")

    def save_annotations(self, name, change):
        data = deepcopy(self.annotation_data); change(data)
        path = self.root / (name + "-annotations.json")
        path.write_text(json.dumps(data)); return path

    def codes(self, report=None): return {item["code"] for item in (report or self.report)["warnings"]}

    def test_all_native_frames_and_exact_pts_are_audited(self):
        report = self.report
        self.assertEqual(report["status"], "triage_only")
        self.assertIsNone(report["quality_pass"])
        self.assertEqual((report["source"]["width"], report["source"]["height"]), self.size)
        self.assertTrue(report["source"]["native_resolution"])
        self.assertEqual(report["decode"]["decoded_frames"], self.total)
        metrics = [json.loads(line) for line in (self.root / "report.triage" / "frame_metrics.jsonl").read_text().splitlines()]
        pts = [json.loads(line) for line in (self.root / "report.triage" / "decode_pts.jsonl").read_text().splitlines()]
        self.assertEqual([row["frame"] for row in metrics], list(range(80)))
        self.assertEqual([row["frame"] for row in pts], list(range(80)))
        self.assertLess(metrics[19]["mean_luminance"], .02)
        self.assertGreater(metrics[20]["mean_luminance"], .8)
        for record in report["files"]:
            self.assertEqual(triage.digest(self.root / "report.triage" / record["path"]), record["sha256"])

    def test_short_fade_cannot_exempt_an_otherwise_dark_shot(self):
        first = self.report["shots"][0]
        self.assertEqual(first["nonfade_frames"], 17)
        self.assertLess(first["mean_luminance_outside_documented_fades"], .02)
        self.assertIn("near_black_shot", self.codes())
        self.assertIn("cut_luminance_jump", self.codes())
        self.assertGreater(self.report["cuts"][0]["absolute_luma_jump"], .8)

    def test_grain_does_not_hide_freeze_and_semantic_gaps_stay_distinct(self):
        second = self.report["shots"][1]
        self.assertEqual(second["identical_pairs"], 0)
        self.assertGreaterEqual(second["longest_frozen_seconds"], 5.8)
        self.assertIn("structurally_frozen_run", self.codes())
        self.assertEqual(self.report["meaningful_visual_changes"]["longest_gap"]["duration_seconds"], 6)
        self.assertIn("authored_information_gap", self.codes())
        self.assertGreater(self.report["longest_measured_motion_gap"]["duration_seconds"], 5)

    def test_local_text_logo_and_density_are_measured_with_correct_scope(self):
        text = self.report["annotated_checks"]["text_regions"]["measurements"][0]
        self.assertEqual(text["status"], "measured")
        self.assertLess(text["ratio"], 1.2)
        self.assertTrue(text["below_threshold"])
        logo = self.report["annotated_checks"]["logo_regions"]["measurements"][0]
        self.assertTrue(logo["violation"])
        self.assertEqual(self.report["sfx_density"]["events_per_minute"], 0)
        self.assertEqual(self.report["sfx_density"]["ambience_beds_excluded"], 1)
        self.assertIn("no_discrete_sfx_declared", self.codes())

    def test_actual_sfx_kit_cues_and_audio_hashes_are_imported(self):
        from sfx_kit import render_events
        sounds = self.root / "sfx-kit"
        render_events({"schema": "mental-world-sfx-events/1", "fps": "10", "total_frames": 80,
                       "events": [{"id": "click", "category": "mechanical_click", "start_seconds": "2.1", "duration": ".1",
                                   "visual_id": "contrast", "purpose": "A declared comparison cue"},
                                  {"id": "room", "category": "room_tone", "start_seconds": 0, "duration": 8,
                                   "visual_id": "world", "purpose": "A continuous ambience bed"}]}, sounds)
        def use_cues(data):
            data.pop("sfx_events")
            data["sfx_cues"] = {"path": "sfx-kit/cues.json", "sha256": triage.digest(sounds / "cues.json")}
        annotation = self.save_annotations("sfx-cues", use_cues)
        report = triage.quality_triage(self.video, self.manifest, self.new_output("sfx-cues"), annotations=annotation, ffmpeg=FFMPEG)
        self.assertEqual(report["sfx_density"]["status"], "authored_cues_hash_verified")
        self.assertEqual(report["sfx_density"]["discrete_events"], 1)
        self.assertEqual(report["sfx_density"]["ambience_beds_excluded"], 1)
        self.assertEqual(report["sfx_density"]["events_per_minute"], 7.5)
        with (sounds / "sfx.wav").open("ab") as handle: handle.write(b"changed")
        with self.assertRaisesRegex(ValueError, "hash is stale"):
            triage.quality_triage(self.video, self.manifest, self.new_output("stale-sfx"), annotations=annotation, ffmpeg=FFMPEG)

    def test_missing_annotations_are_unverified_and_do_not_pass_quality(self):
        report = triage.quality_triage(self.video, self.manifest, self.new_output("unannotated"), ffmpeg=FFMPEG)
        for name in ("text_regions", "logo_regions", "intentional_fades"):
            self.assertEqual(report["annotated_checks"][name]["status"], "unverified")
        self.assertEqual(report["meaningful_visual_changes"]["status"], "unverified")
        self.assertEqual(report["sfx_density"]["status"], "unverified")
        self.assertIsNone(report["quality_pass"])

    def test_explicit_motivation_suppresses_only_its_jump_warning(self):
        annotations = self.save_annotations("motivated", lambda d: d.update(motivated_cuts=[{"boundary_id": "B01", "reason": "The planned dark-to-light comparison deliberately changes field luminance"}]))
        report = triage.quality_triage(self.video, self.manifest, self.new_output("motivated"), annotations=annotations, ffmpeg=FFMPEG)
        self.assertNotIn("cut_luminance_jump", self.codes(report))
        self.assertIn("near_black_shot", self.codes(report))
        self.assertEqual(report["cuts"][0]["motivation_status"], "authored_declared")

    def test_stale_hashes_bad_regions_and_missing_fields_fail(self):
        changes = [lambda d: d.update(video_sha256="0" * 64), lambda d: d.update(plan_sha256="0" * 64),
                   lambda d: d.update(fps="12"), lambda d: d["text_regions"][0].pop("region"),
                   lambda d: d["text_regions"][0].update(region=[0, 0, 999, 999]),
                   lambda d: d["text_regions"][0]["foreground_mask"].update(sha256="0" * 64),
                   lambda d: d["meaningful_visual_events"][0].pop("new_information")]
        for index, change in enumerate(changes):
            annotation = self.save_annotations("invalid" + str(index), change)
            output = self.new_output("invalid" + str(index))
            with self.subTest(index=index), self.assertRaises(ValueError):
                triage.quality_triage(self.video, self.manifest, output, annotations=annotation, ffmpeg=FFMPEG)
            self.assertFalse(output.exists())

    def test_invalid_design_gate_remains_failed_beside_redesign_metrics(self):
        plan = deepcopy(self.plan)
        plan["shots"][1]["design"] = deepcopy(plan["shots"][0]["design"])
        path = self.root / "duplicate-plan.json"; path.write_text(json.dumps(plan))
        report = triage.quality_triage(self.video, path, self.new_output("duplicate"), ffmpeg=FFMPEG)
        self.assertEqual(report["existing_shot_design_plan_gate"]["status"], "invalid")
        self.assertIn("existing_design_gate_failed", self.codes(report))
        self.assertIsNone(report["quality_pass"])

    def test_source_movie_change_during_decode_invalidates_the_run(self):
        video = self.root / "mutable.mkv"; shutil.copy2(self.video, video)
        replacement = self.root / "replacement.mkv"
        replacement.write_bytes(self.video.read_bytes() + b"\0")
        actual_metric, changed = triage.frame_metrics, False
        def mutate(frame):
            nonlocal changed
            if not changed:
                os.replace(replacement, video); changed = True
            return actual_metric(frame)
        output = self.new_output("changed-source")
        with mock.patch.object(triage, "frame_metrics", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "changed during triage"):
                triage.quality_triage(video, self.manifest, output, ffmpeg=FFMPEG)
        self.assertFalse(output.exists())

    def test_existing_output_source_alias_and_pixel_bound_are_preserved(self):
        for output in (self.output, self.video, self.manifest, self.annotations):
            before = output.read_bytes()
            with self.assertRaises(ValueError):
                triage.quality_triage(self.video, self.manifest, output, ffmpeg=FFMPEG)
            self.assertEqual(output.read_bytes(), before)
        with self.assertRaisesRegex(ValueError, "pixel-memory bound"):
            triage.quality_triage(self.video, self.manifest, self.new_output("too-large"), ffmpeg=FFMPEG, max_pixels=100)

    def test_wrong_count_and_non_square_pixels_are_rejected(self):
        plan = deepcopy(self.plan); plan["total_frames"] = 81; plan["shots"][-1]["end_frame"] = 81
        path = self.root / "wrong-count.json"; path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError, "manifest requires 81"):
            triage.quality_triage(self.video, path, self.new_output("wrong-count-report"), ffmpeg=FFMPEG)
        nonsquare = self.root / "nonsquare.mkv"; self.encode(nonsquare, ("-vf", "setsar=2/1"))
        with self.assertRaisesRegex(ValueError, "non-square"):
            triage.quality_triage(nonsquare, self.manifest, self.new_output("nonsquare"), ffmpeg=FFMPEG)

    def test_real_cli_works_without_ffprobe_and_vfr_fails_exact_grid(self):
        env = dict(os.environ)
        for name in ("FFPROBE", "FFPROBE_PATH"): env.pop(name, None)
        env["PATH"] = str(self.root / "no-tools-on-path")
        output = self.new_output("no-probe")
        command = [sys.executable, str(ROOT / "scripts" / "quality_triage.py"), str(self.video), str(self.manifest),
                   "--output", str(output), "--ffmpeg", FFMPEG]
        result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(output.read_text())
        self.assertEqual(report["source"]["metadata_measurement"]["tool"], "ffmpeg")
        self.assertEqual(report["decode"]["decoded_frames"], 80)
        vfr = self.root / "vfr.mkv"
        self.encode(vfr, ("-vf", r"setpts=PTS+gte(N\,20)"))
        bad = self.new_output("vfr")
        command[2] = str(vfr); command[5] = str(bad)
        result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("constant-FPS", result.stderr)
        self.assertFalse(bad.exists())

    def test_known_hdr_transfer_leaves_text_contrast_unverified(self):
        hdr = self.root / "hdr-tagged.mkv"
        self.encode(hdr, ("-vf", "setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc"), codec="libx264")
        annotation = self.save_annotations("hdr", lambda d: d.update(video_sha256=triage.digest(hdr)))
        report = triage.quality_triage(hdr, self.manifest, self.new_output("hdr"), annotations=annotation, ffmpeg=FFMPEG)
        self.assertEqual(report["color_assumption"]["status"], "unsupported_transfer")
        self.assertIn("unsupported_color_transfer", self.codes(report))
        text = report["annotated_checks"]["text_regions"]["measurements"][0]
        self.assertEqual(text["status"], "unverified")
        self.assertIsNone(text["ratio"])

    def test_timeout_does_not_publish_success(self):
        output = self.new_output("timeout")
        with self.assertRaises(ValueError):
            triage.quality_triage(self.video, self.manifest, output, ffmpeg=FFMPEG, timeout=.001)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
