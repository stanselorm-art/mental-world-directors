#!/usr/bin/env python3
"""Render exactly 24 distinct native preflight timestamps, never a film pass.

The Gate 2 review protocol is adapted from Paul Dantas (2026), MIT,
99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
agents/collage-qa-reviewer.md. The renderer, exact sampling, frozen-source
inventory and evidence binding are original project integration code.
Retained notice: third_party/documentary-collage-motion/LICENSE.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
import sys
import json

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from gate1_sheet import (SCHEMA, OutputStage, Sources, digest, local_file,
                         make_sheets, read_json, write_json)
from compositor.renderer import Renderer, fingerprint
from compositor.render_parallel import render_frames, write_rendered_frame
from compositor.profile_skin import profile_evidence

LANDMARK_SCHEMA = "documentary-gate2-landmarks/1"


def select_frames(total_frames, landmarks=()):
    """Authored risks are mandatory; remaining slots span the actual timeline.

    With no authored landmarks the 24 frames form an integer-spaced grid that
    includes first and last. A short film contributes every distinct frame.
    With landmarks, farthest remaining grid points fill the exact same count.
    """
    if type(total_frames) is not int or total_frames <= 0:
        raise ValueError("total_frames must be a positive integer")
    count = min(24, total_frames)
    requested = list(landmarks)
    if any(type(frame) is not int or not 0 <= frame < total_frames for frame in requested):
        raise ValueError("Authored timestamps must be global integer frames inside the film")
    if len(set(requested)) != len(requested):
        raise ValueError("Authored timestamps must be distinct")
    if len(requested) > count:
        raise ValueError("Authored timestamps exceed Gate 2's exact snapshot count; retain additional action checks separately")
    if total_frames <= 24:
        return list(range(total_frames))
    grid = [index * (total_frames - 1) // (count - 1) for index in range(count)]
    if not requested:
        return grid
    selected = set(requested)
    for frame in (0, total_frames - 1):
        if len(selected) < count:
            selected.add(frame)
    while len(selected) < count:
        available = set(grid) - selected
        chosen = max(available, key=lambda frame: (min(abs(frame - other) for other in selected), -frame))
        selected.add(chosen)
    return sorted(selected)


def _landmarks(path, scene, scene_sha, sources):
    if path is None:
        return []
    path = sources.add("authored_landmarks", local_file(path))
    value = read_json(path)
    if not isinstance(value, dict) or set(value) != {"schema", "scene_sha256", "timestamps"} or value["schema"] != LANDMARK_SCHEMA:
        raise ValueError(f"Require {LANDMARK_SCHEMA} with scene_sha256 and timestamps")
    if value["scene_sha256"] != scene_sha:
        raise ValueError("Authored landmark file belongs to a different scene")
    rows = value["timestamps"]
    if not isinstance(rows, list):
        raise ValueError("Authored timestamps must be an array")
    shots = {row["id"]: row for row in scene["shots"]}
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"frame", "reason", "shot_id"} or not {"frame", "reason"} <= set(row):
            raise ValueError("An authored timestamp needs frame/reason and optional shot_id")
        if not isinstance(row["reason"], str) or not row["reason"].strip():
            raise ValueError("Every authored timestamp needs a concrete risk/inspection reason")
        frame = row["frame"]
        if type(frame) is not int or not 0 <= frame < scene["total_frames"]:
            raise ValueError("Authored frame is outside the actual scene")
        if "shot_id" in row:
            shot = shots.get(row["shot_id"])
            if shot is None or not shot["start_frame"] <= frame < shot["end_frame"]:
                raise ValueError("Authored timestamp is outside its named shot")
    select_frames(scene["total_frames"], [row["frame"] for row in rows])
    return deepcopy(rows)


def _renderer_sources(payload, sources):
    scripts = Path(__file__).resolve().parent
    for path, sha in payload["assets"].items():
        sources.add("render_asset", path, sha)
    for name, sha in payload["code"].items():
        candidates = [scripts / "compositor" / name, scripts / name,
                      scripts.parent / "schemas" / name]
        found = [path for path in candidates if path.is_file()]
        if len(found) != 1:
            raise ValueError(f"Cannot bind renderer code identity unambiguously: {name}")
        sources.add("renderer_code", found[0], sha)
    if "svg_rasterizer" in payload:
        sources.add("svg_rasterizer", payload["svg_rasterizer"]["path"], payload["svg_rasterizer"]["sha256"])


def build_gate2(scene_path, output_dir, *, landmarks=None, workers=1,
                columns=4, rows_per_page=3, tile_width=320, tile_height=220):
    """Native finished snapshots from the real scene, without encoding a film.

    Cadence may intentionally make two requested frames share a retained
    finished source raster. Both output timestamps remain real and distinct;
    the actual source clock and nested transition work are recorded per frame.
    """
    if type(workers) is not int or not 1 <= workers <= 8:
        raise ValueError("workers must be an explicit integer in 1–8")
    sources = Sources()
    scene_path = sources.add("scene", local_file(scene_path))
    scene_sha = digest(scene_path)
    scene = read_json(scene_path)
    from visual_plan import taste
    for shot in scene.get("shots", []):
        violations = taste(shot)
        if violations:
            raise ValueError(f"Gate 2 / {shot.get('id')} / {violations}")
    renderer = Renderer(scene, scene_path.parent, scale=1)
    if renderer.profile is None:
        raise ValueError("Collage Gate 2 needs the scene's actual validated look_profile; existing legacy render/styleframe tools remain available")
    sources.add("generator_code", __file__)
    sources.add("generator_dependency", Path(__file__).with_name("gate1_sheet.py"))
    profile_record = profile_evidence(renderer.profile)
    for path, sha in profile_record["assets"].items():
        sources.add("profile_asset", path, sha)
    authored = _landmarks(landmarks, scene, scene_sha, sources)
    timestamps = select_frames(scene["total_frames"], [row["frame"] for row in authored])
    key, payload = fingerprint(scene, scene_path.parent, 1, renderer.subframes)
    _renderer_sources(payload, sources)
    stage = OutputStage(output_dir)
    records = {}
    try:
        if workers == 1:
            for frame in timestamps:
                records[frame] = write_rendered_frame(renderer, stage.path, frame)
        else:
            for frame, row in render_frames(scene, scene_path.parent, stage.path, timestamps,
                    scale=1, subframes=renderer.subframes, workers=workers, expected_fingerprint=key):
                records[frame] = row
        if set(records) != set(timestamps):
            raise ValueError("Pre-render snapshot coverage is incomplete")
        if digest(scene_path) != scene_sha or fingerprint(read_json(scene_path), scene_path.parent, 1, renderer.subframes)[0] != key:
            raise ValueError("Scene, assets or renderer changed during the pre-render snapshot pass")
        native = []
        for frame in timestamps:
            row = records[frame]
            native.append({"id": f"frame-{frame:08d}", "file": row["file"], "sha256": row["sha256"],
                           "width": row["width"], "height": row["height"], "role": "keyframe",
                           "scope": "native", "frames": [frame], "cells": [],
                           "label": f"Frame {frame} · {Fraction(frame) / renderer.fps}s"})
        sheets, display = make_sheets(stage.path, native, renderer.profile, columns=columns,
            rows_per_page=rows_per_page, tile_width=tile_width, tile_height=tile_height, prefix="gate2-sheet")
        inputs_file = stage.path / "renderer_inputs.json"
        write_json(inputs_file, {"fingerprint": key, "inputs": payload})
        sources.verify()
        author_by_frame = {row["frame"]: row for row in authored}
        result = {"schema": SCHEMA, "gate": "gate2", "status": "generated_review_required",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "scope": "Exactly 24 distinct native pre-render timestamps, or every frame when the scene is shorter. The actual renderer, master grade, motion sampling and cadence are used. These are not decoded final-movie evidence and replace no existing styleframe/action/continuity gate.",
            "sources": sources.values() + [{"role": "renderer_inputs", "path": "renderer_inputs.json", "sha256": digest(inputs_file)}],
            "coverage": {"total_frames": scene["total_frames"], "fps": str(renderer.fps),
                         "timestamp_frames": timestamps, "native_image_ids": [row["id"] for row in native]},
            "images": native + sheets,
            "metadata": {"scene_sha256": scene_sha, "renderer_fingerprint": key, "profile": profile_record,
                "master_size": list(renderer.size), "motion_blur_subframes": renderer.subframes,
                "cadence": renderer.cadence.describe(), "execution": {"workers": workers, "scale": 1, "full_movie_encoded": False},
                "selection": [{"frame": frame, "time_seconds_exact": str(Fraction(frame) / renderer.fps),
                    "basis": "authored_risk" if frame in author_by_frame else "all_short_film_frames" if scene["total_frames"] < 24 else "timeline_grid_supplement",
                    "authored": author_by_frame.get(frame),
                    "shot_id": next(shot["id"] for shot in scene["shots"] if shot["start_frame"] <= frame < shot["end_frame"])} for frame in timestamps],
                "rendered_frames": [{"frame": frame, "evidence": records[frame]["evidence"]} for frame in timestamps],
                "sheet_display_geometry": display, "source_integrity": "Scene, profile, assets and code rehashed after rendering",
                "inspection": "unperformed", "limits": ["Sparse pre-render stills do not establish continuous action, pacing or listening.", "Frame count is exact; cadence can deliberately retain identical image pixels at distinct output timestamps.", "Authored contact/text landmarks identify requested inspection points, not verified physical or typographic success.", "Final encoded-film review and the existing full native shot/boundary coverage remain mandatory."]}}
        write_json(stage.path / "evidence.json", result)
        sources.verify(); stage.publish()
        return result
    finally:
        stage.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", help="Actual mental-world native scene JSON")
    parser.add_argument("--out", required=True)
    parser.add_argument("--landmarks", help="Scene-hash-bound documentary-gate2-landmarks/1 JSON")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--rows-per-page", type=int, default=3)
    parser.add_argument("--tile-width", type=int, default=320)
    parser.add_argument("--tile-height", type=int, default=220)
    args = parser.parse_args(argv)
    try:
        report = build_gate2(args.scene, args.out, landmarks=args.landmarks, workers=args.workers,
            columns=args.columns, rows_per_page=args.rows_per_page, tile_width=args.tile_width, tile_height=args.tile_height)
        print(json.dumps({"status": report["status"], "timestamps": len(report["coverage"]["timestamp_frames"]),
                          "images": len(report["images"]), "evidence": str(Path(args.out).absolute() / "evidence.json")}, indent=2))
        return 0
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
