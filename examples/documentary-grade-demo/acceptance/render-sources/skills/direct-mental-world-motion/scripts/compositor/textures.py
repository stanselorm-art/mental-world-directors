"""Seeded local materials and alpha-safe cutout effects (Pillow and NumPy).

All distances are source-plane pixels. Effects preserve the canvas size;
authors reserve padding for shadows and glows. No global random state is used.
"""
from __future__ import annotations

import hashlib
import math
import numpy as np
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter


def number(value, name, minimum=0, maximum=float("inf")):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"{name} is outside its supported range")
    return value


def rgba_color(color):
    if isinstance(color, str):
        return ImageColor.getcolor(color, "RGBA")
    if not isinstance(color, (list, tuple)) or len(color) not in (3, 4) or any(type(v) is not int or not 0 <= v <= 255 for v in color):
        raise ValueError("Color must be a Pillow color string or 3/4 integer channels")
    return tuple(color) + ((255,) if len(color) == 3 else ())


def rng_for(seed, family, frame=None):
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")
    if frame is not None:
        frame = number(frame, "frame", -float("inf"))
    data = f"{seed}|{family}|{frame!r}".encode()
    return np.random.Generator(np.random.PCG64(int.from_bytes(hashlib.sha256(data).digest()[:16], "little")))


def _size(size):
    if not isinstance(size, (list, tuple)) or len(size) != 2 or any(type(x) is not int or x <= 0 for x in size):
        raise ValueError("Texture size needs two positive integer dimensions")
    if size[0] * size[1] > 64_000_000:
        raise ValueError("Texture exceeds 64 million pixels")
    return tuple(size)


def _rgba(rgb, alpha=1):
    rgb = np.asarray(rgb, np.float32)
    alpha = np.broadcast_to(np.asarray(alpha, np.float32), rgb.shape[:-1])
    data = np.concatenate((rgb, alpha[..., None]), axis=-1)
    return Image.fromarray(np.uint8(np.rint(np.clip(data, 0, 1) * 255)), "RGBA")


