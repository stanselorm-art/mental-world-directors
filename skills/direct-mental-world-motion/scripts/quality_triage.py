#!/usr/bin/env python3
"""Warning-only final-movie triage; never an aesthetic or delivery pass.

Every native-size RGB frame is decoded sequentially. Exact timing/geometry and
source integrity are required; semantic claims remain authored declarations.
Missing annotations are unverified, not evidence that no such content exists.
The existing shot-design gate is recorded independently and never weakened.

Collage review concepts adapt rules/AGENTS.md and
skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md
from 99phx/documentary-collage-motion at
c2c32f4f26680fad736008cfea066403c24473c7, Copyright (c) 2026 Paul Dantas, MIT.
Retained notice: third_party/documentary-collage-motion/LICENSE.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading

import numpy as np
from PIL import Image

from asset_manifest import confined_file
from collage_triage import (TailMotion, inspect_layout, load_scene_evidence,
                            motion_findings, public_scene_evidence)
from extract_review_evidence import (CONFIG_RE, FRAME_RE, SAR_RE, SIZE_RE, digest,
                                     extract as extract_review_frames, load_plan,
                                     probe_movie, request_frames)
from media_tools import resolve_tool, tool_command
from quality_metrics import frame_metrics, logo_clearspace, motion_difference, text_contrast
from validate_shot_design import plan_digest, validate as validate_design

SCHEMA = "mental-world-quality-triage/1"
ANNOTATIONS_SCHEMA = "mental-world-quality-annotations/1"
THRESHOLDS = {"near_black_mean_luma": .02, "cut_luma_jump": .25, "near_flat_fraction": .20,
              "structural_motion_difference": .003, "frozen_run_seconds": .5,
              "visual_gap_seconds": 4, "long_information_gap_seconds": 8,
              "match_cut_position_jump_width": .10, "last_shot_fraction": .40}
MAX_JSON_BYTES = 64 * 1024 * 1024
MAX_FRAMES = 2_000_000


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")
    return value


def _hash(value, label):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
        raise ValueError(f"{label} must be a SHA-256 digest")
    return value.lower()


def _frame(value, total, label):
    if type(value) is not int or not 0 <= value < total:
        raise ValueError(f"{label} must be an integer global frame inside the movie")
    return value


def _json(path):
    path = Path(path)
    if path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError("JSON evidence exceeds the 64 MiB input bound")
    raw = path.read_bytes()
    data = json.loads(raw)
    json.dumps(data, allow_nan=False)
    return data, hashlib.sha256(raw).hexdigest()


def _write(path, data):
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def _records(data, name):
    if name not in data:
        return None
    records = data[name]
    if not isinstance(records, list) or len(records) > 100000:
        raise ValueError(f"{name} must be an array of at most 100000 records")
    ids = [item.get("id") if isinstance(item, dict) else None for item in records]
    if name != "motivated_cuts" and (any(not isinstance(value, str) or not value.strip() for value in ids) or len(set(ids)) != len(ids)):
        raise ValueError(f"{name} requires unique nonempty IDs")
    if any(not isinstance(item, dict) for item in records):
        raise ValueError(f"{name} entries must be objects")
    return records


def _fields(record, allowed, label):
    extra = set(record) - set(allowed)
    if extra:
        raise ValueError(f"{label} contains unknown fields: {', '.join(sorted(extra))}")


def _artifact(root, record, artifacts, label, *, absolute=False):
    if not isinstance(record, dict) or not {"path", "sha256"} <= set(record):
        raise ValueError(f"{label} needs path and sha256")
    value = record["path"]
    if absolute and isinstance(value, str) and Path(value).is_absolute():
        try:
            value = Path(value).resolve().relative_to(root.resolve()).as_posix()
        except ValueError as exc:
            raise ValueError(f"{label} must remain inside the annotation directory") from exc
    path = confined_file(root, value, label)
    expected = _hash(record["sha256"], label)
    if digest(path) != expected:
        raise ValueError(f"{label} hash is stale")
    artifacts[str(path)] = expected
    return path


def _transition_sample(sample, *, root, result, movie_hash, total, size, label):
    if not isinstance(sample, dict):
        raise ValueError(f"{label} must be an object")
    _fields(sample, {"frame", "position", "image"}, label)
    frame = _frame(sample.get("frame"), total, label + " frame")
    point = sample.get("position")
    if (not isinstance(point, list) or len(point) != 2 or
        any(type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value < limit
            for value, limit in zip(point, size))):
        raise ValueError(f"{label} position needs finite native-pixel [x,y] inside the frame")
    record = sample.get("image")
    if not isinstance(record, dict):
        raise ValueError(f"{label} needs a final-frame image record")
    _fields(record, {"path", "sha256", "render_sha256"}, label + " image")
    if _hash(record.get("render_sha256"), label + " render_sha256") != movie_hash:
        raise ValueError(f"{label} image belongs to a different movie")
    path = _artifact(root, record, result["artifacts"], label + " image")
    with Image.open(path) as image:
        if image.format != "PNG" or image.mode != "RGB" or image.size != tuple(size):
            raise ValueError(f"{label} image must be a native-size lossless RGB PNG")
    result["frame_samples"].setdefault(frame, set()).add(path)
    return frame


def _transition_annotations(data, *, root, result, movie_hash, plan, size):
    """Validate observations, not desired handoff states from the design ledger."""
    boundaries = {item["id"]: item for item in plan["boundaries"]}
    total = plan["total_frames"]
    for category, operation in (("match_cut_anchors", "foreground_match_cut"), ("passing_motion", "passing")):
        seen = set()
        for item in _records(data, category) or []:
            common = {"id", "boundary_id", "anchor_description"}
            allowed = common | ({"outgoing", "incoming"} if category == "match_cut_anchors" else
                                {"element_id", "owner", "motion_start_frame", "motion_end_frame",
                                 "visible_start_frame", "visible_end_frame", "samples"})
            _fields(item, allowed, category)
            bid = item.get("boundary_id")
            boundary = boundaries.get(bid) if isinstance(bid, str) else None
            if boundary is None or boundary.get("operation") != operation or bid in seen:
                raise ValueError(f"{category} must name unique actual {operation} boundaries")
            seen.add(bid)
            _text(item.get("anchor_description"), category + " anchor_description")
            options = dict(root=root, result=result, movie_hash=movie_hash, total=total, size=size)
            if category == "match_cut_anchors":
                for side, expected in (("outgoing", boundary["cut_frame"] - 1), ("incoming", boundary["cut_frame"])):
                    frame = _transition_sample(item.get(side), label=category + " " + side, **options)
                    if frame != expected:
                        raise ValueError("Match-cut samples must be exactly cut_frame - 1 and cut_frame")
            else:
                _text(item.get("element_id"), "passing element_id")
                if item.get("owner") != boundary["to"]:
                    raise ValueError("Passing motion must belong to the actual incoming shot")
                start, end = item.get("motion_start_frame"), item.get("motion_end_frame")
                if (type(start) is not int or type(end) is not int or
                    not -MAX_FRAMES <= start < end <= total + MAX_FRAMES):
                    raise ValueError("Passing motion needs a bounded half-open global frame interval; handles may lie outside the movie")
                visible_start, visible_end = item.get("visible_start_frame"), item.get("visible_end_frame")
                if (type(visible_start) is not int or type(visible_end) is not int or
                    not 0 <= visible_start <= visible_end <= total):
                    raise ValueError("Passing visibility needs a half-open interval inside the delivered movie; equal endpoints mean never visible")
                samples = item.get("samples")
                if not isinstance(samples, list) or len(samples) > 100000:
                    raise ValueError("Passing samples must be an array of at most 100000 native-frame observations")
                previous = -1
                for sample in samples:
                    frame = _transition_sample(sample, label="passing sample", **options)
                    if not (max(visible_start, boundary["start_frame"]) <= frame <
                            min(visible_end, boundary["end_frame"])) or frame <= previous:
                        raise ValueError("Passing samples must be ordered, unique and inside its visible boundary window")
                    previous = frame


def _annotations(path, movie_hash, canonical_hash, fps, plan, size):
    total = plan["total_frames"]
    result = {"data": {}, "path": None, "sha256": None, "artifacts": {}, "mask_paths": {}, "frame_samples": {}, "sfx": None}
    if path is None:
        return result
    path = Path(path).expanduser().resolve()
    data, sha = _json(path)
    if not isinstance(data, dict) or data.get("schema") != ANNOTATIONS_SCHEMA:
        raise ValueError(f"Annotation schema must be {ANNOTATIONS_SCHEMA}")
    allowed = {"schema", "video_sha256", "plan_sha256", "fps", "total_frames", "intentional_fades", "motivated_cuts",
               "text_regions", "logo_regions", "meaningful_visual_events", "sfx_events", "sfx_cues",
               "match_cut_anchors", "passing_motion", "dramatic_holds"}
    _fields(data, allowed, "Annotations")
    if _hash(data.get("video_sha256"), "video_sha256") != movie_hash or _hash(data.get("plan_sha256"), "plan_sha256") != canonical_hash:
        raise ValueError("Annotations are stale: movie SHA or canonical plan digest does not match")
    try:
        annotation_fps = Fraction(str(data.get("fps")))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("Annotation fps must be the exact project rate") from exc
    if annotation_fps != fps or type(data.get("total_frames")) is not int or data["total_frames"] != total:
        raise ValueError("Annotation FPS/count differs from the exact movie plan")
    shots = {shot["id"]: shot for shot in plan["shots"]}
    boundaries = {item["id"]: item for item in plan["boundaries"]}
    for hold in _records(data, "dramatic_holds") or []:
        _fields(hold, {"id", "shot_id", "start_frame", "end_frame", "reason"}, "dramatic hold")
        shot = shots.get(hold.get("shot_id"))
        start, end = hold.get("start_frame"), hold.get("end_frame")
        if (shot is None or type(start) is not int or type(end) is not int or
                not shot["start_frame"] <= start < end <= shot["end_frame"]):
            raise ValueError("Dramatic hold must use a nonempty half-open interval inside its actual shot")
        _text(hold.get("reason"), "Specific dramatic-hold reason")
    _transition_annotations(data, root=path.parent, result=result, movie_hash=movie_hash, plan=plan, size=size)
    for fade in _records(data, "intentional_fades") or []:
        _fields(fade, {"id", "start_frame", "end_frame", "reason"}, "intentional fade")
        start, end = fade.get("start_frame"), fade.get("end_frame")
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= total:
            raise ValueError("Intentional fade needs an in-range half-open frame interval")
        _text(fade.get("reason"), "intentional fade reason")
    seen_boundaries = set()
    for cut in _records(data, "motivated_cuts") or []:
        _fields(cut, {"boundary_id", "reason"}, "motivated cut")
        bid = cut.get("boundary_id")
        if not isinstance(bid, str) or bid not in boundaries or bid in seen_boundaries:
            raise ValueError("Motivated cuts must reference unique actual boundary IDs")
        seen_boundaries.add(bid)
        _text(cut.get("reason"), "luminance-jump motivation")
    for event in _records(data, "meaningful_visual_events") or []:
        _fields(event, {"id", "shot_id", "frame", "new_information"}, "meaningful visual event")
        frame = _frame(event.get("frame"), total, "meaningful visual event frame")
        shot = shots.get(event.get("shot_id"))
        if shot is None or not shot["start_frame"] <= frame < shot["end_frame"]:
            raise ValueError("Meaningful event must belong to its actual declared shot")
        _text(event.get("new_information"), "Literal new_information; cosmetic grain/drift is not a meaningful event")
    artifacts, masks = result["artifacts"], result["mask_paths"]
    for item in _records(data, "text_regions") or []:
        _fields(item, {"id", "frame", "region", "text_size", "foreground_mask", "background_mask", "ink_rgb"}, "text region")
        _frame(item.get("frame"), total, "text frame")
        region = item.get("region")
        if (not isinstance(region, list) or len(region) != 4 or any(type(value) is not int for value in region) or
            not (region[0] >= 0 and region[1] >= 0 and region[2] > 0 and region[3] > 0 and
                 region[0] + region[2] <= size[0] and region[1] + region[3] <= size[1])):
            raise ValueError("Text region must be an integer native-pixel [x,y,width,height] inside the frame")
        if item.get("text_size") not in {"body", "large"}:
            raise ValueError("text_size must be body or large; large is a declaration to review")
        for key in ("foreground_mask", "background_mask"):
            if key in item:
                masks[(item["id"], key)] = _artifact(path.parent, item[key], artifacts, "text " + key)
    for item in _records(data, "logo_regions") or []:
        _fields(item, {"id", "frame", "box", "clearspace", "obstacles", "obstacles_complete"}, "logo region")
        _frame(item.get("frame"), total, "logo frame")
        if "obstacles_complete" in item and type(item["obstacles_complete"]) is not bool:
            raise ValueError("obstacles_complete must be boolean when supplied")
    if "sfx_events" in data and "sfx_cues" in data:
        raise ValueError("Supply sfx_events or sfx_cues, not two competing event inventories")
    if "sfx_events" in data:
        events = _records(data, "sfx_events")
        for item in events:
            _fields(item, {"id", "frame", "category", "visual_id", "purpose", "discrete_event"}, "SFX event")
            _frame(item.get("frame"), total, "SFX event frame")
            for key in ("category", "visual_id", "purpose"):
                _text(item.get(key), "SFX " + key)
            if type(item.get("discrete_event")) is not bool:
                raise ValueError("Each SFX record must explicitly distinguish a discrete event from an ambience bed")
        result["sfx"] = {"status": "authored_declared", "basis": "Hash-bound authored annotations, not audio event detection",
                         "events": deepcopy(events), "discrete_events": sum(item["discrete_event"] for item in events),
                         "ambience_beds_excluded": sum(not item["discrete_event"] for item in events)}
    elif "sfx_cues" in data:
        cue_path = _artifact(path.parent, data["sfx_cues"], artifacts, "SFX cues")
        cues, _ = _json(cue_path)
        expected_samples = -(-(Fraction(total * 48000, 1) / fps).numerator // (Fraction(total * 48000, 1) / fps).denominator)
        if (not isinstance(cues, dict) or cues.get("schema") != "mental-world-sfx-cues/1" or
            Fraction(str(cues.get("fps"))) != fps or cues.get("total_frames") != total or
            cues.get("sample_rate") != 48000 or cues.get("sample_count") != expected_samples):
            raise ValueError("SFX cues must match the exact picture grid and 48k sample coverage")
        events = _records(cues, "events")
        if events is None:
            raise ValueError("SFX cue file has no explicit event inventory")
        for event in events:
            start, end = event.get("start_sample"), event.get("end_sample_exclusive")
            if type(start) is not int or type(end) is not int or not 0 <= start < end <= expected_samples:
                raise ValueError("SFX cue has an invalid retained sample range")
            _text(event.get("category"), "SFX category")
        files = cues.get("files")
        if not isinstance(files, dict) or not {"sfx", "sub", "ambience"} <= set(files):
            raise ValueError("SFX cue report must bind its actual three audio buses")
        for name in ("sfx", "sub", "ambience"):
            _artifact(path.parent, files[name], artifacts, name + " audio bus", absolute=True)
        result["sfx"] = {"status": "authored_cues_hash_verified", "basis": "SFX-kit cue and bus hashes, not decoded-movie audio-event detection",
                         "events": [{"id": item["id"], "category": item["category"], "start_sample": item["start_sample"]} for item in events],
                         "discrete_events": sum(item["category"] != "room_tone" for item in events),
                         "ambience_beds_excluded": sum(item["category"] == "room_tone" for item in events),
                         "cue_file": str(cue_path)}
    result.update(data=data, path=path, sha256=sha)
    return result


class _DecodeAudit:
    """Streaming equivalent of the existing extractor's exact PTS checks."""
    def __init__(self, fps, total, size):
        self.fps, self.total, self.size = fps, total, size
        self.time_base = self.rate = self.first_pts = self.last_pts = None
        self.count, self.error = 0, None
        self.color_transfers = set()

    def observe(self, line, journal):
        if "showinfo@triage" not in line:
            return
        transfer = re.search(r"\bcolor_trc:([^\s]+)", line)
        if transfer:
            self.color_transfers.add(transfer.group(1))
        config = CONFIG_RE.search(line)
        if config:
            base, rate = map(Fraction, config.groups())
            if base <= 0 or rate != self.fps:
                raise ValueError("Decoded time base or frame rate differs from the exact manifest FPS")
            if self.time_base is not None and (base != self.time_base or rate != self.rate):
                raise ValueError("Decoded video changes its time base or frame rate")
            self.time_base, self.rate = base, rate
        match = FRAME_RE.search(line)
        if not match:
            return
        if self.time_base is None:
            raise ValueError("Decoded frame precedes its time-base configuration")
        n, pts = int(match.group(1)), int(match.group(2))
        if n != self.count or n >= self.total:
            raise ValueError("Decoded sequence/count differs from the exact zero-based movie plan")
        size, sar = SIZE_RE.search(line), SAR_RE.search(line)
        if size is None or tuple(map(int, size.groups())) != self.size:
            raise ValueError("Decoded frame dimensions differ from the native source")
        if sar is None or sar.groups() not in {("1", "1"), ("0", "1")}:
            raise ValueError("Decoded frame SAR is missing or non-square")
        if self.first_pts is None:
            self.first_pts = pts
        tolerance = min(self.time_base + Fraction(1, 1000000), Fraction(1, 2) / self.fps)
        if abs((pts - self.first_pts) * self.time_base - Fraction(n, 1) / self.fps) > tolerance:
            raise ValueError(f"Frame {n} is not on the required constant-FPS timeline")
        if self.last_pts is not None and pts <= self.last_pts:
            raise ValueError("Decoded PTS is not strictly increasing")
        journal.write(json.dumps({"frame": n, "pts": pts, "pts_time_reported": match.group(3)}, separators=(",", ":")) + "\n")
        self.last_pts, self.count = pts, self.count + 1

    def finish(self, payload_frames):
        if self.error:
            raise ValueError(self.error)
        if self.count != self.total or payload_frames != self.total:
            raise ValueError(f"Actually decoded {payload_frames} RGB frames and {self.count} timestamp records; manifest requires {self.total}")
        if self.time_base is None or self.rate != self.fps:
            raise ValueError("Missing exact decoded FPS/time-base evidence")
        return {"decoded_frames": payload_frames, "pts_records": self.count,
                "time_base": str(self.time_base), "frame_rate": str(self.rate),
                "first_pts": self.first_pts, "last_pts": self.last_pts,
                "every_pts_checked": True, "square_pixel_geometry_checked": True,
                "observed_color_transfers": sorted(self.color_transfers),
                "pts_tolerance_seconds": str(min(self.time_base + Fraction(1, 1000000), Fraction(1, 2) / self.fps))}


