"""Execute the mixer on synthetic signals; these tests are not a listening review."""
from __future__ import annotations

import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mix_audio as mixer

FFMPEG = shutil.which("ffmpeg")


def write_mono(path, signal, rate=48000):
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, rate, len(signal), "NONE", "NONE"))
        output.writeframes(np.rint(np.clip(signal, -1, 1 - 1 / 32768) * 32768).astype("<i2").tobytes())


def values(path, start=0, end=None):
    layout = mixer._wav_layout(path)
    count = layout["sample_count"]
    if end is None:
        end = count
    with Path(path).open("rb") as handle:
        handle.seek(layout["data_offset"] + start * layout["block_align"])
        block = handle.read((end - start) * layout["block_align"])
    return mixer._values(block, layout).reshape(-1, layout["channels"])


def rms(data):
    return math.sqrt(float(np.mean(data ** 2)))


class AudioMixValidationTests(unittest.TestCase):
    def test_exact_sample_clock_and_invalid_values(self):
        self.assertEqual(mixer.sample_count(duration="1001/30"), 1601600)
        self.assertEqual(mixer.sample_count(duration="1.25"), 60000)
        self.assertEqual(mixer.sample_count(samples=1), 1)
        for kwargs in ({}, {"samples": 1, "duration": "1"}, {"samples": True},
                       {"samples": 0}, {"samples": 1.0}, {"samples": 2 ** 63}, {"duration": "1/7"},
                       {"duration": "NaN"}, {"duration": "inf"}, {"duration": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                mixer.sample_count(**kwargs)

    def test_nonfinite_or_missing_loudness_cannot_pass(self):
        for text in ('{}', '{"input_i":"-inf","input_tp":"-inf","input_lra":"0","input_thresh":"-70","target_offset":"inf"}'):
            with self.assertRaises(mixer.AudioMixError):
                mixer.parse_loudnorm(text)
        with self.assertRaises(mixer.AudioMixError):
            mixer.parse_ebur128("no final summary here")

    def test_true_peak_rounding_is_not_promoted_to_a_pass(self):
        measurement = {"integrated_lufs": -14, "true_peak_upper_bound_dbtp": -0.95}
        self.assertFalse(mixer._loudness_pass(measurement))
        measurement["true_peak_upper_bound_dbtp"] = -1.05
        self.assertTrue(mixer._loudness_pass(measurement))

    def test_float_payload_nonfinite_and_partial_samples_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audio.f32"
            for payload in (b"123", np.array([0.0, np.nan], "<f4").tobytes(),
                            np.array([0.0, np.inf], "<f4").tobytes()):
                path.write_bytes(payload)
                with self.assertRaises(mixer.AudioMixError):
                    mixer._raw_stats(path)


@unittest.skipUnless(FFMPEG, "A local FFmpeg executable is required for real audio mixing tests.")
class AudioMixExecutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="audio mix tests-")
        cls.root = Path(cls.temp.name)
        cls.count, cls.rate = 12 * 48000, 48000
        t = np.arange(cls.count, dtype=np.float64) / cls.rate
        envelope = (((t >= 1) & (t < 3)) | ((t >= 5) & (t < 7))).astype(np.float64)
        # These tones exercise envelope/ducking, not voice quality or diction.
        voice = envelope * (0.19 * np.sin(2 * np.pi * 190 * t) + 0.06 * np.sin(2 * np.pi * 1300 * t))
        mt = np.arange(cls.count + 12000, dtype=np.float64) / cls.rate
        music = 0.15 * np.sin(2 * np.pi * 440 * mt) + 0.06 * np.sin(2 * np.pi * 880 * mt)
        sfx = 0.08 * np.sin(2 * np.pi * 10 * mt) + 0.005 * np.sin(2 * np.pi * 1600 * mt)
        at = np.arange(4 * cls.rate, dtype=np.float64) / cls.rate
        ambience = 0.02 * np.sin(2 * np.pi * 15 * at) + 0.002 * np.sin(2 * np.pi * 750 * at)
        sub = 0.05 * np.sin(2 * np.pi * 30 * t)
        cls.paths = {}
        for name, data in zip((*mixer.STEMS, "sub"), (voice, music, sfx, ambience, sub)):
            path = cls.root / (name + ".wav")
            write_mono(path, data)
            cls.paths[name] = path
        cls.hashes = {name: mixer.file_hash(path) for name, path in cls.paths.items()}
        cls.out = cls.root / "mixed"
        cls.report = mixer.mix_audio(*(cls.paths[name] for name in mixer.STEMS), cls.out,
                                     samples=cls.count, sub=cls.paths["sub"], ffmpeg=FFMPEG)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_four_stems_are_real_pcm24_aligned_from_zero(self):
        self.assertEqual(set(self.report["stems"]), set(mixer.STEMS))
        self.assertFalse((self.out / "sub.wav").exists())
        for name in mixer.STEMS:
            actual = mixer.wav_stats(self.out / f"{name}.wav", expected_samples=self.count)
            self.assertEqual((actual["sample_rate"], actual["channels"], actual["bits_per_sample"]), (48000, 2, 24))
            self.assertEqual(self.report["stems"][name]["timeline_origin_sample"], 0)
            self.assertTrue(actual["payload_verified"])
        self.assertEqual(self.report["inputs"]["music"]["trimmed_samples"], 12000)
        self.assertEqual(self.report["inputs"]["ambience"]["padded_samples"], 8 * 48000)
        self.assertEqual(self.report["inputs"]["voice"]["trimmed_samples"], 0)
        self.assertEqual(rms(values(self.out / "ambience.wav", 5 * 48000, 6 * 48000)), 0)

    def test_voice_chain_uses_committed_raw_processing_and_sources_survive(self):
        chain = self.report["voice_processing"]["filter"]
        for expected in ("highpass=f=80", "deesser=", "ratio=3", "equalizer=f=3000"):
            self.assertIn(expected, chain)
        self.assertNotIn("atempo", chain)
        self.assertNotIn("silenceremove", chain)
        self.assertEqual(self.report["voice_processing"]["status"], "processed_from_raw")
        self.assertTrue(self.report["sources_unchanged"])
        for name, path in self.paths.items():
            self.assertEqual(mixer.file_hash(path), self.hashes[name])

    def test_music_actually_ducks_and_recovers_without_lost_tail(self):
        music = self.out / "music.wav"
        active = rms(values(music, int(2.0 * 48000), int(2.8 * 48000)))
        gap = rms(values(music, int(4.0 * 48000), int(4.8 * 48000)))
        tail = rms(values(music, int(11.0 * 48000), int(11.9 * 48000)))
        self.assertGreater(gap, 0.001)
        self.assertLess(active, gap * 0.7)
        self.assertGreater(tail, gap * 0.95, "Sidechain EOF must not silently discard late music")

    def test_normal_sfx_highpass_preserves_explicit_sub_lane(self):
        signal = values(self.out / "sfx.wav", 48000, 5 * 48000)[:, 0]
        spectrum = np.abs(np.fft.rfft(signal)) * 2 / len(signal)
        hz = np.fft.rfftfreq(len(signal), 1 / 48000)
        ten = spectrum[np.argmin(np.abs(hz - 10))]
        thirty = spectrum[np.argmin(np.abs(hz - 30))]
        self.assertGreater(thirty, 0.015)
        self.assertGreater(thirty, ten * 8)
        self.assertEqual(self.report["routing"]["sub_highpass_hz"], None)
        self.assertEqual(self.report["routing"]["sub_folded_into"], "sfx.wav")

    def test_saved_stems_sum_to_premaster_and_master_graph_is_replayed(self):
        # Independent arithmetic check, not merely trusting a success flag.
        start, end = 2 * 48000, 2 * 48000 + 8192
        total = sum(values(self.out / f"{name}.wav", start, end) for name in mixer.STEMS)
        premaster = values(self.out / "mix_premaster.wav", start, end)
        self.assertLess(float(np.max(np.abs(total - premaster))), 2e-7)
        master = values(self.out / "mix_master.wav", start, end)
        self.assertGreater(float(np.max(np.abs(total - master))), 0.01)
        evidence = self.report["reconstruction"]
        self.assertTrue(evidence["performed"])
        self.assertTrue(evidence["premaster_pcm_bit_exact"])
        self.assertTrue(evidence["master_pcm_bit_exact"])
        self.assertEqual(evidence["master_pcm_sha256"], mixer.wav_stats(self.out / "mix_master.wav")["pcm_sha256"])
        self.assertTrue(any("reconstruct_master" in command["log"] for command in self.report["commands"]))

    def test_independent_pcm_and_encoded_aac_measurements_really_pass(self):
        mastering = self.report["mastering"]
        for key in ("pcm_measurement", "aac_measurement"):
            measurement = mastering[key]
            self.assertLessEqual(abs(measurement["integrated_lufs"] + 14), 1)
            self.assertLessEqual(measurement["true_peak_upper_bound_dbtp"], -1)
            log = (self.out / measurement["log"]).read_text()
            parsed = mixer.parse_ebur128(log)
            self.assertEqual(parsed["integrated_lufs"], measurement["integrated_lufs"])
            self.assertIn("Summary:", log)
        self.assertEqual(mastering["pcm"]["sample_count"], self.count)
        self.assertGreaterEqual(mastering["aac_full_decode"]["sample_count"], self.count)
        self.assertEqual(mastering["aac_sha256"], mixer.file_hash(self.out / "mix_aac_320k.m4a"))
        self.assertIn(mastering["normalization_type"], ("linear", "dynamic"))
        self.assertEqual(self.report["listening_review"], "not_performed_by_this_script")
        self.assertEqual(self.report["music_bpm"], "not_measured_by_this_script")

    def test_existing_and_symlink_destinations_are_preserved(self):
        marker = self.out / "do-not-delete.txt"
        marker.write_text("existing work")
        with self.assertRaises(ValueError):
            mixer.mix_audio(*(self.paths[name] for name in mixer.STEMS), self.out, samples=self.count)
        self.assertEqual(marker.read_text(), "existing work")
        link = self.root / "output-link"
        link.symlink_to(self.out, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            mixer.mix_audio(*(self.paths[name] for name in mixer.STEMS), link, samples=self.count)

    def test_voice_cannot_be_trimmed_to_fit_picture(self):
        output = self.root / "too-short"
        with self.assertRaisesRegex(mixer.AudioMixError, "Narration is never automatically trimmed"):
            mixer.mix_audio(*(self.paths[name] for name in mixer.STEMS), output, samples=self.count - 1)
        self.assertFalse(output.exists())
        reports = list(self.root.glob("too-short.failed-*/mix_report.json"))
        self.assertEqual(len(reports), 1)
        self.assertEqual(json.loads(reports[0].read_text())["status"], "failed")

    def test_silence_cannot_publish_a_successful_narration_mix(self):
        silence = self.root / "silent-voice.wav"
        write_mono(silence, np.zeros(48000))
        output = self.root / "silence"
        with self.assertRaisesRegex(mixer.AudioMixError, "Narration source is silent"):
            mixer.mix_audio(silence, silence, silence, silence, output, samples=48000)
        self.assertFalse(output.exists())

    def test_missed_measurement_gate_preserves_failure_report_without_certification(self):
        output = self.root / "failed-measurement"
        real_ebur = mixer._ebur

        def deliberately_missed_meter(*args, **kwargs):
            measurement = real_ebur(*args, **kwargs)
            # Deliberate fault injection tests the rejection/report branch.
            # It is not presented as the actual fixture's acoustic loudness.
            return {**measurement, "integrated_lufs": -20, "test_fault_injection": True}

        with mock.patch.object(mixer, "_ebur", side_effect=deliberately_missed_meter):
            with self.assertRaisesRegex(mixer.AudioMixError, "delivery target was missed"):
                mixer.mix_audio(*(self.paths[name] for name in mixer.STEMS), output, samples=self.count, voice_prepared=True)
        self.assertFalse(output.exists())
        failed = next(self.root.glob("failed-measurement.failed-*/mix_report.json"))
        report = json.loads(failed.read_text())
        self.assertEqual(report["status"], "failed")
        self.assertFalse(report["mastering"]["passed"])
        self.assertEqual(report["mastering"]["attempts"][0]["pcm_measurement"]["integrated_lufs"], -20)

    def test_shell_shim_rejected_before_any_process_or_output(self):
        shim = self.root / "ffmpeg.cmd"
        shim.write_text("do not execute")
        shim.chmod(0o755)
        output = self.root / "shim"
        with self.assertRaisesRegex(ValueError, "shims"):
            mixer.mix_audio(*(self.paths[name] for name in mixer.STEMS), output, samples=self.count, ffmpeg=str(shim))
        self.assertFalse(output.exists())

    def test_missing_ffprobe_is_not_a_hard_dependency_and_prepared_cli_executes(self):
        output = self.root / "prepared-cli"
        command = [sys.executable, str(ROOT / "scripts" / "mix_audio.py")]
        for name in mixer.STEMS:
            command += ["--" + name, str(self.paths[name])]
        command += ["--out", str(output), "--duration", "12", "--voice-prepared", "--ffmpeg", FFMPEG]
        import os
        env = dict(os.environ)
        env.pop("FFPROBE", None)
        env.pop("FFPROBE_PATH", None)
        env["PATH"] = str(self.root / "empty-path")
        result = subprocess.run(command, capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((output / "mix_report.json").read_text())
        self.assertIsNone(report["tools"]["ffprobe"])
        self.assertEqual(report["voice_processing"]["status"], "caller_supplied_prepared")
        self.assertEqual(report["voice_processing"]["filter"], "bypassed_by_voice_prepared")
        # Default mono->stereo routing is -3.0103 dB per channel, with only PCM
        # rounding on this bypass route. No compressor/deesser is reapplied.
        with wave.open(str(self.paths["voice"]), "rb") as source:
            source.setpos(2 * 48000)
            original = np.frombuffer(source.readframes(8192), "<i2").astype(np.float64) / 32768
        prepared = values(output / "voice.wav", 2 * 48000, 2 * 48000 + 8192)[:, 0]
        self.assertLess(float(np.max(np.abs(prepared - original / math.sqrt(2)))), 3e-7)

    def test_corrupt_wav_payload_is_rejected_by_exact_output_reader(self):
        source = self.out / "voice.wav"
        corrupt = self.root / "truncated.wav"
        corrupt.write_bytes(source.read_bytes()[:-7])
        with self.assertRaises(mixer.AudioMixError):
            mixer.wav_stats(corrupt)


if __name__ == "__main__":
    unittest.main()
