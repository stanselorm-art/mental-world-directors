#!/usr/bin/env python3
"""Check declared choreography timing and coverage; never certify visual quality."""
from __future__ import annotations
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import sys
from typing import Any

LAYERS = frozenset({"background", "midground", "foreground"})
PHASES = frozenset({"entrance", "action", "ambient", "exit"})
TRANSITIONS = frozenset({"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"})
REVIEW = [
    "Inspect the rendered video: these records do not prove that shots are distinct editorial views or that declared animations actually render.",
    "Judge world coherence, composition, materials, typography, explanatory meaning and reference fidelity by looking at actual frames and motion; this checker cannot judge beauty.",
    "Read copy at the delivery size, verify continuous read-group visibility through transitions, and verify that the declared hold really settles the important information.",
    "Verify word cues against the actual narration and keep any picture tail outside measured narration and formula duration. This checker only compares the supplied duration.",
]


def is_int(value: Any) -> bool:
    return type(value) is int


def text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def positive_fraction(value: Any, label: str) -> Fraction:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be positive and finite, not boolean.")
    try:
        if isinstance(value, dict):
            numerator, denominator = value.get("numerator"), value.get("denominator")
            if not is_int(numerator) or not is_int(denominator):
                raise ValueError("rational object needs integer numerator and denominator")
            result = Fraction(numerator, denominator)
        elif isinstance(value, (int, float, str)):
            result = Fraction(str(value))
        else:
            raise ValueError("expected a number, decimal/rational string, or fraction object")
        if result <= 0 or not math.isfinite(float(result)):
            raise ValueError("must be positive and finite")
        return result
    except (ValueError, TypeError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError(f"Invalid {label}: {exc}") from exc


def finite_values(value: Any) -> bool:
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, list):
        return all(finite_values(v) for v in value)
    if isinstance(value, dict):
        return all(finite_values(v) for v in value.values())
    return True


