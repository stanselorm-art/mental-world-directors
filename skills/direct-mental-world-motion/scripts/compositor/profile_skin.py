"""Brand roles shared by the native renderer, information cards and packaging.

No brand identities live in this module. Legacy colours are retained verbatim
in a separate data file; a Documentary Grade scene uses only its validated
``look_profile.json``. Authored content, data scales, cue times and cut meanings
are preserved. Changing a look cannot change what an information graphic says.
"""
# Physical-motion binding adapts the action/personality concepts from
# 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/references/01-motion-and-easing.md and
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md.
# Era/source-look binding also follows references/02-colors-and-looks.md and
# scripts/style_grade.py in the same pinned skills/documentary-collage-motion/ tree.
# Optional graphic typography follows references/05-typography-and-modules.md;
# the exact font files, material, colour, motion and sound remain profile inputs.
# Copyright (c) 2026 Paul Dantas. MIT; retained notice:
# third_party/documentary-collage-motion/LICENSE.
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter

from .easing import ease, keyframes
from .textures import texture, torn_paper_mask, rng_for

_LEGACY = json.loads(Path(__file__).with_name("legacy_defaults.json").read_text())
COMPONENT_FONT_ROLES = {
    "document_callout": "text", "newspaper_headline": "display",
    "quote_card": "text", "map_route": "text", "counter": "numerals",
    "timeline_bar": "text", "comparison_split": "display",
    "lower_third": "text", "data_chart": "numerals",
    "chapter_card": "display", "title_sting": "display", "end_card": "display",
}
COLLAGE_COMPONENT_FONT_ROLES = {
    "flash_word": ("editorial_serif_italic", "flash_callout"),
    "typewriter_selection": ("typewriter_mono", "archival"),
    "hand_drawn_callout": ("editorial_serif_italic", "flash_callout"),
    "vertical_odometer": ("editorial_serif_italic", "date_year"),
    "radar_tags": ("headline_sans", "headline"),
    "speech_stamp_pop": ("condensed_impact_caps", "stamp"),
    "ink_bleed": ("editorial_serif_italic", "flash_callout"),
    "graphic_metaphor": ("headline_sans", "headline"),
}
COLLAGE_ROLE_USAGE = {
    "editorial_serif_italic": "flash_callout", "headline_sans": "headline",
    "condensed_impact_caps": "stamp", "typewriter_mono": "archival",
}
HIGHLIGHT_STYLES = {"swipe": "underline", "box": "block", "scale_pop": "scale", "glow": "glow"}


def legacy_color(role):
    return _LEGACY[role]


def profile_from(value, root=None):
    """Accept a validated runtime profile or a local profile path, never a URL."""
    if isinstance(value, dict):
        if "_runtime" not in value:
            raise ValueError("An in-memory profile must come from load_profile(path)")
        return value
    if not isinstance(value, (str, Path)) or "://" in str(value):
        raise ValueError("look_profile must name a local JSON file")
    from look_profile import load_profile
    return load_profile((Path(root or ".") / value).resolve())


def profile_assets(profile):
    """All local identity inputs, including font rights and grade verification."""
    runtime = profile["_runtime"]; root = Path(runtime["root"])
    paths = {Path(runtime["profile_path"]).resolve()}
    paths.update(Path(value).resolve() for value in runtime.get("assets", []))
    for font in profile["fonts"].values():
        for field in ("path", "license_path"):
            paths.add((root / font[field]).resolve())
    for field in ("lut_path", "preview_path", "report_path"):
        value = profile.get("grade", {}).get(field)
        if value:
            paths.add((root / value).resolve())
    for path in paths:
        if not path.is_file():
            raise ValueError(f"Profile asset does not exist: {path}")
    return sorted(paths)


def profile_evidence(profile):
    if profile is None:
        return None
    return {
        "profile_path": profile["_runtime"]["profile_path"],
        "profile_sha256": profile["_runtime"]["sha256"],
        "brand": profile["brand"],
        "fonts": profile["_runtime"]["fonts"],
        "assets": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in profile_assets(profile)},
        "style_authority": "look_profile.json; scene styling is replaced by palette and font roles",
        "motion_scope": "Brand progress curves within fixed global cue intervals; exact cue and cut frames retained",
    }


