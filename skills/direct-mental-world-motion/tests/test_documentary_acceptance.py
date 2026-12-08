"""Review provenance and perceptual-scope tests, never generated artistic scores."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("documentary_acceptance_tests_module", REPO / "examples/documentary-demo/review_acceptance.py")
review = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = review
spec.loader.exec_module(review)
from documentary_pipeline import _rubric


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return path


class DocumentaryAcceptanceTests(unittest.TestCase):
    """Synthetic records test trust boundaries; no fixture is a rendered film."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="documentary-playback-tests-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = self.root / "original-project"
        source.mkdir()
        movie = source / "film.mp4"
        movie.write_bytes(b"SYNTHETIC TEST FILE: not a movie, not artistic acceptance")
        movie_hash = review.export.sha256(movie)
        ledger = save(source / "ledger.json", {"schema": "mental-world-shot-design/1", "fps": "24", "total_frames": 1440,
                                               "shots": [{"id": "S01", "start_frame": 0, "end_frame": 1440}]})
        scene = save(source / "scene.json", {"width": 1920, "height": 1080, "fps": "24", "total_frames": 1440})
        encode = save(source / "encode.json", {"sha256": movie_hash, "status": "complete", "decode": {
            "decoded_frames": 1440, "fps": "24", "size": [1920, 1080], "pts_verified": True}})
        loudness = save(source / "loudness.json", {"movie_sha256": movie_hash, "passed": True,
            "integrated_lufs": -14, "true_peak_upper_bound_dbtp": -2})
        script = source / "script.txt"; script.write_text("A fictional test script. </script><script>bad()</script>")
        research = source / "sources.md"; research.write_text("Synthetic unit-test fiction; not production evidence.\n")
        profile = save(source / "look_profile.json", {"test_fixture": True})
        board = source / "brand_board.png"; board.write_bytes(b"Synthetic board bytes")
        triage = save(source / "review.json", {"test_fixture": True})
        save(source / "review.review/index.json", {"test_fixture": True})
        artifacts = {("finish", "film"): movie, ("finish", "encode_report"): encode, ("finish", "loudness"): loudness,
                     ("ledger", "ledger"): ledger, ("ledger", "scene"): scene, ("script", "script"): script,
                     ("research", "sources"): research, ("brand_look", "look_profile"): profile,
                     ("brand_look", "brand_board"): board, ("review", "triage"): triage}
        self.source_hashes = {p: review.export.sha256(p) for p in source.rglob("*") if p.is_file()}
        def unchanged():
            for path, digest in self.source_hashes.items():
                self.assertEqual(review.export.sha256(path), digest)
        self.project = SimpleNamespace(root=source, state_sha256="a"*64, artifact=lambda stage, role: artifacts[(stage, role)],
                                       assert_unchanged=unchanged)
        self.packet_root = self.root / "packet"
        with patch.object(review.export, "read_project", return_value=self.project), patch.object(
                review.export, "_media", return_value=(movie, ledger, json.loads(ledger.read_text()), review.Fraction(24), (1920, 1080))):
            self.prepared = review.prepare_packet(source, self.packet_root)
        self.packet = review.export.read_json(self.packet_root / "packet.json")
        self.decisions = review.export.read_json(self.packet_root / "review-decisions.unverified.json")
        self.path = self.packet_root / "review-decisions.json"
        self.gate = save(self.root / "gate.json", {"status": "valid", "stage": "final", "errors": [],
            "movie_sha256": movie_hash, "shot_count": 1, "boundary_count": 0, "visual_quality": "not_certified"})
        self.audio = save(self.root / "audio.json", {"schema": "documentary-demo-audio-review/1", "movie": {"sha256": movie_hash},
            "loudness": {"movie_sha256": movie_hash, "passed": True, "integrated_lufs": -14, "true_peak_upper_bound_dbtp": -2},
            "reconstruction": {"performed": True, "premaster_pcm_bit_exact": True, "master_pcm_bit_exact": True},
            "cue_source_kinds": ["procedural_local", "vendored_cc0_asset"]})

    def completed_declarations(self):
        """Authored synthetic inputs exercise validation, not a review generator."""
        decisions = deepcopy(self.decisions)
        decisions.update(reviewer="Structural unit-test fixture; no perception claimed", completed_at="2026-12-08T12:00:00+00:00")
        decisions["review_scope"] = {key: True for key in decisions["review_scope"]}
        decisions["playback_session"].update(movie_selected_and_hashed=True, browser_media_duration_seconds=60,
            normal_speed_visual_ranges=[[0, 30], [29.5, 60]], audible_ranges=[[0, 60]])
        for row in decisions["categories"]:
            row.update(score=4, review_status="reviewed", observation="Synthetic declared observation for structural validation only.",
                       inspection_scope="script_read" if row["category"] == "Writing" else "playback_with_audio",
                       evidence=[self.packet["files"]["movie"], decisions["packet"]])
            if row["category"] == "Writing":
                row["evidence"] += [self.packet["files"]["script"], self.packet["files"]["research"]]
        return decisions

    def validate(self, decisions=None, *, gate=True, audio=True):
        save(self.path, self.decisions if decisions is None else decisions)
        return review.validate_acceptance(self.packet_root, self.path, self.gate if gate else None, self.audio if audio else None)

    def test_packet_copies_exact_bytes_leaves_sources_and_all_scores_unapproved(self):
        self.assertEqual(self.prepared["status"], "awaiting_actual_review")
        self.assertFalse((self.packet_root / "_INCOMPLETE.json").exists())
        self.assertEqual(review.export.sha256(self.packet_root / "film.mp4"), self.packet["files"]["movie"]["sha256"])
        self.assertTrue(all(row["score"] is None and row["review_status"] == "unverified" for row in self.decisions["categories"]))
        self.assertFalse(any(self.decisions["review_scope"].values()))
        self.project.assert_unchanged()

    def test_valid_technical_reports_cannot_approve_unreviewed_media(self):
        result = self.validate()
        self.assertEqual(result["status"], "not_accepted")
        self.assertTrue(any("audible review" in item for item in result["unresolved"]))
        self.assertEqual(len([item for item in result["unresolved"] if item.endswith(": unverified")]), 9)

    def test_complete_explicit_declarations_are_compatible_with_existing_rubric(self):
        decisions = self.completed_declarations()
        result = self.validate(decisions)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["unresolved"], [])
        context = SimpleNamespace(input=lambda role, required=False: self.path, track=lambda path: path)
        original = _rubric(context, self.packet_root / "film.mp4")
        self.assertEqual(original, decisions)

    def test_partial_normal_speed_or_muted_coverage_cannot_pass(self):
        for field in ("normal_speed_visual_ranges", "audible_ranges"):
            with self.subTest(field=field):
                decisions = self.completed_declarations()
                decisions["playback_session"][field] = [[0, 25], [30, 60]]
                self.assertEqual(self.validate(decisions)["status"], "not_accepted")
        decisions = self.completed_declarations(); decisions["review_scope"]["listening"] = False
        self.assertEqual(self.validate(decisions)["status"], "not_accepted")

    def test_camera_and_editing_scores_from_stills_do_not_pass(self):
        decisions = self.completed_declarations()
        for row in decisions["categories"]:
            if row["category"] in {"Camera", "Editing rhythm"}:
                row["inspection_scope"] = "sampled_frames"
        result = self.validate(decisions)
        self.assertEqual(result["status"], "not_accepted")
        self.assertEqual(len([item for item in result["unresolved"] if "inspection method" in item]), 2)

    def test_below_target_score_and_missing_native_or_audio_evidence_fail_closed(self):
        decisions = self.completed_declarations(); decisions["categories"][0]["score"] = 3
        result = self.validate(decisions, gate=False, audio=False)
        self.assertEqual(result["status"], "not_accepted")
        self.assertIn("Layering/depth: below 4/5", result["unresolved"])
        self.assertIn("Final native design gate is missing", result["unresolved"])

    def test_changed_movie_or_packet_cannot_reuse_decisions(self):
        decisions = self.completed_declarations()
        movie = self.packet_root / "film.mp4"; movie.write_bytes(movie.read_bytes() + b"change")
        with self.assertRaisesRegex(ValueError, "Recorded bytes changed"):
            self.validate(decisions)

    def test_forged_hash_category_duplicate_or_nonfinite_coverage_is_rejected(self):
        decisions = self.completed_declarations(); decisions["movie_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "exact movie hash"):
            self.validate(decisions)
        decisions = self.completed_declarations(); decisions["categories"][0] = deepcopy(decisions["categories"][1])
        with self.assertRaisesRegex(ValueError, "nine existing rubric"):
            self.validate(decisions)
        with self.assertRaisesRegex(ValueError, "finite"):
            review._coverage([[0, float("nan")]], 60, .1)

    def test_stale_gate_bad_loudness_and_missing_procedural_sources_do_not_pass(self):
        gate = review.export.read_json(self.gate); gate["movie_sha256"] = "0"*64; save(self.gate, gate)
        audio = review.export.read_json(self.audio); audio["loudness"]["integrated_lufs"] = -20
        audio["cue_source_kinds"] = ["vendored_cc0_asset"]; save(self.audio, audio)
        result = self.validate(self.completed_declarations())
        self.assertEqual(result["status"], "not_accepted")
        self.assertTrue(any("design gate" in value for value in result["unresolved"]))
        self.assertTrue(any("Independent final audio" in value for value in result["unresolved"]))

    def test_evidence_paths_cannot_escape_packet(self):
        decisions = self.completed_declarations()
        decisions["categories"][0]["evidence"][0] = {"path": "../original-project/film.mp4", "sha256": "a"*64, "size_bytes": 1}
        with self.assertRaisesRegex(ValueError, "traversal"):
            self.validate(decisions)

    def test_html_is_local_data_is_escaped_and_player_script_parses(self):
        page = (self.packet_root / "review.html").read_text()
        self.assertNotIn("</script><script>bad()", page)
        self.assertIn("\\u003c/script\\u003e", page)
        self.assertNotIn("https://", page)
        self.assertNotIn("http://", page)
        if shutil.which("node"):
            source = page.split("<script>", 1)[1].rsplit("</script>", 1)[0]
            path = self.root / "player.cjs"; path.write_text(source)
            result = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_player_pause_seek_speed_and_mute_do_not_fabricate_coverage(self):
        if not shutil.which("node"):
            return
        page = (self.packet_root / "review.html").read_text()
        player = page.split("<script>", 1)[1].rsplit("</script>", 1)[0]
        test = r'''
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const elements=new Map(),events=new Map();let now=0;
function element(id){if(!elements.has(id))elements.set(id,{textContent:'',addEventListener(name,fn){events.set(id+':'+name,fn);}});return elements.get(id);}
Object.assign(element('movie'),{paused:false,currentTime:0,playbackRate:1,seeking:false,ended:false,muted:false,volume:1});
const context=vm.createContext({document:{visibilityState:'visible',getElementById:element,addEventListener(){}},performance:{now:()=>now},console});
vm.runInContext(fs.readFileSync(process.argv[2],'utf8'),context);
vm.runInContext('verified=true',context);
function event(type,t,wall,changes={}){now=wall*1000;Object.assign(element('movie'),{currentTime:t},changes);events.get('movie:'+type)({type});}
event('playing',0,0);event('timeupdate',.25,.25);event('pause',.55,.55,{paused:true});
event('playing',.55,20,{paused:false});event('timeupdate',.8,20.25);event('pause',1,20.45,{paused:true});
assert.equal(vm.runInContext('duration(visual)',context),1); // The pause boundary is retained, wall-clock pause is not.
assert.equal(vm.runInContext('duration(audible)',context),1);
events.get('movie:seeking')({type:'seeking'});event('playing',30,21,{paused:false});event('timeupdate',30.25,21.25);
assert.equal(vm.runInContext('duration(visual)',context),1.25); // Seeking did not fill twenty-nine skipped seconds.
event('ratechange',30.25,21.25,{playbackRate:2});event('timeupdate',31.25,21.75);
assert.equal(vm.runInContext('duration(visual)',context),1.25);
event('ratechange',31.25,21.75,{playbackRate:1,muted:true});event('timeupdate',31.5,22);
assert.equal(vm.runInContext('duration(visual)',context),1.5);assert.equal(vm.runInContext('duration(audible)',context),1.25);
'''
        player_path = self.root / "player.cjs"; player_path.write_text(player)
        test_path = self.root / "test-player.cjs"; test_path.write_text(test)
        result = subprocess.run(["node", str(test_path), str(player_path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_cli_preserves_existing_output_and_unverified_exit_code(self):
        save(self.path, self.decisions)
        output = self.root / "acceptance.json"
        command = [sys.executable, str(REPO / "examples/documentary-demo/review_acceptance.py"), "validate",
                   "--packet", str(self.packet_root), "--decisions", str(self.path), "--out", str(output)]
        first = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(first.returncode, 1, first.stderr)
        before = output.read_bytes()
        second = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(second.returncode, 2)
        self.assertEqual(output.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
