"""Thirteen authored collage executions, evaluated in native global frames.

Recipes adapted from 99phx/documentary-collage-motion, commit
c2c32f4f26680fad736008cfea066403c24473c7, references/03-transitions-catalog.md,
references/05-typography-and-modules.md and references/09-v2-physical-craft-and-seams.md. Copyright (c) 2026 Paul
Dantas, MIT; notice retained in third_party/documentary-collage-motion/LICENSE.
The NumPy/Pillow implementation and its geometry checks are original.

Every input image is an ordinary, inventoried scene layer. Discrete paper,
background and print states deliberately hold through a temporal exposure;
continuous object geometry still uses the renderer's real fractional times.
"""
from __future__ import annotations

from copy import copy, deepcopy
from collections import OrderedDict
from fractions import Fraction
import hashlib
import json
import math

import numpy as np
from PIL import Image, ImageDraw

from .collage_transitions import (
    _check_coverage, _cover_scale, _layer, _record, blur_plate, composite,
    enclosed_hole, field, layer_world, number, pair, plate_points, progress,
    seam_state, seam_world, transform_plate, world,
)


_PARAMETERS = {
    "rack_focus_punch_in": {"outgoing_layer", "incoming_layer", "blur_px"},
    "match_zoom_out": {"outgoing_layer", "incoming_layer", "frame_layer", "blur_px"},
    "exponential_zoom_dive": {"anchor_layer", "zoom", "blur_px"},
    "crumple_toss": {"container_back_layer", "occluder_layer", "opening_box", "landing_box",
                      "arc_height_px", "crumple_seconds", "toss_seconds"},
    "torn_paper_expand": {"roughness_px", "blur_px"},
    "burnt_edge_reveal": {"edge_width_px", "soot_strength"},
    "brush_reveal": {"bristle_width_px", "roughness_px"},
    "page_flip": {"hinge", "perspective_px", "shadow_strength"},
    "match_position_dissolve": {"outgoing_layer", "incoming_layer", "outgoing_point", "incoming_point"},
    "anchor_locked_montage": {"hero_layer", "outgoing_hero_layer", "background_layers", "cadence", "jolt_scale"},
    "match_object_transfer": set(),
    "halftone_print_in": {"cell_px", "blur_px"},
    "hard_beat_cut": {"word_layer"},
}


def _size(layer):
    value = layer.get("size")
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("A collage registration input needs its actual authored size")
    return tuple(number(v, "Layer size", minimum=1) for v in value)


def _points(shot, layer, frame, width, height, points=None):
    from .renderer import project, projected_points
    w, h = _size(layer)
    points = [[0, 0], [w, 0], [w, h], [0, h]] if points is None else points
    return projected_points(points, project(layer, shot.get("camera", {}), frame, width, height), (w, h))


def _bounds(points):
    return np.r_[np.min(points, axis=0), np.max(points, axis=0)]


def _same_image(left, right):
    if any(layer.get("kind") != "image" or not isinstance(layer.get("path"), str) for layer in (left, right)):
        raise ValueError("A same-image execution needs two real image layers")
    if left["path"] != right["path"] or left.get("fit", "contain") != right.get("fit", "contain"):
        raise ValueError("Matched images must use the identical inventoried image path and fit")
    # Geometry may change; hidden raster substitutions or different crops may not.
    keys = ("mask", "effects", "shadow", "surface_texture", "_profile_edge")
    if any(left.get(key) != right.get(key) for key in keys):
        raise ValueError("Matched image paint, masks and material treatment must agree")
    for layer in (left, right):
        motion = layer.get("_physical_motion", layer.get("physical_motion", {}))
        if motion.get("preset") in {"stopmotion_bg_swap", "mask_reveal", "hand_follow_path"}:
            raise ValueError("A matched image must keep one stable source raster; bake any reveal, handwriting or sheet swap first")
    a, b = _size(left), _size(right)
    if not math.isclose(a[0]/a[1], b[0]/b[1], rel_tol=1e-9):
        raise ValueError("Matched images must preserve their source aspect ratio")


def _n(params, key, default, minimum=None, maximum=None):
    params[key] = number(params.get(key, default), key, minimum=minimum, maximum=maximum)


def _integer_time(frame):
    return math.floor(float(frame)+.5)


def _source_rows(before, after, pairs):
    return [{"shot_id": shot["id"], "layer_id": name}
            for shot, name in pairs]


def _require_flat(shot, layer, frame, width, height):
    from .renderer import project
    pose = project(layer, shot.get("camera", {}), frame, width, height)
    if any(abs(pose.get(key, 0)) > 1e-8 for key in ("rotation", "rotation_x", "rotation_y")):
        raise ValueError("Picture/frame zoom registration requires flat, unrotated authored planes")
    return pose


