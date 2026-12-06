"""Offline word-evidence import without changing the approved timing allocator.

The PCM fixtures are synthetic tones, deliberately not recordings of the script.
They exercise the honest approximate fallback; they never prove speech alignment.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from align_words import align_audio
from plan_timing import TimingError, build_aligned_plan, build_plan, estimated_duration, measure_audio
from validate_timeline import validate_manifest


class TimingAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.audio = self.root / "narration.wav"
        self.script = self.root / "script.txt"
        self.artifact = self.root / "alignment.json"
        rate = 8000
        samples = np.zeros(12 * rate, dtype=np.int16)
        for start, end in [(0, 3), (4, 7), (8, 12)]:
            t = np.arange((end - start) * rate) / rate
            samples[start * rate:end * rate] = np.rint(9000 * np.sin(2 * np.pi * 220 * t)).astype(np.int16)
        with wave.open(str(self.audio), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(rate)
            output.writeframes(samples.astype("<i2").tobytes())
        self.script.write_text("One clear thought. Another clear thought. A final clear thought.\n", encoding="utf-8")
        self.document = align_audio(self.audio, self.script, output_path=self.artifact,
                                    fps="24", engine="approximate")
        self.narration = measure_audio(self.audio)

    def plan(self, **kwargs):
        return build_aligned_plan(self.narration, self.artifact, **kwargs)

    def write_artifact(self, document):
        self.artifact.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    def cli(self, script, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                              capture_output=True, text=True, timeout=30)

    def test_approved_formula_and_allocation_asts_are_unchanged(self):
        expected = {
            "equation_values": "996889007c57c86b9b8a227b925e284b693b058b29108954077ff5ac7e9d735c",
            "allocate": "f792c0f93dd95a900696dd2cf1e457e958ca1212d0ac11f8e8afdfb8483bb1ef",
            "beat_grid": "1d86cfd456ab9746eb555ff1a96c375e74cfa200a22b27cc34c220db0e07010a",
            "build_plan": "85c68a585de0d66c82e66b00b884cb90198ace2576cd6e87ef7350cedf44b23f",
        }
        functions = {item.name: item for item in ast.parse((SCRIPTS / "plan_timing.py").read_text()).body
                     if isinstance(item, ast.FunctionDef)}
        for name, digest in expected.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256(ast.dump(functions[name], include_attributes=False).encode()).hexdigest(), digest)

    def test_pcm_to_alignment_to_plan_to_validation(self):
        plan = self.plan(fps_value="30", bpm_value=140)
        original = build_plan(self.narration, "30", self.document["segments"], bpm_value=140)
        self.assertEqual(plan["equation"], original["equation"])
        self.assertEqual(plan["shots"], original["shots"])
        self.assertEqual(plan["timing"]["frame_count"], 360)
        self.assertEqual(plan["equation"]["chosen_shots"], 10)
        self.assertEqual(plan["alignment"]["document"], self.document)
        self.assertEqual(plan["alignment"]["document"]["timing_basis"], "approximate_alignment")
        self.assertEqual(plan["alignment"]["document"]["method"], "energy_phrase_syllable_distribution")
        for section in plan["sections"]:
            if section["kind"] == "script_section":
                self.assertEqual(section["timing_basis"], "approximate_alignment")
                self.assertEqual(section["alignment_source"]["artifact_sha256"], plan["alignment"]["sha256"])
        result = validate_manifest(plan, verify_audio=True)
        self.assertEqual(result["status"], "valid", result)
        self.assertTrue(result["alignment_verification"]["artifact_matches"])
        self.assertTrue(any("does not establish word recognition" in text for text in result["warnings"]))

    def test_cli_import_and_validation_use_real_artifact(self):
        output = self.root / "timeline.json"
        completed = self.cli("plan_timing.py", "--audio", self.audio, "--alignment", self.artifact,
                             "--script", self.script, "--fps", "30", "--bpm", "140", "--output", output)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        validated = self.cli("validate_timeline.py", output, "--verify-audio")
        self.assertEqual(validated.returncode, 0, validated.stdout + validated.stderr)
        report = json.loads(validated.stdout)
        self.assertEqual(report["alignment_verification"]["timing_basis"], "approximate_alignment")
        self.assertEqual(report["shot_count"], 10)

    def test_cli_input_modes_and_estimated_audio_are_rejected(self):
        cases = [
            ("--audio", self.audio, "--segments", self.artifact, "--alignment", self.artifact),
            ("--duration", "12", "--alignment", self.artifact),
            ("--audio", self.audio, "--script", self.script),
        ]
        for arguments in cases:
            with self.subTest(arguments=arguments):
                self.assertEqual(self.cli("plan_timing.py", *arguments).returncode, 2)
        with self.assertRaisesRegex(TimingError, "measured --audio"):
            build_aligned_plan(estimated_duration(12), self.artifact)

    def test_changed_audio_with_same_duration_is_rejected(self):
        plan = self.plan()
        raw = bytearray(self.audio.read_bytes())
        raw[-2:] = b"\x01\x00"
        self.audio.write_bytes(raw)
        self.assertEqual(validate_manifest(plan)["status"], "invalid")
        with self.assertRaises(TimingError):
            self.plan()

    def test_exact_script_bytes_are_required_even_for_same_words(self):
        plan = self.plan()
        self.script.write_text(self.script.read_text() + "\n", encoding="utf-8")
        self.assertEqual(validate_manifest(plan)["status"], "invalid")
        with self.assertRaises(TimingError):
            self.plan()

    def test_artifact_byte_hash_detects_staleness(self):
        plan = self.plan()
        self.artifact.write_bytes(self.artifact.read_bytes() + b"\n")
        result = validate_manifest(plan)
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("SHA-256 differs" in error for error in result["errors"]), result)

    def test_unknown_basis_and_approximate_promotion_are_rejected(self):
        for basis in ["invented_alignment", "audio_alignment"]:
            document = copy.deepcopy(self.document)
            document["timing_basis"] = basis
            for word in document["words"]:
                word["timing_basis"] = basis
            for segment in document["segments"]:
                segment["timing_basis"] = basis
            self.write_artifact(document)
            with self.subTest(basis=basis), self.assertRaises(TimingError):
                self.plan()

    def test_wrong_recorded_audio_hash_is_rejected(self):
        document = copy.deepcopy(self.document)
        document["audio"]["sha256"] = "0" * 64
        self.write_artifact(document)
        with self.assertRaises(TimingError):
            self.plan()

    def test_embedded_words_and_section_basis_cannot_be_relabelled(self):
        plan = self.plan()
        mutations = [
            lambda data: data["alignment"]["document"]["words"][0].update(start_seconds=0.125),
            lambda data: data["alignment"]["document"].update(timing_basis="audio_alignment"),
            lambda data: next(section for section in data["sections"] if section["kind"] == "script_section").update(timing_basis="audio_alignment"),
        ]
        for index, mutate in enumerate(mutations):
            changed = copy.deepcopy(plan)
            mutate(changed)
            with self.subTest(index=index):
                self.assertEqual(validate_manifest(changed)["status"], "invalid")

    def test_artifact_provenance_cannot_be_removed_while_sections_claim_it(self):
        plan = self.plan()
        del plan["alignment"]
        result = validate_manifest(plan)
        self.assertEqual(result["status"], "invalid")
        self.assertTrue(any("evidence is missing" in message for message in result["errors"]))

    def test_missing_artifact_is_not_silently_accepted(self):
        plan = self.plan()
        self.artifact.unlink()
        self.assertEqual(validate_manifest(plan)["status"], "invalid")

    def test_exact_byte_relocation_is_supported(self):
        plan = self.plan()
        copies = self.root / "relocated"
        copies.mkdir()
        audio, script, artifact = [copies / path.name for path in [self.audio, self.script, self.artifact]]
        for source, target in zip([self.audio, self.script, self.artifact], [audio, script, artifact]):
            shutil.copyfile(source, target)
            source.unlink()
        result = validate_manifest(plan, audio_path=str(audio), alignment_path=str(artifact), script_path=str(script))
        self.assertEqual(result["status"], "valid", result)
        self.assertEqual(result["alignment_verification"]["script_path"], str(script))

    def test_source_word_frames_are_not_relabelled_for_different_timeline_fps(self):
        plan = self.plan(fps_value="60")
        self.assertEqual(plan["alignment"]["document"]["fps"], self.document["fps"])
        self.assertEqual(plan["alignment"]["document"]["words"], self.document["words"])
        self.assertEqual(plan["timing"]["fps"]["value"], 60)
        self.assertEqual(validate_manifest(plan)["status"], "valid")
        self.assertIn("re-quantize", plan["alignment_notice"])

    def test_import_output_cannot_overwrite_sources(self):
        for path in [self.audio, self.script, self.artifact]:
            before = path.read_bytes()
            completed = self.cli("plan_timing.py", "--audio", self.audio, "--alignment", self.artifact, "--output", path)
            with self.subTest(path=path.name):
                self.assertEqual(completed.returncode, 2)
                self.assertEqual(path.read_bytes(), before)

    def test_existing_manual_bases_remain_distinct(self):
        for basis in ["supplied_unspecified", "authored_visual_window", "audio_alignment", "approximate_alignment"]:
            segments = [{"text": "User supplied timing.", "start_seconds": 0, "end_seconds": 12, "timing_basis": basis}]
            plan = build_plan(self.narration, segments=segments)
            with self.subTest(basis=basis):
                self.assertEqual(validate_manifest(plan)["status"], "valid")
                self.assertNotIn("alignment", plan)
                self.assertIn("Caller-supplied", plan["sections"][0]["timing_provenance"])
        for basis in ["forced_by_guess", {}, []]:
            with self.subTest(basis=basis), self.assertRaises(TimingError):
                build_plan(self.narration, segments=[{"text": "A", "start_seconds": 0, "end_seconds": 12, "timing_basis": basis}])

    def test_phrase_capacity_failure_does_not_change_formula(self):
        segments = [{"text": f"Phrase {i}.", "start_seconds": i, "end_seconds": i + 1,
                     "timing_basis": "approximate_alignment"} for i in range(12)]
        with self.assertRaises(TimingError) as caught:
            build_plan(self.narration, segments=segments)
        self.assertEqual(caught.exception.code, "infeasible_section_capacity")
        self.assertEqual(caught.exception.context["chosen_shots"], 10)


if __name__ == "__main__":
    unittest.main()