def _mask(path, frame_size, region):
    with Image.open(path) as image:
        allowed = {tuple(frame_size)}
        if isinstance(region, (list, tuple)) and len(region) == 4 and all(type(v) is int for v in region):
            allowed.add(tuple(region[2:]))
        if image.size not in allowed:
            raise ValueError("Text mask dimensions must match the native frame or its exact declared region")
        image.load()
        if image.mode == "RGBA":
            return np.asarray(image.getchannel("A"))
        if image.mode in {"1", "L", "I", "F"}:
            return np.asarray(image).copy()
        raise ValueError("Text masks must be coverage images (L/1/I/F or RGBA alpha), not an RGB screenshot")


def _color_assumption(probe, decoded):
    transfers = set(decoded.get("observed_color_transfers", []))
    stream = probe.get("streams", [{}])[0]
    if stream.get("color_transfer"):
        transfers.add(stream["color_transfer"])
    known = transfers - {"unknown", "unspecified", "reserved", "N/A"}
    supported = {"bt709", "iec61966-2-1", "gamma22", "gamma28", "smpte170m", "smpte240m"}
    unsupported = sorted(known - supported)
    return {"status": "unsupported_transfer" if unsupported else "sdr_srgb_assumption" if known else "untagged_assumed_srgb",
            "observed_transfers": sorted(transfers), "unsupported_transfers": unsupported,
            "text_contrast_usable": not unsupported,
            "assumption": "Native FFmpeg RGB24 samples are interpreted as SDR sRGB for local contrast. No tone mapping or transfer conversion is silently applied.",
            "limit": "This is not a calibrated display/HDR contrast measurement. Untagged or supported SDR video still relies on the stated sRGB interpretation."}


