"""Recorded, deterministic final finishing and grade-only brand drift tests.

Numeric grade uses normalized sRGB code values. Bloom uses linear light.
CIELAB D65 DeltaE76 compares quantized 8-bit grade patches; this does not
certify the visual effect of grain, vignette or other spatial operations.

Opt-in collage finishing order and the soft S-curve are adapted from
99phx/documentary-collage-motion, references/02-colors-and-looks.md and
scripts/style_grade.py, commit c2c32f4f26680fad736008cfea066403c24473c7.
Copyright (c) 2026 Paul Dantas, MIT; retained notice:
third_party/documentary-collage-motion/LICENSE. Existing no-preset finishing
is preserved; source values are calibrated to the fixed local craft bounds.
"""
from __future__ import annotations

from copy import deepcopy
import math
import numpy as np
from PIL import Image, ImageFilter
from .textures import number, rgba_color, rng_for, texture


DEFAULT_FINISHING = {
    "grade": {"lift": [0, 0, 0], "gamma": [1, 1, 1], "gain": [1, 1, 1], "saturation": 1,
              "shadow_tint": [0, 0, 0], "highlight_tint": [0, 0, 0]},
    "bloom": {"threshold": .84, "radius": 8, "strength": .07},
    "halation": {"radius": 7, "strength": .025, "color": "#ffa06a"},
    "vignette": {"strength": .16, "roundness": 1.5},
    "grain": {"strength": .01, "size": 1, "luminance_weight": .7},
    "aberration_px": 0,
    "light_leak": None, "dust": None, "scratches": None,
    "sharpen": {"radius": .7, "percent": 15, "threshold": 2},
    "denoise": 0,
    "delivery_scale": 1,
}


def resolved_settings(settings=None):
    if settings is not None and not isinstance(settings, dict):
        raise ValueError("Finishing settings must be an object")
    result = deepcopy(DEFAULT_FINISHING)
    for key, value in (settings or {}).items():
        if key == "collage":
            from .collage_looks import resolved_collage_settings
            result[key] = resolved_collage_settings(value)
            continue
        if key not in result:
            raise ValueError(f"Unknown finishing setting: {key}")
        if isinstance(result[key], dict):
            if key == "grade" and isinstance(value, dict) and "soft_contrast" in value:
                result[key]["soft_contrast"] = number(value["soft_contrast"], "soft contrast", .8, 1.25)
            if not isinstance(value, dict) or set(value)-set(result[key]):
                raise ValueError(f"Unsupported {key} finishing settings")
            result[key].update(value)
        else:
            result[key] = value
    return result


def _triple(value, name, minimum, maximum):
    values = [value]*3 if isinstance(value, (int, float)) and not isinstance(value, bool) else value
    if not isinstance(values, (tuple, list)) or len(values) != 3:
        raise ValueError(f"{name} needs one scalar or three RGB values")
    return np.asarray([number(v, name, minimum, maximum) for v in values], np.float32)


def numeric_grade(rgb, settings=None):
    grade = resolved_settings({"grade": settings or {}})["grade"]
    rgb = np.asarray(rgb, np.float32)
    if rgb.ndim < 1 or rgb.shape[-1] != 3 or not np.all(np.isfinite(rgb)):
        raise ValueError("Grade needs finite RGB data")
    lift = _triple(grade["lift"], "lift", -1, 1)
    gamma = _triple(grade["gamma"], "gamma", .01, 10)
    gain = _triple(grade["gain"], "gain", 0, 10)
    shadows = _triple(grade["shadow_tint"], "shadow tint", -1, 1)
    highlights = _triple(grade["highlight_tint"], "highlight tint", -1, 1)
    saturation = number(grade["saturation"], "saturation", 0, 3)
    soft = number(grade.get("soft_contrast", 1), "soft contrast", .8, 1.25)
    if np.all(lift == 0) and np.all(gamma == 1) and np.all(gain == 1) and saturation == 1 and np.all(shadows == 0) and np.all(highlights == 0) and soft == 1:
        return np.clip(rgb, 0, 1)
    result = np.maximum(rgb + lift, 0) ** (1/gamma) * gain
    if soft != 1:
        bounded = np.clip(result, 0, 1)
        left, right = bounded**soft, (1-bounded)**soft
        result = left/(left+right)
    luma = result @ np.array([.2126, .7152, .0722], np.float32)
    result = luma[..., None] + saturation * (result - luma[..., None])
    luma = np.clip(luma, 0, 1)[..., None]
    return np.clip(result + shadows * (1-luma)**2 + highlights*luma**2, 0, 1)