def skin_physical_motion(layer, profile):
    """Bind physical action to the same profile without changing its timing.

    The preset's physical curve is evaluated separately from ordinary brand
    keyframes. Its speed, overshoot, palette roles, material edge and sound
    identity still come from this single profile. No company-name styling.
    """
    from .physical_motion import MOTION_FIELDS, profile_motion_context
    if not any(name in layer for name in MOTION_FIELDS):return layer
    out=deepcopy(layer)
    out["_physical_profile"]=profile_motion_context(profile)
    return out


def _font_path(profile, role):
    if role not in profile["fonts"]:
        raise ValueError(f"Unknown profile font role: {role}")
    return str(profile["_runtime"]["fonts"][role])


def _colour(profile, role):
    if role not in profile["palette"]:
        raise ValueError(f"Unknown profile palette role: {role}")
    return profile["palette"][role]


def _role_colour(profile, role, authored=None):
    """Keep authored coverage while replacing its RGB with a palette role."""
    color = _colour(profile, role)
    if authored is None:
        return color
    try:
        alpha = ImageColor.getcolor(authored, "RGBA")[3] if isinstance(authored, str) else authored[3] if len(authored) == 4 else 255
    except (TypeError, ValueError, IndexError):
        alpha = 255
    return list(ImageColor.getrgb(color)) + [int(alpha)] if alpha != 255 else color


def _contrast(a, b):
    def light(value):
        rgb = np.asarray(ImageColor.getrgb(value), dtype=np.float64) / 255
        linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
        return float(linear @ np.array([.2126, .7152, .0722]))
    x, y = sorted((light(a), light(b)))
    return (y + .05) / (x + .05)


def skin_type(spec, profile, *, font_role=None, color_role=None):
    """Resolve exact local font files and palette roles, including timed emphasis."""
    out = deepcopy(spec); skin = profile["component_skin"]
    role = font_role or spec.get("font_role", "display")
    out.pop("fontpath", None)
    if role in COLLAGE_ROLE_USAGE:
        from .collage_typography import role_settings
        master = spec.get("master_size")
        if not isinstance(master, (list, tuple)) or len(master) != 2 or any(type(v) is not int or v <= 0 for v in master):
            raise ValueError("Collage typography requires actual positive integer master_size [width,height]")
        settings = role_settings(profile, role, canvas_size=master,
                                 usage=spec.get("typography_usage", COLLAGE_ROLE_USAGE[role]),
                                 font_size=spec.get("font_size"))
        out.update(settings)
        out.update(font_index=0, color=_colour(profile, color_role or spec.get("color_role", "ink")))
        out["_profile_canvas_size"] = list(master)
    else:
        # Keep the established three-role binding exactly unchanged.
        out.update(font=_font_path(profile, role), font_index=0,
                   color=_colour(profile, color_role or spec.get("color_role", "ink")),
                   tracking=skin["tracking"], line_spacing=skin["line_spacing"])
    if "words" in out or "highlight" in out:
        out["highlight"] = {
            "style": HIGHLIGHT_STYLES[profile["motion"]["highlight_style"]],
            "color": profile["palette"]["primary_accent"],
            "text_color": profile["palette"]["accent_ink"],
            "width": skin["line_width"], "padding": 2,
            "amount": profile["motion"]["overshoot"],
            "radius": max(1, skin["line_width"] * 1.5),
        }
    if "copy_budget" in profile:
        out["_copy_budget"] = deepcopy(profile["copy_budget"])
    out["_profile_bound"] = True
    out["_profile_motion"] = deepcopy(profile["motion"])
    out["_profile_sound"] = deepcopy(profile["sound"])
    return out


