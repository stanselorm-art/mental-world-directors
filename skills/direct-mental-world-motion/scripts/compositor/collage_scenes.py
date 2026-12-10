"""Compile authored collage recipes into ordinary, independently projected planes.

The recipe is an authoring convenience, never a flattened component bitmap.
Children keep their own material, source clock, mask, depth and motion. A 2-D
post-projection rig transforms each child's pose, not a prerendered group.
"""
# Original native renderer adaptations of 99phx/documentary-collage-motion
# c2c32f4f26680fad736008cfea066403c24473c7, files under
# skills/documentary-collage-motion/references/:
# 01-motion-and-easing.md, 03-transitions-catalog.md,
# 04-cutout-and-rotoscoping.md, 05-typography-and-modules.md,
# 08-creative-remix-engine.md and 09-v2-physical-craft-and-seams.md.
# Copyright (c) 2026 Paul Dantas. MIT; retained notice:
# third_party/documentary-collage-motion/LICENSE.
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .cadence import exact_fps
from .easing import ease
from .image_sequence import validate_image_spec
from .physical_motion import diorama_depths
from .profile_skin import profile_keyframes
from .typography import _cues

# First two sets: required and optional parameters. Last two: single image
# fields and image lists. Relocation and compilation share this source table.
RECIPES = {
    "four_plane_diorama": (
        {"background", "midground", "hero", "occluder"}, {"crossing_seconds"},
        {"background", "midground", "hero", "occluder"}, set()),
    "text_behind_subject": (
        {"subject", "text"}, {"background", "font_size", "color_role", "text_y"},
        {"subject", "background"}, set()),
    "wrapped_text_ribbon": (
        {"subject", "text"}, {"font_size", "band_y", "travel_fraction"}, {"subject"}, set()),
    "page_book_flip": (
        {"pages", "cover"}, {"page_frames", "cover_frames"}, {"cover"}, {"pages"}),
    "evidence_pinboard": (
        {"clippings"}, {"background", "pin_role"}, {"background"}, {"clippings"}),
    "museum_polaroid_reveal": (
        {"picture", "caption", "words"}, {"variant", "font_size", "zoom_end_frame"}, {"picture"}, set()),
    "crumple_toss": (
        {"states", "back", "front", "opening_box", "landing_box"},
        {"fold_frames", "land_frame", "arc_height_px"}, {"back", "front"}, {"states"}),
    "anchor_locked_montage": (
        {"backgrounds", "hero", "cadence"}, set(), {"hero"}, {"backgrounds"}),
}
IMAGE_FIELDS = {"path", "image_sequence", "fit", "mask", "pregrade_policy",
                "pregrade_reason", "cutout_ready", "preset_material"}
RIG_DEFAULTS = {"dx": 0, "dy": 0, "scale": 1, "rotation": 0}


def _strict(value, required, optional, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    missing, extra = required-set(value), set(value)-required-optional
    if missing or extra:
        raise ValueError(f"{label}: missing {sorted(missing)}, unsupported {sorted(extra)}")
    return value


def _number(value, label, lo=None, hi=None):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or (lo is not None and value < lo)
            or (hi is not None and value > hi)):
        raise ValueError(f"Invalid {label}: expected a finite number in {lo}..{hi}")
    return value


def _integer(value, label, lo=0, hi=None):
    if type(value) is not int or value < lo or (hi is not None and value > hi):
        raise ValueError(f"Invalid {label}: expected an integer in {lo}..{hi}")
    return value


