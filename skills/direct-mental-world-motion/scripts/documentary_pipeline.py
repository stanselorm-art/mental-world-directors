#!/usr/bin/env python3
"""Offline documentary stages with byte-bound checkpoints and review gates.

Project JSON selects registered Python handlers, never commands or import paths.
The normal workflow stops for brand-board, script and style-frame approval. An
explicit fictional-demo execution authorization can run those fixtures while
recording that their images and sound have not received prior human review.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass, field
from fractions import Fraction
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


SCHEMA = "documentary-pipeline/1"
STATE_SCHEMA = "documentary-project-state/1"
STAGES = ("brief", "brand_look", "research", "script", "voice", "timing",
          "assets", "ledger", "styleframes", "sequence", "render", "sound",
          "finish", "review", "deliver")
GATES = frozenset({"brand_look", "script", "styleframes"})
RUBRIC = ("Layering/depth", "Camera", "Finishing", "Typography",
          "Editing rhythm", "Sound design", "Voice", "Writing", "Brand fit")
NOTICE = "Pipeline completion records executed work and source integrity; it is not visual, factual, listening or artistic acceptance."
_MAX_JSON = 64 * 1024 * 1024
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
_HEX = re.compile(r"[0-9a-f]{64}\Z")


class AwaitingInput(ValueError):
    """A required authored document or local input has not been provided."""


def _json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("utf-8")


def _digest(value):
    return hashlib.sha256(_json_bytes(value)).hexdigest()


def file_hash(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
        raise ValueError(f"{label} must be a nonempty single-line string")
    return value


def _path(root, value, *, confined=True, existing=False):
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise ValueError("Paths must name local files, never URLs or service locators")
    raw = str(value)
    value = Path(raw)
    # A native Windows drive is local. A URI scheme or network share is not.
    # Use this host's path flavour; accepting Windows syntax on POSIX would
    # silently reinterpret it as an unrelated relative filename.
    native_drive = bool(re.fullmatch(r"[a-zA-Z]:", value.drive)) and value.is_absolute()
    if (any(ord(character) < 32 for character in raw)
            or raw.startswith(("\\\\", "//"))
            or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", raw) and not native_drive):
        raise ValueError("Paths must name local files, never URLs or service locators")
    if ".." in value.parts:
        raise ValueError("Paths cannot contain parent-directory traversal")
    path = value.absolute() if value.is_absolute() else (root / value).absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError(f"Symlink paths are not accepted: {path}")
    path = path.resolve()
    if confined and not path.is_relative_to(root):
        raise ValueError("Artifact/output paths must stay within the project directory")
    if existing and not path.is_file():
        raise AwaitingInput(f"Required local file is missing: {path}")
    return path


def read_json(path):
    path = Path(path)
    if path.stat().st_size > _MAX_JSON:
        raise ValueError("JSON file exceeds the 64 MiB bound")
    value = json.loads(path.read_text(encoding="utf-8"))
    _json_bytes(value)
    return value


def _atomic_json(path, value):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("JSON output cannot replace a symlink")
    raw = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


def _file_record(root, path, *, confined=False):
    path = _path(root, path, confined=confined, existing=True)
    before = path.stat()
    digest = file_hash(path)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError(f"Source changed during hashing: {path}")
    return {"path": str(path.relative_to(root)) if path.is_relative_to(root) else str(path),
            "sha256": digest, "size_bytes": after.st_size}


def _matches(root, record, *, confined=False):
    if not isinstance(record, dict) or not _HEX.fullmatch(str(record.get("sha256", ""))):
        return False
    try:
        return _file_record(root, record["path"], confined=confined) == record
    except (ValueError, OSError, KeyError):
        return False


def _code_identity(handler):
    if not callable(handler):
        raise ValueError("A registered handler must be a trusted Python callable")
    target = handler if inspect.isfunction(handler) else handler.__call__
    source = inspect.getsourcefile(target)
    if not source or not Path(source).is_file():
        raise ValueError("Registered handlers need a real local Python source file for resume integrity")
    result = {"callable": target.__module__ + "." + target.__qualname__,
              "source": str(Path(source).resolve()), "source_sha256": file_hash(source)}
    if hasattr(target, "__code__"):
        # co_code is the stable instruction stream. marshal(code) can change
        # its reference-encoding flags as objects become shared during a call.
        # Literal and nested-function edits are additionally bound by the full
        # source-file digest above; qualified names distinguish same-file APIs.
        result["bytecode_sha256"] = hashlib.sha256(target.__code__.co_code).hexdigest()
    return result


@dataclass
class StageResult:
    """A handler returns actual files, and may retain resumable progress.

    Files can be declared inputs or generated outputs, but must be inside the
    project. ``complete=False`` never opens an approval gate or advances a stage.
    ``metadata`` is evidence/limitations, not a declaration of automatic quality.
    """
    artifacts: dict[str, Path | str]
    complete: bool = True
    metadata: dict = field(default_factory=dict)
    progress: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.progress is None:
            self.progress = {}


class StageContext:
    def __init__(self, pipeline, stage, workdir, previous):
        self._pipeline = pipeline
        self.project_root = pipeline.root
        self.stage = stage
        self.workdir = workdir
        self.options = deepcopy(pipeline.config["stages"].get(stage, {}).get("options", {}))
        self.previous = deepcopy(previous or {})
        self.sources = {}

    def input(self, name, required=True):
        value = self._pipeline.config["stages"].get(self.stage, {}).get("inputs", {}).get(name)
        if value is None:
            if required:
                raise AwaitingInput(f"{self.stage} requires stages.{self.stage}.inputs.{name}")
            return None
        return self.track(_path(self.project_root, value, confined=False, existing=True))

    def artifact(self, stage, role):
        if stage not in STAGES or STAGES.index(stage) >= STAGES.index(self.stage):
            raise ValueError("Only earlier stage artifacts are available")
        record = self._pipeline.state["stages"].get(stage, {})
        if record.get("status") != "complete" or role not in record.get("artifacts", {}):
            raise AwaitingInput(f"{self.stage} requires the completed {stage}.{role} artifact")
        item = record["artifacts"][role]
        if not _matches(self.project_root, item, confined=True):
            raise ValueError(f"Earlier artifact changed: {stage}.{role}")
        return _path(self.project_root, item["path"], existing=True)

    def track(self, path):
        """Bind a discovered local dependency before using it (no file is fetched)."""
        path = _path(self.project_root, path, confined=False, existing=True)
        item = _file_record(self.project_root, path)
        old = self.sources.get(item["path"])
        if old is not None and old != item:
            raise ValueError("A tracked source changed during this stage")
        self.sources[item["path"]] = item
        return path

    def output(self, relative_name):
        if Path(relative_name).is_absolute():
            raise ValueError("Stage output names must be relative to their work directory")
        path = _path(self.workdir, relative_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def write_json(self, relative_name, data):
        path = self.output(relative_name)
        if path.exists():
            raise ValueError("Refusing to replace an existing authored stage artifact")
        _atomic_json(path, data)
        return path

    def collect(self, directory, prefix="file"):
        """Return individually hashable file roles for a generated artifact tree."""
        directory = _path(self.project_root, directory)
        return {f"{prefix}_{i:05d}": path for i, path in enumerate(sorted(directory.rglob("*"))) if path.is_file()}


class Pipeline:
    """Resume a local stage registry without trusting stale completion flags."""
    def __init__(self, project_root, config=None, handlers=None, execution_authorization=None):
        self.root = _path(Path.cwd().resolve(), project_root, confined=False)
        self.root.mkdir(parents=True, exist_ok=True)
        if config is None or isinstance(config, (str, Path)):
            config = read_json(_path(self.root, config or "pipeline.json", confined=False, existing=True))
        self.config = deepcopy(config)
        self.handlers = {**BUILTIN_HANDLERS, **(handlers or {})}
        self._validate_config()
        self.authorization = self._authorization(execution_authorization)
        self.state_path = _path(self.root, "project_state.json")
        if self.state_path.exists():
            self.state = read_json(self.state_path)
            if not isinstance(self.state, dict) or self.state.get("schema") != STATE_SCHEMA:
                raise ValueError("Unsupported project_state.json schema")
            digest = self.state.get("state_digest")
            if digest != _digest({k: v for k, v in self.state.items() if k != "state_digest"}):
                raise ValueError("Project state changed outside the checkpoint writer")
            if not isinstance(self.state.get("stages"), dict) or set(self.state["stages"]) - set(STAGES):
                raise ValueError("Malformed stage checkpoints")
        else:
            self.state = {"schema": STATE_SCHEMA, "status": "pending", "stages": {}, "history": [],
                          "revision": 0, "notice": NOTICE, "next_stage": STAGES[0]}
        self._disk_hash = file_hash(self.state_path) if self.state_path.exists() else None

    def _validate_config(self):
        value = self.config
        if not isinstance(value, dict) or value.get("schema") != SCHEMA:
            raise ValueError(f"Pipeline config schema must be {SCHEMA}")
        allowed = {"schema", "name", "purpose", "options", "source_files", "stages"}
        if set(value) - allowed:
            raise ValueError("Unknown project fields; commands and import strings are not supported")
        if value.get("purpose", "production") not in {"production", "fictional_demo"}:
            raise ValueError("purpose must be production or fictional_demo")
        if not isinstance(value.get("options", {}), dict) or not isinstance(value.get("source_files", []), list):
            raise ValueError("Project options must be an object and source_files an array")
        stages = value.setdefault("stages", {})
        if not isinstance(stages, dict) or set(stages) - set(STAGES):
            raise ValueError("Config contains an unknown documentary stage")
        for stage, item in stages.items():
            if not isinstance(item, dict) or set(item) - {"handler", "inputs", "options", "source_files"}:
                raise ValueError(f"Unsupported {stage} stage configuration")
            if not isinstance(item.get("inputs", {}), dict) or not isinstance(item.get("options", {}), dict) or not isinstance(item.get("source_files", []), list):
                raise ValueError("Stage inputs/options must be objects and source_files an array")
            handler = item.get("handler", stage)
            if not isinstance(handler, str) or handler not in self.handlers:
                raise ValueError(f"Unregistered local handler: {handler}")
            for key, path in item.get("inputs", {}).items():
                if not isinstance(key, str) or not _IDENTIFIER.fullmatch(key):
                    raise ValueError("Input roles need portable names")
                _path(self.root, path, confined=False)
        for path in value.get("source_files", []):
            _path(self.root, path, confined=False)
        _json_bytes(value)

    def _authorization(self, value):
        if value is None:
            return None
        if self.config.get("purpose") != "fictional_demo" or not isinstance(value, dict) or set(value) != {"scope", "actor", "statement"} or value["scope"] != "fictional_demo_execution":
            raise ValueError("Execution authorization is only supported for explicitly fictional demonstration fixtures")
        return {"scope": value["scope"], "actor": _text(value["actor"], "Authorization actor"),
                "statement": _text(value["statement"], "Actual user authorization")}

    def _save(self):
        current = file_hash(self.state_path) if self.state_path.exists() else None
        if current != self._disk_hash:
            raise ValueError("Project state changed in another writer; reload before resuming")
        self.state["revision"] += 1
        self.state["config"] = deepcopy(self.config)
        self.state["state_digest"] = _digest({k: v for k, v in self.state.items() if k != "state_digest"})
        _atomic_json(self.state_path, self.state)
        self._disk_hash = file_hash(self.state_path)

    def _handler(self, stage):
        return self.handlers[self.config["stages"].get(stage, {}).get("handler", stage)]

    def _declared(self, stage):
        item = self.config["stages"].get(stage, {})
        paths = dict(item.get("inputs", {}))
        for i, path in enumerate([*self.config.get("source_files", []), *item.get("source_files", [])]):
            paths[f"dependency_{i:04d}"] = path
        files = {name: _file_record(self.root, path) for name, path in sorted(paths.items())}
        if any((self.root / record["path"]).resolve() == self.state_path for record in files.values()):
            raise ValueError("project_state.json cannot be its own stage source")
        return {"stage": stage, "stage_config": item, "project_options": self.config.get("options", {}),
                "purpose": self.config.get("purpose", "production"), "sources": files,
                "handler": _code_identity(self._handler(stage)), "pipeline_sha256": file_hash(__file__),
                "upstream": {name: self.state["stages"][name]["checkpoint_digest"]
                             for name in STAGES[:STAGES.index(stage)] if name in self.state["stages"] and "checkpoint_digest" in self.state["stages"][name]}}

    def _invalidate(self, stage, reason):
        affected = STAGES[STAGES.index(stage):]
        previous = {name: self.state["stages"].pop(name) for name in affected if name in self.state["stages"]}
        if previous:
            self.state["history"].append({"invalidated_from": stage, "reason": reason, "records": previous})
        self.state.update(status="invalidated", next_stage=stage)
        self.state.pop("gate", None)

    def refresh(self):
        """Rehash sources and actual outputs, invalidating the first changed stage."""
        for stage in STAGES:
            record = self.state["stages"].get(stage)
            if not record or "declared_digest" not in record:
                break
            try:
                changed = _digest(self._declared(stage)) != record["declared_digest"]
            except (ValueError, OSError):
                changed = True
            if changed or any(not _matches(self.root, row) for row in record.get("tracked_sources", {}).values()):
                self._invalidate(stage, "Declared inputs, tracked local dependencies, handler code or earlier checkpoints changed")
                break
            if any(not _matches(self.root, row, confined=True) for row in record.get("artifacts", {}).values()):
                self._invalidate(stage, "A recorded artifact is missing or its actual bytes changed")
                break
        return deepcopy(self.state)

    def _gate(self, stage, record):
        if stage not in GATES or record.get("approval"):
            return False
        digest = record["checkpoint_digest"]
        if self.authorization is not None:
            record["approval"] = {"status": "execution_authorized_unreviewed", "checkpoint_digest": digest,
                                  "authorization": deepcopy(self.authorization), "review_status": "not_reviewed",
                                  "notice": "Permission to execute this fictional fixture does not assert prior board/script/frame approval or quality acceptance."}
            record["status"] = "complete"
            return False
        record["status"] = "awaiting_approval"
        self.state.update(status="awaiting_approval", next_stage=stage,
                          gate={"stage": stage, "digest": digest, "artifacts": deepcopy(record["artifacts"]),
                                "instruction": "Inspect these exact artifacts; approve this digest or adjust their inputs."})
        return True

    def approve(self, stage, digest, actor, note):
        self.refresh()
        record = self.state["stages"].get(stage, {})
        if stage not in GATES or record.get("status") != "awaiting_approval" or digest != record.get("checkpoint_digest"):
            self._save()
            raise ValueError("Approval must match the current pending gate and its unchanged artifact digest")
        record["approval"] = {"status": "approved", "checkpoint_digest": digest,
                              "actor": _text(actor, "Approval actor"), "note": _text(note, "Actual approval statement")}
        record["status"] = "complete"
        self.state.pop("gate", None)
        self.state.update(status="ready", next_stage=STAGES[STAGES.index(stage) + 1])
        self._save()
        return deepcopy(self.state)

    def run(self, until=None, max_stages=None):
        if until is not None and until not in STAGES:
            raise ValueError("Unknown stopping stage")
        if max_stages is not None and (type(max_stages) is not int or max_stages < 1):
            raise ValueError("max_stages must be a positive integer")
        self.refresh()
        completed = 0
        for stage in STAGES:
            old = self.state["stages"].get(stage, {})
            if old.get("status") == "awaiting_approval":
                if self._gate(stage, old):
                    self._save()
                    return deepcopy(self.state)
            if old.get("status") == "complete":
                if stage == until:
                    self.state.update(status="stopped", next_stage=STAGES[STAGES.index(stage) + 1] if stage != STAGES[-1] else None)
                    self._save()
                    return deepcopy(self.state)
                continue
            if old.get("status") == "incomplete" and old.get("progress", {}).get("awaiting_input"):
                self.state.update(status="awaiting_input", next_stage=stage, message=old["progress"]["awaiting_input"])
                self._save()
                return deepcopy(self.state)
            try:
                declared = self._declared(stage)
            except AwaitingInput as exc:
                self.state.update(status="awaiting_input", next_stage=stage, message=str(exc))
                self._save()
                return deepcopy(self.state)
            declared_digest = _digest(declared)
            resumable = old.get("status") == "incomplete" and old.get("declared_digest") == declared_digest
            if resumable:
                workdir = _path(self.root, old["workdir"])
            else:
                parent = _path(self.root, Path("pipeline-work") / stage / declared_digest[:20])
                parent.mkdir(parents=True, exist_ok=True)
                workdir = Path(tempfile.mkdtemp(prefix="attempt-", dir=parent))
            context = StageContext(self, stage, workdir, old.get("progress") if resumable else None)
            record = {"status": "running", "declared_digest": declared_digest,
                      "declared": declared, "workdir": str(workdir.relative_to(self.root))}
            self.state["stages"][stage] = record
            self.state.update(status="running", next_stage=stage)
            self.state.pop("message", None)
            self._save()
            try:
                if self._handler(stage) in BUILTIN_HANDLERS.values():
                    _bind_builtin_sources(context)
                result = self._handler(stage)(context)
                if not isinstance(result, StageResult) or type(result.complete) is not bool or not isinstance(result.artifacts, dict) or not result.artifacts:
                    raise ValueError("Handlers must return StageResult with at least one real artifact")
                if not isinstance(result.metadata, dict) or not isinstance(result.progress, dict):
                    raise ValueError("Stage metadata and progress must be JSON objects")
                artifacts = {}
                for role, path in result.artifacts.items():
                    if not isinstance(role, str) or not _IDENTIFIER.fullmatch(role):
                        raise ValueError("Artifact roles need portable names")
                    try:
                        artifacts[role] = _file_record(self.root, path, confined=True)
                    except AwaitingInput as exc:
                        raise ValueError(f"Handler declared a missing artifact: {role}") from exc
                    if _path(self.root, artifacts[role]["path"]) == self.state_path:
                        raise ValueError("project_state.json cannot be a stage artifact")
                if _digest(self._declared(stage)) != declared_digest or any(not _matches(self.root, row) for row in context.sources.values()):
                    raise ValueError("Stage inputs or handler code changed during execution")
                for earlier in STAGES[:STAGES.index(stage)]:
                    if any(not _matches(self.root, row, confined=True) for row in self.state["stages"][earlier]["artifacts"].values()):
                        raise ValueError("An earlier artifact changed during stage execution")
                payload = {"stage": stage, "declared_digest": declared_digest,
                           "tracked_sources": context.sources, "artifacts": artifacts,
                           "metadata": result.metadata, "progress": result.progress, "complete": result.complete}
                record.update(payload, checkpoint_digest=_digest(payload), status="complete" if result.complete else "incomplete")
                if not result.complete:
                    waiting = result.progress.get("awaiting_input")
                    self.state.update(status="awaiting_input" if waiting else "incomplete", next_stage=stage)
                    if waiting:
                        self.state["message"] = waiting
                    self._save()
                    return deepcopy(self.state)
                completed += 1
                if self._gate(stage, record):
                    self._save()
                    return deepcopy(self.state)
                self.state.pop("gate", None)
                self.state.update(status="ready", next_stage=STAGES[STAGES.index(stage) + 1] if stage != STAGES[-1] else None)
                self._save()
            except AwaitingInput as exc:
                record.update(status="awaiting_input", message=str(exc))
                self.state.update(status="awaiting_input", next_stage=stage, message=str(exc))
                self._save()
                return deepcopy(self.state)
            except BaseException as exc:
                record.update(status="failed", error=str(exc), tracked_sources=context.sources)
                self.state.update(status="failed", next_stage=stage, message=str(exc))
                self._save()
                raise
            if stage == until or max_stages is not None and completed >= max_stages:
                self.state["status"] = "stopped"
                self._save()
                return deepcopy(self.state)
        self.state.update(status="complete", next_stage=None)
        self._save()
        return deepcopy(self.state)


def _bind_builtin_sources(ctx):
    scripts = Path(__file__).resolve().parent
    paths = [*scripts.glob("*.py"), *scripts.glob("*.cjs"),
             *scripts.glob("compositor/*.py"), *scripts.glob("compositor/*.json"),
             *(scripts.parent / "schemas").glob("*.json")]
    font_root = scripts.parents[2] / "assets" / "fonts"
    paths.extend(path for path in font_root.rglob("*") if path.is_file())
    for path in sorted(set(paths)):
        ctx.track(path)


def _inside(ctx, path):
    return _path(ctx.project_root, path, existing=True)


def _copy(ctx, source, name):
    source = ctx.track(source)
    destination = ctx.output(name)
    with source.open("rb") as incoming, destination.open("xb") as outgoing:
        shutil.copyfileobj(incoming, outgoing)
    if file_hash(destination) != file_hash(source):
        raise ValueError("Local source changed while being copied")
    return destination


def _positive(value, label, lower=0, upper=86400):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not lower < value <= upper:
        raise ValueError(f"{label} must be finite and within ({lower}, {upper}]")
    return value


def _brief(ctx):
    source = ctx.input("brief")
    value = read_json(source)
    if not isinstance(value, dict):
        raise ValueError("Brief must be a JSON object")
    for key in ("topic", "angle", "audience"):
        _text(value.get(key), "Brief " + key)
    if type(value.get("factual")) is not bool:
        raise AwaitingInput("State explicitly whether this film is factual; factual claims need supplied or approved sources")
    if value.get("style_mode") != "documentary":
        raise AwaitingInput("Select style_mode: documentary explicitly for this recipe; other workflows retain mental_world by default")
    if ctx._pipeline.config.get("purpose") == "fictional_demo" and value["factual"]:
        raise ValueError("Fictional-demo execution authorization cannot be used for a factual film")
    value.setdefault("target_seconds", 600)
    value.setdefault("aspect", "16:9")
    value.setdefault("fps", 24)
    value.setdefault("bpm", 140)
    _positive(value["target_seconds"], "Target duration")
    _positive(value["bpm"], "Project BPM", upper=1000)
    if value["aspect"] not in {"16:9", "9:16", "4:5", "1:1"}:
        raise ValueError("Aspect must be 16:9, 9:16, 4:5 or 1:1")
    fps = Fraction(str(value["fps"]))
    if not 24 <= fps <= 30:
        raise ValueError("Documentary master fps must be from 24 to 30")
    value["schema"] = "documentary-brief/1"
    value["duration_status"] = "authoring_target_not_measured_audio"
    return StageResult({"brief": ctx.write_json("brief.json", value)}, metadata={"factual": value["factual"]})


def _brand_look(ctx):
    from build_look_profile import build_profile
    from render_brand_board import render_brand_board
    brief = read_json(ctx.artifact("brief", "brief"))
    kit, descriptor = ctx.input("kit", False), ctx.input("descriptor", False)
    catalog = ctx.input("font_catalog", False)
    overrides = ctx.input("overrides", False)
    for source in (kit, descriptor, catalog):
        if source is None:
            continue
        data = read_json(source)
        def file_records(value):
            if isinstance(value, dict):
                if "license_path" in value and "path" in value:
                    yield value
                for child in value.values():
                    yield from file_records(child)
            elif isinstance(value, list):
                for child in value:
                    yield from file_records(child)
        records = file_records(data)
        for item in records:
            if isinstance(item, dict):
                for key in ("path", "license_path"):
                    if key in item:
                        ctx.track(_path(source.parent, item[key], confined=False, existing=True))
    output = ctx.output("direction/look_profile.json")
    profile = build_profile(kit, descriptor, output=output, font_catalog=catalog,
                            overrides=read_json(overrides) if overrides else None, project_bpm=brief["bpm"])
    board = ctx.output("direction/brand_board.png")
    render_brand_board(output, board, seed=ctx.options.get("seed", 0))
    artifacts = {"look_profile": output, "brand_board": board, "board_evidence": board.with_suffix(".json"),
                 **ctx.collect(output.parent / (output.stem + ".assets"), "profile_asset")}
    return StageResult(artifacts, metadata={"brand": profile["brand"], "approval_scope": "Brand board and exact profile assets", "visual_review": "not_performed"})


def _research(ctx):
    brief = read_json(ctx.artifact("brief", "brief"))
    source = ctx.input("claims", required=brief["factual"])
    data = read_json(source) if source else {"schema": "documentary-research/1", "claims": []}
    if not isinstance(data, dict) or data.get("schema") != "documentary-research/1" or not isinstance(data.get("claims"), list):
        raise ValueError("Research input needs documentary-research/1 and a claims array")
    if brief["factual"] and not data["claims"]:
        raise AwaitingInput("A factual film needs a nonempty claim/source ledger")
    seen, unverified = set(), []
    lines = ["# Research sources", "", f"Topic: {brief['topic']}", "",
             "Factual film; evidence and confidence are recorded below." if brief["factual"] else "Explicitly fictional scenario. No real-company events or performance results are asserted.", ""]
    for claim in data["claims"]:
        if not isinstance(claim, dict):
            raise ValueError("Each research claim must be an object")
        identifier = _text(claim.get("id"), "Claim ID")
        if identifier in seen:
            raise ValueError("Claim IDs must be unique")
        seen.add(identifier)
        text = _text(claim.get("claim"), "Claim text")
        confidence = claim.get("confidence")
        if confidence not in {"high", "medium", "low", "unverified", "fictional"}:
            raise ValueError("Each claim needs high, medium, low, unverified or fictional confidence")
        locator = _text(claim.get("source"), "Source locator or authored-fiction reference")
        if brief["factual"]:
            if confidence == "fictional":
                raise ValueError("A factual claim cannot use fictional confidence")
            if claim.get("provided_by_user") is not True:
                if not isinstance(claim.get("user_approval"), str) or not claim["user_approval"].strip():
                    raise AwaitingInput(f"Claim {identifier}: record that its source was supplied or approved by the user")
        if confidence in {"low", "unverified"}:
            unverified.append(identifier)
        if "evidence_path" in claim:
            evidence = ctx.track(_path(source.parent, claim["evidence_path"], confined=False, existing=True))
            if claim.get("evidence_sha256") != file_hash(evidence):
                raise ValueError("Claim evidence differs from its recorded SHA-256")
        lines.extend([f"## {identifier}", "", text, "", f"Source: {locator}", f"Confidence: {confidence}", ""])
    if unverified:
        lines.extend(["## Unresolved factual verification", "", "Draft needs fact-checking: " + ", ".join(unverified) + ".", ""])
    markdown = ctx.output("research/sources.md")
    markdown.write_text("\n".join(lines), encoding="utf-8")
    report = {**data, "factual": brief["factual"], "unverified_claims": unverified,
              "scope": "Records supplied facts and source declarations. No web research or independent truth verification is performed."}
    return StageResult({"sources": markdown, "claims": ctx.write_json("research/claims.json", report)},
                       metadata={"fact_check_status": "draft_needs_fact_check" if unverified else "sources_recorded_not_independently_verified"})


def _script(ctx):
    source = ctx.input("script")
    text = source.read_text(encoding="utf-8")
    if not text.strip():
        raise AwaitingInput("Supply the exact spoken script; an empty script cannot be approved")
    claims = read_json(ctx.artifact("research", "claims"))
    path = _copy(ctx, source, "script.txt")
    artifacts = {"script": path}
    performance = ctx.input("performance", False)
    if performance:
        artifacts["performance"] = _copy(ctx, performance, "performance.md")
    return StageResult(artifacts, metadata={"word_count": len(text.split()), "preserved_exact_bytes": True,
                       "unverified_claims": claims.get("unverified_claims", []),
                       "scope": "Exact spoken script approval; performance notes are separate and are not spoken automatically."})


def _voice(ctx):
    from plan_timing import measure_audio
    source = ctx.input("voice")
    kind = ctx.options.get("kind", "supplied_recording")
    if kind not in {"user_recording", "supplied_recording", "local_synthetic"}:
        raise ValueError("Voice kind must identify user_recording, supplied_recording or local_synthetic")
    voice = _copy(ctx, source, "narration" + source.suffix.lower())
    measured = measure_audio(voice)
    artifacts = {"voice": voice, "measurement": ctx.write_json("voice-measurement.json", measured)}
    if kind == "local_synthetic":
        notice = ctx.input("voice_notice")
        artifacts["voice_notice"] = _copy(ctx, notice, "voice-notice.txt")
    return StageResult(artifacts, metadata={"kind": kind, "duration_seconds": measured["duration_seconds"],
                       "listening_review": "not_performed", "scope": "Measured unpadded supplied voice bytes; no speech generation or claim of perceptual alignment."})


def _timing(ctx):
    from align_words import align_audio, validate_alignment
    from plan_timing import build_aligned_plan, measure_audio
    brief = read_json(ctx.artifact("brief", "brief"))
    voice, script = ctx.artifact("voice", "voice"), ctx.artifact("script", "script")
    supplied = ctx.input("alignment", False)
    if supplied:
        alignment = read_json(supplied)
        validate_alignment(alignment, audio_path=voice, script_path=script, base_dir=supplied.parent)
        path = _inside(ctx, supplied)
    else:
        path = ctx.output("alignment.json")
        alignment = align_audio(voice, script, output_path=path, fps=str(brief["fps"]), engine="approximate")
    plan = build_aligned_plan(measure_audio(voice), path, script_path=script,
                              fps_value=str(brief["fps"]), bpm_value=brief["bpm"])
    return StageResult({"alignment": path, "timing": ctx.write_json("timing.json", plan)},
                       metadata={"chosen_shots": plan["equation"]["chosen_shots"], "frame_count": plan["timing"]["frame_count"],
                                 "timing_basis": alignment["timing_basis"], "scope": "Unchanged measured-duration/BPM equation. Approximate timing does not hear words or establish stressed-word cuts."})


def _assets(ctx):
    from asset_manifest import load_manifest, require_asset
    source = ctx.input("asset_plan")
    data = read_json(source)
    if not isinstance(data, dict) or data.get("schema") != "documentary-asset-plan/1" or not isinstance(data.get("shots"), list) or not data["shots"]:
        raise ValueError("Asset plan needs documentary-asset-plan/1 and a nonempty shots array")
    timing = read_json(ctx.artifact("timing", "timing"))
    if len(data["shots"]) != timing["equation"]["chosen_shots"]:
        raise ValueError("Asset plan must cover every formula-counted shot")
    manifest = ctx.input("asset_manifest", False)
    loaded = load_manifest(manifest) if manifest else None
    if loaded:
        for identifier in loaded["assets"]:
            item, path = require_asset(loaded, identifier)
            ctx.track(path)
            if item["rights"].get("evidence_path"):
                ctx.track(loaded["root"] / item["rights"]["evidence_path"])
    lines, ids, missing = ["# Asset request and procedural plan", "", "Supply only files you have rights to use. Search suggestions are leads, not fetched assets or verified licences.", ""], set(), []
    for shot in data["shots"]:
        identifier = _text(shot.get("shot_id"), "Shot ID")
        if identifier in ids:
            raise ValueError("Asset-plan shot IDs must be unique")
        ids.add(identifier)
        procedural, requested = shot.get("procedural", []), shot.get("user_assets", [])
        if not isinstance(procedural, list) or not isinstance(requested, list) or not (procedural or requested):
            raise ValueError("Each shot needs actual procedural plans or user-asset requests")
        lines.extend([f"## {identifier}", ""])
        for description in procedural:
            lines.append("- Procedural: " + _text(description, "Procedural asset description"))
        for asset in requested:
            description = _text(asset.get("description"), "Requested asset description")
            terms = _text(asset.get("search_terms"), "Licensed/public-domain search terms")
            if not loaded or asset.get("asset_id") not in loaded["assets"]:
                missing.append(f"{identifier}: {description}; search lead: {terms}")
                lines.append(f"- Needed: {description}. Search licensed/public-domain sources for: {terms}. Supply the file and licence evidence before production.")
            else:
                lines.append(f"- Supplied: {description}. Search lead: {terms}. Manifest ID: {asset['asset_id']}.")
        lines.append("")
    request = ctx.output("assets/REQUEST.md")
    request.write_text("\n".join(lines), encoding="utf-8")
    artifacts = {"request": request, "asset_plan": ctx.write_json("assets/asset-plan.json", data)}
    if manifest:
        artifacts["asset_manifest"] = _inside(ctx, manifest)
    return StageResult(artifacts, complete=not missing,
                       progress={"awaiting_input": "Supply the assets and rights evidence listed in assets/REQUEST.md, then add inputs.asset_manifest to this stage."} if missing else {},
                       metadata={"shots": len(ids), "missing_assets": missing, "scope": "Permission declarations and local evidence are verified; legal ownership and visual quality are not certified."})


def _scene(ctx):
    from compositor.renderer import Renderer, scene_assets
    path = ctx.artifact("ledger", "scene")
    scene = read_json(path)
    for asset in scene_assets(scene, path.parent):
        ctx.track(asset)
    renderer = Renderer(scene, path.parent)
    profile = ctx.artifact("brand_look", "look_profile")
    if renderer.profile is None or renderer.profile["_runtime"]["sha256"] != file_hash(profile):
        raise ValueError("Scene must use the exact approved brand-look profile")
    return path, scene, renderer


def _ledger(ctx):
    from compositor.renderer import Renderer, scene_assets
    from validate_shot_design import validate
    scene_path, ledger_path = _inside(ctx, ctx.input("scene")), _inside(ctx, ctx.input("ledger"))
    scene, ledger = read_json(scene_path), read_json(ledger_path)
    for asset in scene_assets(scene, scene_path.parent):
        ctx.track(asset)
    renderer = Renderer(scene, scene_path.parent)
    profile = ctx.artifact("brand_look", "look_profile")
    if renderer.profile is None or renderer.profile["_runtime"]["sha256"] != file_hash(profile):
        raise ValueError("Authored scene must reference the current look_profile.json")
    timing = read_json(ctx.artifact("timing", "timing"))
    brief = read_json(ctx.artifact("brief", "brief"))
    minimum = {"16:9": (1920, 1080), "9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080)}[brief["aspect"]]
    if scene["width"] < minimum[0] or scene["height"] < minimum[1] or Fraction(scene["width"], scene["height"]) != Fraction(*minimum):
        raise ValueError("Production scene must meet the native Documentary Grade dimensions and brief aspect")
    if renderer.fps != Fraction(str(brief["fps"])):
        raise ValueError("Scene frame rate differs from the approved brief")
    count, frames = timing["equation"]["chosen_shots"], timing["timing"]["frame_count"]
    if len(scene["shots"]) != count or scene["total_frames"] != frames:
        raise ValueError("Scene shot count and frame budget must match measured narration timing")
    report = validate(ledger, stage="plan", base_dir=ledger_path.parent, expected_shots=count)
    if report["status"] != "valid":
        raise ValueError("Shot-design ledger failed: " + "; ".join(report["errors"]))
    if ledger["total_frames"] != frames or Fraction(str(ledger["fps"])) != renderer.fps:
        raise ValueError("Scene and ledger clocks differ")
    return StageResult({"scene": scene_path, "ledger": ledger_path, "validation": ctx.write_json("ledger-validation.json", report)},
                       metadata={"scope": "Declared design, exact count and source integrity; actual visual uniqueness and continuity still require final review."})


def _styleframes(ctx):
    path, scene, renderer = _scene(ctx)
    frames = ctx.options.get("frames", [0, scene["total_frames"] // 2, scene["total_frames"] - 1])
    if not isinstance(frames, list) or not 3 <= len(set(frames)) <= 64 or any(type(frame) is not int or not 0 <= frame < scene["total_frames"] for frame in frames):
        raise ValueError("Styleframes require 3 to 64 distinct valid global frame numbers")
    artifacts, rows = {}, []
    for frame in sorted(set(frames)):
        output = ctx.output(f"styleframes/frame_{frame:08d}.png")
        renderer.render(frame).save(output, format="PNG")
        artifacts[f"frame_{frame:08d}"] = output
        rows.append({"frame": frame, "path": str(output.relative_to(ctx.workdir)), "sha256": file_hash(output), "size": list(renderer.size)})
    artifacts["manifest"] = ctx.write_json("styleframes.json", {"schema": "documentary-styleframes/1", "scene_sha256": file_hash(path),
                  "frames": rows, "selection": "authored" if "frames" in ctx.options else "opening_midpoint_final; choose the hardest comparison before approval",
                  "visual_review": "not_performed"})
    return StageResult(artifacts, metadata={"native_size": list(renderer.size), "visual_review": "not_performed"})


def _render_options(ctx):
    seconds = _positive(ctx.options.get("time_limit_seconds", 45), "Render pass budget", upper=60)
    chunk = ctx.options.get("chunk_frames", 12)
    if type(chunk) is not int or not 1 <= chunk <= 1440:
        raise ValueError("chunk_frames must be an integer from 1 to 1440")
    workers = ctx.options.get("workers", 1)
    if type(workers) is not int or not 1 <= workers <= 8:
        raise ValueError("workers must be an integer from 1 to 8")
    return {"time_limit_seconds": seconds, "chunk_frames": chunk, "workers": workers}


def _sequence(ctx):
    from compositor.cli import render_project, verify_video
    from media_tools import resolve_tool, tool_command
    path, scene, renderer = _scene(ctx)
    start = ctx.options.get("start_frame", 0)
    seconds = ctx.options.get("duration_seconds", 12)
    if type(start) is not int or not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or not 10 <= seconds <= 15:
        raise ValueError("Representative sequence requires an integer start and 10–15 seconds")
    end = start + math.ceil(Fraction(str(seconds)) * renderer.fps)
    if not 0 <= start < end <= scene["total_frames"]:
        raise ValueError("Representative sequence must fit entirely within the master timeline")
    directory = ctx.output("sequence-frames")
    report = render_project(path, directory, start=start, end=end,
                            resume=(directory / "checkpoint.json").exists(), **_render_options(ctx))
    artifacts = {"checkpoint": directory / "checkpoint.json", **ctx.collect(directory / "frames", "frame")}
    ready = all(str(frame) in report["frames"] for frame in range(start, end))
    if not ready:
        return StageResult(artifacts, complete=False, progress={"start": start, "end": end, "completed_frames": len(report["frames"])})
    video = ctx.output("sequence.mp4")
    binary = resolve_tool("ffmpeg", required=True)
    args = ["-hide_banner", "-nostdin", "-protocol_whitelist", "file,pipe", "-framerate", str(renderer.fps), "-start_number", str(start),
            "-i", str(directory / "frames/frame_%08d.png"), "-frames:v", str(end - start), "-an", "-filter_threads", "1",
            "-vf", "scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p,setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
            "-c:v", "libx264", "-profile:v", "high", "-crf", "16", "-threads", "1", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-color_range", "tv", "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709", "-movflags", "+faststart", str(video)]
    result = subprocess.run(tool_command(binary, args), stdin=subprocess.DEVNULL, capture_output=True, text=True, shell=False, timeout=300)
    log = ctx.output("sequence-encode.log")
    log.write_text(result.stderr, encoding="utf-8")
    if result.returncode:
        raise ValueError("Local representative-sequence encoding failed; inspect sequence-encode.log")
    decode = verify_video(video, binary, end - start, renderer.fps, renderer.size, ctx.output("sequence-decode.log"))
    artifacts.update(sequence=video, verification=ctx.write_json("sequence-verification.json", decode), encode_log=log)
    return StageResult(artifacts, metadata={"global_range": [start, end], "visual_review": "not_performed", "audio": "picture-only representative sequence; final sound follows its stage"})


def _render(ctx):
    from compositor.cli import render_project
    path, scene, renderer = _scene(ctx)
    directory = ctx.output("picture")
    resume = (directory / "checkpoint.json").exists()
    bounds = {}
    if "frames_per_pass" in ctx.options:
        count = ctx.options["frames_per_pass"]
        if type(count) is not int or not 1 <= count <= 10000:
            raise ValueError("frames_per_pass must be an integer from 1 to 10000")
        saved = read_json(directory / "checkpoint.json").get("frames", {}) if resume else {}
        start = next((frame for frame in range(scene["total_frames"]) if str(frame) not in saved), 0)
        bounds = {"start": start, "end": min(start + count, scene["total_frames"])}
    report = render_project(path, directory, resume=resume, **bounds, **_render_options(ctx))
    artifacts = {"checkpoint": directory / "checkpoint.json", "render_manifest": directory / "render_manifest.json",
                 "finishing": directory / "finishing.json", **ctx.collect(directory / "frames", "frame")}
    return StageResult(artifacts, complete=report["status"] == "complete",
                       progress={"completed_frames": report["completed_frame_count"], "total_frames": scene["total_frames"], "stop_reason": report["stop_reason"]},
                       metadata={"native_size": list(renderer.size), "scope": "Finished native picture frames only; sound and final delivery encoding have separate checkpoints."})


def _sound(ctx):
    from mix_audio import mix_audio
    profile = ctx.artifact("brand_look", "look_profile")
    voice = ctx.artifact("voice", "voice")
    music, sfx, ambience = ctx.input("music"), ctx.input("sfx"), ctx.input("ambience")
    sub = ctx.input("sub", False)
    render = read_json(ctx.artifact("render", "checkpoint"))
    samples = math.ceil(Fraction(render["total_frames"]) / Fraction(render["fps"]) * 48000)
    directory = ctx.output("mix")
    report = mix_audio(voice, music, sfx, ambience, directory, samples=samples, sub=sub,
                       voice_prepared=ctx.options.get("voice_prepared", False), look_profile=profile)
    artifacts = {"master": directory / report["outputs"]["master"], "mix_report": directory / report["outputs"]["report"],
                 **{name: directory / report["stems"][name]["path"] for name in ("voice", "music", "sfx", "ambience")},
                 **ctx.collect(directory, "mix_evidence")}
    return StageResult(artifacts, metadata={"sample_count": samples, "mastering": report["mastering"],
                       "listening_review": "not_performed", "scope": "Profile-driven mix gains; material and score composition must be supplied from the same profile and documented separately."})


def _finish(ctx):
    from compositor.cli import encode
    from media_tools import resolve_tool, tool_command
    from mix_audio import parse_ebur128
    _, _, renderer = _scene(ctx)
    checkpoint = ctx.artifact("render", "checkpoint")
    audio = ctx.artifact("sound", "master")
    film = ctx.output("film.mp4")
    report = encode(checkpoint.parent, renderer, audio=audio, destination=film)
    binary = resolve_tool("ffmpeg", required=True)
    args = ["-hide_banner", "-nostdin", "-protocol_whitelist", "file,pipe", "-i", str(film), "-map", "0:a:0", "-vn", "-sn", "-dn",
            "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"]
    measured = subprocess.run(tool_command(binary, args), stdin=subprocess.DEVNULL, capture_output=True, text=True, shell=False, timeout=300)
    log = ctx.output("final-loudness.log")
    log.write_text(measured.stderr, encoding="utf-8")
    if measured.returncode:
        raise ValueError("Could not measure the final encoded audio")
    loudness = parse_ebur128(measured.stderr)
    loudness["passed"] = abs(loudness["integrated_lufs"] + 14) <= 1 and loudness["true_peak_upper_bound_dbtp"] <= -1
    loudness["movie_sha256"] = file_hash(film)
    if not loudness["passed"]:
        raise ValueError("Final encoded mix misses -14 LUFS +/-1 or the -1 dBTP ceiling; revise sound before delivery")
    record = {**report, "picture_checkpoint_sha256": file_hash(checkpoint), "delivery_audio_sha256": file_hash(audio),
              "scope": "The finished movie binds verified picture and newly added audio; the earlier picture fingerprint does not describe the soundtrack."}
    return StageResult({"film": film, "encode_report": ctx.write_json("encode.json", record),
                        "loudness": ctx.write_json("loudness.json", loudness), "loudness_log": log}, metadata={"technical_encode": "verified", "listening_review": "not_performed"})


def _rubric(ctx, movie):
    source = ctx.input("rubric", False)
    digest = file_hash(movie)
    if source is None:
        return {"schema": "documentary-self-score/1", "movie_sha256": digest, "status": "unverified",
                "categories": [{"category": category, "score": None, "review_status": "unverified", "movie_sha256": digest,
                                "evidence": [], "observation": "No human inspection recorded by this pipeline.",
                                "limitation": "Inspection is required before assigning a score.", "corrective_action": "Review the actual finished movie and bound evidence."}
                               for category in RUBRIC], "notice": NOTICE}
    value = read_json(source)
    if not isinstance(value, dict) or value.get("schema") != "documentary-self-score/1" or value.get("movie_sha256") != digest:
        raise ValueError("Self-score must identify this exact finished movie")
    rows = value.get("categories")
    if not isinstance(rows, list) or len(rows) != len(RUBRIC) or {row.get("category") for row in rows if isinstance(row, dict)} != set(RUBRIC):
        raise ValueError("Self-score must cover all nine Documentary Grade categories exactly once")
    for row in rows:
        score = row.get("score")
        if row.get("movie_sha256") != digest or score is not None and (type(score) is not int or not 0 <= score <= 5):
            raise ValueError("Each rubric score needs the exact movie hash and an integer 0–5 or null")
        if score is None:
            if row.get("review_status") != "unverified":
                raise ValueError("Unscored rubric categories must remain unverified")
            continue
        if row.get("review_status") != "reviewed" or not isinstance(row.get("evidence"), list) or not row["evidence"]:
            raise ValueError("A numeric self-score needs an actual recorded review and local evidence")
        _text(row.get("observation"), "Literal review observation")
        if row["category"] in {"Sound design", "Voice"} and row.get("inspection_scope") not in {"listening", "playback_with_audio"}:
            raise ValueError("Voice and sound scores require recorded listening; silent-frame inspection is insufficient")
        if score < 4:
            _text(row.get("limitation"), "Below-target limitation")
            _text(row.get("corrective_action"), "Below-target corrective action")
        for evidence in row["evidence"]:
            path = ctx.track(_path(source.parent, evidence.get("path"), confined=False, existing=True))
            if file_hash(path) != evidence.get("sha256"):
                raise ValueError("Rubric evidence changed from its recorded SHA-256")
    return value


def _review(ctx):
    from quality_triage import quality_triage
    film, ledger = ctx.artifact("finish", "film"), ctx.artifact("ledger", "ledger")
    output = ctx.output("review.json")
    report = quality_triage(film, ledger, output, annotations=ctx.input("annotations", False),
                            timeout=ctx.options.get("timeout", 600), review_evidence=True,
                            scene=ctx.artifact("ledger", "scene"),
                            render_manifest=ctx.artifact("render", "checkpoint"),
                            encode_report=ctx.artifact("finish", "encode_report"))
    rubric = _rubric(ctx, film)
    unresolved = [row["category"] for row in rubric["categories"] if row.get("score") is None or row["score"] < 4]
    artifacts = {"triage": output, "rubric": ctx.write_json("self-score.json", rubric),
                 **ctx.collect(output.with_suffix(".triage"), "triage_evidence"),
                 **ctx.collect(output.with_suffix(".review"), "review_evidence")}
    return StageResult(artifacts, metadata={"unresolved_rubric_categories": unresolved, "warning_count": len(report.get("warnings", [])),
                       "artistic_acceptance": "not_automatically_assigned", "scope": "Executed technical triage and extracted actual evidence. Recorded human review, uniqueness, continuity, factuality and listening remain separate decisions."})


def _deliver(ctx):
    from PIL import Image
    thumbnail, flyer = ctx.input("thumbnail"), ctx.input("flyer")
    for path, size, label in ((thumbnail, (1280, 720), "thumbnail"), (flyer, (1080, 1350), "4:5 flyer")):
        with Image.open(path) as image:
            if image.size != size:
                raise ValueError(f"Delivery {label} must be {size[0]}x{size[1]}")
            image.verify()
    profile = ctx.artifact("brand_look", "look_profile")
    packaging = read_json(ctx.input("packaging_report"))
    if packaging.get("profile_sha256") != file_hash(profile) or packaging.get("thumbnail_sha256") != file_hash(thumbnail) or packaging.get("flyer_sha256") != file_hash(flyer):
        raise ValueError("Packaging evidence must bind the actual thumbnail, flyer and current look profile")
    files = []
    for stage in STAGES[:-1]:
        for role, item in ctx._pipeline.state["stages"][stage]["artifacts"].items():
            files.append({"stage": stage, "role": role, **item})
    thumb = _copy(ctx, thumbnail, "thumbnail.png")
    poster = _copy(ctx, flyer, "flyer-4x5.png")
    manifest = {"schema": "documentary-delivery/1", "files": files,
                "packaging": {"thumbnail": _file_record(ctx.project_root, thumb), "flyer": _file_record(ctx.project_root, poster)},
                "approval_records": {stage: ctx._pipeline.state["stages"][stage].get("approval") for stage in GATES},
                "review": ctx._pipeline.state["stages"]["review"]["metadata"], "notice": NOTICE,
                "scope": "Inventory of actual master, stems, editable project/source files, research and provenance. This manifest does not grant rights or assign an artistic pass."}
    return StageResult({"manifest": ctx.write_json("delivery-manifest.json", manifest), "thumbnail": thumb, "flyer": poster},
                       metadata={"artistic_acceptance": "see_bound_review_and_unresolved_limitations"})


BUILTIN_HANDLERS = {"brief": _brief, "brand_look": _brand_look, "research": _research,
                    "script": _script, "voice": _voice, "timing": _timing, "assets": _assets,
                    "ledger": _ledger, "styleframes": _styleframes, "sequence": _sequence,
                    "render": _render, "sound": _sound, "finish": _finish, "review": _review,
                    "deliver": _deliver}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Local project directory containing project_state.json")
    parser.add_argument("--config", help="Local documentary-pipeline/1 JSON; defaults to project/pipeline.json")
    parser.add_argument("--execution-authorization", help="Local explicit fictional-demo execution authorization JSON; never visual approval")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Run or resume registered local stages")
    run.add_argument("--until", choices=STAGES)
    run.add_argument("--max-stages", type=int)
    sub.add_parser("status", help="Reverify actual bytes and show the next gate or stage")
    approval = sub.add_parser("approve", help="Record an actual user's decision against the pending artifact digest")
    approval.add_argument("stage", choices=sorted(GATES))
    approval.add_argument("--digest", required=True)
    approval.add_argument("--actor", required=True)
    approval.add_argument("--note", required=True)
    args = parser.parse_args(argv)
    try:
        root = _path(Path.cwd().resolve(), args.project, confined=False)
        authorization = read_json(_path(root, args.execution_authorization, confined=False, existing=True)) if args.execution_authorization else None
        pipeline = Pipeline(root, args.config, execution_authorization=authorization)
        if args.command == "approve":
            state = pipeline.approve(args.stage, args.digest, args.actor, args.note)
        elif args.command == "status":
            state = pipeline.refresh()
            pipeline._save()
        else:
            state = pipeline.run(args.until, args.max_stages)
        print(json.dumps({"status": state["status"], "next_stage": state.get("next_stage"),
                          "gate": state.get("gate"), "message": state.get("message"),
                          "state_path": str(pipeline.state_path), "notice": NOTICE}, indent=2, allow_nan=False))
        return 0 if state["status"] in {"complete", "stopped", "ready"} else 3
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
