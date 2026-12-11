#!/usr/bin/env python3
"""Seeded local sound synthesis and sample-exact, rights-aware event rendering.

generate_sound() returns a finite mono float32 array. Event rendering writes
equal-length stereo PCM24 sfx/sub/ambience buses; sub is an auxiliary bus that
the mixer folds into the final SFX stem. No sound is downloaded or inferred from
an uninspected picture. A peak measurement is not a listening review.
"""
# Local adaptation of 99phx/documentary-collage-motion at
# c2c32f4f26680fad736008cfea066403c24473c7, skills/documentary-collage-motion/
# scripts/synth_foley.py and references/05-typography-and-modules.md,
# references/09-v2-physical-craft-and-seams.md. Copyright (c) 2026 Paul Dantas.
# MIT notice retained in third_party/documentary-collage-motion/LICENSE.
from __future__ import annotations

import argparse
import copy
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np

from asset_manifest import load_manifest, require_asset, file_sha256
from cc0_sfx import load_inventory as load_cc0_inventory, select_asset as select_cc0_asset, require_asset as require_cc0_asset
from media_tools import resolve_tool, tool_command

SCHEMA = "mental-world-sfx-events/1"
SAMPLE_RATE = 48000
MAX_EFFECT_SECONDS = 60
# The last three supply literal object and fire sounds from the sync map.
# Parameters follow the same validation and brand overrides as the original kit.
FOLEY_PARAMETERS = {
    "paper_rip": {"brightness": .62},
    "brass_clank": {"frequency": 607, "decay": 6.5},
    "stamp_slam": {"frequency_start": 185, "frequency_end": 40, "decay": 5},
    "pen_scratch": {"brightness": .83},
    "page_flip": {"brightness": .55},
    "paper_crinkle": {"brightness": .75},
    "zipper": {"frequency_start": 105, "frequency_end": 285},
    "marker_slash": {"brightness": .4},
    "typewriter_click": {"frequency": 2350, "decay": 7},
    "soft_ui_pop": {"frequency": 485, "decay": 5},
    "low_thud": {"frequency_start": 140, "frequency_end": 38, "decay": 4},
    "burn_crackle": {"brightness": .57},
    "coin": {"frequency": 1380, "decay": 5},
    "sonar": {"frequency": 915, "decay": 4},
}
BASS_EFFECTS = {"impact", "sub_hit", "low_thud", "stamp_slam", "brass_clank"}
CATEGORIES = (
    "whoosh", "riser", "sub_hit", "impact", "paper_rustle", "page_turn",
    "mechanical_click", "ratchet", "typewriter", "camera_shutter", "glitch", "room_tone",
)
SUPPORTED_CATEGORIES = CATEGORIES + tuple(FOLEY_PARAMETERS)

# category, default duration, event gain, frame offset, anchor convention.
_PLACEMENTS = {
    "camera.parallax_push": ("room_tone", 2, -26, 0, "start"),
    "camera.lateral_drift": ("room_tone", 2, -28, 0, "start"),
    "camera.rack_focus": ("mechanical_click", .12, -22, 0, "peak"),
    "camera.whip_pan": ("whoosh", .55, -12, -2, "peak"),
    "camera.snap_zoom": ("impact", .35, -12, 0, "peak"),
    "camera.orbit_reveal": ("riser", .8, -18, -1, "peak"),
    "camera.tilt_reveal": ("riser", .7, -21, -1, "peak"),
    "camera.map_flyover": ("whoosh", 1, -24, 0, "peak"),
    "camera.document_slide": ("paper_rustle", .4, -18, 0, "peak"),
    "camera.photo_flip": ("page_turn", .55, -17, 0, "peak"),
    "camera.push_through_layer": ("whoosh", .65, -15, -1, "peak"),
    "transition.fade": ("room_tone", .6, -28, 0, "start"),
    "transition.dissolve": ("paper_rustle", .5, -24, 0, "peak"),
    "transition.foreground_match_cut": ("mechanical_click", .12, -19, 0, "peak"),
    "transition.wipe": ("whoosh", .45, -16, -2, "peak"),
    "transition.iris": ("camera_shutter", .25, -20, 0, "peak"),
    "transition.passing": ("whoosh", .55, -16, -2, "peak"),
    "type.pop": ("mechanical_click", .08, -24, 0, "peak"),
    "graphic.document_callout": ("paper_rustle", .3, -20, 0, "peak"),
    "graphic.newspaper_headline": ("page_turn", .5, -20, 0, "peak"),
    "graphic.quote_card": ("paper_rustle", .3, -23, 0, "peak"),
    "graphic.map_route": ("ratchet", .5, -25, 0, "peak"),
    "graphic.counter": ("typewriter", .4, -26, 0, "peak"),
    "graphic.timeline_bar": ("mechanical_click", .12, -25, 0, "peak"),
    "graphic.comparison_split": ("impact", .3, -22, 0, "peak"),
    "graphic.lower_third": ("paper_rustle", .25, -24, 0, "peak"),
    "graphic.data_chart": ("mechanical_click", .12, -25, 0, "peak"),
    "graphic.chapter_card": ("page_turn", .4, -23, 0, "peak"),
    "graphic.title_sting": ("impact", .35, -20, 0, "peak"),
    "graphic.end_card": ("sub_hit", .4, -23, 0, "peak"),
}
_COLLAGE = {
    "graphic.flash_word": ("soft_ui_pop", .09, -25, 0, "start"),
    "graphic.typewriter_selection": ("typewriter_click", .045, -26, 0, "start"),
    "graphic.hand_drawn_callout": ("pen_scratch", .36, -23, 0, "start"),
    "graphic.vertical_odometer": ("typewriter_click", .045, -27, 0, "start"),
    "graphic.radar_tags": ("soft_ui_pop", .09, -25, 0, "start"),
    "graphic.speech_stamp_pop": ("soft_ui_pop", .09, -24, 0, "start"),
    "graphic.ink_bleed": ("pen_scratch", .32, -26, 0, "start"),
    "graphic.graphic_metaphor": ("soft_ui_pop", .09, -26, 0, "start"),
}
# Keep the original published maps stable for existing clients.
_PLACEMENT_FIELDS = ("category", "duration", "gain_db", "offset_frames", "anchor")
DEFAULT_PLACEMENTS = {name: dict(zip(_PLACEMENT_FIELDS, row)) for name, row in _PLACEMENTS.items()}
COLLAGE_PLACEMENTS = {name: dict(zip(_PLACEMENT_FIELDS, row)) for name, row in _COLLAGE.items()}
PLACEMENTS = {**DEFAULT_PLACEMENTS, **COLLAGE_PLACEMENTS}

PARAMETERS = {
    **FOLEY_PARAMETERS,
    "whoosh": {"frequency_start": 300, "frequency_end": 3000, "peak_position": .7, "noise_mix": .8},
    "riser": {"frequency_start": 90, "frequency_end": 1600, "peak_position": .94, "noise_mix": .5},
    "sub_hit": {"frequency_start": 75, "frequency_end": 35, "decay": 7},
    "impact": {"sub_frequency": 55, "body_frequency": 180, "decay": 7, "transient_mix": .6},
    "paper_rustle": {"crinkles": 9, "brightness": .7},
    "page_turn": {"crinkles": 5, "brightness": .5},
    "mechanical_click": {"frequency": 1800, "decay": 14},
    "ratchet": {"clicks": 8, "frequency": 1200, "jitter": .08},
    "typewriter": {"keys": 4, "frequency": 1700, "jitter": .1},
    "camera_shutter": {"frequency": 900, "gap": .32},
    "glitch": {"bursts": 8, "hold_samples": 18, "bits": 7},
    "room_tone": {"brightness": .25, "hum_hz": 50, "hum_mix": .08},
}


