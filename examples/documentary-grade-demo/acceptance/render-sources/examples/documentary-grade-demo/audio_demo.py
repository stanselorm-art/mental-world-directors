#!/usr/bin/env python3
"""Offline Northline demonstration audio: bundled speech, original score, four stems.

The stock synthetic narration was baked once with a local Flite installation.
Production only decodes the bundled FLAC with the existing FFmpeg executable.
No synthesizer, voice weights, model download, network request or hosted service
is used here. Numeric checks do not establish narration performance or beauty.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import wave

import numpy as np

DEMO_DIR = Path(__file__).resolve().parent
REPO = DEMO_DIR.parents[1]
SCRIPTS = REPO / "skills" / "direct-mental-world-motion" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from media_tools import resolve_tool, tool_command
from plan_timing import measure_audio, half_up, parse_fps, equation_values
from mix_audio import mix_audio, wav_stats
from sfx_kit import render_events

BUNDLE_DIR = DEMO_DIR / "assets" / "voice"
RATE = 48000
BPM = 140
SCORE_SEED = 731
SCRIPT = (
    "Every delay hides a system. At Northline, orders crossed seven desks before "
    "they reached the workshop. One missing note stopped the line. So the team "
    "replaced the handoffs with a single shared record. Fewer steps. Clear "
    "ownership. Work moving again."
)


def _hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for part in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


def _json(path, data):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, allow_nan=False, ensure_ascii=False)
        stream.write("\n")


def _project_root(out):
    root = Path(out).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Create the project output root first; helpers own fresh subdirectories only")
    return root


def _fresh(root, name):
    path = root / name
    if path.exists() or path.is_symlink():
        raise ValueError(f"Existing audio work is preserved: use a fresh project ({path})")
    return path


def _bundle():
    """Verify bytes and declared synthesis timing; this is not voice authentication."""
    base = Path(BUNDLE_DIR).resolve()
    demo = base.parents[1]
    timing_path = base / "timing.json"
    data = json.loads(timing_path.read_text(encoding="utf-8"))
    if data.get("schema") != "mental-world-demo-synthetic-voice/1":
        raise ValueError("Unsupported bundled narration timing schema")
    if data.get("script") != SCRIPT or data.get("timing_basis") != "synthetic_timing":
        raise ValueError("Bundled script/timing basis does not match the canonical demo")
    inputs = {str(timing_path): _hash(timing_path)}
    for field, filename in (("voice", "northline-narration.flac"), ("script", "script.txt")):
        if data.get(field + "_file") != filename:
            raise ValueError("Bundled narration filenames must use the fixed local assets")
        path = (base / filename).resolve()
        if not path.is_relative_to(demo) or not path.is_file():
            raise ValueError("Bundled narration asset is missing or escapes its directory")
        actual = _hash(path)
        if actual != data.get(field + "_sha256"):
            raise ValueError(f"Bundled {field} SHA256 mismatch")
        inputs[str(path)] = actual
    script = base / "script.txt"
    if script.read_text(encoding="utf-8") != SCRIPT + "\n":
        raise ValueError("Bundled script bytes must contain the exact original text plus newline")
    project_script = demo / "script.txt"
    if project_script.exists():
        if project_script.read_text(encoding="utf-8") != SCRIPT + "\n":
            raise ValueError("Demo script differs from the baked narration; do not silently reuse its timings")
        inputs[str(project_script)] = _hash(project_script)
    for entry in data.get("notices", []):
        relative = Path(entry["path"])
        path = (base / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(demo) or not path.is_file():
            raise ValueError("Bundled licence evidence is missing or outside the demo")
        if _hash(path) != entry.get("sha256"):
            raise ValueError("Bundled licence evidence SHA256 mismatch")
        inputs[str(path)] = _hash(path)
    if not data.get("notices"):
        raise ValueError("Bundled narration requires its actual licence notice")
    source = data.get("source_pcm", {})
    if (source.get("sample_rate"), source.get("sample_count"), source.get("channels"),
        source.get("sample_width")) != (16000, 232240, 1, 2):
        raise ValueError("Unexpected baked narration PCM dimensions")
    seconds = Fraction(source["sample_count"], source["sample_rate"])
    words = data.get("words")
    if not isinstance(words, list) or len(words) != len(SCRIPT.split()):
        raise ValueError("Bundled word inventory must cover the complete canonical script")
    previous = 0.0
    for index, (word, token) in enumerate(zip(words, SCRIPT.split())):
        start, end = word.get("start"), word.get("end")
        if (word.get("index") != index or word.get("text") != token or
                word.get("normalized_text") != re.sub(r"[^a-z]", "", token.lower())):
            raise ValueError("Bundled word order/text does not match the complete script")
        if (type(start) not in (int, float) or type(end) not in (int, float) or
                not math.isfinite(start) or not math.isfinite(end) or
                not previous <= start < end <= float(seconds)):
            raise ValueError("Invalid or overlapping bundled synthesis word times")
        previous = end
    return data, inputs


def _unchanged(inputs):
    for path, expected in inputs.items():
        if not Path(path).is_file() or _hash(path) != expected:
            raise ValueError(f"Audio source changed during production: {path}")


def _decode(binary, source, *, rate, codec):
    command = tool_command(binary, ["-hide_banner", "-loglevel", "error", "-nostdin",
        "-protocol_whitelist", "file,pipe", "-i", str(source), "-map", "0:a:0",
        "-vn", "-sn", "-dn", "-ac", "1", "-ar", str(rate), "-c:a", codec,
        "-f", "s16le" if codec == "pcm_s16le" else "s24le", "pipe:1"])
    result = subprocess.run(command, capture_output=True, check=False, timeout=60, shell=False)
    if result.returncode:
        raise ValueError("Bundled speech decode failed: " + result.stderr.decode("utf-8", "replace")[-4000:])
    return result.stdout, command


def prepare_audio(out, fps=24, ffmpeg=None, ffprobe=None):
    """Decode and measure the unpadded canonical master inside an existing project.

    Returns actual paths and measured sample timing. The PCM sample count and
    payload are checked directly; the shared helper independently measures the
    saved WAV, with its PCM fallback when FFprobe is absent. Words keep Flite's
    synthesis metadata without inventing
    perceptual alignment or lengthening sub-frame words.
    """
    root = _project_root(out)
    target = _fresh(root, "audio-source")
    rate = parse_fps(fps)
    data, inputs = _bundle()
    binary = resolve_tool("ffmpeg", ffmpeg, required=True)
    source = Path(BUNDLE_DIR).resolve() / data["voice_file"]
    original, command_original = _decode(binary, source, rate=16000, codec="pcm_s16le")
    if (len(original) != 232240 * 2 or
            hashlib.sha256(original).hexdigest() != data["source_pcm"]["payload_sha256"]):
        raise ValueError("Decoded FLAC samples differ from the recorded original synthesis payload")
    decoded, command_resample = _decode(binary, source, rate=RATE, codec="pcm_s24le")
    expected_samples = 232240 * 3
    if len(decoded) != expected_samples * 3:
        raise ValueError("Resampling did not preserve the exact unpadded narration duration")
    _unchanged(inputs)
    target.mkdir()
    voice = target / "narration.wav"
    with wave.open(str(voice), "wb") as stream:
        stream.setparams((1, 3, RATE, expected_samples, "NONE", "not compressed"))
        stream.writeframes(decoded)
    narration = measure_audio(voice, ffmpeg=binary, ffprobe=ffprobe)
    if narration["duration_fraction"] != {"numerator": 2903, "denominator": 200}:
        raise ValueError("Measured narration WAV does not preserve the canonical source duration")
    with wave.open(str(voice), "rb") as stream:
        if (stream.getframerate(), stream.getnchannels(), stream.getsampwidth(), stream.getnframes()) != (RATE, 1, 3, expected_samples):
            raise ValueError("Saved narration WAV sample dimensions changed")
        payload_hash = hashlib.sha256(stream.readframes(expected_samples + 1)).hexdigest()
    if payload_hash != hashlib.sha256(decoded).hexdigest() or _hash(voice) != narration["sha256"]:
        raise ValueError("Saved narration WAV payload differs from the actual decoder output")
    words, conflicts = [], []
    for original_word in data["words"]:
        word = dict(original_word)
        word.update({"start_seconds": word["start"], "end_seconds": word["end"],
                     "start_frame": half_up(Fraction(str(word["start"])) * rate),
                     "end_frame": half_up(Fraction(str(word["end"])) * rate)})
        if word["end_frame"] <= word["start_frame"]:
            conflicts.append({"index": word["index"], "text": word["text"],
                              "reason": "Word has no positive full-frame interval; review a phrase hold without inventing a timestamp"})
        words.append(word)
    timing = {"schema": "mental-world-demo-word-cues/1", "timing_basis": "synthetic_timing",
        "method": data["timing_method"], "limitations": data["timing_limitations"],
        "fps": str(rate), "rounding": "Exact decimal seconds times fps, half up; global half-open intervals",
        "script": SCRIPT, "script_sha256": data["script_sha256"], "voice_sha256": narration["sha256"],
        "duration_seconds": narration["duration_seconds"], "words": words, "frame_conflicts": conflicts}
    _json(target / "word-cues.json", timing)
    report = {"schema": "mental-world-demo-audio-source/1", "status": "decoded_measured",
        "voice_path": str(voice), "sample_rate": RATE, "sample_count": expected_samples,
        "decoded_pcm_sha256": payload_hash, "payload_verified": True,
        "duration_seconds": narration["duration_seconds"], "narration": narration,
        "timing": timing, "timing_path": str(target / "word-cues.json"),
        "source_inputs": inputs, "source_voice": data["engine"],
        "commands": [command_original, command_resample], "padding_samples": 0,
        "time_stretching": False, "runtime_synthesis": False, "network_used": False,
        "listening_review": "not_performed", "performance_limit": "Stock synthetic 16 kHz Flite speech; human performance quality is not established by decode or timing metadata",
        "report_path": str(target / "source-report.json")}
    _unchanged(inputs)
    _json(target / "source-report.json", report)
    return report


def synthesize_score(sample_count, timing, *, seed=SCORE_SEED):
    """Compose original polyphonic music on an exact 140 BPM grid.

    This small demo score is intentionally bounded to sixty seconds. Musical
    events are newly synthesized locally, not an existing song or a reused loop.
    The beat grid is proof of composition tempo, not a listening assessment.
    """
    if type(sample_count) is not int or not 1 <= sample_count <= RATE * 60:
        raise ValueError("The short demo score requires 1–2880000 samples")
    if type(seed) is not int or not 0 <= seed < 2 ** 64:
        raise ValueError("Score seed must be an unsigned 64-bit integer")
    words = timing["words"]
    if [item["text"] for item in words] != SCRIPT.split():
        raise ValueError("Narrative score must use the canonical complete word timing")
    rng = np.random.default_rng(seed)
    audio = np.zeros((sample_count, 2), dtype=np.float64)
    beat_samples = Fraction(RATE * 60, BPM)
    events = []
    chords = [(57, 60, 64, 71), (53, 57, 60, 64), (50, 53, 57, 64),
              (52, 56, 59, 62), (57, 60, 64, 67), (60, 64, 67, 71),
              (53, 57, 60, 67), (60, 64, 67, 69), (60, 64, 67, 72)]

    def add(instrument, beat, length_beats, midi, amplitude, pan):
        start = half_up(beat * beat_samples)
        if start >= sample_count:
            return
        full = max(1, half_up(length_beats * beat_samples))
        count = min(full, sample_count - start)
        t = np.arange(count, dtype=np.float64) / RATE
        frequency = 440 * 2 ** ((midi - 69) / 12) if midi is not None else None
        phase = rng.uniform(0, 2 * np.pi)
        if instrument == "warm_pad":
            detune = rng.uniform(-.0018, .0018)
            body = (np.sin(2 * np.pi * frequency * (1 + detune) * t + phase) +
                    .24 * np.sin(2 * np.pi * frequency * 2.002 * t + phase / 2) +
                    .10 * np.sin(2 * np.pi * frequency * 3 * t)) / 1.34
            envelope = np.minimum(t / .12, 1) * np.minimum((full / RATE - t) / .24, 1)
            envelope = np.maximum(envelope, 0) ** .75
        elif instrument == "felt_mallet":
            body = (np.sin(2 * np.pi * frequency * t + .7 * np.sin(2 * np.pi * frequency * 2 * t) * np.exp(-8 * t)) +
                    .18 * np.sin(2 * np.pi * frequency * 3.01 * t)) / 1.18
            envelope = np.minimum(t / .003, 1) * np.exp(-t * 6.5)
        elif instrument == "rounded_bass":
            body = (np.sin(2 * np.pi * frequency * t) + .18 * np.sin(2 * np.pi * frequency * 2 * t)) / 1.18
            envelope = np.minimum(t / .012, 1) * np.exp(-t * 2.8)
        elif instrument == "brush":
            noise = rng.normal(0, .22, count + 1)
            body = np.diff(noise)
            envelope = np.minimum(t / .002, 1) * np.exp(-t * 34)
        else:
            raise ValueError("Unknown original score instrument")
        # Every rendered note receives a short end release, including clipped
        # tails. The final programme fade below is independent and disclosed.
        envelope *= np.minimum(np.arange(count, 0, -1) / max(1, int(.012 * RATE)), 1)
        mono = body * envelope * amplitude
        gains = np.array([math.sqrt((1 - pan) / 2), math.sqrt((1 + pan) / 2)])
        audio[start:start + count] += mono[:, None] * gains
        events.append({"instrument": instrument, "midi": midi, "beat": str(beat),
            "sample": start, "seconds": start / RATE, "duration_beats": str(length_beats),
            "rendered_samples": count, "discarded_tail_samples": full - count,
            "amplitude": amplitude, "pan": pan})

    beats = int(math.ceil(Fraction(sample_count, 1) / beat_samples))
    for bar, beat in enumerate(range(0, beats, 4)):
        chord = chords[min(bar, len(chords) - 1)]
        for voice, midi in enumerate(chord):
            add("warm_pad", Fraction(beat), Fraction(19, 4), midi,
                .038, [-.62, .38, -.24, .68][voice])
    for beat in range(beats):
        chord = chords[min(beat // 4, len(chords) - 1)]
        if beat % 2 == 0:
            add("rounded_bass", Fraction(beat), Fraction(7, 4), chord[0] - 12, .105, 0)
        add("brush", Fraction(beat), Fraction(1, 3), None, .025, -.3 if beat % 2 else .3)
        for half in range(2):
            midi = chord[(beat * 2 + half) % len(chord)] + 12
            add("felt_mallet", Fraction(2 * beat + half, 2), Fraction(5, 4), midi,
                .040 if beat >= 20 else .028, -.4 if half else .4)

    positions = np.arange(sample_count, dtype=np.float64) / RATE
    # The stop -> shared-record reversal controls arrangement energy using the
    # actual baked words. Notes still begin on the exact 140 BPM beat grid.
    stop = float(words[19]["start"])
    turn = float(words[22]["start"])
    shared = float(words[31]["start"])
    last = sample_count / RATE
    points = [(0.0, .62), (float(words[16]["start"]), .82), (stop + .10, .18),
              (turn, .18), (turn + .42, .78), (shared, 1.0), (last, 1.0)]
    if last <= shared:
        # A score fixture may be shorter; clip/interpolate the same authored
        # envelope rather than reorder its narrative anchors.
        points = [p for p in points[:-1] if p[0] < last] + [(last, .62)]
    envelope = np.interp(positions, [p[0] for p in points], [p[1] for p in points])
    envelope *= np.minimum(positions / .16, 1) * np.minimum((last - positions) / .42, 1)
    audio *= envelope[:, None]
    pre_peak = float(np.max(np.abs(audio)))
    scale = min(1.0, .50 / pre_peak) if pre_peak else 1.0
    audio *= scale
    result = audio.astype(np.float32)
    report = {"schema": "mental-world-demo-score/1", "authorship": "Original deterministic procedural composition for the fictional Northline demo; no sampled song or loop",
        "bpm": BPM, "meter": "4/4", "sample_rate": RATE, "sample_count": sample_count,
        "seed": seed, "beat_samples_fraction": str(beat_samples),
        "beat_samples": [half_up(Fraction(beat) * beat_samples) for beat in range(beats)],
        "tempo_evidence": "All note onsets derive from the exact rational 140 BPM grid and half-up sample quantization; no filename-based or listening-based tempo claim",
        "instruments": ["warm_pad", "felt_mallet", "rounded_bass", "brush"],
        "chords_midi": [list(chord) for chord in chords], "events": events,
        "narrative_envelope": [{"seconds": sec, "gain": gain} for sec, gain in points],
        "narrative_sources": {"stop_word_index": 19, "turn_word_index": 22, "shared_word_index": 31},
        "entry_fade_seconds": .16, "exit_fade_seconds": .42,
        "pre_scale_sample_peak": pre_peak, "scale": scale,
        "sample_peak": float(np.max(np.abs(result))),
        "note_tail_policy": "Clip only at the exact picture endpoint; retain explicit discarded-tail sample counts",
        "listening_review": "not_performed"}
    return result, report


def _write_stereo24(path, samples):
    if samples.ndim != 2 or samples.shape[1] != 2 or not np.isfinite(samples).all():
        raise ValueError("Score must contain finite stereo samples")
    if float(np.max(np.abs(samples))) >= 1:
        raise ValueError("Score would clip PCM24; reduce its authored gain")
    values = np.rint(samples.astype(np.float64) * (2 ** 23)).astype(np.int32)
    packed = np.stack((values & 255, (values >> 8) & 255, (values >> 16) & 255), axis=-1).astype(np.uint8)
    with wave.open(str(path), "wb") as stream:
        stream.setparams((2, 3, RATE, len(samples), "NONE", "not compressed"))
        stream.writeframes(packed.tobytes())


def build_audio(out, plan, events, *, ffmpeg=None, ffprobe=None):
    """Build score + explicit semantic SFX, then run the existing verified mixer.

    ``out`` is the existing final project root, never a renamed staging tree.
    ``plan`` is mental-world-demo-plan/1 and ``events`` is the complete authored
    mental-world-sfx-events/1 document. The supplied visual IDs/times are retained.
    Four processed pre-master stems plus the mastering chain reconstruct the
    final master; their raw sum is only the premaster.
    """
    root = _project_root(out)
    score_dir = _fresh(root, "audio-score")
    cue_dir = _fresh(root, "audio-cues")
    mix_dir = _fresh(root, "audio")
    if not isinstance(plan, dict) or plan.get("schema") != "mental-world-demo-plan/1":
        raise ValueError("Expected normalized mental-world-demo-plan/1")
    fps = parse_fps(plan.get("fps"))
    frames = plan.get("total_frames")
    if type(frames) is not int or frames < 1:
        raise ValueError("Demo plan needs a positive integer frame count")
    if plan.get("timing_basis") != "synthetic_timing":
        raise ValueError("The baked demonstration uses synthetic timing, not a forced-alignment claim")
    prepared_path = root / "audio-source" / "source-report.json"
    prepared = json.loads(prepared_path.read_text(encoding="utf-8"))
    voice = Path(prepared["voice_path"]).resolve()
    if voice != (root / "audio-source" / "narration.wav").resolve():
        raise ValueError("Prepared voice must be the unpadded canonical project master")
    measured = measure_audio(voice, ffmpeg=ffmpeg, ffprobe=ffprobe)
    supplied = plan.get("narration", {})
    if (supplied.get("sha256") != measured["sha256"] or
            Path(supplied.get("path", "")).resolve() != voice or
            prepared["narration"]["sha256"] != measured["sha256"]):
        raise ValueError("Plan/prepared narration does not match the actual canonical WAV")
    equation = equation_values(Fraction(2903, 200), BPM)
    if (measured["duration_fraction"] != {"numerator": 2903, "denominator": 200} or
            plan.get("formula", {}).get("bpm") != BPM or
            plan.get("formula", {}).get("rounded_shots") != equation["rounded_shots"] or
            len(plan.get("shots", [])) != equation["rounded_shots"]):
        raise ValueError("Demo plan must preserve the measured narration and approved 140 BPM shot count")
    endpoint = Fraction(frames * RATE, 1) / fps
    sample_count = -(-endpoint.numerator // endpoint.denominator)
    if sample_count < prepared["sample_count"]:
        raise ValueError("Picture would truncate the canonical narration")
    event_document = json.loads(Path(events).read_text(encoding="utf-8")) if isinstance(events, (str, Path)) else events
    if (not isinstance(event_document, dict) or event_document.get("schema") != "mental-world-sfx-events/1" or
            parse_fps(event_document.get("fps")) != fps or event_document.get("total_frames") != frames):
        raise ValueError("Semantic SFX events must match the actual plan frame grid")
    data, inputs = _bundle()
    word_cues_path = root / "audio-source" / "word-cues.json"
    inputs.update({str(prepared_path): _hash(prepared_path), str(voice): measured["sha256"],
                   str(word_cues_path): _hash(word_cues_path), str(Path(__file__).resolve()): _hash(__file__)})
    if prepared["timing"]["words"] != json.loads(word_cues_path.read_text(encoding="utf-8"))["words"]:
        raise ValueError("Prepared timing artifact changed")
    for actual, baked in zip(prepared["timing"]["words"], data["words"]):
        if any(actual.get(key) != baked[key] for key in ("index", "text", "start", "end")):
            raise ValueError("Prepared timings differ from the actual synthesis metadata")
    score, score_report = synthesize_score(sample_count, prepared["timing"])
    score_dir.mkdir()
    music = score_dir / "music-original.wav"
    _write_stereo24(music, score)
    score_report["rendered_wave"] = {"path": str(music), **wav_stats(music, expected_samples=sample_count)}
    _json(score_dir / "score.json", score_report)
    _json(score_dir / "sfx-events.json", event_document)
    cues = render_events(score_dir / "sfx-events.json", cue_dir, ffmpeg=ffmpeg)
    if cues["sample_count"] != sample_count:
        raise ValueError("SFX bus does not cover the exact picture sample endpoint")
    mixed = mix_audio(voice, music, cue_dir / "sfx.wav", cue_dir / "ambience.wav", mix_dir,
                      samples=sample_count, sub=cue_dir / "sub.wav", voice_prepared=False,
                      ffmpeg=ffmpeg, ffprobe=ffprobe, music_gain_db=-12,
                      sfx_gain_db=-3, ambience_gain_db=-6)
    _unchanged(inputs)
    report = {"schema": "mental-world-demo-audio/1", "status": "technical_checks_passed_review_required",
        "sample_rate": RATE, "sample_count": sample_count, "bpm": BPM,
        "voice_path": str(voice), "master_path": str(mix_dir / "mix_master.wav"),
        "aac_path": str(mix_dir / "mix_aac_320k.m4a"),
        "stems": {name: str(mix_dir / f"{name}.wav") for name in ("voice", "music", "sfx", "ambience")},
        "mix_report_path": str(mix_dir / "mix_report.json"), "cue_report_path": str(cue_dir / "cues.json"),
        "score_report_path": str(score_dir / "score.json"), "source_inputs": inputs,
        "narration_padding_in_stem_samples": sample_count - prepared["sample_count"],
        "unpadded_narration_sample_count": prepared["sample_count"],
        "pcm_loudness": mixed["mastering"]["pcm_measurement"], "aac_loudness": mixed["mastering"]["aac_measurement"],
        "reconstruction": mixed["reconstruction"], "listening_review": "not_performed",
        "scope": "PCM/AAC test-encode technical evidence; measure the actual later muxed film separately. Synthetic narration performance, intelligibility and sound-to-picture fit still require review.",
        "report_path": str(mix_dir / "demo-audio.json")}
    _json(mix_dir / "demo-audio.json", report)
    return report
