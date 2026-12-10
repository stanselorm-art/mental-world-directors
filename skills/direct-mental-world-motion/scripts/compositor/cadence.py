# Adapted from 99phx/documentary-collage-motion at c2c32f4 (MIT, Paul Dantas)
# skills/documentary-collage-motion/references/02-colors-and-looks.md
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md
"""Exact delivery-frame holds applied to already finished smooth source frames.

The integer output grid, duration and audio never change. The renderer may
evaluate only retained source frames; this module does not claim that discarded
smooth frames were rendered. A cut always updates and restarts the same local
phase rule, so even a nonzero user phase cannot postpone a cut.
"""
# Original Fraction-clock implementation adapting cadence/phase recipes in
# 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/references/01-motion-and-easing.md,
# references/07-production-playbook-and-gotchas.md and scripts/style_grade.py.
# Copyright (c) 2026 Paul Dantas. MIT; retained notice:
# third_party/documentary-collage-motion/LICENSE. No upstream video IO is used.
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction


MODES = frozenset({"smooth", "posterize_10", "posterize_12"})


def exact_fps(value):
    if isinstance(value, bool):
        raise ValueError("Cadence FPS must be an exact positive frame rate")
    try:
        result = Fraction(str(value))
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        raise ValueError("Cadence FPS must be an exact positive frame rate") from exc
    if result <= 0:
        raise ValueError("Cadence FPS must be an exact positive frame rate")
    return result


def _integer(value, label):
    if type(value) is not int or value < 0:
        raise ValueError(label + " must be a nonnegative integer master frame")
    return value