def _number(value, label, lower, upper):
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a finite number")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(result) or not lower <= result <= upper:
        raise ValueError(f"{label} must be between {lower} and {upper}")
    return result


def _fraction(value, label):
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a finite number or rational string")
    try:
        value = Fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"{label} must be a finite number or rational string") from exc
    return value


def _round(value):
    """Round an exact nonnegative ratio half up; negative positions symmetrically."""
    return -_round(-value) if value < 0 else (2 * value.numerator + value.denominator) // (2 * value.denominator)


def _seed(value):
    if type(value) is not int or not 0 <= value < 2 ** 63:
        raise ValueError("seed must be an integer from0 through2**63-1")
    return value


def _noise(rng, count, rate, low=80, high=9000):
    signal = rng.standard_normal(count)
    frequency = np.fft.rfftfreq(count, 1 / rate)
    lo, hi = max(1, low), min(high, rate * .46)
    response = (1 - np.exp(-(frequency / lo) ** 4)) * np.exp(-(frequency / hi) ** 4)
    signal = np.fft.irfft(np.fft.rfft(signal) * response, n=count)
    return signal / max(float(np.std(signal)), 1e-9)


def _fade(signal, rate, seconds=.004):
    count = min(int(rate * seconds), len(signal) // 2)
    if count:
        envelope = np.linspace(0, 1, count, endpoint=True) ** 2
        if signal.ndim == 2:
            envelope = envelope[:, None]
        signal[:count] *= envelope
        signal[-count:] *= envelope[::-1]
    return signal


def _parameters(kind, rate, supplied):
    if not isinstance(kind, str) or kind not in PARAMETERS:
        raise ValueError(f"Unknown sound category: {kind}")
    unknown = set(supplied) - (set(PARAMETERS[kind]) | {"peak_db"})
    if unknown:
        raise ValueError(f"Unsupported {kind} parameters: {', '.join(sorted(unknown))}")
    values = {**PARAMETERS[kind], "peak_db": -6, **supplied}
    for name, value in list(values.items()):
        if name == "peak_db":
            values[name] = _number(value, name, -60, -1)
        elif name in {"frequency_start", "frequency_end", "frequency", "body_frequency", "sub_frequency", "hum_hz"}:
            values[name] = _number(value, name, 10, rate * .49)
        elif name in {"peak_position", "gap"}:
            values[name] = _number(value, name, .05, .98)
        elif name in {"noise_mix", "transient_mix", "brightness", "hum_mix", "jitter"}:
            values[name] = _number(value, name, 0, 1)
        elif name == "decay":
            values[name] = _number(value, name, .5, 40)
        else:
            upper = 16 if name == "bits" else 256
            if type(value) is not int or not 1 <= value <= upper:
                raise ValueError(f"{name} must be an integer from1 through{upper}")
    return values


def _foley(kind, t, u, rate, rng, v):
    """Split the gesture into material sound and a protected low-frequency lane."""
    tau = 2 * np.pi
    sub = np.zeros_like(t)

    def noise(low, high):
        # _noise applies smooth FFT band edges in NumPy. A zero low edge
        # removes only the DC bin for a low-pass noise source.
        return _noise(rng, len(t), rate, low, max(high, rate / len(t)))

    def oscillator(hz):
        return np.sin(tau * np.cumsum(hz) / rate)

    def resonance(hz, decay):
        return np.sin(tau * min(hz, rate * .46) * t) * np.exp(-decay * u)

    if kind in {"low_thud", "stamp_slam"}:
        # Normalize the exponential to exact endpoints, including short takes.
        sweep = np.expm1(5 * (1 - u)) / np.expm1(5)
        pitch = v["frequency_end"] + (v["frequency_start"] - v["frequency_end"]) * sweep
        sub = oscillator(pitch) * np.exp(-v["decay"] * u)
        main = .18 * noise(0, 470) * np.exp(-22 * u)
        if kind == "stamp_slam":
            main += .55 * noise(900, 6700) * np.exp(-45 * u) + .28 * resonance(760, 24)
    elif kind in {"coin", "brass_clank"}:
        # Inharmonic modes decay independently. A coin bounces on the surface.
        main = .4 * noise(1800, 8700) * np.exp(-42 * u)
        for index, ratio in enumerate((1, 2.11, 3.59, 5.54)):
            hz = v["frequency"] * ratio
            if hz < rate * .49:
                main += resonance(hz, v["decay"] * (1 + index / 2)) * .64 ** index
        if kind == "brass_clank":
            sub = .8 * oscillator(48 + 124 * np.exp(-26 * u)) * np.exp(-13 * u)
            main += .17 * noise(3000, 8300) * np.exp(-abs(u - .1) * 15)
        else:
            lag = len(t) // 4
            main[lag:] += .4 * main[:-lag]
    elif kind == "typewriter_click":
        main = noise(1150, 6700) * np.exp(-v["decay"] * u) + .45 * resonance(v["frequency"], 10)
    elif kind == "soft_ui_pop":
        pitch = np.minimum(rate * .46, v["frequency"] * (1 + .65 * np.exp(-6 * u)))
        main = oscillator(pitch) * np.exp(-v["decay"] * u)
        main += .02 * noise(450, 1800) * np.exp(-20 * u)
    elif kind == "sonar":
        main = resonance(v["frequency"], v["decay"]) * (1 - np.exp(-80 * u))
        main += .015 * noise(500, 2100) * np.exp(-16 * u)
    elif kind == "zipper":
        speed = v["frequency_start"] + u * (v["frequency_end"] - v["frequency_start"])
        teeth = np.maximum(0, oscillator(speed)) ** 4
        main = noise(1700, 8200) * (.16 + teeth) * np.sqrt(np.sin(np.pi * u))
    else:
        high = 2600 + 6500 * v["brightness"]
        arc = np.sin(np.pi * u)
        if kind == "pen_scratch":
            pressure = .58 + .28 * np.sin(tau * 16 * t) + .14 * noise(0, 51)
            main = noise(2300, high) * pressure * arc ** .7
        elif kind == "marker_slash":
            main = noise(1150, high) * arc ** 1.2
        elif kind == "page_flip":
            main = noise(820, high) * np.exp(-18 * (u - .36) ** 2)
            main += .35 * noise(120, 1600) * np.exp(-200 * (u - .83) ** 2)
        elif kind == "paper_rip":
            fibers = .65 + .35 * np.sin(tau * 42 * t + 3 * np.sin(tau * 11 * t))
            main = (noise(920, high) + .26 * noise(0, 430)) * fibers * np.exp(-1.8 * u)
        elif kind == "paper_crinkle":
            main = noise(1250, high) * abs(noise(0, 34)) * arc ** .6
        else:  # Burning paper has isolated, narrow clicks over air noise.
            sparks = rng.random(len(t)) < 95 / rate
            sparks[rng.integers(len(t))] = True
            main = noise(1000, high) * (.02 + np.convolve(sparks, np.exp(-np.arange(32) / 6), "same"))
    return main, sub


def _components(kind, duration, sample_rate, seed, parameters):
    if type(sample_rate) is not int or not 8000 <= sample_rate <= 192000:
        raise ValueError("sample_rate must be an integer from8000 through192000")
    seconds = _fraction(duration, "duration")
    if not Fraction(1, 200) <= seconds <= MAX_EFFECT_SECONDS:
        raise ValueError(f"Individual effects must last0.005–{MAX_EFFECT_SECONDS}s; author long ambience as explicit segments")
    count = _round(seconds * sample_rate)
    values = _parameters(kind, sample_rate, parameters)
    rng = np.random.Generator(np.random.PCG64(_seed(seed)))
    t = np.arange(count, dtype=np.float64) / sample_rate
    u = np.arange(count, dtype=np.float64) / max(count - 1, 1)
    main, sub = np.zeros(count), np.zeros(count)
    phase = rng.uniform(0, 2 * np.pi)
    if kind in FOLEY_PARAMETERS:
        main, sub = _foley(kind, t, u, sample_rate, rng, values)
    elif kind in {"whoosh", "riser"}:
        start, end = values["frequency_start"], values["frequency_end"]
        frequency = start * (end / start) ** u
        chirp = np.sin(phase + 2 * np.pi * np.cumsum(frequency) / sample_rate)
        noise = _noise(rng, count, sample_rate, 160, 9000)
        peak = values["peak_position"]
        envelope = np.where(u <= peak, np.sin(np.pi / 2 * u / peak) ** (3 if kind == "riser" else 2),
                            np.sin(np.pi / 2 * np.maximum(0, 1 - (u - peak) / (1 - peak))) ** 2)
        main = envelope * (values["noise_mix"] * noise + (1 - values["noise_mix"]) * chirp)
    elif kind == "sub_hit":
        frequency = values["frequency_end"] + (values["frequency_start"] - values["frequency_end"]) * np.exp(-5 * u)
        sub = np.sin(phase + 2 * np.pi * np.cumsum(frequency) / sample_rate) * np.exp(-values["decay"] * u)
    elif kind == "impact":
        sub = .9 * np.sin(phase + 2 * np.pi * values["sub_frequency"] * t) * np.exp(-values["decay"] * u)
        body = .6 * np.sin(phase / 2 + 2 * np.pi * values["body_frequency"] * t) * np.exp(-12 * u)
        transient = _noise(rng, count, sample_rate, 500, 12000) * np.exp(-35 * u)
        main = body + values["transient_mix"] * transient
    elif kind in {"paper_rustle", "page_turn"}:
        envelope = np.zeros(count)
        for position in rng.uniform(.06, .94, values["crinkles"]):
            envelope += rng.uniform(.2, 1) * np.exp(-.5 * ((u - position) / rng.uniform(.005, .055)) ** 2)
        if kind == "page_turn":
            envelope += .6 * np.sin(np.pi * u) ** 2
        main = _noise(rng, count, sample_rate, 180 + 500 * values["brightness"], 2500 + 8000 * values["brightness"]) * envelope
    elif kind == "mechanical_click":
        main = (.5 * np.sin(phase + 2 * np.pi * values["frequency"] * t) + _noise(rng, count, sample_rate, 700, 11000)) * np.exp(-values["decay"] * u)
    elif kind in {"ratchet", "typewriter", "camera_shutter"}:
        clicks = 2 if kind == "camera_shutter" else values["clicks" if kind == "ratchet" else "keys"]
        positions = np.array([.03, values["gap"]]) if kind == "camera_shutter" else np.linspace(.02, .86, clicks)
        if kind != "camera_shutter":
            positions += rng.uniform(-.2, .2, clicks) * values["jitter"] / max(clicks, 1)
        noise = _noise(rng, count, sample_rate, 350, 10000)
        for position in positions:
            index = max(0, min(count - 1, int(position * count)))
            elapsed = t[index:] - t[index]
            pulse = (.5 * np.sin(phase + 2 * np.pi * values["frequency"] * elapsed) + noise[index:]) * np.exp(-elapsed * (160 if kind == "typewriter" else 110))
            main[index:] += pulse
    elif kind == "glitch":
        held = np.repeat(rng.uniform(-1, 1, math.ceil(count / values["hold_samples"])), values["hold_samples"])[:count]
        levels = 2 ** values["bits"]
        crushed = np.round(held * levels) / levels
        envelope = np.zeros(count)
        for position in rng.uniform(.02, .94, values["bursts"]):
            envelope += np.exp(-.5 * ((u - position) / rng.uniform(.002, .025)) ** 2)
        main = crushed * envelope
    else:  # A continuous local noise bed, not measured environmental sound.
        noise = _noise(rng, count, sample_rate, 25, 500 + 6000 * values["brightness"])
        main = (1 - values["hum_mix"]) * noise + values["hum_mix"] * np.sin(phase + 2 * np.pi * values["hum_hz"] * t)
    fade = .0008 if kind in FOLEY_PARAMETERS else .004
    _fade(main, sample_rate, fade)
    _fade(sub, sample_rate, fade)
    maximum = max(float(np.max(np.abs(main + sub))), float(np.max(np.abs(main))), float(np.max(np.abs(sub))))
    if not math.isfinite(maximum) or maximum <= 1e-12:
        raise ValueError("Sound parameters produced no finite audible samples")
    scale = 10 ** (values["peak_db"] / 20) / maximum
    main = (main * scale).astype(np.float32)
    sub = (sub * scale).astype(np.float32)
    buses = {"ambience" if kind == "room_tone" else "sfx": main} if kind != "sub_hit" else {}
    if kind in BASS_EFFECTS:
        buses["sub"] = sub
    return buses, values


def generate_sound(kind, duration, *, sample_rate=48000, seed=0, **parameters):
    """Return mono float32 samples, deterministically seeded, without clipping.

    Duration is rounded to samples once, using exact rational half-up rounding.
    PARAMETERS lists kind-specific settings; peak_db defaults to-6dBFS.
    """
    buses, _ = _components(kind, duration, sample_rate, seed, parameters)
    return np.sum(list(buses.values()), axis=0, dtype=np.float32)


def sound_identity(profile):
    """Copy the approved brand identity and annotate optional listening ideas.

    These are directions to consider while authoring. Synthesis always reads
    the original validated profile, including its project-wide tempo.
    """
    identity = copy.deepcopy(profile["sound"])
    preset = profile.get("look_preset")
    suggestions = {
        "archival_crt": "Inquisitive staccato piano or a sparse minimal synth pulse",
        "parchment_scrapbook": "Vintage documentary jazz with plucked bass and soft reeds",
        "era_split": "Carry one brand motif across the change of era",
    }
    if preset in suggestions:
        identity["optional_music_suggestion"] = {"preset": preset, "direction": suggestions[preset]}
    return identity


# Duration in seconds and gain in dB for a single authored gesture.
_GESTURES = {
    "whoosh": (.25, -23), "low_thud": (.35, -18), "brass_clank": (.68, -22),
    "stamp_slam": (.26, -20), "pen_scratch": (.36, -25), "marker_slash": (.26, -24),
    "paper_rip": (.38, -21), "paper_crinkle": (.48, -25), "burn_crackle": (.24, -26),
    "zipper": (.45, -24), "typewriter_click": (.045, -27), "soft_ui_pop": (.09, -26),
    "page_flip": (.18, -23), "coin": (.34, -23), "sonar": (.37, -27),
    "camera_shutter": (.13, -25), "paper_rustle": (.15, -27),
}
_FAMILIES = {
    "soft_whoosh": "whoosh", "paper_swoosh": "whoosh", "snap": "whoosh",
    "zoom": "whoosh", "whip": "whoosh", "impact": "low_thud", "thud": "low_thud",
    "brush_stroke": "marker_slash", "shutter": "camera_shutter", "tear": "paper_rip",
    "crumple": "paper_crinkle", "burn": "burn_crackle", "pop": "soft_ui_pop",
    "typing": "typewriter_click", "highlight": "typewriter_click", "odometer": "typewriter_click",
}


def collage_events(events, fps, total_frames, cadence=None):
    """Convert renderer motion events to explicit render_events rows.

    Use the delivery Cadence object to respect cuts, phase and forced updates.
    Frame intervals are half-open. The renderer emits one event per character,
    page, label or contact. A continuous tear instead needs one pulse per
    retained step. A precomputed whoosh start already includes its lead.
    """
    from bisect import bisect_left
    rate = _fraction(fps, "fps")
    if not 0 < rate <= 1000 or type(total_frames) is not int or total_frames < 1:
        raise ValueError("Foley needs a positive project clock")
    if cadence is None:
        ticks = range(total_frames)
    else:
        if cadence.fps != rate or cadence.total_frames != total_frames:
            raise ValueError("Foley and picture must share the delivery clock")
        ticks = cadence.update_frames()

    def visible(frame):
        if type(frame) is not int or not 0 <= frame < total_frames:
            raise ValueError("Foley sync frame lies outside the picture")
        i = bisect_left(ticks, frame)
        if i == len(ticks):
            raise ValueError("No visible update remains for this Foley action")
        return ticks[i]

    seen, result = set(), []
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Each motion event must be a mapping")
        key = event.get("id")
        if not isinstance(key, str) or not key.strip() or key in seen:
            raise ValueError("Each motion event needs a unique id")
        seen.add(key)
        family = event.get("family")
        if not isinstance(family, str):
            raise ValueError("Each action must declare its sound family")
        kind = _FAMILIES.get(family, family)
        if kind not in _GESTURES:
            raise ValueError(f"Unmapped collage sound family {family!r}")
        seconds, gain = _GESTURES[kind]
        sync = event.get("sync_frame", event.get("start_frame"))
        if sync is not None and (type(sync) is not int or not 0 <= sync < total_frames):
            raise ValueError("Invalid Foley action frame")
        if kind == "whoosh" and "peak_speed_frame" in event:
            first = max(0, visible(event["peak_speed_frame"]) - 2)
        elif family in {"zoom", "whip", "snap"}:
            first = max(0, visible(sync) - 2)
        else:
            first = visible(sync)
        end = event.get("end_frame")
        if end is not None and (type(end) is not int or not 0 < end <= total_frames
                                or sync is not None and end <= sync):
            raise ValueError(f"Invalid action interval for {key!r}")
        starts = [first]
        if end and kind in {"paper_crinkle", "paper_rip", "burn_crackle"} and end > sync + 1:
            starts = ticks[bisect_left(ticks, first):bisect_left(ticks, end)]
            if not starts:
                raise ValueError(f"No visible material change for {key!r}")
        for index, tick in enumerate(starts):
            duration = seconds
            if end and kind in {"pen_scratch", "marker_slash", "zipper"}:
                duration = float(Fraction(max(1, end - tick)) / rate)
            if len(starts) > 1:
                stop = starts[index + 1] if index + 1 < len(starts) else end
                duration = min(seconds, float(Fraction(stop - tick) / rate))
            suffix = f"-step-{index}" if len(starts) > 1 else ""
            # A start anchor aligns the first sample of each attack. A peak
            # anchor can move the attack before a visible contact.
            row = {"id": f"foley-{key}{suffix}", "visual_id": key, "category": kind,
                   "cue_frame": tick, "offset_frames": 0, "anchor": "start",
                   "duration": max(.005, duration), "gain_db": gain,
                   "purpose": f"{family} at delivered frame {tick} for {event.get('target', key)}"}
            component = "graphic." + str(event.get("component"))
            if component in COLLAGE_PLACEMENTS:
                row["visual_type"] = component
            result.append(row)
    if len({r["id"] for r in result}) != len(result):
        raise ValueError("Expanded Foley IDs collide")
    return sorted(result, key=lambda r: (r["cue_frame"], r["id"]))


def _pan(samples, pan):
    pan = _number(pan, "pan", -1, 1)
    if samples.ndim == 1:
        angle = (pan + 1) * np.pi / 4
        return np.column_stack((samples * math.cos(angle), samples * math.sin(angle))).astype(np.float32)
    # Stereo assets retain their image at centre; pan is a balance control.
    result = np.asarray(samples, dtype=np.float32).copy()
    result[:, 0] *= math.cos(max(0, pan) * np.pi / 2)
    result[:, 1] *= math.cos(max(0, -pan) * np.pi / 2)
    return result


def _peak(samples):
    absolute = np.abs(samples)
    envelope = np.max(absolute, axis=1) if samples.ndim == 2 else absolute
    position = int(np.argmax(envelope))
    return position, float(envelope[position])


def _wav(path, samples, rate=48000):
    """Write PCM24 in one-second blocks; never silently clip floating samples."""
    count = len(samples)
    channels = 1 if samples.ndim == 1 else samples.shape[1]
    if count * channels * 3 > 2 ** 32 - 128:
        raise ValueError("This PCM WAV exceeds RIFF's4GiB limit; render explicitly scheduled shorter parts")
    with Path(path).open("xb") as stream, wave.open(stream, "wb") as output:
        output.setnchannels(channels)
        output.setsampwidth(3)
        output.setframerate(rate)
        for start in range(0, count, rate):
            block = np.asarray(samples[start:start + rate])
            if not np.isfinite(block).all() or np.max(np.abs(block), initial=0) >= 1:
                raise ValueError("Nonfinite or clipping audio; reduce declared event gains before writing")
            integers = np.rint(block * (2 ** 23 - 1)).astype("<i4")
            output.writeframes(integers.reshape(-1).view(np.uint8).reshape(-1, 4)[:, :3].tobytes())


def _asset_samples(path, *, duration=None, source_start=0, ffmpeg=None):
    """Decode an explicit, bounded excerpt; PCM48k needs only Python's wave."""
    start = _fraction(source_start, "source_start_seconds")
    if start < 0:
        raise ValueError("source_start_seconds cannot be negative")
    requested = None if duration is None else _fraction(duration, "duration")
    if requested is not None and not Fraction(1, 200) <= requested <= MAX_EFFECT_SECONDS:
        raise ValueError("Licensed excerpts must last0.005–60seconds")
    try:
        with wave.open(str(path), "rb") as source:
            rate, channels, width, total = source.getframerate(), source.getnchannels(), source.getsampwidth(), source.getnframes()
            if rate != SAMPLE_RATE or channels not in {1, 2} or width not in {1, 2, 3, 4} or source.getcomptype() != "NONE":
                raise wave.Error("FFmpeg needed for format/rate conversion")
            first = _round(start * rate)
            available = total - first
            if available <= 0:
                raise ValueError("Source excerpt begins outside the supplied sound")
            if requested is None and available > rate * MAX_EFFECT_SECONDS:
                raise ValueError("Select an explicit duration≤60s from this long licensed asset")
            count = min(available, _round(requested * rate)) if requested is not None else available
            source.setpos(first)
            raw = source.readframes(count)
            if len(raw) != count * channels * width:
                raise ValueError("Licensed PCM file has a truncated payload")
            if width == 1:
                samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128) / 128
            elif width == 3:
                octets = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
                integers = octets[:, 0] | (octets[:, 1] << 8) | (octets[:, 2] << 16)
                samples = ((integers ^ 0x800000) - 0x800000).astype(np.float32) / 2 ** 23
            else:
                samples = np.frombuffer(raw, dtype="<i2" if width == 2 else "<i4").astype(np.float32) / 2 ** (8 * width - 1)
            samples = samples.reshape(count, channels)
            if channels == 1:
                samples = samples[:, 0]
            metadata = {"decoder": "python.wave", "source_sample_rate": rate, "source_channels": channels,
                        "source_samples": total, "selected_start_sample": first,
                        "selected_samples": count, "source_tail_trimmed_samples": available - count}
    except (wave.Error, EOFError):
        executable = resolve_tool("ffmpeg", ffmpeg)
        if executable is None:
            raise ValueError("This licensed format needs an existing native FFmpeg executable; no decoder was downloaded")
        maximum = _round((requested if requested is not None else Fraction(MAX_EFFECT_SECONDS)) * SAMPLE_RATE)
        # One extra decoded sample distinguishes a complete <=60s source from an
        # unrequested truncation at the generator's safety limit.
        seconds = Fraction(maximum + (1 if requested is None else 0), SAMPLE_RATE)
        command = tool_command(executable, ["-hide_banner", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", str(path),
                                           "-ss", str(float(start)), "-t", str(float(seconds)), "-map", "0:a:0", "-vn", "-sn", "-dn",
                                           "-ar", str(SAMPLE_RATE), "-ac", "2", "-f", "f32le", "pipe:1"])
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, shell=False, timeout=60)
        if result.returncode:
            raise ValueError("Licensed sound decode failed: " + result.stderr.decode("utf-8", "replace")[-2000:])
        if len(result.stdout) % 8:
            raise ValueError("Decoded stereo float payload is incomplete")
        samples = np.frombuffer(result.stdout, dtype="<f4").reshape(-1, 2).copy()
        if requested is None and len(samples) > maximum:
            raise ValueError("Select an explicit duration≤60s from this long licensed asset")
        if len(samples) > maximum:
            raise ValueError("Decoder exceeded the explicitly requested excerpt; review the source timing")
        metadata = {"decoder": "ffmpeg", "command": command, "selected_start_seconds": str(start),
                    "requested_duration_seconds": None if requested is None else str(requested),
                    "selected_samples": len(samples), "source_tail_trimmed_samples": "not measured for compressed input"}
    if len(samples) == 0 or not np.isfinite(samples).all():
        raise ValueError("Licensed sound contains no finite audio")
    samples = np.asarray(samples, dtype=np.float32).copy()
    _fade(samples, SAMPLE_RATE)
    if _peak(samples)[1] < 1e-10:
        raise ValueError("Licensed excerpt is silent; choose another explicit source instead of silently substituting sound")
    metadata["edge_fade_seconds"] = .004
    return samples, metadata