def _copy(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty text")
    return value


def _rig(value):
    _strict(value, set(), {*RIG_DEFAULTS, "keyframes"}, "Shared 2D rig")
    keys = value.get("keyframes", [])
    if not isinstance(keys, list):
        raise ValueError("Rig keyframes must be an array")
    previous = None
    for row in keys:
        _strict(row, {"frame"}, set(RIG_DEFAULTS), "Shared 2D rig keyframe")
        time = _number(row["frame"], "rig frame")
        if len(row) == 1 or (previous is not None and time <= previous):
            raise ValueError("Rig keys need values and strictly increasing global frame times")
        previous = time
    for row in [value, *keys]:
        for key in RIG_DEFAULTS.keys() & row.keys():
            if _number(row[key], "rig "+key) <= 0 and key == "scale":
                raise ValueError("Rig scale must be positive")
    return deepcopy(value)


def _image(value):
    source = {"path": value} if isinstance(value, str) else deepcopy(value)
    _strict(source, set(), IMAGE_FIELDS, "Recipe image source")
    validate_image_spec({"kind": "image", **source})
    if source.get("fit", "contain") not in {"contain", "cover", "stretch"}:
        raise ValueError("Unknown recipe image fit")
    if "path" in source and (not isinstance(source["path"], str) or not source["path"].strip()
                             or "://" in source["path"]):
        raise ValueError("Recipe image paths must be local files")
    if "cutout_ready" in source and type(source["cutout_ready"]) is not bool:
        raise ValueError("cutout_ready must be boolean")
    if source.get("pregrade_policy", "error") not in {"error", "preserve_existing"}:
        raise ValueError("Invalid pregrade policy")
    if "pregrade_reason" in source or source.get("pregrade_policy") == "preserve_existing":
        if source.get("pregrade_policy") != "preserve_existing":
            raise ValueError("A pregrade reason requires preserve_existing")
        _copy(source.get("pregrade_reason"), "pregrade_reason")
    return source


def image_fields(entry):
    """Yield (owner, key, field-label) for path-preserving portable relocation."""
    name, p = entry.get("recipe"), entry.get("parameters")
    if not isinstance(name, str) or name not in RECIPES:
        raise ValueError("Unknown collage_scene recipe")
    required, optional, singular, plural = RECIPES[name]
    _strict(p, required, optional, name+" parameters")
    for key in sorted(singular & p.keys()):
        yield p, key, "parameters."+key
    for key in sorted(plural):
        if not isinstance(p[key], list):
            raise ValueError(f"{name}.{key} must be an array")
        for index in range(len(p[key])):
            yield p[key], index, f"parameters.{key}[{index}]"


def _box(value, name, w, h):
    if not isinstance(value, (tuple, list)) or len(value) != 4:
        raise ValueError(f"{name} must be an integer [x,y,width,height] box")
    x, y, width, height = [_integer(n, name) for n in value]
    if not width or not height or x+width > w or y+height > h:
        raise ValueError(f"{name} must lie inside the master")
    return [x, y, width, height]


def _tick_frames(start, count, cadence, fps):
    if cadence == "fixed_six_frames" and count >= 4:
        return [start+6*i for i in range(count+1)]
    if cadence != "accelerating" or count < 6:
        raise ValueError("Use at least four fixed_six_frames or six accelerating backgrounds")
    seconds = [Fraction(v) for v in (".38", ".32", ".28", ".24", ".22")]
    ticks, duration = [start], Fraction(0)
    for i in range(count):
        duration += seconds[min(i, 4)]*fps
        ticks.append(start+math.floor(duration+Fraction(1, 2)))
    if ticks != sorted(set(ticks)):
        raise ValueError("Master FPS cannot resolve the accelerating swaps")
    return ticks


def _single_source(source, label):
    if "path" not in source or "mask" in source:
        raise ValueError(f"{label} requires a still source with its own alpha, not a replacement mask or sequence")


def _unique(sources, root, label):
    hashes = set()
    for src in sources:
        _single_source(src, label)
        path = (Path(root)/src["path"]).resolve()
        if not path.is_file():
            raise ValueError(f"Missing {label} source: {path}")
        hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
    if len(hashes) != len(sources):
        raise ValueError(f"{label} requires distinct source bytes")


def _alpha(source, root, label, *, native_size=None):
    """Inspect actual source alpha, before fitting can introduce transparent padding."""
    _single_source(source, label)
    from .renderer import open_local_image
    image = open_local_image(Path(root)/source["path"])
    if native_size is not None and tuple(native_size) != image.size:
        raise ValueError(f"{label} must use native master coordinates")
    channel = image.getchannel("A")
    if channel.getextrema() != (0, 255):
        raise ValueError(f"{label} requires actual transparent pixels and an opaque core")
    return channel


def _cutout(source, root, label):
    if "image_sequence" not in source:
        _alpha(source, root, label)
    elif "mask" in source:
        raise ValueError(f"{label} must retain the actual foreground sequence matte")


def _typed(text, p, role, usage, color):
    out = dict(text=_copy(text, "Recipe copy"), align="center", vertical_align="middle",
               wrap=False, font_role=role, typography_usage=usage, color_role=color)
    if "font_size" in p:
        out["font_size"] = _integer(p["font_size"], "font_size", 1)
    return out


def _compile(entry, shot, scene, root):
    _strict(entry, {"kind", "id", "recipe", "parameters"}, {"rig"}, "collage_scene")
    owner = _copy(entry["id"], "Recipe ID")
    if "::" in owner:
        raise ValueError("Recipe IDs may not contain the child separator ::")
    name = entry["recipe"]
    # Keep source specifications structurally unchanged in the author's JSON.
    for parent, key, _ in image_fields(entry):
        parent[key] = _image(parent[key])
    p, rig = entry["parameters"], _rig(entry.get("rig", {}))
    w, h = scene["width"], scene["height"]
    fps = exact_fps(scene.get("fps", 30))
    start, end = shot["start_frame"], shot["end_frame"]
    if end-start < 2:
        raise ValueError(f"{name} needs at least two frames")
    focal = _number(shot.get("camera", {}).get("focal_length", 1200), "camera focal length", .001)
    unit = min(w, h)/720
    planes, events = [], []

    def add(suffix, kind, role, size, *, xy=None, z=0, data=None, action=None, **style):
        extent = [max(1, round(v)) for v in size]
        x, y = xy or (w/2, h/2)
        # Author at the neutral camera. The real scene camera still projects
        # each child's z independently at every fractional exposure sample.
        depth = focal/(focal+z)
        node = {"id": owner+"::"+suffix, "kind": kind, "role": role, "size": extent,
                "x": w/2+(x-w/2)/depth, "y": h/2+(y-h/2)/depth, "z": z,
                "scale": 1/depth, **(data or {}), **style}
        node["_recipe"] = {"id": owner, "name": name, "plane": suffix,
                           "start": start, "end": end, "rig": rig, **(action or {})}
        planes.append(node)
        return node

    def event(target, family, tick, last=None):
        events.append({"target": owner+"::"+target, "preset": name, "family": family,
                       "start_frame": tick, "end_frame": last or tick+1, "sync_frame": tick})

    if name == "four_plane_diorama":
        depths = diorama_depths(focal_length=focal, width=w, height=h)
        duration = _number(p.get("crossing_seconds", 1.3), "foreground crossing", 1.2, 1.5)
        ticks = round(float(fps)*duration)
        if ticks < 2 or ticks > end-start-1:
            raise ValueError("Diorama must contain the full 1.2–1.5 second lens crossing")
        for key, record in depths.items():
            src = p[key]
            if key in {"hero", "occluder"}:
                _cutout(src, root, "Diorama "+key)
            if key == "midground":
                _cutout(src, root, "Diorama midground")
            if key == "background":
                src.setdefault("fit", "cover")
            add(key, "image", record["role"], (w, h), z=record["z"], data=src,
                action={"behavior": "diorama", "depth": record, "crossing_frames": ticks})
        event("occluder", "soft_whoosh", start, start+ticks)

    elif name == "text_behind_subject":
        subject = p["subject"]
        _cutout(subject, root, "Text-behind subject")
        if "background" in p:
            background = p["background"]
            if ("image_sequence" in background) != ("image_sequence" in subject):
                raise ValueError("A moving text-behind pair needs both matching sequence tracks")
            if background.get("fit", "contain") != subject.get("fit", "contain"):
                raise ValueError("Text-behind background and foreground must share the exact fit")
            add("background", "image", "background", (w, h), data=background)
        y = _number(p.get("text_y", .44), "text_y", .1, .9)
        typed = _typed(p["text"], p, "condensed_impact_caps", "subject_behind",
                       _copy(p.get("color_role", "ink"), "text color role"))
        add("title", "text", "midground", (w*.96, h*.64), xy=(w/2, h*y), data=typed)
        add("subject", "image", "foreground", (w, h), data=subject)

    elif name == "wrapped_text_ribbon":
        subject = p["subject"]
        _cutout(subject, root, "Ribbon subject")
        y = _number(p.get("band_y", .60), "band_y", .24, .76)
        travel = _number(p.get("travel_fraction", .24), "ribbon travel", .05, .75)
        band = (w*.84, min(h*.38, max(h*.22, min(w, h)*.30)))
        at = w/2, h*y
        for side in ("back", "front"):
            if side == "front":
                add("subject", "image", "midground", (w, h), data=subject)
            add(side, "texture", "midground" if side == "back" else "foreground",
                band, xy=at, texture="paper", color_role="paper",
                action={"raster": "ribbon", "side": side})
        typed = _typed(p["text"], p, "headline_sans", "headline", "paper_ink")
        add("lettering", "text", "foreground", band, xy=at, data=typed,
            action={"raster": "ribbon", "side": "lettering", "travel": travel})

    elif name == "page_book_flip":
        pages = p["pages"]
        if not pages:
            raise ValueError("The book needs real page images before its cover")
        page_frames = _integer(p.get("page_frames", 4), "page_frames", 3, 4)
        cover_frames = _integer(p.get("cover_frames", max(4, round(float(fps)*.38))), "cover_frames", 3)
        if start+len(pages)*page_frames+cover_frames >= end:
            raise ValueError("Book shot must contain every page flip and the settled cover")
        stack = [*pages, p["cover"]]
        for i in reversed(range(len(stack))):
            src = stack[i]
            src.setdefault("fit", "cover")
            is_cover = i == len(pages)
            first = start+i*page_frames
            last = first+(cover_frames if is_cover else page_frames)
            suffix = "cover" if is_cover else f"page-{i}"
            # Hinge is the *left edge*, not the page centre. The swinging
            # cover and page backs are read from the correct side of the leaf.
            add(suffix, "image", "foreground" if is_cover else "midground",
                (w*.405, h*.74), data=src, pivot=[0, .5], perspective=max(w*1.65, h*1.5),
                action={"behavior": "page", "raster": "page",
                        "first": first, "last": last,
                        "hide_after": None if is_cover else last+(cover_frames if i+1 == len(pages) else page_frames)*.70})
            event(suffix, "page_flip", first)
        event("cover", "impact", start+len(pages)*page_frames+cover_frames)

    elif name == "evidence_pinboard":
        clips = p["clippings"]
        if len(clips) != 3:
            raise ValueError("The pinboard composition requires three individual clippings")
        if end-start < 7:
            raise ValueError("Pinboard needs time to draw two strings and rack focus")
        if "background" in p:
            add("board", "image", "background", (w, h), data={"fit": "cover", **p["background"]},
                action={"behavior": "focus", "foreground": False})
        role = _copy(p.get("pin_role", "primary_accent"), "pin_role")
        positions = [(w*.22, h*.43), (w*.77, h*.36), (w*.51, h*.62)]
        angles = [-5., 4., -2.]
        pins = []
        extent = round(w*.31), round(h*.43)
        for i, (src, pos, angle) in enumerate(zip(clips, positions, angles)):
            add(f"clipping-{i}", "image", "foreground" if i == 2 else "midground",
                extent, xy=pos, data={"fit": "cover", **src}, rotation=angle,
                action={"behavior": "focus", "foreground": i == 2})
            theta = math.radians(angle)
            pins.append([pos[0]+math.sin(theta)*extent[1]*.40,
                         pos[1]-math.cos(theta)*extent[1]*.40])
        radius = max(3, round(10*unit))
        for i in range(2):
            first = start+round((end-start)*(.08+.30*i))
            last = start+round((end-start)*(.37+.30*i))
            add(f"string-{i}", "shape", "foreground", (w, h), fill_role=role,
                action={"raster": "string", "points": pins[i:i+2], "first": first, "last": last})
            event(f"string-{i}", "pen_scratch", first, last)
        for i, xy in enumerate(pins):
            add(f"pin-{i}", "shape", "foreground", (2*radius+2, 2*radius+2), xy=xy,
                shape="ellipse", fill_role=role, stroke_role="paper_ink",
                box=[0, 0, 2*radius+1, 2*radius+1])

    elif name == "museum_polaroid_reveal":
        variant = p.get("variant", "museum")
        if variant not in {"museum", "polaroid"}:
            raise ValueError("Frame variant must be museum or polaroid")
        zoom_end = _integer(p.get("zoom_end_frame", start+round(float(fps)*.58)),
                            "zoom_end_frame", start+2, end-2)
        typed = _typed(p["caption"], p, "editorial_serif_italic", "flash_callout", "paper_ink")
        typed.update(words=p["words"], reveal_words=True)
        words = _cues(typed, typed["text"])
        if not words or words[0]["start_frame"] < zoom_end or words[-1]["end_frame"] > end:
            raise ValueError("Caption words need exact in-shot global times after the match zoom")
        picture_w, picture_h = round(w*.58), round(h*.58)
        top = round(h*.11)
        left = (w-picture_w)//2
        center = left+picture_w/2, top+picture_h/2
        border = max(3, round(min(w, h)*.05))
        frame_size = picture_w+2*border, picture_h+2*border+(border if variant == "polaroid" else 0)
        zoom = {"behavior": "zoom", "first": start, "last": zoom_end, "centre": list(center),
                "initial_scale": max(w/picture_w, h/picture_h)}
        add("picture", "image", "midground", (picture_w, picture_h), xy=center,
            data={"fit": "cover", **p["picture"]}, action=zoom)
        frame_at = left-border+frame_size[0]/2, top-border+frame_size[1]/2
        add("frame", "texture", "foreground", frame_size, xy=frame_at, color_role="paper",
            texture="paper", action={**zoom, "raster": "frame", "border": border,
                                     "aperture": [border, border, picture_w, picture_h], "variant": variant})
        plaque = (w*.76, h*.145)
        at = w/2, h*.875
        add("plaque", "texture", "foreground", plaque, xy=at, color_role="paper", texture="paper",
            action={**zoom, "appear": zoom_end})
        add("caption", "text", "foreground", plaque, xy=at, data=typed,
            action={**zoom, "appear": zoom_end})
        event("picture", "soft_whoosh", max(0, start-2), zoom_end+1)

    elif name == "crumple_toss":
        states = p["states"]
        if len(states) not in (4, 5):
            raise ValueError("The toss requires four or five separate folded sprite states")
        _unique(states, root, "Crumple states")
        for src in states:
            _alpha(src, root, "Crumple state")
        opening = _box(p["opening_box"], "opening_box", w, h)
        landing = _box(p["landing_box"], "landing_box", w, h)
        def rectangle(box):
            return box[0], box[1], box[0]+box[2], box[1]+box[3]
        front = _alpha(p["front"], root, "Container front", native_size=(w, h))
        back = _alpha(p["back"], root, "Container back", native_size=(w, h))
        if (front.crop(rectangle(opening)).getextrema()[1] != 0
                or back.crop(rectangle(opening)).getextrema()[0] != 255
                or front.crop(rectangle(landing)).getextrema()[0] != 255
                or opening[1]+opening[3] > landing[1]):
            raise ValueError("Container needs an actual transparent opening, opaque back and opaque landing below it")
        default = [start+round(i*float(fps)*.1) for i in range(len(states))]
        ticks = p.get("fold_frames", default)
        if (not isinstance(ticks, list) or len(ticks) != len(states)
                or any(type(n) is not int for n in ticks) or ticks[0] != start
                or ticks != sorted(set(ticks))):
            raise ValueError("Declare one increasing global fold frame per sprite, starting at the shot")
        land = _integer(p.get("land_frame", ticks[-1]+round(float(fps)*.8)),
                        "land_frame", ticks[-1]+4, end-1)
        arc = _number(p.get("arc_height_px", h*.28), "arc_height_px", 1)
        target = [landing[0]+landing[2]/2, landing[1]+landing[3]/2]
        entry = opening[1]+opening[3]/2
        start_y = min(h*.36, opening[1]-.1*h)
        if start_y < 0 or start_y >= entry:
            raise ValueError("The toss needs clear room above its opening")
        # Solve the descending root of y(u) = y0 + (y1-y0)u - 4Au(1-u).
        a, b = 4*arc, target[1]-start_y-4*arc
        t = (-b+math.sqrt(b*b-4*a*(start_y-entry)))/(2*a)
        if not 0 < t < 1:
            raise ValueError("The descending toss must enter the actual container opening")
        # Choose a lateral approach, constrained to pass inside the central
        # 60 percent of the real opening rather than falling straight down.
        center = (opening[0]+opening[2]/2-target[0]*t)/(1-t)
        offset = opening[2]*.30/(1-t)
        start_x = max(center-offset, min(center+offset, w*.23 if target[0] >= w/2 else w*.77))
        if not 0 <= start_x <= w:
            raise ValueError("The descending toss must enter the actual container opening")
        add("back", "image", "background", (w, h), data=p["back"])
        for i, (src, tick) in enumerate(zip(states, ticks)):
            action = {"behavior": "fold", "first": tick, "last": ticks[i+1] if i+1 < len(ticks) else None,
                      "land": land, "target": target, "arc": arc, "index": i, "count": len(ticks),
                      "entry": ticks[-1]+t*(land-ticks[-1]), "landing": landing,
                      "ball_scale": min(landing[2:])*.82/math.hypot(w, h)}
            add(f"state-{i}", "image", "midground", (w, h), xy=(start_x, start_y), data=src,
                action=action)
            event(f"state-{i}", "paper_crinkle", tick)
        add("front", "image", "foreground", (w, h), data=p["front"])
        event("front", "impact", land)

    else:  # anchor_locked_montage
        backgrounds = p["backgrounds"]
        _unique(backgrounds, root, "Anchor montage backgrounds")
        _alpha(p["hero"], root, "Locked hero")
        ticks = _tick_frames(start, len(backgrounds), p["cadence"], fps)
        if ticks[-1] > end:
            raise ValueError("Montage shot must include every full background interval")
        if rig.get("keyframes") or shot.get("camera", {}).get("keyframes"):
            raise ValueError("An anchor-locked montage cannot animate the shared rig or camera")
        for i, src in enumerate(backgrounds):
            add(f"background-{i}", "image", "background", (w, h), data={"fit": "cover", **src},
                action={"behavior": "swap", "first": ticks[i], "last": ticks[i+1],
                        "settled": i == len(backgrounds)-1})
            event(f"background-{i}", "shutter", ticks[i])
        ring = max(8, round(min(w, h)*.72))
        add("reticle", "shape", "midground", (ring, ring), fill_role="primary_accent",
            action={"behavior": "reticle", "raster": "reticle", "ticks": ticks})
        add("hero", "image", "foreground", (w, h), data=p["hero"],
            action={"behavior": "locked"})

    return planes, events


def compile_scene(scene, root):
    """Resolve all recipes before binding; preserve every ordinary input byte."""
    if not any(isinstance(layer, dict) and layer.get("kind") == "collage_scene"
               for shot in scene.get("shots", []) for layer in shot.get("layers", [])):
        return scene
    if "look_profile" not in scene:
        raise ValueError("Collage scene recipes require an actual look_profile.json")
    w, h = (_integer(scene.get(key), key, 2) for key in ("width", "height"))
    if w*h > 64_000_000:
        raise ValueError("Master exceeds 64 million pixels")
    out = deepcopy(scene)
    for shot in out["shots"]:
        if not any(layer.get("kind") == "collage_scene" for layer in shot["layers"]):
            continue
        _integer(shot.get("start_frame"), "shot start")
        _integer(shot.get("end_frame"), "shot end", shot["start_frame"]+1)
        layers, owners, groups = [], set(), []
        for entry in shot["layers"]:
            if entry.get("kind") != "collage_scene":
                layers.append(entry)
                continue
            planes, events = _compile(entry, shot, out, root)
            owner = entry["id"]
            if owner in owners:
                raise ValueError("Recipe IDs must be unique within a shot")
            owners.add(owner)
            layers.extend(planes)
            groups.append({"id": owner, "recipe": entry["recipe"],
                           "layer_ids": [layer["id"] for layer in planes], "events": events})
        ids = [layer["id"] for layer in layers]
        if len(ids) != len(set(ids)) or owners & set(ids):
            raise ValueError("Expanded collage plane and group IDs must not collide")
        shot["layers"] = layers
        shot["_collage_groups"] = groups
    return out


def check_sequences(scene, registry):
    """The foreground must be the registered matte of this exact background."""
    for shot in scene["shots"]:
        groups = {}
        for layer in shot["layers"]:
            action = layer.get("_recipe")
            spec = layer.get("image_sequence")
            if not action or not spec:
                continue
            sequence = registry.sequences[str((registry.root/spec["manifest"]).resolve())]
            label = action["plane"]
            if label in {"subject", "hero", "occluder", "midground"} and sequence.value["track"] != "foreground":
                raise ValueError("A moving recipe cutout requires the actual foreground sequence")
            if action["name"] == "text_behind_subject":
                if label == "background" and sequence.value["track"] != "background":
                    raise ValueError("A text-behind pair needs the actual background sequence")
                groups.setdefault(action["id"], []).append(sequence.value["source"])
        for rows in groups.values():
            if any(row != rows[0] for row in rows):
                raise ValueError("Text-behind foreground and background must share the same original source and trim")


def events_for_scene(scene, profile):
    """Authored event rows for the shared Foley planner; not an audio verdict."""
    events = []
    for shot in scene["shots"]:
        for group in shot.get("_collage_groups", []):
            for index, event in enumerate(group["events"]):
                events.append({**event, "id": f"{shot['id']}:{group['id']}:{index}", "shot_id": shot["id"],
                               "profile_sound": deepcopy(profile["sound"]),
                               "scope": "Authored recipe timing; confirm actual delivered cadence, visibility and PCM separately"})
    return events


def _unit(frame, first, last):
    return min(1., max(0., (frame-first)/max(1.e-8, last-first)))


def _brand_time(layer, fraction):
    speed = layer["_profile_motion"]["speed"]
    return speed*fraction/(1+(speed-1)*fraction)


def _turn(layer, frame):
    a = layer["_recipe"]
    u = _brand_time(layer, _unit(frame, a["first"], a["last"]))
    return -175.*ease("cubic", u)


def apply_pose(layer, frame, width, height, pose):
    """Apply recipe mechanics after the child's own real depth projection.

    The rig is a screen-space similarity. Scaling the projected source and
    adjusting the effective focal length by the same factor preserves its
    projective denominator; x/y tilt still belongs to the individual leaf.
    """
    a = layer["_recipe"]
    first, last = a["start"], a["end"]-1
    time = math.floor(frame+.5)
    action = a.get("behavior")
    w, h = width, height
    unit = min(w, h)/720
    if action == "diorama":
        depth = a["depth"]
        t = _brand_time(layer, _unit(frame, first, last))
        u = ease("SMOOTH_PAN_SINE", t)
        if a["plane"] == "occluder":
            v = _brand_time(layer, _unit(frame, first, first+a["crossing_frames"]))
            # One full offstage-to-offstage traverse. The source weight is
            # split between genuine camera parallax and separate local travel.
            direction = (ease("SMOOTH_PAN_SINE", v)-.5)
            pose["x"] += direction*w*(depth["camera_ratio"]+depth["local_crossing_ratio"])*.65
            pose["focus_blur"] += depth["blur_px"]
        else:
            weight = depth["source_action_weight"]
            pose["scale"] *= 1+.12*weight*u
            pose["x"] -= w*.025*weight*u
            pose["y"] += min(h*.035, 15*unit)*weight*u
    elif action == "page":
        rotation = _turn(layer, frame)
        if abs(rotation+90) < .0001:
            # An exactly edge-on zero-area leaf paints nothing. Avoid an
            # invalid inverse homography; continue measuring its nearby poses.
            pose["opacity"] = 0.
        pose["rotation_y"] += rotation
        if a["hide_after"] is not None and frame >= a["hide_after"]:
            pose["opacity"] = 0.
    elif action == "focus":
        v = _brand_time(layer, _unit(frame, first+(last-first)*.42, first+(last-first)*.82))
        target = ease("SMOOTH_PAN_SINE", v)
        pose["focus_blur"] += (1-target if a["foreground"] else target)*14*unit
    elif action == "zoom":
        if time < a.get("appear", a["first"]):
            pose["opacity"] = 0.
        u = _brand_time(layer, _unit(frame, a["first"], a["last"]))
        ratio = 1+(a["initial_scale"]-1)*(1-ease("EXPO_OUT_SNAP", u))
        cx, cy = a["centre"]
        # Move the original picture centre from the viewport centre into the
        # frame. Both picture and hollow frame use this exact same transform.
        delta = (ratio-1)/(a["initial_scale"]-1)
        pose["x"] = cx+(pose["x"]-cx)*ratio+(w/2-cx)*delta
        pose["y"] = cy+(pose["y"]-cy)*ratio+(h/2-cy)*delta
        pose["scale"] *= ratio
    elif action == "fold":
        if time < a["first"] or (a["last"] is not None and time >= a["last"]):
            pose["opacity"] = 0.
        # Sprites already encode progressive paper compaction. Use an
        # additional scale only for the flight, ending fully behind the lip.
        pose["scale"] *= .64
        if a["last"] is None:
            u = _unit(frame, a["first"], a["land"])
            pose["x"] += (a["target"][0]-layer["x"])*u
            pose["y"] += (a["target"][1]-layer["y"])*u-4*a["arc"]*u*(1-u)
            pose["rotation"] += 450*u
            pose["scale"] *= 1+(a["ball_scale"]/.64-1)*ease("EXPO_OUT_SNAP", u)
    elif action == "swap":
        if time < a["first"] or (time >= a["last"] and not a["settled"]):
            pose["opacity"] = 0.
        u = _brand_time(layer, _unit(frame, a["first"], a["last"]-1))
        pose["scale"] *= 1+.16*(1-ease("EXPO_OUT_SNAP", u))
    elif action == "reticle":
        ticks = a["ticks"]
        index = min(len(ticks)-2, max(0, sum(time >= t for t in ticks)-1))
        u = _brand_time(layer, _unit(frame, ticks[index], ticks[index+1]-1))
        pose["rotation"] += (index+ease("EXPO_OUT_SNAP", u))*23.
    rig = a["rig"]
    if rig:
        record = profile_keyframes({**rig, "_profile_motion": layer["_profile_motion"]}, frame, RIG_DEFAULTS)
        angle = math.radians(record["rotation"])
        c, s, scale = math.cos(angle), math.sin(angle), record["scale"]
        dx, dy = pose["x"]-w/2, pose["y"]-h/2
        pose["x"] = w/2+record["dx"]+scale*(dx*c-dy*s)
        pose["y"] = h/2+record["dy"]+scale*(dx*s+dy*c)
        pose["rotation"] += record["rotation"]
        pose["scale"] *= scale
        if "perspective" in pose:
            pose["perspective"] *= scale
    return pose


def raster_animated(layer):
    action = layer.get("_recipe", {})
    return (action.get("raster") in {"page", "string"}
            or (action.get("raster") == "ribbon" and action.get("side") == "lettering"))


def _ribbon(image, layer, frame):
    """Map a printed strip to a cylindrical parameterization with an open centre."""
    a = layer["_recipe"]
    w, h = image.size
    side = a["side"]
    x = np.arange(w, dtype=np.float32)
    u = (x+.5)*2/w-1
    bulge = np.sqrt(np.maximum(0., 1-u*u))
    curve = np.rint((-.235 if side == "back" else .235)*h*bulge).astype(int)
    yy = np.arange(h)[:, None]-curve[None, :]
    band = (yy >= h*.305) & (yy < h*.695)
    shift = 0.
    if side == "lettering":
        q = _brand_time(layer, _unit(frame, a["start"], a["end"]-1))
        shift = w*a["travel"]*(1-ease("EXPO_OUT_SNAP", q))
        # Follow the same centreline as the front paper face; the raster can
        # enter from the side but never paints outside its actual band.
        box = image.getchannel("A").getbbox()
        if box and (box[1] < h*.305 or box[3] > h*.695+1):
            raise ValueError("Ribbon lettering exceeds the actual band; reduce font_size or recompose")
        shifted = image.convert("RGBa").transform(
            image.size, Image.Transform.AFFINE, (1, 0, -shift, 0, 1, 0), Image.Resampling.BICUBIC)
        image = shifted.convert("RGBA")
    array = np.asarray(image.convert("RGBA"))
    pixels = array[np.clip(yy, 0, h-1), np.arange(w)[None, :]].copy()
    pixels[~band] = 0
    if side != "lettering":
        shading = ((.49+.23*bulge) if side == "back" else (.78+.22*bulge))
        pixels[..., :3] = np.rint(pixels[..., :3]*shading[None, :, None]).astype(np.uint8)
    output = Image.fromarray(pixels, "RGBA")
    output.info["arc"] = {"side": side, "slide_px": shift,
                          "mask": "Printed width clipped to the same per-column cylindrical paper band"}
    return output


def apply_raster(image, layer, frame, profile):
    """Recipe-local pigments and masks; never apply master grade or cadence."""
    a = layer["_recipe"]
    raster = a.get("raster")
    original_info = dict(image.info)
    w, h = image.size
    if raster == "ribbon":
        image = _ribbon(image, layer, frame)
    elif raster == "page":
        angle = _turn(layer, frame)
        back = angle < -90
        if back:
            image = ImageOps.mirror(image)
        pixels = np.asarray(image.convert("RGBA")).copy()
        # A moving shadow belongs to the hinged paper, not the rest of the set.
        phase = abs(math.sin(math.radians(angle)))
        fold = np.exp(-np.arange(w, dtype=np.float32)/max(1, .14*w))
        shade = 1-(.08+.52*phase)*fold
        pixels[..., :3] = np.rint(pixels[..., :3]*shade[None, :, None]).astype(np.uint8)
        image = Image.fromarray(pixels, "RGBA")
        image.info["page"] = {"rotation_y": angle, "back_face": back, "fold_shadow": float(1-shade[0])}
    elif raster == "string":
        u = _brand_time(layer, _unit(frame, a["first"], a["last"]))
        u = ease("EXPO_OUT_SNAP", u)
        p, q = a["points"]
        endpoint = [x+(y-x)*u for x, y in zip(p, q)]
        image = Image.new("RGBA", image.size)
        if u > 0:
            ImageDraw.Draw(image).line([tuple(p), tuple(endpoint)], fill=layer["fill"],
                                       width=max(1, round(layer["stroke_width"])))
        image.info["string"] = {"progress": u, "pins": [p, q], "current_tip": endpoint}
    elif raster == "frame":
        x, y, width, height = a["aperture"]
        draw = ImageDraw.Draw(image)
        if a["variant"] == "museum":
            border = a["border"]
            draw.rectangle((0, 0, w-1, h-1), outline=profile["palette"]["secondary_accent"],
                           width=max(1, round(border*.45)))
            draw.rectangle((x-1, y-1, x+width, y+height), outline=profile["palette"]["paper_ink"],
                           width=1)
        draw.rectangle((x, y, x+width-1, y+height-1), fill=(0, 0, 0, 0))
        image.info["frame_aperture"] = a["aperture"]
    elif raster == "reticle":
        image = Image.new("RGBA", (w, h))
        draw = ImageDraw.Draw(image)
        weight = max(1, round(layer["stroke_width"]))
        for i in range(23):
            angle = i*math.tau/23
            radii = (.415 if i % 5 == 0 else .456, .49)
            draw.line([(w*(.5+r*math.cos(angle)), h*(.5+r*math.sin(angle)))
                       for r in radii], fill=layer["fill"], width=weight)
    image.info.update(original_info)
    image.info["collage_plane"] = {"group": a["id"], "recipe": a["name"], "plane": a["plane"],
                                    "profile_sha256": profile["_runtime"]["sha256"],
                                    "profile_motion": layer["_profile_motion"],
                                    "profile_sound": profile["sound"]}
    return image


def plane_inventory(renderer, shot_id, frame):
    """Exact namespaced IDs and effected controls for authored ledger producers.

    This is geometry/source evidence, not a claim of legibility, coverage or
    final playback. It calls the same projection as render and exposure probes.
    """
    from .renderer import project, projected_points
    shot = next((shot for shot in renderer.scene["shots"] if shot["id"] == shot_id), None)
    if shot is None:
        raise ValueError("Choose an actual shot")
    _number(frame, "frame")
    rows = []
    for layer in shot["layers"]:
        if "_recipe" not in layer:
            continue
        pose = project(layer, shot.get("camera", {}), frame, renderer.width, renderer.height)
        w, h = layer["size"]
        corners = (projected_points([[0, 0], [w, 0], [w, h], [0, h]], pose, (w, h)).tolist()
                   if pose["opacity"] > 0 else None)
        source = layer.get("path") or layer.get("image_sequence", {}).get("manifest")
        row = {"shot_id": shot_id, "layer_id": layer["id"], "kind": layer["kind"],
               "role": layer["role"], "group": layer["_recipe"]["id"],
               "recipe": layer["_recipe"]["name"], "source_size": [w, h],
               "pose": pose, "projected_corners": corners}
        if source:
            path = (renderer.root/source).resolve()
            row["source"] = {"shot_id": shot_id, "layer_id": layer["id"],
                             "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        rows.append(row)
    return rows


def check_geometry(scene):
    """Validate authored geometry and event handles before rendering/hashing.

    This is not a certificate for every fractional sample. Rendering continues
    to guard the true projected corners at each exposure, including between keys.
    """
    from .renderer import project, projected_points
    for shot in scene.get("shots", []):
        if not shot.get("_collage_groups"):
            continue
        camera = shot.get("camera", {})
        for layer in shot["layers"]:
            a = layer.get("_recipe")
            if not a:
                continue
            if a.get("behavior") == "locked" and camera.get("_physical_shakes"):
                raise ValueError("A montage hero must not inherit an impact shake")
            times = {shot["start_frame"], (shot["start_frame"]+shot["end_frame"]-1)/2,
                     shot["end_frame"]-1}
            for source in [camera, layer, a["rig"]]:
                times.update(row["frame"] for row in source.get("keyframes", []))
            times.update(a[key] for key in ("first", "last", "land", "entry") if a.get(key) is not None)
            times.update(a.get("ticks", []))
            w, h = layer["size"]
            for frame in times:
                pose = project(layer, camera, frame, scene["width"], scene["height"])
                if pose["opacity"] <= 0:
                    continue
                points = projected_points([[0,0], [w,0], [w,h], [0,h]], pose, (w, h))
                if not np.all(np.isfinite(points)):
                    raise ValueError("Recipe projection produced a nonfinite plane")
