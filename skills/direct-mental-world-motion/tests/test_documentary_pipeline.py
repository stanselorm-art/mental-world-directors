"""Real checkpoints, source invalidation, approvals and native-render resume."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import documentary_pipeline as dp


CALLS = []
AUTHORIZATION = {"scope": "fictional_demo_execution", "actor": "user",
                 "statement": "Render both fictional demonstration fixtures and finish the authorized work."}


def fixture_handler(ctx):
    CALLS.append(ctx.stage)
    prior = None
    if ctx.stage != dp.STAGES[0]:
        prior = dp.file_hash(ctx.artifact(dp.STAGES[dp.STAGES.index(ctx.stage) - 1], "artifact"))
    source = ctx.input("source", False)
    content = source.read_text() if source else None
    number = ctx.previous.get("pass", 0) + 1
    output = ctx.write_json(f"pass-{number}.json", {"stage": ctx.stage, "prior": prior, "content": content, "pass": number})
    return dp.StageResult({"artifact": output}, complete=number >= ctx.options.get("passes", 1),
                          metadata={"scope": "Test fixture; no film acceptance is asserted"}, progress={"pass": number})


def alternate_fixture(ctx):
    return fixture_handler(ctx)


def modifying_handler(ctx):
    source = ctx.input("source")
    source.write_text("changed during execution")
    return dp.StageResult({"artifact": ctx.write_json("result.json", {"complete": True})})


def missing_output_handler(ctx):
    return dp.StageResult({"artifact": ctx.output("not-rendered.png")})


def helper_tracking_handler(ctx):
    ctx.track(ctx.project_root / "helper.py")
    return fixture_handler(ctx)


def small_scene_handler(ctx):
    profile = ctx.artifact("brand_look", "look_profile")
    colors = dp.read_json(profile)["palette"]
    roles = [("background", "base", 1800), ("midground", "paper", 0),
             ("foreground", "primary_accent", -600), ("atmosphere", "ink", -700)]
    scene = {"schema": "mental-world-compositor/1", "width": 64, "height": 48, "fps": 24,
             "total_frames": 6, "seed": 19, "look_profile": str(profile),
             "motion_blur": {"subframes": 3, "shutter": .5}, "transitions": [],
             "shots": [{"id": "unit-fixture", "start_frame": 0, "end_frame": 6,
                        "camera": {"keyframes": [{"frame": 0, "x": -2}, {"frame": 5, "x": 2}]},
                        "layers": [{"id": role, "role": role, "kind": "shape", "size": [24, 24],
                                    "shape": "ellipse", "fill": colors[color], "x": 32, "y": 24, "z": depth,
                                    "opacity": .08 if role == "atmosphere" else 1}
                                   for role, color, depth in roles]}]}
    return dp.StageResult({"scene": ctx.write_json("scene.json", scene)}, metadata={"scope": "Tiny renderer-adapter fixture; not a full-film acceptance example"})


def fixture_asset_handler(ctx):
    return dp.StageResult({"request": ctx.write_json("request.json", {"procedural": True})})


def fixture_sequence_handler(ctx):
    return dp.StageResult({"sequence": ctx.write_json("sequence-proof.json", {"scope": "Sequence execution is tested independently; this unit fixture targets native picture resume"})})


def config():
    return {"schema": dp.SCHEMA, "purpose": "fictional_demo", "stages":
            {stage: {"handler": "fixture", "inputs": {}, "options": {}} for stage in dp.STAGES}}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="documentary-pipeline-test-")
        self.root = Path(self.temporary.name)
        CALLS.clear()
        self.config = config()
        self.handlers = {"fixture": fixture_handler}

    def tearDown(self):
        self.temporary.cleanup()

    def pipeline(self, authorized=False, **kwargs):
        return dp.Pipeline(self.root, self.config, handlers=self.handlers,
                           execution_authorization=AUTHORIZATION if authorized else None, **kwargs)

    def test_normal_project_stops_at_each_real_gate_and_reuses_completed_bytes(self):
        self.config["purpose"] = "production"
        pipeline = self.pipeline()
        for gate in ("brand_look", "script", "styleframes"):
            state = pipeline.run()
            self.assertEqual((state["status"], state["next_stage"]), ("awaiting_approval", gate))
            self.assertEqual(state["gate"]["stage"], gate)
            self.assertTrue(all((self.root / item["path"]).is_file() for item in state["gate"]["artifacts"].values()))
            with self.assertRaisesRegex(ValueError, "current pending gate"):
                pipeline.approve(gate, "0" * 64, "user", "An actual approval")
            pipeline.approve(gate, state["gate"]["digest"], "user", "Approved these exact reviewed artifacts.")
        final = pipeline.run()
        self.assertEqual(final["status"], "complete")
        self.assertEqual(CALLS, list(dp.STAGES))
        resumed = self.pipeline().run()
        self.assertEqual(resumed["status"], "complete")
        self.assertEqual(CALLS, list(dp.STAGES))
        self.assertIn("not visual", resumed["notice"])

    def test_fictional_execution_authorization_is_never_marked_visual_approval(self):
        state = self.pipeline(True).run()
        self.assertEqual(state["status"], "complete")
        for gate in dp.GATES:
            approval = state["stages"][gate]["approval"]
            self.assertEqual(approval["status"], "execution_authorized_unreviewed")
            self.assertEqual(approval["review_status"], "not_reviewed")
            self.assertEqual(approval["authorization"], AUTHORIZATION)
            self.assertEqual(approval["checkpoint_digest"], state["stages"][gate]["checkpoint_digest"])

    def test_demo_authorization_is_rejected_for_ordinary_production(self):
        self.config["purpose"] = "production"
        with self.assertRaisesRegex(ValueError, "fictional demonstration"):
            self.pipeline(True)

    def test_changed_gate_artifact_invalidates_stale_approval_and_preserves_prior_files(self):
        pipeline = self.pipeline()
        state = pipeline.run()
        digest = state["gate"]["digest"]
        path = self.root / state["gate"]["artifacts"]["artifact"]["path"]
        path.write_text("changed board")
        with self.assertRaisesRegex(ValueError, "unchanged artifact digest"):
            pipeline.approve("brand_look", digest, "user", "Approved the earlier image")
        self.assertEqual(path.read_text(), "changed board")
        new = pipeline.run()
        self.assertNotEqual(new["gate"]["digest"], digest)
        self.assertEqual(new["history"][-1]["invalidated_from"], "brand_look")
        self.assertEqual(CALLS.count("brief"), 1)
        self.assertEqual(CALLS.count("brand_look"), 2)

    def test_source_change_invalidates_that_stage_and_all_later_approvals(self):
        source = self.root / "script-source.txt"
        source.write_text("first spoken revision")
        self.config["stages"]["script"]["inputs"]["source"] = source.name
        state = self.pipeline(True).run()
        old_outputs = [self.root / record["artifacts"]["artifact"]["path"] for record in state["stages"].values()]
        source.write_text("second spoken revision")
        refreshed = self.pipeline(True).refresh()
        self.assertEqual(refreshed["next_stage"], "script")
        self.assertNotIn("script", refreshed["stages"])
        self.assertIn("brand_look", refreshed["stages"])
        self.assertTrue(all(path.exists() for path in old_outputs))
        new = self.pipeline(True).run(until="script")
        self.assertEqual(new["status"], "stopped")
        self.assertEqual(CALLS.count("brief"), 1)
        self.assertEqual(CALLS.count("script"), 2)

    def test_custom_handler_and_helper_source_changes_are_bound(self):
        helper = self.root / "helper.py"
        helper.write_text("VERSION = 1\n")
        self.config["stages"]["script"]["source_files"] = [helper.name]
        self.pipeline(True).run()
        helper.write_text("VERSION = 2\n")
        state = self.pipeline(True).refresh()
        self.assertEqual(state["next_stage"], "script")
        self.handlers["fixture"] = alternate_fixture
        state = self.pipeline(True).refresh()
        self.assertEqual(state["next_stage"], "brief")

    def test_discovered_tracked_dependency_change_is_not_ignored(self):
        helper = self.root / "helper.py"
        helper.write_text("version one")
        self.handlers["fixture"] = helper_tracking_handler
        self.pipeline(True).run(until="brief")
        helper.write_text("version two")
        state = self.pipeline(True).refresh()
        self.assertEqual(state["next_stage"], "brief")
        self.assertNotIn("brief", state["stages"])

    def test_incomplete_handler_resumes_progress_without_rerunning_prior_stages(self):
        self.config["stages"]["render"]["options"]["passes"] = 2
        first = self.pipeline(True).run()
        self.assertEqual((first["status"], first["next_stage"]), ("incomplete", "render"))
        workdir = first["stages"]["render"]["workdir"]
        saved = self.root / first["stages"]["render"]["artifacts"]["artifact"]["path"]
        saved_hash = dp.file_hash(saved)
        second = self.pipeline(True).run()
        self.assertEqual(second["status"], "complete")
        self.assertEqual(second["stages"]["render"]["workdir"], workdir)
        self.assertEqual(second["stages"]["render"]["progress"]["pass"], 2)
        self.assertEqual(dp.file_hash(saved), saved_hash)
        self.assertEqual(CALLS.count("brief"), 1)
        self.assertEqual(CALLS.count("render"), 2)

    def test_changed_input_during_execution_fails_without_advancing(self):
        source = self.root / "input.txt"
        source.write_text("original")
        self.config["stages"]["brief"]["inputs"]["source"] = source.name
        self.handlers["fixture"] = modifying_handler
        with self.assertRaisesRegex(ValueError, "changed during execution"):
            self.pipeline(True).run()
        state = dp.read_json(self.root / "project_state.json")
        self.assertEqual(state["status"], "failed")
        self.assertNotIn("brand_look", state["stages"])

    def test_missing_handler_artifact_is_not_a_completion(self):
        self.handlers["fixture"] = missing_output_handler
        with self.assertRaisesRegex(ValueError, "missing artifact"):
            self.pipeline(True).run()
        self.assertEqual(dp.read_json(self.root / "project_state.json")["status"], "failed")

    def test_missing_declared_input_pauses_before_executing_any_handler(self):
        self.config["stages"]["brief"]["inputs"]["source"] = "missing.txt"
        state = self.pipeline(True).run()
        self.assertEqual(state["status"], "awaiting_input")
        self.assertEqual(CALLS, [])

    def test_json_cannot_request_commands_imports_or_network(self):
        bad = deepcopy(self.config)
        bad["stages"]["brief"]["command"] = "touch should-not-exist"
        with self.assertRaisesRegex(ValueError, "Unsupported brief"):
            dp.Pipeline(self.root, bad, self.handlers)
        bad = deepcopy(self.config)
        bad["stages"]["brief"]["handler"] = "untrusted.module:run"
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            dp.Pipeline(self.root, bad, self.handlers)
        bad = deepcopy(self.config)
        bad["stages"]["brief"]["inputs"]["source"] = "https://invalid.example/source.txt"
        with self.assertRaisesRegex(ValueError, "local files"):
            dp.Pipeline(self.root, bad, self.handlers)
        with patch.object(subprocess, "run", side_effect=AssertionError("No process requested")), patch.object(socket, "create_connection", side_effect=AssertionError("No network requested")):
            self.assertEqual(self.pipeline(True).run()["status"], "complete")
        self.assertFalse((self.root / "should-not-exist").exists())

    def test_paths_symlinks_and_parent_traversal_are_rejected(self):
        real = self.root / "real.txt"
        real.write_text("actual")
        link = self.root / "alias.txt"
        link.symlink_to(real)
        for source in (link.name, "../outside"):
            with self.subTest(source=source):
                self.config["stages"]["brief"]["inputs"] = {"source": source}
                with self.assertRaises(ValueError):
                    self.pipeline()

    def test_local_paths_with_spaces_and_safe_punctuation_execute_normally(self):
        # The previous blanket colon rejection also rejected valid POSIX
        # names and every native Windows absolute drive path.
        source = self.root / "approved source.txt"
        source.write_text("Exact local source")
        self.config["stages"]["brief"]["inputs"] = {"source": str(source)}
        state = self.pipeline(True).run(until="brief")
        output = self.root / state["stages"]["brief"]["artifacts"]["artifact"]["path"]
        self.assertEqual(dp.read_json(output)["content"], "Exact local source")
        if not source.drive:
            punctuated = self.root / "approved source: revision one.txt"
            punctuated.write_text("A local POSIX name")
            self.assertEqual(dp._path(self.root, punctuated, existing=True), punctuated)

    def test_uri_schemes_network_shares_and_controls_are_not_local_inputs(self):
        for value in ("https://invalid.example/file", "file:///tmp/input", "data:text/plain,hello",
                      "urn:example:file", "//server/share/file", r"\\server\share\file",
                      "line\nbreak.txt", "tab\tname.txt", "null\0name.txt"):
            with self.subTest(value=repr(value)):
                with self.assertRaisesRegex(ValueError, "local files"):
                    dp._path(self.root, value, confined=False)

    def test_tampered_state_and_stale_writer_are_rejected(self):
        first = self.pipeline(True)
        second = self.pipeline(True)
        first.run(until="brief")
        with self.assertRaisesRegex(ValueError, "another writer"):
            second.run(until="brief")
        state = dp.read_json(self.root / "project_state.json")
        state["stages"]["brief"]["status"] = "complete_fabricated"
        (self.root / "project_state.json").write_text(json.dumps(state))
        with self.assertRaisesRegex(ValueError, "outside the checkpoint writer"):
            self.pipeline()

    def test_max_stage_budget_and_global_options_are_resumable_and_bound(self):
        pipeline = self.pipeline(True)
        state = pipeline.run(max_stages=1)
        self.assertEqual((state["status"], state["next_stage"]), ("stopped", "brand_look"))
        self.assertEqual(len(CALLS), 1)
        self.config["options"] = {"source_snapshot": "revised authored helper design"}
        changed = self.pipeline(True).refresh()
        self.assertEqual(changed["next_stage"], "brief")

    def test_real_cli_executes_brief_and_reports_missing_next_input_without_shell(self):
        brief = {"topic": "An invented route", "angle": "A delivery handoff", "audience": "Test viewers",
                 "factual": False, "style_mode": "documentary", "target_seconds": 60}
        (self.root / "brief.json").write_text(json.dumps(brief))
        configuration = {"schema": dp.SCHEMA, "stages": {"brief": {"inputs": {"brief": "brief.json"}}}}
        (self.root / "pipeline.json").write_text(json.dumps(configuration))
        command = [sys.executable, "-B", str(SCRIPTS / "documentary_pipeline.py"), "--project", str(self.root), "run", "--until", "brief"]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["next_stage"], "brand_look")
        state = dp.read_json(self.root / "project_state.json")
        resolved = dp.read_json(self.root / state["stages"]["brief"]["artifacts"]["brief"]["path"])
        self.assertEqual(resolved["bpm"], 140)
        self.assertEqual(resolved["duration_status"], "authoring_target_not_measured_audio")


class BuiltinWorkflowTests(unittest.TestCase):
    def test_render_workers_accept_only_supported_integer_counts(self):
        self.assertEqual(dp._render_options(SimpleNamespace(options={}))['workers'], 1)
        for value in (1, 2, 8):
            with self.subTest(workers=value):
                self.assertEqual(dp._render_options(SimpleNamespace(options={"workers": value}))["workers"], value)
        for value in (0, 9, -1, True, False, 2.0, "2", None):
            with self.subTest(workers=value):
                with self.assertRaisesRegex(ValueError, "workers must be an integer from 1 to 8"):
                    dp._render_options(SimpleNamespace(options={"workers": value}))

    def test_sequence_and_render_forward_workers_without_losing_frame_bounds(self):
        # Native serial/parallel pixel equivalence has its own render tests.
        # This contract check catches a pipeline silently discarding the option.
        with tempfile.TemporaryDirectory(prefix="documentary-worker-adapter-") as temporary:
            root = Path(temporary)
            options = {"workers": 3, "time_limit_seconds": 30, "chunk_frames": 8}
            configuration = {"schema": dp.SCHEMA, "stages": {
                "sequence": {"options": {**options, "start_frame": 24, "duration_seconds": 10}},
                "render": {"options": {**options, "frames_per_pass": 7}}}}
            pipeline = dp.Pipeline(root, configuration)
            scene = {"total_frames": 288}
            renderer = SimpleNamespace(fps=Fraction(24), size=(64, 48))
            incomplete = {"frames": {}, "status": "incomplete", "completed_frame_count": 0,
                          "stop_reason": "time_limit"}
            with patch.object(dp, "_scene", return_value=(root / "scene.json", scene, renderer)), \
                    patch("compositor.cli.render_project", return_value=incomplete) as render:
                sequence = dp._sequence(dp.StageContext(pipeline, "sequence", root / "sequence-work", None))
                self.assertFalse(sequence.complete)
                self.assertEqual(render.call_args.kwargs, {**options, "start": 24, "end": 264, "resume": False})
                master = dp._render(dp.StageContext(pipeline, "render", root / "render-work", None))
                self.assertFalse(master.complete)
                self.assertEqual(render.call_args.kwargs, {**options, "start": 0, "end": 7, "resume": False})

    def test_missing_assets_produce_concrete_request_before_waiting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "timing.json").write_text(json.dumps({"equation": {"chosen_shots": 1}}))
            (root / "asset-plan.json").write_text(json.dumps({"schema": "documentary-asset-plan/1", "shots": [{
                "shot_id": "S1", "procedural": ["Layered paper route diagram"], "user_assets": [{
                    "description": "A licensed image of the user's parcel", "search_terms": "public domain parcel packaging", "asset_id": "parcel"}]}]}))
            pipeline = dp.Pipeline(root, {"schema": dp.SCHEMA, "stages": {"assets": {"inputs": {"asset_plan": "asset-plan.json"}}}})
            pipeline.state["stages"]["timing"] = {"status": "complete", "artifacts": {"timing": dp._file_record(root, root / "timing.json")}}
            context = dp.StageContext(pipeline, "assets", root / "work", None)
            result = dp._assets(context)
            self.assertFalse(result.complete)
            self.assertIn("awaiting_input", result.progress)
            text = result.artifacts["request"].read_text()
            self.assertIn("public domain parcel packaging", text)
            self.assertIn("licence evidence before production", text)

    def test_real_profile_measurement_alignment_styleframes_and_chunked_render(self):
        with tempfile.TemporaryDirectory(prefix="documentary-builtins-") as temporary:
            root = Path(temporary)
            brief = {"topic": "A fictional delivery", "angle": "Follow the original handoff", "audience": "Example viewers",
                     "factual": False, "style_mode": "documentary", "target_seconds": 60, "bpm": 140, "fps": 24}
            (root / "brief.json").write_text(json.dumps(brief))
            (root / "script-source.txt").write_text("An original fictional delivery example.")
            rate, duration = 16000, 4.8
            clock = np.arange(round(rate * duration)) / rate
            envelope = np.minimum(1, clock / .1) * np.minimum(1, (duration - clock) / .1)
            samples = np.int16(np.sin(2 * np.pi * 190 * clock) * envelope * 6000)
            with wave.open(str(root / "voice.wav"), "wb") as stream:
                stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                stream.writeframes(samples.tobytes())
            configuration = {"schema": dp.SCHEMA, "purpose": "fictional_demo", "stages": {
                "brief": {"inputs": {"brief": "brief.json"}},
                "script": {"inputs": {"script": "script-source.txt"}},
                "voice": {"inputs": {"voice": "voice.wav"}},
                "assets": {"handler": "fixture_assets"}, "ledger": {"handler": "fixture_scene"},
                "sequence": {"handler": "fixture_sequence"},
                "render": {"options": {"frames_per_pass": 2, "time_limit_seconds": 45}}}}
            handlers = {"fixture_assets": fixture_asset_handler, "fixture_scene": small_scene_handler,
                        "fixture_sequence": fixture_sequence_handler}
            with patch.object(socket, "create_connection", side_effect=AssertionError("Offline fixture requested network")):
                pipeline = dp.Pipeline(root, configuration, handlers, AUTHORIZATION)
                state = pipeline.run(until="timing")
                self.assertEqual(state["status"], "stopped")
                profile_path = root / state["stages"]["brand_look"]["artifacts"]["look_profile"]["path"]
                profile = dp.read_json(profile_path)
                self.assertEqual(profile["schema"], "documentary-look-profile/1")
                self.assertTrue((profile_path.parent / profile["grade"]["lut_path"]).is_file())
                timing = dp.read_json(root / state["stages"]["timing"]["artifacts"]["timing"]["path"])
                self.assertEqual(timing["narration"]["mode"], "measured_audio")
                self.assertEqual(timing["narration"]["duration_seconds"], duration)
                self.assertEqual(timing["equation"]["chosen_shots"], 4)
                self.assertEqual(state["stages"]["timing"]["metadata"]["timing_basis"], "approximate_alignment")
                first = pipeline.run(until="render")
                self.assertEqual((first["status"], first["next_stage"]), ("incomplete", "render"))
                self.assertEqual(first["stages"]["render"]["progress"]["completed_frames"], 2)
                frame_path = root / first["stages"]["render"]["artifacts"]["frame_00000"]["path"]
                digest = dp.file_hash(frame_path)
                restarted = dp.Pipeline(root, configuration, handlers, AUTHORIZATION)
                second = restarted.run(until="render")
                self.assertEqual(second["stages"]["render"]["progress"]["completed_frames"], 4)
                final = restarted.run(until="render")
                self.assertEqual(final["stages"]["render"]["status"], "complete")
                self.assertEqual(final["stages"]["render"]["progress"]["completed_frames"], 6)
                self.assertEqual(dp.file_hash(frame_path), digest)
                with Image.open(frame_path) as image:
                    self.assertEqual(image.size, (64, 48))
                for gate in dp.GATES:
                    self.assertEqual(final["stages"][gate]["approval"]["review_status"], "not_reviewed")
                self.assertNotIn("sound", final["stages"])

    def test_no_inspection_never_becomes_a_passing_rubric(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            movie = root / "movie.mp4"
            movie.write_bytes(b"unit artifact bytes; no video inspection is claimed")
            pipeline = dp.Pipeline(root, {"schema": dp.SCHEMA, "stages": {}})
            context = dp.StageContext(pipeline, "review", root / "work", None)
            rubric = dp._rubric(context, movie)
            self.assertEqual({row["category"] for row in rubric["categories"]}, set(dp.RUBRIC))
            self.assertTrue(all(row["score"] is None and row["review_status"] == "unverified" for row in rubric["categories"]))


if __name__ == "__main__":
    unittest.main()