def prepare_secondary(name, params, *, item, before, after, fps, width, height, profile):
    """Resolve required layer geometry without loading or guessing an asset."""
    if name not in _PARAMETERS:
        raise ValueError("Unknown secondary collage execution")
    if set(params)-_PARAMETERS[name]:
        raise ValueError(f"Unsupported {name} parameters: {sorted(set(params)-_PARAMETERS[name])}")
    p = deepcopy(params)
    start, cut, end = (item[key] for key in ("start_frame", "cut_frame", "end_frame"))
    sources = []
    if name in {"rack_focus_punch_in", "match_zoom_out", "match_position_dissolve"}:
        left = _layer(before, p.get("outgoing_layer"), "Outgoing match input")
        right = _layer(after, p.get("incoming_layer"), "Incoming match input")
        sources += [(before, left["id"]), (after, right["id"])]
        if name != "match_position_dissolve":
            _same_image(left, right)
            a, b = (_points(shot, layer, cut, width, height) for shot, layer in ((before, left), (after, right)))
            ratio = float(np.linalg.norm(b[1]-b[0])/np.linalg.norm(a[1]-a[0]))
            p["projected_scale_ratio"] = ratio
            p["matched_source_path"] = left["path"]
            _n(p, "blur_px", 14*width/720, 0)
            if name == "rack_focus_punch_in":
                if not 1.8 <= ratio <= 2.6:
                    raise ValueError("Rack focus requires a real authored 1.8–2.6x incoming close-up")
                if end-cut < .30*fps:
                    raise ValueError("Rack focus needs .30 seconds to settle its incoming focus")
                p["focus_frames"] = .30*fps
            else:
                if not 0 < ratio < .85:
                    raise ValueError("A match zoom-out needs a genuinely smaller incoming picture")
                for shot, layer in ((before, left), (after, right)):
                    _require_flat(shot, layer, cut, width, height)
                frame_layer = _layer(after, p.get("frame_layer"), "Incoming physical frame")
                if frame_layer["id"] == right["id"]:
                    raise ValueError("The frame must be a separate physical layer")
                _require_flat(after, frame_layer, cut, width, height)
                picture_box = _bounds(b)
                frame_box = _bounds(_points(after, frame_layer, cut, width, height))
                if not (np.all(frame_box[:2] < picture_box[:2]) and np.all(frame_box[2:] > picture_box[2:])):
                    raise ValueError("The real incoming frame must surround the complete smaller picture")
                p["frame_bounds_at_cut"] = frame_box.tolist()
                p["picture_bounds_at_cut"] = picture_box.tolist()
                sources.append((after, frame_layer["id"]))
        else:
            p["outgoing_point"] = pair(p.get("outgoing_point"), "Outgoing portrait landmark", normalized=True)
            p["incoming_point"] = pair(p.get("incoming_point"), "Incoming portrait landmark", normalized=True)
            positions = []
            for shot, layer, key in ((before, left, "outgoing_point"), (after, right, "incoming_point")):
                point = np.asarray(p[key])*_size(layer)
                positions.append(_points(shot, layer, cut, width, height, [point])[0])
            error = float(np.linalg.norm(positions[0]-positions[1]))
            if error > 2+1e-9:
                raise ValueError("Match-position landmarks differ by more than two native pixels")
            p["landmarks_at_cut"] = [point.tolist() for point in positions]
            p["landmark_error_px"] = error
    elif name == "exponential_zoom_dive":
        anchor = _layer(before, p.get("anchor_layer"), "Outgoing zoom anchor")
        p["anchor_at_cut"] = _points(before, anchor, cut, width, height).mean(axis=0).tolist()
        _n(p, "zoom", 2.4, 1.8, 3.2)
        _n(p, "blur_px", 14*width/720, 0)
        sources.append((before, anchor["id"]))
    elif name == "crumple_toss":
        back = _layer(after, p.get("container_back_layer"), "Incoming container back")
        occluder = _layer(after, p.get("occluder_layer"), "Incoming bin lip/occluder")
        if occluder.get("role") != "foreground":
            raise ValueError("The toss must land behind a real incoming foreground occluder")
        ordered = sorted(after["layers"], key=lambda row: -float(row.get("z", 0)))
        if back["id"] == occluder["id"] or ordered.index(back) >= ordered.index(occluder):
            raise ValueError("The container needs distinct back and front layers in physical depth order")
        box = p.get("landing_box")
        if not isinstance(box, (list, tuple)) or len(box) != 4:
            raise ValueError("A toss needs its native [x,y,width,height] landing box")
        box = [number(v, "Landing box", minimum=0) for v in box]
        if min(box[2:]) <= 0 or box[0]+box[2] > width or box[1]+box[3] > height:
            raise ValueError("The landing box must have positive size inside the viewport")
        actual = _bounds(_points(after, occluder, end, width, height))
        if np.any(actual[:2] > box[:2]) or np.any(actual[2:] < np.asarray(box[:2])+box[2:]):
            raise ValueError("The actual foreground occluder does not contain the landing box")
        p["landing_box"] = box
        opening = p.get("opening_box")
        if not isinstance(opening, (list, tuple)) or len(opening) != 4:
            raise ValueError("The physical container needs its native opening_box [x,y,width,height]")
        opening = [number(v, "Container opening", minimum=0) for v in opening]
        if min(opening[2:]) <= 0 or opening[0]+opening[2] > width or opening[1]+opening[3] > height:
            raise ValueError("The container opening must lie inside the viewport")
        back_box = _bounds(_points(after, back, cut, width, height))
        if (np.any(back_box[:2] > opening[:2])
                or np.any(back_box[2:] < np.asarray(opening[:2])+opening[2:])
                or opening[1]+opening[3] > box[1]):
            raise ValueError("A real back plane must contain the opening above the final landing")
        p["opening_box"] = opening
        _n(p, "arc_height_px", height*.38, 1)
        _n(p, "crumple_seconds", .50, .30, .75)
        _n(p, "toss_seconds", .80, .50, 1.2)
        p["crumple_end_frame"] = start+p["crumple_seconds"]*fps
        p["toss_end_frame"] = p["crumple_end_frame"]+p["toss_seconds"]*fps
        if p["toss_end_frame"] > end:
            raise ValueError("Crumple/toss window must contain all five folds and the complete landing")
        p["fold_scales"] = [1., .85, .65, .45, .20]
        p["fold_frames"] = [start+p["crumple_seconds"]*fps*i/5 for i in range(5)]
        # A ball's last actual support must fit behind the authored lip.
        p["ball_scale"] = min(.13, min(box[2:])/math.hypot(width, height)*.88)
        target = np.asarray(box[:2])+np.asarray(box[2:])/2
        opening_centre = np.asarray(opening[:2])+np.asarray(opening[2:])/2
        a, b, c = 4*p["arc_height_px"], target[1]-height/2-4*p["arc_height_px"], height/2-opening_centre[1]
        discriminant = b*b-4*a*c
        entry = (-b+math.sqrt(discriminant))/(2*a) if discriminant >= 0 else math.inf
        entry_x = width/2+(target[0]-width/2)*entry
        if not 0 < entry < 1 or not opening[0] < entry_x < opening[0]+opening[2]:
            raise ValueError("The descending paper trajectory must actually enter the container opening")
        p["container_entry_frame"] = float(p["crumple_end_frame"]+entry*p["toss_seconds"]*fps)
        sources += [(after, back["id"]), (after, occluder["id"])]
    elif name == "torn_paper_expand":
        _n(p, "roughness_px", 12*width/720, 0)
        _n(p, "blur_px", 10*width/720, 0)
    elif name == "burnt_edge_reveal":
        _n(p, "edge_width_px", 18*width/720, .5)
        _n(p, "soot_strength", .65, .1, 1)
    elif name == "brush_reveal":
        _n(p, "bristle_width_px", max(.5, 2*width/720), .5)
        _n(p, "roughness_px", 22*width/720, 1)
    elif name == "page_flip":
        if p.get("hinge", "left") not in {"left", "right"}:
            raise ValueError("Page hinge must be left or right")
        p.setdefault("hinge", "left")
        _n(p, "perspective_px", max(1100*width/720, width*1.1), width*1.01)
        _n(p, "shadow_strength", .30, 0, .6)
    elif name == "anchor_locked_montage":
        hero = _layer(after, p.get("hero_layer"), "Incoming locked hero")
        outgoing = _layer(before, p.get("outgoing_hero_layer"), "Outgoing locked hero")
        _same_image(outgoing, hero)
        names = p.get("background_layers")
        if not isinstance(names, list) or len(set(names)) != len(names):
            raise ValueError("Montage backgrounds must be distinct actual layer IDs")
        mode = p.get("cadence")
        minimum = 4 if mode == "fixed_six_frames" else 6 if mode == "accelerating" else None
        if minimum is None or len(names) < minimum:
            raise ValueError("Montage needs at least four fixed-six-frame or six accelerating backgrounds")
        for layer_id in names:
            layer = _layer(after, layer_id, "Montage background")
            if layer.get("role") != "background" or layer_id == hero["id"]:
                raise ValueError("Each montage backdrop must be an actual incoming background plane")
        paint_order = sorted(after["layers"], key=lambda row: -float(row.get("z", 0)))
        ordinary_backgrounds = [layer["id"] for layer in paint_order if layer["id"] in names]
        if ordinary_backgrounds[-1] != names[-1]:
            raise ValueError("The last selected montage backdrop must be the ordinary incoming settled backdrop")
        hero_index = next(i for i, row in enumerate(paint_order) if row["id"] == hero["id"])
        if any(layer.get("opacity", 1) != 0 for layer in paint_order[hero_index+1:]):
            raise ValueError("The locked montage hero must be the frontmost visible incoming plane")
        outgoing_order = sorted(before["layers"], key=lambda row: -float(row.get("z", 0)))
        outgoing_index = next(i for i, row in enumerate(outgoing_order) if row["id"] == outgoing["id"])
        if any(layer.get("opacity", 1) != 0 for layer in outgoing_order[outgoing_index+1:]):
            raise ValueError("The locked montage hero must be the frontmost visible outgoing plane")
        if any(layer.get("role") == "background" and layer["id"] not in names and layer.get("opacity", 1) != 0
               for layer in paint_order):
            raise ValueError("Every visible incoming montage background must be in its explicit schedule")
        reference = _points(after, hero, cut, width, height)
        # These are exact authored-pose checks, not a claim of image semantics.
        for shot, layer in ((before, outgoing), (after, hero)):
            for time in (start, cut, end):
                if np.max(np.linalg.norm(_points(shot, layer, time, width, height)-reference, axis=1)) > .25:
                    raise ValueError("The montage hero must retain its registered pose at both handles and the cut")
        p["hero_corners_at_cut"] = reference.tolist()
        if mode == "fixed_six_frames":
            intervals = [6]*len(names)
        else:
            seconds = [Fraction(v) for v in (".38", ".32", ".28", ".24", ".22")]
            seconds += [seconds[-1]]*(len(names)-len(seconds))
            exact = Fraction(str(fps))
            cumulative, frames = Fraction(0), [0]
            for duration in seconds:
                cumulative += duration*exact
                frames.append(math.floor(cumulative+Fraction(1, 2)))
            intervals = [b-a for a, b in zip(frames, frames[1:])]
        p["tick_frames"] = [cut+sum(intervals[:i]) for i in range(len(names))]
        p["interval_frames"] = intervals
        p["cadence_end_frame"] = cut+sum(intervals)
        if p["cadence_end_frame"] > end:
            raise ValueError("Montage window is too short for every authored background interval")
        p["rounding"] = "Cumulative rational seconds rounded to nearest master frame, ties upward"
        _n(p, "jolt_scale", 1.16, 1, 1.35)
        sources += [(before, outgoing["id"]), (after, hero["id"]), *[(after, value) for value in names]]
    elif name == "match_object_transfer":
        transfers = item.get("anchor_transfers")
        if not isinstance(transfers, list) or not transfers:
            raise ValueError("Match-object needs real registered anchor_transfers")
        for transfer in transfers:
            if transfer.get("mode") != "same_object":
                raise ValueError("Match-object cannot substitute or morph a different object")
            left = _layer(before, transfer.get("outgoing_layer"), "Outgoing object")
            right = _layer(after, transfer.get("incoming_layer"), "Incoming object")
            _same_image(left, right)
            sources += [(before, left["id"]), (after, right["id"])]
        p["transfer_count"] = len(transfers)
    elif name == "halftone_print_in":
        _n(p, "cell_px", max(2, 8*width/720), 2)
        _n(p, "blur_px", .6*width/720, 0, 2*width/720)
        if end < cut+3:
            raise ValueError("Halftone print-in needs its complete three-frame printed onset")
        p["print_frames"] = [cut, cut+1, cut+2]
        p["print_phases"] = [
            {"frame": cut, "name": "coarse_impression", "cell_multiplier": 1.5, "coverage": 1., "blur_multiplier": 1.},
            {"frame": cut+1, "name": "registered_ink", "cell_multiplier": 1., "coverage": .72, "blur_multiplier": .5},
            {"frame": cut+2, "name": "fine_settlement", "cell_multiplier": .65, "coverage": .36, "blur_multiplier": .25},
        ]
    elif name == "hard_beat_cut":
        layer = _layer(after, p.get("word_layer"), "Incoming stressed word")
        text = str(layer.get("text", "")).strip()
        flash = (layer.get("kind") == "component"
                 and layer.get("component", layer.get("type")) == "flash_word")
        if (layer.get("kind") != "text" and not flash) or len(text.split()) != 1:
            raise ValueError("A dry hard beat needs an actual one-word incoming text layer or flash_word")
        if flash:
            from .collage_graphics import component_events
            cues = component_events(layer, fps)
            if (len(cues) != 1 or cues[0].get("word") != text or cues[0]["sync_frame"] != cut
                    or cues[0].get("blank_frames") != [cut-3, cut-2, cut-1]):
                raise ValueError("The flash_word climax needs its exact single cue on the syllable cut")
        if item.get("seam", {}).get("word") != text:
            raise ValueError("The dry seam word must exactly match the visible incoming word")
        if start > cut-3:
            raise ValueError("A hard beat requires exactly three available pre-cut paper frames")
        for other in after["layers"]:
            if other["id"] == layer["id"]:
                continue
            if other.get("opacity", 1) == 0 and not any(key.get("opacity", 0) for key in other.get("keyframes", [])):
                continue
            if other.get("kind") in {"text", "component"}:
                raise ValueError("A one-word hard beat cannot introduce other visible copy")
            if other.get("kind") == "image" or other.get("role") in {"foreground", "midground"}:
                raise ValueError("A dry one-word card cannot introduce an unrelated visible object")
        p["word"] = text
        p["blank_frames"] = [cut-3, cut-2, cut-1]
        p["syllable_frame"] = cut
        sources.append((after, layer["id"]))
    p["source_layers"] = _source_rows(before, after, sources)
    p["evidence_scope"] = "Authored source/geometry checks; raster measurements are recorded at actual render samples"
    return p


