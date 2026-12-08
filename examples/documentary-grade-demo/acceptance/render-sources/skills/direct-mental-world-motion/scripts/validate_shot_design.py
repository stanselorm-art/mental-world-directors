#!/usr/bin/env python3
"""Validate declared shot identity, boundary contracts and evidence integrity, not beauty."""
from __future__ import annotations
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import sys

SCHEMA = "mental-world-shot-design/1"
OPERATIONS = {"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"}
STATE = ("x", "y", "scale", "vx", "vy", "scale_rate", "rotation", "omega", "opacity")
DELTAS = ("composition_delta", "action_or_relationship_delta", "meaning_delta")
PLACEHOLDERS = {"", "tbd", "todo", "n/a", "none", "unique", "different", "same", "unchanged"}


def normalized(value):
    return " ".join(value.casefold().split()) if isinstance(value, str) else ""


def json_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def plan_digest(data):
    return json_digest({key: value for key, value in data.items() if key != "evidence"})


def sources_digest(records):
    return json_digest(sorted(({"path": x["path"], "sha256": x["sha256"]} for x in records),
                              key=lambda x: x["path"]))


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def validate(data, stage="plan", base_dir=Path("."), expected_shots=None):
    errors, scopes = [], set()
    shots, boundaries = [], []

    def fail(message):
        errors.append(message)

    def result():
        return {"status": "invalid" if errors else "valid", "stage": stage,
                "scope": "declared_design_and_evidence_integrity" if stage == "final" else "declared_design_and_timeline",
                "shot_count": len(shots), "declared_all_prior_pairs": len(shots) * (len(shots) - 1) // 2,
                "boundary_count": len(boundaries), "recorded_review_scopes": sorted(scopes), "errors": errors,
                "visual_quality": "not_certified",
                "limit": "No rendered-image similarity detector or aesthetic judge is implemented. Declarations and file/hash links cannot prove that the render implements them. Inspect actual images and motion; sampled frames do not establish continuous playback quality."}

    def obj(value, label):
        if not isinstance(value, dict):
            fail(f"{label}: object required")
            return {}
        return value

    def array(value, label):
        if not isinstance(value, list):
            fail(f"{label}: array required")
            return []
        return value

    def string(value, label):
        if normalized(value) in PLACEHOLDERS:
            fail(f"{label}: concrete, nonblank text required")
            return ""
        return value

    def integer(value):
        return type(value) is int

    def interval(item, label, limit):
        start, end = item.get("start_frame"), item.get("end_frame")
        if not integer(start) or not integer(end) or not 0 <= start < end <= limit:
            fail(f"{label}: require integer global half-open bounds 0 <= start_frame < end_frame <= {limit}")
            return None
        return start, end

    data = obj(data, "manifest")
    if data.get("schema") != SCHEMA or stage not in {"plan", "final"}:
        fail(f"Require schema {SCHEMA!r} and stage plan or final; old ledgers are not accepted")
        return result()
    try:
        if Fraction(str(data.get("fps"))) <= 0:
            raise ValueError("nonpositive fps")
        plan_digest(data)  # Reject nonfinite numbers and non-JSON values anywhere.
    except (ValueError, TypeError, ZeroDivisionError):
        fail("fps must be positive (number or rational string); all values must be finite JSON")
        return result()
    total, count = data.get("total_frames"), data.get("expected_shots")
    if not integer(total) or total <= 0 or not integer(count) or count <= 0:
        fail("total_frames and expected_shots must be positive integers")
        return result()
    if expected_shots is not None and (not integer(expected_shots) or expected_shots != count):
        fail("expected_shots disagrees with the external approved formula count")
    shots = array(data.get("shots"), "shots")
    if len(shots) != count:
        fail("shots must contain exactly expected_shots entries")
    prior, keys, structures, motifs, bounds, cursor = [], {}, {}, {}, {}, 0
    for index, raw in enumerate(shots):
        shot = obj(raw, f"shots[{index}]")
        sid = string(shot.get("id"), f"shots[{index}].id")
        if sid in prior:
            fail(f"{sid}: duplicate shot ID")
        span = interval(shot, sid, total)
        if span:
            if span[0] != cursor:
                fail(f"{sid}: timeline gap/overlap; expected start_frame {cursor}")
            cursor, bounds[sid] = span[1], span
        string(shot.get("script_unit"), f"{sid}.script_unit")
        design = obj(shot.get("design"), f"{sid}.design")
        key = normalized(string(design.get("tableau_key"), f"{sid}.tableau_key"))
        motif = normalized(string(design.get("motif_group"), f"{sid}.motif_group"))
        roles = array(design.get("subject_roles"), f"{sid}.subject_roles")
        if not roles:
            fail(f"{sid}: subject_roles cannot be empty")
        roles = tuple(sorted(normalized(string(r, f"{sid}.subject_roles")) for r in roles))
        structure = normalized(string(design.get("spatial_structure"), f"{sid}.spatial_structure"))
        for field in ("focal_hierarchy", "dominant_action", "meaning"):
            string(design.get(field), f"{sid}.{field}")
        layers = obj(design.get("layer_roles"), f"{sid}.layer_roles")
        for layer in ("background", "midground", "foreground"):
            string(layers.get(layer), f"{sid}.layer_roles.{layer}")
        if key in keys:
            fail(f"{sid}: reused tableau_key from {keys[key]}; camera/copy variants are not new shots")
        signature = (roles, structure)
        if signature in structures:
            fail(f"{sid}: repeated subject/spatial tableau from {structures[signature]}; a renamed key does not fix reuse")
        keys[key], structures[signature] = sid, sid
        audit = obj(shot.get("audit"), f"{sid}.audit")
        if audit.get("scope") != "all_prior_shots" or audit.get("compared_through") != (prior[-1] if prior else None):
            fail(f"{sid}: audit must cover all prior shots through the preceding ID")
        closest = audit.get("closest_prior")
        if (prior and closest not in prior) or (not prior and closest is not None):
            fail(f"{sid}: closest_prior must be an earlier ID (null for the opening shot)")
        if array(audit.get("same_motif_prior"), f"{sid}.same_motif_prior") != motifs.get(motif, []):
            fail(f"{sid}: same_motif_prior must list every earlier member of this motif group")
        required = set(prior[-1:]) | ({closest} if isinstance(closest, str) and closest in prior else set())
        compared = set()
        for raw_comparison in array(audit.get("comparisons"), f"{sid}.comparisons"):
            comparison = obj(raw_comparison, f"{sid}.comparison")
            other = string(comparison.get("prior"), f"{sid}.comparison.prior")
            if other not in prior or other in compared:
                fail(f"{sid}: comparison must name a distinct earlier shot")
            compared.add(other)
            for field in DELTAS:
                string(comparison.get(field), f"{sid} vs {other}.{field}")
        if not required <= compared:
            fail(f"{sid}: missing comparisons for closest or adjacent earlier shots: {sorted(required - compared)}")
        motifs.setdefault(motif, []).append(sid)
        prior.append(sid)
    if cursor != total:
        fail("Shot timeline must end exactly at total_frames")

    holds = {}
    for raw in array(data.get("read_holds"), "read_holds"):
        hold = obj(raw, "read_hold")
        hid = string(hold.get("id"), "read_hold.id")
        if hid in holds:
            fail(f"{hid}: duplicate read-hold ID")
        string(hold.get("text"), f"{hid}.text")
        holds[hid] = interval(hold, hid, total)
    boundaries = array(data.get("boundaries"), "boundaries")
    if len(boundaries) != max(0, len(shots) - 1):
        fail("Exactly N-1 adjacent boundary records are required")
    boundary_bounds = {}
    for index, raw in enumerate(boundaries):
        boundary = obj(raw, f"boundaries[{index}]")
        bid = string(boundary.get("id"), f"boundaries[{index}].id")
        if bid in boundary_bounds:
            fail(f"{bid}: duplicate boundary ID")
        pair = (boundary.get("from"), boundary.get("to"))
        if index >= len(prior) - 1 or pair != tuple(prior[index:index + 2]):
            fail(f"{bid}: boundary must link the next adjacent shot pair in timeline order")
            continue
        if any(sid not in bounds for sid in pair):
            continue
        a, b = bounds[pair[0]], bounds[pair[1]]
        span = interval(boundary, bid, total)
        cut, operation = boundary.get("cut_frame"), boundary.get("operation")
        if not isinstance(operation, str) or operation not in OPERATIONS:
            fail(f"{bid}: unsupported transition operation")
            operation = "invalid"
        if not span or not integer(cut) or not (a[0] <= span[0] <= cut == a[1] == b[0] < span[1] <= b[1]) or not (0 < span[0] and span[1] < total):
            fail(f"{bid}: transition must straddle the exact adjacent cut with before/after sample frames available")
            continue
        for field in ("semantic_cause", "motion_path"):
            string(boundary.get(field), f"{bid}.{field}")
        handoff = obj(boundary.get("handoff"), f"{bid}.handoff")
        frame = handoff.get("frame")
        if not integer(frame) or not span[0] <= frame < span[1]:
            fail(f"{bid}: handoff.frame must be inside the transition")
        allowed = {"fade": {"field"}, "dissolve": {"field", "object"}, "foreground_match_cut": {"object"},
                   "wipe": {"edge", "object"}, "iris": {"aperture"}, "passing": {"object"}}
        if not isinstance(handoff.get("kind"), str) or handoff.get("kind") not in allowed.get(operation, set()):
            fail(f"{bid}: handoff kind does not describe this transition operation")
        for field in ("outgoing_anchor", "incoming_anchor"):
            string(handoff.get(field), f"{bid}.handoff.{field}")
        if not isinstance(handoff.get("owner"), str) or handoff.get("owner") not in {*pair, "shared"}:
            fail(f"{bid}: handoff owner must be a linked shot ID or shared")
        if operation == "passing":
            until = handoff.get("persists_until_frame")
            string(handoff.get("incoming_role"), f"{bid}.incoming_role")
            if handoff.get("owner") != pair[1] or not integer(until) or not span[1] < until <= b[1]:
                fail(f"{bid}: passing requires an incoming-owned object that persists beyond the transition")
        states = [obj(handoff.get(side), f"{bid}.{side}") for side in ("out_state", "in_state")]
        for name in STATE:
            values = [state.get(name) for state in states]
            if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
                fail(f"{bid}: both anchor states need finite {name}")
            elif any((name in {"x", "y", "opacity"} and not 0 <= v <= 1) or (name == "scale" and v <= 0) for v in values):
                fail(f"{bid}: invalid normalized position/opacity or nonpositive scale")
            elif not math.isclose(*values, rel_tol=0, abs_tol=1e-9):
                fail(f"{bid}: abrupt anchor reset in {name}; author a continuous handoff or a concealing transition")
        protected = {}
        for raw_copy in array(boundary.get("protected_copy"), f"{bid}.protected_copy"):
            copy = obj(raw_copy, f"{bid}.protected_copy entry")
            hid = string(copy.get("id"), f"{bid}.protected_copy.id")
            if hid in protected or not isinstance(copy.get("strategy"), str) or copy.get("strategy") not in {"persistent_overlay", "matched_transfer"}:
                fail(f"{bid}: duplicate copy protection or unsupported strategy")
            string(copy.get("implementation"), f"{bid}.copy implementation")
            protected[hid] = copy
        active = {hid for hid, hold in holds.items() if hold and hold[0] < span[1] and hold[1] > span[0]}
        if set(protected) != active:
            fail(f"{bid}: protected_copy must cover exactly the read holds intersecting this transition")
        boundary_bounds[bid] = (span[0] - 1, frame, span[1])

    if stage != "final" or errors:
        return result()
    evidence = obj(data.get("evidence"), "evidence")
    string(evidence.get("reviewer"), "evidence.reviewer")
    verified_paths = set()

    def artifact(raw, label, render_hash=None):
        item = obj(raw, label)
        path, sha = string(item.get("path"), f"{label}.path"), item.get("sha256")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            fail(f"{label}: lowercase SHA-256 required")
            return item
        try:
            resolved = (Path(base_dir) / path).resolve()
            if not resolved.is_file() or file_digest(resolved) != sha:
                fail(f"{label}: missing file or SHA-256 mismatch")
            if label.startswith("source") and resolved in verified_paths:
                fail(f"{label}: duplicate source path")
            verified_paths.add(resolved)
        except OSError as exc:
            fail(f"{label}: unreadable file ({exc})")
        if render_hash is not None and item.get("render_sha256") != render_hash:
            fail(f"{label}: evidence belongs to another render hash")
        return item

    sources = array(evidence.get("sources"), "evidence.sources")
    if not sources:
        fail("Final evidence needs source-file hashes")
    sources = [artifact(raw, f"source[{i}]") for i, raw in enumerate(sources)]
    render = artifact(evidence.get("render"), "render")
    if render.get("plan_sha256") != plan_digest(data):
        fail("render: plan_sha256 mismatch; evidence is stale for this design contract")
    if all(isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str) for x in sources):
        if render.get("sources_sha256") != sources_digest(sources):
            fail("render: sources_sha256 mismatch")
    render_hash, key_hashes = render.get("sha256"), {}
    extraction = obj(evidence.get("extraction"), "evidence.extraction")
    for field in ("method", "command"):
        string(extraction.get(field), f"extraction.{field}")
    if extraction.get("render_sha256") != render_hash or extraction.get("frame_basis") != "zero_based_decoded_master_frame":
        fail("extraction: require the actual render hash and zero_based_decoded_master_frame convention")

    def reviews(key, expected, boundary=False):
        seen = set()
        for raw in array(evidence.get(key), f"evidence.{key}"):
            review = obj(raw, key)
            identity = string(review.get("id"), f"{key}.id")
            if identity not in expected or identity in seen:
                fail(f"{key}: unknown or repeated review ID {identity}")
                continue
            seen.add(identity)
            span = expected[identity]
            lo, hi = (span[0], span[2] + 1) if boundary else span
            scope = review.get("scope")
            if not isinstance(scope, str) or scope not in {"sampled_frames", "playback"}:
                fail(f"{identity}: label review scope sampled_frames or playback")
            else:
                scopes.add(scope)
            if review.get("decision") != "pass":
                fail(f"{identity}: review decision must be pass for its stated scope; failed/unverified/missing reviews are unresolved")
            string(review.get("observation"), f"{identity}.observation")
            string(review.get("copy_observation" if boundary else "comparison_observation"), f"{identity}.review finding")
            frames = {}
            for raw_sample in array(review.get("samples"), f"{identity}.samples"):
                sample = artifact(raw_sample, f"{identity}.sample", render_hash)
                frame = sample.get("frame")
                if not integer(frame) or not lo <= frame < hi or frame in frames:
                    fail(f"{identity}: sample frame outside review interval or repeated")
                    continue
                frames[frame] = sample.get("sha256") if isinstance(sample.get("sha256"), str) else ""
            if boundary and not set(span) <= frames.keys():
                fail(f"{identity}: exact before/handoff/after samples are required")
            if not boundary:
                key_frame = review.get("key_frame")
                if len(frames) < min(3, hi - lo) or not integer(key_frame) or key_frame not in frames:
                    fail(f"{identity}: need distinct action-state samples and a sampled key_frame")
                elif frames[key_frame] in key_hashes:
                    fail(f"{identity}: key-frame evidence reused from {key_hashes[frames[key_frame]]}")
                else:
                    key_hashes[frames[key_frame]] = identity
            if scope == "playback":
                clip = artifact(review.get("clip"), f"{identity}.playback clip", render_hash)
                clip_span = interval(clip, f"{identity}.clip", total)
                if not clip_span or clip_span[0] > lo or clip_span[1] < hi:
                    fail(f"{identity}: playback clip must cover the full reviewed interval")
        if seen != set(expected):
            fail(f"{key}: missing reviews {sorted(set(expected) - seen)}")

    reviews("shot_reviews", bounds)
    reviews("boundary_reviews", boundary_bounds, boundary=True)
    return result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--stage", required=True, choices=("plan", "final"))
    parser.add_argument("--expected-shots", type=int)
    args = parser.parse_args()
    try:
        report = validate(json.loads(args.manifest.read_text()), args.stage, args.manifest.parent, args.expected_shots)
    except (OSError, ValueError) as exc:
        report = {"status": "invalid", "errors": [str(exc)], "visual_quality": "not_certified"}
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "valid" else 1


if __name__ == "__main__":
    sys.exit(main())
