#!/usr/bin/env python3
"""Bind a manually authored collage second opinion to every supplied image.

The three-gate review contract is adapted, in original English, from Paul
Dantas's MIT-licensed agents/collage-qa-reviewer.md at
c2c32f4f26680fad736008cfea066403c24473c7. See SOURCE_NOTES.md and the retained
upstream MIT notice. The inventory, parser and integrity algorithms below are
new repository code; upstream does not implement them.

Reading image bytes is an integrity check, not proof that anyone saw them.
Only a reviewer may author an opened acknowledgment after actually viewing
the exact image. This program never creates acknowledgments, observations,
findings, scores or a verdict from pixels. Its PASS concerns the supplied
second-opinion report, never the independent final native gate or rubric.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from extract_review_evidence import FRAME_BASIS, load_plan, request_frames, validate_decode
from validate_shot_design import plan_digest

EVIDENCE_SCHEMA = "documentary-collage-evidence/1"
INVENTORY_SCHEMA = "documentary-collage-review-inventory/1"
NOTES_SCHEMA = "documentary-collage-review-notes/1"
VALIDATION_SCHEMA = "documentary-collage-review-validation/1"
MAX_JSON_BYTES = 64 * 1024 * 1024
SHOWPIECES = {"torn_paper_rip", "portal_flythrough", "silhouette_lens_wipe", "z_rotation_sweep"}
SEVERITIES = {"CRITICAL", "MINOR", "MICRO-POLISH"}
LIMIT = ("Source/image integrity and explicit reviewer declarations only. The program cannot prove visual "
         "perception, aesthetic quality, continuous playback or listening. Reduced sheets do not establish "
         "native image review. This second opinion does not replace the native design gate or nine-category rubric.")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _json_pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Repeated JSON field: " + key)
        value[key] = item
    return value


def _json_text(text):
    value = json.loads(text, object_pairs_hook=_json_pairs,
                       parse_constant=lambda token: (_ for _ in ()).throw(ValueError("Nonfinite JSON: " + token)))
    json.dumps(value, allow_nan=False)
    return value


def read_json(path):
    path = _regular(path)
    if path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError("JSON exceeds the 64 MiB memory bound")
    return _json_text(path.read_text(encoding="utf-8"))


def _object(value, required, optional=(), label="object"):
    if not isinstance(value, dict) or set(value) - set(required) - set(optional) or set(required) - set(value):
        raise ValueError(label + ": require fields " + ", ".join(sorted(required)) + "; reject unknown fields")
    return value


def _string(value, label):
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ValueError(label + ": require a nonblank string")
    return value


def _line(value, label):
    _string(value, label)
    if len(value.splitlines()) != 1:
        raise ValueError(label + ": require one line")
    return value


def _hash(value, label):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(label + ": require lowercase SHA-256")
    return value


def _integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(label + ": require an integer >= " + str(minimum))
    return value


def _array(value, label, *, nonempty=False):
    if not isinstance(value, list) or (nonempty and not value):
        raise ValueError(label + ": require " + ("a nonempty" if nonempty else "an") + " array")
    return value


def _ids(value, label, *, nonempty=False):
    result = [_string(item, label) for item in _array(value, label, nonempty=nonempty)]
    if len(set(result)) != len(result):
        raise ValueError(label + ": repeated identity")
    return result


def _frames(value, label):
    result = [_integer(item, label) for item in _array(value, label)]
    if result != sorted(set(result)):
        raise ValueError(label + ": require distinct ascending frame numbers")
    return result


def _time(value, label):
    try:
        parsed = datetime.fromisoformat(_string(value, label).replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("timezone is missing")
        return parsed
    except (ValueError, TypeError) as exc:
        raise ValueError(label + ": require an actual ISO-8601 time with timezone") from exc


def _rate(value, label):
    if not isinstance(value, str):
        raise ValueError(label + ": require a rational string")
    try:
        rate = Fraction(value)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(label + ": invalid rational rate") from exc
    if rate <= 0:
        raise ValueError(label + ": rate must be positive")
    return rate


def _regular(path):
    path = Path(path).expanduser().absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Evidence must not follow symlinks: " + str(path))
    if not path.is_file():
        raise ValueError("Missing regular evidence file: " + str(path))
    return path.resolve()


def _local(root, raw):
    _string(raw, "image file")
    value = Path(raw)
    if value.is_absolute() or ".." in value.parts or "\\" in raw or ":" in raw:
        raise ValueError("Image files must use confined relative paths")
    path = _regular(root / value)
    if not path.is_relative_to(root):
        raise ValueError("Image path escapes its evidence directory")
    return path


def _source(root, raw):
    _string(raw, "source path")
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", raw) or "\\" in raw:
        raise ValueError("Source must be an explicit local path")
    return _regular(root / Path(raw))


def _verify(path, expected, checked):
    path = _regular(path)
    expected = _hash(expected, "artifact sha256")
    if path in checked and checked[path] != expected:
        raise ValueError("Conflicting hashes for an evidence file")
    if path not in checked and digest(path) != expected:
        raise ValueError("Missing or changed evidence: " + str(path))
    checked[path] = expected
    return path


def _write_new(path, value):
    path = Path(path).expanduser().absolute()
    if path.exists() or any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Choose a new nonsymlink output; previous evidence is preserved")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        if isinstance(value, str):
            stream.write(value)
        else:
            json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
    return path


def timestamp_frames(total):
    """At most 24 actual frames, including both endpoints; no invented frames."""
    total = _integer(total, "total_frames", 1)
    count = min(24, total)
    return [0] if count == 1 else [(total - 1) * index // (count - 1) for index in range(count)]


def shot_frames(shot):
    start, end = shot["start_frame"], shot["end_frame"]
    return list(range(start, end)) if end - start < 3 else [start, (start + end - 1) // 2, end - 1]


def showpiece_frames(boundary, fps):
    # The producer owns the mechanism-aware sampling rule. Sharing it prevents
    # a sparse strip contract from accidentally excluding a tear's actual
    # post-cut opening while the full native window remains independently bound.
    from collage_gate3 import showpiece_frames as select_showpiece
    frames = select_showpiece(boundary, fps)
    if (len(frames) != 4 or any(type(frame) is not int for frame in frames)
            or frames != sorted(set(frames))
            or not boundary["start_frame"] - 1 <= frames[0] < frames[-1] <= boundary["end_frame"]):
        raise ValueError("Showpiece requires four distinct mechanism-aware frames inside its native window")
    return frames


def _image_records(manifest, root, checked):
    images, seen_paths = {}, set()
    fields = {"id", "file", "sha256", "width", "height", "role", "scope", "frames", "cells"}
    for raw in _array(manifest["images"], "images", nonempty=True):
        row = _object(raw, fields, {"asset_id", "variant", "label"}, "image")
        identity = _string(row["id"], "image.id")
        if identity in images:
            raise ValueError("Repeated image ID: " + identity)
        _string(row["role"], identity + ".role")
        if row["scope"] not in {"native", "reduced_sheet"}:
            raise ValueError(identity + ": image scope must distinguish native from reduced_sheet")
        frames = _frames(row["frames"], identity + ".frames")
        if row["scope"] == "native" and len(frames) > 1:
            raise ValueError(identity + ": a native raster cannot represent multiple master frames")
        cells = _array(row["cells"], identity + ".cells")
        if (row["scope"] == "native" and cells) or (row["scope"] == "reduced_sheet" and not cells):
            raise ValueError(identity + ": only reduced sheets have nonempty cells")
        for key in ("asset_id", "variant", "label"):
            if key in row:
                _string(row[key], identity + "." + key)
        size = (_integer(row["width"], identity + ".width", 1), _integer(row["height"], identity + ".height", 1))
        path = _verify(_local(root, row["file"]), row["sha256"], checked)
        if path in seen_paths:
            raise ValueError("Each review image path must have exactly one identity")
        seen_paths.add(path)
        with Image.open(path) as image:
            if image.format not in {"PNG", "JPEG"} or image.size != size or getattr(image, "n_frames", 1) != 1:
                raise ValueError(identity + ": image format, dimensions or static-raster identity changed")
            image.verify()
        images[identity] = {**row, "path": str(path)}
    for identity, row in images.items():
        actual = []
        for cell in row["cells"]:
            _object(cell, {"image_id", "sha256", "frame", "box"}, {"label"}, identity + ".cell")
            target = images.get(cell["image_id"])
            if not target or target["scope"] != "native" or cell["sha256"] != target["sha256"]:
                raise ValueError(identity + ": sheet cell must bind an exact native image/hash")
            expected_frame = target["frames"][0] if target["frames"] else None
            if cell["frame"] != expected_frame or (cell["frame"] is not None and type(cell["frame"]) is not int):
                raise ValueError(identity + ": sheet cell frame does not match its native image")
            if cell["frame"] is not None:
                actual.append(cell["frame"])
            box = cell["box"]
            if (not isinstance(box, list) or len(box) != 4 or any(type(value) is not int for value in box)
                    or not (0 <= box[0] < box[2] <= row["width"] and 0 <= box[1] < box[3] <= row["height"])):
                raise ValueError(identity + ": cell box must lie inside the actual sheet raster")
            if "label" in cell:
                _string(cell["label"], identity + ".cell.label")
        if row["scope"] == "reduced_sheet" and sorted(set(actual)) != row["frames"]:
            raise ValueError(identity + ": sheet frame list differs from its actual referenced cells")
    return images


def _one_source(sources, role):
    matches = [row for row in sources if row["role"] == role]
    if len(matches) != 1:
        raise ValueError("Require exactly one authoritative source role: " + role)
    return matches[0]


def _complete_navigation(images):
    native = {key for key, row in images.items() if row["scope"] == "native"}
    shown = {cell["image_id"] for row in images.values() if row["scope"] == "reduced_sheet" for cell in row["cells"]}
    if shown != native:
        raise ValueError("Navigation sheets must include every required native image; sheets remain a separate reduced scope")


def _gate1(coverage, sources, images, checked):
    _object(coverage, {"assets"}, label="gate1.coverage")
    record = _one_source(sources, "asset_inventory")
    source_path = Path(record["path"])
    source = read_json(source_path)
    if not isinstance(source, dict) or source.get("schema") != "documentary-collage-gate1-inputs/1":
        raise ValueError("Gate1 requires the authoritative resolved input inventory")
    expected = {}
    for row in _array(source.get("assets"), "asset_inventory.assets", nonempty=True):
        if not isinstance(row, dict):
            raise ValueError("Input asset must be an object")
        identity = _string(row.get("id"), "input asset.id")
        if identity in expected:
            raise ValueError("Repeated input asset/state ID")
        path = _verify(_source(source_path.parent, row.get("path")), row.get("sha256"), checked)
        with Image.open(path) as image:
            expected[identity] = image.size
    actual, used = set(), set()
    for row in _array(coverage["assets"], "gate1.coverage.assets", nonempty=True):
        _object(row, {"id", "light_image_id", "dark_image_id"}, label="gate1 asset coverage")
        identity = row["id"]
        if identity not in expected or identity in actual:
            raise ValueError("Gate1 coverage has unknown or repeated assets")
        actual.add(identity)
        for variant in ("light", "dark"):
            image_id = row[variant + "_image_id"]
            image = images.get(image_id)
            if (image_id in used or not image or image["scope"] != "native" or image["role"] != "asset_checker"
                    or image.get("asset_id") != identity or image.get("variant") != variant or image["frames"]
                    or (image["width"], image["height"]) != expected[identity]):
                raise ValueError("Gate1 requires each full-size asset/state on both named checker variants")
            used.add(image_id)
    if actual != set(expected) or used != {key for key, row in images.items() if row["scope"] == "native"}:
        raise ValueError("Gate1 must cover every authoritative input asset/state exactly twice")
    _complete_navigation(images)


def _clock(coverage, *, uniform=True):
    total = _integer(coverage["total_frames"], "coverage.total_frames", 1)
    fps = _rate(coverage["fps"], "coverage.fps")
    frames = _frames(coverage["timestamp_frames"], "coverage.timestamp_frames")
    if len(frames) != min(24, total) or frames[-1] >= total or (uniform and frames != timestamp_frames(total)):
        raise ValueError("Coverage needs exactly min(24,total_frames) actual timestamps and the stated selection rule")
    return total, fps


def _native_order(coverage, images):
    ids = _ids(coverage["native_image_ids"], "native_image_ids", nonempty=True)
    if set(ids) != {key for key, row in images.items() if row["scope"] == "native"}:
        raise ValueError("native_image_ids must include every native image exactly once")
    rows = [images[key] for key in ids]
    if any(len(row["frames"]) != 1 for row in rows):
        raise ValueError("Every temporal native image needs its exact global frame number")
    frames = [row["frames"][0] for row in rows]
    if frames != sorted(set(frames)):
        raise ValueError("Native image order must be distinct ascending global frames")
    return rows


def _gate2(coverage, sources, images):
    _object(coverage, {"total_frames", "fps", "timestamp_frames", "native_image_ids"}, label="gate2.coverage")
    total, fps = _clock(coverage, uniform=False)
    scene_source = _one_source(sources, "scene")
    scene = read_json(scene_source["path"])
    if (not isinstance(scene, dict) or type(scene.get("total_frames")) is not int
            or scene["total_frames"] != total or Fraction(str(scene.get("fps"))) != fps):
        raise ValueError("Gate2 timestamp coverage differs from the actual scene clock")
    authored_sources = [row for row in sources if row["role"] == "authored_landmarks"]
    requested = []
    if authored_sources:
        if len(authored_sources) != 1:
            raise ValueError("Gate2 needs at most one authoritative authored_landmarks source")
        landmarks = read_json(authored_sources[0]["path"])
        _object(landmarks, {"schema", "scene_sha256", "timestamps"}, label="authored landmarks")
        if landmarks["schema"] != "documentary-gate2-landmarks/1" or landmarks["scene_sha256"] != scene_source["sha256"]:
            raise ValueError("Authored landmarks belong to a different scene")
        shots = {row["id"]: row for row in scene.get("shots", [])}
        for row in _array(landmarks["timestamps"], "authored timestamps"):
            _object(row, {"frame", "reason"}, {"shot_id"}, "authored timestamp")
            frame = _integer(row["frame"], "authored frame")
            _string(row["reason"], "authored reason")
            if frame >= total or frame in requested:
                raise ValueError("Authored timestamps must be distinct and inside the scene")
            if "shot_id" in row:
                shot = shots.get(row["shot_id"])
                if shot is None or not shot["start_frame"] <= frame < shot["end_frame"]:
                    raise ValueError("Authored timestamp is outside its named shot")
            requested.append(frame)
    grid = timestamp_frames(total)
    if len(requested) > len(grid):
        raise ValueError("Authored timestamps exceed the exact Gate2 snapshot count")
    selected = set(requested)
    if requested and total > 24:
        for frame in (0, total - 1):
            if len(selected) < len(grid):
                selected.add(frame)
        while len(selected) < len(grid):
            selected.add(max(set(grid) - selected, key=lambda frame: (min(abs(frame - other) for other in selected), -frame)))
        expected_timestamps = sorted(selected)
    else:
        expected_timestamps = grid
    if coverage["timestamp_frames"] != expected_timestamps:
        raise ValueError("Gate2 omitted an authored risk or changed its exact deterministic timestamp selection")
    rows = _native_order(coverage, images)
    if [row["frames"][0] for row in rows] != coverage["timestamp_frames"]:
        raise ValueError("Gate2 must contain exactly the required native timestamp snapshots")
    if any(row["role"] != "keyframe" or (row["width"], row["height"]) != (scene.get("width"), scene.get("height")) for row in rows):
        raise ValueError("Gate2 snapshots must retain actual scene dimensions and keyframe roles")
    _complete_navigation(images)


def _native_index(record, movie, plan_record, images, checked):
    path = Path(record["path"])
    root = path.parent
    index = read_json(path)
    if not isinstance(index, dict) or index.get("schema") != "mental-world-review-extraction/1" or index.get("status") != "extracted_only":
        raise ValueError("Gate3 requires the unchanged completed native extraction index")
    plan, raw, fps = load_plan(Path(plan_record["path"]))
    source, extraction = index.get("source", {}), index.get("extraction", {})
    if (source.get("video_sha256") != movie["sha256"] or source.get("manifest_sha256") != plan_record["sha256"]
            or source.get("plan_sha256") != plan_digest(plan) or source.get("total_frames") != plan["total_frames"]
            or source.get("fps") != str(fps) or source.get("source_files_unchanged") is not True
            or _source(root, source.get("video")) != Path(movie["path"])
            or _source(root, source.get("manifest")) != Path(plan_record["path"])):
        raise ValueError("Native index is stale for the actual movie/plan")
    if (extraction.get("render_sha256") != movie["sha256"] or extraction.get("frame_basis") != FRAME_BASIS
            or extraction.get("full_resolution") is not True or extraction.get("frame_format") != "lossless RGB PNG"
            or extraction.get("geometry") != "Native decoded dimensions; no resize or crop"
            or extraction.get("decoded_frames") != plan["total_frames"]
            or (extraction.get("width"), extraction.get("height")) != (source.get("width"), source.get("height"))):
        raise ValueError("Native index must retain its exact final-movie full-resolution extraction scope")
    full = _ids(extraction.get("full_shots"), "native full_shots")
    if not set(full) <= {shot["id"] for shot in plan["shots"]}:
        raise ValueError("Unknown full-shot request in native index")
    extras = _frames(extraction.get("extra_frames"), "native extra_frames")
    if extras and extras[-1] >= plan["total_frames"]:
        raise ValueError("Native extra frame is outside the movie")
    requested, uses, shots, boundaries = request_frames(plan, set(full), extras)
    frames = _array(index.get("frames"), "native index frames", nonempty=True)
    if [row.get("frame") for row in frames] != requested or extraction.get("selected_frames") != len(requested):
        raise ValueError("Native index omits or changes required shot states/full boundary windows")
    files = {}
    for category in ("frames", "sheets", "files"):
        for row in _array(index.get(category), "native index " + category):
            name = row.get("file")
            if name in files:
                raise ValueError("Repeated native-index artifact")
            files[name] = _verify(_local(root, name), row.get("sha256"), checked)
    required = {"manifest_snapshot.json", "selection_filter.ffscript", "commands.json", "ffmpeg_version.txt", "ffmpeg.log", "decode_audit.json"}
    if not required <= set(files) or not {"ffprobe.json", "ffmpeg_probe.json"} & set(files):
        raise ValueError("Native index lacks extraction/decode provenance")
    if digest(files["manifest_snapshot.json"]) != plan_record["sha256"]:
        raise ValueError("Native manifest snapshot differs from the actual plan")
    audit = read_json(files["decode_audit.json"])
    validate_decode(audit["decoded"], audit["selected"], requested, plan["total_frames"], fps,
                    _rate(audit["time_base"], "decode time_base"), _rate(audit["fps"], "decode fps"))
    by_frame = {row["frame"]: row for row in frames}
    for ordinal, row in enumerate(frames):
        image_path = files[row["file"]]
        if (row.get("uses") != uses[row["frame"]] or row.get("bytes") != image_path.stat().st_size
                or (row.get("width"), row.get("height")) != (source["width"], source["height"])
                or row.get("pts") != audit["decoded"][row["frame"]]["pts"]
                or row.get("selected_output_index") != ordinal):
            raise ValueError("Native frame mapping/provenance changed")
        with Image.open(image_path) as image:
            if image.format != "PNG" or image.mode != "RGB" or image.size != (source["width"], source["height"]):
                raise ValueError("Native frames must be original-size RGB PNGs")
            image.verify()
        expected_artifact = {"path": Path(os.path.relpath(image_path, Path(plan_record["path"]).parent)).as_posix(),
                             "sha256": row["sha256"], "render_sha256": movie["sha256"], "frame": row["frame"]}
        if row.get("manifest_artifact") != expected_artifact:
            raise ValueError("Native manifest frame binding changed")
    sheets = {row["file"]: row for row in index["sheets"]}
    supplied_images = {Path(row["path"]): row for row in images.values()}
    for original in sheets.values():
        image = supplied_images.get(files[original["file"]])
        if (not image or image["scope"] != "reduced_sheet" or image["role"] != "native_navigation"
                or image["sha256"] != original["sha256"]
                or (image["width"], image["height"]) != (original.get("width"), original.get("height"))
                or [cell["frame"] for cell in image["cells"]] != [cell["frame"] for cell in original["cells"]]):
            raise ValueError("Every supplied native navigation sheet must remain an acknowledged reduced image")
        for cell in original["cells"]:
            target = by_frame.get(cell.get("frame"))
            if target is None or cell.get("file") != target["file"]:
                raise ValueError("Original native navigation points at an unbound frame")
    for expected in shots:
        for state in expected["states"]:
            state["file"] = by_frame[state["frame"]]["file"]
    for key, expected_rows in (("shots", shots), ("boundaries", boundaries)):
        actual = index.get(key)
        if not isinstance(actual, list) or len(actual) != len(expected_rows):
            raise ValueError("Native shot/boundary definitions are incomplete")
        for row, expected in zip(actual, expected_rows):
            ignored = {"contact_sheet", "full_shot_sheets"}
            if ({key: value for key, value in row.items() if key not in ignored} != expected
                    or row.get("contact_sheet") not in sheets
                    or any(name not in sheets for name in row.get("full_shot_sheets", []))):
                raise ValueError("Native shot/boundary definitions changed")
    return index, plan, fps


def _gate3(coverage, sources, images, checked):
    _object(coverage, {"total_frames", "fps", "timestamp_frames", "native_image_ids", "shots", "showpieces", "native_index_sha256"}, label="gate3.coverage")
    total, fps = _clock(coverage)
    native = _one_source(sources, "native_index")
    if coverage["native_index_sha256"] != native["sha256"]:
        raise ValueError("Coverage belongs to a different native extraction index")
    index, plan, actual_fps = _native_index(native, _one_source(sources, "movie"), _one_source(sources, "plan"), images, checked)
    if total != plan["total_frames"] or fps != actual_fps:
        raise ValueError("Gate3 coverage clock differs from the final movie plan")
    rows = _native_order(coverage, images)
    if len(rows) != len(index["frames"]):
        raise ValueError("Gate3 must retain every indexed native frame, including full boundary windows")
    for row, original in zip(rows, index["frames"]):
        if (row["role"] != "native_frame" or row["frames"] != [original["frame"]] or row["sha256"] != original["sha256"]
                or (row["width"], row["height"]) != (index["source"]["width"], index["source"]["height"])):
            raise ValueError("Gate3 native evidence is not the unchanged indexed final-movie raster")
    overview = [row for row in images.values() if row["role"] == "overview_sheet"]
    if (not overview or any(row["scope"] != "reduced_sheet" for row in overview)
            or sorted(cell["frame"] for row in overview for cell in row["cells"]) != coverage["timestamp_frames"]):
        raise ValueError("Gate3 overview must show exactly the required final-movie timestamps")
    used = set()
    for category, definitions, role, sample in (
        ("shots", plan["shots"], "shot_progression", shot_frames),
        ("showpieces", [row for row in plan["boundaries"] if row.get("execution", {}).get("name") in SHOWPIECES], "showpiece_strip", lambda row: showpiece_frames(row, fps)),
    ):
        actual = _array(coverage[category], "gate3.coverage." + category)
        if len(actual) != len(definitions):
            raise ValueError("Gate3 must cover every " + category + " from the actual plan")
        for row, definition in zip(actual, definitions):
            _object(row, {"id", "frames", "image_id"}, label="gate3 " + category)
            expected = sample(definition)
            image = images.get(row["image_id"])
            if (row["id"] != definition["id"] or row["frames"] != expected or row["image_id"] in used
                    or not image or image["scope"] != "reduced_sheet" or image["role"] != role
                    or [cell["frame"] for cell in image["cells"]] != expected):
                raise ValueError("Gate3 " + category + " strip does not match its exact required frame sequence")
            used.add(row["image_id"])
        if {row["id"] for row in images.values() if row["role"] == role} != {row["image_id"] for row in actual}:
            raise ValueError("Unbound or missing Gate3 " + role + " image")


def validate_evidence(evidence_manifest):
    """Verify the complete producer inventory; do not perform a visual review."""
    path = _regular(evidence_manifest)
    manifest_hash = digest(path)
    data = read_json(path)
    _object(data, {"schema", "gate", "status", "created_utc", "scope", "sources", "coverage", "images"}, {"metadata"}, "evidence manifest")
    if data["schema"] != EVIDENCE_SCHEMA or data["gate"] not in {"gate1", "gate2", "gate3"} or data["status"] != "generated_review_required":
        raise ValueError("Require a generated, still-unreviewed collage evidence manifest")
    _time(data["created_utc"], "evidence.created_utc")
    _string(data["scope"], "evidence.scope")
    if "metadata" in data and not isinstance(data["metadata"], dict):
        raise ValueError("Evidence metadata must be an object")
    checked, sources, source_ids = {path: manifest_hash}, [], set()
    for row in _array(data["sources"], "sources", nonempty=True):
        _object(row, {"role", "path", "sha256"}, label="source")
        role = _string(row["role"], "source.role")
        source = _verify(_source(path.parent, row["path"]), row["sha256"], checked)
        if (role, source) in source_ids:
            raise ValueError("Repeated source role/path")
        source_ids.add((role, source))
        sources.append({"role": role, "path": str(source), "sha256": row["sha256"]})
    images = _image_records(data, path.parent, checked)
    if data["gate"] == "gate1":
        _gate1(data["coverage"], sources, images, checked)
    elif data["gate"] == "gate2":
        _gate2(data["coverage"], sources, images)
    else:
        _gate3(data["coverage"], sources, images, checked)
    for source, expected in checked.items():
        if digest(_regular(source)) != expected:
            raise ValueError("Evidence changed during verification: " + str(source))
    return {"evidence_manifest": {"path": str(path), "sha256": manifest_hash}, "gate": data["gate"],
            "coverage": data["coverage"], "images": list(images.values()), "sources": sources,
            "producer_scope": data["scope"], "scope_limit": LIMIT,
            "verified_files": [{"path": str(path), "sha256": sha} for path, sha in sorted(checked.items())]}


def build_inventory(evidence_manifest, output):
    """Write a new inventory without creating a single opened acknowledgment."""
    verified = validate_evidence(evidence_manifest)
    result = {"schema": INVENTORY_SCHEMA, "status": "awaiting_manual_inspection",
              "created_utc": datetime.now(timezone.utc).isoformat(), **verified}
    _write_new(output, result)
    return result


def _inventory(path):
    path = _regular(path)
    original_hash = digest(path)
    value = read_json(path)
    fields = {"schema", "status", "created_utc", "evidence_manifest", "gate", "coverage", "images", "sources", "producer_scope", "scope_limit", "verified_files"}
    _object(value, fields, label="review inventory")
    if value["schema"] != INVENTORY_SCHEMA or value["status"] != "awaiting_manual_inspection":
        raise ValueError("Require an immutable, unreviewed inventory snapshot")
    _time(value["created_utc"], "inventory.created_utc")
    _object(value["evidence_manifest"], {"path", "sha256"}, label="inventory evidence_manifest")
    source = Path(value["evidence_manifest"]["path"])
    if digest(_regular(source)) != value["evidence_manifest"]["sha256"]:
        raise ValueError("The authoritative evidence manifest changed after inventory creation")
    fresh = validate_evidence(source)
    if {key: value[key] for key in fresh} != fresh or digest(path) != original_hash:
        raise ValueError("Inventory no longer matches its complete authoritative evidence")
    return value, original_hash


def review_template(inventory, output=None, *, reviewer=""):
    """Leave every inspection/judgment empty; manual viewing is a separate action."""
    value, sha = _inventory(inventory)
    template = {"schema": NOTES_SCHEMA, "inventory_sha256": sha, "gate": value["gate"], "reviewer": reviewer,
                "judged_utc": None, "scope": "image_review_only", "acknowledgments": [], "strengths": [],
                "findings": [], "verdict_reason": None, "verdict": None}
    if output is not None:
        _write_new(output, template)
    return template


def _notes(value, inventory, inventory_hash):
    fields = {"schema", "inventory_sha256", "gate", "reviewer", "judged_utc", "scope", "acknowledgments", "strengths", "findings", "verdict_reason", "verdict"}
    _object(value, fields, label="review notes")
    if (value["schema"] != NOTES_SCHEMA or value["inventory_sha256"] != inventory_hash
            or value["gate"] != inventory["gate"] or value["scope"] != "image_review_only"):
        raise ValueError("Review notes must bind the exact inventory and image-only scope")
    _line(value["reviewer"], "reviewer")
    judged = _time(value["judged_utc"], "judged_utc")
    images = {row["id"]: row for row in inventory["images"]}
    opened = set()
    for row in _array(value["acknowledgments"], "acknowledgments"):
        _object(row, {"image_id", "sha256", "scope", "frames", "opened_utc", "method", "observation"}, label="opened acknowledgment")
        identity = row["image_id"]
        _string(identity, "acknowledgment.image_id")
        image = images.get(identity)
        if not image or identity in opened:
            raise ValueError("Unknown or repeated opened image acknowledgment")
        if (row["sha256"] != image["sha256"] or row["scope"] != image["scope"]
                or _frames(row["frames"], identity + ".frames") != image["frames"]):
            raise ValueError(identity + ": acknowledgment must name the exact image hash, native/reduced scope and frames")
        if _time(row["opened_utc"], identity + ".opened_utc") > judged:
            raise ValueError(identity + ": image was acknowledged after the authored judgment")
        _line(row["method"], identity + ".method")
        _line(row["observation"], identity + ".observation")
        opened.add(identity)
    if opened != set(images):
        raise ValueError("Unopened/unacknowledged review images block a verdict: " + ", ".join(sorted(set(images) - opened)))

    def finding(row, label):
        selected = _ids(row["image_ids"], label + ".image_ids", nonempty=True)
        if not set(selected) <= opened:
            raise ValueError(label + ": finding references unknown or unopened evidence")
        allowed = {frame for identity in selected for frame in images[identity]["frames"]}
        frames = _frames(row["frames"], label + ".frames")
        if not set(frames) <= allowed or (allowed and not frames):
            raise ValueError(label + ": cite exact frame numbers present in the inspected evidence")
        _line(row["observation"], label + ".observation")

    for index, row in enumerate(_array(value["strengths"], "strengths")):
        _object(row, {"image_ids", "frames", "observation"}, label="strength")
        finding(row, "strength " + str(index + 1))
    seen, counts = set(), {severity: 0 for severity in SEVERITIES}
    for row in _array(value["findings"], "findings"):
        _object(row, {"id", "severity", "image_ids", "frames", "observation", "fix"}, label="finding")
        identity = _line(row["id"], "finding.id")
        if identity in seen or row["severity"] not in SEVERITIES:
            raise ValueError("Findings need unique IDs and CRITICAL/MINOR/MICRO-POLISH severity")
        seen.add(identity)
        counts[row["severity"]] += 1
        finding(row, identity)
        if row["severity"] in {"CRITICAL", "MINOR"}:
            _line(row["fix"], identity + ".fix")
        elif row["fix"] is not None:
            _line(row["fix"], identity + ".fix")
    if value["verdict"] not in {"PASS", "FAIL"}:
        raise ValueError("A reviewer must explicitly author PASS or FAIL; templates have no verdict")
    _line(value["verdict_reason"], "verdict_reason")
    if value["verdict"] == "PASS" and counts["CRITICAL"]:
        raise ValueError("PASS requires zero CRITICAL findings")
    return counts


def format_report(notes):
    """Format supplied declarations, without inventing a finding or verdict."""
    encode = lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)
    meta = {key: notes[key] for key in ("schema", "inventory_sha256", "gate", "reviewer", "judged_utc", "scope")}
    lines = ["# Collage second-opinion review", "REVIEW " + encode(meta), "", "## Opened images"]
    lines.extend("OPENED " + encode(row) for row in notes["acknowledgments"])
    lines.extend(["", "## Verified strengths"])
    lines.extend("STRENGTH " + encode(row) for row in notes["strengths"])
    lines.extend(["", "## Findings"])
    lines.extend("[" + row["severity"] + "] " + encode({key: value for key, value in row.items() if key != "severity"}) for row in notes["findings"])
    lines.extend(["", "## Verdict reason", "REASON " + encode(notes["verdict_reason"]), "VERDICT: " + str(notes["verdict"])])
    return "\n".join(lines) + "\n"


def parse_report(text):
    """Parse the exact human-readable line protocol, including its final line."""
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_JSON_BYTES:
        raise ValueError("Review report is missing or exceeds the 64 MiB memory bound")
    lines = text.splitlines()
    if not lines or lines[-1] not in {"VERDICT: PASS", "VERDICT: FAIL"}:
        raise ValueError("The final line must be exactly VERDICT: PASS or VERDICT: FAIL")
    headings = ["# Collage second-opinion review", "## Opened images", "## Verified strengths", "## Findings", "## Verdict reason"]
    phase, meta, reason = -1, None, None
    acknowledgments, strengths, findings = [], [], []
    for line in lines[:-1]:
        if line == "":
            continue
        if phase + 1 < len(headings) and line == headings[phase + 1]:
            phase += 1
            continue
        if phase == 0 and line.startswith("REVIEW ") and meta is None:
            meta = _json_text(line[7:])
        elif phase == 1 and line.startswith("OPENED "):
            acknowledgments.append(_json_text(line[7:]))
        elif phase == 2 and line.startswith("STRENGTH "):
            strengths.append(_json_text(line[9:]))
        elif phase == 3 and (match := re.fullmatch(r"\[(CRITICAL|MINOR|MICRO-POLISH)\] (.+)", line)):
            row = _json_text(match.group(2))
            if not isinstance(row, dict) or "severity" in row:
                raise ValueError("Severity must occur exactly once, in the finding tag")
            findings.append({"severity": match.group(1), **row})
        elif phase == 4 and line.startswith("REASON ") and reason is None:
            reason = _json_text(line[7:])
        else:
            raise ValueError("Unrecognized, duplicated or out-of-order review report line: " + line[:120])
    if phase != 4 or not isinstance(meta, dict) or reason is None:
        raise ValueError("Review report is missing its metadata, sections or verdict reason")
    _object(meta, {"schema", "inventory_sha256", "gate", "reviewer", "judged_utc", "scope"}, label="report REVIEW")
    return {**meta, "acknowledgments": acknowledgments, "strengths": strengths, "findings": findings,
            "verdict_reason": reason, "verdict": lines[-1][9:]}


def write_report(inventory, notes, output):
    value, sha = _inventory(inventory)
    declarations = read_json(notes)
    _notes(declarations, value, sha)
    report = format_report(declarations)
    if parse_report(report) != declarations:
        raise ValueError("Review report failed its exact structured round-trip")
    _write_new(output, report)
    return report


def validate_review(inventory, notes, report, output=None):
    """Validate current artifacts and authored declarations, never their truth."""
    code_paths = [Path(__file__).resolve(), HERE / "extract_review_evidence.py", HERE / "validate_shot_design.py"]
    # The shared mechanism-aware selector is part of the Gate3 validator.
    raw_inventory = read_json(inventory)
    if isinstance(raw_inventory, dict) and raw_inventory.get("gate") == "gate3":
        code_paths.append(HERE / "collage_gate3.py")
    implementation = [{"path": str(path), "sha256": digest(_regular(path))} for path in code_paths]
    value, sha = _inventory(inventory)
    notes_path, report_path = _regular(notes), _regular(report)
    note_sha, report_sha = digest(notes_path), digest(report_path)
    declarations = read_json(notes_path)
    counts = _notes(declarations, value, sha)
    if report_path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError("Review report exceeds the 64 MiB memory bound")
    if parse_report(report_path.read_text(encoding="utf-8")) != declarations:
        raise ValueError("Report and exact authored notes disagree")
    for path, expected in ((Path(inventory), sha), (notes_path, note_sha), (report_path, report_sha)):
        if digest(_regular(path)) != expected:
            raise ValueError("Review input changed during validation")
    for row in implementation:
        if digest(_regular(row["path"])) != row["sha256"]:
            raise ValueError("Review validator implementation changed during validation")
    images = value["images"]
    result = {"schema": VALIDATION_SCHEMA, "status": "valid_report", "created_utc": datetime.now(timezone.utc).isoformat(),
              "gate": value["gate"], "verdict": declarations["verdict"], "reviewer": declarations["reviewer"],
              "validator_sources": implementation,
              "inputs": {"inventory": {"path": str(Path(inventory).resolve()), "sha256": sha},
                         "notes": {"path": str(notes_path), "sha256": note_sha},
                         "report": {"path": str(report_path), "sha256": report_sha}},
              "image_coverage": {"required": len(images), "manually_acknowledged": len(declarations["acknowledgments"]),
                                 "native": sum(row["scope"] == "native" for row in images),
                                 "reduced_sheets": sum(row["scope"] == "reduced_sheet" for row in images), "complete": True},
              "finding_counts": counts, "acknowledgment_basis": "Reviewer declarations; the validator cannot authenticate perception.",
              "source_binding": "Recorded producer identities and artifacts rehashed; extraction/rendering is not rerun by this validator.",
              "native_design_gate": "separate_required", "rubric": "unchanged_separate_required",
              "continuous_playback": "unverified_by_this_report", "listening": "unverified_by_this_report", "scope_limit": LIMIT}
    if output is not None:
        _write_new(output, result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    inventory = sub.add_parser("inventory", help="Verify all producer evidence and create an unreviewed inventory")
    inventory.add_argument("evidence", type=Path)
    inventory.add_argument("--out", type=Path, required=True)
    template = sub.add_parser("template", help="Create empty manual notes; no acknowledgments or verdict")
    template.add_argument("inventory", type=Path)
    template.add_argument("--out", type=Path, required=True)
    template.add_argument("--reviewer", default="")
    report = sub.add_parser("report", help="Format complete manually authored notes")
    report.add_argument("inventory", type=Path)
    report.add_argument("notes", type=Path)
    report.add_argument("--out", type=Path, required=True)
    validate = sub.add_parser("validate", help="Check exact artifacts, manual coverage and the report parser")
    validate.add_argument("inventory", type=Path)
    validate.add_argument("notes", type=Path)
    validate.add_argument("report", type=Path)
    validate.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "inventory":
            result = build_inventory(args.evidence, args.out)
            print(json.dumps({"status": result["status"], "images": len(result["images"]), "path": str(args.out.resolve())}))
        elif args.command == "template":
            review_template(args.inventory, args.out, reviewer=args.reviewer)
            print(json.dumps({"status": "unreviewed_template", "path": str(args.out.resolve())}))
        elif args.command == "report":
            write_report(args.inventory, args.notes, args.out)
            print(json.dumps({"status": "formatted_authored_report", "path": str(args.out.resolve())}))
        else:
            result = validate_review(args.inventory, args.notes, args.report, args.out)
            print(json.dumps(result))
            return 0 if result["verdict"] == "PASS" else 1
        return 0
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        print("Collage review validation failed: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