def _time(item, frame, curve="linear"):
    return progress(frame, item["start_frame"], item["end_frame"], curve, item["_collage"]["motion"])


def _registration(renderer, item, before, after, frame, *, end=None):
    from .renderer import project, warp_plane
    p = item["_collage"]["params"]
    left = _layer(before, p["outgoing_layer"], "Outgoing matched image")
    right = _layer(after, p["incoming_layer"], "Incoming matched image")
    stop = item["end_frame"] if end is None else end
    if frame >= stop:
        source, pose = renderer.source(right, frame), project(right, after.get("camera", {}), frame, renderer.width, renderer.height)
    elif frame <= item["start_frame"]:
        source, pose = renderer.source(left, frame), project(left, before.get("camera", {}), frame, renderer.width, renderer.height)
    else:
        execution = {**item, "end_frame": stop, "easing": "ANTICIPATE_EXIT_IN" if end else "EXPO_OUT_SNAP"}
        if item["_collage"]["motion"]:
            execution["_profile_motion"] = item["_collage"]["motion"]
        else:
            execution.pop("_profile_motion", None)
        transfer = {"outgoing_layer": left["id"], "incoming_layer": right["id"], "mode": "same_object"}
        source, pose, _ = renderer.transfer(execution, transfer, before, after, frame)
    plane = np.zeros((renderer.size[1], renderer.size[0], 4), np.float32)
    warped = warp_plane(source, pose, renderer.size, renderer.scale)
    if warped:
        pixels, x, y = warped; h, w = pixels.shape[:2]; plane[y:y+h, x:x+w] = pixels
    from .renderer import projected_points
    w, h = source.size
    corners = projected_points([[0, 0], [w, 0], [w, h], [0, h]], pose, source.size)
    return plane, corners


