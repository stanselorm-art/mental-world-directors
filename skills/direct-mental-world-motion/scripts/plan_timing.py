#!/usr/bin/env python3
"""Offline narration measurement and explicit shot timing scaffolds.

Requires Python stdlib; measured-audio mode also requires ffprobe.
No speech recognition, word alignment, mood analysis or transition selection occurs.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
from fractions import Fraction
from decimal import Decimal, localcontext, ROUND_FLOOR
import subprocess
import sys
from typing import Any

BPM = 140  # Default project tempo; callers may supply another positive BPM.
BEATS_PER_BAR = 4
INTERCEPT = 4.38497557809117
DURATION_COEFFICIENT = 0.0010261209765289
BPM_COEFFICIENT = 0.000567125093082194
MAX_SHOTS = 100_000
MAX_GRID_EVENTS = 100_000
DECIMAL_PRECISION = 60
INTERCEPT_TEXT = "4.38497557809117"
DURATION_COEFFICIENT_TEXT = "0.0010261209765289"
BPM_COEFFICIENT_TEXT = "0.000567125093082194"
MIN_AVERAGE_SECONDS_TEXT = "1.2"
FORMULA_VERSION = "bounded-v2"
FORMULA = "max(1, floor(T / max(1.2, min(T, 1/k) / exp(a + k * min(T, 1/k) + c * BPM)))) for T > 0; 0 for T = 0"
ORIGINAL_FORMULA = "exp(4.38497557809117 + 0.0010261209765289 * T + 0.000567125093082194 * BPM)"

class TimingError(ValueError):
    def __init__(self, code: str, message: str, **context: Any):
        super().__init__(message)
        self.code, self.context = code, context
    def result(self) -> dict:
        return {"status": "infeasible" if self.code.startswith("infeasible") else "error", "code": self.code, "message": str(self), **self.context}

def finite_positive(value: Any, label: str) -> float:
    if isinstance(value, bool):
        raise TimingError("invalid_number", f"{label} must be a finite positive number.")
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError):
        raise TimingError("invalid_number", f"{label} must be a finite positive number.")
    if not math.isfinite(result) or result <= 0:
        raise TimingError("invalid_number", f"{label} must be a finite positive number.")
    return result

def parse_fps(value: Any) -> Fraction:
    try:
        result = Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        raise TimingError("invalid_fps", "fps must be positive, e.g. 30 or 30000/1001.")
    finite_positive(result, "fps")
    return result

def half_up(value: Fraction) -> int:
    """Round a nonnegative exact fraction to the nearest integer, ties upward."""
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)

def ceil_frames(value: Fraction) -> int:
    """Cover every nonnegative audio fraction without cutting the final sample."""
    return -(-value.numerator // value.denominator)

def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def measure_audio(audio_path: str | Path) -> dict:
    path = Path(audio_path).expanduser().resolve()
    if not path.is_file():
        raise TimingError("audio_not_found", f"Audio file does not exist: {path}")
    command = ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration,duration_ts,time_base,sample_rate,codec_name:format=duration", "-of", "json", str(path)]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    except FileNotFoundError:
        raise TimingError("ffprobe_unavailable", "ffprobe is required to measure audio. Install it, or use explicitly labelled --duration estimate mode.")
    except subprocess.TimeoutExpired:
        raise TimingError("measurement_timeout", "ffprobe did not finish within 30 seconds.")
    if completed.returncode:
        raise TimingError("measurement_failed", "ffprobe could not measure the selected audio.", detail=completed.stderr.strip()[:500])
    try:
        metadata = json.loads(completed.stdout)
        stream = metadata["streams"][0]
    except (ValueError, KeyError, IndexError, TypeError):
        raise TimingError("no_audio_stream", "The selected file has no readable audio stream.")
    duration, source = None, None
    if stream.get("duration_ts") is not None and stream.get("time_base"):
        try:
            duration = Fraction(str(stream["duration_ts"])) * Fraction(stream["time_base"])
            source = "audio_stream.duration_ts * audio_stream.time_base"
        except (ValueError, ZeroDivisionError):
            duration = None
    if duration is None:
        for candidate, label in [(stream.get("duration"), "audio_stream.duration"), (metadata.get("format", {}).get("duration"), "container.duration_fallback")]:
            try:
                duration = Fraction(str(candidate))
                source = label
                break
            except (ValueError, ZeroDivisionError):
                continue
    if duration is None:
        raise TimingError("no_audio_duration", "ffprobe returned no usable duration.")
    seconds = finite_positive(duration, "Measured audio duration")
    return {"mode": "measured_audio", "path": str(path), "sha256": file_sha256(path), "size_bytes": path.stat().st_size,
            "duration_seconds": seconds, "duration_fraction": {"numerator": duration.numerator, "denominator": duration.denominator},
            "unit": "seconds", "measurement": {"tool": "ffprobe", "duration_source": source, "sample_rate": stream.get("sample_rate"), "codec_name": stream.get("codec_name")}}

def estimated_duration(value: Any) -> dict:
    seconds = finite_positive(value, "Estimated duration")
    duration = Fraction(str(value))
    return {"mode": "estimated_duration", "path": None, "sha256": None, "duration_seconds": seconds,
            "duration_fraction": {"numerator": duration.numerator, "denominator": duration.denominator}, "unit": "seconds",
            "measurement": None, "notice": "Explicit planning estimate. No audio was measured; replace with measured narration before final production."}

def duration_fraction(narration: dict) -> Fraction:
    value = narration["duration_fraction"]
    return Fraction(value["numerator"], value["denominator"])

def parse_bpm(value: Any) -> Fraction:
    """Accept a finite positive integer/decimal tempo and retain its exact ratio."""
    finite_positive(value, "BPM")
    try:
        return value if isinstance(value, Fraction) else Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        raise TimingError("invalid_bpm", "BPM must be a finite positive integer or decimal.")

def fraction_decimal(value: Fraction) -> Decimal:
    return Decimal(value.numerator) / Decimal(value.denominator)

def equation_values(seconds: Any, bpm_value: Any = BPM) -> dict:
    """Evaluate the approved bounded formula, retaining the original for comparison.

    The pure equation defines T=0 as zero shots. A production scaffold requires a
    positive duration, because no actual frame or audio stream exists at T=0.
    Decimal arithmetic avoids binary rounding at exact short-form count boundaries.
    """
    if isinstance(seconds, bool):
        raise TimingError("invalid_number", "Duration must be finite and nonnegative.")
    try:
        duration = seconds if isinstance(seconds, Fraction) else Fraction(str(seconds))
        duration_float = float(duration)
    except (ValueError, TypeError, ZeroDivisionError, OverflowError):
        raise TimingError("invalid_number", "Duration must be finite and nonnegative.")
    if duration < 0 or not math.isfinite(duration_float):
        raise TimingError("invalid_number", "Duration must be finite and nonnegative.")
    bpm = parse_bpm(bpm_value)
    bpm_number = bpm.numerator if bpm.denominator == 1 else float(bpm)
    with localcontext() as context:
        context.prec = DECIMAL_PRECISION
        a = Decimal(INTERCEPT_TEXT)
        k = Decimal(DURATION_COEFFICIENT_TEXT)
        c = Decimal(BPM_COEFFICIENT_TEXT)
        floor_duration = Decimal(MIN_AVERAGE_SECONDS_TEXT)
        t = fraction_decimal(duration)
        b = fraction_decimal(bpm)
        peak = Decimal(1) / k
        u = min(t, peak)
        legacy_log = a + k * t + c * b
        # Original exponential is diagnostic only, so its overflow never blocks
        # the bounded production equation. Retain the log even when raw is too big.
        legacy_raw = legacy_log.exp() if legacy_log <= Decimal(str(math.log(sys.float_info.max))) else None
        if t == 0:
            unclamped = Decimal(0)
            target = floor_duration
            raw = Decimal(0)
            rounded = 0
            mode = "zero_duration"
        else:
            log_dwell = u.ln() - a - k * u - c * b
            # Avoid underflow for extremely high positive BPM: the max clamp is
            # already decided in logarithmic space before exponentiation.
            if log_dwell <= floor_duration.ln():
                target = floor_duration
                unclamped = log_dwell.exp() if log_dwell > Decimal(-1000) else None
                mode = "minimum_average_cap"
            else:
                target = log_dwell.exp()
                unclamped = target
                mode = "original_rising_dwell_branch" if t <= peak else "stable_long_form_branch"
            raw = t / target
            rounded = max(1, int(raw.to_integral_value(rounding=ROUND_FLOOR)))
        coefficients = {"intercept": INTERCEPT_TEXT, "duration": DURATION_COEFFICIENT_TEXT, "bpm": BPM_COEFFICIENT_TEXT}
        return {
            "version": FORMULA_VERSION, "expression": FORMULA,
            "bpm": bpm_number, "bpm_fraction": {"numerator": bpm.numerator, "denominator": bpm.denominator},
            "duration_seconds": duration_float, "unit": "seconds", "coefficients": coefficients,
            "rounding": "max(1, floor(raw_value)) for positive duration; 0 for zero duration",
            "arithmetic": f"Python Decimal, {DECIMAL_PRECISION} significant digits, exact decimal coefficients and duration/BPM fractions",
            "precision_digits": DECIMAL_PRECISION,
            "peak_duration_seconds": float(peak), "peak_duration_full_precision": str(peak),
            "bounded_duration_seconds": float(u), "target_average_shot_seconds": float(target),
            "target_average_full_precision": str(target),
            "unclamped_average_seconds": None if unclamped is None else float(unclamped),
            "unclamped_average_status": "below representable diagnostic threshold; capped at 1.2 seconds" if unclamped is None else "computed",
            "pacing_branch": mode, "minimum_average_seconds": float(floor_duration),
            "subminimum_duration_exception": bool(0 < t < floor_duration),
            "raw_value": float(raw), "raw_value_full_precision": str(raw), "rounded_shots": rounded,
            "original_exponential_comparison": {
                "status": "historical comparison only; not used for production count",
                "expression": ORIGINAL_FORMULA, "log_value": float(legacy_log) if abs(legacy_log) <= Decimal(str(sys.float_info.max)) else None,
                "log_value_full_precision": str(legacy_log),
                "raw_value": None if legacy_raw is None else float(legacy_raw),
                "raw_value_full_precision": None if legacy_raw is None else str(legacy_raw),
                "raw_status": "outside finite float range; logarithm retained" if legacy_raw is None else "computed"
            },
            "average_notice": "The 1.2-second floor concerns average shot duration. Individual shots may be shorter or longer; a positive video shorter than 1.2 seconds uses one shorter shot."
        }

def allocate(total: int, weights: list[float], minima: list[int], capacities: list[int]) -> list[int]:
    """Bounded largest-remainder allocation, with one-or-more required units first."""
    if not weights or len(weights) != len(minima) or len(weights) != len(capacities):
        raise TimingError("allocation_input", "Allocation vectors must be nonempty and have identical lengths.")
    if any(not math.isfinite(w) or w <= 0 for w in weights):
        raise TimingError("allocation_weight", "All allocation weights must be finite and positive.")
    if any(m < 0 or cap < m for m, cap in zip(minima, capacities)) or sum(minima) > total or sum(capacities) < total:
        raise TimingError("infeasible_allocation", "Requested allocation cannot satisfy minimums and frame capacities.")
    result = minima.copy()
    left = total - sum(result)
    while left:
        active = [i for i, cap in enumerate(capacities) if result[i] < cap]
        largest = max(weights[i] for i in active)
        scaled = {i: weights[i] / largest for i in active}
        denominator = math.fsum(scaled.values())
        quotas = {i: left * scaled[i] / denominator for i in active}
        grants = {i: min(capacities[i] - result[i], math.floor(quotas[i])) for i in active}
        for i, value in grants.items():
            result[i] += value
            left -= value
        if not left:
            break
        order = sorted(active, key=lambda i: (-(quotas[i] - math.floor(quotas[i])), i))
        changed = False
        for i in order:
            if left and result[i] < capacities[i]:
                result[i] += 1
                left -= 1
                changed = True
        if not changed and left:
            raise TimingError("infeasible_allocation", "No remaining frame capacity for allocation.")
    return result

def aligned_intervals(segments: Any, duration: Fraction, fps: Fraction, total_frames: int) -> tuple[list[dict], list[dict]]:
    if segments is None:
        return [{"id": "UNALIGNED", "kind": "unaligned_scaffold", "text": None, "start_seconds": 0.0, "end_seconds": float(duration),
                 "start_frame": 0, "end_frame_exclusive": total_frames, "frames": total_frames, "importance": 1.0,
                 "source_time_fractions": {"start": "0", "end": str(duration)}, "timing_provenance": "Full measured/estimated duration only. No script section or word alignment supplied."}], []
    if not isinstance(segments, list) or not segments:
        raise TimingError("invalid_segments", "segments must be a nonempty JSON list of explicitly timed script sections.")
    if len(segments) > MAX_SHOTS:
        raise TimingError("infeasible_segment_count", f"More than {MAX_SHOTS} supplied script segments exceeds the materialization limit.")
    intervals, omitted, cursor = [], [], Fraction(0)
    gap_count = 0
    def append_interval(kind: str, sid: str, start: Fraction, end: Fraction, text: str | None, importance: float, source_index: int | None, timing_basis: str = "supplied_unspecified"):
        first = half_up(start * fps)
        last = total_frames if end == duration else half_up(end * fps)
        item = {"id": sid, "kind": kind, "text": text, "start_seconds": float(start), "end_seconds": float(end),
                "start_frame": first, "end_frame_exclusive": last, "frames": last - first, "importance": importance,
                "source_segment_index": source_index, "source_time_fractions": {"start": str(start), "end": str(end)},
                "timing_basis": timing_basis if kind == "script_section" else "gap_between_supplied_windows",
                "timing_provenance": f"Caller-supplied {timing_basis} timestamps; internal boundaries rounded half up and final endpoint ceiled to cover all audio. No automatic word alignment was performed." if kind == "script_section" else "Gap between supplied timestamps; no words or intended visuals inferred."}
        if last == first:
            if kind == "script_section":
                raise TimingError("infeasible_subframe_section", f"Script section {sid} has no representable frame at this fps.", section=item)
            omitted.append(item)
        else:
            intervals.append(item)
    for index, segment in enumerate(segments, 1):
        if not isinstance(segment, dict) or not isinstance(segment.get("text"), str) or not segment["text"].strip():
            raise TimingError("invalid_segment_text", f"Section {index} needs nonempty text.")
        try:
            start = Fraction(str(segment["start_seconds"]))
            end = Fraction(str(segment["end_seconds"]))
        except (KeyError, ValueError, ZeroDivisionError):
            raise TimingError("invalid_segment_time", f"Section {index} needs finite numeric start_seconds and end_seconds; no timing is inferred.")
        if start < 0 or end <= start or end > duration:
            raise TimingError("invalid_segment_bounds", f"Section {index} must satisfy 0 <= start < end <= narration duration.")
        if start < cursor:
            raise TimingError("overlapping_segments", f"Section {index} overlaps a previous section or is out of chronological order.")
        timing_basis = segment.get("timing_basis", "supplied_unspecified")
        if timing_basis not in {"supplied_unspecified", "audio_alignment", "authored_visual_window"}:
            raise TimingError("invalid_timing_basis", f"Section {index} timing_basis must be supplied_unspecified, audio_alignment or authored_visual_window.")
        importance = finite_positive(segment.get("importance", 1.0), f"Section {index} importance")
        if start > cursor:
            gap_count += 1
            append_interval("unassigned_gap", f"GAP{gap_count:03d}", cursor, start, None, 1.0, None)
        append_interval("script_section", f"SEC{index:03d}", start, end, segment["text"], importance, index, timing_basis)
        cursor = end
    if cursor < duration:
        gap_count += 1
        append_interval("unassigned_gap", f"GAP{gap_count:03d}", cursor, duration, None, 1.0, None)
    return intervals, omitted

def beat_grid(duration: Fraction, fps: Fraction, bpm_value: Any = BPM) -> dict:
    bpm = parse_bpm(bpm_value)
    beat = Fraction(60, 1) / bpm
    try:
        beat_float, bar_float = float(beat), float(beat * BEATS_PER_BAR)
    except OverflowError:
        raise TimingError("infeasible_tempo_grid", "This positive BPM produces beat durations beyond finite output range; use a physically meaningful project tempo.")
    if not all(math.isfinite(v) and v > 0 for v in [beat_float, bar_float]):
        raise TimingError("infeasible_tempo_grid", "Beat duration is outside finite output range.")
    bpm_number = bpm.numerator if bpm.denominator == 1 else float(bpm)
    last_index = int(duration // beat)
    base = {"bpm": bpm_number, "bpm_fraction": {"numerator": bpm.numerator, "denominator": bpm.denominator}, "time_signature": "4/4", "beats_per_bar": BEATS_PER_BAR,
            "beat_seconds": beat_float, "beat_fraction": str(beat), "bar_seconds": bar_float,
            "origin_seconds": 0.0, "alignment": "Music grid at timeline zero; not a claim that speech is beat-aligned.",
            "quantization": "Each exact beat time is rounded independently to its nearest frame, half up; the audio grid remains exact."}
    if last_index + 1 > MAX_GRID_EVENTS:
        return {**base, "events_materialized": False, "beat_event_count": last_index + 1, "beat_events": [], "bar_events": [],
                "event_formula": f"beat i = i * {beat} seconds; bar j = j * {beat * BEATS_PER_BAR} seconds", "notice": "Grid represented parametrically to avoid excessive memory."}
    beats = [{"beat_index": i, "bar_index": i // 4, "beat_in_bar": i % 4 + 1, "seconds": float(i * beat), "nearest_frame": half_up(i * beat * fps)} for i in range(last_index + 1)]
    bars = [{"bar_index": b["bar_index"], "seconds": b["seconds"], "nearest_frame": b["nearest_frame"]} for b in beats if b["beat_in_bar"] == 1]
    return {**base, "events_materialized": True, "beat_event_count": len(beats), "beat_events": beats, "bar_events": bars}

def build_plan(narration: dict, fps_value: Any = "30", segments: Any = None, shots_override: int | None = None, override_reason: str | None = None, bpm_value: Any = BPM) -> dict:
    duration = duration_fraction(narration)
    seconds = finite_positive(duration, "Duration")
    fps = parse_fps(fps_value)
    frames = ceil_frames(duration * fps)
    bpm = parse_bpm(bpm_value)
    equation = equation_values(duration, bpm)
    if shots_override is not None:
        if type(shots_override) is not int or shots_override <= 0:
            raise TimingError("invalid_override", "shots_override must be a positive integer.")
        if not isinstance(override_reason, str) or not override_reason.strip():
            raise TimingError("override_reason_required", "An explicit shot-count override requires --override-reason with the approved decision text.")
    elif override_reason:
        raise TimingError("override_without_count", "An override reason requires a shots_override value.")
    chosen = shots_override if shots_override is not None else equation["rounded_shots"]
    equation.update({"chosen_shots": chosen, "override": {"shots": shots_override, "reason": override_reason.strip(), "provenance": "Explicit caller-supplied decision; approved bounded equation and original comparison preserved."} if shots_override is not None else None})
    if frames < chosen:
        raise TimingError("infeasible_frame_capacity", "There are fewer available frames than required actual shots. At least one frame per shot is required; no cues were substituted for shots.", equation=equation, total_frames=frames, fps=str(fps), duration_seconds=seconds)
    if chosen > MAX_SHOTS:
        raise TimingError("infeasible_materialization_limit", f"The requested {chosen} shots exceeds the {MAX_SHOTS} shot materialization limit. No partial timeline was generated.", equation=equation, total_frames=frames)
    sections, omitted = aligned_intervals(segments, duration, fps, frames)
    if chosen < len(sections):
        raise TimingError("infeasible_section_capacity", "There are fewer shots than supplied sections and nonzero-frame gaps. Combine section windows explicitly or use an approved count override; boundaries were not invented or merged.", chosen_shots=chosen, required_intervals=len(sections))
    weights = [finite_positive(s["importance"] * (s["end_seconds"] - s["start_seconds"]), "Section duration × importance") for s in sections]
    counts = allocate(chosen, weights, [1] * len(sections), [s["frames"] for s in sections])
    shots = []
    for section, count in zip(sections, counts):
        section["shot_count"] = count
        section["allocation_weight"] = section["importance"] * (section["end_seconds"] - section["start_seconds"])
        frame_lengths = allocate(section["frames"], [1.0] * count, [1] * count, [section["frames"]] * count)
        cursor = section["start_frame"]
        for frame_length in frame_lengths:
            shots.append({"id": f"SH{len(shots)+1:03d}", "kind": "shot", "section_id": section["id"],
                          "start_frame": cursor, "end_frame_exclusive": cursor + frame_length, "frames": frame_length,
                          "start_seconds": float(Fraction(cursor, 1) / fps), "end_seconds": float(Fraction(cursor + frame_length, 1) / fps),
                          "script_text": section["text"], "direction_status": "needs_visual_direction", "transition_to_next": None})
            cursor += frame_length
    timeline_duration = Fraction(frames, 1) / fps
    grid = beat_grid(duration, fps, bpm)
    return {"schema_version": "2.1", "kind": "motion_timing_scaffold", "status": "requires_semantic_alignment" if segments is None else "requires_shot_direction", "unit": "seconds",
            "narration": narration, "equation": equation,
            "timing": {"fps": {"numerator": fps.numerator, "denominator": fps.denominator, "value": float(fps)}, "frame_count": frames,
                       "duration_seconds": float(timeline_duration), "audio_duration_seconds": seconds,
                       "quantization_delta_seconds": float(timeline_duration - duration), "rounding": "ceil total frames to cover all narration samples; internal cues round half up",
                       "mean_shot_seconds_from_audio": seconds / chosen, "mean_shot_seconds_on_timeline": float(timeline_duration) / chosen,
                       "beat_seconds": grid["beat_seconds"], "bar_seconds": grid["bar_seconds"]},
            "grid": grid, "allocation_method": "At least one shot per explicit section/gap; distribute remaining shots by bounded largest remainder using duration × supplied importance. Within each interval distribute its exact frames by largest remainder, minimum one frame per actual shot.",
            "sections": sections, "omitted_subframe_gaps": omitted, "shots": shots,
            "alignment_notice": "Section times, if present, are supplied input. This helper performs no speech recognition or forced word alignment. Proposed shot boundaries are a timing scaffold, not measured visual events.",
            "direction_notice": "Every shot needs meaningful visual direction and a justified transition. Null transition_to_next means pending; use validate_timeline.py --require-directed after directing. No audio mood is inferred."}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--audio", help="Narration file to measure with ffprobe.")
    source.add_argument("--duration", help="Explicit estimated seconds; never labelled measured audio.")
    parser.add_argument("--fps", default="30", help="Frame rate, default 30; rational values such as 30000/1001 accepted.")
    parser.add_argument("--bpm", default="140", help="Positive project tempo; default140. The same tempo drives the bounded count and music grid.")
    parser.add_argument("--segments", help="JSON list of {text,start_seconds,end_seconds,importance?}; timestamps must be supplied.")
    parser.add_argument("--shots-override", type=int)
    parser.add_argument("--override-reason")
    parser.add_argument("--output", help="Write JSON here; otherwise print JSON to stdout.")
    args = parser.parse_args()
    try:
        narration = measure_audio(args.audio) if args.audio else estimated_duration(args.duration)
        segments = json.loads(Path(args.segments).read_text()) if args.segments else None
        plan = build_plan(narration, args.fps, segments, args.shots_override, args.override_reason, args.bpm)
        payload = json.dumps(plan, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.output:
            output = Path(args.output).expanduser()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(payload)
        else:
            sys.stdout.write(payload)
        return 0
    except TimingError as error:
        sys.stderr.write(json.dumps(error.result(), allow_nan=False) + "\n")
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.stderr.write(json.dumps({"status": "error", "code": "input_or_io_error", "message": str(error)}) + "\n")
    return 2

if __name__ == "__main__":
    raise SystemExit(main())
