"""Continuous global-frame interpolation, independent of render order."""
import math

# Adapted named curves from 99phx/documentary-collage-motion at
# c2c32f4f26680fad736008cfea066403c24473c7, file
# skills/documentary-collage-motion/references/01-motion-and-easing.md.
# Copyright (c) 2026 Paul Dantas. MIT; retained in
# third_party/documentary-collage-motion/LICENSE.
NAMED_CURVES = {
    "EXPO_OUT_SNAP": (.12, .88, .16, 1.),
    "WHIP_BELL_INOUT": (.76, 0., .24, 1.),
    "ANTICIPATE_EXIT_IN": (.70, 0., .90, .20),
    "BACK_OVERSHOOT_POP": (.18, 1.28, .32, 1.),
    "SMOOTH_PAN_SINE": (.42, 0., .18, 1.),
    "NEVER_DEAD_DRIFT": "linear",
}


def ease(name, value):
    if isinstance(value, bool) or not math.isfinite(float(value)):
        raise ValueError("Easing input must be finite")
    t = max(0.0, min(1.0, float(value)))
    if isinstance(name, str) and name in NAMED_CURVES:
        name = NAMED_CURVES[name]
    if name in (None, "linear"):
        return t
    if name in ("cubic", "ease_in_out_cubic"):
        return 4*t**3 if t < .5 else 1-(-2*t+2)**3/2
    if name in ("quintic", "ease_in_out_quint"):
        return 16*t**5 if t < .5 else 1-(-2*t+2)**5/2
    if name == "ease_out_cubic":
        return 1-(1-t)**3
    if name == "hold":
        return float(t == 1)
    if isinstance(name, (list, tuple)) and len(name) == 4:
        x1, y1, x2, y2 = map(float, name)
        if not all(math.isfinite(v) for v in (x1, y1, x2, y2)) or not 0 <= x1 <= 1 or not 0 <= x2 <= 1:
            raise ValueError("Bezier x controls must lie in [0,1]; all controls must be finite")
        if t in (0, 1):
            return t
        def bezier(u, a, b):
            return 3*(1-u)**2*u*a+3*(1-u)*u*u*b+u**3
        low, high = 0.0, 1.0
        for _ in range(42):
            mid = (low+high)/2
            if bezier(mid, x1, x2) < t:
                low = mid
            else:
                high = mid
        return bezier((low+high)/2, y1, y2)
    raise ValueError(f"Unknown easing: {name!r}")


def keyframes(spec, frame, defaults):
    """Each property holds outside its own keys; missing keys do not reset it."""
    result = {key: float(spec.get(key, value)) for key, value in defaults.items()}
    for key in defaults:
        points = [row for row in spec.get("keyframes", []) if key in row]
        if not points:
            continue
        if frame <= points[0]["frame"]:
            result[key] = float(points[0][key]); continue
        if frame >= points[-1]["frame"]:
            result[key] = float(points[-1][key]); continue
        for before, after in zip(points, points[1:]):
            if before["frame"] <= frame <= after["frame"]:
                u = ease(after.get("easing", spec.get("easing", "ease_in_out_cubic")),
                         (frame-before["frame"])/(after["frame"]-before["frame"]))
                result[key] = float(before[key])+(float(after[key])-float(before[key]))*u
                break
    return result