def _registered_context(renderer, item, shot, name, frame, plane, *, context_pose=None):
    """Keep actual depth order; seam only the world behind the shared image."""
    layers = sorted(shot["layers"], key=lambda row: -float(row.get("z", 0)))
    side = "outgoing" if frame < item["cut_frame"] else "incoming"
    seam = seam_state(item, frame, side)
    if context_pose:
        # The physical frame travels with its picture, while the room retains
        # the authored speed/blur seam. Consecutive equal-transform groups
        # preserve depth order without re-warping every small layer separately.
        frame_id = item["_collage"]["params"]["frame_layer"]
        groups = []
        for layer in layers:
            kind = "picture" if layer["id"] == name else "frame" if layer["id"] == frame_id else "room"
            if groups and groups[-1][0] == kind: groups[-1][1].append(layer["id"])
            else: groups.append((kind, [layer["id"]]))
        canvas = renderer.shot(shot, frame, exclude_layers=[layer["id"] for layer in layers])
        for kind, names in groups:
            if kind == "picture": pixels = plane
            else:
                pixels = renderer.shot(shot, frame, only_layers=names, transparent=True)
                pixels = transform_plate(renderer, pixels, **context_pose)
                if kind == "room" and any(seam.values()):
                    cover = _cover_scale(renderer.width, renderer.height, 0, seam["x"], seam["y"])
                    pixels = transform_plate(renderer, pixels, scale=cover, **seam)
            canvas = composite(canvas, pixels)
        return canvas
    index = next(i for i, layer in enumerate(layers) if layer["id"] == name)
    behind = renderer.shot(shot, frame, exclude_layers=[layer["id"] for layer in layers[index:]])
    in_front = renderer.shot(shot, frame, only_layers=[layer["id"] for layer in layers[index+1:]], transparent=True)
    cover = _cover_scale(renderer.width, renderer.height, 0, seam["x"], seam["y"])
    if any(seam.values()): behind = transform_plate(renderer, behind, scale=cover, **seam)
    result = composite(behind, plane)
    return composite(result, in_front)


def _frame_context_pose(renderer, item, after, frame, corners, blur):
    target = _layer(after, item["_collage"]["params"]["incoming_layer"], "Framed picture")
    actual = _points(after, target, frame, renderer.width, renderer.height)
    scale = float(np.linalg.norm(corners[1]-corners[0])/np.linalg.norm(actual[1]-actual[0]))
    centre = np.array([renderer.width/2, renderer.height/2])
    offset = corners.mean(axis=0)-(centre+(actual.mean(axis=0)-centre)*scale)
    return {"scale": scale, "x": float(offset[0]), "y": float(offset[1]), "blur_px": blur}


def _proof(renderer, key, calculate):
    """Bounded invariant diagnostics only; no full image survives a proof."""
    key = (getattr(renderer, "_collage_input_fingerprint", None), key)
    if not hasattr(renderer, "_secondary_proofs"):
        renderer._secondary_proofs = OrderedDict()
    cache = renderer._secondary_proofs
    if key not in cache:
        cache[key] = calculate()
        while len(cache) > 32: cache.popitem(last=False)
    cache.move_to_end(key)
    return cache[key]


def _frame_aperture(renderer, item, after, frame):
    from .renderer import project, source_clock, warp_plane
    p = item["_collage"]["params"]
    picture = _layer(after, p["incoming_layer"], "Incoming picture")
    surround = _layer(after, p["frame_layer"], "Incoming frame")
    poses = [project(layer, after.get("camera", {}), frame, renderer.width, renderer.height)
             for layer in (picture, surround)]
    phases = [source_clock(layer, frame, renderer.fps) for layer in (picture, surround)]
    key = ("frame-aperture", json.dumps([picture, surround, poses, phases,
                                        frame if any(row[0] for row in phases) else None], sort_keys=True))
    def calculate():
        source = renderer.source(surround, frame)
        alpha = np.asarray(source, np.float32)[..., 3]/255
        aperture = enclosed_hole(alpha)
        if float(aperture.max()) < .99:
            raise ValueError("A match zoom-out needs an actual enclosed transparent frame aperture")
        pixels = np.repeat(aperture[..., None], 4, axis=2)
        visible = np.zeros((renderer.size[1], renderer.size[0]), np.float32)
        warped = warp_plane(pixels, poses[1], renderer.size, renderer.scale)
        if warped:
            plane, x, y = warped; h, w = plane.shape[:2]; visible[y:y+h, x:x+w] = plane[..., 3]
        picture_alpha = layer_world(renderer, after, picture["id"], frame)[..., 3]
        if float(picture_alpha.max()) < .99:
            raise ValueError("The framed picture needs a genuinely visible source image")
        covered = float(np.max(picture_alpha*(1-visible)))
        if covered > 1/255:
            raise ValueError("The actual frame aperture does not contain the painted incoming picture")
        return {"frame_aperture_uncovered_picture_alpha": covered,
                "frame_aperture_scope": "Real enclosed source alpha projected over the painted picture; cached only for identical poses/source phases"}
    return _proof(renderer, key, calculate)


def _box_mask(renderer, box):
    x, y, w, h = box
    xx = (np.arange(renderer.size[0])+.5)/renderer.scale
    yy = (np.arange(renderer.size[1])+.5)/renderer.scale
    return (yy[:, None] >= y)&(yy[:, None] < y+h)&(xx[None, :] >= x)&(xx[None, :] < x+w)


