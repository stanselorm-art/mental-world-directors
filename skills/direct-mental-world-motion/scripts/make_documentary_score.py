#!/usr/bin/env python3
"""Compose an original, chapter-aware local score from look_profile.json.

This is procedural synthesis, not a claim to recorded orchestral instruments.
All identity choices (tempo, instruments, timbre, density, rhythm, sting and room)
come from the validated profile. Editorial chapter energy comes from the film.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from look_profile import load_profile
from plan_timing import half_up
from sfx_kit import _wav

RATE = 48000


def instrument_family(name):
    value = name.casefold()
    if any(x in value for x in ("percussion", "drum", "wood", "brush")):
        return "wood_percussion" if "wood" in value or "brush" in value else "electronic_percussion"
    if any(x in value for x in ("string", "bow", "orchestra")):
        return "bowed_harmonics"
    if any(x in value for x in ("piano", "felt", "mallet")):
        return "damped_modal_keys"
    if "bass" in value:
        return "filtered_bass"
    if any(x in value for x in ("synth", "pulse", "electronic")):
        return "pulse_harmonics"
    return "neutral_modal_tone"


def synthesize_score(profile, *, total_frames, fps, chapters, sting_frame=0,
                     drop_frames=None, seed=61027):
    if not isinstance(profile, dict) or "_runtime" not in profile:
        profile = load_profile(profile)
    rate = Fraction(str(fps))
    if type(total_frames) is not int or total_frames <= 0 or rate <= 0:
        raise ValueError("Score needs a positive exact picture frame clock")
    count_fraction = Fraction(total_frames * RATE, 1) / rate
    if count_fraction.denominator != 1 or count_fraction > RATE * 3600:
        raise ValueError("Score must have an exact 48 kHz duration and be no longer than one hour")
    count = int(count_fraction)
    if not isinstance(chapters, list) or not chapters or chapters[0].get("start_frame") != 0:
        raise ValueError("Chapters must start at picture frame zero")
    previous = -1
    for chapter in chapters:
        start, energy = chapter.get("start_frame"), chapter.get("energy")
        if type(start) is not int or not previous < start < total_frames or not isinstance(chapter.get("id"), str):
            raise ValueError("Chapters need unique increasing frame starts and explicit IDs")
        if isinstance(energy, bool) or not isinstance(energy, (float, int)) or not .1 <= energy <= 1:
            raise ValueError("Chapter energy must be between 0.1 and 1")
        previous = start
    if type(sting_frame) is not int or not 0 <= sting_frame < total_frames:
        raise ValueError("Sting must start inside the picture")
    sound = profile["sound"]
    bpm = Fraction(str(sound["bpm"]))
    beat_samples = RATE * 60 / bpm
    division = sound["rhythm_division"]
    instruments = [(name, instrument_family(name)) for name in sound["instruments"]]
    rng = np.random.default_rng(seed)
    audio = np.zeros((count, 2), np.float32)
    events = []
    digital = any(token in (sound["timbre"] + " " + sound["genre"]).lower()
                  for token in ("digital", "electronic", "industrial", "pulse"))
    # Genre chooses harmonic vocabulary; neither branch encodes a company.
    intervals = (0, 3, 7, 10) if digital else (0, 4, 7, 11)
    chord_roots = (45, 41, 48, 43)
    chapter_samples = [half_up(Fraction(c["start_frame"] * RATE, 1) / rate) for c in chapters]

    def note(start, length, midi, amplitude, pan, family, label, chapter_id, beat=None):
        if start >= count:
            return
        length = max(1, int(length)); active = min(length, count - start)
        t = np.arange(active, dtype=np.float64) / RATE
        frequency = 440 * 2 ** ((midi - 69) / 12)
        phase = rng.uniform(0, 2 * np.pi)
        if family == "bowed_harmonics":
            phase_signal = 2 * np.pi * frequency * t + .12 * np.sin(2 * np.pi * 5.2 * t)
            body = sum(np.sin(n * phase_signal + phase / n) / n ** 1.5 for n in range(1, 7)) / 2
            envelope = np.minimum(t / .14, 1) * np.minimum((length / RATE - t) / .25, 1)
        elif family in {"damped_modal_keys", "neutral_modal_tone"}:
            body = (np.sin(2 * np.pi * frequency * t) + .28 * np.sin(2 * np.pi * frequency * 2.003 * t)
                    + .1 * np.sin(2 * np.pi * frequency * 3.017 * t)) / 1.38
            envelope = np.minimum(t / .003, 1) * np.exp(-t * (3.8 if family == "damped_modal_keys" else 2.8))
        elif family in {"pulse_harmonics", "filtered_bass"}:
            harmonics = (1, 3, 5, 7) if family == "pulse_harmonics" else (1, 2)
            body = sum(np.sin(2 * np.pi * frequency * n * t + phase) / n ** 1.7 for n in harmonics) / 1.5
            envelope = np.minimum(t / .006, 1) * np.exp(-t * (4.5 if family == "pulse_harmonics" else 2.4))
        else:
            noise = rng.normal(0, .25, active)
            body = (.75 * np.sin(2 * np.pi * (780 if family == "wood_percussion" else 110) * t)
                    + .25 * noise)
            envelope = np.minimum(t / .002, 1) * np.exp(-t * (32 if family == "wood_percussion" else 24))
        envelope = np.clip(envelope, 0, 1)
        envelope *= np.minimum(np.arange(active, 0, -1) / (RATE * .012), 1)
        gains = np.array([math.sqrt((1 - pan) / 2), math.sqrt((1 + pan) / 2)])
        audio[start:start + active] += (body * envelope * amplitude)[:, None] * gains
        events.append({"instrument": label, "synthesis_family": family, "midi": midi,
                       "start_sample": start, "rendered_samples": active,
                       "discarded_tail_samples": length - active, "chapter": chapter_id,
                       "beat": None if beat is None else str(beat), "amplitude": amplitude, "pan": pan})

    steps = math.ceil(Fraction(count, 1) / beat_samples * division)
    for step in range(steps):
        beat = Fraction(step, division); start = half_up(beat * beat_samples)
        if start >= count:
            continue
        chapter_index = max(i for i, value in enumerate(chapter_samples) if value <= start)
        chapter = chapters[chapter_index]
        root = chord_roots[chapter_index % len(chord_roots)]
        for index, (name, family) in enumerate(instruments):
            downbeat = step % (4 * division) == 0
            if not downbeat and rng.random() > sound["score_density"]:
                continue
            midi = root + intervals[(step + index) % len(intervals)]
            if family == "filtered_bass": midi -= 12
            if family == "damped_modal_keys": midi += 12
            duration = beat_samples * (Fraction(9, 2) if family == "bowed_harmonics" else Fraction(5, 4))
            if family == "bowed_harmonics" and not downbeat:
                continue
            amplitude = (.065 if "percussion" not in family else .035) * chapter["energy"]
            pan = 0 if family == "filtered_bass" else (-.42 if index % 2 == 0 else .42)
            note(start, half_up(duration), midi, amplitude, pan, family, name, chapter["id"], beat)
    sting_start = half_up(Fraction(sting_frame * RATE, 1) / rate)
    for index, semitones in enumerate(sound["sting_notes"]):
        note(sting_start + half_up(Fraction(index, 2) * beat_samples), half_up(beat_samples),
             60 + semitones, .09, -.25 + .5 * index / max(1, len(sound["sting_notes"]) - 1),
             instruments[0][1], "profile sonic signature", "title_sting")
    # Finite profile-driven room, separately reported from the SFX room path.
    delay = round(sound["reverb_delay_ms"] * RATE / 1000)
    decay = sound["reverb_decay"]
    if delay and decay:
        dry = audio.copy()
        for multiple in (1, 2):
            shift = delay * multiple
            if shift < count: audio[shift:] += dry[:-shift] * decay ** multiple
        audio /= 1 + decay + decay ** 2
    drops = []
    for first, last in drop_frames or []:
        if type(first) is not int or type(last) is not int or not 0 <= first < last <= total_frames:
            raise ValueError("Music drops need valid half-open picture frame ranges")
        a, b = half_up(Fraction(first * RATE, 1) / rate), half_up(Fraction(last * RATE, 1) / rate)
        ramp = min(round(.06 * RATE), (b - a) // 2)
        audio[a:b] = 0
        if ramp and a >= ramp: audio[a-ramp:a] *= np.linspace(1, 0, ramp)[:, None]
        if ramp and b + ramp <= count: audio[b:b+ramp] *= np.linspace(0, 1, ramp)[:, None]
        drops.append({"start_frame": first, "end_frame": last, "start_sample": a, "end_sample": b})
    fade = min(round(.35 * RATE), count // 2)
    audio[:fade] *= np.linspace(0, 1, fade)[:, None]
    audio[-fade:] *= np.linspace(1, 0, fade)[:, None]
    peak = float(np.max(np.abs(audio)))
    gain = .5 / peak if peak else 1
    audio *= gain
    if not np.isfinite(audio).all() or peak <= 0:
        raise ValueError("Score did not produce finite non-silent audio")
    report = {"schema": "documentary-procedural-score/1", "authorship": "Original local procedural composition; no sampled song or loop",
              "profile_sha256": profile["_runtime"]["sha256"], "sound_identity": sound,
              "sample_rate": RATE, "sample_count": count, "fps": str(rate), "total_frames": total_frames,
              "bpm": float(bpm), "beat_samples_exact": str(beat_samples), "seed": seed,
              "genre_vocabulary": "minor-seventh" if digital else "major-seventh",
              "instrument_mapping": [{"requested": name, "synthesis_family": family,
                                      "performed_recording": False} for name, family in instruments],
              "chapters": chapters, "events": events, "music_drops": drops,
              "room": {"description": sound["reverb_space"], "delay_samples": delay, "decay": decay},
              "pre_scale_peak": peak, "documented_linear_scale": gain, "sample_peak": float(np.max(np.abs(audio))),
              "listening_review": "not_performed", "limits": ["Named instruments are procedural approximations, not recorded performances.",
              "Composition-grid evidence is not a perceptual tempo or artistic-quality assessment."]}
    return audio, report


def make_score(profile_path, timeline_path, output):
    timeline = json.loads(Path(timeline_path).read_text())
    output = Path(output).resolve(); sidecar = output.with_suffix(".json")
    if output.exists() or sidecar.exists() or output.is_symlink() or sidecar.is_symlink():
        raise ValueError("Use a new score WAV and report path")
    audio, report = synthesize_score(profile_path, total_frames=timeline["total_frames"], fps=timeline["fps"],
                                    chapters=timeline["chapters"], sting_frame=timeline.get("sting_frame", 0),
                                    drop_frames=timeline.get("music_drops"), seed=timeline.get("seed", 61027))
    output.parent.mkdir(parents=True, exist_ok=True); _wav(output, audio)
    report.update(output=str(output), sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    sidecar.write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--look-profile", required=True)
    parser.add_argument("--timeline", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = make_score(args.look_profile, args.timeline, args.out)
    print(json.dumps({"sample_count": result["sample_count"], "bpm": result["bpm"], "sha256": result["sha256"]}))
