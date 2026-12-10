#!/usr/bin/env python3
"""Verify, compare and export a completed local Documentary Grade project.

This is a read-only consumer of project_state.json, not another pipeline writer.
It verifies recorded bytes and never invents artistic decisions or approvals.
Showcase PNGs come from a fresh sequential decode of the finished MP4, including
its late end card. A comparison is a navigation image, not an acceptance test.

Exports keep the master MP4 separate and stream ordinary, independently usable
ZIP parts for audio, the generated editable project, and optional native review.
All ZIP parts share a ``project/`` root: extract them into the same directory.
The original state/reports are retained as evidence, while scene.portable.json
is an explicitly recorded path-only derivative. A moved state is NOT resumable.
The matching Git checkout supplies runtime code; no source repository is copied.
Only verified render/sequence PNG caches are omitted, never native review PNGs.

Examples (run from the repository root; outputs must be new directories)::

    python examples/documentary-demo/export_demo.py verify --project outputs/northvale
    python examples/documentary-demo/export_demo.py showcase --project outputs/northvale --out outputs/northvale-showcase
    python examples/documentary-demo/export_demo.py compare --left outputs/northvale --right outputs/voltcrate --out outputs/comparison
    python examples/documentary-demo/export_demo.py export --project outputs/northvale --out outputs/northvale-download --include-native-review

No service, download, shell expansion, model or extra dependency is used. Local
FFmpeg/Pillow perform the already supported decoding and contact-sheet work.
"""
# Local sequence/sheet dependency closure supports the recipes in
# 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/references/04-cutout-and-rotoscoping.md,
# references/05-typography-and-modules.md, references/08-creative-remix-engine.md and
# references/09-v2-physical-craft-and-seams.md. Copyright (c) 2026 Paul Dantas,
# MIT; notice retained in third_party/documentary-collage-motion/LICENSE.
# The path-only export/verifier remains original local code.
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass, field
from fractions import Fraction
import hashlib
import importlib.util
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]
SCRIPTS = REPOSITORY / "skills/direct-mental-world-motion/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from documentary_pipeline import STAGES, GATES
from extract_review_evidence import (decode_and_extract, load_plan, probe_movie,
                                     select_expression, validate_decode)
from media_tools import resolve_tool, tool_command

SHOWCASE_FRAMES = (20, 204, 240, 638, 810, 1000, 1427)
DEFAULT_ZIP_LIMIT = 200 * 1024 * 1024
HEX = re.compile(r"[0-9a-f]{64}\Z")
MAX_JSON = 64 * 1024 * 1024
NOTICE = "Verified files and measurements do not establish visual, listening, factual or artistic acceptance."


def sha256(path):
    """Hash a regular local file without loading media into memory."""
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def canonical_digest(value):
    """Match documentary_pipeline._digest, including its final newline."""
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False,
                     allow_nan=False, separators=(",", ":")) + "\n"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON property: " + key)
        result[key] = value
    return result


def read_json(path):
    path = Path(path)
    if path.stat().st_size > MAX_JSON:
        raise ValueError("JSON evidence exceeds the 64 MiB bound")
    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_object,
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Nonfinite JSON: " + value)))
    canonical_digest(value)
    return value


def _json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(_json_bytes(value))


def local_path(value, base=None, *, confined=False, directory=False):
    """Reject URLs, traversal, symlinks and nonregular inputs on every route."""
    if not isinstance(value, (str, Path)):
        raise ValueError("An explicit local path is required")
    text = str(value)
    if not text or text != text.strip() or any(ord(c) < 32 for c in text):
        raise ValueError("Paths must be local and contain no control characters")
    part = Path(text)
    native_drive = bool(part.drive and part.is_absolute())
    if text.startswith(("\\\\", "//")) or str(part.drive).startswith(("\\\\", "//")):
        raise ValueError("Network shares are not local project paths")
    if (":" in text and (not native_drive or ":" in text[len(part.drive):])) or ("\\" in text and os.name != "nt"):
        raise ValueError("URI schemes and foreign drive paths are not local files")
    if ".." in part.parts or text.startswith("~"):
        raise ValueError("Paths cannot contain traversal or home expansion")
    base = Path(base or Path.cwd()).absolute()
    path = part.absolute() if part.is_absolute() else (base / part).absolute()
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("Symlink paths are not accepted: " + str(path))
    path = path.resolve()
    if confined and not path.is_relative_to(base.resolve()):
        raise ValueError("Artifact escapes its project directory")
    if path.exists():
        mode = path.stat().st_mode
        if not (stat.S_ISDIR(mode) if directory else stat.S_ISREG(mode)):
            raise ValueError("Expected a regular " + ("directory: " if directory else "file: ") + str(path))
    return path


def _fresh_directory(path, protected=()):
    path = local_path(path, directory=True)
    if any(path == source or path.is_relative_to(source) for source in protected):
        raise ValueError("Exports must be outside their immutable source project")
    if path.exists():
        raise ValueError("Output already exists; preserve previous evidence and choose a new directory")
    path.mkdir(parents=True)
    return path


def _verify_record(root, record, *, confined=False):
    if not isinstance(record, dict) or set(record) != {"path", "sha256", "size_bytes"}:
        raise ValueError("File records need exactly path, sha256 and size_bytes")
    if not isinstance(record["sha256"], str) or not HEX.fullmatch(record["sha256"]):
        raise ValueError("File record needs a lowercase SHA-256")
    if type(record["size_bytes"]) is not int or record["size_bytes"] < 0:
        raise ValueError("File byte count must be a nonnegative integer")
    path = local_path(record["path"], root, confined=confined)
    if not path.is_file():
        raise ValueError("Missing recorded file: " + str(path))
    before = path.stat()
    if before.st_size != record["size_bytes"] or sha256(path) != record["sha256"]:
        raise ValueError("Recorded bytes changed: " + str(path))
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("File changed while being verified: " + str(path))
    return path


@dataclass(frozen=True)
class VerifiedProject:
    """A byte-verified snapshot; constructing one does not grant approval.

    ``files`` maps project-relative active artifact names to exact file records.
    ``sources`` lists external declared/tracked inputs with absolute paths.
    ``source_inputs`` also includes generated inputs inside the project. Records
    contain path, sha256 and size_bytes; source code is verified, never executed
    from a state record. ``state_sha256`` hashes the original state file bytes.
    ``runtime_tools`` identifies narrowly verified executable dependencies;
    they remain source-hashed metadata and are never archive payloads.
    """
    root: Path
    repository: Path
    state: dict
    state_sha256: str
    files: dict
    sources: list
    source_inputs: list
    required_stage: str
    _artifacts: dict = field(repr=False)
    runtime_tools: list = field(default_factory=list)

    def artifact(self, stage, role):
        try:
            return self._artifacts[stage][role]
        except KeyError as exc:
            raise ValueError(f"Missing completed artifact {stage}.{role}") from exc

    def assert_unchanged(self):
        """Recheck source/state/artifact bytes without touching pipeline state."""
        if sha256(self.root / "project_state.json") != self.state_sha256:
            raise ValueError("Project state changed during export")
        checked = set()
        for record in [*self.files.values(), *self.source_inputs]:
            path = local_path(record["path"], self.root)
            if path in checked:
                continue
            _verify_record(self.root, record, confined=not Path(record["path"]).is_absolute())
            checked.add(path)


