#!/usr/bin/env python3
"""Validate actual-shot coverage, source timing, counts and permitted transitions.

Structural mode accepts pending null transitions in a scaffold. --require-directed
requires every nonfinal transition. It does not certify visual quality or rendering.
"""
from __future__ import annotations
import argparse
from collections import Counter
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import sys
from typing import Any
from plan_timing import ALIGNMENT_IMPORT_SCHEMA, TIMING_BASES, FORMULA, FORMULA_VERSION, TimingError, aligned_intervals, alignment_section_provenance, ceil_frames, duration_fraction, equation_values, finite_positive, half_up, load_alignment_source, measure_audio, parse_bpm, parse_fps

ALLOWED_TRANSITIONS = frozenset({"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"})

def is_integer(value: Any) -> bool:
    return type(value) is int

def close(a: Any, b: Any, tolerance: float = 1e-9) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    try:
        left, right = float(a), float(b)
        return math.isfinite(left) and math.isfinite(right) and abs(left - right) <= tolerance * max(1.0, abs(right))
    except (TypeError, ValueError, OverflowError):
        return False

def validate_manifest(data: Any, require_directed: bool = False, verify_audio: bool = False, audio_path: str | None = None,
                      *, ffmpeg: str | None = None, ffprobe: str | None = None,
                      alignment_path: str | None = None, script_path: str | None = None) -> dict:
    errors, warnings = [], []
    audio_verification = None
    alignment_verification = None
    def error(message: str):
        if len(errors) < 200:
            errors.append(message)
    def finish(count=0, pending=0, frames=None):
        return {"status": "valid" if not errors else "invalid", "scope": "directed_timeline_structure" if require_directed else "timing_structure",
                "shot_count": count, "frame_count": frames, "pending_transitions": pending, "errors": errors, "warnings": warnings,
                "audio_verification": audio_verification, "alignment_verification": alignment_verification,
                "limit": "This checks structure and supplied evidence; it does not certify visual distinction, compositional quality, intelligibility, the final render, or subconscious influence."}
    if not isinstance(data, dict):
        error("Manifest must be a JSON object.")
        return finish()
    narration, timing, equation = data.get("narration"), data.get("timing"), data.get("equation")
    if not all(isinstance(item, dict) for item in [narration, timing, equation]):
        error("narration, timing and equation objects are required.")
        return finish()
    try:
        duration = duration_fraction(narration)
        seconds = finite_positive(duration, "Narration duration")
        if not close(narration.get("duration_seconds"), seconds):
            error("Narration decimal seconds disagree with its exact duration fraction.")
        fps_data = timing["fps"]
        if not isinstance(fps_data, dict) or not is_integer(fps_data.get("numerator")) or not is_integer(fps_data.get("denominator")):
            raise TimingError("fps", "timing.fps needs integer numerator and denominator.")
        fps = parse_fps(f'{fps_data["numerator"]}/{fps_data["denominator"]}')
        expected_frames = ceil_frames(duration * fps)
        bpm_fraction = equation["bpm_fraction"]
        if not isinstance(bpm_fraction, dict) or not is_integer(bpm_fraction.get("numerator")) or not is_integer(bpm_fraction.get("denominator")):
            raise TimingError("bpm", "equation.bpm_fraction needs integer numerator and denominator.")
        bpm = parse_bpm(Fraction(bpm_fraction["numerator"], bpm_fraction["denominator"]))
        if not close(equation.get("bpm"), float(bpm), 1e-12):
            error("Equation BPM disagrees with its exact BPM fraction.")
        calculated = equation_values(duration, bpm)
        beat_length = Fraction(60, 1) / bpm
    except (TimingError, KeyError, TypeError, ZeroDivisionError, ValueError) as exc:
        error(f"Invalid duration/fps/equation: {exc}")
        return finish()
    if data.get("unit") != "seconds" or narration.get("unit") != "seconds":
        error("Manifest and narration units must be seconds.")
    mode = narration.get("mode")
    if mode not in {"measured_audio", "estimated_duration"}:
        error("Narration mode must be measured_audio or estimated_duration.")
    if mode == "measured_audio":
        if not isinstance(narration.get("path"), str) or not narration["path"]:
            error("Measured narration needs its source audio path.")
        if not re.fullmatch(r"[0-9a-f]{64}", str(narration.get("sha256", ""))):
            error("Measured narration needs a complete lowercase SHA-256 digest.")
        measurement = narration.get("measurement")
        if not isinstance(measurement, dict) or not isinstance(measurement.get("tool"), str) or measurement["tool"] not in {"ffprobe", "python.wave", "ffmpeg"}:
            error("Measured narration must record supported FFprobe, Python wave or FFmpeg measurement evidence.")
        elif measurement["tool"] == "ffprobe":
            sources = {"audio_stream.duration_ts * audio_stream.time_base": "stream_time_base",
                       "audio_stream.duration": "reported_decimal", "container.duration_fallback": "reported_decimal"}
            source = measurement.get("duration_source")
            if not isinstance(source, str) or source not in sources:
                error("FFprobe evidence must identify its actual stream or container duration source.")
            elif "precision" in measurement and measurement["precision"] != sources[source]:
                error("FFprobe precision disagrees with its declared duration source.")
        elif measurement["tool"] == "python.wave":
            count, rate = measurement.get("sample_count"), measurement.get("sample_rate")
            if not is_integer(count) or count <= 0 or not is_integer(rate) or rate <= 0:
                error("Python wave evidence needs positive integer sample_count and sample_rate.")
            elif Fraction(count, rate) != duration:
                error("Python wave sample_count / sample_rate disagrees with narration duration.")
            if measurement.get("duration_source") != "pcm_sample_count / sample_rate" or measurement.get("precision") != "sample_exact":
                error("Python wave evidence must identify exact PCM sample measurement.")
            if measurement.get("payload_verified") is not True:
                error("Python wave evidence must verify the complete PCM payload.")
        elif measurement["tool"] == "ffmpeg":
            if measurement.get("duration_source") != "container.duration_from_ffmpeg_stderr" or measurement.get("precision") != "container_rounded":
                error("FFmpeg metadata duration must be identified as rounded container evidence, not sample-exact timing.")
            try:
                resolution = finite_positive(measurement.get("duration_resolution_seconds"), "FFmpeg duration resolution")
                if resolution > 1:
                    error("FFmpeg duration resolution cannot exceed one second.")
            except TimingError as exc:
                error(str(exc))
            warnings.append("FFmpeg container duration is rounded and can include codec padding or other streams. Decode the authored narration to PCM WAV and remeasure before relying on exact final shot/frame boundaries.")
    elif mode == "estimated_duration":
        warnings.append("Duration is explicitly estimated; replace it with measured narration for final production.")
        if narration.get("sha256") is not None or narration.get("measurement") is not None:
            error("Estimated mode cannot claim an audio hash or measurement.")
    if verify_audio or audio_path:
        if mode != "measured_audio":
            error("Cannot verify source audio for an estimated-duration plan.")
        else:
            try:
                measured = measure_audio(audio_path or narration["path"], ffmpeg=ffmpeg, ffprobe=ffprobe)
                audio_verification = {"path": measured["path"], "sha256": measured["sha256"],
                                      "duration_fraction": measured["duration_fraction"], "measurement": measured["measurement"],
                                      "hash_matches": measured["sha256"] == narration.get("sha256"),
                                      "duration_matches": duration_fraction(measured) == duration}
                original_evidence = narration.get("measurement")
                original_precision = original_evidence.get("precision") if isinstance(original_evidence, dict) else None
                if measured["measurement"].get("precision") == "container_rounded" and original_precision != "container_rounded":
                    warnings.append("Audio remeasurement used rounded FFmpeg metadata; its method and precision are recorded and do not establish sample-exact duration independently.")
                if measured["sha256"] != narration.get("sha256"):
                    error("Current audio SHA-256 differs from the measured source in the manifest.")
                if duration_fraction(measured) != duration:
                    error("Current measured audio duration differs from the manifest.")
            except (TimingError, OSError, KeyError) as exc:
                error(f"Audio remeasurement failed: {exc}")
    if equation.get("version") != FORMULA_VERSION or equation.get("expression") != FORMULA:
        error("Equation must identify the user-approved bounded-v2 formula; the original exponential is comparison only.")
    if equation.get("coefficients") != calculated["coefficients"]:
        error("Equation coefficients differ from the approved constants.")
    if not close(equation.get("duration_seconds"), seconds):
        error("Equation duration differs from narration duration.")
    if not close(equation.get("raw_value"), calculated["raw_value"], 1e-12) or equation.get("raw_value_full_precision") != calculated["raw_value_full_precision"]:
        error("Equation raw value does not match the bounded formula at this duration and BPM.")
    if not close(equation.get("target_average_shot_seconds"), calculated["target_average_shot_seconds"], 1e-12):
        error("Equation target average does not match the 1.2-second bounded dwell formula.")
    if not close(equation.get("bounded_duration_seconds"), calculated["bounded_duration_seconds"], 1e-12) or not close(equation.get("peak_duration_seconds"), calculated["peak_duration_seconds"], 1e-12):
        error("Equation duration bound must use U=min(T,1/k).")
    if equation.get("rounding") != calculated["rounding"] or not is_integer(equation.get("rounded_shots")) or equation.get("rounded_shots") != calculated["rounded_shots"]:
        error("Equation rounded shots must use max(1,floor(raw)) for positive duration.")
    if equation.get("pacing_branch") != calculated["pacing_branch"] or equation.get("subminimum_duration_exception") != calculated["subminimum_duration_exception"]:
        error("Equation branch or sub-1.2-second exception is inconsistent.")
    comparison = equation.get("original_exponential_comparison")
    if not isinstance(comparison, dict) or comparison.get("status") != calculated["original_exponential_comparison"]["status"]:
        error("Original exponential must remain explicitly comparison-only metadata.")
    override = equation.get("override")
    chosen = equation.get("chosen_shots")
    if not is_integer(chosen) or chosen <= 0:
        error("chosen_shots must be a positive integer.")
    if override is None:
        if chosen != calculated["rounded_shots"]:
            error("Chosen shot count differs from the equation without a documented explicit override.")
    elif not isinstance(override, dict) or not is_integer(override.get("shots")) or override.get("shots", 0) <= 0 or not isinstance(override.get("reason"), str) or not override["reason"].strip():
        error("An explicit override requires a positive integer count and approved decision text.")
    elif chosen != override["shots"]:
        error("Chosen shots and explicit override count disagree.")
    frame_count = timing.get("frame_count")
    if not is_integer(frame_count) or frame_count <= 0 or frame_count != expected_frames:
        error("frame_count must equal ceil(narration seconds × fps) to cover every audio sample, and be positive.")
    if not close(timing.get("duration_seconds"), float(Fraction(expected_frames, 1) / fps)):
        error("Timeline seconds do not equal the exact frame count divided by fps.")
    if not close(timing.get("audio_duration_seconds"), seconds):
        error("timing.audio_duration_seconds differs from narration.")
    if not close(timing.get("beat_seconds"), float(beat_length)):
        error("Beat spacing must equal 60/project_BPM seconds.")
    if not close(timing.get("bar_seconds"), float(4 * beat_length)):
        error("4/4 bar spacing must equal 240/project_BPM seconds.")
    grid = data.get("grid")
    if not isinstance(grid, dict) or not close(grid.get("bpm"), float(bpm), 1e-12) or grid.get("bpm_fraction") != equation.get("bpm_fraction") or grid.get("time_signature") != "4/4" or not close(grid.get("beat_seconds"), float(beat_length)) or not close(grid.get("bar_seconds"), float(4 * beat_length)) or grid.get("beat_fraction") != str(beat_length):
        error("The 4/4 beat/bar grid must use the same project BPM and exact beat fraction as the equation.")
    elif grid.get("events_materialized") is True:
        expected_events = int(duration // beat_length) + 1
        events, bars = grid.get("beat_events"), grid.get("bar_events")
        if not isinstance(events, list) or len(events) != expected_events or grid.get("beat_event_count") != expected_events:
            error("Materialized beat grid does not contain every in-duration beat from timeline zero.")
        else:
            for i, event in enumerate(events):
                if not isinstance(event, dict) or event.get("beat_index") != i or event.get("bar_index") != i // 4 or event.get("beat_in_bar") != i % 4 + 1 or not close(event.get("seconds"), float(i * beat_length)) or event.get("nearest_frame") != half_up(i * beat_length * fps):
                    error(f"Beat-grid event {i} is inconsistent with the exact project BPM grid.")
        expected_bars = (expected_events - 1) // 4 + 1
        if not isinstance(bars, list) or len(bars) != expected_bars:
            error("Materialized bar grid has the wrong count.")
        else:
            for i, event in enumerate(bars):
                if not isinstance(event, dict) or event.get("bar_index") != i or not close(event.get("seconds"), float(i * 4 * beat_length)) or event.get("nearest_frame") != half_up(i * 4 * beat_length * fps):
                    error(f"Bar-grid event {i} is inconsistent with the exact 4/4 grid.")
    elif grid.get("events_materialized") is False:
        expected_events = int(duration // beat_length) + 1
        if grid.get("beat_event_count") != expected_events or grid.get("beat_events") != [] or grid.get("bar_events") != []:
            error("Parametric grid must retain the exact event count and empty materialized lists.")
    else:
        error("Grid must state whether events are materialized or represented parametrically.")
    sections = data.get("sections")
    if not isinstance(sections, list) or not sections:
        error("Nonempty sections are required, even if one section is UNALIGNED.")
        sections = []
    section_map, cursor = {}, 0
    for index, section in enumerate(sections):
        if not isinstance(section, dict):
            error(f"Section {index+1} must be an object.")
            continue
        sid = section.get("id")
        if not isinstance(sid, str) or not sid.strip() or sid in section_map:
            error(f"Section {index+1} needs a unique nonempty id.")
            continue
        section_map[sid] = section
        first, end, length = section.get("start_frame"), section.get("end_frame_exclusive"), section.get("frames")
        if not all(is_integer(v) for v in [first, end, length]) or length <= 0 or first < 0 or end != first + length:
            error(f"Section {sid} needs positive integer frame coverage with matching boundaries.")
            continue
        if first != cursor:
            error(f"Section {sid} creates a {'gap' if first > cursor else 'overlap'} at frame {cursor}.")
        cursor = end
        try:
            start_seconds = float(section["start_seconds"])
            end_seconds = float(section["end_seconds"])
            if not all(math.isfinite(v) for v in [start_seconds, end_seconds]) or start_seconds < 0 or end_seconds <= start_seconds or end_seconds > seconds + 1e-9:
                error(f"Section {sid} source timestamps exceed narration bounds or are not positive.")
            source_fractions = section.get("source_time_fractions", {})
            start_fraction = Fraction(source_fractions.get("start", str(section["start_seconds"])))
            end_fraction = Fraction(source_fractions.get("end", str(section["end_seconds"])))
            if not close(start_seconds, float(start_fraction)) or not close(end_seconds, float(end_fraction)):
                error(f"Section {sid} decimal timestamps disagree with exact source fractions.")
            expected_section_end = expected_frames if end_fraction == duration else half_up(end_fraction * fps)
            if half_up(start_fraction * fps) != first or expected_section_end != end:
                error(f"Section {sid} frame window does not match its supplied source timestamps.")
        except (KeyError, TypeError, ValueError, ZeroDivisionError, AttributeError):
            error(f"Section {sid} has invalid source timestamps.")
        if section.get("kind") == "script_section":
            if not isinstance(section.get("text"), str) or not section["text"].strip():
                error(f"Script section {sid} has no message text.")
            if not isinstance(section.get("timing_basis"), str) or section.get("timing_basis") not in TIMING_BASES:
                error(f"Script section {sid} must identify its supplied timing basis; authored visual windows are not forced word alignment.")
    if sections and cursor != expected_frames:
        error("Sections do not cover the complete timeline.")
    alignment = data.get("alignment")
    if alignment is not None:
        try:
            if not isinstance(alignment, dict) or alignment.get("schema") != ALIGNMENT_IMPORT_SCHEMA:
                raise TimingError("invalid_alignment_import", "Imported alignment must identify its supported import schema.")
            if mode != "measured_audio":
                raise TimingError("alignment_requires_audio", "Imported alignment cannot be bound to an estimated-duration plan.")
            if not isinstance(alignment.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", alignment["sha256"]):
                raise TimingError("invalid_alignment_import", "Imported alignment needs its complete artifact SHA-256.")
            if not isinstance(alignment.get("document"), dict):
                raise TimingError("invalid_alignment_import", "Imported alignment needs its complete original artifact document.")
            # An imported artifact is evidence-bearing: always recheck its files,
            # even in structural mode. Source labels cannot certify themselves.
            bound_narration = dict(narration)
            if audio_path:
                bound_narration["path"] = audio_path
            verified = load_alignment_source(alignment_path or alignment.get("path"),
                                              narration=bound_narration,
                                              script_path=script_path or alignment.get("script_path"),
                                              ffmpeg=ffmpeg, ffprobe=ffprobe)
            if verified["sha256"] != alignment["sha256"]:
                error("Current alignment artifact SHA-256 differs from the imported source.")
            if verified["document"] != alignment["document"]:
                error("Embedded alignment words, method, basis or provenance differ from the verified source artifact.")
            expected_sections, expected_omitted = aligned_intervals(verified["document"]["segments"], duration, fps, expected_frames)
            for section in expected_sections:
                alignment_section_provenance(section, verified)
            if len(sections) != len(expected_sections):
                error("Timeline sections no longer match the verified alignment phrase windows and gaps.")
            for section, expected_section in zip(sections, expected_sections):
                if not isinstance(section, dict):
                    continue
                if any(section.get(key) != value for key, value in expected_section.items()):
                    error(f"Section {expected_section['id']} changed verified alignment text, timing, basis or source provenance.")
            if data.get("omitted_subframe_gaps") != expected_omitted:
                error("Omitted subframe gaps differ from the verified alignment windows.")
            document = verified["document"]
            alignment_verification = {
                "path": verified["path"], "sha256": verified["sha256"],
                "script_path": verified["script_path"], "script_sha256": document["script"]["sha256"],
                "audio_sha256": document["audio"]["sha256"],
                "method": document["method"], "timing_basis": document["timing_basis"],
                "word_count": len(document["words"]), "phrase_count": len(document["segments"]),
                "artifact_matches": verified["sha256"] == alignment["sha256"] and verified["document"] == alignment["document"],
                "scope": verified["verification_scope"]
            }
            warnings.append("Imported alignment segments are phrase timing regions; authored semantic sections and visual meaning still require review. Source word frames retain the alignment fps; re-quantize from seconds for a different timeline fps.")
        except (TimingError, OSError, KeyError, ValueError, TypeError, AttributeError, ZeroDivisionError) as exc:
            error(f"Alignment verification failed: {exc}")
    elif alignment_path or script_path:
        error("--alignment/--script relocation requires a plan that already contains imported alignment evidence.")
    elif any(isinstance(section, dict) and "alignment_source" in section for section in sections):
        error("Sections claim imported alignment provenance but the original alignment evidence is missing.")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        error("shots must be a nonempty actual-shot array.")
        return finish(frames=frame_count)
    if len(shots) != chosen:
        error("Number of actual shot records does not equal chosen_shots; cues do not count as shots.")
    ids, cursor, summed, pending, per_section = set(), 0, 0, 0, Counter()
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            error(f"Shot {index+1} must be an object.")
            continue
        sid = shot.get("id")
        if not isinstance(sid, str) or not sid.strip():
            error(f"Shot {index+1} is missing its unique id.")
            sid = f"record_{index+1}"
        elif sid in ids:
            error(f"Duplicate shot id: {sid}.")
        ids.add(sid)
        if shot.get("kind") != "shot":
            error(f"{sid} must identify an actual shot, not a cue or beat.")
        first, end, length = shot.get("start_frame"), shot.get("end_frame_exclusive"), shot.get("frames")
        valid_frames = all(is_integer(v) for v in [first, end, length]) and length > 0 and first >= 0 and end == first + length
        if not valid_frames:
            error(f"{sid} needs positive integer frames and end=start+frames.")
        else:
            if first != cursor:
                error(f"{sid} creates a {'gap' if first > cursor else 'overlap'} at frame {cursor}.")
            cursor, summed = end, summed + length
            if not close(shot.get("start_seconds"), float(Fraction(first, 1) / fps)) or not close(shot.get("end_seconds"), float(Fraction(end, 1) / fps)):
                error(f"{sid} seconds do not match its exact frame boundaries.")
        section_id = shot.get("section_id")
        section = section_map.get(section_id) if isinstance(section_id, str) else None
        if section is None:
            error(f"{sid} refers to a missing section id.")
        else:
            per_section[section_id] += 1
            if valid_frames and is_integer(section.get("start_frame")) and is_integer(section.get("end_frame_exclusive")) and (first < section["start_frame"] or end > section["end_frame_exclusive"]):
                error(f"{sid} extends outside its message section window.")
            if shot.get("script_text") != section.get("text"):
                error(f"{sid} script_text differs from its assigned source section; do not fabricate or relabel narration.")
        transition = shot.get("transition_to_next")
        if index == len(shots) - 1:
            if transition is not None:
                error("The final shot has no next shot; transition_to_next must be null.")
            continue
        if transition is None:
            pending += 1
            if require_directed:
                error(f"{sid} has no directed transition to its next shot.")
            continue
        transition_id = transition.get("id", transition.get("type")) if isinstance(transition, dict) else transition
        if not isinstance(transition_id, str) or transition_id not in ALLOWED_TRANSITIONS:
            error(f"{sid} uses an unsupported transition; choose one of {', '.join(sorted(ALLOWED_TRANSITIONS))}.")
        if isinstance(transition, dict) and "duration_frames" in transition:
            transition_frames = transition["duration_frames"]
            following = shots[index+1]
            following_frames = following.get("frames") if isinstance(following, dict) else None
            if not is_integer(transition_frames) or transition_frames < 0 or (valid_frames and transition_frames > length) or (is_integer(following_frames) and transition_frames > following_frames):
                error(f"{sid} transition duration must be nonnegative integer frames fitting both adjacent shot windows; transitions do not add timeline duration.")
    if cursor != expected_frames or summed != expected_frames:
        error("Shots must cover every timeline frame exactly once; final endpoint and sum must equal frame_count.")
    for sid, section in section_map.items():
        if section.get("shot_count") != per_section[sid]:
            error(f"Section {sid} shot_count disagrees with the actual assigned shots.")
    if pending and not require_directed:
        warnings.append(f"{pending} transitions are pending. This is a timing scaffold; run --require-directed after supplying visual direction and transitions.")
    if any(isinstance(section, dict) and section.get("timing_basis") == "approximate_alignment" for section in sections):
        warnings.append("Approximate alignment estimates word times from energy and syllable weights. It does not establish word recognition or ±2-frame acoustic accuracy; review against the narration before final highlights, cuts and SFX.")
    if data.get("status") == "requires_semantic_alignment":
        warnings.append("No script timestamps were supplied; semantic alignment remains a manual task.")
    return finish(len(shots), pending, frame_count)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("--require-directed", action="store_true")
    parser.add_argument("--verify-audio", action="store_true", help="Recheck source hash and duration using the available local measurement method.")
    parser.add_argument("--audio", help="Remeasure a relocated copy of the narration and verify its hash.")
    parser.add_argument("--alignment", help="Relocated alignment artifact with exactly the same bytes as the imported source; imported plans always recheck its local evidence.")
    parser.add_argument("--script", help="Relocated exact script for an imported alignment; its original byte hash must match.")
    parser.add_argument("--output")
    parser.add_argument("--ffmpeg", help="Native executable path; otherwise FFMPEG_PATH, FFMPEG, then PATH.")
    parser.add_argument("--ffprobe", help="Optional native executable path; otherwise FFPROBE_PATH, FFPROBE, then PATH.")
    args = parser.parse_args()
    try:
        data = json.loads(Path(args.manifest).read_text())
        result = validate_manifest(data, args.require_directed, args.verify_audio, args.audio, ffmpeg=args.ffmpeg, ffprobe=args.ffprobe,
                                   alignment_path=args.alignment, script_path=args.script)
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        result = {"status": "invalid", "errors": [str(exc)]}
    payload = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(payload)
    else:
        sys.stdout.write(payload)
    return 0 if result["status"] == "valid" else 2

if __name__ == "__main__":
    raise SystemExit(main())