def _container_proof(renderer, item, before, after):
    p = item["_collage"]["params"]
    key = ("container", item["from"], item["to"], json.dumps(p, sort_keys=True))
    def calculate():
        opening = _box_mask(renderer, p["opening_box"])
        if not np.any(opening): raise ValueError("The actual delivery raster cannot resolve the authored container opening")
        back = layer_world(renderer, after, p["container_back_layer"], p["container_entry_frame"])
        front = layer_world(renderer, after, p["occluder_layer"], p["container_entry_frame"])
        back_min, front_max = float(back[..., 3][opening].min()), float(front[..., 3][opening].max())
        if back_min < 1-1/255 or front_max > 1/255:
            raise ValueError("The actual container must have a painted back and an unobstructed opening ahead of its foreground lip")
        folded = _folded(world(renderer, before, item["start_frame"]), 4, item["_collage"]["seed"])
        _, entry_pose, _ = _crumple_pose(renderer, item, p["container_entry_frame"])
        entry = transform_plate(renderer, folded, **entry_pose)[..., 3]
        mass = float(entry.sum())
        through = float(entry[opening].sum()/mass) if mass else 0.
        if through < .99:
            raise ValueError("The actual descending paper ball does not fit through the physical container opening")
        _, landing_pose, _ = _crumple_pose(renderer, item, p["toss_end_frame"])
        landed = transform_plate(renderer, folded, **landing_pose)
        final_front = layer_world(renderer, after, p["occluder_layer"], p["toss_end_frame"])
        remaining = float(np.max(landed[..., 3]*(1-final_front[..., 3])))
        if remaining > 1/255:
            raise ValueError("The actual incoming occluder alpha does not hide the landed paper ball")
        return {"opening_back_min_alpha": back_min, "opening_front_max_alpha": front_max,
                "entry_ball_fraction_in_opening": through, "final_unoccluded_alpha": remaining,
                "container_entry_frame": p["container_entry_frame"],
                "container_scope": "Actual back/front alpha, descending ball support through opening, and final lip occlusion"}
    return _proof(renderer, key, calculate)


def _zoom_pose(renderer, item, frame):
    p, record = item["_collage"]["params"], item["_collage"]
    cut = item["cut_frame"]
    if frame < cut:
        u = progress(frame, item["start_frame"], cut, "linear", record["motion"])
        scale = p["zoom"]**u
        anchor = np.asarray(p["anchor_at_cut"])
    else:
        u = progress(frame, cut, item["end_frame"], "EXPO_OUT_SNAP", record["motion"])
        scale = 1+(p["zoom"]**(1-u)-1)*.32
        anchor = np.array([renderer.width/2, renderer.height/2])
    centre = np.array([renderer.width/2, renderer.height/2])
    offset = (centre-anchor)*(scale-1)
    seam = seam_state(item, frame, "outgoing" if frame < cut else "incoming")
    x, y = offset+np.array([seam["x"], seam["y"]])
    scale = _cover_scale(renderer.width, renderer.height, 0, x, y, scale)
    if frame <= item["start_frame"] or frame >= item["end_frame"]: scale, x, y = 1., 0., 0.
    return {"scale": scale, "x": float(x), "y": float(y), "blur_px": max(seam["blur_px"], p["blur_px"]*(u if frame < cut else 1-u))}


def _folded(array, state, seed):
    if state == 0: return array
    h, w = array.shape[:2]
    image = Image.fromarray(np.uint8(np.rint(np.clip(array, 0, 1)*255)), "RGBA")
    rng = np.random.default_rng(seed)
    grid = 5
    xs, ys = np.linspace(0, w, grid+1), np.linspace(0, h, grid+1)
    jitter = rng.uniform(-1, 1, (grid+1, grid+1, 2))*state*.026*np.array([w, h])
    xx, yy = np.meshgrid(xs, ys)
    source = np.stack((xx, yy), axis=2)+jitter
    source[..., 0] = np.clip(source[..., 0], 0, w); source[..., 1] = np.clip(source[..., 1], 0, h)
    mesh = []
    for y in range(grid):
        for x in range(grid):
            box = (round(xs[x]), round(ys[y]), round(xs[x+1]), round(ys[y+1]))
            quad = tuple(source[[y, y+1, y+1, y], [x, x, x+1, x+1]].ravel())
            mesh.append((box, quad))
    folded = np.asarray(image.transform((w, h), Image.Transform.MESH, mesh, Image.Resampling.BICUBIC), np.float32)/255
    # Actual folds change both silhouette and material, not just plane scale.
    mask = Image.new("L", (w, h))
    vertices = []
    power = 12-state*2.1
    for i in range(80):
        angle = i*2*math.pi/80
        c, s = math.cos(angle), math.sin(angle)
        radius = (abs(c)**power+abs(s)**power)**(-1/power)
        wrinkle = 1-state*.014*(1+math.sin(7*angle+seed%31))
        vertices.append((w/2+c*radius*w*.49*wrinkle, h/2+s*radius*h*.49*wrinkle))
    ImageDraw.Draw(mask).polygon(vertices, fill=255)
    yy, xx = np.indices((h, w), dtype=np.float32)
    creases = np.abs(np.sin((xx/max(w, 1)+yy/max(h, 1))*math.pi*(3+state)))
    shade = 1-state*.045*(1-creases)
    folded[..., :3] *= shade[..., None]
    return folded*(np.asarray(mask, np.float32)/255)[..., None]


def _crumple_pose(renderer, item, frame):
    p = item["_collage"]["params"]
    stamp = _integer_time(frame)
    if stamp < p["crumple_end_frame"]:
        state = max(0, min(4, sum(stamp >= t for t in p["fold_frames"])-1))
        return state, {"scale": p["fold_scales"][state], "rotation": state*3.5}, 0.
    u = progress(frame, p["crumple_end_frame"], p["toss_end_frame"], "linear")
    x, y, w, h = p["landing_box"]
    target = np.array([x+w/2, y+h/2])
    centre = np.array([renderer.width/2, renderer.height/2])
    point = centre+(target-centre)*u
    point[1] -= 4*p["arc_height_px"]*u*(1-u)
    return 4, {"scale": .20+(p["ball_scale"]-.20)*u, "rotation": 14+360*u,
               "x": float(point[0]-centre[0]), "y": float(point[1]-centre[1])}, u


def _torn_edges(renderer, item, frame):
    p = item["_collage"]["params"]
    u = _time(item, frame, "EXPO_OUT_SNAP")
    rng = np.random.default_rng(item["_collage"]["seed"])
    x = np.linspace(0, renderer.width, 65)
    rough = p["roughness_px"]
    opening = u*(renderer.height/2+rough+1)
    # Both edges coincide at zero and clear the viewport at one. Finite
    # opening scales the fibres, so no random strip appears at the first time.
    jitter = rng.uniform(-1, 1, (2, len(x)))*rough*math.sin(math.pi*u)
    top = renderer.height/2-opening+jitter[0]
    bottom = renderer.height/2+opening+jitter[1]
    return np.column_stack((x, top)), np.column_stack((x, bottom)), u


