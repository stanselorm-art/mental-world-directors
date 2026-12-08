#!/usr/bin/env python3
"""Bind explicit manual frame observations to an existing completed demo.

This review helper is outside the production source tree. It never assigns pass
decisions or turns extracted frames into a record of viewing. Native images,
the full declared boundary windows, and full-shot requests must be explicitly
listed by the reviewer before this helper writes anything.

Notes schema (all decisions and observations are supplied manually):
  {"reviewer": "...", "movie_sha256": "...",
   "shot_reviews": [{"id": "S01", "decision": "pass|fail|unverified",
      "inspected_frame_ids": [3,7,12,23], "key_frame": 12,
      "observation": "...", "comparison_observation": "..."}],
   "boundary_reviews": [{"id": "B01", "decision": "pass|fail|unverified",
      "inspected_frame_ids": [23,24,25,26,27,28,29,30],
      "observation": "...", "copy_observation": "..."}]}

Each entry may additionally name its reviewer. All extraction-selected frames
must appear in the supplied observations. This restriction is intentionally
stronger than the unchanged validator's minimum evidence checks.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shlex
import sys


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def inside(root, raw):
    path = Path(raw)
    if path.is_absolute():
        raise ValueError(f"Expected a relative inventory path: {raw}")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"Inventory path escapes its root: {raw}")
    return resolved


def verify(path, sha):
    if not path.is_file() or digest(path) != sha:
        raise ValueError(f"Missing or changed evidence/source: {path}")
    return {"path": str(path), "sha256": sha}


def load_validator(frozen):
    sys.dont_write_bytecode = True
    path = frozen / "skills/direct-mental-world-motion/scripts/validate_shot_design.py"
    spec = importlib.util.spec_from_file_location("frozen_shot_design_validator", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")


def build(args):
    project = args.project.resolve()
    frozen = args.frozen_root.resolve()
    notes_path = args.notes.resolve()
    output = args.output.resolve()
    validation_output = args.validation_output.resolve()
    if output.exists() or validation_output.exists():
        raise ValueError("Preserve earlier reviews; choose new output paths")
    index_path = project / "review/evidence/index.json"
    ledger_path = project / "shot-ledger.json"
    movie = project / "film.mp4"
    index, ledger, state, notes, snapshot = map(read, (
        index_path, ledger_path, project / "project-state.json", notes_path, args.snapshot))
    validator = load_validator(frozen)
    movie_sha = digest(movie)
    if notes.get("movie_sha256") != movie_sha:
        raise ValueError("Manual observations do not name the actual completed movie hash")
    if not isinstance(notes.get("reviewer"), str) or not notes["reviewer"].strip():
        raise ValueError("Manual observations must identify the reviewer")
    if index["source"]["video_sha256"] != movie_sha or index["source"]["manifest_sha256"] != digest(ledger_path):
        raise ValueError("Extracted evidence belongs to another movie or plan")
    if index["source"]["plan_sha256"] != validator.plan_digest(ledger):
        raise ValueError("Extraction plan digest changed")
    extraction = index["extraction"]
    if not extraction.get("full_resolution") or extraction.get("geometry") != "Native decoded dimensions; no resize or crop":
        raise ValueError("This review needs actual native-resolution extracted evidence")
    if extraction.get("decoded_frames") != ledger["total_frames"]:
        raise ValueError("Evidence does not cover the complete encoded master")
    frames = {record["frame"]: record for record in index["frames"]}
    if len(frames) != len(index["frames"]):
        raise ValueError("Duplicate extracted frame IDs")
    for record in frames.values():
        if (record["width"], record["height"]) != (index["source"]["width"], index["source"]["height"]):
            raise ValueError("A selected frame does not have native dimensions")
        verify(inside(index_path.parent, record["file"]), record["sha256"])

    sources = []
    render_sources = state["sources"]
    matched_originals = set()
    for record in snapshot["sources"]:
        preserved = inside(frozen, record["path"])
        current = verify(preserved, record["sha256"])
        matches = [original for original in render_sources
                   if Path(original["path"]).as_posix().endswith("/" + record["path"])
                   and original["sha256"] == record["sha256"]]
        if len(matches) != 1:
            raise ValueError(f"Frozen source does not map uniquely to the actual render snapshot: {record['path']}")
        matched_originals.add(matches[0]["path"])
        current.update({"source_kind": "byte_identical_preserved_render_source",
                        "original_render_path": matches[0]["path"]})
        sources.append(current)
    if matched_originals != {record["path"] for record in render_sources}:
        raise ValueError("Frozen code/source copy does not cover all actual render sources")
    for record in state["prepared_artifacts"]:
        current = verify(inside(project, record["path"]), record["sha256"])
        current["source_kind"] = "verified_frozen_preparation_artifact"
        sources.append(current)
    for relative in ("master/finishing.json", "master/render_manifest.json"):
        path = inside(project, relative)
        current = verify(path, digest(path))
        current["source_kind"] = "completed_master_render_record"
        sources.append(current)

    observed_union = set()
    shot_index = {item["id"]: item for item in index["shots"]}
    boundary_index = {item["id"]: item for item in index["boundaries"]}

    def reviews(key, expected, boundary=False):
        supplied = notes.get(key)
        if not isinstance(supplied, list) or len(supplied) != len(expected):
            raise ValueError(f"Supply one explicit manual {key} entry per declared item")
        result, seen = [], set()
        for raw in supplied:
            identity = raw.get("id")
            if identity not in expected or identity in seen:
                raise ValueError(f"Unknown or repeated manual review ID: {identity}")
            seen.add(identity)
            if raw.get("decision") not in {"pass", "fail", "unverified"}:
                raise ValueError(f"{identity}: explicit pass/fail/unverified decision required")
            required_text = ("observation", "copy_observation" if boundary else "comparison_observation")
            if any(not isinstance(raw.get(key), str) or not raw[key].strip() for key in required_text):
                raise ValueError(f"{identity}: literal manual observations are required")
            selected = raw.get("inspected_frame_ids")
            if not isinstance(selected, list) or any(type(frame) is not int for frame in selected) or len(set(selected)) != len(selected):
                raise ValueError(f"{identity}: explicit distinct inspected integer frame IDs are required")
            selected = sorted(selected)
            if not selected or any(frame not in frames for frame in selected):
                raise ValueError(f"{identity}: inspected IDs must identify actual extracted native images")
            definition = expected[identity]
            if boundary:
                lo, hi = definition["extracted_inclusive_range"]
                if selected != list(range(lo, hi + 1)):
                    raise ValueError(f"{identity}: manually inspect and list the entire native boundary window")
            else:
                lo, hi = definition["start_frame"], definition["end_frame_exclusive"]
                if any(not lo <= frame < hi for frame in selected):
                    raise ValueError(f"{identity}: selected sample falls outside its shot")
                if definition.get("full_shot_requested") and not set(definition["full_shot_frames"]) <= set(selected):
                    raise ValueError(f"{identity}: the requested complete contact sequence must be inspected")
                key_frame = raw.get("key_frame", definition["key_frame"])
                if len(selected) < min(3, hi - lo) or key_frame not in selected:
                    raise ValueError(f"{identity}: need three distinct action-state samples and an actually inspected key frame")
            observed_union.update(selected)
            item = {"id": identity, "scope": "sampled_frames", "decision": raw["decision"],
                    "reviewer": raw.get("reviewer", notes["reviewer"]),
                    "observation": raw["observation"], required_text[1]: raw[required_text[1]],
                    "inspected_frame_ids": selected,
                    "samples": [{"path": str(inside(index_path.parent, frames[frame]["file"])),
                                 "sha256": frames[frame]["sha256"], "frame": frame,
                                 "render_sha256": movie_sha} for frame in selected]}
            if not boundary:
                item["key_frame"] = key_frame
            result.append(item)
        return result

    shot_reviews = reviews("shot_reviews", shot_index)
    boundary_reviews = reviews("boundary_reviews", boundary_index, boundary=True)
    if observed_union != set(frames):
        raise ValueError(f"Extraction-selected native images remain uninspected: {sorted(set(frames) - observed_union)}")
    ledger["evidence"] = {
        "reviewer": notes["reviewer"],
        "manual_review_notes": {"path": str(notes_path), "sha256": digest(notes_path)},
        "sources": sources,
        "render": {"path": str(movie), "sha256": movie_sha,
                   "plan_sha256": validator.plan_digest(ledger), "sources_sha256": validator.sources_digest(sources)},
        "extraction": {"method": extraction["method"], "command": shlex.join(extraction["ffmpeg_argv"]),
                       "render_sha256": movie_sha, "frame_basis": extraction["frame_basis"],
                       "index": {"path": str(index_path), "sha256": digest(index_path)}},
        "shot_reviews": shot_reviews, "boundary_reviews": boundary_reviews,
        "inspection_coverage": {"native_dimensions": [index["source"]["width"], index["source"]["height"]],
                                "selected_frames": len(frames), "explicitly_inspected_frames": len(observed_union),
                                "inspected_frame_ids": sorted(observed_union),
                                "method": "Reviewers explicitly opened native decoded-master PNGs through image inspection; contact sheets are separately labelled overviews.",
                                "continuous_playback": "unverified", "listening": "unverified"},
        "scope_limit": "Frame-scope observations and file/hash integrity only; no continuous playback, pacing/listening or overall Documentary Grade pass is inferred.",
    }
    validation = validator.validate(ledger, stage="final", base_dir=output.parent)
    validation["reviewed_manifest"] = str(output)
    validation["movie_sha256"] = movie_sha
    validation["source_inventory_count"] = len(sources)
    write_new(output, ledger)
    write_new(validation_output, validation)
    return validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("project", "frozen-root", "snapshot", "notes", "output", "validation-output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args()
    try:
        validation = build(args)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"Review binding failed: {exc}\n")
    print(json.dumps(validation, indent=2))
    return 0 if validation["status"] == "valid" else 1


if __name__ == "__main__":
    raise SystemExit(main())