def _licensed_buses(samples, category):
    if category == "room_tone":
        return {"ambience": samples}
    if category not in BASS_EFFECTS:
        return {"sfx": samples}
    # Complementary zero-phase frequency split: sfx+sub reconstruct the source.
    frequency = np.fft.rfftfreq(len(samples), 1 / SAMPLE_RATE)
    response = 1 / (1 + (frequency / 120) ** 8)
    if samples.ndim == 2:
        response = response[:, None]
    sub = np.fft.irfft(np.fft.rfft(samples, axis=0) * response, n=len(samples), axis=0).astype(np.float32)
    return {"sfx": samples - sub, "sub": sub}


def _select_asset(loaded, category, explicit):
    if explicit is not None and loaded is None:
        raise ValueError("asset_id requires a validated local asset manifest")
    if loaded is None:
        return None
    matches = sorted(item["id"] for item in loaded["data"]["assets"]
                     if item["kind"] == "sfx" and item.get("category") == category)
    chosen = explicit if explicit is not None else (matches[0] if matches else None)
    if chosen is None:
        return None
    record, path = require_asset(loaded, chosen, kind="sfx")
    if record.get("category") != category:
        raise ValueError("Selected asset category must exactly match the event category")
    return record, path


def _destination(path):
    path = Path(path).expanduser().absolute()
    if path.is_symlink():
        raise ValueError("Output destination cannot be a symlink")
    # Canonicalize parent aliases (for example macOS /var -> /private/var).
    # Every actual output is subsequently created exclusively; no existing
    # file or symlink at its final name can be overwritten.
    return path.parent.resolve() / path.name