def _gap(frames, total, fps):
    marks = sorted({0, total, *frames})
    start, end = max(zip(marks, marks[1:]), key=lambda pair: pair[1] - pair[0])
    return {"start_frame": start, "end_frame_exclusive": end, "duration_seconds": float(Fraction(end - start, 1) / fps)}


def _analyse(runner, plan, fps, size, annotation, timeout, stage):
    total, width, height = plan["total_frames"], *size
    data = annotation["data"]
    fade_ranges = []
    for start, end in sorted((item["start_frame"], item["end_frame"]) for item in data.get("intentional_fades", [])):
        if fade_ranges and start <= fade_ranges[-1][1]:
            fade_ranges[-1] = (fade_ranges[-1][0], max(end, fade_ranges[-1][1]))
        else: fade_ranges.append((start, end))
    texts, logos = defaultdict(list), defaultdict(list)
    for item in data.get("text_regions", []): texts[item["frame"]].append(item)
    for item in data.get("logo_regions", []): logos[item["frame"]].append(item)
    summaries = [{"id": shot["id"], "start_frame": shot["start_frame"], "end_frame_exclusive": shot["end_frame"],
                  "frame_count": 0, "luma_sum": 0., "nonfade_luma_sum": 0., "nonfade_frames": 0,
                  "flat_sum": 0., "identical_pairs": 0, "stationary_pairs": 0,
                  "frozen_runs": [], "longest_frozen_seconds": 0.} for shot in plan["shots"]]
    tails = [TailMotion(shot, fps, THRESHOLDS["structural_motion_difference"]) for shot in plan["shots"]]
    boundaries = {item["cut_frame"]: item for item in plan["boundaries"]}
    cuts, text_results, logo_results = [], [], []
    audit = _DecodeAudit(fps, total, size)
    process = subprocess.Popen(runner, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, shell=False)
    assert process.stdout is not None and process.stderr is not None
    timed_out = threading.Event()
    def expire():
        timed_out.set()
        try: process.kill()
        except OSError: pass
    timer = threading.Timer(timeout, expire)
    timer.daemon = True
    def read_stderr():
        try:
            with (stage / "ffmpeg.log").open("w", encoding="utf-8") as log, (stage / "decode_pts.jsonl").open("w", encoding="utf-8") as journal:
                for raw in iter(lambda: process.stderr.readline(131072), b""):
                    line = raw.decode("utf-8", "replace")
                    log.write(line)
                    audit.observe(line, journal)
        except BaseException as exc:
            audit.error = str(exc)
            try: process.kill()
            except OSError: pass
    stderr_thread = threading.Thread(target=read_stderr, daemon=True)
    stderr_thread.start(); timer.start()
    previous = anchor = None
    shot_index, count, run_start, global_run_start, fade_index = 0, 0, 0, 0, 0
    longest_motion_gap = {"start_frame": 0, "end_frame_exclusive": 0, "duration_seconds": 0.}
    last_luma = None
    threshold = THRESHOLDS["structural_motion_difference"]
    metric_description = None
    def end_run(summary, start, end):
        seconds = float(Fraction(end - start, 1) / fps)
        summary["longest_frozen_seconds"] = max(summary["longest_frozen_seconds"], seconds)
        if end - start >= 2 and seconds >= THRESHOLDS["frozen_run_seconds"]:
            summary["frozen_runs"].append({"start_frame": start, "end_frame_exclusive": end, "duration_seconds": seconds})
    def end_global(start, end):
        nonlocal longest_motion_gap
        seconds = float(Fraction(end - start, 1) / fps)
        if seconds > longest_motion_gap["duration_seconds"]:
            longest_motion_gap = {"start_frame": start, "end_frame_exclusive": end, "duration_seconds": seconds}
    try:
        with (stage / "frame_metrics.jsonl").open("w", encoding="utf-8") as journal:
            while True:
                raw = process.stdout.read(width * height * 3)
                if not raw:
                    break
                if len(raw) != width * height * 3:
                    if audit.error: raise ValueError(audit.error)
                    if timed_out.is_set(): raise ValueError(f"Full movie triage exceeded its {timeout:g}-second decode/analysis timeout")
                    raise ValueError("Decoder ended inside a native RGB frame")
                if count >= total:
                    raise ValueError("Decoded movie has more frames than the exact shot plan")
                rgb = np.frombuffer(raw, np.uint8).reshape(height, width, 3)
                for sample_path in annotation["frame_samples"].get(count, ()):
                    with Image.open(sample_path) as sample_image:
                        if not np.array_equal(np.asarray(sample_image), rgb):
                            raise ValueError(f"Transition sample does not match decoded final-movie frame {count}: {sample_path.name}")
                if count == plan["shots"][shot_index]["end_frame"]:
                    end_run(summaries[shot_index], run_start, count)
                    summaries[shot_index]["tail_motion"] = tails[shot_index].result()
                    shot_index += 1; run_start = count
                summary = summaries[shot_index]
                metric = frame_metrics(rgb)
                if metric_description is None:
                    metric_description = {key: metric[key] for key in ("method", "luminance_domain", "thresholds", "limitations") if key in metric}
                luma, flat = float(metric["mean_luminance"]), float(metric["near_flat_fraction"])
                if not (math.isfinite(luma) and math.isfinite(flat) and 0 <= luma <= 1 and 0 <= flat <= 1):
                    raise ValueError("Pixel metrics returned invalid normalized values")
                while fade_index < len(fade_ranges) and count >= fade_ranges[fade_index][1]:
                    fade_index += 1
                faded = fade_index < len(fade_ranges) and fade_ranges[fade_index][0] <= count < fade_ranges[fade_index][1]
                summary["frame_count"] += 1; summary["luma_sum"] += luma; summary["flat_sum"] += flat
                if not faded:
                    summary["nonfade_frames"] += 1; summary["nonfade_luma_sum"] += luma
                difference = anchor_difference = None
                stationary = False
                identical = previous is not None and np.array_equal(previous, rgb)
                if previous is not None:
                    difference = motion_difference(previous, rgb)
                    anchor_difference = motion_difference(anchor, rgb) if difference <= threshold else difference
                    stationary = difference <= threshold and anchor_difference <= threshold
                    if count > summary["start_frame"]:
                        summary["identical_pairs"] += int(identical)
                        summary["stationary_pairs"] += int(stationary)
                    if not stationary:
                        end_global(global_run_start, count); global_run_start = count
                        if count > summary["start_frame"]: end_run(summary, run_start, count)
                        run_start, anchor = count, rgb
                else:
                    anchor = rgb
                tail_sample = tails[shot_index].observe(count, rgb, identical)
                if count in boundaries:
                    boundary = boundaries[count]
                    cuts.append({"boundary_id": boundary["id"], "cut_frame": count, "before_frame": count - 1,
                                 "before_mean_luma": last_luma, "after_mean_luma": luma,
                                 "absolute_luma_jump": abs(luma - last_luma)})
                for item in texts.get(count, []):
                    options = {key: item[key] for key in ("region", "text_size", "ink_rgb") if key in item}
                    for key in ("foreground_mask", "background_mask"):
                        if (item["id"], key) in annotation["mask_paths"]:
                            options[key] = _mask(annotation["mask_paths"][(item["id"], key)], size, item.get("region"))
                    measured = text_contrast(rgb, **options)
                    text_results.append({"id": item["id"], "frame": count, "declared_region": item.get("region"), **measured})
                for item in logos.get(count, []):
                    if item.get("obstacles_complete") is not True:
                        measured = {"status": "unverified", "reason": "Complete obstacle geometry was not declared; missing obstacles are not assumed absent"}
                    else:
                        measured = logo_clearspace(item.get("box"), clearspace=item.get("clearspace"), obstacles=item.get("obstacles"), frame_size=size)
                    logo_results.append({"id": item["id"], "frame": count, "basis": "Declared geometry; no pixel logo/obstacle detector", **measured})
                journal.write(json.dumps({"frame": count, "shot_id": summary["id"], "mean_luminance": luma,
                    "near_flat_fraction": flat, "documented_fade_frame": faded, "motion_difference": difference,
                    "anchor_difference": anchor_difference, "structurally_stationary": stationary,
                    "tail_motion": tail_sample}, separators=(",", ":"), allow_nan=False) + "\n")
                previous, last_luma, count = rgb, luma, count + 1
        return_code = process.wait(timeout=10)
        stderr_thread.join(timeout=10)
        if timed_out.is_set(): raise ValueError(f"Full movie triage exceeded its {timeout:g}-second decode/analysis timeout")
        if stderr_thread.is_alive(): raise ValueError("Decoder log reader did not terminate")
        if audit.error: raise ValueError(audit.error)
        if return_code: raise ValueError(f"FFmpeg failed with exit status {return_code}; inspect the retained log")
        decoded = audit.finish(count)
        decoded["transition_frame_images_verified"] = sum(len(paths) for paths in annotation["frame_samples"].values())
        end_run(summaries[shot_index], run_start, count); end_global(global_run_start, count)
    finally:
        timer.cancel()
        if process.poll() is None:
            process.kill(); process.wait(timeout=10)
        process.stdout.close(); process.stderr.close()
        stderr_thread.join(timeout=10)
    for summary, tail in zip(summaries, tails):
        summary["mean_luminance"] = summary.pop("luma_sum") / summary["frame_count"]
        summary["mean_near_flat_fraction"] = summary.pop("flat_sum") / summary["frame_count"]
        summary["mean_luminance_outside_documented_fades"] = summary.pop("nonfade_luma_sum") / summary["nonfade_frames"] if summary["nonfade_frames"] else None
        summary["tail_motion"] = tail.result()
    return {"decode": decoded, "shots": summaries, "cuts": cuts, "text_results": text_results,
            "logo_results": logo_results, "longest_measured_motion_gap": longest_motion_gap,
            "pixel_method": metric_description}