def srgb_to_linear(rgb):
    rgb = np.asarray(rgb)
    return np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)


def linear_to_srgb(rgb):
    rgb = np.maximum(np.asarray(rgb), 0)
    return np.where(rgb <= .0031308, rgb*12.92, 1.055*rgb**(1/2.4)-.055)


def rgb_to_lab(rgb):
    linear = srgb_to_linear(np.asarray(rgb, np.float64))
    matrix = np.array([[.4124564, .3575761, .1804375], [.2126729, .7151522, .0721750], [.0193339, .1191920, .9503041]])
    xyz = (linear @ matrix.T) / np.array([.95047, 1, 1.08883])
    delta = 6/29
    f = np.where(xyz > delta**3, np.cbrt(xyz), xyz/(3*delta**2) + 4/29)
    return np.stack((116*f[..., 1]-16, 500*(f[..., 0]-f[..., 1]), 200*(f[..., 1]-f[..., 2])), axis=-1)


def brand_drift(hexes, grade_settings=None):
    if not isinstance(hexes, (list, tuple)) or not hexes:
        raise ValueError("Brand chart needs a nonempty color list")
    before = []
    for color in hexes:
        channels = rgba_color(color)
        if channels[3] != 255:
            raise ValueError("Brand chart swatches must be opaque")
        before.append(channels[:3])
    original = np.asarray(before, np.uint8)
    graded = np.uint8(np.rint(numeric_grade(original/255, grade_settings)*255))
    drift = np.linalg.norm(rgb_to_lab(original/255)-rgb_to_lab(graded/255), axis=-1)
    def hexc(row):
        return "#"+"".join(f"{int(x):02X}" for x in row)
    maximum = float(drift.max())
    return {"method": "CIELAB Delta E 1976 (DeltaE76)", "illuminant": "D65", "color_space": "sRGB", "threshold": 6.0,
            "maximum_delta_e": maximum, "passed": maximum <= 6,
            "patches": [{"before": hexc(a), "after": hexc(b), "delta_e": float(d)} for a, b, d in zip(original, graded, drift)],
            "scope": "Numeric grade on quantized 8-bit test patches only; spatial effects and grain require final-frame review."}


def _blur_rgb(values, radius):
    image = Image.fromarray(np.uint8(np.rint(np.clip(values, 0, 1)*255)), "RGB")
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), np.float32)/255 if radius else np.asarray(image, np.float32)/255


def _aberration(rgb, amount):
    if not amount:
        return rgb
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    dx, dy = xx-(w-1)/2, yy-(h-1)/2
    radius = max(1, math.hypot((w-1)/2, (h-1)/2))
    result = rgb.copy()
    for channel, direction in ((0, 1), (2, -1)):
        x, y = np.clip(xx+direction*amount*dx/radius, 0, w-1), np.clip(yy+direction*amount*dy/radius, 0, h-1)
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        x1, y1 = np.minimum(x0+1, w-1), np.minimum(y0+1, h-1)
        u, v = x-x0, y-y0
        result[..., channel] = (rgb[y0, x0, channel]*(1-u)*(1-v)+rgb[y0, x1, channel]*u*(1-v)+rgb[y1, x0, channel]*(1-u)*v+rgb[y1, x1, channel]*u*v)
    return result


