"""Sampling functions for precise word-bound motion. Geometry is in native pixels."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from word_clock import seeded


def unit(t):
    return min(max(t, 0.), 1.)


def blur_in(image, t, radius):
    return image.filter(ImageFilter.GaussianBlur(radius * (1-unit(t))**2))


def pop(t, overshoot=1.15):
    tail = unit(t) - 1
    return 1 + (overshoot+1)*tail**3 + overshoot*tail**2


def travel(sprite, size, sample_path, frame, shutter=.6, samples=5):
    """Average associated-alpha exposures along the authored trajectory."""
    if not 0 <= shutter <= 1 or samples < 1:
        raise ValueError("Invalid shutter or sample count")
    image = sprite.convert("RGBa")
    out = np.zeros((size[1], size[0], 4), dtype=np.float32)
    for i in range(samples):
        x, y = sample_path(frame + shutter*((i+.5)/samples-.5))
        sample = Image.new("RGBa", size)
        sample.paste(image, (round(x), round(y)))
        out += np.asarray(sample)
    return Image.frombytes("RGBa", size, np.rint(out/samples).astype("uint8").tobytes()).convert("RGBA")


def type_on(text, elapsed, frames_per_character):
    if frames_per_character <= 0:
        raise ValueError("Positive character cadence required")
    return text[:max(0, math.floor(elapsed/frames_per_character)+1)]


def count_to(shot_id, start, stop, t):
    """Jitter the glyph position only. Do not falsify a displayed quantity."""
    value = round(start + (stop-start)*unit(t))
    return value, (seeded(shot_id, "glyph", value).uniform(-.8, .8) if 0 < t < 1 else 0.)


def stagger(first, index, spacing):
    if spacing not in (4, 6, 8, 12):
        raise ValueError("Use 4, 6, 8 or 12 frames")
    return first + index*spacing


def recolour(sprite, colour, t):
    original = sprite.convert("RGBA")
    target = Image.new("RGBA", sprite.size, colour)
    target.putalpha(original.getchannel("A"))
    return Image.blend(original, target, unit(t))


def draw_path(image, points, t, colour, width):
    """Trace by length so short segments take less time than long ones."""
    result = image.copy()
    draw = ImageDraw.Draw(result)
    legs = [(a, b, math.dist(a,b)) for a, b in zip(points, points[1:])]
    remaining = unit(t)*sum(d for a,b,d in legs)
    for a, b, distance in legs:
        if remaining <= 0:
            break
        if distance:
            endpoint = tuple(x+(y-x)*min(1, remaining/distance) for x,y in zip(a,b))
            draw.line((a, endpoint), fill=colour, width=width)
            remaining -= distance
    return result


def cursor(start, target, arc_height, elapsed, click_frame, rest=3):
    if not 0 < rest < click_frame:
        raise ValueError("Leave time to travel before resting")
    t = unit(elapsed/(click_frame-rest))
    u = t*t*(3-2*t)
    x,y = (a+(b-a)*u for a,b in zip(start,target))
    return x, y-4*arc_height*u*(1-u)