def _tier_a_runtime_tool(root, repository, config, row, artifacts, files, verify):
    """Verify the one explicit Blender dependency without executing/copying it.

    This is an exception for the original demo's bound ledger worker, not an
    additional external-source search root. Its complete active plate proof,
    exact profile and trusted local worker source must all agree with the tool.
    """
    stage_config = config["stages"]["ledger"]
    declared = row["declared"]
    handler = declared["handler"]
    producer = repository / "examples/documentary-demo"
    if (config.get("purpose") != "fictional_demo" or config.get("options", {}).get("tier") != "A" or
            stage_config.get("handler") != "demo_ledger" or stage_config.get("options", {}).get("tier") != "A" or
            local_path(handler.get("source"), root) != producer / "run_demo.py" or
            handler.get("callable", "").rsplit(".", 1)[-1] != "demo_ledger" or
            row.get("metadata", {}).get("tier") != "A" or row["metadata"].get("local_blender_executed") is not True):
        raise ValueError("External Blender metadata requires the explicit original Tier A ledger")
    configured = stage_config.get("inputs", {}).get("blender")
    if not isinstance(configured, str) or not Path(configured).is_absolute():
        raise ValueError("Tier A Blender must be the explicitly selected absolute executable")
    record = declared["sources"].get("blender")
    tool = verify(record)
    if tool != local_path(configured, root):
        raise ValueError("Tier A Blender differs from its requested executable")
    tracked = [value for value in row["tracked_sources"].values() if local_path(value["path"], root) == tool]
    if len(tracked) != 1 or any(tracked[0][key] != record[key] for key in ("sha256", "size_bytes")):
        raise ValueError("Tier A Blender lacks its exact tracked tool record")
    proof_path = artifacts["ledger"].get("local_3d_plates")
    if proof_path is None:
        raise ValueError("Tier A Blender lacks its active local 3D plate proof")
    proof = read_json(proof_path)
    if not isinstance(proof, dict) or not isinstance(proof.get("inputs"), dict):
        raise ValueError("Malformed Tier A plate proof inputs")
    inputs = proof.get("inputs", {})
    status = inputs.get("blender", {})
    if not isinstance(status, dict):
        raise ValueError("Malformed Tier A Blender tool proof")
    version = status.get("version_tuple")
    if (not isinstance(version, list) or len(version) != 3 or any(type(item) is not int for item in version) or
            tuple(version) < (4, 2, 0) or status.get("version") != ".".join(map(str, version)) or
            status.get("available") is not True or status.get("error") is not None or
            local_path(status.get("path"), root) != tool or status.get("sha256") != record["sha256"]):
        raise ValueError("Tier A plate proof differs from the bound Blender tool")
    for name, key in (("tier_a.py", "launcher_sha256"), ("blender_scene.py", "worker_sha256")):
        source = producer / name
        declared_source = [value for value in declared["sources"].values() if local_path(value["path"], root) == source]
        tracked_source = [value for value in row["tracked_sources"].values() if local_path(value["path"], root) == source]
        if (len(declared_source) != 1 or len(tracked_source) != 1 or
                verify(declared_source[0]) != source or verify(tracked_source[0]) != source or
                inputs.get(key) != declared_source[0]["sha256"] or inputs.get(key) != sha256(HERE / name)):
            raise ValueError("Tier A plate proof differs from its declared/tracked local worker")
    profile_path = artifacts["brand_look"].get("look_profile")
    if profile_path is None or inputs.get("profile_sha256") != sha256(profile_path):
        raise ValueError("Tier A plate proof differs from the active look profile")
    profile = read_json(profile_path)
    if any(inputs.get(key) != profile.get(key) for key in ("palette", "textures", "motion")):
        raise ValueError("Tier A plate proof differs from its profile settings")
    fingerprint = hashlib.sha256(json.dumps(inputs, sort_keys=True, allow_nan=False).encode()).hexdigest()
    if proof.get("fingerprint") != fingerprint:
        raise ValueError("Tier A plate proof input fingerprint changed")
    # Load only this checkout's known verifier. No source path from the state
    # is imported, and validate_plate() only reads local proof/artifact bytes.
    spec = importlib.util.spec_from_file_location("_documentary_export_tier_a", HERE / "tier_a.py")
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    # Command paths describe the explicitly selected producing checkout. The
    # verifier code still comes from this checkout and its hashes matched above.
    worker.HERE = producer
    plates = proof.get("plates")
    if (proof.get("schema") != worker.SCHEMA or proof.get("complete") is not True or proof.get("tier") != "A" or
            proof.get("status") != "rendered_review_required" or not isinstance(plates, list) or
            any(not isinstance(plate, dict) for plate in plates) or
            inputs.get("size") != list(worker.PLATE_SIZE) or inputs.get("motifs") != list(worker.MOTIFS) or
            [plate.get("motif") for plate in plates] != list(worker.MOTIFS)):
        raise ValueError("Tier A tool metadata needs all three completed original plates")
    for plate in plates:
        worker.validate_plate(proof_path.parent, plate, inputs)
        for item in plate["artifacts"]:
            path = local_path(item["path"], proof_path.parent, confined=True)
            active = files.get(path.relative_to(root).as_posix())
            if active is None or (active["sha256"], active["size_bytes"]) != (item["sha256"], item["bytes"]):
                raise ValueError("Tier A tool proof references an unbound plate artifact")
    return {"tool": "blender", "stage": "ledger", **record, "path": str(tool),
            "version": status["version"], "version_tuple": version,
            "proof": deepcopy(files[proof_path.relative_to(root).as_posix()]),
            "bundled": False, "scope": "Verified runtime dependency metadata; the exporter never runs or copies the executable"}