def finish_frame(image_rgb, settings, *, frame, seed, profile=None):
    """Apply grade → bloom/halation → vignette → grain → optics → delivery.

    Temporal averaging belongs to the renderer and must happen before this
    function. delivery_scale rescales master-pixel radii exactly once.
    """
    cfg = resolved_settings(settings)
    scale = number(cfg["delivery_scale"], "delivery scale", .0001, 1)
    amount = number(cfg["aberration_px"], "aberration_px", 0, 1.5)*scale
    frame = number(frame, "frame", -float("inf"))
    rgb = numeric_grade(np.asarray(image_rgb.convert("RGB"), np.float32)/255, cfg["grade"])
    collage = cfg.get("collage")
    if collage is not None:
        if profile is None or not profile.get("look_preset"):
            raise ValueError("Collage finishing requires its actual active brand look profile")
        from .collage_looks import optical_prepass, paper_finish
        rgb = optical_prepass(rgb, collage, scale=scale, edge_fringe=cfg["aberration_px"])
        rgb = paper_finish(rgb, collage, profile, seed=seed)
    h, w = rgb.shape[:2]
    bloom, halation = cfg["bloom"], cfg["halation"]
    threshold = number(bloom["threshold"], "highlight threshold", 0, 1)
    bs = number(bloom["strength"], "bloom strength", 0, 1)
    hs = number(halation["strength"], "halation strength", 0, 1)
    br = number(bloom["radius"], "bloom radius", 0, 1000)*scale
    hr = number(halation["radius"], "halation radius", 0, 1000)*scale
    tint = np.asarray(rgba_color(halation["color"])[:3], np.float32)/255
    if bs or hs:
        linear = srgb_to_linear(rgb)
        luminance = linear @ np.array([.2126, .7152, .0722], np.float32)
        gate = np.clip((luminance-threshold)/max(1e-6, 1-threshold), 0, 1)
        if np.any(gate):
            highlights = linear*gate[..., None]
            if bs:
                linear += _blur_rgb(highlights, br)*bs
            if hs:
                soft = _blur_rgb(np.repeat(gate[..., None], 3, axis=2), hr)
                linear += soft*tint*hs
            rgb = np.clip(linear_to_srgb(linear), 0, 1)
    vignette = cfg["vignette"]
    strength = number(vignette["strength"], "vignette strength", 0, .25)
    if 0 < strength < .1:
        raise ValueError("Enabled vignette must be 10–25%; use 0 to disable in a diagnostic")
    roundness = number(vignette["roundness"], "vignette roundness", .1, 10)
    if strength:
        y, x = np.mgrid[:h, :w].astype(np.float32)
        radius = np.clip(((x-(w-1)/2)/max(1, (w-1)/2))**2/2+((y-(h-1)/2)/max(1, (h-1)/2))**2/2, 0, 1)
        rgb *= (1-strength*radius**roundness)[..., None]
    grain = cfg["grain"]
    gs = number(grain["strength"], "grain strength", 0, .25)
    grain_size = number(grain["size"], "grain size", .1, 100)*scale
    weight = number(grain["luminance_weight"], "luminance weighting", 0, 1)
    if gs:
        rng = rng_for(seed, "finishing_grain", frame)
        gh, gw = max(1, math.ceil(h/max(1, grain_size))), max(1, math.ceil(w/max(1, grain_size)))
        noise = rng.normal(0, 1, (gh, gw)).astype(np.float32)
        if (gw, gh) != (w, h):
            noise = np.asarray(Image.fromarray(noise, "F").resize((w, h), Image.Resampling.BILINEAR), np.float32)
        luma = rgb @ np.array([.2126, .7152, .0722], np.float32)
        envelope = (1-weight)+weight*np.sqrt(np.clip(4*luma*(1-luma), 0, 1))
        rgb = np.clip(rgb+noise[..., None]*gs*envelope[..., None], 0, 1)
    if collage is None: rgb = _aberration(rgb, amount)
    image = Image.fromarray(np.uint8(np.rint(np.clip(rgb, 0, 1)*255)), "RGB")
    for kind in ("light_leak", "dust", "scratches"):
        options = cfg[kind]
        if options is not None and options is not False:
            if not isinstance(options, dict):
                raise ValueError(f"{kind} needs an options object")
            spec = dict(options)
            # Leak radius is a normalized frame fraction; particle radii are pixels.
            for key in ("blur", "width", "drift_px_per_frame", *(("radius",) if kind != "light_leak" else ())):
                if key in spec:
                    spec[key] *= scale
            if kind in {"dust", "scratches"} and "count" not in spec:
                spec["count"] = max(4, round(w*h/(scale*scale)/(13000 if kind == "dust" else 300000)))
            if "velocity" in spec:
                spec["velocity"] = [v*scale for v in spec["velocity"]]
            image = Image.alpha_composite(image.convert("RGBA"), texture(kind, image.size, seed=seed, frame=frame, options=spec)).convert("RGB")
    denoise = number(cfg["denoise"], "denoise", 0, 2)*scale
    if denoise:
        image = image.filter(ImageFilter.GaussianBlur(denoise))
    sharpen = cfg["sharpen"]
    radius = number(sharpen["radius"], "sharpen radius", 0, 100)*scale
    percent = round(number(sharpen["percent"], "sharpen percent", 0, 500))
    threshold = round(number(sharpen["threshold"], "sharpen threshold", 0, 255))
    return image.filter(ImageFilter.UnsharpMask(radius, percent, threshold)) if radius and percent else image