def validate(data: Any, expected_shots: int | None = None) -> dict:
    errors: list[str] = []
    reminders = list(REVIEW)
    def error(message: str) -> None:
        if len(errors) < 200:
            errors.append(message)
    def finish(count: int = 0, narration_frames: int | None = None) -> dict:
        return {"status": "valid" if not errors else "invalid", "scope": "declared_choreography_structure",
                "shot_count": count, "narration_frames": narration_frames,
                "errors": errors, "human_review": reminders,
                "limit": "Passing establishes structural consistency only, not an inspected, intelligible, beautiful or finished film."}
    def interval(item: Any, limit: int, label: str) -> tuple[int, int] | None:
        if not isinstance(item, dict):
            error(f"{label} must be an object.")
            return None
        start, end = item.get("start_frame"), item.get("end_frame")
        if not is_int(start) or not is_int(end) or not (0 <= start < end <= limit):
            error(f"{label} needs integer local bounds 0 <= start_frame < end_frame <= {limit}.")
            return None
        return start, end
    def array(item: dict, key: str, label: str) -> list:
        value = item.get(key)
        if not isinstance(value, list):
            error(f"{label}.{key} must be an array (empty is allowed).")
            return []
        return value

    if not isinstance(data, dict):
        error("Choreography must be a JSON object.")
        return finish()
    try:
        fps = positive_fraction(data.get("fps"), "fps")
        seconds = positive_fraction(data.get("narration_seconds"), "narration_seconds")
    except ValueError as exc:
        error(str(exc))
        return finish()
    total = data.get("total_frames")
    if not is_int(total) or total <= 0:
        error("total_frames must be a positive integer.")
        return finish()
    tail = data.get("picture_tail_frames", 0)
    if not is_int(tail) or tail < 0:
        error("picture_tail_frames must be a nonnegative integer.")
        tail = 0
    if tail and not text(data.get("picture_tail_reason")):
        error("A picture tail requires picture_tail_reason and remains outside narration_seconds/formula T.")
    narration_frames = math.ceil(seconds * fps)
    if total != narration_frames + tail:
        error(f"total_frames must be ceil(narration_seconds * fps) + explicit picture_tail_frames = {narration_frames + tail}; do not pad narration or omit its final fraction of a frame.")
    if expected_shots is not None and (not is_int(expected_shots) or expected_shots <= 0):
        error("expected_shots must be a positive integer when supplied.")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        error("shots must be a nonempty array of editorial shots.")
        return finish(narration_frames=narration_frames)
    if expected_shots is not None and len(shots) != expected_shots:
        error(f"Actual shot records ({len(shots)}) do not match expected_shots ({expected_shots}).")
    ids: set[str] = set()
    shot_bounds: dict[str, tuple[int, int]] = {}
    settlement_shots: dict[str, dict] = {}
    copies: dict[tuple[str, str], dict] = {}
    cursor = 0
    for index, shot in enumerate(shots):
        label = f"shots[{index}]"
        if not isinstance(shot, dict):
            error(f"{label} must be an object.")
            continue
        sid = shot.get("id")
        if not text(sid):
            error(f"{label}.id must be a nonblank string.")
            sid = f"invalid-shot-{index}"
        if sid in ids:
            error(f"Duplicate shot id: {sid}.")
        ids.add(sid)
        label = str(sid)
        if shot.get("kind") != "shot":
            error(f"{label}.kind must be 'shot'; events/entrances are not editorial shots.")
        if not text(shot.get("unit")):
            error(f"{label}.unit must identify the semantic phrase or unit.")
        start, end = shot.get("start_frame"), shot.get("end_frame")
        if not is_int(start) or not is_int(end) or not (0 <= start < end <= total):
            error(f"{label} needs global half-open integer bounds within total_frames.")
            continue
        duration = end - start
        if start != cursor:
            error(f"{label} starts at {start}, expected {cursor}: shot gap, overlap or wrong order.")
        cursor = end
        shot_bounds[sid] = (start, end)
        layers = shot.get("layers")
        if not isinstance(layers, dict):
            error(f"{label}.layers must define background, midground and foreground meanings.")
            layers = {}
        for layer in sorted(LAYERS):
            item = layers.get(layer)
            if not isinstance(item, dict) or not text(item.get("purpose")):
                error(f"{label}.layers.{layer}.purpose must describe its meaning.")
        settlement_group = shot.get("settlement_group")
        if settlement_group is not None and not text(settlement_group):
            error(f"{label}.settlement_group must be a nonblank string when provided.")
        # A continuous semantic action can cross editorial cuts. Such a shot
        # must explicitly join a checked sequence; absence of a local hold is
        # never an implicit exemption from settlement.
        hold = None if text(settlement_group) and shot.get("hold") is None else interval(shot.get("hold"), duration, f"{label}.hold")
        events = array(shot, "events", label)
        exit_starts: list[int] = []
        settle_ends: list[int] = []
        for number, event in enumerate(events):
            elabel = f"{label}.events[{number}]"
            bounds = interval(event, duration, elabel)
            if not isinstance(event, dict):
                continue
            if not isinstance(event.get("layer"), str) or event["layer"] not in LAYERS | {"camera"}:
                error(f"{elabel}.layer must be background, midground, foreground or camera.")
            for field in ["property", "purpose"]:
                if not text(event.get(field)):
                    error(f"{elabel}.{field} must be a nonblank string.")
            if "from" not in event or "to" not in event or not finite_values(event):
                error(f"{elabel} needs finite from/to state values; NaN/Infinity are invalid.")
            phase = event.get("phase", "action")
            valid_phase = isinstance(phase, str) and phase in PHASES
            if not valid_phase:
                error(f"{elabel}.phase must be entrance, action, ambient or exit.")
            if bounds and valid_phase and phase in {"entrance", "action"}:
                settle_ends.append(bounds[1])
            if bounds and valid_phase and phase == "exit":
                exit_starts.append(bounds[0])
        if hold:
            if settle_ends and max(settle_ends) > hold[0]:
                error(f"{label}.hold starts before an entrance/action has finished; preserve at least one rendered settled frame.")
            if exit_starts and min(exit_starts) < hold[1]:
                error(f"{label} exits before the declared readable hold is complete.")
        if not events:
            reminders.append(f"{label}: no events declared; inspect that this deliberate held view still belongs to the motion film.")
        settlement_shots[sid] = {"unit": shot.get("unit"), "group": settlement_group,
                                  "settle_ends": [start + end for end in settle_ends],
                                  "exit_starts": [start + beginning for beginning in exit_starts],
                                  "transition_start": end}
        transition = shot.get("transition")
        if index == len(shots) - 1:
            if transition is not None:
                error(f"{label}: final transition must be null; model a deliberate ending inside the final shot.")
        elif not isinstance(transition, dict):
            error(f"{label}: nonfinal shots require a transition object.")
        else:
            typ, frames = transition.get("type"), transition.get("duration_frames")
            if not isinstance(typ, str) or typ not in TRANSITIONS:
                error(f"{label}: unsupported transition; choose one of {', '.join(sorted(TRANSITIONS))}.")
            for field in ["reason", "anchor"]:
                if not text(transition.get(field)):
                    error(f"{label}.transition.{field} is required.")
            if not is_int(frames) or frames < 0 or frames > duration:
                error(f"{label}: transition duration must fit the shot as a nonnegative integer; it does not add frames.")
            else:
                transition_start = end - frames
                if typ != "foreground_match_cut" and frames == 0:
                    error(f"{label}: animated {typ} transition needs at least one frame.")
                following = shots[index + 1]
                if isinstance(following, dict) and is_int(following.get("start_frame")) and is_int(following.get("end_frame")):
                    if frames > following["end_frame"] - following["start_frame"]:
                        error(f"{label}: transition duration exceeds the incoming shot's window.")
                    if "global_window" in transition:
                        window = interval(transition["global_window"], total, f"{label}.transition.global_window")
                        if window:
                            transition_start = window[0]
                            if window[1] - window[0] != frames:
                                error(f"{label}: explicit global transition window length must equal duration_frames.")
                            if not (start <= window[0] < end < window[1] <= following["end_frame"]):
                                error(f"{label}: explicit global transition window must straddle the cut inside the two adjacent shots.")
                settlement_shots[sid]["transition_start"] = transition_start
                if hold and min(hold[1], transition_start - start) - hold[0] < 1:
                    error(f"{label}: no full held frame remains before the outgoing transition window.")
        seen_copy: set[str] = set()
        for number, item in enumerate(array(shot, "copy", label)):
            clabel = f"{label}.copy[{number}]"
            bounds = interval(item, duration, clabel)
            if not isinstance(item, dict):
                continue
            cid = item.get("id", f"copy_{number + 1}")
            if not text(cid):
                error(f"{clabel}.id must be nonblank when provided.")
                cid = f"invalid-copy-{number}"
            if cid in seen_copy:
                error(f"{label}: duplicate copy id {cid}.")
            seen_copy.add(cid)
            if not text(item.get("text")):
                error(f"{clabel}.text must be exact nonblank copy.")
            minimum = item.get("min_read_frames")
            if not is_int(minimum) or minimum < 1:
                error(f"{clabel}.min_read_frames must be a positive integer.")
                minimum = 1
            if bounds:
                copies[(sid, cid)] = {"start": start + bounds[0], "end": start + bounds[1], "minimum": minimum,
                                      "text": item.get("text"), "read_group": item.get("read_group"), "label": clabel}
        for number, cue in enumerate(array(shot, "word_cues", label)):
            qlabel = f"{label}.word_cues[{number}]"
            bounds = interval(cue, duration, qlabel)
            if isinstance(cue, dict) and not text(cue.get("word")):
                error(f"{qlabel}.word must be a nonblank string.")
            if bounds and Fraction(start + bounds[0], 1) >= seconds * fps:
                error(f"{qlabel}: word starts beyond narration in the picture tail.")
            if bounds and start + bounds[1] > narration_frames:
                error(f"{qlabel}: word cue extends beyond narration's covered frames.")
    if cursor != total:
        error(f"Shot endpoint {cursor} does not cover total_frames {total}.")

    settlements = data.get("settlement_groups", [])
    if not isinstance(settlements, list):
        error("settlement_groups must be an array when provided.")
        settlements = []
    settlement_ids: set[str] = set()
    settlement_members: dict[str, str] = {}
    for number, group in enumerate(settlements):
        glabel = f"settlement_groups[{number}]"
        if not isinstance(group, dict):
            error(f"{glabel} must be an object.")
            continue
        gid = group.get("id")
        if not text(gid):
            error(f"{glabel}.id must be a nonblank string.")
            continue
        if gid in settlement_ids:
            error(f"Duplicate settlement group id {gid}.")
        settlement_ids.add(gid)
        for field in ["unit", "reason"]:
            if not text(group.get(field)):
                error(f"{glabel}.{field} must be a nonblank string.")
        refs = group.get("shot_ids")
        if not isinstance(refs, list) or len(refs) < 2:
            error(f"{glabel}.shot_ids must list at least two contiguous editorial shots.")
            continue
        members = []
        for sid in refs:
            if not text(sid) or sid not in settlement_shots:
                error(f"{glabel}: missing member shot {sid!r}.")
                continue
            if sid in settlement_members:
                error(f"{glabel}: shot {sid} is repeated or belongs to another settlement group.")
                continue
            settlement_members[sid] = gid
            member = settlement_shots[sid]
            if member["group"] != gid:
                error(f"{glabel}: {sid}.settlement_group disagrees with group membership.")
            if member["unit"] != group.get("unit"):
                error(f"{glabel}: all member shots must have the same semantic unit as the group.")
            members.append((sid, *shot_bounds[sid], member))
        for previous, current in zip(members, members[1:]):
            if previous[2] != current[1]:
                error(f"{glabel}: member shots have a gap, overlap or wrong order; settlement cannot bridge omitted views.")
        hold = interval(group.get("hold"), total, f"{glabel}.hold (global)")
        if members and hold:
            if not (members[0][1] <= hold[0] < hold[1] <= members[-1][2]):
                error(f"{glabel}: global hold must be inside the complete member sequence.")
            ends = [end for member in members for end in member[3]["settle_ends"]]
            exits = [beginning for member in members for beginning in member[3]["exit_starts"]]
            if ends and max(ends) > hold[0]:
                error(f"{glabel}: global hold starts before a member entrance/action has finished.")
            if exits and min(exits) < hold[1]:
                error(f"{glabel}: a member exits before the global readable hold is complete.")
            last = members[-1]
            if min(hold[1], last[3]["transition_start"]) - hold[0] < 1:
                error(f"{glabel}: no full settled frame remains before the sequence's outgoing transition window.")
    for sid, member in settlement_shots.items():
        if member["group"] is not None and settlement_members.get(sid) != member["group"]:
            error(f"{sid}: declared settlement_group has no matching member entry.")

    groups = data.get("read_groups", [])
    if not isinstance(groups, list):
        error("read_groups must be an array when provided.")
        groups = []
    group_ids: set[str] = set()
    membership: dict[tuple[str, str], str] = {}
    valid_groups: set[str] = set()
    for number, group in enumerate(groups):
        glabel = f"read_groups[{number}]"
        before = len(errors)
        if not isinstance(group, dict):
            error(f"{glabel} must be an object.")
            continue
        gid = group.get("id")
        if not text(gid):
            error(f"{glabel}.id must be a nonblank string.")
            continue
        if gid in group_ids:
            error(f"Duplicate read group id {gid}.")
        group_ids.add(gid)
        for field in ["text", "continuity_reason"]:
            if not text(group.get(field)):
                error(f"{glabel}.{field} must be a nonblank string.")
        minimum = group.get("min_read_frames")
        if not is_int(minimum) or minimum <= 0:
            error(f"{glabel}.min_read_frames must be a positive integer.")
            minimum = 1
        refs = group.get("segments")
        if not isinstance(refs, list) or not refs:
            error(f"{glabel}.segments must reference copy fragments by shot_id and copy_id.")
            continue
        spans = []
        for ref in refs:
            if not isinstance(ref, dict) or not text(ref.get("shot_id")) or not text(ref.get("copy_id")):
                error(f"{glabel}: each segment needs shot_id and copy_id strings.")
                continue
            key = (ref["shot_id"], ref["copy_id"])
            if key not in copies:
                error(f"{glabel}: missing copy fragment {key}.")
                continue
            if key in membership:
                error(f"{glabel}: copy fragment {key} is repeated or belongs to another read group.")
                continue
            membership[key] = gid
            item = copies[key]
            if item["text"] != group.get("text"):
                error(f"{glabel}: copy text changes across segments; it is not one continuous read.")
            if item["read_group"] is not None and item["read_group"] != gid:
                error(f"{glabel}: fragment read_group disagrees with group membership.")
            minimum = max(minimum, item["minimum"])
            spans.append((item["start"], item["end"]))
        spans.sort()
        if spans:
            for previous, current in zip(spans, spans[1:]):
                if previous[1] != current[0]:
                    error(f"{glabel}: read-group visibility has a gap or overlap; durations cannot be added across interruptions.")
            if spans[-1][1] - spans[0][0] < minimum:
                error(f"{glabel}: continuous read lasts less than its required {minimum} frames.")
        if len(errors) == before:
            valid_groups.add(gid)
    for key, item in copies.items():
        gid = membership.get(key)
        if item["read_group"] is not None and item["read_group"] != gid:
            error(f"{item['label']}: declared read_group has no matching membership.")
        if item["end"] - item["start"] < item["minimum"] and gid not in valid_groups:
            error(f"{item['label']}: too little readable time and no valid continuous read group.")
    return finish(len(shots), narration_frames)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON path, or - to read stdin.")
    parser.add_argument("--expected-shots", type=int, help="Approved timing helper's chosen shot count.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        document_text = sys.stdin.read() if args.manifest == Path("-") else args.manifest.read_text(encoding="utf-8")
        report = validate(json.loads(document_text), args.expected_shots)
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        report = {"status": "invalid", "errors": [str(exc)], "human_review": REVIEW}
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return 0 if report["status"] == "valid" else 2


if __name__ == "__main__":
    raise SystemExit(main())
