"""Verify byte-bound export, exact encoded frames and portable generated files.

The small real video fixture is deliberately not a Documentary Grade film. It
tests extraction/export mechanics and preserves unverified artistic categories.
No production project, source asset or existing evidence is modified.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("documentary_export_tests_module", REPO / "examples/documentary-demo/export_demo.py")
export = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = export
spec.loader.exec_module(export)

from documentary_pipeline import Pipeline, StageResult, STAGES, RUBRIC, _digest


def fixture_stage(ctx):
    if ctx.options.get("inventory"):
        rows = export.read_json(ctx.input("fixture"))[ctx.stage]
        return StageResult({name: ctx.track(path) for name, path in rows["artifacts"].items()},
                           metadata=rows.get("metadata", {}))
    source = ctx.input("input", False)
    target = ctx.write_json("actual.json", {"stage": ctx.stage, "text": "café", "input": source.read_text() if source else None})
    return StageResult({"item": target, "alias": target})


AUTHORIZATION = {"scope": "fictional_demo_execution", "actor": "fixture test", "statement": "Execute this expressly unreviewed test fixture."}


def save(path, data):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return path


class StateIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="documentary-export-state-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "project"; self.root.mkdir()
        self.source = self.root / "input.txt"; self.source.write_text("abcdef")
        config = {"schema": "documentary-pipeline/1", "purpose": "fictional_demo", "source_files": [str(Path(__file__).resolve())],
                  "stages": {stage: {"handler": "fixture"} for stage in STAGES}}
        config["stages"]["brief"]["inputs"] = {"input": str(self.source)}
        self.pipeline = Pipeline(self.root, config, handlers={"fixture": fixture_stage}, execution_authorization=AUTHORIZATION)
        self.pipeline.run(until="script")

    def mutate(self, change, *, stage=None):
        path = self.root / "project_state.json"
        state = export.read_json(path); change(state)
        if stage:
            row = state["stages"][stage]
            row["declared_digest"] = _digest(row["declared"])
            keys = ("stage", "declared_digest", "tracked_sources", "artifacts", "metadata", "progress", "complete")
            row["checkpoint_digest"] = _digest({key: row[key] for key in keys})
        state["state_digest"] = _digest({key: value for key, value in state.items() if key != "state_digest"})
        save(path, state)

    def test_real_pipeline_state_sources_aliases_and_no_writes(self):
        before = (self.root / "project_state.json").read_bytes()
        project = export.read_project(self.root, require="script")
        self.assertEqual(len(project.files), 4)
        self.assertEqual(project.artifact("brief", "item"), project.artifact("brief", "alias"))
        self.assertTrue(any(row["path"] == str(Path(__file__).resolve()) for row in project.sources))
        self.assertTrue(any(row["path"] == str(self.source) for row in project.source_inputs))
        self.assertEqual(project.state["stages"]["script"]["approval"]["status"], "execution_authorized_unreviewed")
        project.assert_unchanged()
        self.assertEqual(before, (self.root / "project_state.json").read_bytes())
        self.assertEqual(export.canonical_digest({"b": "café", "a": 1}), _digest({"a": 1, "b": "café"}))
        bare = json.dumps({"a": 1}, sort_keys=True, separators=(",", ":")).encode()
        self.assertNotEqual(export.canonical_digest({"a": 1}), hashlib.sha256(bare).hexdigest())

    def test_state_checksum_and_required_prefix(self):
        with self.assertRaisesRegex(ValueError, "not complete"):
            export.read_project(self.root, require="finish")
        path = self.root / "project_state.json"
        state = export.read_json(path); state["revision"] += 1; save(path, state)
        with self.assertRaisesRegex(ValueError, "checksum"):
            export.read_project(self.root, require="script")

    def test_stale_checkpoint_and_approval_are_rejected(self):
        self.mutate(lambda state: state["stages"]["script"]["approval"].update(checkpoint_digest="0" * 64))
        with self.assertRaisesRegex(ValueError, "Approval"):
            export.read_project(self.root, require="script")
        self.mutate(lambda state: state["stages"]["brief"]["metadata"].update(invented=True))
        with self.assertRaisesRegex(ValueError, "Checkpoint"):
            export.read_project(self.root, require="brief")

    def test_rehashed_wrong_upstream_is_not_accepted(self):
        self.mutate(lambda state: state["stages"]["brand_look"]["declared"]["upstream"].update(brief="0" * 64), stage="brand_look")
        with self.assertRaisesRegex(ValueError, "upstream"):
            export.read_project(self.root, require="brand_look")

    def test_same_size_source_substitution_and_artifact_change(self):
        project = export.read_project(self.root, require="script")
        self.source.write_text("abcdeg")
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            export.read_project(self.root, require="script")
        self.source.write_text("abcdef")
        artifact = project.artifact("brief", "item")
        data = artifact.read_bytes(); artifact.write_bytes(data.replace(b"brief", b"wrong"))
        self.assertEqual(len(data), artifact.stat().st_size)
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            project.assert_unchanged()

    def test_traversal_symlink_and_conflicting_alias(self):
        path = self.root / "project_state.json"; original = path.read_bytes()
        self.mutate(lambda state: state["stages"]["brief"]["artifacts"]["item"].update(path="../escape"), stage="brief")
        with self.assertRaisesRegex(ValueError, "traversal"):
            export.read_project(self.root, require="brief")
        path.write_bytes(original)
        project = export.read_project(self.root, require="brief")
        artifact = project.artifact("brief", "item"); target = self.root / "copied.json"
        target.write_bytes(artifact.read_bytes()); artifact.unlink(); artifact.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            export.read_project(self.root, require="brief")
        artifact.unlink(); artifact.write_bytes(target.read_bytes())
        self.mutate(lambda state: state["stages"]["brief"]["artifacts"]["alias"].update(sha256="0" * 64), stage="brief")
        with self.assertRaisesRegex(ValueError, "Conflicting|bytes changed"):
            export.read_project(self.root, require="brief")

    def test_network_paths_and_native_drive_distinction(self):
        for path in ("https://example.invalid/film.mp4", "file:///tmp/film.mp4", "//server/share/file", "\\\\server\\share\\file", "a/../b", "x\x00y"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                export.local_path(path)
        if os.name != "nt":
            for path in (r"C:\movie\film.mp4", r"folder\file", "C:/movie/film.mp4"):
                with self.assertRaises(ValueError): export.local_path(path)
        else:
            self.assertTrue(export.local_path(Path.cwd()).is_absolute())
        with self.assertRaises(ValueError):
            export._member("C:/movie/film.mp4")


class StreamingZipTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="documentary-export-zip-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_independent_bounded_parts_and_exact_readback(self):
        rng = random.Random(71)
        entries = [export._entry(f"project/assets/{index}.bin", data=rng.randbytes(9000)) for index in range(3)]
        result = export._zip_parts(entries, self.root, "project", 18000)
        self.assertEqual(len(result), 3)
        found = {}
        for record in result:
            self.assertLessEqual(record["size_bytes"], 18000)
            with zipfile.ZipFile(self.root / record["path"]) as archive:
                for name in archive.namelist(): found[name] = archive.read(name)
        self.assertEqual(found, {entry.member: entry.data for entry in entries})
        with self.assertRaisesRegex(ValueError, "already exists"):
            export._zip_parts(entries, self.root, "project", 18000)

    def test_duplicate_member_escape_and_oversize_reject(self):
        for name in ("../escape", "/absolute", "a/../../escape", "a\\b", "a//b"):
            with self.assertRaises(ValueError): export._entry(name, data=b"test")
        entry = export._entry("project/item", data=b"test")
        with self.assertRaisesRegex(ValueError, "repeat"):
            export._zip_parts([entry, entry], self.root, "duplicate", 20000)
        with self.assertRaisesRegex(ValueError, "Individual file"):
            export._zip_parts([export._entry("big", data=b"x" * 20000)], self.root, "big", 18000)

    def test_changed_source_prevents_completed_archive(self):
        source = self.root / "source.bin"; source.write_bytes(b"A" * 1000)
        entry = export._entry("project/source.bin", source=source)
        original = export._verify_record
        def replace_after_verify(*args, **kwargs):
            result = original(*args, **kwargs)
            source.write_bytes(b"B" * 1000)
            return result
        with mock.patch.object(export, "_verify_record", side_effect=replace_after_verify):
            with self.assertRaisesRegex(ValueError, "changed while writing"):
                export._zip_parts([entry], self.root, "changed", 20000)
        self.assertFalse((self.root / "changed.zip").exists())
        self.assertTrue((self.root / "changed.zip.partial").is_file())


def make_media_fixture(root):
    """Real small H.264/AAC and measured audio, with visibly distinct frames."""
    from compositor.cli import verify_video
    from mix_audio import parse_ebur128
    inputs = root / "inputs"; inputs.mkdir()
    frames = inputs / "picture/frames"; frames.mkdir(parents=True)
    records = {}
    for index in range(32):
        image = Image.new("RGB", (64, 36), (index * 7 % 256, (index * 31 + 40) % 256, (index * 53 + 100) % 256))
        draw = ImageDraw.Draw(image); draw.rectangle((index % 40, 7, index % 40 + 12, 29), fill=(245, 210, 73))
        path = frames / f"frame_{index:08d}.png"; image.save(path)
        records[str(index)] = {"file": "frames/" + path.name, "sha256": export.sha256(path), "size_bytes": path.stat().st_size, "width": 64, "height": 36}
    audio = inputs / "voice.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.3333333333333333", "-af", "loudnorm=I=-14:LRA=11:TP=-1", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", str(audio)], check=True, capture_output=True)
    movie = inputs / "film.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-framerate", "24", "-i", str(frames / "frame_%08d.png"), "-i", str(audio),
        "-frames:v", "32", "-vf", "scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p,setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        "-c:v", "libx264", "-threads", "1", "-crf", "16", "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "320k", "-t", str(32 / 24), "-movflags", "+faststart", str(movie)], check=True, capture_output=True)
    decoded = verify_video(movie, "ffmpeg", 32, Fraction(24), (64, 36), inputs / "movie-decode.log")
    measured = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(movie), "-map", "0:a:0", "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], check=True, capture_output=True, text=True)
    loudness = parse_ebur128(measured.stderr)
    if abs(loudness["integrated_lufs"] + 14) > 1 or loudness["true_peak_upper_bound_dbtp"] > -1:
        raise AssertionError("Real test fixture failed its actual loudness measurement: " + repr(loudness))
    loudness.update(movie_sha256=export.sha256(movie), passed=True)
    save(inputs / "loudness.json", loudness)
    save(inputs / "encode.json", {"status": "complete", "sha256": export.sha256(movie), "decode": decoded})
    checkpoint = {"schema": "mental-world-render/1", "frames": records}
    save(inputs / "picture/checkpoint.json", checkpoint)
    ledger = {"schema": "mental-world-shot-design/1", "fps": "24", "total_frames": 32, "expected_shots": 2,
        "shots": [{"id": name, "start_frame": start, "end_frame": end, "action": {"start_frame": start, "settled_from_frame": start + 4}}
                  for name, start, end in (("S01", 0, 16), ("S02", 16, 32))],
        "boundaries": [{"id": "B01", "from": "S01", "to": "S02", "operation": "dissolve", "start_frame": 14, "cut_frame": 16, "end_frame": 18, "handoff": {"frame": 16}}]}
    save(inputs / "ledger.json", ledger)
    return inputs, movie, audio, ledger


@unittest.skipUnless(shutil.which("ffmpeg"), "Native encoded-frame verification requires the existing local FFmpeg")
class ActualMediaExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from build_look_profile import build_profile
        from look_profile import load_profile
        from compositor.profile_skin import profile_assets
        from quality_triage import quality_triage
        cls.temporary = tempfile.TemporaryDirectory(prefix="documentary-export-media-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.base = Path(cls.temporary.name); cls.root = cls.base / "project"; cls.root.mkdir()
        cls.inputs, cls.movie, cls.voice, cls.ledger = make_media_fixture(cls.root)
        direction = cls.inputs / "direction/look_profile.json"
        build_profile(REPO / "examples/documentary-demo/brands/northvale/brand_kit.json", output=direction, project_bpm=100)
        profile = load_profile(direction)
        board = cls.inputs / "board.png"; Image.new("RGB", (64, 36), profile["palette"]["base"]).save(board)
        props = cls.inputs / "art/props"; props.mkdir(parents=True)
        Image.new("RGBA", (16, 16), profile["palette"]["primary_accent"]).save(props / "hero.png")
        scene = {"schema": "mental-world-compositor/1", "width": 64, "height": 36, "fps": "24", "total_frames": 32, "look_profile": str(direction),
                 "shots": [{"id": row["id"], "start_frame": row["start_frame"], "end_frame": row["end_frame"],
                            "layers": [{"id": "hero", "role": "foreground", "kind": "image", "path": "props/hero.png", "size": [16, 16], "x": 20, "y": 20, "z": 0}]} for row in cls.ledger["shots"]]}
        save(cls.inputs / "art/scene.json", scene)
        script = cls.inputs / "script.txt"; script.write_text("An expressly fictional export test.\n")
        metadata = save(cls.inputs / "fixture.json", {"scope": "Export mechanics only; no artistic acceptance claimed"})
        report_path = cls.inputs / "review/triage.json"
        quality_triage(cls.movie, cls.inputs / "ledger.json", report_path, review_evidence=True)
        rubric = {"schema": "documentary-self-score/1", "movie_sha256": export.sha256(cls.movie), "status": "unverified",
                  "categories": [{"category": category, "score": None, "review_status": "unverified", "movie_sha256": export.sha256(cls.movie), "evidence": []} for category in RUBRIC]}
        rubric_path = save(cls.inputs / "review/self-score.json", rubric)
        packaging = cls.inputs / "packaging"; packaging.mkdir()
        Image.new("RGB", (1280, 720), profile["palette"]["base"]).save(packaging / "thumbnail.png")
        Image.new("RGB", (1080, 1350), profile["palette"]["base"]).save(packaging / "flyer.png")
        save(packaging / "package-report.json", {"schema": "documentary-packaging/1", "profile_sha256": export.sha256(direction),
            "thumbnail_sha256": export.sha256(packaging / "thumbnail.png"), "flyer_sha256": export.sha256(packaging / "flyer.png"),
            "outputs": {"thumbnail": "thumbnail.png", "flyer": "flyer.png"}, "scope": "Test fixture dimensions/hash contract only"})
        rows = {stage: {"artifacts": {"fixture": str(metadata)}} for stage in STAGES}
        rows["brand_look"]["artifacts"] = {"look_profile": str(direction), "brand_board": str(board), **{f"asset_{index}": str(path) for index, path in enumerate(profile_assets(profile))}}
        rows["script"]["artifacts"]["script"] = str(script)
        rows["voice"]["artifacts"]["voice"] = str(cls.voice)
        rows["ledger"]["artifacts"].update(scene=str(cls.inputs / "art/scene.json"), ledger=str(cls.inputs / "ledger.json"), hero=str(props / "hero.png"))
        for stage in ("sequence", "render"):
            rows[stage]["artifacts"].update(checkpoint=str(cls.inputs / "picture/checkpoint.json"),
                **{f"frame_{index}": str(path) for index, path in enumerate(sorted((cls.inputs / "picture/frames").glob("*.png")))})
        sound = cls.inputs / "sound"; sound.mkdir()
        for role in ("voice", "music", "sfx", "ambience", "master"):
            target = sound / (role + ".wav"); shutil.copyfile(cls.voice, target); rows["sound"]["artifacts"][role] = str(target)
        rows["finish"]["artifacts"].update(film=str(cls.movie), encode_report=str(cls.inputs / "encode.json"), loudness=str(cls.inputs / "loudness.json"))
        rows["review"] = {"artifacts": {"triage": str(report_path), "rubric": str(rubric_path),
            **{f"evidence_{index}": str(path) for index, path in enumerate(sorted((cls.inputs / "review").rglob("*"))) if path.is_file()}},
            "metadata": {"unresolved_rubric_categories": list(RUBRIC), "artistic_acceptance": "not_automatically_assigned"}}
        rows["deliver"]["artifacts"].update(**{f"package_{index}": str(path) for index, path in enumerate(sorted(packaging.iterdir()))})
        fixture = save(cls.inputs / "artifact-fixture.json", rows)
        config = {"schema": "documentary-pipeline/1", "purpose": "fictional_demo", "source_files": [str(Path(__file__).resolve())],
            "stages": {stage: {"handler": "fixture", "inputs": {"fixture": str(fixture)}, "options": {"inventory": True}} for stage in STAGES}}
        Pipeline(cls.root, config, handlers={"fixture": fixture_stage}, execution_authorization=AUTHORIZATION).run()
        cls.project = export.read_project(cls.root)

    def different_look_project(self, name):
        """A second real pipeline prefix, reusing the tiny encoded test story."""
        from build_look_profile import build_profile
        from look_profile import load_profile
        from compositor.profile_skin import profile_assets
        root = self.base / name
        shutil.copytree(self.root, root, ignore=shutil.ignore_patterns("project_state.json", "pipeline-work"))
        def relocate(value):
            if isinstance(value, dict): return {key: relocate(item) for key, item in value.items()}
            if isinstance(value, list): return [relocate(item) for item in value]
            if isinstance(value, str) and value.startswith(str(self.root) + os.sep): return str(root) + value[len(str(self.root)):]
            return value
        profile_path = root / "inputs/volt-direction/look_profile.json"
        build_profile(REPO / "examples/documentary-demo/brands/voltcrate/brand_kit.json", output=profile_path, project_bpm=140)
        profile = load_profile(profile_path)
        rows = relocate(export.read_json(root / "inputs/artifact-fixture.json"))
        rows["brand_look"]["artifacts"] = {"look_profile": str(profile_path), "brand_board": str(root / "inputs/board.png"),
            **{f"asset_{index}": str(path) for index, path in enumerate(profile_assets(profile))}}
        save(root / "inputs/artifact-fixture.json", rows)
        scene = export.read_json(root / "inputs/art/scene.json"); scene["look_profile"] = str(profile_path)
        save(root / "inputs/art/scene.json", scene)
        config = relocate(deepcopy(self.project.state["config"]))
        Pipeline(root, config, handlers={"fixture": fixture_stage}, execution_authorization=AUTHORIZATION).run(until="finish")
        return export.read_project(root, require="finish")

    def test_fresh_encoded_selection_matches_independent_full_decode(self):
        target = self.base / "showcase"
        report = export.extract_showcase(self.project, target, frames=(0, 7, 16, 31))
        self.assertEqual(report["decoded_frames"], 32)
        self.assertEqual(report["native_size"], [64, 36])
        self.assertEqual(report["requested_frames"], [0, 7, 16, 31])
        independent = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(self.movie), "-map", "0:v:0", "-an", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"], capture_output=True, check=True).stdout
        for row in report["frames"]:
            with Image.open(target / row["path"]) as image:
                self.assertEqual(image.tobytes(), independent[row["frame"] * 64 * 36 * 3:(row["frame"] + 1) * 64 * 36 * 3])
        self.assertIn(1427, export.SHOWCASE_FRAMES)
        self.assertEqual(report["source"]["movie_sha256"], export.sha256(self.movie))

    def test_wrong_clock_and_frame_requests_reject(self):
        with self.assertRaisesRegex(ValueError, "indices"):
            export.extract_showcase(self.project, self.base / "bad-frames", frames=(0, 32))
        wrong = deepcopy(self.ledger); wrong["fps"] = "25"
        path = save(self.base / "wrong-ledger.json", wrong)
        with self.assertRaisesRegex(ValueError, "FPS|fps"):
            export._extract_encoded(self.movie, path, self.base / "wrong-clock", (0, 3))
        with self.assertRaisesRegex(ValueError, "outside"):
            export.extract_showcase(self.project, self.root / "forbidden", frames=(0,))

    def test_two_profiles_produce_bound_same_frame_comparison(self):
        right = self.different_look_project("comparison-project")
        output = self.base / "comparison"
        report = export.compare_projects(self.project, right, output, frames=(0, 7, 16, 31))
        self.assertEqual([row["frame"] for row in report["pairs"]], [0, 7, 16, 31])
        self.assertNotEqual(report["projects"][0]["profile_sha256"], report["projects"][1]["profile_sha256"])
        with Image.open(output / "brand_comparison.jpg") as image:
            self.assertEqual(image.size, (1920, 84 + 4 * (540 + 56)))
        for pair in report["pairs"]:
            for side in ("left", "right"):
                self.assertEqual(export.sha256(output / pair[side]["path"]), pair[side]["sha256"])
        self.assertEqual(report["status"], "comparison_rendered_review_required")

    def test_comparison_rejects_changed_script_or_voice(self):
        right = self.different_look_project("different-story-project")
        for stage, role in (("script", "script"), ("voice", "voice")):
            path = right.artifact(stage, role); original = path.read_bytes()
            try:
                path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                with self.assertRaisesRegex(ValueError, "same exact script and unpadded voice"):
                    export.compare_projects(self.project, right, self.base / ("wrong-" + stage), frames=(0, 7))
            finally:
                path.write_bytes(original)

    def test_complete_export_portable_scene_no_cache_and_honest_scores(self):
        before = (self.root / "project_state.json").read_bytes()
        target = self.base / "download"
        report = export.export_project(self.project, target, include_native_review=True, source_commit="1" * 40)
        self.assertEqual(report["cache_exclusions"]["files"], 32)
        self.assertFalse(report["cache_exclusions"]["deleted_from_source"])
        self.assertEqual(report["native_review"]["shots"], 2)
        self.assertEqual(report["native_review"]["boundaries"], 1)
        unpacked = self.base / "unpacked"; unpacked.mkdir()
        members = set()
        for parts in report["archives"].values():
            for part in parts:
                with zipfile.ZipFile(target / part["path"]) as archive:
                    self.assertFalse(members & set(archive.namelist()))
                    members.update(archive.namelist())
                    archive.extractall(unpacked)
        self.assertFalse(any("inputs/picture/frames" in name for name in members))
        self.assertTrue(any("triage.review/frames" in name for name in members))
        self.assertFalse(any("skills/direct-mental-world-motion/scripts" in name for name in members))
        portable = export.read_json(unpacked / "project/scene.portable.json")
        profile = unpacked / "project" / portable["look_profile"]
        from look_profile import load_profile
        load_profile(profile)
        for shot in portable["shots"]:
            for layer in shot["layers"]:
                with Image.open(unpacked / "project" / layer["path"]) as image: image.verify()
        self.assertEqual((unpacked / "project/original/project_state.json").read_bytes(), before)
        self.assertEqual((target / "film.mp4").read_bytes(), self.movie.read_bytes())
        scores = export.read_json(target / "proofs/self-score.json")
        self.assertTrue(all(row["score"] is None for row in scores["categories"]))
        self.assertTrue(all(row["review_status"] == "unverified" for row in scores["categories"]))
        self.assertEqual(report["approval_records"]["brand_look"]["status"], "execution_authorized_unreviewed")
        self.assertFalse((target / "_INCOMPLETE.json").exists())
        self.assertEqual(before, (self.root / "project_state.json").read_bytes())

    def test_changed_review_frame_and_identical_brand_comparison_reject(self):
        with self.assertRaisesRegex(ValueError, "distinct look"):
            export.compare_projects(self.project, self.project, self.base / "same-brand", frames=(0, 7))
        index = export.read_json(self.project.artifact("review", "triage").with_suffix(".review") / "index.json")
        row = index["frames"][0]
        path = self.project.artifact("review", "triage").with_suffix(".review") / row["file"]
        original = path.read_bytes()
        try:
            path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "hash changed"):
                export._review_index(self.project)
        finally:
            path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