def _transition_findings(data, plan, width):
    """Triage annotated final-frame positions; never infer hero identity or beauty."""
    scopes, warnings = {}, []
    for category, operation in (("match_cut_anchors", "foreground_match_cut"), ("passing_motion", "passing")):
        expected = {item["id"]: item for item in plan["boundaries"] if item.get("operation") == operation}
        observations = {item["boundary_id"]: item for item in data.get(category, [])}
        missing = sorted(set(expected) - set(observations))
        measurements = []
        for bid, item in observations.items():
            boundary = expected[bid]
            measurement = {"id": item["id"], "boundary_id": bid, "anchor_description": item["anchor_description"],
                           "basis": "Annotated positions on pixel-verified final frames; no automatic hero/element detection"}
            if category == "match_cut_anchors":
                distance = math.dist(item["outgoing"]["position"], item["incoming"]["position"])
                threshold = THRESHOLDS["match_cut_position_jump_width"]
                above = distance > threshold * width
                measurement.update(status="annotated_only", outgoing=item["outgoing"], incoming=item["incoming"],
                                   distance_pixels=distance, distance_frame_widths=distance / width,
                                   threshold_frame_widths=threshold, jump_above_threshold=above)
                if above:
                    warnings.append({"code": "match_cut_anchor_jump", "boundary_id": bid,
                                     "message": "Annotated hero/anchor position jumps by more than 10% of frame width across a foreground match cut",
                                     "distance_pixels": distance, "distance_frame_widths": distance / width,
                                     "threshold_frame_widths": threshold})
            else:
                measurement["basis"] = "Authored motion/visibility intervals; any supplied sample pixels are verified against the final movie; no automatic element detection"
                start = max(0, boundary["start_frame"], item["motion_start_frame"], item["visible_start_frame"])
                end = min(plan["total_frames"], boundary["end_frame"], item["motion_end_frame"], item["visible_end_frame"])
                count = max(0, end - start)
                samples = [sample for sample in item["samples"] if start <= sample["frame"] < end]
                displacement = max((math.dist(samples[0]["position"], sample["position"]) for sample in samples[1:]), default=0)
                observed = len(samples) >= 2 and displacement > 0
                measurement.update(status="annotated_only" if observed or not count else "unverified",
                                   element_id=item["element_id"], owner=item["owner"],
                                   motion_interval=[item["motion_start_frame"], item["motion_end_frame"]],
                                   visible_interval=[item["visible_start_frame"], item["visible_end_frame"]],
                                   boundary_interval=[boundary["start_frame"], boundary["end_frame"]],
                                   overlap_interval=[start, end] if count else None, overlap_frames=count,
                                   samples_in_overlap=samples, annotated_displacement_pixels=displacement,
                                   visible_motion_observed=observed)
                if not count:
                    warnings.append({"code": "passing_motion_outside_visible_boundary", "boundary_id": bid,
                                     "message": "Passing-element motion has no overlap with its delivered visible boundary window; render handles do not count"})
                elif not observed:
                    warnings.append({"code": "passing_motion_not_observed", "boundary_id": bid,
                                     "message": "Declared passing overlap lacks two differing annotated positions on final frames inside that overlap; inspect additional frames or correct the move"})
            measurements.append(measurement)
        scopes[category] = {
            "status": "not_applicable" if not expected else "unverified" if missing or any(
                item["status"] == "unverified" for item in measurements) else "annotated_only",
            "expected_boundary_ids": list(expected), "missing_boundary_ids": missing, "measurements": measurements,
            "scope": "Only annotated final-frame positions/visibility are assessed. Missing observations are unverified; thresholds never waive the existing exact handoff or visual-review gates."}
    return scopes, warnings


