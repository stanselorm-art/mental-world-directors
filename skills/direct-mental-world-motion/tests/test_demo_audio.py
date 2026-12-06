"""Exercise bundled speech, an original beat grid, and the real four-stem mix.

The numeric assertions do not certify listening quality or sound-to-picture fit.
"""
from __future__ import annotations

import ctypes
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import wave

import numpy as np

REPO = Path(__file__).resolve().parents[3]
DEMO = REPO / "examples" / "documentary-grade-demo"
spec = importlib.util.spec_from_file_location("northline_audio_demo_tests", DEMO / "audio_demo.py")
audio = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = audio
spec.loader.exec_module(audio)
FFMPEG = shutil.which("ffmpeg")


def fixture_plan(prepared):
    return {"schema": "mental-world-demo-plan/1", "fps": "24", "total_frames": 349,
        "timing_basis": "synthetic_timing", "narration": prepared["narration"],
        "formula": audio.equation_values(Fraction(2903, 200), 140),
        "shots": [{"id": f"fixture-{i + 1:02d}", "start_frame": i * 349 // 12,
                   "end_frame": (i + 1) * 349 // 12} for i in range(12)]}


def fixture_events(prepared):
    words = prepared["timing"]["words"]
    return {"schema": "mental-world-sfx-events/1", "fps": "24", "total_frames": 349,
        "sample_rate": 48000, "seed": 19, "events": [
            {"id": "room", "category": "room_tone", "visual_id": "fixture-world",
             "start_seconds": 0, "duration": 349 / 24, "gain_db": -22},
            {"id": "orders", "category": "paper_rustle", "visual_id": "fixture-document",
             "cue_frame": words[7]["start_frame"], "gain_db": -18},
            {"id": "stop", "category": "impact", "visual_id": "fixture-stop",
             "cue_frame": words[19]["start_frame"], "gain_db": -22},
            {"id": "shared", "category": "mechanical_click", "visual_id": "fixture-shared",
             "cue_frame": words[31]["start_frame"], "gain_db": -20},
            {"id": "work", "category": "whoosh", "visual_id": "fixture-moving",
             "cue_frame": words[37]["start_frame"], "gain_db": -20}]}


class BundledDemoScoreTests(unittest.TestCase):
    def test_score_samples_seed_polyphony_and_exact_beat_clock(self):
        timing, _ = audio._bundle()
        first, report = audio.synthesize_score(698000, timing, seed=731)
        again, same_report = audio.synthesize_score(698000, timing, seed=731)
        changed, _ = audio.synthesize_score(698000, timing, seed=732)
        np.testing.assert_array_equal(first, again)
        self.assertEqual(report, same_report)
        self.assertFalse(np.array_equal(first, changed))
        self.assertEqual(first.shape, (698000, 2))
        self.assertTrue(np.isfinite(first).all())
        self.assertGreater(float(np.max(np.abs(first))), .01)
        self.assertLess(float(np.max(np.abs(first))), 1)
        self.assertFalse(np.array_equal(first[:, 0], first[:, 1]))
        self.assertEqual(len({event["instrument"] for event in report["events"]}), 4)
        self.assertGreater(len({event["midi"] for event in report["events"] if event["midi"] is not None}), 12)
        self.assertGreaterEqual(len([e for e in report["events"] if e["sample"] == 0]), 4)
        for event in report["events"]:
            exact = Fraction(event["beat"]) * 48000 * 60 / 140
            self.assertEqual(event["sample"], audio.half_up(exact))
            self.assertLessEqual(abs(exact - event["sample"]), Fraction(1, 2))
        self.assertEqual(report["narrative_envelope"][3]["seconds"], timing["words"][22]["start"])

    def test_changed_bundle_bytes_fail_before_a_tool_or_output(self):
        with tempfile.TemporaryDirectory(prefix="northline corrupt ") as tmp:
            clone = Path(tmp) / "demo"
            shutil.copytree(DEMO / "assets" / "voice", clone / "assets" / "voice")
            shutil.copytree(DEMO / "notices", clone / "notices")
            voice = clone / "assets" / "voice" / "northline-narration.flac"
            content = bytearray(voice.read_bytes())
            content[-24] ^= 1
            voice.write_bytes(content)
            out = Path(tmp) / "project"
            out.mkdir()
            with mock.patch.object(audio, "BUNDLE_DIR", voice.parent), mock.patch.object(audio, "_decode") as decode:
                with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                    audio.prepare_audio(out)
                decode.assert_not_called()
            self.assertFalse((out / "audio-source").exists())


@unittest.skipUnless(FFMPEG, "Local FFmpeg is required for the actual bundled audio integration")
class BundledDemoAudioTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="Northline audio project ")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def prepare(self, fps=24):
        return audio.prepare_audio(self.root, fps=fps, ffmpeg=FFMPEG)

    def test_real_flac_decode_preserves_samples_script_and_actual_payload(self):
        # No synthesizer library may be loaded at runtime; only bundled decode.
        with mock.patch.object(ctypes, "CDLL", side_effect=AssertionError("Runtime TTS is forbidden")):
            prepared = self.prepare()
        self.assertEqual(prepared["duration_seconds"], 14.515)
        self.assertEqual(prepared["sample_count"], 696720)
        self.assertEqual(prepared["narration"]["duration_fraction"], {"numerator": 2903, "denominator": 200})
        self.assertEqual([word["text"] for word in prepared["timing"]["words"]], audio.SCRIPT.split())
        self.assertEqual(len(prepared["timing"]["words"]), 40)
        self.assertEqual(prepared["padding_samples"], 0)
        self.assertFalse(prepared["runtime_synthesis"])
        with wave.open(prepared["voice_path"], "rb") as stream:
            self.assertEqual((stream.getframerate(), stream.getnchannels(), stream.getsampwidth(), stream.getnframes()),
                             (48000, 1, 3, 696720))
            payload = stream.readframes(696721)
        self.assertEqual(len(payload), 696720 * 3)
        self.assertEqual(hashlib.sha256(payload).hexdigest(), prepared["decoded_pcm_sha256"])
        for word in prepared["timing"]["words"]:
            self.assertEqual(word["start_frame"], audio.half_up(Fraction(str(word["start"])) * 24))
            self.assertEqual(word["end_frame"], audio.half_up(Fraction(str(word["end"])) * 24))
        self.assertLess(prepared["timing"]["words"][-1]["end"], 14.515)

    def test_pcm_duration_fallback_without_ffprobe_and_subframe_disclosure(self):
        import media_tools
        real_resolve = media_tools.resolve_tool
        def resolve(name, *args, **kwargs):
            return None if name == "ffprobe" else real_resolve(name, *args, **kwargs)
        with mock.patch.object(media_tools, "resolve_tool", side_effect=resolve):
            prepared = self.prepare(fps=1)
        self.assertEqual(prepared["narration"]["measurement"]["tool"], "python.wave")
        self.assertTrue(prepared["timing"]["frame_conflicts"])
        self.assertTrue(any(w["start_frame"] == w["end_frame"] for w in prepared["timing"]["words"]))
        bundled, _ = audio._bundle()
        self.assertEqual([w["start"] for w in prepared["timing"]["words"]], [w["start"] for w in bundled["words"]])

    def test_existing_prepared_work_and_symlink_are_preserved(self):
        prepared = self.prepare()
        before = Path(prepared["voice_path"]).read_bytes()
        with self.assertRaisesRegex(ValueError, "Existing audio work"):
            self.prepare()
        self.assertEqual(Path(prepared["voice_path"]).read_bytes(), before)
        other = self.root / "other-project"
        other.mkdir()
        try:
            (other / "audio-source").symlink_to(self.root / "audio-source", target_is_directory=True)
        except OSError:
            return  # Windows symlink creation can need a privilege; preservation above still ran.
        with self.assertRaisesRegex(ValueError, "Existing audio work"):
            audio.prepare_audio(other, ffmpeg=FFMPEG)

    def test_changed_master_rejected_before_score_or_mix_publication(self):
        prepared = self.prepare()
        voice = Path(prepared["voice_path"])
        content = bytearray(voice.read_bytes())
        content[-30] ^= 1
        voice.write_bytes(content)
        with self.assertRaisesRegex(ValueError, "does not match"):
            audio.build_audio(self.root, fixture_plan(prepared), fixture_events(prepared), ffmpeg=FFMPEG)
        self.assertFalse((self.root / "audio-score").exists())
        self.assertFalse((self.root / "audio").exists())

    def test_plan_tempo_and_event_frame_grid_cannot_drift(self):
        prepared = self.prepare()
        plan = fixture_plan(prepared)
        plan["formula"] = audio.equation_values(Fraction(2903, 200), 120)
        with self.assertRaisesRegex(ValueError, "140 BPM"):
            audio.build_audio(self.root, plan, fixture_events(prepared), ffmpeg=FFMPEG)
        events = fixture_events(prepared)
        events["fps"] = "30"
        with self.assertRaisesRegex(ValueError, "frame grid"):
            audio.build_audio(self.root, fixture_plan(prepared), events, ffmpeg=FFMPEG)
        self.assertFalse((self.root / "audio-score").exists())

    def test_actual_four_stems_independent_loudness_and_reconstructed_master(self):
        prepared = self.prepare()
        result = audio.build_audio(self.root, fixture_plan(prepared), fixture_events(prepared), ffmpeg=FFMPEG)
        self.assertEqual(result["sample_count"], 698000)
        self.assertEqual(result["narration_padding_in_stem_samples"], 1280)
        self.assertEqual(set(result["stems"]), {"voice", "music", "sfx", "ambience"})
        for path in result["stems"].values():
            stats = audio.wav_stats(path, expected_samples=698000)
            self.assertEqual((stats["sample_rate"], stats["channels"], stats["bits_per_sample"]), (48000, 2, 24))
            self.assertGreater(stats["rms_linear"], 0)
            self.assertLess(stats["peak_linear"], 1)
        for measurement in (result["pcm_loudness"], result["aac_loudness"]):
            self.assertLessEqual(abs(measurement["integrated_lufs"] + 14), 1)
            self.assertLessEqual(measurement["true_peak_upper_bound_dbtp"], -1)
        self.assertTrue(result["reconstruction"]["premaster_pcm_bit_exact"])
        self.assertTrue(result["reconstruction"]["master_pcm_bit_exact"])
        self.assertNotEqual(result["reconstruction"]["premaster_pcm_sha256"], result["reconstruction"]["master_pcm_sha256"])
        with wave.open(prepared["voice_path"], "rb") as stream:
            self.assertEqual(stream.getnframes(), 696720)
        original_hash = hashlib.sha256(Path(result["master_path"]).read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "Existing audio work"):
            audio.build_audio(self.root, fixture_plan(prepared), fixture_events(prepared), ffmpeg=FFMPEG)
        self.assertEqual(hashlib.sha256(Path(result["master_path"]).read_bytes()).hexdigest(), original_hash)


if __name__ == "__main__":
    unittest.main()