def texture(kind, size, *, seed, frame=0, options=None):
    """Create paper/card/halftone/grain/dust/scratches/light_leak RGBA.

    Common options: color (or base_color), opacity, strength. Paper/card use
    multiscale fibers; halftone uses spacing/radius/angle/dot_color. Dust and
    scratches have count, velocity, radius/width, blur. Grain varies by frame;
    particles keep their identity and drift on the global clock.
    """
    width, height = size = _size(size)
    if kind not in {"paper", "card", "halftone", "grain", "dust", "scratches", "light_leak"}:
        raise ValueError(f"Unknown texture kind: {kind}")
    frame = number(frame, "frame", -float("inf"))
    options = dict(options or {})
    color = rgba_color(options.get("color", options.get("base_color", "#e9dfcf")))
    alpha = color[3] / 255 * number(options.get("opacity", 1), "opacity", 0, 1)
    base = np.asarray(color[:3], np.float32) / 255
    rng = rng_for(seed, kind, frame if kind == "grain" else None)
    if kind in {"paper", "card"}:
        strength = number(options.get("strength", .04 if kind == "paper" else .025), "strength", 0, .5)
        fine = rng.normal(0, 1, (height, width)).astype(np.float32)
        low = rng.uniform(0, 255, (max(2, height // 48), max(2, width // 48))).astype(np.uint8)
        low = np.asarray(Image.fromarray(low, "L").resize(size, Image.Resampling.BICUBIC), np.float32) / 255 - .5
        fiber = rng.normal(0, .5, (height, 1)).astype(np.float32)
        field = (.55 * fine + .8 * low + .15 * fiber) * strength
        return _rgba(np.broadcast_to(base, (height, width, 3)) + field[..., None], alpha)
    if kind == "grain":
        strength = number(options.get("strength", .08), "strength", 0, 1)
        field = .5 + rng.normal(0, strength, (height, width)).astype(np.float32)
        return _rgba(np.repeat(field[..., None], 3, axis=2), alpha)
    if kind == "halftone":
        spacing = number(options.get("spacing", 8), "spacing", 1)
        radius = number(options.get("radius", spacing * .24), "radius", 0, spacing / 2)
        angle = math.radians(number(options.get("angle", 15), "angle", -360, 360))
        y, x = np.mgrid[:height, :width].astype(np.float32)
        u, v = x * math.cos(angle) + y * math.sin(angle), -x * math.sin(angle) + y * math.cos(angle)
        phase = rng.uniform(0, spacing, 2)
        distance = np.hypot((u + phase[0]) % spacing - spacing / 2, (v + phase[1]) % spacing - spacing / 2)
        dots = np.clip(radius + .5 - distance, 0, 1) * number(options.get("strength", .65), "strength", 0, 1)
        ink = np.asarray(rgba_color(options.get("dot_color", "#262226"))[:3], np.float32) / 255
        return _rgba(base * (1 - dots[..., None]) + ink * dots[..., None], alpha)
    if kind == "light_leak":
        y, x = np.mgrid[:height, :width].astype(np.float32)
        center = options.get("center", [.08, .45])
        if not isinstance(center, (list, tuple)) or len(center) != 2:
            raise ValueError("Light leak center needs two normalized values")
        cx, cy = [number(v, "light leak center", -2, 3) for v in center]
        radius = number(options.get("radius", .45), "radius", .001, 4)
        drift = number(options.get("drift_px_per_frame", .12), "drift", -100, 100) * frame
        field = np.exp(-2 * (((x - cx * width - drift) / (width * radius)) ** 2 + ((y - cy * height) / (height * radius * 1.7)) ** 2))
        tint = np.asarray(rgba_color(options.get("color", "#ff9561"))[:3], np.float32) / 255
        return _rgba(np.broadcast_to(tint, (height, width, 3)), alpha * field * number(options.get("strength", .2), "strength", 0, 1))
    canvas = Image.new("RGBA", size)
    draw = ImageDraw.Draw(canvas)
    count = options.get("count", max(4, round(width * height / (13000 if kind == "dust" else 300000))))
    if type(count) is not int or not 0 <= count <= 10000:
        raise ValueError("Particle count must be an integer in 0..10000")
    velocity = options.get("velocity", [.08, -.12] if kind == "dust" else [.13, 0])
    if not isinstance(velocity, (list, tuple)) or len(velocity) != 2:
        raise ValueError("Particle velocity needs two values")
    vx, vy = [number(v, "velocity", -100, 100) for v in velocity]
    strength = number(options.get("strength", 1), "strength", 0, 1)
    for _ in range(count):
        x, y = (rng.uniform(0, width) + vx * frame) % width, (rng.uniform(0, height) + vy * frame) % height
        fill = (*color[:3], round(255 * alpha * strength * rng.uniform(.15, .65)))
        if kind == "dust":
            largest = number(options.get("radius", 2), "radius", .01, 100)
            radius = rng.uniform(min(.5, largest/2), largest)
            draw.ellipse([x-radius, y-radius, x+radius, y+radius], fill=fill)
        else:
            length = rng.uniform(.08, .7) * height
            line_width = max(1, round(number(options.get("width", 1), "width", .1, 50)))
            draw.line([x, y, x + rng.uniform(-1, 1), min(height, y+length)], fill=fill, width=line_width)
    radius = number(options.get("blur", .35 if kind == "dust" else 0), "blur", 0, 100)
    return blur_rgba(canvas, radius) if radius else canvas


def torn_paper_mask(size, seed, options=None):
    width, height = size = _size(size)
    options = dict(options or {})
    margin = number(options.get("margin", 3), "margin", 0, min(size)/3)
    roughness = number(options.get("roughness", 2), "roughness", 0, min(size)/3)
    spacing = number(options.get("spacing", 12), "spacing", 1)
    rng = rng_for(seed, "torn_paper")
    xs = np.linspace(0, width-1, max(3, math.ceil(width/spacing)))
    ys = np.linspace(0, height-1, max(3, math.ceil(height/spacing)))
    def edge(length):
        return np.clip(margin + rng.normal(0, roughness, length), 0, min(size)/3)
    top, right, bottom, left = edge(len(xs)), edge(len(ys)), edge(len(xs)), edge(len(ys))
    points = list(zip(xs, top)) + list(zip(width-1-right, ys))
    points += list(zip(xs[::-1], (height-1-bottom)[::-1])) + list(zip(left[::-1], ys[::-1]))
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).polygon([(float(x), float(y)) for x, y in points], fill=255)
    feather = number(options.get("feather", .6), "feather", 0, 100)
    return mask.filter(ImageFilter.GaussianBlur(feather)) if feather else mask


def blur_rgba(image, radius):
    """Blur associated channels; invisible RGB cannot contaminate the edge."""
    radius = number(radius, "blur radius", 0, 10000)
    source = image.convert("RGBA")
    if not radius:
        return source
    # RGBa is Pillow's associated-alpha mode, so no invisible RGB is filtered.
    associated = source.convert("RGBa")
    return associated.filter(ImageFilter.GaussianBlur(radius)).convert("RGBA")


def _shift(mask, offset):
    if not isinstance(offset, (list, tuple)) or len(offset) != 2:
        raise ValueError("Effect offset needs two pixel values")
    dx, dy = [number(v, "effect offset", -10000, 10000) for v in offset]
    return mask.transform(mask.size, Image.Transform.AFFINE, (1, 0, -dx, 0, 1, -dy), Image.Resampling.BICUBIC, fillcolor=0)


def _tint(mask, spec, default_color):
    color = rgba_color(spec.get("color", default_color))
    strength = number(spec.get("opacity", spec.get("strength", .5)), "effect opacity", 0, 1)
    alpha = np.asarray(mask, np.float32) * strength * color[3] / 255
    result = Image.new("RGBA", mask.size, (*color[:3], 0))
    result.putalpha(Image.fromarray(np.uint8(np.rint(alpha)), "L"))
    return result


def apply_layer_effects(image, effects):
    effects = dict(effects or {})
    allowed = {"blur", "shadow", "glow", "outer_glow", "inner_glow", "rim_light", "torn_paper"}
    if set(effects) - allowed:
        raise ValueError(f"Unknown layer effect: {sorted(set(effects)-allowed)}")
    source = image.convert("RGBA")
    alpha = source.getchannel("A")
    torn = effects.get("torn_paper")
    if torn is not None and torn is not False:
        spec = torn if isinstance(torn, dict) else {}
        alpha = ImageChops.multiply(alpha, torn_paper_mask(source.size, spec.get("seed", 0), spec))
        source.putalpha(alpha)
    result = Image.new("RGBA", source.size)
    for name, default_color in (("shadow", "#000000"), ("outer_glow", "#ffffff")):
        spec = effects.get(name, effects.get("glow") if name == "outer_glow" else None)
        if spec is None or spec is False:
            continue
        if not isinstance(spec, dict):
            raise ValueError(f"{name} needs an effect object")
        mask = alpha.filter(ImageFilter.GaussianBlur(number(spec.get("radius", spec.get("blur", 8)), name+" radius", 0, 10000)))
        if name == "shadow":
            mask = _shift(mask, spec.get("offset", [5, 7]))
        result = Image.alpha_composite(result, _tint(mask, spec, default_color))
    result = Image.alpha_composite(result, source)
    for name in ("inner_glow", "rim_light"):
        spec = effects.get(name)
        if spec is None or spec is False:
            continue
        if not isinstance(spec, dict):
            raise ValueError(f"{name} needs an effect object")
        radius = number(spec.get("radius", 3), name+" radius", 0, 10000)
        other = alpha.filter(ImageFilter.GaussianBlur(radius)) if name == "inner_glow" else _shift(alpha, spec.get("offset", [radius, radius]))
        edge = ImageChops.multiply(ImageChops.subtract(alpha, other), alpha)
        result = Image.alpha_composite(result, _tint(edge, spec, "#fff2dc"))
    blur = effects.get("blur", 0)
    if isinstance(blur, dict):
        blur = blur.get("radius", 0)
    return blur_rgba(result, blur) if blur else result