def _findings(result, annotation, plan, fps, design_gate, size, layout=None):
    data, warnings = annotation["data"], []
    def warn(code, message, **details): warnings.append({"code": code, "message": message, **details})
    if result["color_assumption"]["status"] == "unsupported_transfer":
        warn("unsupported_color_transfer", "Known HDR/unsupported transfer prevents sRGB text-contrast interpretation; picture statistics describe encoded samples, not display appearance", transfers=result["color_assumption"]["unsupported_transfers"])
    if design_gate["status"] != "valid":
        warn("existing_design_gate_failed", "Existing shot-design plan gate remains failed; pixel metrics do not override it", errors=design_gate["errors"])
    for shot in result["shots"]:
        luma = shot["mean_luminance_outside_documented_fades"]
        if luma is not None and luma < THRESHOLDS["near_black_mean_luma"]:
            warn("near_black_shot", "Mean picture luma is near black outside declared fade frames; inspect legibility and intent", shot_id=shot["id"], measured=luma)
        if shot["mean_near_flat_fraction"] > THRESHOLDS["near_flat_fraction"]:
            warn("near_flat_area", "Substantial near-flat area needs contextual visual review; this does not prove missing design", shot_id=shot["id"], fraction=shot["mean_near_flat_fraction"])
        if shot["frozen_runs"]:
            warn("structurally_frozen_run", "Coarse structural content remains still despite possible grain; inspect whether a held frame is purposeful", shot_id=shot["id"], runs=shot["frozen_runs"])
    motivations = {item["boundary_id"]: item["reason"] for item in data.get("motivated_cuts", [])}
    for cut in result["cuts"]:
        cut["declared_motivation"] = motivations.get(cut["boundary_id"])
        cut["motivation_status"] = "authored_declared" if cut["declared_motivation"] else "unverified" if "motivated_cuts" not in data else "none_declared"
        cut["jump_above_threshold"] = cut["absolute_luma_jump"] > THRESHOLDS["cut_luma_jump"]
        if cut["jump_above_threshold"] and not cut["declared_motivation"]:
            warn("cut_luminance_jump", "Cut luma changes by more than 25% without a specific authored motivation", boundary_id=cut["boundary_id"], measured=cut["absolute_luma_jump"])
    for item in result["text_results"]:
        if item.get("below_threshold"):
            warn("text_contrast", "Annotated local text contrast is below its unrounded threshold; inspect the actual copy/background", id=item["id"], frame=item["frame"], ratio=item.get("ratio"), threshold=item.get("threshold"))
    for item in result["logo_results"]:
        if item.get("violation"):
            warn("logo_clearspace", "Declared logo clear-space geometry intersects an obstacle or frame edge", id=item["id"], frame=item["frame"], violations=item.get("violations"))
    if "meaningful_visual_events" in data:
        events = data["meaningful_visual_events"]
        meaningful = {"status": "authored_declared", "events": events,
                      "longest_gap": _gap([item["frame"] for item in events], plan["total_frames"], fps),
                      "scope": "Declared new-information landmarks, not automatic semantic interpretation of the film"}
        if meaningful["longest_gap"]["duration_seconds"] > THRESHOLDS["visual_gap_seconds"]:
            warn("authored_information_gap", "Declared meaningful information changes have a gap above four seconds", **meaningful["longest_gap"])
        if meaningful["longest_gap"]["duration_seconds"] > THRESHOLDS["long_information_gap_seconds"]:
            warn("long_information_gap", "Declared information gap exceeds eight seconds; inspect the narrative and new information", **meaningful["longest_gap"])
    else:
        meaningful = {"status": "unverified", "reason": "No meaningful visual-event inventory supplied; motion/grain cannot substitute for new information"}
    if result["longest_measured_motion_gap"]["duration_seconds"] > THRESHOLDS["visual_gap_seconds"]:
        warn("measured_motion_gap", "Coarse structural content has a measured gap above four seconds; intentional holds require review", **result["longest_measured_motion_gap"])
    sfx = annotation["sfx"]
    if sfx is None:
        sfx = {"status": "unverified", "reason": "No sound-event inventory supplied; the movie soundtrack was not searched for effects"}
    else:
        sfx = deepcopy(sfx)
        seconds = float(Fraction(plan["total_frames"], 1) / fps)
        sfx["events_per_minute"] = sfx["discrete_events"] * 60 / seconds
        sfx["movie_duration_seconds"] = seconds
        if not sfx["discrete_events"]:
            warn("no_discrete_sfx_declared", "No discrete sound effects are declared; ambience beds do not establish SFX event coverage")
    scopes = {}
    for category, measurements in (("text_regions", result["text_results"]), ("logo_regions", result["logo_results"])):
        scopes[category] = {"status": "unverified" if category not in data else "author_declares_none" if not data[category] else "annotated_only",
                            "measurements": measurements,
                            "scope": "Only supplied records are assessed; unannotated content is not searched or certified"}
    scopes["intentional_fades"] = {"status": "authored_declared" if "intentional_fades" in data else "unverified",
                                    "records": data.get("intentional_fades"), "scope": "Only explicit half-open fade intervals suppress near-black warnings"}
    transition_scopes, transition_warnings = _transition_findings(data, plan, size[0])
    scopes.update(transition_scopes)
    warnings.extend(transition_warnings)
    warnings.extend(motion_findings(result["shots"], data.get("dramatic_holds", []), fps=fps,
                                   flat_threshold=THRESHOLDS["near_flat_fraction"],
                                   long_hold_seconds=THRESHOLDS["visual_gap_seconds"]))
    scopes["dramatic_holds"] = {"status": "authored_declared" if "dramatic_holds" in data else "unverified",
                                "records": data.get("dramatic_holds"),
                                "scope": "Whole-shot intent on exact bounded intervals. A complete tail interval may suppress only its new static-tail warning; existing motion/review gates remain unchanged."}
    if layout is not None:
        scopes["collage_layout"] = {key: value for key, value in layout.items() if key != "warnings"}
        warnings.extend(layout["warnings"])
    return warnings, meaningful, sfx, scopes


