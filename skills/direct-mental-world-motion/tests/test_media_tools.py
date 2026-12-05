"""Regression coverage for measured audio and native media-tool discovery.

These tests use generated local media only. Missing-tool cases do not depend on
what happens to be installed on the test runner, and the FFmpeg integration
cases run against its real parser rather than manufacturing duration metadata.
"""
from __future__ import annotations

import copy
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import media_tools
from plan_timing import TimingError, build_plan, duration_fraction, measure_audio
from validate_timeline import validate_manifest

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def write_pcm(path: Path, *, frames: int, rate: int = 48000,
              channels: int = 1, sample_width: int = 2) -> Path:
    """A PCM frame contains one sample for each channel, at any supported width."""
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(channels)
        audio.setsampwidth(sample_width)
        audio.setframerate(rate)
        audio.writeframes(b"\0" * frames * channels * sample_width)
    return path


def isolated_environment(empty_bin: Path, **overrides: str) -> dict[str, str]:
    """Retain OS essentials while excluding both media commands and overrides."""
    env = dict(os.environ)
    for key in ("FFMPEG_PATH", "FFMPEG", "FFPROBE_PATH", "FFPROBE"):
        env.pop(key, None)
    env["PATH"] = str(empty_bin)
    env.update(overrides)
    return env


class ToolResolutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="media tool paths ")
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def executable(self, relative: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"native executable discovery fixture\n")
        path.chmod(0o755)
        return path

    def test_explicit_native_path_with_spaces_overrides_both_environment_names(self):
        explicit = self.executable("Program Files/Video Tools/ffmpeg.exe")
        preferred = self.executable("preferred/ffmpeg.exe")
        alias = self.executable("alias/ffmpeg.exe")
        result = media_tools.resolve_tool("ffmpeg", str(explicit), environ={
            "FFMPEG_PATH": str(preferred), "FFMPEG": str(alias), "PATH": ""})
        self.assertEqual(Path(result), explicit)

    def test_path_environment_variable_precedes_short_environment_alias(self):
        for name in ("ffmpeg", "ffprobe"):
            with self.subTest(name=name):
                preferred = self.executable(f"preferred/{name}.exe")
                alias = self.executable(f"alias/{name}.exe")
                result = media_tools.resolve_tool(name, environ={
                    name.upper() + "_PATH": str(preferred),
                    name.upper(): str(alias), "PATH": ""})
                self.assertEqual(Path(result), preferred)

    def test_short_environment_alias_is_accepted(self):
        for name in ("ffmpeg", "ffprobe"):
            with self.subTest(name=name):
                binary = self.executable(f"Bundled App/{name}.exe")
                self.assertEqual(Path(media_tools.resolve_tool(name, environ={
                    name.upper(): str(binary), "PATH": ""})), binary)

    def test_path_search_is_used_when_no_override_exists(self):
        filename = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
        binary = self.executable("on-path/" + filename)
        env = {"PATH": str(binary.parent), "PATHEXT": ".COM;.EXE;.BAT;.CMD"}
        self.assertEqual(Path(media_tools.resolve_tool("ffmpeg", environ=env)), binary)

    def test_optional_missing_tool_is_none_and_required_missing_tool_is_an_error(self):
        env = {"PATH": str(self.root / "absent")}
        self.assertIsNone(media_tools.resolve_tool("ffprobe", environ=env))
        with self.assertRaises(media_tools.MediaProbeError):
            media_tools.resolve_tool("ffprobe", required=True, environ=env)

    def test_invalid_explicit_override_never_silently_uses_another_binary(self):
        available = self.executable("available/ffmpeg.exe")
        with self.assertRaises(media_tools.MediaProbeError):
            media_tools.resolve_tool("ffmpeg", str(self.root / "missing.exe"),
                                     environ={"FFMPEG_PATH": str(available), "PATH": ""})

    def test_batch_shims_are_rejected_with_native_executable_guidance(self):
        for suffix in (".bat", ".cmd", ".BAT", ".CMD"):
            with self.subTest(suffix=suffix):
                shim = self.executable("App Tools/ffmpeg" + suffix)
                with self.assertRaisesRegex(media_tools.MediaProbeError, r"(?i)(native|\.exe|shim)"):
                    media_tools.resolve_tool("ffmpeg", str(shim), environ={"PATH": ""})

    def test_tool_command_keeps_windows_paths_and_arguments_separate(self):
        executable = r"C:\Program Files\Video Tools\ffmpeg.exe"
        arguments = ["-i", r"C:\Users\Editor\My Project\voice master.wav",
                     "-metadata", "title=one; two & three", "output movie.mp4"]
        command = media_tools.tool_command(executable, arguments)
        self.assertEqual(command, [executable, *arguments])
        self.assertIsInstance(command, list)
        self.assertEqual(arguments[1], r"C:\Users\Editor\My Project\voice master.wav")

    def test_tool_command_rejects_windows_batch_shim_without_starting_a_shell(self):
        for executable in (r"C:\Program Files\Video Tools\ffmpeg.bat", "ffprobe.CMD"):
            with self.subTest(executable=executable):
                with self.assertRaisesRegex(media_tools.MediaProbeError, r"(?i)(native|\.exe|shim)"):
                    media_tools.tool_command(executable, ["-version"])


class WaveFallbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="wave-duration-")
        self.root = Path(self.temp.name)
        self.empty_bin = self.root / "empty-bin"
        self.empty_bin.mkdir()
        self.environment = patch.dict(os.environ, isolated_environment(self.empty_bin), clear=True)
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.temp.cleanup()

    def fixture(self) -> Path:
        return write_pcm(self.root / "stereo 24 bit.wav", frames=48001,
                         channels=2, sample_width=3)

    def test_stereo_24_bit_sample_count_is_exact_without_any_media_tool(self):
        path = self.fixture()
        result = measure_audio(path)
        evidence = result["measurement"]
        self.assertEqual(result["mode"], "measured_audio")
        self.assertEqual(result["unit"], "seconds")
        self.assertEqual(duration_fraction(result), Fraction(48001, 48000))
        self.assertEqual(result["duration_seconds"], 48001 / 48000)
        self.assertEqual(result["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(result["size_bytes"], path.stat().st_size)
        self.assertEqual(evidence["tool"], "python.wave")
        self.assertEqual(evidence["sample_count"], 48001)
        self.assertEqual(int(evidence["sample_rate"]), 48000)
        self.assertEqual(evidence["duration_source"], "pcm_sample_count / sample_rate")
        self.assertEqual(evidence["precision"], "sample_exact")

    def test_fractional_second_duration_does_not_round_to_container_centiseconds(self):
        for rate, frames, channels, width in ((44100, 44101, 1, 2), (48000, 7, 2, 3),
                                              (22050, 22051, 1, 1)):
            with self.subTest(rate=rate, frames=frames, width=width):
                path = write_pcm(self.root / f"pcm-{rate}-{frames}.wav", frames=frames,
                                 rate=rate, channels=channels, sample_width=width)
                measured = measure_audio(path)
                self.assertEqual(duration_fraction(measured), Fraction(frames, rate))
                self.assertEqual(measured["measurement"]["sample_count"], frames)

    def test_truncated_pcm_payload_is_rejected_instead_of_trusting_the_header(self):
        path = self.fixture()
        payload = path.read_bytes()
        # Keep the advertised RIFF/data sizes but remove complete PCM frames.
        path.write_bytes(payload[:-600])
        with self.assertRaises(TimingError):
            measure_audio(path)

    def test_partial_final_pcm_frame_is_rejected(self):
        path = self.fixture()
        path.write_bytes(path.read_bytes()[:-1])
        with self.assertRaises(TimingError):
            measure_audio(path)

    def test_empty_and_malformed_audio_cannot_become_an_estimate(self):
        empty = write_pcm(self.root / "empty.wav", frames=0)
        malformed = self.root / "malformed.wav"
        malformed.write_bytes(b"RIFF\x24\x00\x00\x00WAVEthis is not PCM")
        for path in (empty, malformed, self.root / "missing.wav"):
            with self.subTest(path=path.name):
                with self.assertRaises(TimingError):
                    measure_audio(path)

    def test_measured_fallback_round_trip_preserves_formula_and_source_rechecks(self):
        path = write_pcm(self.root / "twenty-four.wav", frames=24 * 48000)
        plan = build_plan(measure_audio(path), "30", bpm_value=140)
        self.assertEqual(plan["equation"]["rounded_shots"], 20)
        self.assertEqual(len(plan["shots"]), 20)
        self.assertEqual(plan["timing"]["frame_count"], 720)
        result = validate_manifest(plan, verify_audio=True)
        self.assertEqual(result["status"], "valid", result["errors"])
        self.assertEqual(result["audio_verification"]["measurement"]["tool"], "python.wave")
        self.assertTrue(result["audio_verification"]["hash_matches"])
        self.assertTrue(result["audio_verification"]["duration_matches"])

    def test_fallback_metadata_tampering_is_rejected(self):
        plan = build_plan(measure_audio(self.fixture()))
        mutations = {
            "sample_count": 48002,
            "sample_rate": 44100,
            "duration_source": "guessed from script length",
            "precision": "estimated",
            "tool": "fabricated_probe",
            "payload_verified": False,
        }
        for key, value in mutations.items():
            with self.subTest(field=key):
                bad = copy.deepcopy(plan)
                bad["narration"]["measurement"][key] = value
                result = validate_manifest(bad)
                self.assertEqual(result["status"], "invalid", (key, result))

    def test_wave_measurement_cannot_be_relabelled_as_ffprobe_evidence(self):
        plan = build_plan(measure_audio(self.fixture()))
        plan["narration"]["measurement"]["tool"] = "ffprobe"
        result = validate_manifest(plan)
        self.assertEqual(result["status"], "invalid", result)

    def test_malformed_measurement_types_report_invalid_instead_of_crashing(self):
        plan = build_plan(measure_audio(self.fixture()))
        for field, value in (("tool", []), ("tool", {}), ("duration_source", [])):
            with self.subTest(field=field, value=value):
                bad = copy.deepcopy(plan)
                if field == "duration_source":
                    bad["narration"]["measurement"]["tool"] = "ffprobe"
                bad["narration"]["measurement"][field] = value
                self.assertEqual(validate_manifest(bad)["status"], "invalid")

    def test_changed_audio_bytes_are_detected_even_if_duration_is_unchanged(self):
        path = self.fixture()
        plan = build_plan(measure_audio(path))
        payload = bytearray(path.read_bytes())
        payload[-1] = 1
        path.write_bytes(payload)
        result = validate_manifest(plan, verify_audio=True)
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("SHA-256" in message for message in result["errors"]), result)

    def test_cli_measure_and_verify_work_without_ffprobe_or_ffmpeg(self):
        path = self.fixture()
        command = [sys.executable, str(SCRIPTS / "plan_timing.py"), "--audio", str(path),
                   "--fps", "30", "--bpm", "140"]
        measured = subprocess.run(command, capture_output=True, text=True, timeout=30,
                                  check=False, env=dict(os.environ))
        self.assertEqual(measured.returncode, 0, measured.stderr)
        plan = json.loads(measured.stdout)
        self.assertEqual(plan["narration"]["measurement"]["tool"], "python.wave")
        manifest = self.root / "plan.json"
        manifest.write_text(json.dumps(plan), encoding="utf-8")
        verified = subprocess.run([sys.executable, str(SCRIPTS / "validate_timeline.py"),
                                   str(manifest), "--verify-audio"],
                                  capture_output=True, text=True, timeout=30,
                                  check=False, env=dict(os.environ))
        self.assertEqual(verified.returncode, 0, verified.stderr or verified.stdout)
        self.assertEqual(json.loads(verified.stdout)["status"], "valid")


@unittest.skipUnless(FFMPEG, "Local FFmpeg is required for real non-WAV integration")
class FFmpegFallbackIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ffmpeg-fallback-")
        self.root = Path(self.temp.name)
        self.empty_bin = self.root / "empty-bin"
        self.empty_bin.mkdir()
        self.wav = write_pcm(self.root / "source.wav", frames=112561, channels=2)
        self.flac = self.root / "narration master.flac"
        result = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-i", str(self.wav),
                                 "-c:a", "flac", str(self.flac)],
                                capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.environment = patch.dict(os.environ, isolated_environment(
            self.empty_bin, FFMPEG_PATH=FFMPEG), clear=True)
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.temp.cleanup()

    def test_non_wav_ffmpeg_fallback_reports_measured_but_rounded_duration(self):
        result = measure_audio(self.flac, ffmpeg=FFMPEG)
        evidence = result["measurement"]
        self.assertEqual(result["mode"], "measured_audio")
        self.assertEqual(evidence["tool"], "ffmpeg")
        self.assertEqual(evidence["precision"], "container_rounded")
        self.assertEqual(evidence["duration_source"], "container.duration_from_ffmpeg_stderr")
        self.assertEqual(evidence["duration_resolution_seconds"], 0.01)
        self.assertLessEqual(abs(result["duration_seconds"] - 112561 / 48000), 0.010001)
        self.assertEqual(result["sha256"], hashlib.sha256(self.flac.read_bytes()).hexdigest())
        plan = build_plan(result)
        checked = validate_manifest(plan, verify_audio=True, ffmpeg=FFMPEG)
        self.assertEqual(checked["status"], "valid", checked["errors"])

    def test_rounded_measurement_cannot_claim_sample_exact_precision(self):
        plan = build_plan(measure_audio(self.flac, ffmpeg=FFMPEG))
        plan["narration"]["measurement"]["precision"] = "sample_exact"
        result = validate_manifest(plan)
        self.assertEqual(result["status"], "invalid", result)

    def test_corrupt_non_wav_does_not_acquire_a_guessed_duration(self):
        self.flac.write_bytes(b"not an audio file")
        with self.assertRaises(TimingError):
            measure_audio(self.flac, ffmpeg=FFMPEG)

    @unittest.skipUnless(FFPROBE, "Local FFprobe is required to check preferred probing")
    def test_explicit_ffprobe_is_preferred_when_both_native_tools_are_available(self):
        result = measure_audio(self.wav, ffprobe=FFPROBE, ffmpeg=FFMPEG)
        self.assertEqual(result["measurement"]["tool"], "ffprobe")
        self.assertEqual(duration_fraction(result), Fraction(112561, 48000))


if __name__ == "__main__":
    unittest.main()