def read_project(root, *, require="deliver", repository=None):
    """Verify the complete stage prefix and all its active bytes, read-only.

    Historical invalidated attempts are retained in state but are not treated
    as current outputs. ``require='review'`` supports later genuine review
    binding before delivery; ``require='finish'`` supports encoded showcase
    extraction. No approval is created and no Pipeline writer is instantiated.
    """
    if require not in STAGES:
        raise ValueError("Unknown required documentary stage")
    root = local_path(root, directory=True)
    repository = local_path(repository or REPOSITORY, directory=True)
    state_path = local_path("project_state.json", root, confined=True)
    state_sha = sha256(state_path)
    state = read_json(state_path)
    if not isinstance(state, dict) or state.get("schema") != "documentary-project-state/1":
        raise ValueError("Unsupported project state schema")
    if state.get("state_digest") != canonical_digest({key: value for key, value in state.items() if key != "state_digest"}):
        raise ValueError("Project state checksum changed")
    if type(state.get("revision")) is not int or state["revision"] < 1:
        raise ValueError("Project state has no completed revision")
    config, rows = state.get("config"), state.get("stages")
    if not isinstance(config, dict) or config.get("schema") != "documentary-pipeline/1" or not isinstance(rows, dict) or set(rows) - set(STAGES):
        raise ValueError("Malformed project config/stage inventory")
    if config.get("purpose", "production") not in {"production", "fictional_demo"}:
        raise ValueError("Unknown project purpose")
    required = STAGES[:STAGES.index(require) + 1]
    files, sources, artifacts, upstream, runtime_tools = {}, {}, {}, {}, []
    checked = {}

    def verify(record, confined=False):
        path = local_path(record.get("path") if isinstance(record, dict) else None, root, confined=confined)
        normalized = {**record, "path": str(path)}
        if path in checked:
            if checked[path] != normalized:
                raise ValueError("Conflicting records for one local file")
        else:
            _verify_record(root, record, confined=confined)
            checked[path] = normalized
        return path

    for stage in required:
        row = rows.get(stage, {})
        if row.get("status") != "complete" or row.get("complete") is not True or row.get("stage") != stage:
            raise ValueError("Required stage is not complete: " + stage)
        declared = row.get("declared")
        if not isinstance(declared, dict) or row.get("declared_digest") != canonical_digest(declared):
            raise ValueError("Declared-stage checksum changed: " + stage)
        if declared.get("stage") != stage or declared.get("upstream") != upstream:
            raise ValueError("Stage upstream bindings differ: " + stage)
        if (declared.get("stage_config") != config.get("stages", {}).get(stage, {}) or
                declared.get("project_options") != config.get("options", {}) or
                declared.get("purpose") != config.get("purpose", "production")):
            raise ValueError("Declared stage differs from saved configuration")
        payload_keys = ("stage", "declared_digest", "tracked_sources", "artifacts", "metadata", "progress", "complete")
        if any(key not in row for key in payload_keys) or row.get("checkpoint_digest") != canonical_digest({key: row[key] for key in payload_keys}):
            raise ValueError("Checkpoint checksum changed: " + stage)
        if not isinstance(row["artifacts"], dict) or not row["artifacts"] or not isinstance(row["tracked_sources"], dict):
            raise ValueError("Stage lacks its actual artifact/source records")
        stage_config = config.get("stages", {}).get(stage, {})
        expected = dict(stage_config.get("inputs", {}))
        for index, value in enumerate([*config.get("source_files", []), *stage_config.get("source_files", [])]):
            expected[f"dependency_{index:04d}"] = value
        declared_sources = declared.get("sources")
        if not isinstance(declared_sources, dict) or set(declared_sources) != set(expected):
            raise ValueError("Declared source roles differ from stage configuration")
        for role, record in declared_sources.items():
            if local_path(record["path"], root) != local_path(expected[role], root):
                raise ValueError("Declared source path differs from configuration")
        for record in [*declared_sources.values(), *row["tracked_sources"].values()]:
            path = verify(record)
            if not path.is_relative_to(root) and not path.is_relative_to(repository):
                selected_tool = stage_config.get("inputs", {}).get("blender")
                if (stage != "ledger" or config.get("options", {}).get("tier") != "A" or
                        stage_config.get("options", {}).get("tier") != "A" or not selected_tool or
                        path != local_path(selected_tool, root)):
                    raise ValueError("Source is outside the explicitly selected project/repository")
            sources[str(path)] = {**record, "path": str(path)}
        handler = declared.get("handler", {})
        code = local_path(handler.get("source"), root)
        if not (code.is_relative_to(root) or code.is_relative_to(repository)) or sha256(code) != handler.get("source_sha256"):
            raise ValueError("Registered handler source changed")
        sources[str(code)] = {"path": str(code), "sha256": handler["source_sha256"], "size_bytes": code.stat().st_size}
        if declared.get("pipeline_sha256") != sha256(SCRIPTS / "documentary_pipeline.py"):
            raise ValueError("Pipeline runtime differs from this completed run")
        artifacts[stage] = {}
        for role, record in row["artifacts"].items():
            if not isinstance(role, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", role):
                raise ValueError("Malformed artifact role")
            if Path(record["path"]).is_absolute():
                raise ValueError("Project artifact paths must remain relative")
            path = verify(record, confined=True)
            relative = path.relative_to(root).as_posix()
            if path == state_path:
                raise ValueError("State cannot also be a stage artifact")
            if relative in files and files[relative] != record:
                raise ValueError("Artifact aliases disagree")
            files[relative] = deepcopy(record)
            artifacts[stage][role] = path
        if (stage == "ledger" and config.get("options", {}).get("tier") == "A" and
                stage_config.get("options", {}).get("tier") == "A" and
                stage_config.get("inputs", {}).get("blender") is not None):
            runtime_tools.append(_tier_a_runtime_tool(root, repository, config, row, artifacts, files, verify))
        if stage in GATES:
            approval = row.get("approval", {})
            if approval.get("checkpoint_digest") != row["checkpoint_digest"]:
                raise ValueError("Approval refers to a different checkpoint")
            status = approval.get("status")
            if status not in {"approved", "execution_authorized_unreviewed"}:
                raise ValueError("Required gate has no current decision")
            if status == "execution_authorized_unreviewed":
                authorization = approval.get("authorization", {})
                if (config.get("purpose") != "fictional_demo" or approval.get("review_status") != "not_reviewed" or
                        authorization.get("scope") != "fictional_demo_execution" or not authorization.get("statement") or not authorization.get("actor")):
                    raise ValueError("Fixture permission cannot be relabelled as visual approval")
            elif not approval.get("actor") or not approval.get("note"):
                raise ValueError("Recorded approval lacks its actual actor or statement")
        upstream[stage] = row["checkpoint_digest"]
    if sha256(state_path) != state_sha:
        raise ValueError("Project state changed while it was being read")
    inputs = [sources[key] for key in sorted(sources)]
    return VerifiedProject(root, repository, state, state_sha, files,
                           [record for record in inputs if not Path(record["path"]).is_relative_to(root)],
                           inputs, require, artifacts, runtime_tools)


def _project(value, required):
    project = value if isinstance(value, VerifiedProject) else read_project(value, require=required)
    if STAGES.index(project.required_stage) < STAGES.index(required):
        raise ValueError("Verified project does not cover the required stage: " + required)
    return project


def _media(project):
    movie = project.artifact("finish", "film")
    ledger = project.artifact("ledger", "ledger")
    plan, _, fps = load_plan(ledger)
    scene = read_json(project.artifact("ledger", "scene"))
    if scene.get("fps") is None or Fraction(str(scene["fps"])) != fps or scene.get("total_frames") != plan["total_frames"]:
        raise ValueError("Scene and ledger use different picture clocks")
    encoded = read_json(project.artifact("finish", "encode_report"))
    if encoded.get("sha256") != sha256(movie) or encoded.get("status") != "complete":
        raise ValueError("Encode evidence does not bind the actual finished movie")
    decoded = encoded.get("decode", {})
    size = (scene.get("width"), scene.get("height"))
    if (decoded.get("decoded_frames") != plan["total_frames"] or decoded.get("fps") != str(fps) or
            decoded.get("size") != list(size) or decoded.get("pts_verified") is not True):
        raise ValueError("Completed decode evidence differs from the actual picture contract")
    loudness = read_json(project.artifact("finish", "loudness"))
    if (loudness.get("movie_sha256") != sha256(movie) or loudness.get("passed") is not True or
            not isinstance(loudness.get("integrated_lufs"), (int, float)) or
            abs(loudness["integrated_lufs"] + 14) > 1 or loudness.get("true_peak_upper_bound_dbtp", 0) > -1):
        raise ValueError("Final movie loudness evidence is missing, stale or outside its limit")
    return movie, ledger, plan, fps, size


def _extract_encoded(movie, ledger, output_dir, frames, *, ffmpeg=None, ffprobe=None, context=None):
    """Export selected native PNGs while auditing the entire encoded timeline."""
    movie, ledger = local_path(movie), local_path(ledger)
    plan, _, fps = load_plan(ledger)
    frames = list(frames)
    if not frames or any(type(value) is not int or not 0 <= value < plan["total_frames"] for value in frames) or frames != sorted(set(frames)):
        raise ValueError("Showcase frames must be unique ordered actual global frame indices")
    binary = resolve_tool("ffmpeg", ffmpeg, required=True)
    probe_binary = resolve_tool("ffprobe", ffprobe)
    metadata, probe_command, size = probe_movie(probe_binary, movie, fps, plan["total_frames"], ffmpeg=binary)
    source = {"movie": str(movie), "movie_sha256": sha256(movie), "ledger": str(ledger), "ledger_sha256": sha256(ledger)}
    output = _fresh_directory(output_dir)
    write_json(output / "_INCOMPLETE.json", {"schema": "documentary-demo-showcase/1", "source": source})
    try:
        pattern = output / "selected_%08d.png"
        expression = "showinfo@decoded=checksum=0,select='" + select_expression(frames) + "',showinfo@selected=checksum=0,format=rgb24"
        command = tool_command(binary, ["-hide_banner", "-nostdin", "-nostats", "-loglevel", "info", "-xerror", "-err_detect", "explode",
            "-threads", "1", "-filter_threads", "1", "-copyts", "-noautorotate", "-protocol_whitelist", "file,pipe", "-i", movie,
            "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", expression, "-fps_mode", "passthrough", "-c:v", "png", "-pix_fmt", "rgb24",
            "-threads", "1", "-start_number", "0", "-f", "image2", pattern])
        decoded, selected, time_base, rate = decode_and_extract(command, output / "decode.log", plan["total_frames"], size)
        validate_decode(decoded, selected, frames, plan["total_frames"], fps, time_base, rate)
        if len(list(output.glob("selected_*.png"))) != len(frames):
            raise ValueError("Encoded-frame extraction produced a different file count")
        records = []
        for index, frame in enumerate(frames):
            path = output / f"frame_{frame:06d}.png"
            (output / f"selected_{index:08d}.png").rename(path)
            with Image.open(path) as image:
                if image.size != size or image.mode != "RGB" or image.format != "PNG":
                    raise ValueError("Showcase is not a native-size lossless RGB PNG")
                image.verify()
            records.append({"frame": frame, "path": path.name, "sha256": sha256(path), "size_bytes": path.stat().st_size,
                            "width": size[0], "height": size[1], "pts": decoded[frame]["pts"]})
        if sha256(movie) != source["movie_sha256"] or sha256(ledger) != source["ledger_sha256"]:
            raise ValueError("Encoded movie or ledger changed during extraction")
        write_json(output / "probe.json", metadata)
        write_json(output / "commands.json", {"decode": command, "probe": probe_command})
        write_json(output / "decode-audit.json", {"time_base": str(time_base), "fps": str(rate), "decoded": decoded, "selected": selected})
        report = {"schema": "documentary-demo-showcase/1", "status": "extracted_only", "source": source,
                  "fps": str(fps), "total_frames": plan["total_frames"], "native_size": list(size),
                  "requested_frames": frames, "decoded_frames": len(decoded), "frames": records, "context": context or {},
                  "method": "Fresh full sequential decode of the final movie; select(n), exact PTS audit, no seek, crop, scale or re-render",
                  "scope": NOTICE, "output": str(output)}
        report["evidence"] = [{"path": path.name, "sha256": sha256(path), "size_bytes": path.stat().st_size}
                              for path in sorted(output.iterdir()) if path.is_file() and path.name != "_INCOMPLETE.json"]
        write_json(output / "index.json", report)
        (output / "_INCOMPLETE.json").unlink()
        return report
    except BaseException as exc:
        write_json(output / "FAILED.json", {"status": "incomplete", "error": str(exc), "source": source})
        raise


def extract_showcase(project, output_dir, *, frames=SHOWCASE_FRAMES, ffmpeg=None, ffprobe=None):
    """Decode the actual movie into seven showcase frames, including f1427."""
    project = _project(project, "finish")
    output = local_path(output_dir, directory=True)
    if output.is_relative_to(project.root):
        raise ValueError("Showcase output must remain outside the immutable source project")
    movie, ledger, _, _, _ = _media(project)
    result = _extract_encoded(movie, ledger, output, frames, ffmpeg=ffmpeg, ffprobe=ffprobe,
                              context={"project_state_sha256": project.state_sha256,
                                       "profile_sha256": sha256(project.artifact("brand_look", "look_profile"))})
    project.assert_unchanged()
    return result


def compare_projects(left, right, output_dir, *, frames=SHOWCASE_FRAMES, ffmpeg=None, ffprobe=None):
    """Show matched encoded frames from the same story and two actual profiles."""
    from look_profile import load_profile
    left, right = _project(left, "finish"), _project(right, "finish")
    for stage, role in (("script", "script"), ("voice", "voice")):
        if sha256(left.artifact(stage, role)) != sha256(right.artifact(stage, role)):
            raise ValueError("Brand comparison requires the same exact script and unpadded voice")
    media = [_media(project) for project in (left, right)]
    if (media[0][2]["total_frames"], media[0][3], media[0][4]) != (media[1][2]["total_frames"], media[1][3], media[1][4]):
        raise ValueError("Brand comparison needs the same native picture clock and geometry")
    profiles = [load_profile(project.artifact("brand_look", "look_profile")) for project in (left, right)]
    if profiles[0]["_runtime"]["sha256"] == profiles[1]["_runtime"]["sha256"]:
        raise ValueError("Brand comparison needs two distinct look profiles")
    output = _fresh_directory(output_dir, (left.root, right.root))
    captures = [extract_showcase(project, output / name, frames=frames, ffmpeg=ffmpeg, ffprobe=ffprobe)
                for project, name in ((left, "left"), (right, "right"))]
    cell_width, picture_height, caption_height, header = 960, 540, 56, 84
    height = header + len(frames) * (picture_height + caption_height)
    canvas = Image.new("RGB", (cell_width * 2, height), profiles[0]["palette"]["base"])
    draw = ImageDraw.Draw(canvas)
    pairs = []
    for column, (profile, capture) in enumerate(zip(profiles, captures)):
        x = column * cell_width
        draw.rectangle((x, 0, x + cell_width, height), fill=profile["palette"]["base"])
        face = ImageFont.truetype(str(profile["_runtime"]["fonts"]["display"]), 36)
        name = profile["brand"]["name"]
        while draw.textlength(name, font=face) > cell_width - 40 and face.size > 10:
            face = ImageFont.truetype(str(profile["_runtime"]["fonts"]["display"]), face.size - 1)
        draw.text((x + 20, 20), name, font=face, fill=profile["palette"]["ink"])
        label_font = ImageFont.truetype(str(profile["_runtime"]["fonts"]["text"]), 22)
        for row, record in enumerate(capture["frames"]):
            y = header + row * (picture_height + caption_height)
            image_path = Path(capture["output"]) / record["path"]
            with Image.open(image_path) as image:
                reduced = image.convert("RGB").resize((cell_width, picture_height), Image.Resampling.LANCZOS)
            canvas.paste(reduced, (x, y))
            draw.text((x + 18, y + picture_height + 12), f"Encoded frame {record['frame']} / {float(Fraction(record['frame'], 1) / media[column][3]):.3f} s",
                      font=label_font, fill=profile["palette"]["ink"])
            if column == 0:
                pairs.append({"frame": record["frame"], "left": {**record, "path": "left/" + record["path"]}})
            else:
                pairs[row]["right"] = {**record, "path": "right/" + record["path"]}
    picture = output / "brand_comparison.jpg"
    canvas.save(picture, "JPEG", quality=94, subsampling=0)
    report = {"schema": "documentary-demo-brand-comparison/1", "status": "comparison_rendered_review_required",
              "image": {"path": picture.name, "sha256": sha256(picture), "size_bytes": picture.stat().st_size, "size": list(canvas.size)},
              "projects": [{"brand": profile["brand"]["name"], "state_sha256": project.state_sha256,
                            "movie_sha256": capture["source"]["movie_sha256"], "profile_sha256": profile["_runtime"]["sha256"]}
                           for project, profile, capture in zip((left, right), profiles, captures)],
              "pairs": pairs, "scope": "Matching global frames from two actual encoded films. Native PNGs are retained; reduced cells are navigation images. " + NOTICE}
    left.assert_unchanged(); right.assert_unchanged()
    write_json(output / "brand_comparison.json", report)
    return report


@dataclass(frozen=True)
class ArchiveEntry:
    """One safe ZIP member backed by unchanged file bytes or a small derivative."""
    member: str
    sha256: str
    size_bytes: int
    source: Path | None = None
    data: bytes | None = None


def _member(name):
    path = PurePosixPath(name)
    if not isinstance(name, str) or not name or "\\" in name or ":" in name or path.is_absolute() or ".." in path.parts or any(ord(c) < 32 for c in name) or name != path.as_posix():
        raise ValueError("Unsafe or noncanonical ZIP member path")
    return name


def _entry(member, *, source=None, data=None, expected=None):
    _member(member)
    if (source is None) == (data is None):
        raise ValueError("Archive entries need exactly one file or byte source")
    if source is not None:
        source = local_path(source)
        record = {"path": str(source), "sha256": sha256(source), "size_bytes": source.stat().st_size}
        if expected is not None and (record["sha256"], record["size_bytes"]) != (expected["sha256"], expected["size_bytes"]):
            raise ValueError("Source changed while planning the archive")
        return ArchiveEntry(member, record["sha256"], record["size_bytes"], source=source)
    if not isinstance(data, bytes):
        raise ValueError("Generated archive entries must be explicit bytes")
    return ArchiveEntry(member, hashlib.sha256(data).hexdigest(), len(data), data=data)


def _zip_parts(entries, directory, name, max_bytes):
    """Stream bounded ordinary ZIPs, then verify every member by SHA-256.

    A conservative raw-byte bound includes DEFLATE expansion and ZIP headers;
    the finished archive is also checked. No frame/source tree is copied first.
    """
    if type(max_bytes) is not int or max_bytes < 16384:
        raise ValueError("ZIP size cap must be an integer of at least 16 KiB")
    ordered = sorted(entries, key=lambda item: item.member)
    if len({entry.member for entry in ordered}) != len(ordered):
        raise ValueError("ZIP members cannot repeat")
    groups, group, used = [], [], 4096
    for entry in ordered:
        _member(entry.member)
        allowance = entry.size_bytes + (entry.size_bytes // 1000 + 1) * 16 + len(entry.member.encode()) * 4 + 1024
        if allowance + 4096 > max_bytes:
            raise ValueError(f"Individual file exceeds ZIP part limit: {entry.member}; choose a larger explicit cap")
        if group and used + allowance > max_bytes:
            groups.append(group); group, used = [], 4096
        group.append(entry); used += allowance
    if group:
        groups.append(group)
    output = []
    for ordinal, group in enumerate(groups, 1):
        filename = f"{name}.zip" if len(groups) == 1 else f"{name}-{ordinal:02d}-of-{len(groups):02d}.zip"
        final, temporary = directory / filename, directory / (filename + ".partial")
        if final.exists() or temporary.exists():
            raise ValueError("Archive destination already exists")
        try:
            with zipfile.ZipFile(temporary, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
                for entry in group:
                    if entry.source is not None:
                        _verify_record(entry.source.parent, {"path": str(entry.source), "sha256": entry.sha256, "size_bytes": entry.size_bytes})
                    info = zipfile.ZipInfo(entry.member, date_time=(1980, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = (stat.S_IFREG | 0o644) << 16
                    info.create_system = 3
                    checksum, count = hashlib.sha256(), 0
                    source = entry.source.open("rb") if entry.source is not None else BytesIO(entry.data)
                    with source, archive.open(info, "w", force_zip64=True) as target:
                        for block in iter(lambda: source.read(1024 * 1024), b""):
                            target.write(block); checksum.update(block); count += len(block)
                    if checksum.hexdigest() != entry.sha256 or count != entry.size_bytes:
                        raise ValueError("Source changed while writing ZIP member: " + entry.member)
            if temporary.stat().st_size > max_bytes:
                raise ValueError("Completed ZIP exceeds its declared size cap")
            with zipfile.ZipFile(temporary) as archive:
                if archive.namelist() != [entry.member for entry in group]:
                    raise ValueError("ZIP inventory changed during publication")
                for entry in group:
                    checksum, count = hashlib.sha256(), 0
                    with archive.open(entry.member) as stream:
                        for block in iter(lambda: stream.read(1024 * 1024), b""):
                            checksum.update(block); count += len(block)
                    if checksum.hexdigest() != entry.sha256 or count != entry.size_bytes:
                        raise ValueError("ZIP readback differs from its verified source")
            os.replace(temporary, final)
            output.append({"path": filename, "sha256": sha256(final), "size_bytes": final.stat().st_size,
                           "part": ordinal, "parts": len(groups), "members": [{"path": entry.member, "sha256": entry.sha256, "size_bytes": entry.size_bytes} for entry in group]})
        except BaseException:
            # Retain a partial file for diagnosis; never publish it as complete.
            raise
    return output


def _cache_files(project):
    omitted = set()
    for stage in ("sequence", "render"):
        checkpoint = project.artifact(stage, "checkpoint")
        data = read_json(checkpoint)
        if data.get("schema") != "mental-world-render/1" or not isinstance(data.get("frames"), dict):
            raise ValueError("Unsupported renderer checkpoint while planning cache exclusions")
        for number, record in data["frames"].items():
            if not number.isdigit() or str(int(number)) != number or record.get("file") != f"frames/frame_{int(number):08d}.png":
                raise ValueError("Malformed cached-frame identity")
            path = local_path(record["file"], checkpoint.parent, confined=True)
            relative = path.relative_to(project.root).as_posix()
            actual = project.files.get(relative)
            if actual is None or any(actual[key] != record.get(key) for key in ("sha256", "size_bytes")):
                raise ValueError("Cache omission is not bound to a verified active frame")
            omitted.add(relative)
    return omitted


def _review_index(project):
    """Use the existing native-evidence verifier without running another decode."""
    from quality_triage import _checked_review_index
    from validate_shot_design import plan_digest
    movie, ledger, plan, fps, size = _media(project)
    triage_path = project.artifact("review", "triage")
    triage = read_json(triage_path)
    directory = triage_path.with_suffix(".review")
    index_path = local_path(directory / "index.json")
    if index_path.relative_to(project.root).as_posix() not in project.files:
        raise ValueError("Native review index is not an active pipeline artifact")
    index = read_json(index_path)
    identity = directory.stat()
    checked = _checked_review_index(directory, (identity.st_dev, identity.st_ino), index,
        movie, ledger, plan, fps, size, sha256(movie), sha256(ledger), plan_digest(plan))
    if triage.get("review_evidence") != checked:
        raise ValueError("Triage report and verified native review index disagree")
    return directory, index


def _portable_scene(project):
    original = project.artifact("ledger", "scene")
    scene = read_json(original)
    relocated = deepcopy(scene)
    changes = []
    sequence_sources = []

    if any(layer.get("kind") == "collage_scene" for shot in scene.get("shots", []) for layer in shot.get("layers", [])):
        from compositor.collage_scenes import compile_scene, image_fields
        expanded = compile_scene(scene, original.parent)
    else:
        expanded = scene
    if any("image_sequence" in layer for shot in expanded.get("shots", []) for layer in shot.get("layers", [])):
        from compositor.image_sequence import SequenceRegistry
        sequences = SequenceRegistry(expanded, original.parent, Fraction(str(scene["fps"])))
        # The manifest and its member paths retain their exact original bytes.
        # Every PNG, including unselected frames, must belong to the verified
        # project inventory before its scene reference can move.
        for path in sequences.assets():
            path = local_path(path)
            relative = path.relative_to(project.root).as_posix() if path.is_relative_to(project.root) else None
            if relative is None or relative not in project.files:
                raise ValueError("Portable sequence references an unverified or external generated asset")
            _verify_record(project.root, project.files[relative], confined=True)
            sequence_sources.append({"original": relative, "portable": "original/"+relative,
                                     "sha256": sha256(path), "size_bytes": path.stat().st_size})

    def move(value, field, source=None):
        path = source or (original.parent / value).resolve()
        path = local_path(path)
        if not path.is_relative_to(project.root) or path.relative_to(project.root).as_posix() not in project.files:
            raise ValueError("Portable scene references an unverified or external generated asset")
        member = "original/" + path.relative_to(project.root).as_posix()
        changes.append({"field": field, "original": value, "portable": member, "sha256": sha256(path)})
        return member

    relocated["look_profile"] = move(scene.get("look_profile"), "look_profile", project.artifact("brand_look", "look_profile"))
    for shot_index, shot in enumerate(relocated.get("shots", [])):
        for layer_index, layer in enumerate(shot.get("layers", [])):
            pointer = f"shots[{shot_index}].layers[{layer_index}]"
            if layer.get("kind") == "collage_scene":
                for parent, key, label in image_fields(layer):
                    field = pointer+"."+label
                    source = parent[key]
                    if isinstance(source, str):
                        parent[key] = move(source, field)
                        continue
                    if "image_sequence" in source:
                        seq = source["image_sequence"]
                        seq["manifest"] = move(seq["manifest"], field+".image_sequence.manifest")
                    else:
                        source["path"] = move(source["path"], field+".path")
                    if isinstance(source.get("mask"), str):
                        source["mask"] = move(source["mask"], field+".mask")
                    elif isinstance(source.get("mask"), dict) and "path" in source["mask"]:
                        source["mask"]["path"] = move(source["mask"]["path"], field+".mask.path")
            if layer.get("kind") == "image":
                from compositor.image_sequence import validate_image_spec
                validate_image_spec(layer)
                if "image_sequence" in layer:
                    layer["image_sequence"]["manifest"] = move(layer["image_sequence"]["manifest"], pointer + ".image_sequence.manifest")
                else:
                    layer["path"] = move(layer.get("path"), pointer + ".path")
            physical = layer.get("physical_motion", {})
            if isinstance(physical, dict) and physical.get("preset") == "stopmotion_bg_swap":
                parameters = physical.get("parameters", {})
                sheets = parameters.get("sheets") if isinstance(parameters, dict) else None
                if not isinstance(sheets, list) or len(sheets) != 4 or any(not isinstance(value, str) for value in sheets):
                    raise ValueError("Portable physical sheet swaps need their four actual local sources")
                parameters["sheets"] = [move(value, pointer+f".physical_motion.parameters.sheets[{index}]")
                                        for index, value in enumerate(sheets)]
            for key in ("font", "fontpath", "label_font", "numeral_font"):
                if key in layer:
                    layer[key] = move(layer[key], pointer + "." + key)
            if isinstance(layer.get("mask"), str):
                layer["mask"] = move(layer["mask"], pointer + ".mask")
            elif isinstance(layer.get("mask"), dict) and "path" in layer["mask"]:
                layer["mask"]["path"] = move(layer["mask"]["path"], pointer + ".mask.path")
    master = project.artifact("sound", "master")
    audio = "original/" + master.relative_to(project.root).as_posix()
    if "audio" in relocated:
        value = relocated["audio"]
        relocated["audio"] = move(value, "audio") if isinstance(value, str) else {**value, "path": move(value["path"], "audio.path")}
    raw = _json_bytes(relocated)
    report = {"schema": "documentary-demo-project-relocation/1", "original_scene": {"path": str(original), "sha256": sha256(original)},
                 "portable_scene": {"path": "scene.portable.json", "sha256": hashlib.sha256(raw).hexdigest()}, "path_changes": changes,
                 "master_audio": audio, "scope": "Path-only scene derivative. All original reports/state/assets remain byte-identical. The moved state cannot resume; rerender into a fresh directory with the matching repository runtime."}
    if sequence_sources:
        report["image_sequence_sources"] = sequence_sources
        report["image_sequence_scope"] = "Every original manifest/PNG is verified and retained unchanged; only the scene's manifest references move. PNG members remain relative to their unchanged manifest directory."
    return raw, report


def _packaging(project):
    candidates = {path for path in project._artifacts.get("deliver", {}).values() if path.name == "package-report.json"}
    if len(candidates) != 1:
        raise ValueError("Delivery must contain exactly one actual packaging report")
    path = candidates.pop()
    data = read_json(path)
    if data.get("schema") != "documentary-packaging/1" or data.get("profile_sha256") != sha256(project.artifact("brand_look", "look_profile")):
        raise ValueError("Packaging belongs to a different profile")
    for role, size in (("thumbnail", (1280, 720)), ("flyer", (1080, 1350))):
        image = local_path(data.get("outputs", {}).get(role), path.parent, confined=True)
        relative = image.relative_to(project.root).as_posix()
        if relative not in project.files or sha256(image) != data.get(role + "_sha256"):
            raise ValueError("Packaging image is not bound to the actual delivery")
        with Image.open(image) as opened:
            if opened.size != size:
                raise ValueError("Packaging uses the wrong native dimensions")
            opened.verify()
    return path, data


def _verified_copy(source, target, expected):
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as original, target.open("xb") as output:
        checksum, count = hashlib.sha256(), 0
        for block in iter(lambda: original.read(1024 * 1024), b""):
            output.write(block); checksum.update(block); count += len(block)
    if (checksum.hexdigest(), count) != (expected["sha256"], expected["size_bytes"]) or sha256(source) != expected["sha256"]:
        raise ValueError("Source changed while making a delivery copy")


def export_project(project, output_dir, *, max_zip_bytes=DEFAULT_ZIP_LIMIT,
                   include_native_review=True, extra_evidence=(), source_commit=None):
    """Publish separate verified movie/audio/project/review downloads.

    ZIP parts share one project/ root and contain unchanged original artifacts.
    A path-only editable scene derivative and relocation manifest live beside
    them. The Git source tree is never copied. source_commit is a caller-supplied
    reference, explicitly distinguished from the verified runtime file hashes.
    No cache is copied or deleted, and no rubric/approval decision is changed.
    """
    project = _project(project, "deliver")
    if type(include_native_review) is not bool:
        raise ValueError("include_native_review must be an explicit boolean")
    if source_commit is not None and (not isinstance(source_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", source_commit)):
        raise ValueError("Source commit must be a full lowercase Git object ID")
    movie, _, plan, fps, size = _media(project)
    review_directory, review_index = _review_index(project)
    packaging_path, packaging = _packaging(project)
    omitted = _cache_files(project)
    portable, relocation = _portable_scene(project)
    output = _fresh_directory(output_dir, (project.root,))
    write_json(output / "_INCOMPLETE.json", {"schema": "documentary-demo-export/1", "state_sha256": project.state_sha256})
    try:
        groups = {"audio": [], "editable-project": [], "native-review": []}
        tool_paths = {local_path(record["path"]) for record in project.runtime_tools}
        inventory, exclusions = [], []
        roles = {}
        for stage, entries in project._artifacts.items():
            for role, path in entries.items():
                roles.setdefault(path.relative_to(project.root).as_posix(), []).append(stage + "." + role)
        review_prefix = review_directory.relative_to(project.root).as_posix() + "/"
        for relative, record in sorted(project.files.items()):
            if relative in omitted:
                exclusions.append({**record, "reason": "Reproducible render/sequence PNG cache; original remains in its source project"})
                continue
            path = project.root / relative
            if path in tool_paths:
                raise ValueError("Runtime executables are metadata-only and cannot be packaged as artifacts")
            if path == movie:
                continue
            category = "native-review" if relative.startswith(review_prefix) else "audio" if any(role.startswith("sound.") for role in roles[relative]) or (path.suffix.lower() == ".wav" and any(role.startswith("voice.") for role in roles[relative])) else "editable-project"
            if category == "native-review" and not include_native_review:
                exclusions.append({**record, "reason": "Native review bundle explicitly omitted; retained in source project"})
                continue
            member = "project/original/" + relative
            groups[category].append(_entry(member, source=path, expected=record))
            inventory.append({"original": relative, "member": member, "bundle": category, "roles": roles[relative], "sha256": record["sha256"], "size_bytes": record["size_bytes"]})
        state_path = project.root / "project_state.json"
        groups["editable-project"].append(_entry("project/original/project_state.json", source=state_path,
                                               expected={"sha256": project.state_sha256, "size_bytes": state_path.stat().st_size}))
        groups["editable-project"].extend([_entry("project/scene.portable.json", data=portable),
                                           _entry("project/relocation.json", data=_json_bytes(relocation))])
        extras = []
        for index, value in enumerate(extra_evidence):
            path = local_path(value)
            if path in tool_paths:
                raise ValueError("Runtime executables are metadata-only and cannot be bundled as extra evidence")
            name = re.sub(r"[^A-Za-z0-9._-]", "_", path.name)
            member = f"project/extra-evidence/{index + 1:03d}-{name}"
            entry = _entry(member, source=path)
            groups["editable-project"].append(entry)
            extras.append({"original": str(path), "member": member, "sha256": entry.sha256, "size_bytes": entry.size_bytes})
        sources = {"schema": "documentary-demo-export-sources/1", "repository": "https://github.com/stanselorm-art/mental-world-directors",
                   "source_commit": source_commit, "commit_scope": "Caller-supplied checkout reference; individual runtime/input file hashes were verified against the completed state",
                   "verified_external_sources": project.sources, "all_verified_source_inputs": project.source_inputs,
                   "verified_runtime_tools": project.runtime_tools,
                   "source_copy": "Git repository code and runtime executables are not duplicated; use the matching checkout and installed local dependencies"}
        groups["editable-project"].append(_entry("project/runtime-sources.json", data=_json_bytes(sources)))
        readme = f"""# Editable generated documentary project

This download preserves the completed {size[0]} x {size[1]}, {fps} fps movie project ({plan['total_frames']} frames).
Extract every audio and editable-project ZIP part into the same directory. Native-review parts are optional for editing, and required for the complete supplied visual-review evidence.
The separate film.mp4 is the exact finished master; its hash is in export-index.json.

## Edit and render

Open scene.portable.json. It is a path-only derivative of the original scene; relocation.json records each changed path and both hashes. All profile assets, exact fonts/logo/LUT, original props, research, timing, packaging SVGs and sound files keep their original bytes under original/.
Use the matching stanselorm-art/mental-world-directors checkout and its already installed Python/Pillow/NumPy/FFmpeg environment. No runtime code or software installer is included here. runtime-sources.json records the exact verified source hashes and caller-supplied commit reference ({source_commit or 'not supplied'}).
For Tier A, it also records the exact local Blender dependency as metadata only. Generated plates and editable .blend files are preserved; the Blender executable is not bundled or invoked during export.
From this project directory, set PYTHONPATH to that checkout's skills/direct-mental-world-motion/scripts directory, then run:

    python -m compositor scene.portable.json --out new-render --audio {relocation['master_audio']} --encode

Use a fresh output directory. For bounded passes, add --time-limit-seconds 45; repeat with --resume until complete. Read the current compositor help before choosing additional local options. Editing any source changes the new render fingerprint.

## Evidence and limits

original/project_state.json is an unchanged audit snapshot, NOT a portable resumable checkpoint. Original absolute provenance paths describe where production occurred. The full frame caches were not copied; their recorded hashes remain available and the original caches were not deleted.
The export inventory maps original paths to archive members. Original native-review index paths retain their production context; use that map to locate their unchanged PNGs after moving the bundle. Research, source rights, approvals and self-score nulls are preserved verbatim. A completed export does not manufacture a visual or listening pass.
{NOTICE}
"""
        groups["editable-project"].append(_entry("project/README.md", data=readme.encode()))
        member_manifest = {"schema": "documentary-demo-export-members/1", "state_sha256": project.state_sha256,
                           "files": inventory, "excluded": exclusions, "extra_evidence": extras,
                           "portable_scene": relocation, "source_commit": source_commit,
                           "notice": "Original byte-bound evidence is preserved. Moved state cannot resume. " + NOTICE}
        groups["editable-project"].append(_entry("project/export-members.json", data=_json_bytes(member_manifest)))
        _verified_copy(movie, output / "film.mp4", project.files[movie.relative_to(project.root).as_posix()])
        archives = {name: _zip_parts(entries, output, name, max_zip_bytes) for name, entries in groups.items() if entries}
        proofs = {}
        proof_sources = {"brand-board.png": project.artifact("brand_look", "brand_board"),
                         "look-profile.json": project.artifact("brand_look", "look_profile"),
                         "loudness.json": project.artifact("finish", "loudness"),
                         "self-score.json": project.artifact("review", "rubric"),
                         "thumbnail.png": packaging_path.parent / packaging["outputs"]["thumbnail"],
                         "flyer-4x5.png": packaging_path.parent / packaging["outputs"]["flyer"]}
        for name, source in proof_sources.items():
            record = project.files[source.relative_to(project.root).as_posix()]
            destination = output / "proofs" / name
            _verified_copy(source, destination, record)
            proofs[name] = {"path": destination.relative_to(output).as_posix(), "sha256": record["sha256"], "size_bytes": record["size_bytes"]}
        project.assert_unchanged()
        for record in extras:
            _verify_record(Path("/"), {"path": record["original"], "sha256": record["sha256"], "size_bytes": record["size_bytes"]})
        result = {"schema": "documentary-demo-export/1", "status": "exported_verified_review_limits_preserved",
                  "project_state_sha256": project.state_sha256, "movie": {"path": "film.mp4", "sha256": sha256(movie), "size_bytes": movie.stat().st_size},
                  "archives": archives, "proofs": proofs, "native_review": {"included": include_native_review, "shots": len(review_index["shots"]), "boundaries": len(review_index["boundaries"]), "frames": len(review_index["frames"])},
                  "cache_exclusions": {"files": len(omitted), "size_bytes": sum(project.files[path]["size_bytes"] for path in omitted), "deleted_from_source": False},
                  "max_zip_bytes": max_zip_bytes, "source_commit": source_commit,
                  "approval_records": {stage: project.state["stages"][stage].get("approval") for stage in GATES},
                  "review": project.state["stages"]["review"]["metadata"], "extra_evidence": extras,
                  "portable_scene": relocation, "output": str(output), "notice": NOTICE}
        write_json(output / "export-index.json", result)
        (output / "_INCOMPLETE.json").unlink()
        return result
    except BaseException as exc:
        write_json(output / "FAILED.json", {"status": "incomplete", "error": str(exc), "state_sha256": project.state_sha256})
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify", help="Read and verify exact completed project bytes")
    verify.add_argument("--project", type=Path, required=True); verify.add_argument("--require", choices=STAGES, default="deliver")
    showcase = sub.add_parser("showcase", help="Extract fresh native frames from the final encoded movie")
    showcase.add_argument("--project", type=Path, required=True); showcase.add_argument("--out", type=Path, required=True)
    comparison = sub.add_parser("compare", help="Compare the same encoded global frames in two profiles")
    comparison.add_argument("--left", type=Path, required=True); comparison.add_argument("--right", type=Path, required=True); comparison.add_argument("--out", type=Path, required=True)
    for item in (showcase, comparison):
        item.add_argument("--frames", default=",".join(map(str, SHOWCASE_FRAMES)))
        item.add_argument("--ffmpeg"); item.add_argument("--ffprobe")
    export = sub.add_parser("export", help="Stream verified separate MP4 and standard ZIP downloads")
    export.add_argument("--project", type=Path, required=True); export.add_argument("--out", type=Path, required=True)
    export.add_argument("--max-zip-mib", type=int, default=200); export.add_argument("--include-native-review", action="store_true")
    export.add_argument("--evidence", type=Path, action="append", default=[]); export.add_argument("--source-commit")
    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            project = read_project(args.project, require=args.require)
            result = {"status": "verified", "required_stage": args.require, "state_sha256": project.state_sha256, "artifacts": len(project.files), "external_sources": len(project.sources), "notice": NOTICE}
        elif args.command in {"showcase", "compare"}:
            frames = [int(value) for value in args.frames.split(",")]
            options = {"frames": frames, "ffmpeg": args.ffmpeg, "ffprobe": args.ffprobe}
            result = extract_showcase(args.project, args.out, **options) if args.command == "showcase" else compare_projects(args.left, args.right, args.out, **options)
        else:
            result = export_project(args.project, args.out, max_zip_bytes=args.max_zip_mib * 1024 * 1024,
                                    include_native_review=args.include_native_review, extra_evidence=args.evidence, source_commit=args.source_commit)
        print(json.dumps({key: value for key, value in result.items() if key not in {"archives", "pairs", "frames", "evidence", "portable_scene"}}, indent=2, allow_nan=False))
        return 0
    except (ValueError, OSError, KeyError, RuntimeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
