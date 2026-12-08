"""Deterministic local sound character from a validated documentary look profile.

These transforms colour existing lawful samples; they do not acquire assets or
pretend that a numeric check is a listening review. Cue placement happens after
the transform so peak anchors still refer to the sound that is actually used.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np


def load_sound_profile(path):
    from look_profile import load_profile

    source = Path(path).expanduser().resolve()
    profile = load_profile(source)
    binding = {"path": str(source), "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
               "schema": profile["schema"], "sound": profile["sound"]}
    return profile["sound"], binding


def recheck_sound_profile(binding):
    """Revalidate referenced assets as well as the JSON before publication."""
    _, current = load_sound_profile(binding["path"])
    if current["sha256"] != binding["sha256"]:
        raise ValueError("Look profile changed during sound rendering")


def colour_layers(layers, sound, sample_rate):
    """Apply profile pitch, spectral brightness and finite room reflections.

    Linear resampling deliberately changes effect duration with pitch. It is
    suitable for short sound-design events, not for narration. All lanes retain
    equal lengths; the cue renderer reports any picture-boundary truncation.
    The zero-phase spectral filter adds no artificial cue delay. Reflections are
    added before peak detection, and their tail is included in the cue report.
    """
    pitch = float(sound["sfx_pitch"])
    brightness = float(sound["sfx_brightness"])
    delay = round(float(sound["reverb_delay_ms"]) * sample_rate / 1000)
    decay = float(sound["reverb_decay"])
    first = next(iter(layers.values()))
    original_count = len(first)
    if any(len(values) != original_count for values in layers.values()):
        raise ValueError("Sound lanes must share a sample count")
    count = max(1, int(np.ceil(original_count / pitch)))
    tail = 2 * delay if delay and decay else 0
    coordinates = np.minimum(np.arange(count) * pitch, original_count - 1)
    cutoff = 1000 + 17000 * brightness
    frequencies = np.fft.rfftfreq(count, 1 / sample_rate)
    response = 1 / np.sqrt(1 + (frequencies / cutoff) ** 8)
    result = {}
    for name, values in layers.items():
        values = np.asarray(values, dtype=np.float64)
        if not np.isfinite(values).all():
            raise ValueError("Sound input contains nonfinite samples")
        channels = values[:, None] if values.ndim == 1 else values
        shifted = np.stack([np.interp(coordinates, np.arange(original_count), channel)
                            for channel in channels.T], axis=1)
        filtered = np.fft.irfft(np.fft.rfft(shifted, axis=0) * response[:, None], n=count, axis=0)
        output = np.zeros((count + tail, channels.shape[1]), dtype=np.float64)
        output[:count] = filtered
        if tail:
            output[delay:delay + count] += filtered * decay
            output[2 * delay:2 * delay + count] += filtered * decay ** 2
            output /= 1 + decay + decay ** 2  # preserve headroom, no hidden limiter
        result[name] = (output[:, 0] if values.ndim == 1 else output).astype(np.float32)
    return result, {"pitch_ratio": pitch, "brightness": brightness, "lowpass_hz": cutoff,
                    "reverb_delay_samples": delay, "reverb_decay": decay,
                    "input_samples": original_count, "pitched_samples": count,
                    "reflection_tail_samples": tail,
                    "method": "linear pitch resampling; zero-phase spectral low-pass; two finite reflections"}


def resolve_mix_gains(supplied, sound=None):
    """Keep legacy defaults; a profile owns all four gains when supplied."""
    legacy = {"voice": 0, "music": -12, "sfx": -3, "ambience": -18}
    result = {}
    for stem, fallback in legacy.items():
        value = supplied.get(stem)
        if sound is None:
            result[stem] = fallback if value is None else value
        else:
            expected = sound[stem + "_gain_db"]
            if value is not None and value != expected:
                raise ValueError(f"{stem} gain conflicts with look_profile.json; record the change in the profile")
            result[stem] = expected
    return result