def skin_component(spec, profile):
    """Reskin every component without changing its exact source data or copy."""
    kind = spec.get("component", spec.get("type"))
    if isinstance(kind, str) and kind in COLLAGE_COMPONENT_FONT_ROLES:
        default_role, usage = COLLAGE_COMPONENT_FONT_ROLES[kind]
        role = spec.get("font_role", default_role)
        if role not in COLLAGE_ROLE_USAGE:
            raise ValueError("A collage graphic requires an opted-in collage typography role")
        typed = dict(spec)
        typed.setdefault("typography_usage", usage if role == default_role else COLLAGE_ROLE_USAGE[role])
        out = skin_type(typed, profile, font_role=role, color_role="paper_ink")
        palette, skin, materials = profile["palette"], profile["component_skin"], profile["textures"]
        paper = spec.get("paper", kind in {"flash_word", "typewriter_selection"})
        if type(paper) is not bool:
            raise ValueError("Collage graphic paper must be boolean")
        if kind == "flash_word" and not paper:
            raise ValueError("A flash word requires its actual brand-paper field")
        ground_role = "paper" if paper else spec.get("ground_role", "base")
        if ground_role not in {"paper", "base"} or (paper and spec.get("ground_role", "paper") != "paper"):
            raise ValueError("Use ground_role base or paper; a paper field always uses its paper ink")
        out["ground_role"] = ground_role
        out["color"] = palette["paper_ink" if ground_role == "paper" else "ink"]
        out.update(paper=paper, paper_color=palette["paper"], accent=palette["primary_accent"],
                   secondary_accent=palette["secondary_accent"], padding=skin["padding"],
                   line_width=skin["line_width"], stroke_width=skin["line_width"] * 2,
                   corner_radius=skin["corner_radius"], icon_style=skin["icon_style"],
                   texture_strength=materials["strength"], paper_kind=materials["paper_kind"],
                   surface=materials["surface"], edge=materials["edge"], grain_character=materials["grain_character"],
                   _graphics_palette=deepcopy(palette), _graphics_profile_sha256=profile["_runtime"]["sha256"])
        out["accent_text"] = palette["primary_accent"] if _contrast(palette["primary_accent"], palette[ground_role]) >= 4.5 else out["color"]
        out["_accent_needs_outline"] = _contrast(palette["primary_accent"], palette[ground_role]) < 3
        return out
    role = spec.get("font_role", COMPONENT_FONT_ROLES.get(kind, "display"))
    out = skin_type(spec, profile, font_role=role, color_role="paper_ink")
    palette, skin, materials = profile["palette"], profile["component_skin"], profile["textures"]
    out.update(paper=True, paper_color=palette["paper"], accent=palette["primary_accent"],
               secondary_accent=palette["secondary_accent"], label_font=_font_path(profile, "text"),
               numeral_font=_font_path(profile, "numerals"), padding=skin["padding"],
               line_width=skin["line_width"], stroke_width=skin["line_width"] * 2,
               corner_radius=skin["corner_radius"], icon_style=skin["icon_style"],
               texture_strength=materials["strength"], paper_kind=materials["paper_kind"],
               surface=materials["surface"], edge=materials["edge"], grain_character=materials["grain_character"],
               _profile_motion=deepcopy(profile["motion"]))
    # Decorative accent may be light. Small text uses an actual contrasting
    # role from this same profile instead of inventing a darker brand colour.
    out["accent_text"] = palette["primary_accent"] if _contrast(palette["primary_accent"], palette["paper"]) >= 4.5 else palette["paper_ink"]
    out["_accent_needs_outline"] = _contrast(palette["primary_accent"], palette["paper"]) < 3
    logo = profile["brand"].get("logo") if isinstance(profile["brand"],dict) else None
    out["_profile_logo"] = {**logo,"path":profile["_runtime"]["logo_path"]} if logo and profile["_runtime"].get("logo_path") else None
    out["_logo_background"] = palette["base"]
    return out


def motion_progress(value, motion, *, spatial=False):
    """Brand velocity inside a fixed interval, with exact endpoints.

    A monotone fractional-linear time map responds to speed without deleting
    reading holds or moving stressed-word cuts. Overshoot is spatial only:
    counters, routes, alpha, scale, zoom and charts remain bounded and truthful.
    """
    t = min(1., max(0., float(value)))
    if t in (0., 1.):
        return t
    speed = float(motion["speed"])
    mapped = speed * t / (1 + (speed - 1) * t)
    result = ease(motion["easing"], mapped)
    if spatial:
        result += float(motion["overshoot"]) * math.sin(math.pi * mapped)
    else:
        result = min(1., max(0., result))
    return result