def _torn_mask(renderer, item, frame):
    top, bottom, u = _torn_edges(renderer, item, frame)
    if u in (0., 1.): return np.full((*renderer.size[::-1], 1), u, np.float32)
    h, w = renderer.size[1], renderer.size[0]
    x = (np.arange(w)+.5)/renderer.scale
    upper = np.interp(x, top[:, 0], top[:, 1])*renderer.scale
    lower = np.interp(x, bottom[:, 0], bottom[:, 1])*renderer.scale
    y = np.arange(h)[:, None]+.5
    return (np.clip(y-upper[None, :], 0, 1)*np.clip(lower[None, :]-y, 0, 1)).astype(np.float32)[..., None]


def _burn_field(renderer, seed):
    h, w = renderer.size[1], renderer.size[0]
    rng = np.random.default_rng(seed)
    low = Image.fromarray(np.uint8(rng.uniform(0, 255, (9, 13)))).resize((w, h), Image.Resampling.BICUBIC)
    high = Image.fromarray(np.uint8(rng.uniform(0, 255, (31, 43)))).resize((w, h), Image.Resampling.BILINEAR)
    yy, xx = np.indices((h, w), dtype=np.float32)
    radial = np.sqrt(((xx-w/2)/max(w/2, 1))**2+((yy-h/2)/max(h/2, 1))**2)/math.sqrt(2)
    return .72*radial+.20*np.asarray(low, np.float32)/255+.08*np.asarray(high, np.float32)/255


def _brush_mask(renderer, item, frame):
    p = item["_collage"]["params"]
    u = _time(item, frame, "ease_out_cubic")
    if u in (0., 1.): return np.full((*renderer.size[::-1], 1), u, np.float32)
    h, w = renderer.size[1], renderer.size[0]
    rng = np.random.default_rng(item["_collage"]["seed"])
    bristle = max(1, round(p["bristle_width_px"]*renderer.scale))
    offsets = np.repeat(rng.uniform(-1, 1, math.ceil(h/bristle)), bristle)[:h]
    roughness = p["roughness_px"]*renderer.scale
    edge = u*(w+2*roughness+2)-roughness-1+offsets*roughness
    return np.clip(edge[:, None]-np.arange(w)[None, :]+.5, 0, 1).astype(np.float32)[..., None]


def _page_pose(renderer, item, frame):
    p = item["_collage"]["params"]
    u = _time(item, frame, "EXPO_OUT_SNAP")
    sign = -1 if p["hinge"] == "left" else 1
    angle = sign*175*u
    # The exact edge-on plane has zero projected area; the renderer does not
    # attempt a singular homography at that instant.
    return {"rotation_y": angle, "pivot": (0., .5) if sign < 0 else (1., .5),
            "x": sign*renderer.width/2, "perspective": p["perspective_px"]}, u


def _montage_selection(item, frame):
    p = item["_collage"]["params"]
    stamp = _integer_time(frame)
    index = max(0, min(len(p["tick_frames"])-1, sum(stamp >= t for t in p["tick_frames"])-1))
    u = progress(frame, p["tick_frames"][index], p["tick_frames"][index]+p["interval_frames"][index], "EXPO_OUT_SNAP", item["_collage"]["motion"])
    return index, p["jolt_scale"]-(p["jolt_scale"]-1)*u


