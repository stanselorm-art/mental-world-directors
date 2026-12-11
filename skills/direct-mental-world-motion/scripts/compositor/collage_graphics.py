"""Eight real, deterministic collage information planes.

The recipes adapt 99phx/documentary-collage-motion at
c2c32f4f26680fad736008cfea066403c24473c7,
skills/documentary-collage-motion/references/05-typography-and-modules.md and
references/07-production-playbook-and-gotchas.md. Copyright (c) 2026 Paul
Dantas, MIT; retained notice: third_party/documentary-collage-motion/LICENSE.
The Pillow/NumPy raster algorithms, information clocks, validation and evidence
below are original integration code. No source palette or font is copied.

All times are global master frames. Geometry can use fractional shutter times;
letters, selected words and odometer rows use ONE integer information tick.
``component_events`` describes authored timing, never measured visibility or
an assertion that an audio file exists. The sound stage must map those records
through the actual delivered cadence before synthesizing/placing PCM.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import math
import re
import unicodedata

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .profile_skin import (COLLAGE_COMPONENT_FONT_ROLES, _contrast,
                           apply_card_edge, material_plane, motion_progress,
                           profile_keyframes)
from .typography import (clusters, draw_text, finite, load_font, plane_size,
                         render_type, rgba, text_width)

COLLAGE_COMPONENTS = frozenset(COLLAGE_COMPONENT_FONT_ROLES)
_EVENT_SCOPE = ("Authored component timing, not observed visibility. Resolve the "
                "final cadence/structural clock before rendering and measuring PCM.")


def _integer(value, name, *, low=0):
    if type(value) is not int or value < low:
        raise ValueError(f"{name} must be an integer >= {low}")
    return value


def _text(value, name="text", *, empty=False):
    if not isinstance(value, str) or (not empty and not value.strip()):
        raise ValueError(f"{name} must be exact {'possibly empty ' if empty else 'nonempty '}string copy")
    if any(unicodedata.category(c) == "Cc" and c != "\n" for c in value):
        raise ValueError(f"{name} contains a control character")
    return value


def _point(value, name, *, unit=True):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} needs exactly two coordinates")
    result = [finite(v, name) for v in value]
    if unit and any(not 0 <= v <= 1 for v in result):
        raise ValueError(f"{name} must be normalized to 0..1")
    return result


def _keys(value, allowed, name):
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise ValueError(f"{name} has unknown fields or is not an object")
    return value


def _window(spec, fps):
    start = _integer(spec.get("start_frame", 0), "start_frame")
    end = _integer(spec.get("end_frame", start + max(1, round(fps * 2))), "end_frame")
    if end <= start:
        raise ValueError("A graphic needs an exclusive end_frame after start_frame")
    return start, end


def _at(value, name, window):
    value = _integer(value, name)
    if not window[0] <= value < window[1]:
        raise ValueError(f"{name} must lie inside the component's half-open interval")
    return value


def _ticks(value, count, name, window):
    if not isinstance(value, list) or len(value) != count:
        raise ValueError(f"{name} must contain one explicit frame for each of the {count} states")
    result = [_at(v, name, window) for v in value]
    if any(b <= a for a, b in zip(result, result[1:])):
        raise ValueError(f"{name} must be strictly increasing; no states are silently merged")
    return result


def _bound(spec):
    if not spec.get("_profile_bound") or not spec.get("_graphics_profile_sha256"):
        raise ValueError("Collage graphics require actual look-profile binding and collage_typography opt-in")
    for field in ("_profile_motion", "_profile_sound", "_graphics_palette", "typography_role_evidence"):
        if not isinstance(spec.get(field), dict):
            raise ValueError(f"A bound collage graphic needs {field}")
    if not isinstance(spec.get("_profile_canvas_size"), list):
        raise ValueError("Collage graphics require their actual master canvas size")


def _plan(spec, fps):
    """Validate authoring without opening fonts or rendering a frame."""
    if not isinstance(spec, dict):
        raise ValueError("Graphic spec must be an object")
    _bound(spec)
    fps = finite(fps, "fps", positive=True)
    width, height = plane_size(spec)
    kind = spec.get("component", spec.get("type"))
    if not isinstance(kind,str) or kind not in COLLAGE_COMPONENTS:
        raise ValueError(f"Unknown collage graphic: {kind}")
    window = _window(spec, fps)
    start, end = window
    plan = {"kind": kind, "start": start, "end": end, "width": width, "height": height}
    if kind == "flash_word":
        text = _text(spec.get("text"))
        if len(re.findall(r"\S+", text)) != 1 or text.strip() != text:
            raise ValueError("flash_word requires one exact word, without leading/trailing whitespace")
        cues = spec.get("words")
        if not isinstance(cues, list) or len(cues) != 1:
            raise ValueError("flash_word requires its one exact spoken-word cue")
        cue = _keys(cues[0], {"text", "start_frame", "end_frame"}, "flash word cue")
        if cue.get("text") != text:
            raise ValueError("The flash cue must match the exact visible word")
        arrival = _at(cue.get("start_frame"), "flash cue start", window)
        cue_end = _integer(cue.get("end_frame"), "flash cue end")
        if not arrival < cue_end <= end:
            raise ValueError("The flash cue must end after arrival and within its plane interval")
        climax = spec.get("climax", True)
        if type(climax) is not bool:
            raise ValueError("flash_word climax must be boolean")
        if climax and arrival < 3:
            raise ValueError("A climax word needs three real nonnegative master frames before its arrival")
        pop_end = arrival + fps * .15
        if math.ceil(pop_end) >= end:
            raise ValueError("The flash word interval must contain its complete 0.15-second pop and a hold")
        plan.update(text=text, arrival=arrival, cue_end=cue_end, climax=climax,
                    pop_end=pop_end, blank_frames=list(range(arrival-3, arrival)) if climax else [])
    elif kind == "typewriter_selection":
        text = _text(spec.get("text"))
        letters = clusters(text)
        ticks = _ticks(spec.get("typing_frames"), len(letters), "typing_frames", window)
        selection = _keys(spec.get("selection"),
                          {"word_indices", "step_frames", "punch_start_frame", "punch_end_frame", "scale", "allow_context_crop"},
                          "typewriter selection")
        tokens = re.findall(r"\S+", text)
        indices = selection.get("word_indices")
        if not isinstance(indices, list) or not indices or any(type(i) is not int or not 0 <= i < len(tokens) for i in indices):
            raise ValueError("selection.word_indices must name actual words")
        if indices != list(range(indices[0], indices[-1]+1)):
            raise ValueError("A selection must grow across one ordered contiguous word span")
        selection_ticks = _ticks(selection.get("step_frames"), len(indices), "selection.step_frames", window)
        if selection_ticks[0] <= ticks[-1]:
            raise ValueError("Selection begins after the complete exact text has been typed")
        punch_start = _at(selection.get("punch_start_frame"), "punch_start_frame", window)
        punch_end = _at(selection.get("punch_end_frame"), "punch_end_frame", window)
        if not ticks[-1] <= punch_start < punch_end or punch_start > selection_ticks[0]:
            raise ValueError("The selection punch starts after typing and no later than selection")
        scale = finite(selection.get("scale", 2.4), "selection scale")
        if not 2.2 <= scale <= 2.6:
            raise ValueError("The selection requires an actual 2.2–2.6x punch-in")
        crop=selection.get("allow_context_crop",False)
        if type(crop) is not bool:
            raise ValueError("selection.allow_context_crop must be boolean")
        plan.update(text=text, letters=letters, ticks=ticks, indices=indices,
                    selection_ticks=selection_ticks, punch_start=punch_start,
                    punch_end=punch_end, scale=scale,allow_context_crop=crop)
    elif kind == "hand_drawn_callout":
        choices = [key for key in ("path", "points", "ellipse") if key in spec]
        if len(choices) != 1:
            raise ValueError("A hand-drawn callout needs exactly one SVG path, points list or ellipse")
        shape = choices[0]
        if shape == "ellipse":
            box = spec["ellipse"]
            if not isinstance(box, (list, tuple)) or len(box) != 4:
                raise ValueError("ellipse needs normalized [left,top,width,height]")
            box = [finite(v, "ellipse") for v in box]
            if min(box[:2]) < 0 or min(box[2:]) <= 0 or box[0]+box[2] > 1 or box[1]+box[3] > 1:
                raise ValueError("The ellipse must fit within its component plane")
            plan["ellipse"] = box
        duration = min(.42, max(.32, float(spec["_profile_motion"]["transition_seconds"])*.6))
        draw_start = _at(spec.get("draw_start_frame", start), "draw_start_frame", window)
        draw_end = _at(spec.get("draw_end_frame", draw_start+max(1, round(fps*duration))), "draw_end_frame", window)
        seconds = (draw_end-draw_start)/fps
        # A half-frame quantization tolerance, not an arbitrary extension.
        if draw_end <= draw_start or seconds < .32-.5/fps-1e-9 or seconds > .42+.5/fps+1e-9:
            raise ValueError("Callout drawing must take 0.32–0.42 seconds, rounded to the master frame grid")
        arrow = spec.get("arrowhead", shape != "ellipse")
        if type(arrow) is not bool:
            raise ValueError("arrowhead must be boolean")
        plan.update(shape=shape, draw_start=draw_start, draw_end=draw_end, arrowhead=arrow)
    elif kind == "vertical_odometer":
        values = spec.get("values")
        if not isinstance(values, list) or not values:
            raise ValueError("An odometer requires an authored list of exact dates/numbers")
        text_values = []
        for value in values:
            if type(value) is int:
                value = str(value)
            text_values.append(_text(value, "odometer value"))
        ticks = _ticks(spec.get("update_frames"), len(values), "update_frames", window)
        plan.update(values=text_values, ticks=ticks)
    elif kind == "radar_tags":
        count = _integer(spec.get("rings", 3), "radar rings", low=1)
        if count > min(width, height):
            raise ValueError("Radar rings need at least one native pixel of radial separation")
        tags = spec.get("tags")
        if not isinstance(tags, list) or not tags:
            raise ValueError("Radar tags require actual labelled paper/engraved tags")
        parsed = []
        ids = set()
        previous = -1
        for tag in tags:
            _keys(tag, {"id", "text", "position", "size", "start_frame", "settle_frame"}, "radar tag")
            identifier = _text(tag.get("id"), "tag id")
            if identifier in ids:
                raise ValueError("Radar tag IDs must be unique")
            ids.add(identifier)
            at = _at(tag.get("start_frame"), "tag start_frame", window)
            if at <= previous:
                raise ValueError("Radar tags require strictly staggered arrival frames")
            previous = at
            settle = _at(tag.get("settle_frame", at+max(1, round(fps*.22))), "tag settle_frame", window)
            if settle <= at:
                raise ValueError("A radar tag must have a positive physical arrival interval")
            dimensions = tag.get("size")
            if not isinstance(dimensions, list) or len(dimensions) != 2 or any(type(v) is not int or v <= 0 for v in dimensions):
                raise ValueError("A radar tag needs exact native [width,height]")
            if dimensions[0] > width or dimensions[1] > height or min(dimensions) <= 4*float(spec["line_width"])+8:
                raise ValueError("A radar tag must fit the real plane and reserve space for its hole, ink and text")
            parsed.append({**tag, "id": identifier, "text": _text(tag.get("text"), "tag text"),
                           "position": _point(tag.get("position"), "tag position"),
                           "size": dimensions, "start_frame": at, "settle_frame": settle})
        center = _point(spec.get("radar_center", [.35, .5]), "radar_center")
        radius = finite(spec.get("radar_radius", .32), "radar_radius", positive=True)
        if radius > .5:
            raise ValueError("radar_radius is a normalized fraction <= .5 of the smaller dimension")
        plan.update(rings=count, tags=parsed, center=center, radius=radius)
    elif kind == "speech_stamp_pop":
        variant = spec.get("variant")
        if variant not in {"speech", "stamp"}:
            raise ValueError("speech_stamp_pop variant must be speech or stamp")
        contact = _at(spec.get("contact_frame"), "contact_frame", window)
        if contact <= start:
            raise ValueError("A pop requires a real approach interval before contact")
        plan.update(text=_text(spec.get("text")), variant=variant, contact=contact)
        if variant == "speech":
            plan["tail"] = _point(spec.get("tail", [.22, .9]), "speech tail")
            if plan["tail"][1] <= .7:
                raise ValueError("Speech tail must extend below the actual bubble body")
    elif kind == "ink_bleed":
        reveal_end = _at(spec.get("reveal_end_frame", start+max(1, round(fps*float(spec["_profile_motion"]["transition_seconds"])))),
                         "reveal_end_frame", window)
        if reveal_end <= start:
            raise ValueError("Ink absorption needs a positive reveal interval")
        plan.update(text=_text(spec.get("text")), reveal_end=reveal_end)
    else:
        plan.update(_diagram_plan(spec, window))
    return plan


def _diagram_plan(spec, window):
    meaning = _text(spec.get("meaning"), "graphic metaphor meaning")
    nodes = spec.get("nodes")
    links = spec.get("links")
    if not isinstance(nodes, list) or len(nodes) < 2 or not isinstance(links, list) or not links:
        raise ValueError("A metaphor diagram needs at least two authored nodes and one actual relationship")
    parsed, identifiers = [], set()
    for item in nodes:
        _keys(item, {"id", "label", "meaning", "position", "size", "shape", "color_role", "keyframes", "appear_frame", "role_change"}, "metaphor node")
        identifier = _text(item.get("id"), "node id")
        if identifier in identifiers:
            raise ValueError("Metaphor node IDs must be unique")
        identifiers.add(identifier)
        shape = item.get("shape")
        if shape not in {"circle", "rectangle", "diamond", "arrow"}:
            raise ValueError("Metaphor nodes use authored circle/rectangle/diamond/arrow geometry")
        dimensions = _point(item.get("size"), "node size")
        if min(dimensions) <= 0:
            raise ValueError("Node size must be positive")
        position = _point(item.get("position"), "node position")
        frames = item.get("keyframes", [])
        if not isinstance(frames, list):
            raise ValueError("Node keyframes must be a list")
        previous = -1
        for row in frames:
            _keys(row, {"frame", "x", "y", "rotation"}, "node keyframe")
            at = _at(row.get("frame"), "node frame", window)
            if at <= previous:
                raise ValueError("Node keyframes must be strictly increasing")
            previous = at
            if not any(k in row for k in ("x", "y", "rotation")):
                raise ValueError("A node keyframe must change actual geometry")
            for key in ("x", "y"):
                if key in row and not 0 <= finite(row[key], key) <= 1:
                    raise ValueError("Node positions must remain normalized")
            if "rotation" in row:
                finite(row["rotation"], "rotation")
        color_role = item.get("color_role", "primary_accent")
        if color_role not in spec["_graphics_palette"]:
            raise ValueError("Node color_role must be present in look_profile.json")
        role_change = item.get("role_change")
        if role_change is not None:
            _keys(role_change, {"frame", "color_role", "reason"}, "node role_change")
            _at(role_change.get("frame"), "role change frame", window)
            if role_change.get("color_role") not in spec["_graphics_palette"]:
                raise ValueError("A role change must select an actual palette role")
            _text(role_change.get("reason"), "role change reason")
        parsed.append({**item, "id": identifier, "position": position, "size": dimensions,
                       "shape": shape, "color_role": color_role, "keyframes": frames,
                       "label": _text(item.get("label", ""), "node label", empty=True),
                       "meaning": _text(item.get("meaning"), "node meaning"),
                       "appear_frame": _at(item.get("appear_frame", window[0]), "node appear_frame", window)})
    parsed_links = []
    ids = set()
    for item in links:
        _keys(item, {"id", "from", "to", "meaning", "start_frame", "end_frame", "control", "color_role", "arrowhead"}, "metaphor link")
        identifier = _text(item.get("id"), "link id")
        if identifier in ids or item.get("from") not in identifiers or item.get("to") not in identifiers or item["from"] == item["to"]:
            raise ValueError("Links need unique IDs and two distinct actual node IDs")
        ids.add(identifier)
        first = _at(item.get("start_frame"), "link start_frame", window)
        last = _at(item.get("end_frame"), "link end_frame", window)
        if last <= first:
            raise ValueError("A relationship stroke needs a positive drawing interval")
        role = item.get("color_role", "secondary_accent")
        if role not in spec["_graphics_palette"]:
            raise ValueError("Link color_role must be present in look_profile.json")
        arrow = item.get("arrowhead", True)
        if type(arrow) is not bool:
            raise ValueError("Link arrowhead must be boolean")
        parsed_links.append({**item, "id": identifier, "start_frame": first, "end_frame": last,
                             "meaning": _text(item.get("meaning"), "link meaning"), "color_role": role,
                             "arrowhead": arrow,
                             "control": _point(item["control"], "link control") if "control" in item else None})
    return {"meaning": meaning, "nodes": parsed, "links": parsed_links}


def component_events(spec, fps):
    """Return exact authored event records, independently of raster evaluation."""
    plan = _plan(spec, fps)
    target = str(spec.get("id", plan["kind"]))
    events = []
    def add(family, first, last=None, **details):
        last = first+1 if last is None else last
        events.append({"id": f"{target}:{plan['kind']}:{len(events)}", "target": target,
                       "component": plan["kind"], "family": family,
                       "start_frame": int(first), "end_frame": int(last), "sync_frame": int(first),
                       "profile_sound": deepcopy(spec["_profile_sound"]), "scope": _EVENT_SCOPE, **details})
    kind = plan["kind"]
    if kind == "flash_word":
        add("soft_ui_pop", plan["arrival"], word=plan["text"], blank_frames=plan["blank_frames"])
    elif kind == "typewriter_selection":
        for index, (letter, frame) in enumerate(zip(plan["letters"], plan["ticks"])):
            add("typewriter_click", frame, cluster_index=index, text=letter)
        # Peak speed is measured on the authored master interval, not assumed
        # to be its first frame: a profile may have a steep ease-in/out curve.
        peak=max(range(plan["punch_start"],plan["punch_end"]),key=lambda at:
                 _unit(at+1,plan["punch_start"],plan["punch_end"],spec)-_unit(at,plan["punch_start"],plan["punch_end"],spec))
        add("whoosh",max(0,peak-2),peak_speed_frame=peak,requested_start_frame=peak-2,
            preroll_clamped=peak<2,geometry="selection_punch")
        for index, frame in zip(plan["indices"], plan["selection_ticks"]):
            add("typewriter_click", frame, selection_word_index=index)
    elif kind == "hand_drawn_callout":
        add("pen_scratch", plan["draw_start"], plan["draw_end"]+1)
    elif kind == "vertical_odometer":
        for index, frame in enumerate(plan["ticks"]):
            add("typewriter_click", frame, row=index, value=plan["values"][index])
    elif kind == "radar_tags":
        for tag in plan["tags"]:
            add("soft_ui_pop", tag["start_frame"], tag_id=tag["id"])
    elif kind == "speech_stamp_pop":
        add("stamp_slam" if plan["variant"] == "stamp" else "soft_ui_pop",
            plan["contact"] if plan["variant"] == "stamp" else plan["start"], variant=plan["variant"])
    elif kind == "ink_bleed":
        add("pen_scratch", plan["start"], plan["reveal_end"]+1)
    else:
        for node in plan["nodes"]:
            add("soft_ui_pop", node["appear_frame"], node_id=node["id"])
        for link in plan["links"]:
            add("pen_scratch", link["start_frame"], link["end_frame"]+1, link_id=link["id"])
    return sorted(events,key=lambda item:(item["sync_frame"],item["id"]))


def _unit(frame, first, last, spec, *, spatial=False):
    if last <= first:
        return float(frame >= last)
    return motion_progress((frame-first)/(last-first), spec["_profile_motion"], spatial=spatial)


def _layout(spec, text, asset_root, *, size=None, color=None, padding=None,
            align=None, vertical=None):
    typed = {"size": list(size or plane_size(spec)), "font": spec["font"], "font_index": spec.get("font_index", 0),
             "font_size": spec["font_size"], "tracking": spec["tracking"], "line_spacing": spec["line_spacing"],
             "text": text, "color": color or spec["color"], "padding": spec["padding"] if padding is None else padding,
             "align": align or spec.get("align", "center"),
             "vertical_align": vertical or spec.get("vertical_align", "middle"),
             "wrap": spec.get("wrap", True)}
    if "_copy_budget" in spec:
        typed["_copy_budget"] = spec["_copy_budget"]
        typed["copy_kind"] = spec.get("copy_kind","title")
    return render_type(typed, frame=0, fps=1, asset_root=asset_root)


def _record_text(canvas, image, *, offset=(0, 0), visible=True):
    info = deepcopy(image.info)
    for row in info.get("words", []):
        row["box"] = [value+offset[i % 2] for i, value in enumerate(row["box"])]
        row["visible"] = visible
    canvas.info.setdefault("text_regions", []).append({"text": info.get("text", ""),
        "font_path": info.get("font_path"), "font_size": info.get("font_size"),
        "words": info.get("words", []), "visible": visible})


def _scaled(image, factor, *, center=None):
    if abs(factor-1) < 1e-12:
        return image.copy()
    cx, cy = center or (image.width/2, image.height/2)
    return image.transform(image.size, Image.Transform.AFFINE,
                           (1/factor, 0, cx-cx/factor, 0, 1/factor, cy-cy/factor),
                           resample=Image.Resampling.BICUBIC)


def _fit_scaled_ink(image, factor, center, name, *, margin=1):
    box = image.getchannel("A").getbbox()
    if box is None:
        return
    cx, cy = center
    projected = [cx+(box[0]-cx)*factor, cy+(box[1]-cy)*factor,
                 cx+(box[2]-cx)*factor, cy+(box[3]-cy)*factor]
    if projected[0] < margin or projected[1] < margin or projected[2] > image.width-margin or projected[3] > image.height-margin:
        raise ValueError(f"{name} would clip glyphs/geometry; recompose its plane or font size")


def _arrow(draw, path, color, width, *, casing=None):
    if len(path) < 2:
        return
    a, b = path[-2], path[-1]
    angle = math.atan2(b[1]-a[1], b[0]-a[0])
    length = max(5., width*4)
    points = [(b[0]-length*math.cos(angle-.48), b[1]-length*math.sin(angle-.48)),
              b, (b[0]-length*math.cos(angle+.48), b[1]-length*math.sin(angle+.48))]
    if casing:
        draw.line(points, fill=casing, width=max(1, round(width*2.2)), joint="curve")
    draw.line(points, fill=color, width=max(1, round(width)), joint="curve")


def _stroke(canvas, paths, color, width, *, casing=None, arrow=False):
    if not paths:
        return
    # Subpixel coverage of a pen edge matters even during a held camera.
    # Bound supersampling memory independently of the authored path count.
    factor=3 if canvas.width*canvas.height <= 2_000_000 else 2 if canvas.width*canvas.height <= 6_000_000 else 1
    layer=Image.new("RGBA",(canvas.width*factor,canvas.height*factor))
    stroke_paths=[[(x*factor,y*factor) for x,y in path] for path in paths]
    width*=factor
    draw = ImageDraw.Draw(layer)
    for path in stroke_paths:
        if casing:
            draw.line(path, fill=casing, width=max(1, round(width*2.2)), joint="curve")
        draw.line(path, fill=color, width=max(1, round(width)), joint="curve")
    if arrow:
        _arrow(draw, stroke_paths[-1], color, width, casing=casing)
    canvas.alpha_composite(layer.resize(canvas.size,Image.Resampling.LANCZOS) if factor!=1 else layer)


def _flash(canvas, spec, plan, frame, tick, fps, seed, root):
    image = _layout(spec, plan["text"], root)
    visible = tick >= plan["arrival"]
    u = _unit(frame, plan["arrival"], plan["pop_end"], spec)
    scale = .84+.16*u
    if visible:
        _fit_scaled_ink(image, scale, (canvas.width/2, canvas.height/2), "Flash pop")
        canvas.alpha_composite(_scaled(image, scale))
    _record_text(canvas, image, visible=visible)
    canvas.info.update(display_text=plan["text"] if visible else "", word_cue=deepcopy(spec["words"][0]),
                       pop_scale=scale, pop_seconds=.15, blank_frames=plan["blank_frames"],
                       blank_scope="This component's actual brand-paper raster; whole-world breath is validated at the transition")


def _selection_geometry(words, selected, line_width):
    groups = []
    for index in selected:
        box = words[index]["box"]
        if groups and abs(groups[-1][1]-box[1]) < .01:
            groups[-1][2] = box[2]
        else:
            groups.append(list(box))
    handles = []
    if groups:
        # Put handle bars just outside glyph advances. On a heavy profile,
        # a bar centered on the first advance could obscure part of the word.
        for box in groups:
            box[0]-=line_width*.8
            box[2]+=line_width*.8
        first, last = groups[0], groups[-1]
        radius = max(3., line_width*2)
        handles = [{"bar": [first[0], first[1], first[0], first[3]], "center": [first[0], first[1]-radius], "radius": radius},
                   {"bar": [last[2], last[1], last[2], last[3]], "center": [last[2], last[3]+radius], "radius": radius}]
    return groups, handles


def _typewriter(canvas, spec, plan, frame, tick, fps, seed, root):
    full = _layout(spec, plan["text"], root, align=spec.get("align", "left"))
    words = full.info["words"]
    font, _ = load_font(spec, root)
    ascent, descent = font.getmetrics()
    count = sum(at <= tick for at in plan["ticks"])
    prefix = "".join(plan["letters"][:count])
    selected = [index for index, at in zip(plan["indices"], plan["selection_ticks"]) if at <= tick]
    groups, handles = _selection_geometry(words, selected, float(spec["line_width"]))
    typed_boxes = []
    cursor = None
    for match, word in zip(re.finditer(r"\S+", plan["text"]), words):
        visible = prefix[match.start():min(match.end(), len(prefix))] if len(prefix) > match.start() else ""
        x, top, right, bottom = word["box"]
        if visible:
            cursor = [x+text_width(visible, font, spec["tracking"]), top, bottom]
            typed_boxes.append({"word_index": word["index"], "text": visible,
                                "box": [x, top, cursor[0], bottom]})
        elif cursor is None:
            cursor = [x, top, bottom]
    # Whitespace advances the actual cursor; no prefix reflow or font fallback.
    if prefix and prefix[-1].isspace():
        next_word = next((word for match, word in zip(re.finditer(r"\S+", plan["text"]), words)
                          if match.start() >= len(prefix)), None)
        if next_word:
            cursor = [next_word["box"][0], next_word["box"][1], next_word["box"][3]]
    cursor_visible = tick < plan["selection_ticks"][0]
    if count == len(plan["letters"]) and cursor_visible:
        period = max(2, round(fps*.8/float(spec["_profile_motion"]["speed"])))
        cursor_visible = (tick-plan["ticks"][-1]) % period < (period+1)//2
    final_boxes = [words[index]["box"] for index in plan["indices"]]
    target = [min(b[0] for b in final_boxes), min(b[1] for b in final_boxes),
              max(b[2] for b in final_boxes), max(b[3] for b in final_boxes)]
    # Prefer the selected fragment's center, but retain all other document
    # copy whenever it fits. An intentional contextual crop needs explicit
    # authoring; selected glyphs/handles may never be cut off.
    center = ((target[0]+target[2])/2, (target[1]+target[3])/2)
    p = float(spec["padding"])
    r = max(3., float(spec["line_width"])*2)+float(spec["line_width"])*.8
    if (target[2]-target[0]+2*r+4)*plan["scale"] > canvas.width-2*p or (target[3]-target[1]+4*r+4)*plan["scale"] > canvas.height-2*p:
        raise ValueError("The complete selected span and handles do not fit the 2.2–2.6x viewport; recompose the copy/font/plane")
    u = _unit(frame, plan["punch_start"], plan["punch_end"], spec)
    scale = 1+(plan["scale"]-1)*u
    destination = [canvas.width/2, canvas.height/2]
    bounds = list(full.getchannel("A").getbbox())
    selected_bounds = [target[0]-r-2,target[1]-2*r-2,target[2]+r+2,target[3]+2*r+2]
    bounds = [min(bounds[i],selected_bounds[i]) if i<2 else max(bounds[i],selected_bounds[i]) for i in range(4)]
    for axis,dim in enumerate(canvas.size):
        minimum = p-(bounds[axis]-center[axis])*plan["scale"]
        maximum = dim-p-(bounds[axis+2]-center[axis])*plan["scale"]
        if maximum<minimum:
            if not plan["allow_context_crop"]:
                raise ValueError("The document context would be clipped at the selection punch; recompose or explicitly allow_context_crop")
        else:
            destination[axis]=max(minimum,min(maximum,destination[axis]))
    dx, dy = (destination[0]-center[0])*u, (destination[1]-center[1])*u
    def projected(box):
        return [center[i % 2]+(v-center[i % 2])*scale+(dx,dy)[i % 2] for i,v in enumerate(box)]
    # Re-rasterize the exact face at the zoomed native size; enlarging a
    # low-resolution bitmap would soften the close-up's letters and handles.
    layer=Image.new("RGBA",canvas.size)
    draw=ImageDraw.Draw(layer)
    chosen_font,_=load_font(dict(spec,font_size=max(1,round(spec["font_size"]*scale))),root)
    lw=max(1,round(spec["line_width"]*scale))
    for box in groups:
        draw.rectangle(projected(box),fill=(*rgba(spec["accent"])[:3],87))
    for region in typed_boxes:
        x,top=region["box"][:2]
        draw_text(draw,projected([x,top+ascent]),region["text"],chosen_font,rgba(spec["color"]),spec["tracking"]*scale)
    if cursor_visible and cursor is not None:
        draw.line(projected([cursor[0]+1,cursor[1],cursor[0]+1,cursor[2]]),fill=rgba(spec["color"]),width=lw)
    for handle in handles:
        draw.line(projected(handle["bar"]),fill=rgba(spec["accent"]),width=lw)
        x,y=projected(handle["center"]);radius=handle["radius"]*scale
        draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=rgba(spec["accent"]),
                     outline=rgba(spec["color"]) if spec.get("_accent_needs_outline") else None,width=lw)
    canvas.alpha_composite(layer)
    _record_text(canvas, full)
    active={row["word_index"]:row for row in typed_boxes}
    for word in canvas.info["text_regions"][-1]["words"]:
        word["visible"]=word["index"] in active
        word["display_text"]=active.get(word["index"],{}).get("text","")
        word["box"]=projected(word["box"])
    canvas.info.update(display_text=prefix, typed_cluster_count=count, typed_regions=typed_boxes,
                       cursor=cursor, cursor_visible=cursor_visible,
                       selection_word_indices=selected, selection_boxes=[projected(b) for b in groups],
                       selection_handles=[{"center": projected(h["center"]), "radius": h["radius"]*scale,
                                           "bar": projected(h["bar"])} for h in handles],
                       punch_scale=scale, closeup_target=projected(target),
                       allow_context_crop=plan["allow_context_crop"],
                       crop_scope="Only non-selected context can leave the viewport when specifically authored")


def _callout(canvas, spec, plan, frame, tick, fps, seed, root):
    from .components import partial_route, route_paths
    w, h = canvas.size
    pad = max(float(spec["padding"]), float(spec["stroke_width"])*5)
    if pad*2 >= min(w, h):
        raise ValueError("Callout plane has no room for its stroke and arrowhead")
    if plan["shape"] == "ellipse":
        x,y,bw,bh = plan["ellipse"]
        x,y,bw,bh = pad+x*(w-2*pad), pad+y*(h-2*pad), bw*(w-2*pad), bh*(h-2*pad)
        paths = [[(x+bw/2+bw/2*math.cos(-math.pi/2+step*math.tau/192),
                   y+bh/2+bh/2*math.sin(-math.pi/2+step*math.tau/192)) for step in range(193)]]
        source = "authored_ellipse"
    else:
        paths, source = route_paths({k: spec[k] for k in ("path", "points", "view_box", "flip_y") if k in spec},
                                   (pad,pad,w-2*pad,h-2*pad))
    u = _unit(frame, plan["draw_start"], plan["draw_end"], spec)
    visible = partial_route(paths, u)
    _stroke(canvas, visible, rgba(spec["accent"]), float(spec["stroke_width"]),
            casing=rgba(spec["color"]) if spec.get("_accent_needs_outline") else None,
            arrow=plan["arrowhead"])
    canvas.info.update(path_source=source, full_path_length=sum(math.dist(a,b) for path in paths for a,b in zip(path,path[1:])),
                       stroke_progress=u, visible_paths=visible, arrowhead=plan["arrowhead"],
                       draw_interval=[plan["draw_start"],plan["draw_end"]])


def _odometer(canvas, spec, plan, frame, tick, fps, seed, root):
    w,h = canvas.size
    font,_ = load_font(spec,root); line_h=sum(font.getmetrics())
    row_h = finite(spec.get("row_height",max(line_h*1.3,h/2.8)),"odometer row_height",positive=True)
    if row_h < line_h+4 or line_h > h*.56-4 or row_h > h*2:
        raise ValueError("The entire active odometer glyph row must fit inside the solid 22–78% mask")
    index = sum(at <= tick for at in plan["ticks"])-1
    layer = Image.new("RGBA",canvas.size)
    rendered=[]
    if index >= 0:
        # The entire list is conceptually shifted by one integer row at each
        # update. Render only the rows intersecting the actual viewport.
        for row,value in enumerate(plan["values"]):
            center=h/2+(row-index)*row_h
            if center+line_h/2 < 0 or center-line_h/2 > h:
                continue
            cell_h=max(line_h+8,math.ceil(row_h))
            image=_layout(spec,value,root,size=(w,cell_h),padding=[3,float(spec["padding"])],align="center")
            y=round(center-cell_h/2)
            layer.alpha_composite(image,(0,y))
            rendered.append({"row":row,"value":value,"center_y":center})
            _record_text(canvas,image,offset=(0,y),visible=True)
    y=np.arange(h,dtype=np.float32)/max(1,h-1)
    gradient=np.minimum(np.clip(y/.22,0,1),np.clip((1-y)/.22,0,1))
    mask=Image.fromarray(np.uint8(np.rint(gradient[:,None]*np.ones((1,w))*255)),"L")
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"),mask))
    canvas.alpha_composite(layer)
    canvas.info.update(display_text=plan["values"][index] if index>=0 else "", selected_row=index,
                       row_height=row_h, rendered_rows=rendered, list_offset_rows=max(0,index),
                       mask_stops=[[0,0],[.22,1],[.78,1],[1,0]],
                       discrete_data_frame=tick, interpolation="none; integer row jumps at authored retained ticks")


def _tag(spec, tag, seed, root):
    w,h=tag["size"]
    image=material_plane((w,h),spec,seed)
    # An actual punched paper/engraved label, not a rounded software pill.
    mask=Image.new("L",(w,h)); d=ImageDraw.Draw(mask)
    notch=max(2,round(min(w,h)*.16))
    d.polygon([(notch,0),(w-1,0),(w-1,h-1),(notch,h-1),(0,h//2)],fill=255)
    hole=max(1,round(spec["line_width"]*1.5))
    d.ellipse((notch-hole,h/2-hole,notch+hole,h/2+hole),fill=0)
    image.putalpha(mask)
    draw=ImageDraw.Draw(image)
    paper_ink=spec["_graphics_palette"]["paper_ink"]
    draw.line([(notch,0),(w-1,0),(w-1,h-1),(notch,h-1),(0,h//2),(notch,0)],
              fill=rgba(paper_ink),width=max(1,round(spec["line_width"])))
    text=_layout(spec,tag["text"],root,size=(w-notch-6,h),padding=4,color=paper_ink)
    image.alpha_composite(text,(notch+3,0))
    image.info["text_source"]=text.info
    return image


def _radar(canvas,spec,plan,frame,tick,fps,seed,root):
    w,h=canvas.size;cx,cy=plan["center"][0]*w,plan["center"][1]*h
    maximum=plan["radius"]*min(w,h)
    if min(cx,cy,w-cx,h-cy)<maximum*1.06+spec["line_width"]:
        raise ValueError("Radar pulses would clip the plane; recompose its center/radius")
    draw=ImageDraw.Draw(canvas);radii=[]
    if tick>=plan["start"]:
        period=max(.25,float(spec["_profile_motion"]["transition_seconds"]))/float(spec["_profile_motion"]["speed"])
        phase=(frame-plan["start"])/(fps*period)
        for number in range(1,plan["rings"]+1):
            radius=maximum*number/plan["rings"]*(1+.055*math.sin(math.tau*(phase-number/plan["rings"])))
            radii.append(radius)
            if spec.get("_accent_needs_outline"):
                draw.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),outline=rgba(spec["color"]),width=max(1,round(spec["line_width"]*2.5)))
            draw.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),outline=rgba(spec["accent"]),width=max(1,round(spec["line_width"])))
    tags=[]
    for number,tag in enumerate(plan["tags"]):
        if tick<tag["start_frame"]:
            continue
        image=_tag(spec,tag,seed+number,root)
        u=_unit(frame,tag["start_frame"],tag["settle_frame"],spec,spatial=True)
        x=tag["position"][0]*w-image.width/2+(1-u)*image.width*.25
        y=tag["position"][1]*h-image.height/2+(1-u)*image.height*.4
        if min(x,y)<0 or x+image.width>w or y+image.height>h:
            raise ValueError("A physical radar tag arrival clips its plane; provide more space")
        canvas.alpha_composite(image,(round(x),round(y)))
        text=Image.new("RGBA",(1,1));text.info.update(image.info["text_source"])
        _record_text(canvas,text,offset=(round(x)+max(2,round(min(image.size)*.16))+3,round(y)))
        tags.append({"id":tag["id"],"text":tag["text"],"box":[x,y,image.width,image.height],"arrival_progress":u,
                     "construction":"notched material label with punched hole and ink outline"})
    canvas.info.update(radar_center=[cx,cy],radar_radii=radii,tags=tags)


def _pop(canvas,spec,plan,frame,tick,fps,seed,root):
    w,h=canvas.size
    if tick<plan["start"]:
        canvas.info.update(display_text="",pop_scale=0,contact_frame=plan["contact"])
        return
    layer=Image.new("RGBA",canvas.size);d=ImageDraw.Draw(layer)
    lw=max(1,round(spec["line_width"])); ink=rgba(spec["accent"] if plan["variant"]=="stamp" else spec["_graphics_palette"]["paper_ink"])
    u=_unit(frame,plan["start"],plan["contact"],spec,spatial=True)
    scale=(1.5-.5*u) if plan["variant"]=="stamp" else (.2+.8*u)
    scale=max(.05,scale)
    if plan["variant"]=="stamp":
        # The inset reserves the full 1.5x approach instead of cropping it.
        box=[w*.19,h*.24,w*.81,h*.76]
        d.rectangle(box,outline=ink,width=max(1,lw*2))
        d.rectangle([box[0]+lw*3,box[1]+lw*3,box[2]-lw*3,box[3]-lw*3],outline=ink,width=lw)
        inset=lw*5
    else:
        box=[w*.12,h*.1,w*.88,h*.7]
        body=material_plane((round(box[2]-box[0]),round(box[3]-box[1])),spec,seed)
        bodymask=Image.new("L",body.size)
        ImageDraw.Draw(bodymask).rounded_rectangle((0,0,body.width-1,body.height-1),radius=min(float(spec["corner_radius"]),min(body.size)/5),fill=255)
        body.putalpha(bodymask);layer.alpha_composite(body,(round(box[0]),round(box[1])))
        tail=(plan["tail"][0]*w,plan["tail"][1]*h)
        d=ImageDraw.Draw(layer)
        d.polygon([(w*.28,box[3]-1),tail,(w*.42,box[3]-1)],fill=rgba(spec["paper_color"]))
        d.line([(w*.28,box[3]-1),tail,(w*.42,box[3]-1)],fill=ink,width=lw)
        d.rounded_rectangle(box,radius=min(float(spec["corner_radius"]),min(w,h)/8),outline=ink,width=lw)
        inset=lw*3
    bw,bh=round(box[2]-box[0]-inset*2),round(box[3]-box[1]-inset*2)
    if min(bw,bh)<=0:
        raise ValueError("The pop plane is too small for its profile line weight")
    text_ink=rgba(spec["accent_text"]) if plan["variant"]=="stamp" else ink
    text=_layout(spec,plan["text"],root,size=(bw,bh),padding=3,color=text_ink)
    background=spec["_graphics_palette"][spec["ground_role"]] if plan["variant"]=="stamp" else spec["paper_color"]
    text_role_color=spec["accent_text"] if plan["variant"]=="stamp" else spec["_graphics_palette"]["paper_ink"]
    label_contrast=_contrast(text_role_color,background)
    if label_contrast<4.5:
        raise ValueError("A stamp/speech label requires 4.5:1 against its declared brand carrier")
    if plan["variant"]=="stamp" and spec["texture_strength"]>0:
        rng=np.random.default_rng(int(seed))
        a=np.asarray(layer.getchannel("A"),dtype=np.float32)
        coverage=1-rng.random(a.shape)*min(.3,float(spec["texture_strength"])*2)
        layer.putalpha(Image.fromarray(np.uint8(np.rint(a*coverage)),"L"))
    casing=plan["variant"]=="stamp" and _contrast(spec["accent"],background)<4.5
    if casing:
        outline=Image.new("RGBA",layer.size,rgba(spec["color"]))
        outline.putalpha(layer.getchannel("A").point(lambda a:255 if a else 0).filter(ImageFilter.MaxFilter(2*lw+1)))
        outline.alpha_composite(layer);layer=outline
    # Texture may distress the perimeter, but never erode the semantic ink.
    layer.alpha_composite(text,(round(box[0]+inset),round(box[1]+inset)))
    _fit_scaled_ink(layer,scale,(w/2,h/2),"Speech/stamp pop",margin=0)
    canvas.alpha_composite(_scaled(layer,scale))
    _record_text(canvas,text,offset=(round(box[0]+inset),round(box[1]+inset)))
    canvas.info.update(display_text=plan["text"],variant=plan["variant"],pop_scale=scale,
                       contact_frame=plan["contact"],body_box=box,text_ink=list(text_ink),
                       label_carrier=background,label_contrast_ratio=label_contrast,stamp_casing=casing,
                       contrast_scope="Exact profile ink versus declared carrier before finishing; verify actual composition in native gates")


def _field(size,seed,coarse):
    w,h=size; rng=np.random.default_rng(int(seed))
    result=np.zeros((h,w),np.float32)
    weights=(.6,.28,.12)
    for number,weight in enumerate(weights):
        cells=coarse*(number+1)
        data=rng.integers(0,256,(max(2,h//cells),max(2,w//cells)),dtype=np.uint8)
        field=np.asarray(Image.fromarray(data,"L").resize((w,h),Image.Resampling.BICUBIC),np.float32)/127.5-1
        result+=field*weight
    return result


def _remap_alpha(alpha,dx,dy):
    h,w=alpha.shape;result=np.empty((h,w),np.uint8)
    # Chunk the bilinear gather so 4K masters don't allocate a dozen full
    # resolution floating-point coordinate fields for each shutter sample.
    x=np.arange(w,dtype=np.float32)[None,:]
    rows=max(1,262144//w)
    for first in range(0,h,rows):
        last=min(first+rows,h);y=np.arange(first,last,dtype=np.float32)[:,None]
        sx=x+dx[first:last];sy=y+dy[first:last]
        x0=np.floor(sx).astype(np.int32);y0=np.floor(sy).astype(np.int32)
        fx=sx-x0;fy=sy-y0;out=np.zeros((last-first,w),np.float32)
        for ox,oy,weight in ((0,0,(1-fx)*(1-fy)),(1,0,fx*(1-fy)),(0,1,(1-fx)*fy),(1,1,fx*fy)):
            xx=x0+ox;yy=y0+oy;valid=(xx>=0)&(xx<w)&(yy>=0)&(yy<h)
            out[valid]+=alpha[yy[valid],xx[valid]]*weight[valid]
        result[first:last]=np.uint8(np.rint(np.clip(out,0,255)))
    return result


def _bleed(canvas,spec,plan,frame,tick,fps,seed,root):
    source=_layout(spec,plan["text"],root)
    u=_unit(frame,plan["start"],plan["reveal_end"],spec)
    master_scale=min(spec["_profile_canvas_size"])/720
    amplitude=45*master_scale*(1-u)
    blur=6*master_scale*(1-u)
    if u>=1:
        actual=source.copy()
    elif u<=0:
        actual=Image.new("RGBA",canvas.size)
    else:
        coarse=max(3,round((28 if spec["grain_character"]=="coarse" else 48)*master_scale))
        dx=_field(canvas.size,seed,coarse)*amplitude
        dy=_field(canvas.size,seed+101,coarse)*amplitude
        alpha=_remap_alpha(np.asarray(source.getchannel("A"),np.float32),dx,dy)
        mask=Image.fromarray(alpha,"L").filter(ImageFilter.GaussianBlur(blur))
        mask=mask.point(lambda value:round(value*u))
        actual=Image.new("RGBA",canvas.size,rgba(spec["color"]));actual.putalpha(mask)
    canvas.alpha_composite(actual)
    _record_text(canvas,source,visible=u>0)
    canvas.info.update(display_text=plan["text"] if u>0 else "",absorption_progress=u,
                       displacement_px=amplitude,blur_px=blur,
                       noise="Three deterministic spatial octaves; actual bilinear glyph-alpha displacement",
                       final_glyph_alpha_sha256=hashlib.sha256(source.getchannel("A").tobytes()).hexdigest(),
                       actual_glyph_alpha_sha256=hashlib.sha256(actual.getchannel("A").tobytes()).hexdigest())


def _metaphor(canvas,spec,plan,frame,tick,fps,seed,root):
    from .components import partial_route
    w,h=canvas.size;palette=spec["_graphics_palette"]
    poses={};visible={}
    for node in plan["nodes"]:
        geometry={"x":node["position"][0],"y":node["position"][1],"rotation":0,
                  "keyframes":node["keyframes"],"_profile_motion":spec["_profile_motion"]}
        pose=profile_keyframes(geometry,frame,{"x":0,"y":0,"rotation":0})
        poses[node["id"]]=pose;visible[node["id"]]=tick>=node["appear_frame"]
    node_records=[]; rasters={}
    for number,node in enumerate(plan["nodes"]):
        if not visible[node["id"]]:continue
        pose=poses[node["id"]];nw=max(1,round(node["size"][0]*w));nh=max(1,round(node["size"][1]*h))
        image=Image.new("RGBA",(nw,nh));draw=ImageDraw.Draw(image)
        role=node["color_role"]
        if node.get("role_change") and tick>=node["role_change"]["frame"]:role=node["role_change"]["color_role"]
        fill=rgba(palette[role]);outline=rgba(spec["color"]);lw=max(1,round(spec["line_width"]))
        if min(nw,nh) <= 2*lw+2:
            raise ValueError("A metaphor node is too small for the actual profile line width")
        if node["shape"]=="circle":draw.ellipse((lw,lw,nw-1-lw,nh-1-lw),fill=fill,outline=outline,width=lw)
        elif node["shape"]=="rectangle":draw.rectangle((lw,lw,nw-1-lw,nh-1-lw),fill=fill,outline=outline,width=lw)
        elif node["shape"]=="diamond":draw.polygon([(nw/2,lw),(nw-1-lw,nh/2),(nw/2,nh-1-lw),(lw,nh/2)],fill=fill,outline=outline,width=lw)
        else:draw.polygon([(lw,nh*.3),(nw*.6,nh*.3),(nw*.6,lw),(nw-1-lw,nh/2),(nw*.6,nh-1-lw),(nw*.6,nh*.7),(lw,nh*.7)],fill=fill,outline=outline,width=lw)
        if node["label"]:
            text_color=max((palette["ink"],palette["paper_ink"]),key=lambda c:_contrast(c,palette[role]))
            if _contrast(text_color,palette[role])<4.5:
                raise ValueError("A metaphor node's label needs a profile palette role with 4.5:1 contrast")
            # Use the actual silhouette below to reject label spill.
            tw,th=max(1,round(nw*.62)),max(1,round(nh*.45))
            text=_layout(spec,node["label"],root,size=(tw,th),padding=2,color=text_color)
            placed=Image.new("RGBA",image.size);placed.alpha_composite(text,((nw-tw)//2,(nh-th)//2))
            if ImageChops.subtract(placed.getchannel("A"),image.getchannel("A")).getbbox():
                raise ValueError("A metaphor label crosses the node silhouette; recompose it")
            image.alpha_composite(placed)
        image=image.rotate(-pose["rotation"],Image.Resampling.BICUBIC,expand=True)
        x,y=round(pose["x"]*w-image.width/2),round(pose["y"]*h-image.height/2)
        if x<0 or y<0 or x+image.width>w or y+image.height>h:
            raise ValueError("A metaphor node leaves its actual plane; recompose its authored geometry")
        rasters[node["id"]]=(image,x,y)
        node_records.append({"id":node["id"],"label":node["label"],"meaning":node["meaning"],
                             "pose":pose,"box":[x,y,image.width,image.height],"color_role":role})
    link_records=[]
    for link in plan["links"]:
        if not visible[link["from"]] or not visible[link["to"]]:
            continue
        a,b=poses[link["from"]],poses[link["to"]]
        start=(a["x"]*w,a["y"]*h);end=(b["x"]*w,b["y"]*h)
        if link["control"]:
            cx,cy=link["control"][0]*w,link["control"][1]*h
        else:
            cx,cy=(start[0]+end[0])*.5,(start[1]+end[1])*.5
        steps=max(64,math.ceil(math.dist(start,(cx,cy))+math.dist((cx,cy),end)))
        path=[((1-t)**2*start[0]+2*(1-t)*t*cx+t*t*end[0],
               (1-t)**2*start[1]+2*(1-t)*t*cy+t*t*end[1]) for t in (n/steps for n in range(steps+1))]
        # Trim the relationship at the actual rotated raster silhouettes.
        # Drawing center-to-center would bury the arrowhead under its target.
        def outside(point,identity):
            bitmap,left,top=rasters[identity]
            x,y=round(point[0]-left),round(point[1]-top)
            return not (0<=x<bitmap.width and 0<=y<bitmap.height) or bitmap.getpixel((x,y))[3]<128
        first=next((i for i,p in enumerate(path) if outside(p,link["from"])),len(path))
        last=next((i for i in range(len(path)-1,-1,-1) if outside(path[i],link["to"])),0)
        if first>=last:
            raise ValueError("A relationship has no visible span outside its two node silhouettes")
        path=path[first:last+1:4]+([path[last]] if (last-first)%4 else [])
        u=_unit(frame,link["start_frame"],link["end_frame"],spec)
        drawn=partial_route([path],u)
        _stroke(canvas,drawn,rgba(palette[link["color_role"]]),float(spec["stroke_width"]),
                casing=rgba(spec["color"]) if _contrast(palette[link["color_role"]],palette[spec["ground_role"]])<3 else None,
                arrow=link["arrowhead"])
        link_records.append({"id":link["id"],"from":link["from"],"to":link["to"],"meaning":link["meaning"],
                             "progress":u,"visible_paths":drawn,"connection_bounds":[path[0],path[-1]],
                             "arrowhead":link["arrowhead"]})
    for image,x,y in rasters.values():
        canvas.alpha_composite(image,(x,y))
    canvas.info.update(meaning=plan["meaning"],nodes=node_records,relationships=link_records)


_RENDERERS={"flash_word":_flash,"typewriter_selection":_typewriter,
            "hand_drawn_callout":_callout,"vertical_odometer":_odometer,
            "radar_tags":_radar,"speech_stamp_pop":_pop,
            "ink_bleed":_bleed,"graphic_metaphor":_metaphor}


def render_graphic(spec, *, frame, fps, seed, asset_root, data_frame=None):
    """Draw an actual RGBA plane using bound brand settings and exact clocks."""
    frame=finite(frame,"frame");fps=finite(fps,"fps",positive=True)
    if data_frame is not None:
        _integer(data_frame,"data_frame")
    tick=math.floor(frame+.5) if data_frame is None else data_frame
    plan=_plan(spec,fps)
    # Native rendering still checks the exact profile font even for a drawing
    # with no caption. This prevents a hidden system-font fallback path.
    load_font(spec,asset_root)
    if type(seed) is not int:
        raise ValueError("Graphic seed must be an integer")
    seed%=2**64
    paper=spec.get("paper",False)
    if type(paper) is not bool:
        raise ValueError("paper must be boolean")
    canvas=material_plane((plan["width"],plan["height"]),spec,seed) if paper else Image.new("RGBA",(plan["width"],plan["height"]))
    _RENDERERS[plan["kind"]](canvas,spec,plan,frame,tick,fps,seed,asset_root)
    if paper:
        apply_card_edge(canvas,spec,seed)
    canvas.info.update(component=plan["kind"],geometry_frame=frame,information_frame=tick,
                       information_clock="explicit retained update tick" if data_frame is not None else "nearest integer master frame",
                       typography_role_evidence=deepcopy(spec["typography_role_evidence"]),
                       profile_sha256=spec["_graphics_profile_sha256"],
                       profile_motion=deepcopy(spec["_profile_motion"]),profile_sound=deepcopy(spec["_profile_sound"]),
                       profile_skin={key:spec[key] for key in ("paper_color","color","accent","font","paper_kind","surface","edge","grain_character","line_width","ground_role")},
                       authored_events=component_events(spec,fps),sound_scope=_EVENT_SCOPE)
    return canvas
