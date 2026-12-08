"""Original, coherent material backdrops selected by a look profile.

This is a spatial material field, separate from frame-varying finishing grain.
Paper formation, fibres, pile, brushing and print abrasion are generated once
on the global scene seed. Brand names, stock images and colour presets are not
inputs. Reuse one generated plane across adjacent shots so a world handoff
cannot reseed or dissolve between two unrelated background textures.
"""
from __future__ import annotations

from copy import deepcopy
import math

import numpy as np
from PIL import Image, ImageColor

from .textures import number, rng_for


def _field(rng, size, span_x, span_y):
    """A smooth spatial field at a stated physical feature size."""
    width, height = size
    cols = max(3, math.ceil(width / max(1, span_x)) + 1)
    rows = max(3, math.ceil(height / max(1, span_y)) + 1)
    values = rng.normal(0, 1, (rows, cols)).astype(np.float32)
    field = np.asarray(Image.fromarray(values, "F").resize(size, Image.Resampling.BICUBIC),
                       dtype=np.float32).copy()
    field -= field.mean()
    field /= max(float(field.std()), 1e-6)
    return field


def background_plane(size, profile, seed, *, background_role="base"):
    """Render a stable, opaque, palette-bound paper/surface material.

    ``textures.strength`` retains its supplied value. The paper/surface/grain
    fields determine the structure to which that amount applies. Lights mix
    toward the profile's ink; shadows attenuate the selected base pigment.
    Those material variations are not a change to the palette or grade LUT.
    Film grain, dust, scratches and optics remain in the existing finish stack.
    """
    if (not isinstance(size, (tuple, list)) or len(size) != 2
            or any(type(value) is not int or value < 2 for value in size)
            or math.prod(size) > 64_000_000):
        raise ValueError("Background size needs two dimensions in the supported image range")
    size = tuple(size)
    materials = profile["textures"]
    paper, surface = materials["paper_kind"], materials["surface"]
    grain, edge = materials["grain_character"], materials["edge"]
    if paper not in {"parchment", "newsprint", "kraft", "glossy"}:
        raise ValueError("Unsupported profile paper kind")
    if surface not in {"paper", "velvet", "metal", "concrete", "glass"}:
        raise ValueError("Unsupported profile surface")
    if grain not in {"fine", "coarse"} or edge not in {"clean", "die_cut", "torn"}:
        raise ValueError("Unsupported profile grain or edge")
    amount = number(materials["strength"], "texture strength", 0, .15)
    base = np.asarray(ImageColor.getrgb(profile["palette"][background_role]), np.float32) / 255
    ink = np.asarray(ImageColor.getrgb(profile["palette"]["ink"]), np.float32) / 255
    width, height = size
    if not amount:
        result = Image.new("RGBA", size, tuple(np.uint8(np.rint(base * 255))) + (255,))
    else:
        rng = rng_for(seed, "background-material-" + paper + "-" + surface + "-" + grain + "-" + edge)
        # The master-sized field also supplies packaging and preview rasters;
        # physical feature sizes follow output geometry rather than brand IDs.
        unit = min(width / 1920, height / 1080)
        y, x = np.mgrid[:height, :width].astype(np.float32)
        broad = _field(rng, size, 240 * unit, 180 * unit)
        formation = _field(rng, size, 58 * unit, 42 * unit)
        small = _field(rng, size, (4.2 if grain == "coarse" else 2.2) * unit,
                       (3.6 if grain == "coarse" else 2.2) * unit)
        field = .36 * broad + .20 * formation

        if paper == "parchment":
            # Uneven stock density and long low-relief fibres, not film noise.
            fibres = _field(rng, size, 42 * unit, 2.8 * unit)
            field += .23 * fibres + .13 * small
        elif paper == "kraft":
            fibres = _field(rng, size, 76 * unit, 3.8 * unit)
            field += .38 * fibres + .22 * small
        elif paper == "newsprint":
            pitch = max(2.8, 4.8 * unit)
            dots = np.cos((x + y * .22) * 2 * math.pi / pitch)
            dots *= np.cos((y - x * .22) * 2 * math.pi / pitch)
            field += .30 * small - .19 * np.maximum(dots, 0) ** 3
        else:
            reflection = np.exp(-((x / width - y / height * .22 - .62) / .14) ** 2)
            field += .42 * (reflection - reflection.mean()) + .06 * small

        if surface == "velvet":
            # Interlocking fibres and directional pile survive at native size.
            # Jitter breaks the perfect grid without making it crawl in time.
            warp_pitch, weft_pitch = max(2.8, 3.7 * unit), max(3.2, 4.3 * unit)
            warp = np.cos(x * 2 * math.pi / warp_pitch + formation * .30)
            weft = np.cos(y * 2 * math.pi / weft_pitch + broad * .22)
            pile = _field(rng, size, 22 * unit, 2.4 * unit)
            weave = .42 * warp + .35 * weft + .23 * warp * weft
            field += .54 * weave + .20 * pile
        elif surface == "metal":
            # Brushed ridges, uneven plating and broken print registration.
            brush = _field(rng, size, 130 * unit, 1.8 * unit)
            bands = _field(rng, size, 260 * unit, 22 * unit)
            field += .48 * brush + .29 * bands + .15 * small
            if edge == "torn":
                broken = _field(rng, size, 74 * unit, 6.5 * unit)
                abrasion = np.maximum(broken - .65, 0) * np.maximum(bands + .3, 0)
                field += .21 * abrasion
        elif surface == "concrete":
            pores = _field(rng, size, 5.2 * unit, 5.2 * unit)
            field += .39 * pores - .24 * np.maximum(-small - .6, 0)
        elif surface == "glass":
            reflection = np.exp(-((x / width + y / height * .35 - .73) / .075) ** 2)
            field += .58 * (reflection - reflection.mean()) + .035 * small
        else:
            field += .28 * _field(rng, size, 20 * unit, 2.4 * unit) + .15 * small

        # Grazing-light relief gives threads/abrasion a lit and shadowed side;
        # it is attached to the generated material, not a per-frame noise layer.
        dy, dx = np.gradient(field)
        tone = np.clip(field - .42 * dx - .32 * dy, -2.5, 2.8)
        light = np.clip(amount * (.20 + .92 * np.maximum(tone, 0)), 0, .26)
        dark = np.clip(amount * 5.5 * np.maximum(-tone, 0), 0, .70)
        rgb = base[None, None, :] * (1 - dark[..., None])
        rgb += (ink - base)[None, None, :] * light[..., None]
        pixels = np.empty((height, width, 4), np.uint8)
        pixels[..., :3] = np.uint8(np.rint(np.clip(rgb, 0, 1) * 255))
        pixels[..., 3] = 255
        result = Image.fromarray(pixels, "RGBA")
    result.info["background_material"] = {
        "source": "original_procedural", "seed": seed, "background_role": background_role,
        "textures": deepcopy(materials), "global_field": True,
        "temporal_noise": False, "structure": "paper formation plus profile-selected surface relief",
        "profile_sha256": profile.get("_runtime", {}).get("sha256"),
    }
    return result
