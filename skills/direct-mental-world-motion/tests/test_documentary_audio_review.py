"""Real PCM replay, local cue evidence and compatible supplementary annotations."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("documentary_audio_review_tests_module", REPO / "examples/documentary-demo/verify_audio.py")
review = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = review; spec.loader.exec_module(review)
from build_look_profile import build_profile
from mix_audio import mix_audio
from sfx_kit import render_events, _wav
from quality_triage import quality_triage, _annotations
from validate_shot_design import plan_digest


def save(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return Path(path)


@unittest.skipUnless(shutil.which("ffmpeg"), "Existing native FFmpeg is required for actual audio reconstruction")
class DocumentaryAudioReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="documentary-audio-review-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.profile = cls.root / "direction/look_profile.json"
        build_profile(REPO / "examples/documentary-demo/brands/northvale/brand_kit.json", output=cls.profile, project_bpm=100)
        cls.count = 3 * 48000
        time = np.arange(cls.count) / 48000
        for name, amplitude, frequency in (("voice", .16, 210), ("music", .04, 110), ("ambience", .003, 67)):
            values = amplitude * np.sin(time * 2 * np.pi * frequency)
            _wav(cls.root / (name + ".wav"), np.stack((values, values), axis=1))
        events = {"schema": "mental-world-sfx-events/1", "fps": "24", "total_frames": 72, "sample_rate": 48000, "seed": 671,
                  "events": [{"id": "paper", "visual_id": "S01:hero", "category": "paper_rustle", "cue_frame": 12, "duration": .12, "gain_db": -25},
                             {"id": "click", "visual_id": "S02:graphic", "category": "mechanical_click", "cue_frame": 48, "duration": .08, "gain_db": -25}]}
        render_events(events, cls.root / "cues", cc0_inventory=REPO / "assets/sfx/cc0/inventory.json", look_profile=cls.profile)
        cls.cue_path = cls.root / "cues/cues.json"
        cls.mix = mix_audio(cls.root / "voice.wav", cls.root / "music.wav", cls.root / "cues/sfx.wav", cls.root / "ambience.wav",
                           cls.root / "mix", samples=cls.count, sub=cls.root / "cues/sub.wav", voice_prepared=True, look_profile=cls.profile)
        cls.mix_path = cls.root / "mix/mix_report.json"
        cls.ledger = {"schema": "mental-world-shot-design/1", "fps": "24", "total_frames": 72, "expected_shots": 2,
            "shots": [{"id": name, "start_frame": start, "end_frame": end} for name, start, end in (("S01", 0, 36), ("S02", 36, 72))],
            "boundaries": [{"id": "B01", "from": "S01", "to": "S02", "operation": "dissolve", "start_frame": 33, "cut_frame": 36, "end_frame": 39,
                            "semantic_cause": "An explicitly authored test relationship changes at this boundary."}]}
        cls.scene = {"fps": "24", "total_frames": 72, "shots": deepcopy(cls.ledger["shots"]),
                     "transitions": [{"from": "S01", "to": "S02", "type": "dissolve", "start_frame": 33, "cut_frame": 36, "end_frame": 39}]}
        cls.art = [{"id": "S01", "action_end_frame": 12, "meaning": "The authored first fixture proposition is introduced."},
                   {"id": "S02", "action_end_frame": 48, "meaning": "The authored second fixture proposition changes the relationship."}]

    def test_actual_four_stem_replay_preserves_every_original(self):
        before = {str(path): review.sha256(path) for path in (self.root / "mix").glob("*.wav")}
        result = review.replay_mix(self.mix_path, self.root / "replay", expected_samples=self.count, profile_sha256=review.sha256(self.profile))
        self.assertTrue(result["reconstruction"]["premaster_pcm_bit_exact"])
        self.assertTrue(result["reconstruction"]["master_pcm_bit_exact"])
        self.assertEqual(result["reconstruction"]["master_pcm_sha256"], self.mix["reconstruction"]["master_pcm_sha256"])
        self.assertEqual(set(result["stems"]), {"voice", "music", "sfx", "ambience"})
        self.assertTrue(all(value["sample_count"] == self.count for value in result["stems"].values()))
        self.assertEqual(result["listening_review"], "not_performed")
        self.assertEqual(list((self.root / "replay/work").iterdir()), [])
        self.assertFalse(any((self.root / "replay").glob("*.wav")))
        self.assertEqual(before, {str(path): review.sha256(path) for path in (self.root / "mix").glob("*.wav")})

    def test_injected_master_graph_and_same_duration_stem_change_reject(self):
        damaged = deepcopy(self.mix)
        damaged["mastering"]["attempts"][0]["first_pass"]["input_i"] = "-14,amovie=external"
        with self.assertRaisesRegex(ValueError, "numeric literals"):
            review._safe_master_graph(damaged, self.count)
        damaged = deepcopy(self.mix); damaged["mastering"]["master_filter"] += ",volume=2"
        with self.assertRaisesRegex(ValueError, "Saved graph"):
            review._safe_master_graph(damaged, self.count)
        voice = self.root / "mix/voice.wav"; original = voice.read_bytes()
        try:
            voice.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "Actual audio differs"):
                review.replay_mix(self.mix_path, self.root / "corrupt-replay", expected_samples=self.count, profile_sha256=review.sha256(self.profile))
        finally:
            voice.write_bytes(original)
        self.assertFalse((self.root / "corrupt-replay").exists())

    def test_real_cc0_and_procedural_source_checks_and_bus_corruption(self):
        cues, result = review.verify_cue_provenance(self.cue_path, self.profile, frames=72, fps=24)
        self.assertEqual(result["source_kinds"], ["procedural_local", "vendored_cc0_asset"])
        self.assertEqual(result["events"], 2)
        self.assertTrue(result["selected_cc0_assets"])
        self.assertTrue(all(row["sample_count"] == self.count for row in result["buses"].values()))
        bus = self.root / "cues/sfx.wav"; original = bus.read_bytes()
        try:
            bus.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "bus bytes changed"):
                review.verify_cue_provenance(self.cue_path, self.profile, frames=72, fps=24)
        finally:
            bus.write_bytes(original)
        original = self.cue_path.read_bytes()
        try:
            changed = deepcopy(cues)
            event = next(row for row in changed["events"] if row["provenance"]["source"] == "vendored_cc0_asset")
            event["provenance"]["rights"]["license"] = "Changed unsupported declaration"
            save(self.cue_path, changed)
            with self.assertRaisesRegex(ValueError, "source/rights"):
                review.verify_cue_provenance(self.cue_path, self.profile, frames=72, fps=24)
        finally:
            self.cue_path.write_bytes(original)

    def test_confined_annotations_run_real_supplementary_triage_without_frames(self):
        _, provenance = review.verify_cue_provenance(self.cue_path, self.profile, frames=72, fps="24")
        output = self.root / "annotations"; output.mkdir()
        cue_reference = review.copy_cue_evidence(self.cue_path, output, provenance)
        self.assertEqual((output / "sfx-cues.original.json").read_bytes(), self.cue_path.read_bytes())
        relocated = review.read_json(output / cue_reference["path"])
        for name in ("sfx", "sub", "ambience"):
            item = relocated["files"][name]
            self.assertFalse(Path(item["path"]).is_absolute())
            self.assertTrue((output / item["path"]).is_relative_to(output))
            self.assertEqual(review.sha256(output / item["path"]), item["sha256"])
        movie = self.root / "supplementary-film.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "testsrc2=size=64x36:rate=24:duration=3", "-i", str(self.root / "mix/mix_master.wav"),
                        "-frames:v", "72", "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k", "-t", "3", str(movie)], check=True, capture_output=True)
        ledger = save(self.root / "ledger.json", self.ledger)
        annotations = review.authored_annotations(review.sha256(movie), self.ledger, self.scene, self.art, cue_reference)
        self.assertNotIn("text_regions", annotations)
        self.assertNotIn("logo_regions", annotations)
        self.assertEqual([row["frame"] for row in annotations["meaningful_visual_events"]], [12, 48])
        path = save(output / "annotations.json", annotations)
        validated = _annotations(path, review.sha256(movie), plan_digest(self.ledger), Fraction(24), self.ledger, (64, 36))
        self.assertEqual(validated["sfx"]["status"], "authored_cues_hash_verified")
        result = quality_triage(movie, ledger, output / "supplementary.json", annotations=path, review_evidence=False)
        self.assertNotIn("review_evidence", result)
        self.assertFalse((output / "supplementary.review").exists())
        self.assertEqual(result["annotated_checks"]["text_regions"]["status"], "unverified")
        self.assertEqual(result["annotated_checks"]["logo_regions"]["status"], "unverified")
        self.assertEqual(result["meaningful_visual_changes"]["status"], "authored_declared")
        self.assertEqual(result["sfx_density"]["status"], "authored_cues_hash_verified")
        self.assertIsNone(result["quality_pass"])

    def test_authored_annotations_reject_wrong_real_geometry_and_missing_meaning(self):
        scene = deepcopy(self.scene); scene["transitions"][0]["cut_frame"] += 1
        with self.assertRaisesRegex(ValueError, "boundary differs"):
            review.authored_annotations("a" * 64, self.ledger, scene, self.art, {"path": "cue.json", "sha256": "b" * 64})
        art = deepcopy(self.art); art[0]["meaning"] = ""
        with self.assertRaisesRegex(ValueError, "literal authored meaning"):
            review.authored_annotations("a" * 64, self.ledger, self.scene, art, {"path": "cue.json", "sha256": "b" * 64})

    def test_import_preserves_earlier_demo_module_resolution(self):
        # Use a clean interpreter to exercise actual search order and cache
        # identity without repairing either with mocks inside the assertion.
        code = '''
import importlib.util
from pathlib import Path
import sys
repo = Path(sys.argv[1])
older = repo / "examples/documentary-grade-demo"
newer = repo / "examples/documentary-demo"
sys.path.insert(0, str(older))
spec = importlib.util.spec_from_file_location("review_import_regression", newer / "verify_audio.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
assert str(newer) not in sys.path
import export_demo
assert module.VerifiedProject is export_demo.VerifiedProject
import demo_art, demo_plan
assert Path(demo_art.__file__).resolve() == older / "demo_art.py"
assert Path(demo_plan.__file__).resolve() == older / "demo_plan.py"
assert callable(demo_art.build_art) and demo_plan.BOUNDS[-1] == 349
import run_demo
try:
    run_demo.prepare_project(older / "forbidden-test-output")
except ValueError as exc:
    assert "separate project output" in str(exc)
else:
    raise AssertionError("The existing demo's output protection was bypassed")
assert not (older / "forbidden-test-output").exists()
'''
        result = subprocess.run([sys.executable, "-B", "-c", code, str(REPO)],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
