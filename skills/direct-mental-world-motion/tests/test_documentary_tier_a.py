"""Local 3D route binding and native-picture preservation tests.

Worker fakes below exercise corruption/resume boundaries, not artistic quality.
Actual Blender execution is retained separately in the production evidence.
"""
from __future__ import annotations

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / "examples/documentary-demo"
SCRIPTS = ROOT / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import build_profile


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


plates = module("documentary_tier_a_tests_module", DEMO / "tier_a.py")
runner = module("documentary_tier_a_runner_tests_module", DEMO / "run_demo.py")


class DocumentaryTierATests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="documentary-tier-a-tests-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = self.root / "direction/look_profile.json"
        build_profile(DEMO / "brands/northvale/brand_kit.json", output=self.profile, project_bpm=100)
        self.status = {"available": True, "path": str(Path(sys.executable).resolve()),
                       "version": "4.3.2", "version_tuple": [4, 3, 2], "error": None,
                       "sha256": plates.digest(sys.executable)}

    def fake_worker(self, command, **options):
        config = json.loads(Path(command[-1]).read_text())
        profile = json.loads(Path(config["profile"]).read_text())
        image = Image.new("RGBA", tuple(config["size"]))
        ImageDraw.Draw(image).rectangle((100, 80, 300, 250), fill=profile["palette"]["primary_accent"])
        image.save(config["output"])
        Path(config["blend"]).write_bytes(b"BLENDER-test-fixture-only")
        report = {"motif": config["motif"], "size": config["size"], "profile_sha256": config["profile_sha256"],
                  "palette": profile["palette"], "textures": profile["textures"], "geometry_objects": 10,
                  "engine": "CYCLES", "device": "CPU", "motion_scope": "static_geometry_compositor_motion"}
        Path(config["report"]).write_text(json.dumps(report))
        options["stdout"].write(b"Mocked worker for binding tests; no real Blender execution.\n")
        return subprocess.CompletedProcess(command, 0)

    def test_tier_b_remains_default_and_never_acquires_a_blender_input(self):
        config = runner.config_for("northvale")
        self.assertEqual(config["options"]["tier"], "B")
        self.assertEqual(config["stages"]["ledger"]["options"], {"tier": "B"})
        self.assertNotIn("inputs", config["stages"]["ledger"])
        self.assertNotIn(str(DEMO / "blender_scene.py"), config["source_files"])
        self.assertIn(str(DEMO / "procedural_objects.py"), config["source_files"])

    def test_explicit_tier_a_binds_worker_and_exact_local_executable(self):
        config = runner.config_for("voltcrate", tier="A", blender=sys.executable)
        self.assertEqual(config["stages"]["ledger"]["inputs"]["blender"], str(Path(sys.executable).resolve()))
        self.assertIn(str(DEMO / "tier_a.py"), config["source_files"])
        self.assertIn(str(DEMO / "blender_scene.py"), config["source_files"])
        for kwargs in ({"tier": "A"}, {"tier": "B", "blender": sys.executable}, {"tier": "C"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                runner.config_for("northvale", **kwargs)

    def test_missing_or_wrong_native_tool_fails_before_artifacts(self):
        target = self.root / "plates"
        with self.assertRaisesRegex(ValueError, "does not exist"):
            plates.build_plates(self.profile, target, blender=self.root / "not-installed")
        self.assertFalse(target.exists())
        with mock.patch.object(plates, "tool_status", return_value={"available": True, "version_tuple": [3, 6, 0]}), \
             self.assertRaisesRegex(ValueError, "4.2 or newer"):
            plates.existing_blender(sys.executable)

    def test_complete_resume_verifies_all_artifacts_without_reinvoking_worker(self):
        with mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", side_effect=self.fake_worker) as worker:
            original = plates.build_plates(self.profile, self.root / "plates", blender=sys.executable)
            self.assertEqual(worker.call_count, 3)
            resumed = plates.build_plates(self.profile, self.root / "plates", blender=sys.executable)
            self.assertEqual(worker.call_count, 3)
            self.assertEqual(original, resumed)
            self.assertIsNone(resumed["quality_pass"])
            self.assertEqual([row["motif"] for row in resumed["plates"]], list(plates.MOTIFS))

    def test_bounded_passes_keep_completed_motifs_without_a_premature_manifest(self):
        directory = self.root / "plates"
        with mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", side_effect=self.fake_worker) as worker:
            for count in (1, 2, 3):
                result = plates.build_plates(self.profile, directory, blender=sys.executable, max_plates=1)
                self.assertEqual(worker.call_count, count)
                self.assertEqual(len(result["plates"]), count)
                self.assertEqual(result["complete"], count == 3)
                self.assertEqual((directory / "plates.json").exists(), count == 3)
            with self.assertRaisesRegex(ValueError, "one to three"):
                plates.build_plates(self.profile, directory, blender=sys.executable, max_plates=0)

    def test_modified_image_cannot_reuse_a_success_checkpoint(self):
        directory = self.root / "plates"
        with mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", side_effect=self.fake_worker):
            plates.build_plates(self.profile, directory, blender=sys.executable)
        with (directory / "dispatch_depot.png").open("ab") as stream:
            stream.write(b"changed")
        with mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run") as worker, \
             self.assertRaisesRegex(ValueError, "artifact changed"):
            plates.build_plates(self.profile, directory, blender=sys.executable)
        worker.assert_not_called()

    def test_changed_profile_invalidates_the_local_render_before_worker(self):
        directory = self.root / "plates"
        with mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", side_effect=self.fake_worker):
            plates.build_plates(self.profile, directory, blender=sys.executable)
        with self.profile.open("a") as stream:
            stream.write("\n")
        with mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run") as worker, \
             self.assertRaisesRegex(ValueError, "sources/profile changed"):
            plates.build_plates(self.profile, directory, blender=sys.executable)
        worker.assert_not_called()

    def test_failed_worker_cannot_publish_a_completed_manifest(self):
        with mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", return_value=subprocess.CompletedProcess([], 2)), \
             self.assertRaisesRegex(RuntimeError, "worker failed"):
            plates.build_plates(self.profile, self.root / "plates", blender=sys.executable)
        self.assertFalse((self.root / "plates/plates.json").exists())
        self.assertEqual(json.loads((self.root / "plates/checkpoint.json").read_text())["plates"], [])

    def test_plate_attachment_preserves_original_layers_camera_and_every_clock(self):
        scene = {"width": 1920, "height": 1080, "fps": "24", "total_frames": 1444,
                 "transitions": [{"from": "S01", "to": "S02", "cut_frame": 26}], "shots": []}
        records = []
        for index in range(50):
            sid = f"S{index + 1:02d}"
            scene["shots"].append({"id": sid, "start_frame": index * 26, "end_frame": (index + 1) * 26,
                                   "camera": {"focal_length": 1200, "keyframes": [{"frame": 0, "x": 3}]},
                                   "layers": [{"id": "hero", "path": "existing.png"},
                                              {"id": "information", "text": "EXACT COPY", "words": [{"start_frame": 3}]}]})
            records.append({"id": sid, "layers": {"background": "original physical context"}, "composition": "authored layout"})
        snapshot = deepcopy(scene)
        art_snapshot = deepcopy(records)
        with mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", side_effect=self.fake_worker):
            added, directions, report = plates.add_environment_plates(scene, records, self.profile, self.root / "art", blender=sys.executable)
        self.assertEqual(scene, snapshot)
        self.assertEqual(records, art_snapshot)
        self.assertEqual(added["transitions"], scene["transitions"])
        self.assertEqual(report["native_props_replaced"], 0)
        self.assertEqual(len(report["attached_shots"]), len(plates.SHOT_PLATES))
        self.assertEqual(len(plates.SHOT_PLATES), 16)
        self.assertEqual(set(report["distance_plates"]), set(plates.MOTIFS))
        for entry in report["plates"]:
            printed = report["distance_plates"][entry["motif"]]
            self.assertEqual(printed["source_sha256"], entry["sha256"])
            self.assertEqual(plates.digest(self.root / "art" / printed["path"]), printed["sha256"])
        for before, after in zip(scene["shots"], added["shots"]):
            original = {**after, "layers": [row for row in after["layers"] if row["id"] != "local-3d-environment"]}
            self.assertEqual(original, before)
            if before["id"] in plates.SHOT_PLATES:
                extra = after["layers"][0]
                self.assertEqual(extra["role"], "background")
                self.assertEqual(extra["easing"], json.loads(self.profile.read_text())["motion"]["easing"])
        with self.assertRaisesRegex(ValueError, "already attached"):
            plates.add_environment_plates(added, directions, self.profile, self.root / "other", blender=sys.executable)

    def test_background_uses_colour_distance_without_losing_solid_faces_or_fine_edges(self):
        plate = Image.new("RGBA", (3, 1))
        plate.putdata([(150, 120, 80, a) for a in (0, 96, 255)])
        first = json.loads(self.profile.read_text())
        second = deepcopy(first)
        second["palette"]["base"] = first["palette"]["paper"]
        dark, light = (plates.distance_print(plate, p) for p in (first, second))
        for result in (dark, light):
            self.assertEqual(result.getchannel("A").tobytes(), plate.getchannel("A").tobytes())
        self.assertNotEqual(dark.getpixel((2, 0)), light.getpixel((2, 0)))
        with self.assertRaisesRegex(ValueError, "alpha"):
            plates.distance_print(plate.convert("RGB"), first)

    def test_stamp_edge_tracks_hero_while_preserving_its_alpha_art_and_shadow(self):
        profile = json.loads(self.profile.read_text())
        (self.root / "plates-3d").mkdir()
        stamp = Image.new("RGBA", (48, 48))
        ImageDraw.Draw(stamp).ellipse((12, 12, 36, 36), fill=profile["palette"]["base"])
        stamp.save(self.root / "stamp.png")
        before = plates.digest(self.root / "stamp.png")
        hero = {"id": "hero", "path": "stamp.png", "z": 0, "size": [72, 72],
                "keyframes": [{"frame": 723, "y": 646}, {"frame": 725, "y": 690}],
                "effects": {"shadow": {"blur": 22}}}
        shot = {"id": "S25", "layers": [deepcopy(hero)]}
        result = plates.stamp_underprint(shot, profile, self.root)
        edge, main = shot["layers"]
        self.assertEqual(main, hero)
        self.assertEqual(plates.digest(self.root / "stamp.png"), before)
        self.assertEqual(result["source_sha256"], before)
        self.assertEqual(result["sha256"], plates.digest(self.root / result["path"]))
        self.assertNotIn("effects", edge)
        for prop in ("z", "size", "keyframes"):
            self.assertEqual(edge[prop], main[prop])
        paper = Image.new("RGBA", (1, 1), profile["palette"]["paper"]).getpixel((0, 0))
        with Image.open(self.root / edge["path"]) as underprint:
            self.assertEqual(underprint.getpixel((24, 8)), paper)
            self.assertEqual(underprint.getpixel((24, 7))[3], 0)
            self.assertEqual(Image.alpha_composite(underprint, stamp).getpixel((24, 24)),
                             stamp.getpixel((24, 24)))

    def test_staging_does_not_duplicate_the_main_subject_or_collapse_to_one_anchor(self):
        original = module("tier_a_staging_art", DEMO / "demo_art.py")
        from compositor.renderer import project
        conflicts = {"bridge_crossing": {"bridge"}, "dispatch_depot": {"warehouse"},
                     "reconciliation_desk": {"ledger"}}
        profile = json.loads(self.profile.read_text())
        anchors = set()
        for sid, (motif, x, y, width) in plates.ENVIRONMENTS.items():
            _, hero, context, _, _ = original.BLUEPRINTS[int(sid[1:])-1]
            self.assertFalse(conflicts[motif].intersection((hero, context)), sid)
            layer = plates.stage_plate(sid, profile, "fixture.png")
            self.assertEqual(layer["opacity"], 1)
            projection = project(layer, {"focal_length": 1200}, 0, 1920, 1080)
            self.assertAlmostEqual(projection["x"], x)
            self.assertAlmostEqual(projection["y"], y)
            self.assertAlmostEqual(projection["scale"] * plates.PLATE_SIZE[0], width)
            self.assertGreaterEqual(min(x, 1920-x), width/2)
            self.assertGreaterEqual(min(y, 1080-y), width*plates.PLATE_SIZE[1]/plates.PLATE_SIZE[0]/2)
            anchors.add((x, y))
        self.assertEqual(len(anchors), len(plates.SHOT_PLATES))

    def ledger_fixture(self):
        work = self.root / "ledger-work"
        work.mkdir()
        plan, timing = self.root / "plan.json", self.root / "timing.json"
        plan.write_text("{}")
        timing.write_text("{}")

        def output(name):
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            return path

        def write_json(name, data):
            path = output(name)
            if path.exists():
                raise ValueError("Stage artifact already exists")
            path.write_text(json.dumps(data))
            return path

        def collect(directory, prefix):
            return {f"{prefix}_{i:05d}": path for i, path in enumerate(sorted(Path(directory).rglob("*"))) if path.is_file()}

        ctx = SimpleNamespace(workdir=work, previous={}, options={"tier": "A"},
                              artifact=lambda stage, role: {("timing", "plan"): plan, ("timing", "timing"): timing,
                                                            ("brand_look", "look_profile"): self.profile}[(stage, role)],
                              input=lambda name: Path(sys.executable), track=Path, output=output,
                              write_json=write_json, collect=collect)

        def native_art(plan, profile, directory):
            directory.mkdir(exist_ok=True)
            (directory / "props").mkdir(exist_ok=True)
            scene = {"width": 1920, "height": 1080, "fps": "24", "shots": [], "transitions": []}
            records = []
            for index in range(50):
                sid = f"S{index + 1:02d}"
                scene["shots"].append({"id": sid, "layers": [{"id": "information", "text": "ORIGINAL"}]})
                records.append({"id": sid, "layers": {"background": "native context"}, "composition": "native layout"})
            assets = {"assets": [], "scope": "minimal unit fixture"}
            for name, data in (("scene.json", scene), ("art-direction.json", records), ("procedural-assets.json", assets)):
                (directory / name).write_text(json.dumps(data))
            return scene, records, assets

        return ctx, native_art

    def test_pipeline_ledger_resumes_one_plate_per_pass_without_rebuilding_native_art(self):
        ctx, native_art = self.ledger_fixture()
        builder = mock.Mock(side_effect=native_art)
        manifests = mock.Mock(return_value=({}, {}, {}, {}))
        with mock.patch.dict(sys.modules, {"tier_a": plates, "demo_art": SimpleNamespace(build_scene=builder),
                                          "demo_plan": SimpleNamespace(build_manifests=manifests)}), \
             mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", side_effect=self.fake_worker) as worker:
            for count in (1, 2, 3):
                result = runner.demo_ledger(ctx)
                self.assertEqual(result.complete, count == 3)
                self.assertEqual(worker.call_count, count)
                self.assertEqual(builder.call_count, 1)
                ctx.previous = result.progress
        manifests.assert_called_once()
        self.assertIn("local_3d_plates", result.artifacts)
        self.assertTrue((ctx.workdir / "shot-ledger.json").exists())

    def test_failed_plate_keeps_retry_boundary_and_log_then_reuses_native_art(self):
        ctx, native_art = self.ledger_fixture()
        builder = mock.Mock(side_effect=native_art)
        manifests = mock.Mock(return_value=({}, {}, {}, {}))
        calls = [0]

        def once_failed(command, **options):
            calls[0] += 1
            if calls[0] == 2:
                options["stdout"].write(b"Intentional local worker failure for recovery test.\n")
                return subprocess.CompletedProcess(command, 2)
            return self.fake_worker(command, **options)

        with mock.patch.dict(sys.modules, {"tier_a": plates, "demo_art": SimpleNamespace(build_scene=builder),
                                          "demo_plan": SimpleNamespace(build_manifests=manifests)}), \
             mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", side_effect=once_failed):
            first = runner.demo_ledger(ctx)
            ctx.previous = first.progress
            failed = runner.demo_ledger(ctx)
            self.assertFalse(failed.complete)
            self.assertTrue(failed.progress["retry_required"])
            self.assertEqual(failed.progress["completed_plates"], 1)
            self.assertEqual(failed.progress["worker_error"]["motif"], "bridge_crossing")
            ctx.previous = failed.progress
            for _ in range(2):
                result = runner.demo_ledger(ctx)
                ctx.previous = result.progress
        self.assertTrue(result.complete)
        self.assertEqual(builder.call_count, 1)
        self.assertEqual(calls[0], 4)
        retained = ctx.workdir / "tier-a-failures/attempt-001.log"
        self.assertIn(b"Intentional local worker failure", retained.read_bytes())
        self.assertEqual(json.loads((ctx.workdir / "tier-a-failures/attempt-001.json").read_text())["log_sha256"], plates.digest(retained))

    def test_real_pipeline_reload_preserves_workdir_and_prefix_through_worker_timeout(self):
        """Exercise actual refresh/digests/artifact checks, not only the handler."""
        _, native_art = self.ledger_fixture()
        builder = mock.Mock(side_effect=native_art)
        manifests = mock.Mock(return_value=({}, {}, {}, {}))
        launched = []

        def once_timeout(command, **options):
            motif = json.loads(Path(command[-1]).read_text())["motif"]
            launched.append(motif)
            if len(launched) == 2:
                options["stdout"].write(b"Intentional timeout at the second motif.\n")
                raise subprocess.TimeoutExpired(command, 45)
            return self.fake_worker(command, **options)

        def earlier_stage(ctx):
            if ctx.stage == "brand_look":
                return runner.StageResult({"look_profile": ctx.input("profile")})
            if ctx.stage == "timing":
                return runner.StageResult({"plan": ctx.write_json("plan.json", {}),
                                           "timing": ctx.write_json("timing.json", {})})
            return runner.StageResult({"fixture": ctx.write_json("fixture.json", {"stage": ctx.stage})})

        stages = {stage: {"handler": "earlier_fixture"} for stage in runner.STAGES[:runner.STAGES.index("ledger")]}
        stages["brand_look"]["inputs"] = {"profile": str(self.profile)}
        stages["ledger"] = {"handler": "real_demo_ledger", "options": {"tier": "A"},
                            "inputs": {"blender": str(Path(sys.executable).resolve())}}
        config = {"schema": "documentary-pipeline/1", "purpose": "fictional_demo", "stages": stages,
                  "source_files": [str(DEMO / "tier_a.py"), str(DEMO / "blender_scene.py")]}
        authorization = {"scope": "fictional_demo_execution", "actor": "unit fixture",
                         "statement": "Exercise the real local ledger checkpoint machinery with mocked worker output."}

        def reopen():
            return runner.Pipeline(self.root, config,
                                   handlers={"earlier_fixture": earlier_stage, "real_demo_ledger": runner.demo_ledger},
                                   execution_authorization=authorization)

        with mock.patch.dict(sys.modules, {"tier_a": plates, "demo_art": SimpleNamespace(build_scene=builder),
                                          "demo_plan": SimpleNamespace(build_manifests=manifests)}), \
             mock.patch.object(plates, "existing_blender", return_value=self.status), \
             mock.patch.object(plates.subprocess, "run", side_effect=once_timeout):
            snapshots = []
            for pass_number in range(4):
                # A new object forces state-file verification and on-disk
                # source/output refresh at the same boundary used by a new turn.
                state = reopen().run(until="ledger")
                ledger = state["stages"]["ledger"]
                snapshots.append(deepcopy(ledger))
                self.assertEqual(builder.call_count, 1)
                self.assertEqual(ledger["workdir"], snapshots[0]["workdir"])
                self.assertEqual(ledger["declared_digest"], snapshots[0]["declared_digest"])
                self.assertEqual(state["history"], [])
                self.assertEqual(ledger["status"], "complete" if pass_number == 3 else "incomplete")
                if pass_number < 3:
                    self.assertEqual(state["status"], "incomplete")
                    self.assertEqual(state["next_stage"], "ledger")
                    self.assertEqual(ledger["progress"]["completed_plates"], (1, 1, 2)[pass_number])
                    self.assertEqual(ledger["progress"]["retry_required"], pass_number == 1)
            completed = reopen().run(until="ledger")
            self.assertEqual(completed["status"], "stopped")
            self.assertEqual(completed["stages"]["ledger"]["checkpoint_digest"], snapshots[-1]["checkpoint_digest"])
            self.assertEqual(builder.call_count, 1)
        self.assertEqual(launched, ["dispatch_depot", "bridge_crossing", "bridge_crossing", "reconciliation_desk"])
        manifests.assert_called_once()
        workdir = self.root / snapshots[-1]["workdir"]
        self.assertEqual(len(list(workdir.parent.glob("attempt-*"))), 1)
        failed_log = workdir / "tier-a-failures/attempt-001.log"
        self.assertIn(b"Intentional timeout", failed_log.read_bytes())
        retained = [item for item in snapshots[-1]["artifacts"].values()
                    if item["path"] == failed_log.relative_to(self.root).as_posix()]
        self.assertEqual(len(retained), 1)
        self.assertEqual(retained[0]["sha256"], plates.digest(failed_log))


if __name__ == "__main__":
    unittest.main()