def _review_identity(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Review evidence directory was replaced or is not a regular directory")
    stat = directory.stat()
    return stat.st_dev, stat.st_ino


def _checked_review_index(directory, identity, extracted, video, manifest, plan, fps,
                          size, video_hash, manifest_hash, canonical_hash):
    """Check the published extractor index and every referenced local artifact."""
    if _review_identity(directory) != identity:
        raise ValueError("Review evidence directory changed during extraction")
    index_path = confined_file(directory, "index.json", "review index")
    index, index_hash = _json(index_path)
    if index != extracted or index.get("schema") != "mental-world-review-extraction/1" or index.get("status") != "extracted_only":
        raise ValueError("Review index changed or does not describe completed extraction only")
    source = index.get("source", {})
    expected_source = {"video": Path(os.path.relpath(video, directory)).as_posix(), "video_sha256": video_hash,
                       "manifest": Path(os.path.relpath(manifest, directory)).as_posix(), "manifest_sha256": manifest_hash,
                       "plan_sha256": canonical_hash, "source_files_unchanged": True,
                       "width": size[0], "height": size[1], "fps": str(fps), "total_frames": plan["total_frames"]}
    if any(source.get(key) != value for key, value in expected_source.items()):
        raise ValueError("Review index is not bound to the exact triaged movie and shot-design ledger")
    requests, _, expected_shots, expected_boundaries = request_frames(plan, set(), [])
    extraction = index.get("extraction", {})
    expected_extraction = {"render_sha256": video_hash, "decoded_frames": plan["total_frames"],
                           "selected_frames": len(requests), "width": size[0], "height": size[1],
                           "full_resolution": True, "frame_format": "lossless RGB PNG", "full_shots": [], "extra_frames": []}
    if any(extraction.get(key) != value for key, value in expected_extraction.items()):
        raise ValueError("Review extraction must preserve native geometry and the complete requested frame set")
    frames = index.get("frames", [])
    if [record.get("frame") for record in frames] != requests:
        raise ValueError("Review frame coverage differs from shot samples and complete boundary windows")
    files = {}
    for category in ("frames", "sheets", "files"):
        for record in index.get(category, []):
            name = record.get("file")
            path = confined_file(directory, name, "review artifact")
            if name in files or digest(path) != _hash(record.get("sha256"), "review artifact sha256"):
                raise ValueError("Review artifact is duplicated or its hash changed")
            files[name] = path
    by_frame = {record["frame"]: record for record in frames}
    for record in frames:
        path = files[record["file"]]
        if path.suffix != ".png" or (record.get("width"), record.get("height")) != size or record.get("bytes") != path.stat().st_size:
            raise ValueError("Review frame must be a native-size lossless PNG with matching byte count")
        with Image.open(path) as picture:
            if picture.size != size or picture.format != "PNG":
                raise ValueError("Review frame dimensions or encoding changed")
            picture.verify()
        expected_artifact = {"path": Path(os.path.relpath(path, manifest.parent)).as_posix(),
                             "sha256": record["sha256"], "render_sha256": video_hash, "frame": record["frame"]}
        if record.get("manifest_artifact") != expected_artifact:
            raise ValueError("Review manifest artifact path or source hash is stale")
    sheets = {record["file"]: record for record in index.get("sheets", [])}
    required_kinds = {"shot_samples", "global_overview"} | ({"boundary_samples"} if expected_boundaries else set())
    if not required_kinds <= {record.get("kind") for record in sheets.values()}:
        raise ValueError("Review contact sheets are incomplete")
    for sheet in sheets.values():
        for cell in sheet.get("cells", []):
            if cell.get("frame") not in by_frame or cell.get("file") != by_frame[cell["frame"]]["file"]:
                raise ValueError("Review contact sheet refers to an unbound frame")
    for expected in expected_shots:
        for state in expected["states"]:
            state["file"] = by_frame[state["frame"]]["file"]
    for key, expected_rows in (("shots", expected_shots), ("boundaries", expected_boundaries)):
        actual_rows = index.get(key, [])
        if len(actual_rows) != len(expected_rows):
            raise ValueError("Review shot/boundary coverage changed")
        for actual, expected in zip(actual_rows, expected_rows):
            if actual.get("contact_sheet") not in sheets or {key: value for key, value in actual.items() if key != "contact_sheet"} != expected:
                raise ValueError("Review shot samples or boundary windows disagree with the ledger")
    required_files = {"manifest_snapshot.json", "selection_filter.ffscript", "commands.json", "ffmpeg_version.txt", "ffmpeg.log", "decode_audit.json"}
    auxiliary = {record["file"] for record in index.get("files", [])}
    if not required_files <= auxiliary or not {"ffprobe.json", "ffmpeg_probe.json"} & auxiliary:
        raise ValueError("Review extraction lacks its probe or decode records")
    if digest(files["manifest_snapshot.json"]) != manifest_hash:
        raise ValueError("Review manifest snapshot changed")
    if _review_identity(directory) != identity or digest(index_path) != index_hash:
        raise ValueError("Review evidence changed during validation")
    return {"status": "extracted_only", "index": directory.name + "/index.json", "index_sha256": index_hash,
            "video_sha256": video_hash, "manifest_sha256": manifest_hash, "plan_sha256": canonical_hash,
            "native_resolution": True, "frame_format": "lossless RGB PNG", "extracted_frames": len(frames),
            "shots": len(expected_shots), "complete_boundary_windows": len(expected_boundaries), "contact_sheets": len(sheets),
            "scope": "Index and artifact integrity only; native frames require visual review, and sound requires listening. No artistic pass.",
            "timeout_scope": "The triage timeout covers its RGB analysis; the optional existing extractor has no wall-clock timeout."}


def quality_triage(video, manifest, output, *, annotations=None, ffmpeg=None, ffprobe=None,
                   timeout=600, max_pixels=16777216, review_evidence=False,
                   scene=None, render_manifest=None, encode_report=None, motion_plan=None):
    """Return a warning-only report and publish it plus its auditable sidecar."""
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or not 0 < timeout <= 86400:
        raise ValueError("timeout must be positive, finite and at most 86400 seconds")
    if type(max_pixels) is not int or not 0 < max_pixels <= 100000000:
        raise ValueError("max_pixels must be a positive integer at most 100000000")
    if type(review_evidence) is not bool:
        raise ValueError("review_evidence must be a boolean")
    video, manifest = Path(video).expanduser().resolve(), Path(manifest).expanduser().resolve()
    output = Path(output).expanduser().absolute()
    sidecar = output.with_suffix(".triage")
    review_dir = output.with_suffix(".review") if review_evidence else None
    review_identity = None
    published = False
    if review_dir is not None and (review_dir == output or review_dir.exists() or review_dir.is_symlink()):
        raise ValueError("Review evidence output must be a new .review directory distinct from the report")
    if output.exists() or output.is_symlink() or sidecar.exists() or sidecar.is_symlink():
        raise ValueError("Report or sidecar already exists; choose a new output path to preserve existing work")
    if output == sidecar:
        raise ValueError("Output report needs a filename distinct from its .triage sidecar")
    if not video.is_file() or not manifest.is_file():
        raise ValueError("Movie and shot-design manifest must be existing local files")
    if manifest.stat().st_size > MAX_JSON_BYTES:
        raise ValueError("Shot-design JSON exceeds the 64 MiB bound")
    plan, plan_raw, fps = load_plan(manifest)
    total = plan["total_frames"]
    if total > MAX_FRAMES:
        raise ValueError("This triage invocation exceeds two million frames; use explicitly bounded review parts with matched ledgers")
    binary, probe_binary = resolve_tool("ffmpeg", ffmpeg, required=True), resolve_tool("ffprobe", ffprobe)
    video_hash, manifest_hash, canonical_hash = digest(video), hashlib.sha256(plan_raw).hexdigest(), plan_digest(plan)
    probe, probe_command, size = probe_movie(probe_binary, video, fps, total, ffmpeg=binary)
    if size[0] * size[1] > max_pixels:
        raise ValueError("Native frame exceeds the declared pixel-memory bound; no downscaled substitute was silently analysed")
    annotation = _annotations(annotations, video_hash, canonical_hash, fps, plan, size)
    scene_evidence = load_scene_evidence(scene, render_manifest, encode_report, video=video,
                                        movie_hash=video_hash, plan=plan, size=size, fps=fps)
    layout = inspect_layout(scene_evidence)
    protected = {video, manifest, *(Path(path) for path in annotation["artifacts"]),
                 *(Path(path) for path in scene_evidence["files"])}
    if annotation["path"]: protected.add(annotation["path"])
    if output.resolve() in protected or any(sidecar.resolve() == path or sidecar.resolve() in path.parents for path in protected):
        raise ValueError("Output report/sidecar must not alias or contain source evidence")
    if review_dir is not None and any(review_dir.resolve() == path or review_dir.resolve() in path.parents for path in protected):
        raise ValueError("Review evidence directory must not alias or contain source evidence")
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="." + sidecar.name + ".processing-", dir=output.parent))
    command = tool_command(binary, ["-hide_banner", "-nostdin", "-nostats", "-xerror", "-filter_threads", "1",
        "-noautorotate", "-protocol_whitelist", "file,pipe", "-i", str(video), "-map", "0:v:0", "-an", "-sn", "-dn",
        "-vf", "format=rgb24,showinfo@triage=checksum=0", "-fps_mode", "passthrough", "-threads:v", "1",
        "-c:v", "rawvideo", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"])
    try:
        _write(stage / "manifest_snapshot.json", plan)
        _write(stage / "probe.json", probe)
        _write(stage / "commands.json", {"decode": command, "probe": probe_command})
        if annotation["path"]: _write(stage / "annotations_snapshot.json", annotation["data"])
        if scene_evidence["scene"] is not None:
            _write(stage / "collage_scene_evidence.json", public_scene_evidence(scene_evidence))
            _write(stage / "collage_layout_findings.json", layout)
        version = subprocess.run(tool_command(binary, ["-version"]), capture_output=True, text=True, shell=False, timeout=15, check=True)
        (stage / "ffmpeg_version.txt").write_text(version.stdout + version.stderr, encoding="utf-8")
        design_gate = validate_design(plan, stage="plan", base_dir=manifest.parent)
        result = _analyse(command, plan, fps, size, annotation, timeout, stage)
        result["color_assumption"] = _color_assumption(probe, result["decode"])
        if not result["color_assumption"]["text_contrast_usable"]:
            result["text_results"] = [{"id": item["id"], "frame": item["frame"], "declared_region": item["declared_region"],
                                       "status": "unverified", "ratio": None, "threshold": None, "below_threshold": None,
                                       "reason": "Known HDR/unsupported source transfer; no display-accurate SDR contrast claim is made"}
                                      for item in result["text_results"]]
        warnings, meaningful, sfx, scopes = _findings(result, annotation, plan, fps, design_gate, size, layout)
        review_record = None
        if review_dir is not None:
            # Use the final directory from the beginning: the extractor records
            # paths relative to this directory and to the original manifest.
            # Renaming a staged directory would invalidate the latter paths.
            review_dir.mkdir(exist_ok=False)
            review_identity = _review_identity(review_dir)
            # The extractor emits progress events; leave CLI stdout as one JSON
            # report summary, just as it is when extraction is not requested.
            with redirect_stdout(sys.stderr):
                extracted = extract_review_frames(argparse.Namespace(
                    video=video, manifest=manifest, out=review_dir, full_shots="", extra_frames="",
                    max_edge=max(size), full_resolution=True, ffmpeg=binary, ffprobe=probe_binary))
            review_record = _checked_review_index(review_dir, review_identity, extracted, video, manifest,
                plan, fps, size, video_hash, manifest_hash, canonical_hash)
        if digest(video) != video_hash or digest(manifest) != manifest_hash:
            raise ValueError("Movie or shot-design ledger changed during triage")
        if annotation["path"] and digest(annotation["path"]) != annotation["sha256"]:
            raise ValueError("Annotations changed during triage")
        for path, expected in annotation["artifacts"].items():
            if digest(Path(path)) != expected: raise ValueError("Annotation mask/cue/audio/frame evidence changed during triage")
        for path, expected in scene_evidence["files"].items():
            if digest(Path(path)) != expected: raise ValueError("Bound scene/render/encode/asset evidence changed during triage")
        report = {"schema": SCHEMA, "status": "triage_only", "quality_pass": None,
            "scope": "Warnings and measured/declared evidence only; no aesthetic, uniqueness, continuity, listening or delivery acceptance",
            "source": {"video": str(video), "video_sha256": video_hash, "manifest": str(manifest),
                       "manifest_sha256": manifest_hash, "plan_sha256": canonical_hash, "fps": str(fps),
                       "total_frames": total, "width": size[0], "height": size[1], "native_resolution": True,
                       "source_files_unchanged": True, "metadata_measurement": probe["measurement"]},
            "annotations": {"path": None if annotation["path"] is None else str(annotation["path"]), "sha256": annotation["sha256"],
                            "artifacts": [{"path": path, "sha256": sha} for path, sha in sorted(annotation["artifacts"].items())]},
            "thresholds": THRESHOLDS, "resource_bounds": {"timeout_seconds": timeout, "max_pixels": max_pixels, "max_frames": MAX_FRAMES,
                "memory_strategy": "At most current/previous/anchor native RGB frames plus bounded per-frame metric/mask work and two 96×54 current-tail signatures; finished shots retain only numbers. Numeric audits stream to JSONL."},
            "decode": result["decode"], "color_assumption": result["color_assumption"], "pixel_method": result["pixel_method"], "shots": result["shots"], "cuts": result["cuts"],
            "annotated_checks": scopes, "meaningful_visual_changes": meaningful,
            "scene_evidence": public_scene_evidence(scene_evidence),
            "longest_measured_motion_gap": result["longest_measured_motion_gap"], "sfx_density": sfx,
            "existing_shot_design_plan_gate": design_gate, "existing_final_gates": "not_run_or_overridden_by_triage",
            "warnings": warnings, "warning_count": len(warnings), "self_score_rubric": "not_assigned_by_automated_triage",
            "visual_review": "not_performed", "listening_review": "not_performed",
            "limitations": ["Gamma-domain picture luma is separate from linearized text-contrast luminance.",
                "Structural motion uses coarse noise-resistant signatures; subtle/local motion can be missed and motion does not prove new information.",
                "Collage layout warnings inspect bound source geometry/copy automatically; they do not recognize UI or baked-in text in decoded images. Missing source inventory is unverified.",
                "Text checks cover only declared frame regions/masks; logo checks use declared geometry, not automatic content detection.",
                "Transition positions and visibility are annotations on verified final frames, not tracked hero recognition. Sparse samples cannot establish smoothness or complete motion coverage.",
                "SFX density is authored event evidence, not an acoustic detector or sound-quality score.",
                "No warnings is not a quality pass; full-resolution visual/boundary review and existing gates remain required."],
            "sidecar": sidecar.name,
            "files": [{"path": path.name, "sha256": digest(path)} for path in sorted(stage.iterdir()) if path.is_file()]}
        if review_record is not None:
            report["review_evidence"] = review_record
        if motion_plan is not None:
            from motion_qa import audit
            spec = motion_plan if isinstance(motion_plan,dict) else json.loads(Path(motion_plan).read_text(encoding="utf8"))
            strict = audit(video, spec, stage / "motion")
            if strict.get("sha256") != video_hash or not strict["passed"]:
                raise ValueError("Motion QA failed: " + ", ".join(strict["errors"]))
            report["motion_qa"] = strict
        _write(stage / "_report_pending.json", report)
        if output.exists() or output.is_symlink() or sidecar.exists() or sidecar.is_symlink():
            raise ValueError("Output appeared during triage; existing work was preserved")
        stage.rename(sidecar)
        try:
            os.link(sidecar / "_report_pending.json", output)
            published = True
        except BaseException:
            shutil.rmtree(sidecar)
            raise
        try:
            (sidecar / "_report_pending.json").unlink()
        except OSError as exc:
            if review_record is None:
                raise  # Keep the existing non-extraction path's behavior.
            # Publication is committed. A duplicate temporary hard-link name is
            # harmless; invalidating the review index here would break the
            # already-published report's source-bound reference.
            print(json.dumps({"event": "triage_cleanup_warning", "message": str(exc),
                              "retained_file": str(sidecar / "_report_pending.json")}), file=sys.stderr)
        return report
    except BaseException as exc:
        if review_identity is not None and not published:
            try:
                if _review_identity(review_dir) == review_identity:
                    # Retain diagnostics in place; do not publish a completed
                    # index from a failed integrated run or overwrite a marker.
                    with (review_dir / "TRIAGE_FAILED.json").open("x", encoding="utf-8") as stream:
                        json.dump({"schema": SCHEMA, "status": "failed", "error": str(exc),
                                   "scope": "Integrated review extraction failed; no successful triage report was published."}, stream, indent=2)
                    index = review_dir / "index.json"
                    failed_index = review_dir / "index.failed.json"
                    if index.is_file() and not index.is_symlink() and not failed_index.exists() and not failed_index.is_symlink():
                        os.link(index, failed_index)
                        index.unlink()
            except (OSError, ValueError):
                pass  # Preserve the original failure; never write into a replaced directory.
        if stage.exists():
            _write(stage / "FAILED.json", {"schema": SCHEMA, "status": "failed", "error": str(exc), "scope": "Incomplete triage; no successful report was published"})
            failed = stage.with_name(sidecar.name + ".failed-" + stage.name.rsplit("-", 1)[-1])
            stage.rename(failed)
            raise ValueError(f"{exc}\nFailed diagnostics: {failed}") from exc
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--annotations", type=Path)
    parser.add_argument("--motion-plan", type=Path, help="Run strict voice and motion checks before publishing triage")
    parser.add_argument("--scene", type=Path, help="Exact compositor scene, bound by --render-manifest; enables automatic source-layout warnings")
    parser.add_argument("--render-manifest", type=Path, help="Completed native compositor checkpoint/render receipt binding the scene and encoded movie")
    parser.add_argument("--encode-report", type=Path, help="Pipeline finish encode.json binding this exact picture checkpoint and final movie; omit only when render receipt contains its own encode record")
    parser.add_argument("--ffmpeg")
    parser.add_argument("--ffprobe")
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--max-pixels", type=int, default=16777216)
    parser.add_argument("--review-evidence", action="store_true", help="Also extract native PNG shot samples, complete boundary windows and contact sheets into a new .review directory; never a visual or artistic pass.")
    args = vars(parser.parse_args(argv))
    try:
        report = quality_triage(**args)
    except (ValueError, OSError, subprocess.SubprocessError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps({"status": report["status"], "warning_count": report["warning_count"], "report": str(args["output"]),
                      "decoded_frames": report["decode"]["decoded_frames"], "quality_pass": None}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