def profile_keyframes(spec, frame, defaults):
    motion = spec.get("_profile_motion")
    if motion is None:
        return keyframes(spec, frame, defaults)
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
                t = (frame - before["frame"]) / (after["frame"] - before["frame"])
                u = motion_progress(t, motion, spatial=key in {"x", "y", "rotation"})
                result[key] = float(before[key]) + (float(after[key]) - float(before[key])) * u
                break
    return result


def material_plane(size, spec, seed):
    """Procedural licensed-free material driven entirely by the look profile.

    Paper kinds alter fibre/print structure; surfaces alter spatial reflection.
    These are material simulations, never a downloaded texture or brand asset.
    """
    color = spec["paper_color"]; strength = float(spec["texture_strength"])
    paper_kind = spec["paper_kind"]; surface = spec["surface"]
    kind = "card" if paper_kind == "glossy" else "paper"
    plane = texture(kind, size, seed=int(seed), options={"color": color, "strength": strength})
    pixels = np.asarray(plane, dtype=np.float32).copy()
    h, w = pixels.shape[:2]; y, x = np.mgrid[:h, :w].astype(np.float32)
    u, v = x / max(1, w - 1), y / max(1, h - 1)
    rng = rng_for(int(seed), "brand-material-" + paper_kind + "-" + surface)
    field = np.zeros((h, w), dtype=np.float32)
    if paper_kind == "newsprint":
        field += (np.cos(x * math.pi / 2) * np.cos(y * math.pi / 2) - .1) * .2
    elif paper_kind == "kraft":
        field += rng.normal(0, .5, (h, 1)).astype(np.float32)
    elif paper_kind == "parchment":
        field += .25 * np.sin(u * math.pi * 3 + v * math.pi) * np.cos(v * math.pi * 2)
    elif paper_kind == "glossy":
        field += np.exp(-((u - v * .25 - .65) / .12) ** 2) * .8
    else:
        raise ValueError("Unsupported profile paper kind")
    if surface == "concrete":
        field += rng.normal(0, .65, (h, w)).astype(np.float32)
    elif surface == "velvet":
        field -= .55 * np.sqrt(np.minimum(1, ((u - .5) ** 2 + (v - .5) ** 2) * 2))
        field += .2 * np.sin(y * .8)
    elif surface == "metal":
        field += .7 * np.cos((u + v * .18) * math.pi * 2) + rng.normal(0, .3, (h, 1)).astype(np.float32)
    elif surface == "glass":
        field += .8 * np.exp(-((u + v * .4 - .8) / .08) ** 2) - .1
    elif surface != "paper":
        raise ValueError("Unsupported profile surface")
    if spec["grain_character"] == "coarse":
        coarse = rng.uniform(0, 255, (max(2, h // 4), max(2, w // 4))).astype(np.uint8)
        field += (np.asarray(Image.fromarray(coarse).resize(size, Image.Resampling.BILINEAR), np.float32) / 255 - .5) * 1.5
    pixels[..., :3] = np.clip(pixels[..., :3] + field[..., None] * strength * 255, 0, 255)
    return Image.fromarray(np.uint8(np.rint(pixels)), "RGBA")


def apply_card_edge(image, spec, seed):
    radius = float(spec.get("corner_radius", 0)); edge = spec.get("edge", "clean")
    mask = Image.new("L", image.size, 255)
    if edge == "torn":
        width = float(spec.get("line_width", 1))
        mask = torn_paper_mask(image.size, int(seed), {"margin": width + 2, "roughness": max(1, width), "spacing": 12, "feather": .5})
    elif radius or edge == "die_cut":
        mask = Image.new("L", image.size)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, image.width - 1, image.height - 1), radius=max(radius, 2 if edge == "die_cut" else 0), fill=255)
    image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
    return image


def _validate_era_scene(profile, scene):
    """Bind authored era boundaries to real adjacent shots and real cuts."""
    if profile.get("look_preset") != "era_split":
        return
    shots = scene.get("shots", [])
    if not shots:
        raise ValueError("Era selection requires an actual shot timeline")
    ordered = sorted(shots, key=lambda shot: shot["start_frame"])
    total = max(shot["end_frame"] for shot in ordered)
    if ordered[0]["start_frame"] != 0:
        raise ValueError("An era timeline must start at master frame zero")
    if len({shot["id"] for shot in ordered}) != len(ordered):
        raise ValueError("Era shot IDs must be unique")
    for chapter in profile["era_split"]["chapters"][1:]:
        start, boundary = chapter["start_frame"], chapter["boundary"]
        matches = [index for index, shot in enumerate(ordered) if shot["start_frame"] == start]
        if len(matches) != 1 or matches[0] == 0 or start >= total:
            raise ValueError(f"Era {chapter['id']} must begin on one actual incoming shot start within the film")
        index = matches[0]
        before, after = ordered[index - 1], ordered[index]
        if before["end_frame"] != start or boundary["from"] != before["id"] or boundary["to"] != after["id"]:
            raise ValueError(f"Era {chapter['id']} boundary must name the actual contiguous adjacent shot pair")
        transitions = [item for item in scene.get("transitions", []) if item.get("from") == before["id"] and item.get("to") == after["id"] and item.get("cut_frame") == start]
        if len(transitions) != 1:
            raise ValueError(f"Era {chapter['id']} requires exactly one real transition on its declared cut")


def _compact_look(profile):
    """Bind source treatment permanently to a shot, including outgoing planes."""
    grade = profile["grade"]
    return {"look_preset": profile["look_preset"], "palette": deepcopy(profile["palette"]),
        "textures": deepcopy(profile["textures"]),
        "finishing": {"collage": deepcopy(profile["finishing"]["collage"])},
        "grade": {"parameters": deepcopy(grade["parameters"]),
                  "asset_pregrade": {"blend": grade["asset_pregrade"]["blend"]},
                  "lut_sha256": grade["lut_sha256"]},
        "_active_chapter": profile.get("_active_chapter"),
        "_runtime": {"sha256": profile["_runtime"]["sha256"]}}


def bind_scene(scene, asset_root):
    """Return (effective scene, profile). Legacy scenes are returned untouched."""
    if "look_profile" not in scene:
        return scene, None
    profile = profile_from(scene["look_profile"], asset_root)
    _validate_era_scene(profile, scene)
    root_profile = profile
    out = deepcopy(scene); palette = profile["palette"]; skin = profile["component_skin"]
    out.update(background=palette["base"], finishing=deepcopy(profile["finishing"]), brand_colors=deepcopy(profile["brand_colors"]))
    # Every production profile retains temporal supersampling. Preview scale
    # changes output resolution, never the underlying craft stack.
    blur = out.setdefault("motion_blur", {})
    blur["subframes"] = max(3, min(5, blur.get("subframes", 3)))
    blur["shutter"] = .5
    for shot in out["shots"]:
        if root_profile.get("look_preset") == "era_split":
            from .collage_looks import profile_at_frame
            profile = profile_at_frame(root_profile, shot["start_frame"])
            shot["_profile_chapter"] = profile["_active_chapter"]
        palette, skin = profile["palette"], profile["component_skin"]
        camera = shot.setdefault("camera", {})
        camera["_profile_motion"] = deepcopy(profile["motion"])
        camera["easing"] = profile["motion"]["easing"]
        for row in camera.get("keyframes", []): row["easing"] = profile["motion"]["easing"]
        for index, layer in enumerate(shot["layers"]):
            kind = layer.get("kind", "shape")
            uses_collage_type = ((kind == "component" and layer.get("component", layer.get("type")) in COLLAGE_COMPONENT_FONT_ROLES)
                                 or (kind in {"component", "text"} and layer.get("font_role") in COLLAGE_ROLE_USAGE))
            if uses_collage_type:
                master = [out["width"], out["height"]]
                if "master_size" in layer and (not isinstance(layer["master_size"], (list, tuple)) or list(layer["master_size"]) != master):
                    raise ValueError("A graphic's master_size must match its actual scene dimensions")
                layer["master_size"] = master
            if kind == "component":
                layer = skin_component(layer, profile)
            elif kind == "text":
                layer = skin_type(layer, profile)
            elif kind == "image" and layer.get("asset_role") == "brand_logo":
                logo = profile["_runtime"].get("logo_path")
                if not logo: raise ValueError("The look profile does not contain a licensed logo asset")
                layer["path"] = logo
            elif kind == "texture":
                texture_kind = layer.get("texture", "paper")
                role = layer.get("color_role", "base" if layer.get("role") == "background" else "ink")
                layer["options"] = {**layer.get("options", {}), "color": _colour(profile, role), "base_color": _colour(profile, role), "strength": profile["textures"]["strength"], "dot_color": palette["primary_accent"]}
                if texture_kind in {"paper", "card", "halftone"}:
                    layer["_profile_material"] = {**profile["textures"], "paper_color": _colour(profile, role), "texture_strength": profile["textures"]["strength"]}
            elif kind == "shape":
                default_role = {"background": "base", "midground": "secondary_accent", "foreground": "primary_accent", "atmosphere": "ink"}[layer["role"]]
                for item in layer.get("primitives", [layer]):
                    item["fill"] = _role_colour(profile, item.get("fill_role", layer.get("fill_role", default_role)), item.get("fill"))
                    if item.get("stroke") or "stroke_role" in item:
                        item["stroke"] = _role_colour(profile, item.get("stroke_role", "ink"), item.get("stroke"))
                    item["stroke_width"] = skin["line_width"]
                    if item.get("shape") == "rounded_rectangle": item["radius"] = skin["corner_radius"]
            if "surface_texture" in layer:
                layer["surface_texture"] = {"kind": "card" if profile["textures"]["paper_kind"] == "glossy" else "paper", "options": {"strength": profile["textures"]["strength"]}, "profile_material": {**profile["textures"], "paper_color": legacy_color("neutral_modulation"), "texture_strength": profile["textures"]["strength"]}}
            effects = layer.get("effects", {})
            if not isinstance(effects, dict): raise ValueError("effects must be an object")
            for shadow in (layer.get("shadow"), effects.get("shadow")):
                if shadow:
                    if not isinstance(shadow, dict): raise ValueError("shadow must be an effect object")
                    shadow.update(color=palette["base"], opacity=skin["shadow_opacity"])
            for name in ("glow", "outer_glow", "inner_glow", "rim_light"):
                effect = effects.get(name)
                if effect:
                    if not isinstance(effect, dict): raise ValueError(f"{name} must be an effect object")
                    effect["color"] = palette["ink" if name == "rim_light" else "primary_accent"]
            mask = layer.get("mask")
            has_torn_mask = isinstance(mask, dict) and mask.get("kind") == "torn_paper"
            if has_torn_mask or effects.get("torn_paper"):
                if has_torn_mask: layer.pop("mask")
                effects.pop("torn_paper", None)
                layer["_profile_edge"] = {"edge": profile["textures"]["edge"], "corner_radius": skin["corner_radius"], "line_width": skin["line_width"]}
            layer["_profile_motion"] = deepcopy(profile["motion"])
            layer["easing"] = profile["motion"]["easing"]
            for row in layer.get("keyframes", []): row["easing"] = profile["motion"]["easing"]
            layer = skin_physical_motion(layer,profile)
            if profile.get("look_preset") and kind in {"image", "shape", "texture"} and layer.get("asset_role") != "brand_logo":
                layer["_profile_look"] = _compact_look(profile)
            shot["layers"][index] = layer
    profile = root_profile
    palette = profile["palette"]
    for transition in out.get("transitions", []):
        transition["field"] = palette["base"]
        transition["_profile_motion"] = deepcopy(profile["motion"])
    return out, profile