def _halftone(renderer, incoming, cell):
    h, w = incoming.shape[:2]
    cell = max(2, round(cell*renderer.scale))
    packed = np.uint8(np.rint(np.clip(incoming[..., :3], 0, 1)*255))
    small = Image.fromarray(packed).resize((math.ceil(w/cell), math.ceil(h/cell)), Image.Resampling.BOX)
    sampled = np.asarray(small, np.float32)/255
    yy, xx = np.indices((h, w))
    colour = sampled[np.minimum(yy//cell, sampled.shape[0]-1), np.minimum(xx//cell, sampled.shape[1]-1)]
    luminance = colour@np.array([.2126, .7152, .0722], np.float32)
    radius = np.sqrt(np.clip(1-luminance, 0, 1)/math.pi)*cell*.93
    distance = np.hypot(xx%cell-(cell-1)/2, yy%cell-(cell-1)/2)
    dots = np.clip(radius-distance+.5, 0, 1)[..., None]
    return field(renderer, "paper")*(1-dots)+field(renderer, "paper_ink")*dots


def render_secondary(renderer, item, before, after, frame):
    record, p = item["_collage"], item["_collage"]["params"]
    name, cut = record["name"], item["cut_frame"]
    stamp = _integer_time(frame)
    if name == "hard_beat_cut":
        if cut-3 <= stamp < cut:
            _record(renderer, item, paper_breath_frame=stamp, exact_blank_frames=p["blank_frames"])
            return field(renderer)
        if stamp >= cut:
            def verify_word():
                target = _layer(after, p["word_layer"], "Stressed word")
                if target.get("kind") == "component":
                    # Opaque paper alone is not evidence that the ink survived.
                    # Hold every other layer and every transform at the cut;
                    # substitute only this word's real blank paper raster.
                    def probe(stamp):
                        local = copy(renderer)
                        local.cache = renderer.cache.copy()
                        local.source_metadata = {}
                        local._frame_source_keys = None
                        local._render_frame_index = stamp
                        paper = local.source(target, stamp)
                        local._render_frame_index = cut
                        native = local.source
                        local.source = lambda layer, frame: paper if layer["id"] == target["id"] else native(layer, frame)
                        return local.shot(after, cut)
                    delta = np.max(np.abs(probe(cut)[..., :3]-probe(cut-1)[..., :3]), axis=2)
                    count = int(np.count_nonzero(delta > .01))
                    if not count:
                        raise ValueError("The stressed flash word must paint visible ink at the syllable cut")
                    return {"word_layer_visible_pixels_at_cut": count,
                            "word_scope": "Projected difference from the same paper without the flash word; no OCR or listening claim"}
                alpha = layer_world(renderer, after, p["word_layer"], cut)[..., 3]
                count = int(np.count_nonzero(alpha > .01))
                if not count: raise ValueError("The stressed word must actually paint visible pixels at the syllable cut")
                return {"word_layer_visible_pixels_at_cut": count,
                        "word_scope": "Actual rendered word-layer alpha at the cut; no OCR or listening claim"}
            _record(renderer, item, **_proof(renderer, ("hard-beat-word", item["from"], item["to"]), verify_word))
        return world(renderer, before if stamp < cut else after, frame)
    if frame <= item["start_frame"]: return world(renderer, before, frame)
    if frame >= item["end_frame"]: return world(renderer, after, frame)
    if name in {"rack_focus_punch_in", "match_zoom_out"}:
        plane, corners = _registration(renderer, item, before, after, frame,
                                        end=cut if name == "rack_focus_punch_in" else None)
        shot = before if frame < cut else after
        layer_id = p["outgoing_layer"] if frame < cut else p["incoming_layer"]
        context_pose = None
        if name == "rack_focus_punch_in":
            if frame < cut:
                blur = p["blur_px"]*8/14*progress(frame, cut-3, cut)
            else:
                focus = progress(frame, cut, cut+p["focus_frames"], "EXPO_OUT_SNAP", record["motion"])
                blur = p["blur_px"]*(1-focus)
            plane = blur_plate(plane, blur*renderer.scale)
        else:
            aperture = _frame_aperture(renderer, item, after, max(cut, frame))
            _record(renderer, item, **aperture)
            blur = p["blur_px"]*math.sin(math.pi*_time(item, frame))
            plane = blur_plate(plane, blur*renderer.scale)
            if frame >= cut:
                context_pose = _frame_context_pose(renderer, item, after, frame, corners, blur)
        result = _registered_context(renderer, item, shot, layer_id, frame, plane, context_pose=context_pose)
        _record(renderer, item, matched_corners_native=corners.tolist(), focus_blur_native_px=blur,
                context_transform=context_pose, seam_scope="Moving context behind one registered image; image has no seam-position reset")
        return result
    if name == "exponential_zoom_dive":
        pose = _zoom_pose(renderer, item, frame)
        result = transform_plate(renderer, world(renderer, before if frame < cut else after, frame), **pose)
        _check_coverage(result, "Exponential zoom overscan")
        _record(renderer, item, plate_transform=pose,
                scale_law="Outgoing zoom ** normalized_time with profile speed warp; incoming exponential settlement; viewport support may increase the applied scale")
        return result
    if name == "crumple_toss":
        proof = _container_proof(renderer, item, before, after)
        state, pose, flight = _crumple_pose(renderer, item, frame)
        source = _folded(world(renderer, before, item["start_frame"]), state, record["seed"])
        paper = transform_plate(renderer, source, **pose)
        background = world(renderer, after, frame, exclude=(p["occluder_layer"],))
        occluder = layer_world(renderer, after, p["occluder_layer"], frame)
        # The invariant entry/landing proof is cached. If the lip subsequently
        # moves, inspect the current ball coverage instead of trusting it.
        if flight >= 1 and float(np.max(paper[..., 3]*(1-occluder[..., 3]))) > 1/255:
            raise ValueError("The actual incoming occluder alpha does not hide the landed paper ball")
        result = composite(composite(background, paper), occluder)
        _record(renderer, item, fold_state=state, ball_transform=pose, flight_progress=flight,
                occluder_layer=p["occluder_layer"], **proof)
        return result
    if name == "torn_paper_expand":
        mask = _torn_mask(renderer, item, frame)
        u = _time(item, frame, "EXPO_OUT_SNAP")
        outgoing = blur_plate(world(renderer, before, frame), p["blur_px"]*u*renderer.scale)
        incoming = blur_plate(world(renderer, after, frame), p["blur_px"]*(1-u)*renderer.scale)
        return outgoing*(1-mask)+incoming*mask
    if name == "burnt_edge_reveal":
        u = _time(item, frame)
        threshold = u*1.20-.10
        distance = _burn_field(renderer, record["seed"])-threshold
        band = p["edge_width_px"]/max(renderer.width, renderer.height)
        opening = np.clip(.5-distance/max(band*.15, 1e-6), 0, 1)[..., None]
        char = np.clip(1-np.abs(distance)/max(band, 1e-6), 0, 1)[..., None]*(1-opening)
        soot = np.clip(1-np.maximum(distance, 0)/max(band*3, 1e-6), 0, 1)[..., None]*(1-opening)*p["soot_strength"]
        outgoing = world(renderer, before, frame)
        scorched = outgoing*(1-soot)+field(renderer, "paper_ink")*soot
        scorched = scorched*(1-char)+field(renderer, "paper_ink")*char
        _record(renderer, item, opened_fraction=float(opening.mean()), soot_fraction=float(soot.mean()),
                geometry_scope="Multiscale radial pixel burn field; no rigid-plane displacement inferred")
        return scorched*(1-opening)+world(renderer, after, frame)*opening
    if name == "brush_reveal":
        mask = _brush_mask(renderer, item, frame)
        return world(renderer, before, frame)*(1-mask)+world(renderer, after, frame)*mask
    if name == "page_flip":
        pose, u = _page_pose(renderer, item, frame)
        incoming = world(renderer, after, frame)
        angle = abs(pose["rotation_y"])
        if abs(angle-90) < 1e-7: page = np.zeros_like(incoming)
        else:
            page_source = world(renderer, before, item["start_frame"]) if angle <= 90 else field(renderer, "paper")
            page = transform_plate(renderer, page_source, **pose)
        shadow = blur_plate(page, (5+15*math.sin(math.pi*u))*renderer.scale)[..., 3:4]
        strength = p["shadow_strength"]*math.sin(math.radians(angle))
        shaded = incoming.copy(); shaded[..., :3] *= 1-shadow*strength
        _record(renderer, item, page_transform=pose, page_back_visible=angle > 90, shadow_strength=strength)
        return composite(shaded, page)
    if name == "match_position_dissolve":
        u = _time(item, frame, "ease_out_cubic")
        positions = []
        for shot, key, point_key in ((before, "outgoing_layer", "outgoing_point"),
                                     (after, "incoming_layer", "incoming_point")):
            layer = _layer(shot, p[key], "Portrait landmark owner")
            point = np.asarray(p[point_key])*_size(layer)
            positions.append(_points(shot, layer, frame, renderer.width, renderer.height, [point])[0])
        error = float(np.linalg.norm(positions[0]-positions[1]))
        if error > 2+1e-9:
            raise ValueError("Match-position landmarks separate by more than two native pixels during the visible dissolve")
        _record(renderer, item, landmark_error_native_px=error,
                landmark_scope="Authored eye/head points projected at this actual sample; no face recognition or guessed landmarks")
        return world(renderer, before, frame)*(1-u)+world(renderer, after, frame)*u
    if name == "anchor_locked_montage":
        hero = layer_world(renderer, after, p["hero_layer"], cut)
        if frame < cut:
            background = world(renderer, before, frame, exclude=(p["outgoing_hero_layer"],))
            seam = seam_state(item, frame, "outgoing")
            background = transform_plate(renderer, background, scale=_cover_scale(renderer.width, renderer.height, 0, seam["x"], seam["y"]), **seam)
            return composite(background, hero)
        index, scale = _montage_selection(item, frame)
        name = p["background_layers"][index]
        backdrop = layer_world(renderer, after, name, frame)
        _check_coverage(backdrop, "Actual montage background")
        # Distinct IDs must also produce different visible inputs.
        def verify_backgrounds():
            identities = []
            for layer_id in p["background_layers"]:
                pixels = layer_world(renderer, after, layer_id, cut)
                _check_coverage(pixels, "Actual montage background")
                identities.append(hashlib.sha256(np.uint8(np.rint(pixels*255)).tobytes()).hexdigest())
            if len(set(identities)) != len(identities):
                raise ValueError("Montage backgrounds must have distinct decoded visible pixels, not only different IDs")
            return {"visible_pixels_sha256": identities}
        identity = ("montage", item["from"], item["to"], json.dumps(p["source_layers"], sort_keys=True))
        identities = _proof(renderer, identity, verify_backgrounds)["visible_pixels_sha256"]
        seam = seam_state(item, frame, "incoming")
        if seam["x"] or seam["y"]:
            scale = _cover_scale(renderer.width, renderer.height, 0, seam["x"], seam["y"], scale)
        backdrop = transform_plate(renderer, backdrop, scale=scale, **seam)
        rest = renderer.shot(after, frame, exclude_layers=[p["hero_layer"], *p["background_layers"]], transparent=True)
        result = composite(composite(backdrop, rest), hero)
        _record(renderer, item, background_layer=name, background_index=index, tick_frame=p["tick_frames"][index],
                background_scale=scale, background_pixel_sha256=identities, hero_source_frame=cut,
                hero_corners_native=p["hero_corners_at_cut"], cadence=p["cadence"], tick_frames=p["tick_frames"])
        return result
    if name == "match_object_transfer":
        return renderer.registered_transition(item, before, after, frame, _time(item, frame))
    if name == "halftone_print_in":
        if stamp < cut: return world(renderer, before, frame)
        incoming = world(renderer, after, frame)
        if stamp >= cut+3: return incoming
        phase = p["print_phases"][stamp-cut]
        printed = _halftone(renderer, incoming, p["cell_px"]*phase["cell_multiplier"])
        printed = blur_plate(printed, p["blur_px"]*phase["blur_multiplier"]*renderer.scale)
        _record(renderer, item, printed_frame=stamp, printed_frames=p["print_frames"], print_phase=phase,
                geometry_scope="Three held print-raster states; dot screen is not a camera motion")
        return printed*phase["coverage"]+incoming*(1-phase["coverage"])
    raise ValueError("Unhandled secondary collage execution")


def exposure_controls(renderer, item, before, after, frame):
    """Only controls for geometry actually used by the sampled execution."""
    p, name = item["_collage"]["params"], item["_collage"]["name"]
    if name == "exponential_zoom_dive":
        return [("zoom_plate", plate_points(renderer, **_zoom_pose(renderer, item, frame)))]
    if name == "crumple_toss":
        _, pose, _ = _crumple_pose(renderer, item, frame)
        return [("crumpled_paper", plate_points(renderer, **pose))]
    if name == "page_flip":
        pose, _ = _page_pose(renderer, item, frame)
        if abs(abs(pose["rotation_y"])-90) < 1e-7: return []
        return [("page_plane", plate_points(renderer, **pose))]
    if name == "anchor_locked_montage":
        if frame < item["cut_frame"]:
            seam = seam_state(item, frame, "outgoing")
            scale = _cover_scale(renderer.width, renderer.height, 0, seam["x"], seam["y"])
        else:
            _, scale = _montage_selection(item, frame)
            seam = seam_state(item, frame, "incoming")
            if seam["x"] or seam["y"]:
                scale = _cover_scale(renderer.width, renderer.height, 0, seam["x"], seam["y"], scale)
        return [("montage_background", plate_points(renderer, scale=scale, **seam)),
                ("locked_hero", np.asarray(p["hero_corners_at_cut"]))]
    if name in {"rack_focus_punch_in", "match_zoom_out", "match_object_transfer"}:
        from .renderer import project, projected_points
        transfers = item.get("anchor_transfers") or [{"outgoing_layer": p["outgoing_layer"], "incoming_layer": p["incoming_layer"], "mode": "same_object"}]
        result = []
        for index, transfer in enumerate(transfers):
            execution = item
            if name == "rack_focus_punch_in":
                execution = {**item, "end_frame": item["cut_frame"], "easing": "ANTICIPATE_EXIT_IN"}
            elif name == "match_zoom_out":
                execution = {**item, "easing": "EXPO_OUT_SNAP"}
            if name in {"rack_focus_punch_in", "match_zoom_out"}:
                if item["_collage"]["motion"]: execution["_profile_motion"] = item["_collage"]["motion"]
                else: execution.pop("_profile_motion", None)
            pose, size, _ = renderer.transfer(execution, transfer, before, after, frame, pixels=False)
            w, h = size
            result.append(("registered_image_"+str(index), projected_points([[0, 0], [w, 0], [w, h], [0, h]], pose, size)))
        if name != "match_object_transfer":
            seam = seam_state(item, frame, "outgoing" if frame < item["cut_frame"] else "incoming")
            cover = (_cover_scale(renderer.width, renderer.height, 0, seam["x"], seam["y"])
                     if any(seam.values()) else 1.)
            if name == "match_zoom_out" and frame >= item["cut_frame"]:
                context = _frame_context_pose(renderer, item, after, frame, result[0][1], 0.)
                result.append(("physical_frame", plate_points(renderer, **context)))
                combined = {"scale": context["scale"]*cover,
                            "x": context["x"]*cover+seam["x"], "y": context["y"]*cover+seam["y"]}
            else:
                combined = {"scale": cover, "x": seam["x"], "y": seam["y"]}
            result.append(("matched_room_context", plate_points(renderer, **combined)))
        return result
    if name in {"torn_paper_expand", "brush_reveal"}:
        u = _time(item, frame, "EXPO_OUT_SNAP" if name == "torn_paper_expand" else "ease_out_cubic")
        if name == "torn_paper_expand":
            top, bottom, _ = _torn_edges(renderer, item, frame)
            return [("torn_upper_edge", top), ("torn_lower_edge", bottom)]
        x = u*(renderer.width+2*p["roughness_px"]+2/renderer.scale)-p["roughness_px"]-1/renderer.scale
        return [("brush_front", np.array([[x, 0], [x, renderer.height]]))]
    # Burning and halftone pixels have no rigid geometric plane. The aligned
    # dissolve has source-layer controls in the ordinary renderer already;
    # hard beat is an exact editorial state, not a sampled camera movement.
    return []