def _ceil(value):
    return -(-value.numerator // value.denominator)


def floor_timestamp(frame, fps, places=4):
    """Decimal time rounded down for adapters; never the native timing clock.

    In particular frame20 at30fps becomes0.6666 rather than0.6667. Keep the
    exact frame/FPS pair alongside this display string in exported evidence.
    """
    _integer(frame, "Timestamp frame")
    if type(places) is not int or not 0 <= places <= 12:
        raise ValueError("Timestamp precision must be an integer from0 to12")
    power = 10 ** places
    value = Fraction(frame * power) / exact_fps(fps)
    ticks = value.numerator // value.denominator
    if places == 0:
        return str(ticks)
    return f"{ticks // power}.{ticks % power:0{places}d}"


@dataclass(frozen=True)
class Cadence:
    mode: str
    phase: int
    fps: Fraction
    total_frames: int
    cuts: tuple[int, ...]
    events: tuple[tuple[int, str, str, str], ...] = ()

    def __post_init__(self):
        if not isinstance(self.mode, str) or self.mode not in MODES:
            raise ValueError("Cadence must be smooth, posterize_10 or posterize_12")
        _integer(self.phase, "Cadence phase")
        object.__setattr__(self, "fps", exact_fps(self.fps))
        _integer(self.total_frames, "Cadence total_frames")
        if not self.total_frames:
            raise ValueError("Cadence needs at least one output frame")
        if (not isinstance(self.cuts, tuple) or not self.cuts or self.cuts[0] != 0
                or any(type(frame) is not int or not 0 <= frame < self.total_frames for frame in self.cuts)
                or tuple(sorted(set(self.cuts))) != self.cuts):
            raise ValueError("Cadence cut anchors must be sorted unique integer frames beginning at0")
        if self.target_fps > self.fps:
            raise ValueError("Posterized image FPS cannot exceed the master frame rate")
        if (not isinstance(self.events, tuple) or any(not isinstance(row, tuple) or len(row) != 4
                or type(row[0]) is not int or not 0 <= row[0] < self.total_frames
                or row[2] not in {"transition", "physical_layer"}
                or any(not isinstance(value, str) or not value for value in row[1:]) for row in self.events)):
            raise ValueError("Cadence events require an actual frame, reason and typed source identity")

    @classmethod
    def from_scene(cls, scene, profile=None):
        if not isinstance(scene, dict) or (profile is not None and not isinstance(profile, dict)):
            raise ValueError("Cadence needs a scene and an optional look profile object")
        profile = profile or {}
        # The look profile is the sole brand/finish authority. Scene-local
        # cadence overrides would bypass its validation and provenance.
        if "cadence" in scene or "cadence_phase" in scene:
            raise ValueError("Declare cadence and cadence_phase in look_profile.json")
        total = _integer(scene.get("total_frames"), "Cadence total_frames")
        anchors = {0}
        events = []
        for shot in scene.get("shots", []):
            anchors.add(_integer(shot.get("start_frame"), "Shot cut anchor"))
            if profile.get("cadence", "smooth") != "smooth":
                shakes = shot.get("camera", {}).get("_physical_shakes", [])
                for layer in shot.get("layers", []):
                    if layer.get("physical_motion", {}).get("preset") in {"heavy_drop", "auto"} and "_physical_motion" not in layer:
                        raise ValueError("Compile authored physical motions before resolving cadence events")
                for shake in shakes:
                    contact = _integer(shake.get("contact_frame"), "Heavy-drop contact")
                    owner = str(shot.get("id"))+":"+str(shake.get("layer_id"))
                    for frame in range(contact, min(total, shot["end_frame"], contact+4)):
                        reason = ("heavy_drop_contact" if frame == contact else
                                  "heavy_drop_shake_step" if frame < contact+3 else "heavy_drop_shake_release")
                        events.append((frame, reason, "physical_layer", owner))
        for transition in scene.get("transitions", []):
            cut = _integer(transition.get("cut_frame"), "Transition cut anchor")
            anchors.add(cut)
            if profile.get("cadence", "smooth") == "smooth":
                continue
            name = transition.get("_collage", {}).get("name", transition.get("execution", {}).get("name"))
            boundary = str(transition.get("id") or f"{transition.get('from')}->{transition.get('to')}")
            if name == "hard_beat_cut":
                events.append((cut-3, "hard_beat_three_frame_breath_start", "transition", boundary))
            elif name == "portal_flythrough":
                if cut-1 <= transition.get("start_frame", 0):
                    raise ValueError("A posterized portal needs space to reach full aperture on its last pre-cut update")
                events.append((cut-1, "portal_full_aperture_before_handoff", "transition", boundary))
            elif name == "halftone_print_in":
                for frame in range(cut, min(total, cut+4)):
                    events.append((frame, "halftone_print_phase" if frame < cut+3 else "halftone_clean_release", "transition", boundary))
        return cls(profile.get("cadence", "smooth"), profile.get("cadence_phase", 0),
                   exact_fps(scene.get("fps", 30)), total, tuple(sorted(anchors)), tuple(sorted(events)))

    @property
    def enabled(self):
        return self.mode != "smooth"

    @property
    def target_fps(self):
        return self.fps if self.mode == "smooth" else Fraction(10 if self.mode == "posterize_10" else 12)

    def _frame(self, frame):
        _integer(frame, "Output frame")
        if frame >= self.total_frames:
            raise ValueError("Output frame is outside the cadence timeline")
        return frame

    def anchor(self, frame):
        self._frame(frame)
        return self.cuts[bisect_right(self.cuts, frame) - 1]

    def source_frame(self, output_frame):
        self._frame(output_frame)
        if not self.enabled:
            return output_frame
        anchor = self.anchor(output_frame)
        local = output_frame - anchor
        bucket_value = Fraction(local + self.phase) * self.target_fps / self.fps
        bucket = bucket_value.numerator // bucket_value.denominator
        first = _ceil(Fraction(bucket) * self.fps / self.target_fps) - self.phase
        # A phase can put the first bucket's mathematical start before the
        # shot. The real cut is nevertheless the first visible source tick.
        source = anchor + max(0, first)
        # A finite authored raster event can demand an additional update
        # without becoming an editorial cut or resetting the phase schedule.
        return max([source, *(frame for frame, _, _, _ in self.events if frame <= output_frame)])

    def update_frames(self, start=0, end=None):
        end = self.total_frames if end is None else end
        _integer(start, "Tick interval start"); _integer(end, "Tick interval end")
        if not 0 <= start <= end <= self.total_frames:
            raise ValueError("Cadence tick interval is outside the timeline")
        return [frame for frame in range(start, end) if self.source_frame(frame) == frame]

    def frame_record(self, output_frame):
        source = self.source_frame(output_frame)
        return {"mode": self.mode, "phase_frames": self.phase,
                "master_fps": str(self.fps), "target_image_fps": str(self.target_fps),
                "output_frame": output_frame, "source_frame": source,
                "cut_anchor_frame": self.anchor(output_frame), "updating_frame": source == output_frame,
                "forced_update_events": [{"reason": reason, "source": {"kind": kind, "id": owner}}
                                         for frame, reason, kind, owner in self.events if frame == output_frame],
                "hold_scope": "Whole completed RGB raster after motion blur, numeric/spatial finish and grain"}

    def describe(self):
        return {"mode": self.mode, "phase_frames": self.phase,
                "master_fps": str(self.fps), "target_image_fps": str(self.target_fps),
                "total_output_frames": self.total_frames, "cut_anchors": list(self.cuts),
                "additional_update_events": [{"frame": frame, "reason": reason, "source": {"kind": kind, "id": owner}}
                                             for frame, reason, kind, owner in self.events],
                "cut_times": [{"frame": frame, "exact_seconds": str(Fraction(frame)/self.fps),
                               "floor_seconds_4dp": floor_timestamp(frame, self.fps)} for frame in self.cuts],
                "phase_rule": "floor((output_frame-cut_anchor+phase_frames)*target_image_fps/master_fps), reset at every cut",
                "cut_rule": "Every cut is an updating frame, including a shortened first hold under nonzero phase",
                "event_rule": "Mandatory authored raster events add updates without adding cuts or resetting phase; measured changed-image FPS can exceed the nominal target around them",
                "evaluation_scope": "Only retained source frames need evaluation; each is smoothly supersampled and finished before holding",
                "timing_scope": "Master frame count, exact output PTS grid and audio timing are unchanged"}
