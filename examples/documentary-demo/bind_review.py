#!/usr/bin/env python3
"""Bind supplied native-frame observations to the unchanged final design gate.

This helper never authors a decision, observation or score. Reviewers supply
one explicit record per shot and boundary, with exactly the frame IDs actually
opened. Every extracted native frame and every complete boundary window must
be covered. Failed or unverified findings stay unresolved in the final gate.

Notes use documentary-native-review/1 and contain reviewer, movie_sha256,
shot_reviews and boundary_reviews. Each review has id, decision, observation,
inspected_frame_ids and comparison_observation (shot) or copy_observation
(boundary). A shot additionally supplies its actually inspected key_frame.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shlex
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
import validate_shot_design as validator


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    path = Path(path)
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Review JSON exceeds 64 MiB")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate review field: " + key)
            result[key] = value
        return result
    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    json.dumps(value, allow_nan=False)
    return value


def local(root, raw):
    if not isinstance(raw, str) or not raw or Path(raw).is_absolute() or ".." in Path(raw).parts:
        raise ValueError("Indexed evidence must use a confined relative path")
    path = root / raw
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("Evidence cannot follow symlinks")
    path = path.resolve()
    if not path.is_relative_to(root):
        raise ValueError("Indexed evidence escapes its root")
    return path


def verify(path, sha):
    path = Path(path)
    if not path.is_file() or digest(path) != sha:
        raise ValueError("Missing or changed review/source file: " + str(path))
    return {"path": str(path), "sha256": sha}


def bind_observations(notes, index, index_root, movie_sha):
    """Resolve only explicit observations; require complete selected coverage."""
    if (not isinstance(notes, dict) or notes.get("schema") != "documentary-native-review/1"
            or notes.get("movie_sha256") != movie_sha
            or not isinstance(notes.get("reviewer"), str) or not notes["reviewer"].strip()):
        raise ValueError("Notes need their schema, actual movie hash and an identified reviewer")
    if not isinstance(index, dict):
        raise ValueError("Extraction index must be an object")
    extraction = index.get("extraction", {})
    if (index.get("schema") != "mental-world-review-extraction/1"
            or index.get("status") != "extracted_only"
            or not extraction.get("full_resolution")
            or extraction.get("geometry") != "Native decoded dimensions; no resize or crop"
            or index["source"]["video_sha256"] != movie_sha):
        raise ValueError("Use the actual final-movie native extraction index")
    frames = {row["frame"]: row for row in index["frames"]}
    if len(frames) != len(index["frames"]):
        raise ValueError("Repeated frame in extraction index")
    dimensions = (index["source"]["width"], index["source"]["height"])
    for row in frames.values():
        path = local(index_root, row["file"])
        verify(path, row["sha256"])
        with Image.open(path) as image:
            if image.format != "PNG" or image.mode != "RGB" or image.size != dimensions:
                raise ValueError("Every reviewed frame must be a native RGB PNG")
    observed, results = set(), {}
    for category, definitions, boundary in (("shot_reviews", index["shots"], False),
                                            ("boundary_reviews", index["boundaries"], True)):
        expected = {item["id"]: item for item in definitions}
        rows = notes.get(category)
        if not isinstance(rows, list) or len(rows) != len(expected):
            raise ValueError("Supply exactly one explicit " + category + " record per item")
        records, seen = [], set()
        for raw in rows:
            if not isinstance(raw, dict):
                raise ValueError("Each explicit review must be an object")
            identity = raw.get("id")
            if identity not in expected or identity in seen:
                raise ValueError("Unknown or repeated review ID: " + str(identity))
            seen.add(identity)
            if raw.get("decision") not in {"pass", "fail", "unverified"}:
                raise ValueError(identity + ": supply an explicit pass/fail/unverified decision")
            finding = "copy_observation" if boundary else "comparison_observation"
            for field in ("observation", finding):
                if not isinstance(raw.get(field), str) or not raw[field].strip():
                    raise ValueError(identity + ": a literal observation is required")
            selected = raw.get("inspected_frame_ids")
            if (not isinstance(selected, list) or not selected
                    or any(type(frame) is not int for frame in selected)
                    or len(set(selected)) != len(selected) or any(frame not in frames for frame in selected)):
                raise ValueError(identity + ": list distinct actually inspected frame IDs")
            selected = sorted(selected)
            definition = expected[identity]
            if boundary:
                lo, hi = definition["extracted_inclusive_range"]
                if selected != list(range(lo, hi + 1)):
                    raise ValueError(identity + ": the complete native boundary window must be inspected")
            else:
                lo, hi = definition["start_frame"], definition["end_frame_exclusive"]
                if (any(not lo <= frame < hi for frame in selected)
                        or len(selected) < min(3, hi - lo)
                        or type(raw.get("key_frame")) is not int or raw["key_frame"] not in selected):
                    raise ValueError(identity + ": inspect three distinct shot states and the selected key frame")
                requested = {item["frame"] for item in definition["states"]}
                requested.update(definition.get("full_shot_frames", []))
                if not requested <= set(selected):
                    raise ValueError(identity + ": selected shot-state images remain uninspected")
            observed.update(selected)
            record = {"id": identity, "scope": "sampled_frames", "decision": raw["decision"],
                      "reviewer": raw.get("reviewer", notes["reviewer"]),
                      "observation": raw["observation"], finding: raw[finding],
                      "inspected_frame_ids": selected,
                      "samples": [{**verify(local(index_root, frames[frame]["file"]), frames[frame]["sha256"]),
                                   "frame": frame, "render_sha256": movie_sha} for frame in selected]}
            if not boundary:
                record["key_frame"] = raw["key_frame"]
            records.append(record)
        results[category] = records
    if observed != set(frames):
        raise ValueError("Extraction-selected images remain uninspected: " + str(sorted(set(frames) - observed)))
    results["inspection_coverage"] = {"native_dimensions": list(dimensions),
        "selected_frames": len(frames), "explicitly_inspected_frames": len(observed),
        "inspected_frame_ids": sorted(observed), "continuous_playback": "unverified", "listening": "unverified",
        "method": "Explicit reviewer notes name the native decoded PNGs opened; image extraction alone creates no review."}
    return results


def build_review(project, notes_path, output):
    """Consume an export_demo.VerifiedProject without mutating pipeline state."""
    project.assert_unchanged()
    notes_path, output = Path(notes_path).resolve(), Path(output).absolute()
    if output.exists() or any(p.is_symlink() for p in (output, *output.parents)):
        raise ValueError("Preserve previous evidence; choose a new nonsymlink output directory")
    if output.resolve().is_relative_to(project.root):
        raise ValueError("Post-render review belongs outside the checkpointed project")
    movie = project.artifact("finish", "film")
    ledger_path = project.artifact("ledger", "ledger")
    index_path = project.artifact("review", "triage").with_suffix(".review") / "index.json"
    index_record = project.files.get(index_path.relative_to(project.root).as_posix())
    if index_record is None:
        raise ValueError("Review index is not a verified pipeline artifact")
    verify(index_path, index_record["sha256"])
    notes_sha, movie_sha = digest(notes_path), digest(movie)
    notes, index, ledger = read(notes_path), read(index_path), read(ledger_path)
    if (index["source"]["manifest_sha256"] != digest(ledger_path)
            or index["source"]["plan_sha256"] != validator.plan_digest(ledger)
            or index["extraction"]["decoded_frames"] != ledger["total_frames"]):
        raise ValueError("Extraction does not bind the actual completed plan")
    reviews = bind_observations(notes, index, index_path.parent, movie_sha)
    sources = {row["path"]: verify(row["path"], row["sha256"]) for row in project.sources}
    for stage in ("brand_look", "research", "script", "voice", "timing", "assets", "ledger"):
        for row in project.state["stages"][stage]["artifacts"].values():
            path = project.root / row["path"]
            sources[str(path)] = verify(path, row["sha256"])
    sources = [sources[key] for key in sorted(sources)]
    result = deepcopy(ledger)
    result["evidence"] = {"reviewer": notes["reviewer"],
        "manual_review_notes": verify(notes_path, notes_sha), "sources": sources,
        "render": {"path": str(movie), "sha256": movie_sha,
                   "plan_sha256": validator.plan_digest(ledger), "sources_sha256": validator.sources_digest(sources)},
        "extraction": {"method": index["extraction"]["method"],
                       "command": shlex.join(index["extraction"]["ffmpeg_argv"]),
                       "render_sha256": movie_sha, "frame_basis": index["extraction"]["frame_basis"],
                       "index": verify(index_path, index_record["sha256"])},
        **reviews,
        "scope_limit": "Sampled native-frame observations and exact-file integrity; no continuous-playback, listening or automatic overall craft acceptance."}
    validation = validator.validate(result, stage="final", expected_shots=len(ledger["shots"]), base_dir=output)
    validation.update(movie_sha256=movie_sha, source_inventory_count=len(sources),
                      scope="Supplied literal observations, complete selected native-frame coverage and unchanged final gate")
    project.assert_unchanged()
    verify(notes_path, notes_sha)
    output.mkdir(parents=True)
    for name, value in (("reviewed-shot-ledger.json", result), ("final-design-validation.json", validation)):
        with (output / name).open("x", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
    return validation


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project", "notes", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    from export_demo import read_project
    try:
        result = build_review(read_project(args.project, require="review"), args.notes, args.out)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, "Review binding failed: " + str(error) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "valid" else 1


if __name__ == "__main__":
    raise SystemExit(main())