def render_events(events, output_dir, *, asset_manifest=None, ffmpeg=None, cc0_inventory=None, look_profile=None):
    """Render explicit events into three buses and an honest sample-level cue map.

    `events` is a dict or local JSON path. Large timelines use memory-mapped
    float32 accumulators and one-second PCM writes; each effect is <=60seconds.
    cue_frame follows the placement's peak/start anchor; start_seconds always
    anchors the sound's beginning. All partially discarded samples are reported.
    An explicit cc0_inventory enables verified bundled sounds after supplied
    category assets and before synthesis. Omitting it preserves the old route.
    """
    sound, profile_binding = None, None
    if look_profile is not None:
        from sound_profile import load_sound_profile
        sound, profile_binding = load_sound_profile(look_profile)
    source_path = None
    if isinstance(events, (str, Path)):
        source_path = Path(events).expanduser().resolve()
        raw = source_path.read_bytes()
        document = json.loads(raw.decode("utf-8"))
        source_hash = hashlib.sha256(raw).hexdigest()
    else:
        document = copy.deepcopy(events)
        source_hash = hashlib.sha256(json.dumps(document, sort_keys=True, allow_nan=False).encode()).hexdigest()
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ValueError(f"Event schema must be {SCHEMA}")
    fps = _fraction(document.get("fps"), "fps")
    if fps <= 0 or fps > 1000:
        raise ValueError("fps must be positive and at most1000")
    frames = document.get("total_frames")
    if type(frames) is not int or frames <= 0:
        raise ValueError("total_frames must be a positive integer")
    if document.get("sample_rate", SAMPLE_RATE) != SAMPLE_RATE:
        raise ValueError("Event buses use exactly48000Hz; prepare other rate choices explicitly")
    exact_endpoint = Fraction(frames, 1) * SAMPLE_RATE / fps
    sample_count = -(-exact_endpoint.numerator // exact_endpoint.denominator)
    if sample_count <= 0 or sample_count * 6 > 2 ** 32 - 128:
        raise ValueError("Picture-length stereoPCM24 must fit a RIFF WAV; split longer projects into explicitly timed parts")
    base_seed = _seed(document.get("seed", 0))
    records = document.get("events")
    if not isinstance(records, list) or not records or len(records) > 100000:
        raise ValueError("events must contain1–100000 explicit records")
    ids = [item.get("id") if isinstance(item, dict) else None for item in records]
    if any(not isinstance(value, str) or not value.strip() for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("Every event requires a unique nonempty id")
    loaded = load_manifest(asset_manifest) if asset_manifest is not None else None
    cc0_loaded = load_cc0_inventory(cc0_inventory) if cc0_inventory is not None else None
    output = _destination(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    names = ("sfx.wav", "sub.wav", "ambience.wav", "cues.json")
    if any((output / name).exists() or (output / name).is_symlink() for name in names):
        raise ValueError("Use a new output directory; existing sound buses/reports are never overwritten")
    required_disk = sample_count * (3 * 2 * 4 + 3 * 2 * 3) + 32 * 1024 * 1024
    if shutil.disk_usage(output).free < required_disk:
        raise ValueError(f"Insufficient local disk: approximately{required_disk}bytes required for three accumulators and WAV buses")
    cues, selected_assets, selected_cc0_assets = [], set(), set()
    with tempfile.TemporaryDirectory(prefix="sfx-render-", dir=output) as directory:
        temporary = Path(directory)
        buses = {name: np.memmap(temporary / (name + ".f32"), dtype="float32", mode="w+", shape=(sample_count, 2))
                 for name in ("sfx", "sub", "ambience")}
        for samples in buses.values():
            for first in range(0, sample_count, SAMPLE_RATE):
                samples[first:first + SAMPLE_RATE] = 0
        try:
            for event in records:
                allowed = {"id", "category", "visual_id", "visual_type", "cue_frame", "start_seconds", "duration", "gain_db", "pan",
                           "seed", "parameters", "asset_id", "offset_frames", "anchor", "source_start_seconds", "purpose"}
                if set(event) - allowed:
                    raise ValueError("Unknown event fields: " + ", ".join(sorted(set(event) - allowed)))
                if not isinstance(event.get("visual_id"), str) or not event["visual_id"].strip():
                    raise ValueError("Each sound needs a visual_id (or an explicit world-ambience ID)")
                visual_type = event.get("visual_type")
                if visual_type is not None and (not isinstance(visual_type, str) or visual_type not in PLACEMENTS):
                    raise ValueError(f"Unknown visual_type: {visual_type}")
                defaults = PLACEMENTS.get(visual_type, {})
                category = event.get("category", defaults.get("category"))
                if not isinstance(category, str) or category not in SUPPORTED_CATEGORIES:
                    raise ValueError("Event category must identify a supported sound family")
                if ("cue_frame" in event) == ("start_seconds" in event):
                    raise ValueError("Each event needs exactly one cue_frame or start_seconds")
                gain = _number(event.get("gain_db", defaults.get("gain_db", -12)), "gain_db", -80, 12)
                pan = _number(event.get("pan", 0), "pan", -1, 1)
                event_seed = _seed(event.get("seed", int.from_bytes(hashlib.sha256(f"{base_seed}:{event['id']}".encode()).digest()[:8], "big") % (2 ** 63)))
                parameters = event.get("parameters", {})
                if not isinstance(parameters, dict):
                    raise ValueError("parameters must be a JSON object")
                requested_parameters = copy.deepcopy(parameters)
                if sound is not None:
                    parameters = {**parameters, **sound.get("sfx_parameters", {}).get(category, {})}
                source = _select_asset(loaded, category, event.get("asset_id"))
                cc0_source = select_cc0_asset(cc0_loaded, category) if source is None and cc0_loaded is not None else None
                if source is None and cc0_source is None:
                    if "source_start_seconds" in event:
                        raise ValueError("source_start_seconds applies only to a selected local asset")
                    duration = event.get("duration", defaults.get("duration", 1))
                    layers, actual_parameters = _components(category, duration, SAMPLE_RATE, event_seed, parameters)
                    provenance = {"source": "procedural_local", "seed": event_seed, "rng": "numpy.PCG64", "numpy_version": np.__version__,
                                  "parameters": actual_parameters, "generator_sha256": file_sha256(Path(__file__)),
                                  "fallback_reason": "No matching validated local category asset was supplied"}
                    if cc0_loaded is not None:
                        provenance["fallback_reason"] = "No matching validated user asset or explicitly mapped vendored CC0 category is available"
                        provenance["cc0_inventory_sha256"] = cc0_loaded["sha256"]
                else:
                    record, path = source if source is not None else cc0_source
                    samples, decode = _asset_samples(path, duration=event.get("duration"), source_start=event.get("source_start_seconds", 0), ffmpeg=ffmpeg)
                    layers = _licensed_buses(samples, category)
                    if source is not None:
                        selected_assets.add(record["id"])
                        provenance = {"source": "supplied_local_asset", "asset_id": record["id"], "path": str(path), "sha256": record["sha256"],
                                      "manifest_sha256": loaded["sha256"], "rights": record["rights"], "source_declaration": record["source"],
                                      "decode": decode, "ignored_procedural_parameters": parameters,
                                      "sub_split_hz": 120 if category in BASS_EFFECTS else None}
                    else:
                        selected_cc0_assets.add(record["id"])
                        provenance = {"source": "vendored_cc0_asset", "asset_id": record["id"], "path": str(path), "sha256": record["sha256"],
                                      "git_blob_sha": record["git_blob_sha"], "inventory_path": str(cc0_loaded["path"]),
                                      "inventory_sha256": cc0_loaded["sha256"], "rights": record["rights"], "source_declaration": record["source"],
                                      "category_mapping": {"event_category": category, "inventory_category": record["category"]},
                                      "selection_method": "Declared category-alias order, then upstream default-kit order, then asset ID",
                                      "decode": decode, "ignored_procedural_parameters": parameters,
                                      "sub_split_hz": 120 if category in BASS_EFFECTS else None}
                if sound is not None:
                    from sound_profile import colour_layers
                    layers, transform = colour_layers(layers, sound, SAMPLE_RATE)
                    provenance["brand_sound"] = {"profile_sha256": profile_binding["sha256"],
                                                "requested_parameters": requested_parameters,
                                                "effective_parameters": parameters, "transform": transform}
                layers = {name: _pan(value, pan) * (10 ** (gain / 20)) for name, value in layers.items()}
                combined = np.sum(list(layers.values()), axis=0, dtype=np.float32)
                peak_index, peak_value = _peak(combined)
                if not np.isfinite(combined).all() or peak_value < 1e-12:
                    raise ValueError(f"Event{event['id']} has no finite audible sound")
                count = len(combined)
                if "start_seconds" in event:
                    if "offset_frames" in event or "anchor" in event:
                        raise ValueError("start_seconds is an explicit start; do not combine it with frame offsets/anchors")
                    anchor, offset = "start", 0
                    desired = _round(_fraction(event["start_seconds"], "start_seconds") * SAMPLE_RATE)
                    start = desired
                    cue_frame = None
                else:
                    cue_frame = event["cue_frame"]
                    if type(cue_frame) is not int or not 0 <= cue_frame <= frames:
                        raise ValueError("cue_frame must be an integer within the picture frame bounds")
                    offset = event.get("offset_frames", defaults.get("offset_frames", 0))
                    if type(offset) is not int:
                        raise ValueError("offset_frames must be an integer")
                    anchor = event.get("anchor", defaults.get("anchor", "start" if category == "room_tone" else "peak"))
                    if anchor not in {"peak", "start"}:
                        raise ValueError("anchor must be peak or start")
                    desired = _round(Fraction(cue_frame + offset, 1) * SAMPLE_RATE / fps)
                    start = desired - (peak_index if anchor == "peak" else 0)
                left, right = max(0, start), min(sample_count, start + count)
                if right <= left:
                    raise ValueError(f"Event{event['id']} has no audible overlap with the picture; correct its explicit timing")
                source_left, source_right = left - start, right - start
                retained_index, retained_peak = _peak(combined[source_left:source_right])
                for name, samples in layers.items():
                    buses[name][left:right] += samples[source_left:source_right]
                cues.append({"id": event["id"], "visual_id": event["visual_id"], "visual_type": visual_type, "category": category,
                             "purpose": event.get("purpose"), "gain_db": gain, "pan": pan, "seed": event_seed,
                             "requested": copy.deepcopy(event), "anchor": anchor, "cue_frame": cue_frame, "offset_frames": offset,
                             "target_sample": desired, "unclipped_start_sample": start, "source_peak_sample": peak_index,
                             "source_samples": count, "source_peak_amplitude": peak_value,
                             "start_sample": left, "end_sample_exclusive": right,
                             "clipped_preroll_samples": source_left, "clipped_tail_samples": count - source_right,
                             "retained_peak_sample": left + retained_index, "retained_peak_amplitude": retained_peak,
                             "peak_target_error_samples": left + retained_index - desired if anchor == "peak" else None,
                             "buses": sorted(layers), "provenance": provenance})
            peaks = {name: 0.0 for name in buses}
            combined_peak = 0.0
            for first in range(0, sample_count, SAMPLE_RATE):
                blocks = [np.asarray(samples[first:first + SAMPLE_RATE]) for samples in buses.values()]
                for name, block in zip(buses, blocks):
                    if not np.isfinite(block).all():
                        raise ValueError("Accumulation produced nonfinite samples")
                    peaks[name] = max(peaks[name], float(np.max(np.abs(block), initial=0)))
                combined_peak = max(combined_peak, float(np.max(np.abs(sum(blocks)), initial=0)))
            if max([combined_peak, *peaks.values()]) >= 1:
                raise ValueError("Overlapping events exceed digital headroom. Reduce declared gains; no limiter or normalization was silently applied")
            files = {}
            for name, samples in buses.items():
                path = temporary / (name + ".wav")
                _wav(path, samples)
                files[name] = {"path": str(output / path.name), "sha256": file_sha256(path), "sample_peak": peaks[name]}
            for selected in selected_assets:
                require_asset(loaded, selected, kind="sfx")
            for selected in selected_cc0_assets:
                require_cc0_asset(cc0_loaded, selected)
            if cc0_loaded is not None and file_sha256(cc0_loaded["path"]) != cc0_loaded["sha256"]:
                raise ValueError("CC0 inventory changed while rendering")
            if source_path is not None and file_sha256(source_path) != source_hash:
                raise ValueError("Event document changed while rendering")
            report = {"schema": "mental-world-sfx-cues/1", "status": "rendered_needs_listening_review",
                      "event_document": {"path": None if source_path is None else str(source_path), "sha256": source_hash},
                      "fps": str(fps), "total_frames": frames, "sample_rate": SAMPLE_RATE, "channels": 2, "bits": 24,
                      "sample_count": sample_count, "duration_seconds": sample_count / SAMPLE_RATE,
                      "sample_rounding": "Ceil exact Fraction picture duration multiplied by48000 to cover the final picture fraction; internal cues/effect durations round half up",
                      "peak_measurement": "Individual rendered float32 stereo event after gain/pan, before bus overlap and PCM24 quantization; whole-bus peaks are also reported",
                      "seed": base_seed, "files": files, "events": cues, "combined_sample_peak": combined_peak,
                      "sub_routing": "sub.wav is an auxiliary input; combine it into the final SFX stem once, after high-passing only the non-sub SFX bus",
                      "limits": ["Only declared events are mapped; this does not inspect video or prove full visual-event coverage.",
                                 "Sample peaks are not true-peak or final-mix loudness measurements.",
                                 "Procedural sounds are synthetic suggestions; material fit and intelligibility require listening.",
                                 "Partial pre-roll and tails are explicitly discarded at picture boundaries; no timeline padding was introduced."],
                      "listening_review": "not_performed"}
            if cc0_loaded is not None:
                report["cc0_inventory"] = {"path": str(cc0_loaded["path"]), "sha256": cc0_loaded["sha256"],
                                           "upstream": cc0_loaded["data"]["upstream"],
                                           "validated_assets": len(cc0_loaded["assets"]),
                                           "selected_assets": sorted(selected_cc0_assets),
                                           "source_preference": ["validated_user_asset", "mapped_vendored_cc0", "procedural_local"]}
            if profile_binding is not None:
                from sound_profile import recheck_sound_profile
                recheck_sound_profile(profile_binding)
                report["look_profile"] = profile_binding
            (temporary / "cues.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
            published = []
            try:
                for name in names:
                    with (output / name).open("xb") as destination, (temporary / name).open("rb") as stream:
                        published.append(output / name)
                        shutil.copyfileobj(stream, destination)
            except BaseException:
                for path in published:
                    path.unlink(missing_ok=True)
                raise
        finally:
            for samples in buses.values():
                samples.flush()
                samples._mmap.close()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    single = commands.add_parser("sound", help="Generate one finite seeded monoPCM24 effect")
    single.add_argument("kind", choices=SUPPORTED_CATEGORIES)
    single.add_argument("--duration", required=True)
    single.add_argument("--seed", type=int, default=0)
    single.add_argument("--sample-rate", type=int, default=48000)
    single.add_argument("--parameters", help="Local JSON object file containing category-specific parameters")
    single.add_argument("--output", required=True)
    events_parser = commands.add_parser("events", help="Render equal-length SFX/sub/ambience buses from an explicit JSON cue map")
    events_parser.add_argument("events")
    events_parser.add_argument("--output-dir", required=True)
    events_parser.add_argument("--assets", help="Validated local asset manifest; category matches take priority over synthesis")
    events_parser.add_argument("--cc0-inventory", help="Opt-in local CC0 inventory; used after validated supplied assets and before synthesis")
    events_parser.add_argument("--look-profile", help="Validated local profile controlling SFX timbre and reflections")
    events_parser.add_argument("--ffmpeg", help="Existing native decoder path; never a shell shim")
    commands.add_parser("placements", help="Print camera/transition/type/graphic placement defaults")
    args = parser.parse_args()
    try:
        if args.command == "placements":
            print(json.dumps(PLACEMENTS, indent=2))
            return 0
        if args.command == "events":
            report = render_events(args.events, args.output_dir, asset_manifest=args.assets, ffmpeg=args.ffmpeg, cc0_inventory=args.cc0_inventory, look_profile=args.look_profile)
            print(json.dumps({"status": report["status"], "sample_count": report["sample_count"], "events": len(report["events"]), "files": report["files"]}, indent=2))
            return 0
        parameters = json.loads(Path(args.parameters).read_text()) if args.parameters else {}
        if not isinstance(parameters, dict):
            raise ValueError("--parameters must contain a JSON object")
        output = _destination(args.output)
        sidecar = output.with_suffix(".sound.json")
        if output.suffix.lower() != ".wav" or output.exists() or sidecar.exists() or sidecar.is_symlink():
            raise ValueError("Use a new .wav output and .sound.json sidecar name")
        output.parent.mkdir(parents=True, exist_ok=True)
        samples = generate_sound(args.kind, args.duration, sample_rate=args.sample_rate, seed=args.seed, **parameters)
        _wav(output, samples, args.sample_rate)
        report = {"schema": "mental-world-procedural-sound/1", "category": args.kind, "seed": args.seed,
                  "parameters": _parameters(args.kind, args.sample_rate, parameters), "sample_rate": args.sample_rate,
                  "sample_count": len(samples), "channels": 1, "bits": 24, "sample_peak": _peak(samples)[1],
                  "path": str(output), "sha256": file_sha256(output), "generator_sha256": file_sha256(Path(__file__)),
                  "numpy_version": np.__version__, "listening_review": "not_performed"}
        with sidecar.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
        print(json.dumps(report, indent=2))
        return 0
    except (ValueError, OSError, TypeError, KeyError, OverflowError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2


# Editorial effects are authored on word contacts. Existing event projects keep their own mix.
FAMILIES = {
    "rise": ("riser",),
    "move": ("whoosh", "page_turn", "page_flip", "zipper"),
    "weight": tuple(sorted(BASS_EFFECTS)),
    "texture": ("paper_rustle", "paper_crinkle", "room_tone", "pen_scratch", "burn_crackle", "paper_rip"),
    "tone": ("sonar", "soft_ui_pop", "coin"),
}
MEANING = {
    "rise":"Anticipate a reveal that changes the interpretation.",
    "move":"Follow the physical sweep of the named object.",
    "weight":"Mark a single heavy contact or decisive reversal.",
    "texture":"Locate the surface being handled.",
    "tone":"Confirm a measured change in state.",
    "mark":"Punctuate a click, highlight or recorded number.",
}


def sound_entry(kind, duration=.24, seed=0, parameters=None):
    family=next((k for k,v in FAMILIES.items() if kind in v),"mark")
    data=generate_sound(kind,duration,seed=seed,**(parameters or {}))
    offset=int(np.argmax(np.abs(data)))
    level={"move":-15,"weight":-9.5,"texture":-18,"rise":-15}.get(family,-12)
    if not np.isfinite(data).all() or np.max(np.abs(data))==0:
        raise ValueError("Unusable synthesis")
    meta=dict(id=kind,family=family,use=MEANING[family],offset_samples=offset,
              peak_dbfs=level,duration=duration,seed=seed)
    return meta,data*(10**(level/20)/abs(data[offset]))


def event_bus(length, events, profile, mode, fps, audition=False):
    palette=profile.get("sound_palette",[])
    budget={"shorts":(12,30),"documentary":(0,9)}.get(mode,profile.get("marks_per_minute"))
    if not budget or not budget[0] <= len(events)*60*SAMPLE_RATE/length <= budget[1]:
        raise ValueError("Mark density outside the format budget")
    bus=np.zeros(length,dtype=np.float32)
    rows=[]
    for i,event in enumerate(events):
        name=event["id"]
        if name not in palette and not audition:
            raise ValueError("Play and approve the new sound before use")
        if event.get("meaning") not in {"click","contact","number","highlight","punch"}:
            raise ValueError("Missing physical or editorial cause")
        params=profile["sound"].get("sfx_parameters",{}).get(name,{})
        meta,samples=sound_entry(name,event.get("duration",.24),i,params)
        target=round(event["frame"]*SAMPLE_RATE/fps)
        start=target-meta["offset_samples"]
        if start<0 or start+len(samples)>length:
            raise ValueError("Sound crosses master boundary")
        bus[start:start+len(samples)] += samples
        rows.append({**event,**meta,"sample":target,"start":start,"audition":audition})
    return bus,rows


def presence(mix,dry,marks):
    if mix.shape!=dry.shape:
        raise ValueError("Dry and designed buses must cover identical samples")
    result=[]
    for row in marks:
        i=row["sample"]
        region=slice(max(i-240,0),i+240)
        peak=float(np.max(np.abs(mix[region]-dry[region])))
        voice=float(np.max(np.abs(dry[region])))
        result.append({"sample":i,"peak_delta":peak,"voice_peak":voice,
                       "relative_db":20*math.log10(max(1e-9,peak)/max(1e-9,voice)),
                       "present":peak>max(.001,voice*.025)})
    return result


def _filter_mono(audio, filters):
    result=subprocess.run(["ffmpeg","-v","error","-f","f32le","-ar","48000","-ac","1",
        "-i","-","-af",filters,"-ar","48000","-f","f32le","-"],check=True,
        input=np.asarray(audio,dtype="<f4").tobytes(),stdout=subprocess.PIPE)
    return np.frombuffer(result.stdout,dtype="<f4").copy()


def voice_chain(raw,words,folder,worst_start,thin=False):
    folder=Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    if not 0<=worst_start<len(raw)/SAMPLE_RATE or not words:
        raise ValueError("Select an aligned voice excerpt")
    region=slice(round(worst_start*SAMPLE_RATE),round((worst_start+4)*SAMPLE_RATE))
    eq=_filter_mono(raw,"equalizer=f=300:t=q:w=1:g=-2,equalizer=f=3800:t=q:w=1:g=2")
    # A 10 ms envelope controls gentle downward expansion between words.
    chunks=np.pad(eq,(0,-len(eq)%480)).reshape(-1,480)
    rms=np.sqrt((chunks**2).mean(axis=1))
    gains=np.clip((rms/.018)**.45,.32,1)
    for w in words:
        gains[max(0,int(w["end"]*100)-12):int(w["end"]*100)+9]=1
    expanded=eq*np.interp(np.arange(len(eq))/480,np.arange(len(gains))+.5,gains)
    passes=[("clarity",raw,eq),("expansion",eq,expanded)]
    if thin:
        passes.append(("warmth",expanded,_filter_mono(expanded,"equalizer=f=180:t=q:w=.8:g=1.4")))
    for name,before,after in passes:
        ab=np.concatenate((before[region],np.zeros(12000),after[region]))
        _wav(folder/(name+"-AB.wav"),np.column_stack((ab,ab)))
    return passes[-1][2]


def pace_take(raw, words, speed, mode, retakes=(), pause_cap=None):
    if mode=="presenter" or len(retakes)>3 or not all(x.strip() for x in retakes) or not .5<=speed<=2:
        raise ValueError("Use one whole narration take and named retake reasons only")
    cap=pause_cap or {"shorts":.38,"documentary":1.25,"brand":.75}[mode]
    kept=[]
    rows=copy.deepcopy(words)
    removed=prev=0
    for i,w in enumerate(words):
        a,b=[round(w[k]*SAMPLE_RATE) for k in ("start","end")]
        if a<prev or b<=a or b>len(raw):
            raise ValueError("Invalid word span")
        excess=max(0,a-prev-round(cap*SAMPLE_RATE))
        if excess:
            mid=(a+prev-excess)//2
            kept.extend([raw[prev:mid],raw[mid+excess:b]])
            removed+=excess
        else:
            kept.append(raw[prev:b])
        rows[i].update(start=(a-removed)/SAMPLE_RATE/speed,end=(b-removed)/SAMPLE_RATE/speed)
        prev=b
    audio=np.concatenate(kept+[raw[prev:prev+round(cap*SAMPLE_RATE)]])
    return (_filter_mono(audio,f"atempo={speed}") if speed!=1 else audio),rows


def write_pair(folder,voice,bus):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    mixed=voice+bus
    scale=min(1,.89/max(.001,float(np.max(np.abs(mixed))),float(np.max(np.abs(voice)))))
    for name,signal in (("dry",voice),("designed",mixed)):
        _wav(folder/(name+".wav"),np.column_stack((signal,signal))*scale)
    return scale


if __name__ == "__main__":
    raise SystemExit(main())
