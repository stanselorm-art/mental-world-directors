"""Execute the guide's actual commands; synthetic audio is not a listening test."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FFMPEG = shutil.which("ffmpeg")
GUIDE = ROOT / "references" / "voice-recording-guide.md"


@unittest.skipUnless(FFMPEG, "A local FFmpeg executable is required to execute the voice guide.")
class VoiceGuideExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="voice-guide-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.voice = self.root / "assets" / "voice"
        self.voice.mkdir(parents=True)
        document = GUIDE.read_text(encoding="utf-8")
        code = re.search(r"<!-- voice-preparation-python:start -->\s*```python\n(.*?)\n```", document, re.S)
        self.assertIsNotNone(code, "The executable guide block is missing.")
        self.prepare = self.root / "prepare_voice.py"
        self.prepare.write_text(code.group(1) + "\n", encoding="utf-8")
        command = re.search(r"<!-- voice-analysis-command:start -->\s*```bash\n(.*?)\n```", document, re.S)
        self.assertIsNotNone(command, "The exact analysis command is missing.")
        self.analysis_argv = shlex.split(command.group(1))
        self.assertEqual(self.analysis_argv[0], "ffmpeg")
        self.analysis_argv[0] = FFMPEG
        self.source = self.voice / "Voiceover_Edit.wav"
        self.rate, self.count = 48000, 16 * 48000
        t = np.arange(self.count, dtype=np.float64) / self.rate
        rng = np.random.default_rng(6081)
        envelope = 0.5 + 0.5 * np.sin(2 * np.pi * 2.3 * t) ** 2
        envelope *= np.where((t % 4) < 3.1, 1.0, 0.02)
        signal = envelope * (0.105 * np.sin(2 * np.pi * 190 * t) + 0.04 * np.sin(2 * np.pi * 1300 * t))
        signal += 0.0006 * rng.standard_normal(self.count) + 0.003 * np.sin(2 * np.pi * 40 * t)
        self.write_pcm24(signal)

    def write_pcm24(self, signal):
        integer = np.rint(np.clip(signal, -1, 1 - 2 ** -23) * 2 ** 23).astype("<i4")
        payload = integer.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
        with wave.open(str(self.source), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(3)
            output.setframerate(self.rate)
            output.writeframes(payload)

    def prepare_master(self, output):
        return subprocess.run([sys.executable, str(self.prepare), str(self.source), str(output), "--ffmpeg", FFMPEG],
                              cwd=self.root, capture_output=True, text=True, timeout=60)

    def test_exact_documented_first_pass_executes(self):
        before = self.source.read_bytes()
        result = subprocess.run(self.analysis_argv, cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stderr, r'"input_i"\s*:\s*"-?\d+(?:\.\d+)?"')
        self.assertRegex(result.stderr, r'"input_tp"\s*:\s*"-?\d+(?:\.\d+)?"')
        self.assertEqual(self.source.read_bytes(), before)
        self.assertFalse((self.voice / "Voiceover_Master.wav").exists())

    def test_two_pass_code_preserves_samples_and_measures_output(self):
        source_hash = hashlib.sha256(self.source.read_bytes()).hexdigest()
        output = self.voice / "Voiceover_Master.wav"
        result = self.prepare_master(output)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(output.with_suffix(".voice-report.json").read_text())
        self.assertEqual(report["status"], "ready_for_human_review")
        self.assertEqual(report["source"]["sha256"], source_hash)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), source_hash)
        self.assertEqual(report["output"]["sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
        self.assertEqual(report["source"]["sample_count"], self.count)
        self.assertEqual(report["output"]["sample_count"], self.count)
        with wave.open(str(output), "rb") as audio:
            self.assertEqual((audio.getframerate(), audio.getsampwidth(), audio.getnchannels(), audio.getnframes()),
                             (48000, 3, 1, self.count))
            self.assertEqual(len(audio.readframes(self.count + 1)), self.count * 3)
        self.assertTrue(report["same_sample_count"])
        self.assertTrue(report["loudness_and_peak_passed"])
        measured = report["output_measurement"]
        self.assertLessEqual(abs(float(measured["input_i"]) + 18), 0.5)
        self.assertLessEqual(float(measured["input_tp"]), -2.9)
        summary = report["ebur128_log"].split("Summary:")[-1]
        integrated = re.search(r"Integrated loudness:\s+I:\s+(-?[\d.]+) LUFS", summary)
        peak = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+) dBFS", summary)
        self.assertIsNotNone(integrated, summary)
        self.assertIsNotNone(peak, summary)
        self.assertLessEqual(abs(float(integrated.group(1)) + 18), 0.5)
        self.assertLessEqual(float(peak.group(1)), -2.9)
        self.assertEqual(report["listening_review"], "not_performed_by_this_script")
        self.assertIn("not measure or certify a final mixed film", report["scope"])

    def test_silence_and_existing_destinations_are_not_published_as_new_masters(self):
        existing = self.voice / "existing.wav"
        existing.write_bytes(b"preserve this existing file")
        result = self.prepare_master(existing)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(existing.read_bytes(), b"preserve this existing file")
        self.write_pcm24(np.zeros(self.count))
        silent_output = self.voice / "silent-master.wav"
        result = self.prepare_master(silent_output)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(silent_output.exists())

    def test_shell_shim_is_rejected_before_execution(self):
        shim = self.root / "ffmpeg.cmd"
        shim.write_text("this shell shim must not execute\n")
        shim.chmod(0o755)
        output = self.voice / "shim-master.wav"
        result = subprocess.run([sys.executable, str(self.prepare), str(self.source), str(output), "--ffmpeg", str(shim)],
                                cwd=self.root, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("shell shims are not supported", result.stderr)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
