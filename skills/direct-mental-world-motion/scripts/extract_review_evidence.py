#!/usr/bin/env python3
"""Extract auditable review frames from a final movie; never decide acceptance.

Requires FFmpeg and Pillow; FFprobe is optional. Manifest shot bounds are global, zero-based,
half-open; boundary review windows include start_frame - 1 through end_frame.
The existing boundary contract needs a frame after the transition: it cannot
represent a terminal one-frame shot in a multi-shot movie.
Only constant-rate, square-pixel media without display rotation is supported.
Use a new or empty output directory for each run. No source file is modified.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from PIL import Image, ImageDraw, ImageFont

# Support both direct execution and importlib-based test loading by file path.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from media_tools import probe_video_metadata, resolve_tool, tool_command

SCHEMA = "mental-world-review-extraction/1"
FRAME_BASIS = "zero_based_decoded_master_frame"
FRAME_RE = re.compile(r"\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s+pts_time:\s*([^\s]+)")
CONFIG_RE = re.compile(r"config in time_base:\s*(\d+/\d+),\s*frame_rate:\s*(\d+/\d+)")
SIZE_RE = re.compile(r"\bs:(\d+)x(\d+)\b")
SAR_RE = re.compile(r"\bsar:(\d+)/(\d+)\b")
LANDMARKS = ("start_frame", "contact_frame", "first_consequence_frame", "decisive_frame", "settled_from_frame", "settled_frame")


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def relative(path: Path, base: Path) -> str:
    return Path(os.path.relpath(path, base)).as_posix()


def rational(value: Any, label: str) -> Fraction:
    try:
        result = Fraction(str(value))
        if result <= 0:
            raise ValueError("nonpositive")
        return result
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        raise ValueError(f"{label} must be a positive number or rational string") from exc


def load_plan(path: Path) -> tuple[dict[str, Any], bytes, Fraction]:
    raw = path.read_bytes()
    plan = json.loads(raw)
    if not isinstance(plan, dict) or plan.get("schema") != "mental-world-shot-design/1":
        raise ValueError("Require a mental-world-shot-design/1 manifest")
    json.dumps(plan, allow_nan=False)  # Reject nonfinite values before hashing.
    fps = rational(plan.get("fps"), "Manifest fps")
    total = plan.get("total_frames")
    if type(total) is not int or total <= 0:
        raise ValueError("Manifest total_frames must be a positive integer")
    shots, boundaries = plan.get("shots"), plan.get("boundaries")
    if not isinstance(shots, list) or not shots:
        raise ValueError("Manifest needs a nonempty shots array")
    if not isinstance(boundaries, list) or len(boundaries) != len(shots) - 1:
        raise ValueError("Manifest needs exactly N-1 adjacent boundaries")
    count = plan.get("expected_shots", len(shots))
    if type(count) is not int or count != len(shots):
        raise ValueError("Manifest expected_shots disagrees with shots")
    cursor, ids = 0, set()
    for shot in shots:
        if not isinstance(shot, dict):
            raise ValueError("Every shot must be an object")
        sid, start, end = shot.get("id"), shot.get("start_frame"), shot.get("end_frame")
        if not isinstance(sid, str) or not sid.strip() or sid in ids:
            raise ValueError("Shot IDs must be nonblank unique strings")
        if type(start) is not int or type(end) is not int or not cursor == start < end <= total:
            raise ValueError(f"{sid}: require contiguous integer half-open shot bounds, starting at {cursor}")
        if "duration_frames" in shot and (type(shot["duration_frames"]) is not int or shot["duration_frames"] != end - start):
            raise ValueError(f"{sid}: duration_frames disagrees with bounds")
        action = shot.get("action", {})
        if not isinstance(action, dict):
            raise ValueError(f"{sid}: action must be an object when supplied")
        for field in LANDMARKS:
            if field in action:
                value = action[field]
                if type(value) is not int or not start <= value < end:
                    raise ValueError(f"{sid}: action.{field} must be a global frame inside its shot")
        if "settled_from_frame" in action and "settled_frame" in action and action["settled_from_frame"] != action["settled_frame"]:
            raise ValueError(f"{sid}: settled_frame and settled_from_frame must agree when both are supplied")
        # The decisive moment can be contact or reaction; do not invent its
        # position relative to first_consequence_frame. Check both causal chains.
        for settlement in ("settled_from_frame", "settled_frame"):
            for chain in (("start_frame", "contact_frame", "first_consequence_frame", settlement),
                          ("start_frame", "decisive_frame", settlement)):
                present = [action[field] for field in chain if field in action]
                if present != sorted(present):
                    raise ValueError(f"{sid}: declared action landmarks violate chronological order in {' -> '.join(chain)}")
        cursor = end
        ids.add(sid)
    if cursor != total:
        raise ValueError("Shot timeline must end exactly at total_frames")
    boundary_ids = set()
    for index, boundary in enumerate(boundaries):
        if not isinstance(boundary, dict):
            raise ValueError("Every boundary must be an object")
        bid = boundary.get("id")
        if not isinstance(bid, str) or not bid.strip() or bid in boundary_ids:
            raise ValueError("Boundary IDs must be nonblank unique strings")
        outgoing, incoming = shots[index:index + 2]
        if (boundary.get("from"), boundary.get("to")) != (outgoing["id"], incoming["id"]):
            raise ValueError(f"{bid}: boundary must link the adjacent shots in timeline order")
        start, cut, end = (boundary.get(key) for key in ("start_frame", "cut_frame", "end_frame"))
        if any(type(value) is not int for value in (start, cut, end)) or not (
            0 < start <= cut == outgoing["end_frame"] == incoming["start_frame"] < end < total
            and outgoing["start_frame"] <= start - 1 and end <= incoming["end_frame"]
        ):
            raise ValueError(f"{bid}: invalid adjacent transition window or unavailable before/after frame")
        handoff = boundary.get("handoff", {})
        if not isinstance(handoff, dict):
            raise ValueError(f"{bid}: handoff must be an object when supplied")
        if "frame" in handoff and (type(handoff["frame"]) is not int or not start <= handoff["frame"] < end):
            raise ValueError(f"{bid}: handoff.frame must be inside the transition")
        boundary_ids.add(bid)
    return plan, raw, fps


def csv_values(raw: str, label: str) -> list[str]:
    if not raw:
        return []
    values = [value.strip() for value in raw.split(",")]
    if any(not value for value in values):
        raise ValueError(f"{label} must not contain empty entries")
    return values


def explicit_requests(plan: dict[str, Any], full_raw: str, extra_raw: str) -> tuple[set[str], list[int]]:
    full = set(csv_values(full_raw, "--full-shots"))
    known = {shot["id"] for shot in plan["shots"]}
    if full - known:
        raise ValueError(f"Unknown --full-shots IDs: {sorted(full - known)}")
    extras = csv_values(extra_raw, "--extra-frames")
    if any(not re.fullmatch(r"[+-]?\d+", value) for value in extras):
        raise ValueError("--extra-frames requires comma-separated integers")
    frames = sorted({int(value) for value in extras})
    if any(not 0 <= frame < plan["total_frames"] for frame in frames):
        raise ValueError("Every --extra-frames value must be inside the decoded movie")
    return full, frames


def request_frames(plan: dict[str, Any], full_shots: set[str], extras: list[int]) -> tuple[list[int], dict[int, list[dict]], list[dict], list[dict]]:
    uses: dict[int, list[dict]] = defaultdict(list)
    shots, boundaries = [], []
    outgoing = {boundary["from"]: boundary for boundary in plan["boundaries"]}
    for shot in plan["shots"]:
        sid, start, end = shot["id"], shot["start_frame"], shot["end_frame"]
        action = shot.get("action", {})
        samples: dict[int, list[dict]] = defaultdict(list)

        def add(frame: int, state: str, rule: str) -> None:
            samples[frame].append({"state": state, "rule": rule})

        for field in LANDMARKS:
            if field in action:
                add(action[field], f"declared_action_{field.removesuffix('_frame')}", f"Manifest action.{field}; declared, not visually verified")
        settled = action.get("settled_from_frame", action.get("settled_frame"))
        if "start_frame" in action and settled is not None:
            add((action["start_frame"] + settled) // 2,
                "declared_action_midpoint", "Integer midpoint between declared action start and settled landmark")
        if sid in outgoing and start <= outgoing[sid]["start_frame"] - 1 < end:
            add(outgoing[sid]["start_frame"] - 1, "before_outgoing_transition", "Last nominal shot frame before the outgoing transition begins")
        generic = [(start, "nominal_first"), ((start + end - 1) // 2, "nominal_middle"), (end - 1, "nominal_last")]
        if not any(field in action for field in LANDMARKS):
            for frame, name in generic:
                add(frame, name, "Generic nominal-interval sample; no claim about action state")
        else:
            for frame, name in generic:
                if len(samples) >= min(3, end - start):
                    break
                if frame not in samples:
                    add(frame, name, "Generic supplement for distinct temporal coverage; no claim about action state")
        states = []
        for frame, roles in sorted(samples.items()):
            states.append({"state": roles[0]["state"], "frame": frame, "rule": roles[0]["rule"], "roles": roles})
            uses[frame].append({"kind": "shot_sample", "id": sid, "roles": [role["state"] for role in roles]})
        key_frame = settled if settled is not None else (start + end - 1) // 2
        if key_frame not in samples:
            key_frame = min(samples, key=lambda frame: (abs(frame - key_frame), frame))
        row = {"id": sid, "title": shot.get("title", shot.get("script_unit", sid)),
               "start_frame": start, "end_frame_exclusive": end, "states": states, "key_frame": key_frame,
               "sampling_basis": "declared_landmarks_with_generic_supplements" if any(field in action for field in LANDMARKS) else "generic_nominal_samples",
               "full_shot_requested": sid in full_shots}
        if sid in full_shots:
            row["full_shot_frames"] = list(range(start, end))
            for frame in range(start, end):
                uses[frame].append({"kind": "full_shot", "id": sid})
        shots.append(row)
    for boundary in plan["boundaries"]:
        first, last, cut = boundary["start_frame"] - 1, boundary["end_frame"], boundary["cut_frame"]
        count = min(7, last - first + 1)
        sheet_samples = {first + (last - first) * index // (count - 1) for index in range(count)}
        handoff = boundary.get("handoff", {}).get("frame")
        sheet_samples.add(cut)
        if handoff is not None:
            sheet_samples.add(handoff)
        for frame in range(first, last + 1):
            uses[frame].append({"kind": "boundary_window", "id": boundary["id"]})
        boundaries.append({"id": boundary["id"], "from": boundary["from"], "to": boundary["to"],
                           "operation": boundary.get("operation"), "cut_frame": cut,
                           "handoff_frame": handoff, "extracted_inclusive_range": [first, last],
                           "sheet_sample_frames": sorted(sheet_samples)})
    for frame in extras:
        uses[frame].append({"kind": "explicit_extra_frame"})
    return sorted(uses), uses, shots, boundaries


def select_expression(frames: list[int]) -> str:
    intervals = []
    start = previous = frames[0]
    for frame in frames[1:]:
        if frame != previous + 1:
            intervals.append((start, previous))
            start = frame
        previous = frame
    intervals.append((start, previous))
    terms = [f"eq(n,{a})" if a == b else f"between(n,{a},{b})" for a, b in intervals]
    # Balanced expressions avoid a linear parser recursion depth on long films.
    while len(terms) > 1:
        terms = [f"({terms[i]}+{terms[i + 1]})" if i + 1 < len(terms) else terms[i] for i in range(0, len(terms), 2)]
    return terms[0]


def probe_movie(ffprobe: str | None, movie: Path, fps: Fraction, total: int,
                ffmpeg: str | None = None) -> tuple[dict, list[str], tuple[int, int]]:
    probe, command = probe_video_metadata(movie, ffmpeg=ffmpeg, ffprobe=ffprobe)
    streams = probe.get("streams", [])
    if len(streams) != 1:
        raise ValueError("Could not identify the selected source video stream v:0")
    stream = streams[0]
    width, height = int(stream["width"]), int(stream["height"])
    if width <= 0 or height <= 0:
        raise ValueError("Source dimensions must be positive")
    if stream.get("sample_aspect_ratio", "1:1") not in {"1:1", "0:1", "N/A"}:
        raise ValueError("Source has non-square pixels; normalize its display geometry explicitly before extraction")
    rotations = [entry.get("rotation", 0) for entry in stream.get("side_data_list", [])]
    if "rotate" in stream.get("tags", {}):
        rotations.append(stream["tags"]["rotate"])
    if any(float(rotation) % 360 for rotation in rotations):
        raise ValueError("Source has display rotation; normalize its orientation explicitly before extraction")
    if probe["measurement"]["tool"] == "ffprobe":
        for field in ("r_frame_rate", "avg_frame_rate"):
            observed = rational(stream.get(field), f"Source {field}")
            if observed != fps:
                raise ValueError(f"Source {field}={observed} differs from manifest FPS={fps}")
    # FFmpeg's header FPS is rounded. validate_decode below still requires exact
    # decoded FPS, every PTS and the complete frame count; no metadata shortcut.
    if stream.get("nb_frames") not in (None, "N/A") and int(stream["nb_frames"]) != total:
        raise ValueError(f"Container declares {stream['nb_frames']} frames; manifest declares {total}")
    return probe, command, (width, height)


def fit_size(size: tuple[int, int], max_edge: int) -> tuple[int, int]:
    scale = min(1.0, max_edge / max(size))
    return tuple(max(1, int(dimension * scale + 0.5)) for dimension in size)


def decode_and_extract(command: list[str], log_path: Path, total: int, size: tuple[int, int]) -> tuple[list[dict], list[dict], Fraction, Fraction]:
    decoded, selected = [], []
    time_base = frame_rate = None
    print(json.dumps({"event": "extracting", "expected_decoded_frames": total}), flush=True)
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace", bufsize=1)
        assert process.stderr is not None
        try:
            for line in process.stderr:
                log.write(line)
                is_decoded, is_selected = "showinfo@decoded" in line, "showinfo@selected" in line
                if not (is_decoded or is_selected):
                    continue
                if is_decoded:
                    config = CONFIG_RE.search(line)
                    if config:
                        base, rate = Fraction(config.group(1)), Fraction(config.group(2))
                        if time_base is not None and (base != time_base or rate != frame_rate):
                            raise ValueError("Decoded video changes its time base or frame rate")
                        time_base, frame_rate = base, rate
                match = FRAME_RE.search(line)
                if not match:
                    continue
                record = {"n": int(match.group(1)), "pts": int(match.group(2)), "pts_time_reported": match.group(3)}
                collection = decoded if is_decoded else selected
                if record["n"] != len(collection):
                    raise ValueError("FFmpeg logs do not form an exact zero-based frame sequence")
                observed_size = SIZE_RE.search(line)
                if observed_size is None or tuple(map(int, observed_size.groups())) != size:
                    raise ValueError("Decoded frame dimensions are missing or differ from the probed source")
                sar = SAR_RE.search(line)
                if sar is None or sar.groups() not in {("1", "1"), ("0", "1")}:
                    raise ValueError("Decoded source has missing or non-square sample aspect ratio; normalize display geometry before extraction")
                collection.append(record)
                if is_decoded and len(decoded) % 1000 == 0:
                    print(json.dumps({"event": "decoded", "frames": len(decoded), "expected": total}), flush=True)
            return_code = process.wait()
            if return_code:
                raise RuntimeError(f"FFmpeg exited with status {return_code}; see {log_path}")
        except BaseException:
            process.kill()
            process.wait()
            raise
        finally:
            # Waiting reaps the child but does not close its Python pipe wrapper.
            # Release it on both a successful decode and a failed audit so long
            # review sessions do not accumulate descriptors or cleanup warnings.
            process.stderr.close()
    if time_base is None or frame_rate is None or time_base <= 0:
        raise ValueError("FFmpeg input time-base/frame-rate audit is missing or invalid")
    return decoded, selected, time_base, frame_rate


def validate_decode(decoded: list[dict], selected: list[dict], requests: list[int], total: int,
                    fps: Fraction, time_base: Fraction, frame_rate: Fraction) -> None:
    if len(decoded) != total:
        raise ValueError(f"Actually decoded {len(decoded)} frames; manifest requires {total}")
    if len(selected) != len(requests):
        raise ValueError(f"Actually selected {len(selected)} frames; requested {len(requests)}")
    if frame_rate != fps:
        raise ValueError(f"Decoded frame rate {frame_rate} differs from manifest {fps}")
    first_pts = decoded[0]["pts"]
    # Relative PTS subtract two quantized clock values, so their rounding error
    # can approach a full tick. Cap that allowance below a complete frame: a
    # coarse one-tick-per-frame time base must not hide a skipped frame.
    tolerance = min(time_base + Fraction(1, 1000000), Fraction(1, 2) / fps)
    for frame, record in enumerate(decoded):
        if record["n"] != frame:
            raise ValueError("Decoded frame indices are not a complete zero-based sequence")
        if abs((record["pts"] - first_pts) * time_base - Fraction(frame, 1) / fps) > tolerance:
            raise ValueError(f"Frame {frame} is not on the required constant-FPS timeline")
        if frame and record["pts"] <= decoded[frame - 1]["pts"]:
            raise ValueError(f"Decoded frame PTS is not strictly increasing at frame {frame}")
    for index, frame in enumerate(requests):
        if selected[index]["n"] != index or selected[index]["pts"] != decoded[frame]["pts"]:
            raise ValueError(f"Selected output {index} does not match requested decoded frame {frame}")


def face(size: int) -> Any:
    path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default(size=size)


def fitted_text(draw: ImageDraw.ImageDraw, value: str, font: Any, width: int) -> str:
    while value and draw.textlength(value, font=font) > width:
        value = value[:-1]
    return value


def make_sheets(out: Path, frame_files: dict[int, Path], shots: list[dict], boundaries: list[dict], size: tuple[int, int]) -> list[dict]:
    thumb = fit_size(size, 200)
    cell_width, cell_height = max(180, thumb[0] + 16), thumb[1] + 64
    title_font, label_font = face(16), face(12)
    sheets = []

    def sheet(filename: str, kind: str, title: str, rows: list[list[dict]], ids: list[str]) -> str:
        columns = max(len(row) for row in rows)
        canvas = Image.new("RGB", (columns * cell_width, 48 + len(rows) * cell_height), "#f7f5f9")
        draw = ImageDraw.Draw(canvas)
        draw.text((10, 12), fitted_text(draw, title, title_font, canvas.width - 20), font=title_font, fill="#251b2d")
        cells = []
        for row_index, row in enumerate(rows):
            for column, item in enumerate(row):
                x, y = column * cell_width, 48 + row_index * cell_height
                frame = item["frame"]
                # The exact global frame gets its own line, never truncated with an ID.
                draw.text((x + 8, y + 3), f"f{frame}", font=label_font, fill="#251b2d")
                draw.text((x + 8, y + 20), fitted_text(draw, item["id"], label_font, cell_width - 16), font=label_font, fill="#251b2d")
                draw.text((x + 8, y + 37), fitted_text(draw, item["label"], label_font, cell_width - 16), font=label_font, fill="#66536f")
                with Image.open(frame_files[frame]) as source:
                    if source.size != size:
                        raise ValueError("Extracted image dimensions changed while making sheets")
                    image = source.convert("RGB").resize(thumb, Image.Resampling.LANCZOS)
                    canvas.paste(image, (x + (cell_width - thumb[0]) // 2, y + 58))
                cells.append({"row": row_index, "column": column, "id": item["id"], "frame": frame,
                              "label": item["label"], "file": frame_files[frame].relative_to(out).as_posix()})
        path = out / "sheets" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(path, "JPEG", quality=94, subsampling=0)
        record = {"kind": kind, "ids": ids, "file": path.relative_to(out).as_posix(), "sha256": digest(path),
                  "width": canvas.width, "height": canvas.height, "cells": cells}
        sheets.append(record)
        return record["file"]

    for offset in range(0, len(shots), 4):
        group = shots[offset:offset + 4]
        rows = [[{"id": shot["id"], "frame": state["frame"], "label": state["state"]} for state in shot["states"]] for shot in group]
        file = sheet(f"shots/shot_samples_{offset + 1:05d}.jpg", "shot_samples", "Shot samples | extracted, not reviewed", rows, [shot["id"] for shot in group])
        for shot in group:
            shot["contact_sheet"] = file
    for offset in range(0, len(boundaries), 3):
        group = boundaries[offset:offset + 3]
        rows = [[{"id": boundary["id"], "frame": frame, "label": f"cut {frame - boundary['cut_frame']:+d}"}
                 for frame in boundary["sheet_sample_frames"]] for boundary in group]
        file = sheet(f"boundaries/boundary_samples_{offset + 1:05d}.jpg", "boundary_samples",
                     "Boundary samples | every window frame is separately extracted", rows, [boundary["id"] for boundary in group])
        for boundary in group:
            boundary["contact_sheet"] = file
    for offset in range(0, len(shots), 25):
        group = shots[offset:offset + 25]
        items = [{"id": shot["id"], "frame": shot["key_frame"], "label": "Declared or generic key sample"} for shot in group]
        sheet(f"overview/overview_{offset + 1:05d}.jpg", "global_overview", "Key-sample overview | no uniqueness decision",
              [items[index:index + 5] for index in range(0, len(items), 5)], [shot["id"] for shot in group])
    for ordinal, shot in enumerate(shots, 1):
        if not shot["full_shot_requested"]:
            continue
        shot["full_shot_sheets"] = []
        frames = shot["full_shot_frames"]
        for offset in range(0, len(frames), 12):
            items = [{"id": shot["id"], "frame": frame, "label": "Every nominal shot frame"} for frame in frames[offset:offset + 12]]
            file = sheet(f"full_shots/shot_{ordinal:05d}_page_{offset // 12 + 1:05d}.jpg", "full_shot",
                         "Full-shot frame sequence | no playback claim", [items[index:index + 4] for index in range(0, len(items), 4)], [shot["id"]])
            shot["full_shot_sheets"].append(file)
    return sheets


def extract(args: argparse.Namespace) -> dict:
    movie, manifest = args.video.resolve(strict=True), args.manifest.resolve(strict=True)
    if not movie.is_file() or not manifest.is_file():
        raise ValueError("VIDEO and MANIFEST must be files")
    out = args.out.resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("--out must be new or empty; previous evidence will not be overwritten")
    if args.max_edge < 1:
        raise ValueError("--max-edge must be positive")
    ffmpeg = resolve_tool("ffmpeg", args.ffmpeg, required=True)
    ffprobe = resolve_tool("ffprobe", args.ffprobe)
    plan, manifest_raw, fps = load_plan(manifest)
    full, extras = explicit_requests(plan, args.full_shots, args.extra_frames)
    requests, uses, shots, boundaries = request_frames(plan, full, extras)
    total = plan["total_frames"]
    movie_sha, manifest_sha = digest(movie), hashlib.sha256(manifest_raw).hexdigest()
    probe, probe_command, source_size = probe_movie(ffprobe, movie, fps, total, ffmpeg)
    probe_method = probe["measurement"]["tool"]
    probe_filename = "ffprobe.json" if probe_method == "ffprobe" else "ffmpeg_probe.json"
    full_resolution = bool(getattr(args, "full_resolution", False))
    size = source_size if full_resolution else fit_size(source_size, args.max_edge)
    suffix = "png" if full_resolution else "jpg"
    out.mkdir(parents=True, exist_ok=True)
    # Recheck immediately before the exclusive marker; do not mix with old output.
    if any(out.iterdir()):
        raise ValueError("--out changed during preflight; refusing to mix evidence")
    marker = out / "_INCOMPLETE.json"
    with marker.open("x", encoding="utf-8") as stream:
        json.dump({"schema": SCHEMA, "status": "incomplete", "video_sha256": movie_sha, "manifest_sha256": manifest_sha}, stream)
    try:
        temporary, frames_dir = out / "_sequential_export", out / "frames"
        temporary.mkdir()
        frames_dir.mkdir()
        (out / "manifest_snapshot.json").write_bytes(manifest_raw)
        write_json(out / probe_filename, probe)
        filter_path = out / "selection_filter.ffscript"
        filter_path.write_text(f"showinfo@decoded=checksum=0,select='{select_expression(requests)}',showinfo@selected=checksum=0,scale={size[0]}:{size[1]}:flags=lanczos,setsar=1\n", encoding="utf-8")
        image_encoding = (["-c:v", "png", "-pix_fmt", "rgb24"] if full_resolution else
                          ["-c:v", "mjpeg", "-q:v", "2", "-pix_fmt", "yuvj444p"])
        command = [ffmpeg, "-hide_banner", "-nostats", "-loglevel", "info", "-xerror", "-err_detect", "explode",
                   "-threads", "1", "-filter_threads", "1", "-copyts", "-noautorotate", "-i", str(movie),
                   "-map", "0:v:0", "-an", "-sn", "-dn", "-filter_script:v", str(filter_path),
                   "-fps_mode", "passthrough", *image_encoding,
                   "-threads", "1", "-start_number", "0", "-f", "image2", str(temporary / f"selected_%08d.{suffix}")]
        version = subprocess.run(tool_command(ffmpeg, ["-version"]), check=True, capture_output=True, text=True).stdout
        (out / "ffmpeg_version.txt").write_text(version, encoding="utf-8")
        write_json(out / "commands.json", {"probe_method": probe_method, "probe_argv": probe_command,
                                            "ffprobe_argv": probe_command if probe_method == "ffprobe" else None,
                                            "ffmpeg_argv": command})
        decoded, selected, time_base, decoded_fps = decode_and_extract(command, out / "ffmpeg.log", total, source_size)
        validate_decode(decoded, selected, requests, total, fps, time_base, decoded_fps)
        exported = sorted(temporary.glob(f"selected_*.{suffix}"))
        if len(exported) != len(requests):
            raise ValueError(f"FFmpeg wrote {len(exported)} {suffix.upper()} frames; requested {len(requests)}")
        records, frame_files = [], {}
        for sequence, frame in enumerate(requests):
            source = temporary / f"selected_{sequence:08d}.{suffix}"
            if not source.is_file():
                raise ValueError(f"Missing sequential output index {sequence}")
            destination = frames_dir / f"frame_{frame:06d}.{suffix}"
            source.rename(destination)
            with Image.open(destination) as check:
                check.load()
                if check.size != size:
                    raise ValueError(f"Unexpected extracted dimensions at frame {frame}: {check.size}")
            sha = digest(destination)
            records.append({"frame": frame, "file": destination.relative_to(out).as_posix(), "sha256": sha,
                            "bytes": destination.stat().st_size, "width": size[0], "height": size[1],
                            "selected_output_index": sequence, "pts": decoded[frame]["pts"],
                            "seconds_from_first_decoded_frame": str((decoded[frame]["pts"] - decoded[0]["pts"]) * time_base),
                            "uses": uses[frame], "manifest_artifact": {
                                "path": relative(destination, manifest.parent), "sha256": sha,
                                "render_sha256": movie_sha, "frame": frame}})
            frame_files[frame] = destination
        temporary.rmdir()
        by_frame = {record["frame"]: record for record in records}
        for shot in shots:
            for state in shot["states"]:
                state["file"] = by_frame[state["frame"]]["file"]
        sheets = make_sheets(out, frame_files, shots, boundaries, size)
        write_json(out / "decode_audit.json", {"time_base": str(time_base), "fps": str(decoded_fps),
                                               "decoded": decoded, "selected": selected})
        if digest(movie) != movie_sha or digest(manifest) != manifest_sha:
            raise ValueError("Source movie or manifest changed during extraction; discard this evidence")
        plan_sha = hashlib.sha256(json.dumps({key: value for key, value in plan.items() if key != "evidence"},
                                            sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()).hexdigest()
        auxiliary = ["manifest_snapshot.json", probe_filename, "selection_filter.ffscript", "commands.json", "ffmpeg_version.txt", "ffmpeg.log", "decode_audit.json"]
        index = {"schema": SCHEMA, "status": "extracted_only", "created_utc": datetime.now(timezone.utc).isoformat(),
                 "scope": "Frame extraction and mapping integrity only; no visual review, playback, listening, uniqueness or aesthetic acceptance decision.",
                 "path_basis": "file paths are relative to this index directory; manifest_artifact.path is relative to the original manifest directory",
                 "source": {"video": relative(movie, out), "video_sha256": movie_sha, "manifest": relative(manifest, out),
                            "manifest_sha256": manifest_sha, "plan_sha256": plan_sha, "source_files_unchanged": True,
                            "width": source_size[0], "height": source_size[1], "fps": str(fps), "total_frames": total,
                            "measurement": probe["measurement"]},
                 "extraction": {"frame_basis": FRAME_BASIS, "method": "Full sequential decode with showinfo before/after select(n), exact PTS correspondence, no input seeking or fps resampling",
                                "render_sha256": movie_sha, "ffmpeg_argv": command, "time_base": str(time_base),
                                "decoded_frames": len(decoded), "selected_frames": len(selected), "max_edge": args.max_edge,
                                "width": size[0], "height": size[1], "full_resolution": full_resolution,
                                "frame_format": "lossless RGB PNG" if full_resolution else "review JPEG",
                                "geometry": "Native decoded dimensions; no resize or crop" if full_resolution else "Uniform downscale rounded to nearest integer dimensions; no crop or upscale",
                                "full_shots": [shot["id"] for shot in shots if shot["full_shot_requested"]], "extra_frames": extras},
                 "shots": shots, "boundaries": boundaries, "frames": records, "sheets": sheets,
                 "files": [{"file": name, "sha256": digest(out / name)} for name in auxiliary]}
        write_json(out / "_index_pending.json", index)
        marker.unlink()
        (out / "_index_pending.json").rename(out / "index.json")
        return index
    except BaseException as exc:
        (out / "index.json").unlink(missing_ok=True)
        write_json(out / "FAILED.json", {"schema": SCHEMA, "status": "failed", "error": str(exc),
                                        "scope": "Incomplete extraction; do not use as completed review evidence"})
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video", type=Path, help="Actual final movie")
    parser.add_argument("manifest", type=Path, help="Manifest for that exact movie")
    parser.add_argument("--out", type=Path, required=True, help="New or empty evidence directory")
    parser.add_argument("--full-shots", default="", help="Comma-separated exact shot IDs; extract every nominal shot frame")
    parser.add_argument("--extra-frames", default="", help="Comma-separated exact zero-based global frame numbers")
    parser.add_argument("--max-edge", type=int, default=960, help="Maximum extracted frame edge in pixels; never upscale (default: 960)")
    parser.add_argument("--full-resolution", action="store_true", help="Export native-size lossless RGB PNG frames for finishing review; overrides --max-edge. Contact sheets remain previews.")
    parser.add_argument("--ffmpeg", help="Native executable path; otherwise FFMPEG_PATH, FFMPEG, then PATH.")
    parser.add_argument("--ffprobe", help="Optional native executable path; otherwise FFPROBE_PATH, FFPROBE, then PATH.")
    args = parser.parse_args()
    try:
        index = extract(args)
    except Exception as exc:
        print(f"Extraction failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"status": index["status"], "index": str(args.out.resolve() / "index.json"),
                      "decoded_frames": index["extraction"]["decoded_frames"], "selected_frames": len(index["frames"]),
                      "sheets": len(index["sheets"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
