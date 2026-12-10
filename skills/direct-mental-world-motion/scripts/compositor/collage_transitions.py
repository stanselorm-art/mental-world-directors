# Adapted from 99phx/documentary-collage-motion at c2c32f4 (MIT, Paul Dantas)
# skills/documentary-collage-motion/references/01-motion-and-easing.md
# skills/documentary-collage-motion/references/02-colors-and-looks.md
# skills/documentary-collage-motion/references/07-production-playbook-and-gotchas.md
# skills/documentary-collage-motion/scripts/style_grade.py
"""Physical executions of the existing six transition meanings.

Recipes adapted from 99phx/documentary-collage-motion, commit
c2c32f4f26680fad736008cfea066403c24473c7, references/03-transitions-catalog.md
and references/09-v2-physical-craft-and-seams.md. Copyright (c) 2026 Paul
Dantas, MIT; notice retained in third_party/documentary-collage-motion/LICENSE.
The deterministic NumPy/Pillow implementation and evidence below are original.

All time is continuous global master frames. Translation, blur and perspective
parameters use native pixels, independent of preview scale. Colour and material
roles come from the bound look profile. A named execution is not a new semantic
operation, an artistic verdict, or evidence that a movie was watched.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter

from .easing import ease


EXECUTION_OPERATIONS = {
    "torn_paper_rip": frozenset({"wipe"}),
    "portal_flythrough": frozenset({"iris"}),
    "silhouette_lens_wipe": frozenset({"passing"}),
    "z_rotation_sweep": frozenset({"dissolve", "foreground_match_cut"}),
    "rack_focus_punch_in": frozenset({"foreground_match_cut"}),
    "match_zoom_out": frozenset({"foreground_match_cut"}),
    "exponential_zoom_dive": frozenset({"foreground_match_cut"}),
    "crumple_toss": frozenset({"wipe"}),
    "torn_paper_expand": frozenset({"wipe"}),
    "burnt_edge_reveal": frozenset({"wipe"}),
    "brush_reveal": frozenset({"wipe"}),
    "page_flip": frozenset({"wipe"}),
    "match_position_dissolve": frozenset({"dissolve"}),
    "anchor_locked_montage": frozenset({"foreground_match_cut"}),
    "match_object_transfer": frozenset({"foreground_match_cut"}),
    "halftone_print_in": frozenset({"dissolve"}),
    "hard_beat_cut": frozenset({"foreground_match_cut"}),
}
SHOWPIECES = frozenset({"torn_paper_rip", "portal_flythrough", "silhouette_lens_wipe", "z_rotation_sweep"})
SHOWPIECE_PARAMETERS = {
    "torn_paper_rip": frozenset({"duration_seconds", "distance_px", "rotation_degrees", "roughness_px",
                                "hero_delay_seconds", "incoming_hero_layer", "hero_start_frame"}),
    "portal_flythrough": frozenset({"portal_layer", "anchor", "portal_start_scale", "portal_end_scale",
                                    "incoming_start_scale", "inner_start_scale", "inner_end_scale"}),
    "silhouette_lens_wipe": frozenset({"layer", "direction", "cover_scale", "travel_px", "blur_px",
                                       "incoming_role", "persists_until_frame"}),
    "z_rotation_sweep": frozenset({"degrees", "overscan_px", "blur_px", "outgoing_scale", "incoming_scale"}),
}


def number(value, label, *, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    value = float(value)
    if minimum is not None and value < minimum or maximum is not None and value > maximum:
        raise ValueError(f"{label} is outside its allowed range")
    return value


def pair(value, label, *, normalized=False):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label} needs two coordinates")
    return [number(v, label, minimum=0 if normalized else None,
                   maximum=1 if normalized else None) for v in value]


def progress(frame, start, end, curve="linear", motion=None):
    """A fixed-window curve; profile speed never moves a cut or contact cue."""
    if end <= start:
        raise ValueError("A transition progress interval must be positive")
    t = min(1., max(0., (float(frame)-start)/(end-start)))
    if t in (0., 1.): return t
    if motion:
        speed = number(motion["speed"], "Profile motion speed", minimum=1e-9)
        t = speed*t/(1+(speed-1)*t)
    return ease(curve, t)


def composite(destination, source):
    alpha = source[..., 3:4]
    return np.concatenate((source[..., :3]+destination[..., :3]*(1-alpha),
                           alpha+destination[..., 3:4]*(1-alpha)), axis=2)


def blur_plate(array, radius):
    """Blur associated coverage and colour together, in array-pixel units."""
    if radius <= 0: return array
    packed = np.uint8(np.rint(np.clip(array, 0, 1)*255))
    image = Image.frombytes("RGBA", (packed.shape[1], packed.shape[0]), packed.tobytes())
    result = np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)/255
    result[..., :3] = np.minimum(result[..., :3], result[..., 3:4])
    return result


def world(renderer, shot, frame, exclude=()):
    return renderer.shot(shot, frame, exclude_layers=exclude)


def layer_world(renderer, shot, layer_id, frame):
    return renderer.shot(shot, frame, only_layer=layer_id, transparent=True)


def _colour(renderer, role, profile=None):
    profile = renderer.profile if profile is None else profile
    if profile is not None:
        if role not in profile["palette"]: raise ValueError(f"Unknown palette role {role}")
        value = profile["palette"][role]
    else:
        # Unbranded analytical fixtures use their explicit scene field. No
        # documentary brand fallback palette is introduced here.
        value = renderer.scene["background"]
    if isinstance(value, str): result = ImageColor.getcolor(value, "RGBA")
    else: result = tuple(value)+(255,) if len(value) == 3 else tuple(value)
    return np.asarray(result, np.float32)/255


def field(renderer, role="paper", *, profile=None):
    colour = _colour(renderer, role, profile).copy(); colour[:3] *= colour[3]
    result = np.empty((renderer.size[1], renderer.size[0], 4), np.float32)
    result[:] = colour
    return result


def _plate_pose(renderer, *, scale=1, rotation=0, x=0, y=0,
                rotation_x=0, rotation_y=0, pivot=(.5, .5), perspective=None, **ignored):
    factor = renderer.scale
    return {"x": (renderer.width/2+x)*factor, "y": (renderer.height/2+y)*factor,
            "scale": float(scale), "scale_x": 1., "scale_y": 1., "rotation": float(rotation),
            "rotation_x": float(rotation_x), "rotation_y": float(rotation_y), "pivot": list(pivot),
            "perspective": float(perspective or renderer.width*1.6)*factor,
            "opacity": 1., "focus_blur": 0.}


def transform_plate(renderer, array, *, scale=1, rotation=0, x=0, y=0,
                    rotation_x=0, rotation_y=0, pivot=(.5, .5), perspective=None, blur_px=0):
    """Transform an already composited plane with the shared native evaluator."""
    from .renderer import warp_plane
    array = blur_plate(array, float(blur_px)*renderer.scale)
    pose = _plate_pose(renderer, scale=scale, rotation=rotation, x=x, y=y,
                       rotation_x=rotation_x, rotation_y=rotation_y,
                       pivot=pivot, perspective=perspective)
    # The source is already at delivery size: its transform coordinates and
    # perspective have been scaled exactly once, not by warp_plane again.
    warped = warp_plane(array, pose, renderer.size, 1)
    result = np.zeros_like(array)
    if warped:
        plane, left, top = warped; h, w = plane.shape[:2]
        result[top:top+h, left:left+w] = plane
    return result


def plate_points(renderer, **transform):
    from .renderer import projected_points
    w, h = renderer.size
    return projected_points([[0, 0], [w, 0], [w, h], [0, h]],
                            _plate_pose(renderer, **transform), (w, h))/renderer.scale


def jagged_reveal(renderer, amount, seed, axis="x", roughness_px=12):
    """Deterministic deckled ownership edge; exact empty and full endpoints."""
    amount = min(1., max(0., float(amount)))
    h, w = renderer.size[1], renderer.size[0]
    if amount in (0., 1.): return np.full((h, w, 1), amount, np.float32)
    if axis not in {"x", "y"}: raise ValueError("Jagged edge axis must be x or y")
    rng = np.random.default_rng(int(seed))
    length, cross = (h, w) if axis == "x" else (w, h)
    knots = max(5, round(length/max(2., 14*renderer.scale)))
    roughness = float(roughness_px)*renderer.scale
    edge = np.interp(np.arange(length), np.linspace(0, length-1, knots), rng.uniform(-1, 1, knots))
    edge = amount*(cross+2*roughness+2)-roughness-1+edge*roughness
    if axis == "x": mask = np.clip(edge[:, None]-np.arange(w)[None, :]+.5, 0, 1)
    else: mask = np.clip(edge[None, :]-np.arange(h)[:, None]+.5, 0, 1)
    return mask.astype(np.float32)[..., None]


def normalize_operation(operation, execution):
    if operation != "cut": return operation
    if not isinstance(execution, dict) or execution.get("name") not in EXECUTION_OPERATIONS:
        raise ValueError("cut is only an execution alias for foreground_match_cut")
    return "foreground_match_cut"


def _seam(item, fps, width):
    raw = item.get("seam")
    required = item["type"] == "foreground_match_cut"
    name = item["execution"]["name"]
    if raw is None:
        if required: raise ValueError("A collage cut needs its speed_blur seam or explicit one-word dry exception")
        return None
    if not required:
        raise ValueError("A cut seam belongs only to foreground_match_cut, not another transition meaning")
    if not isinstance(raw, dict): raise ValueError("seam must be an object")
    if raw.get("kind") == "dry":
        if set(raw)-{"kind", "word", "syllable_frame"}: raise ValueError("Unknown dry seam fields")
        if name != "hard_beat_cut" or len(str(raw.get("word", "")).split()) != 1 or raw.get("syllable_frame") != item["cut_frame"]:
            raise ValueError("A dry seam requires hard_beat_cut, one word and its actual cut-frame syllable cue")
        return deepcopy(raw)
    if raw.get("kind") != "speed_blur" or name == "hard_beat_cut":
        raise ValueError("Unknown or contradictory collage seam")
    allowed = {"kind", "outgoing_vector", "incoming_vector", "outgoing_seconds", "incoming_seconds",
               "blur_px", "distance_px", "coordinate_space", "outgoing_easing", "incoming_easing"}
    if set(raw)-allowed: raise ValueError("Unknown speed-blur seam fields")
    if raw.get("coordinate_space", "master_pixels") != "master_pixels":
        raise ValueError("Both seam vectors must use the shared master_pixels coordinate space")
    if raw.get("outgoing_easing", "ANTICIPATE_EXIT_IN") != "ANTICIPATE_EXIT_IN" or raw.get("incoming_easing", "EXPO_OUT_SNAP") != "EXPO_OUT_SNAP":
        raise ValueError("Speed-blur seam easing must accelerate out and snap-decelerate in")
    out = pair(raw.get("outgoing_vector"), "Outgoing seam vector")
    incoming = pair(raw.get("incoming_vector"), "Incoming seam vector")
    norms = [math.hypot(*row) for row in (out, incoming)]
    if min(norms) <= 0 or not all(math.isfinite(n) for n in norms): raise ValueError("Seam vectors must have finite nonzero length")
    unit = [[v/n for v in row] for row, n in zip((out, incoming), norms)]
    if not np.allclose(unit[0], unit[1], atol=1e-9, rtol=0):
        raise ValueError("Both sides of a speed-blur seam must move in the same direction")
    outgoing_seconds = number(raw.get("outgoing_seconds", .22), "Outgoing seam seconds", minimum=.20, maximum=.25)
    incoming_seconds = number(raw.get("incoming_seconds", .25), "Incoming seam seconds", minimum=.24, maximum=.26)
    cut = item["cut_frame"]
    if item["start_frame"] > cut-outgoing_seconds*fps or item["end_frame"] < cut+incoming_seconds*fps:
        raise ValueError("The authored window does not contain both speed-blur seam intervals")
    return {**deepcopy(raw), "kind": "speed_blur", "outgoing_vector": unit[0], "incoming_vector": unit[1],
            "outgoing_seconds": outgoing_seconds, "incoming_seconds": incoming_seconds,
            "blur_px": number(raw.get("blur_px", 14*width/720), "Seam native blur", minimum=1e-9),
            "distance_px": number(raw.get("distance_px", width*.16), "Seam native travel", minimum=1e-9),
            "outgoing_easing": "ANTICIPATE_EXIT_IN", "incoming_easing": "EXPO_OUT_SNAP"}


def seam_state(item, frame, side):
    record = item["_collage"]; seam = record.get("seam")
    if not seam or seam["kind"] != "speed_blur": return {"x": 0., "y": 0., "blur_px": 0.}
    fps, cut = record["fps"], item["cut_frame"]
    if side == "outgoing":
        u = progress(frame, cut-seam["outgoing_seconds"]*fps, cut,
                     "ANTICIPATE_EXIT_IN", record["motion"])
        displacement, blur = u*seam["distance_px"], u*seam["blur_px"]
        vector = seam["outgoing_vector"]
    elif side == "incoming":
        u = progress(frame, cut, cut+seam["incoming_seconds"]*fps,
                     "EXPO_OUT_SNAP", record["motion"])
        displacement, blur = -(1-u)*seam["distance_px"], (1-u)*seam["blur_px"]
        vector = seam["incoming_vector"]
    else: raise ValueError("Seam side must be outgoing or incoming")
    return {"x": displacement*vector[0], "y": displacement*vector[1], "blur_px": blur}


def _cover_scale(width, height, rotation, x=0, y=0, minimum=1.):
    """Scale needed to keep the entire viewport inside a rotated source plate."""
    angle = math.radians(rotation); c, s = abs(math.cos(angle)), abs(math.sin(angle))
    # Twice the absolute translation is a conservative symmetric support.
    needed = max(((width+2*abs(x))*c+(height+2*abs(y))*s)/width,
                 ((height+2*abs(y))*c+(width+2*abs(x))*s)/height)
    return max(float(minimum), needed+2/min(width, height))


def seam_world(renderer, item, shot, frame, side):
    state = seam_state(item, frame, side)
    if not any(state.values()): return world(renderer, shot, frame)
    cover = _cover_scale(renderer.width, renderer.height, 0, state["x"], state["y"])
    result = transform_plate(renderer, world(renderer, shot, frame), scale=cover, **state)
    _check_coverage(result, "Speed-blur seam plate")
    return result


def _layer(shot, name, label):
    if not isinstance(name, str) or not name:
        raise ValueError(f"{label} must name an actual layer")
    layer = next((row for row in shot["layers"] if row["id"] == name), None)
    if layer is None: raise ValueError(f"{label} is not owned by the declared shot")
    return layer


def _range(params, key, default, low=None, high=None):
    params[key] = number(params.get(key, default), key, minimum=low, maximum=high)


def prepare_scene(scene, profile=None):
    """Compile only explicitly opted-in executions; legacy scene bytes stay put."""
    if not any("execution" in row or "seam" in row or row.get("type") == "cut"
               for row in scene.get("transitions", [])): return scene
    out = deepcopy(scene); fps = float(Fraction(str(scene["fps"])))
    width, height = scene["width"], scene["height"]
    for index, item in enumerate(out["transitions"]):
        if not any(key in item for key in ("execution", "seam")) and item.get("type") != "cut": continue
        execution = item.get("execution")
        if not isinstance(execution, dict) or execution.get("name") not in EXECUTION_OPERATIONS:
            raise ValueError("A collage transition needs a known execution name")
        if set(execution)-{"name", "parameters", "sources"}: raise ValueError("Unknown collage execution fields")
        name = execution["name"]
        item["type"] = normalize_operation(item["type"], execution)
        if item["type"] not in EXECUTION_OPERATIONS[name]: raise ValueError("Execution contradicts the six transition meanings")
        if any(type(item.get(key)) is not int for key in ("start_frame", "cut_frame", "end_frame")):
            raise ValueError("Collage transition windows must use integer global frames")
        if not item["start_frame"] < item["cut_frame"] < item["end_frame"]:
            raise ValueError("Collage executions need nonempty lead-in and settlement windows")
        before, after = out["shots"][index:index+2]
        if item.get("protected_layers") and name != "match_object_transfer":
            raise ValueError("This execution does not support a crossing protected-copy hold; author a genuine unobscured reading interval")
        if item.get("anchor_transfers") and name != "match_object_transfer":
            raise ValueError("Only match_object_transfer consumes registered anchor_transfers")
        params = deepcopy(execution.get("parameters", {}))
        if not isinstance(params, dict): raise ValueError("Execution parameters must be an object")
        if name in SHOWPIECE_PARAMETERS and set(params)-SHOWPIECE_PARAMETERS[name]:
            raise ValueError(f"Unknown {name} parameters: {sorted(set(params)-SHOWPIECE_PARAMETERS[name])}")
        seam = _seam(item, fps, width)
        if name == "torn_paper_rip":
            _range(params, "duration_seconds", .44, .40, .48)
            _range(params, "distance_px", 560*width/720, 1e-9)
            _range(params, "rotation_degrees", 12, 0, 30)
            _range(params, "roughness_px", 12*width/720, 0)
            _range(params, "hero_delay_seconds", .08, .06, .10)
            safe_distance = width/2+params["roughness_px"]+height/2*abs(math.sin(math.radians(params["rotation_degrees"])))+2
            if params["distance_px"] < safe_distance:
                raise ValueError("Tear distance cannot clear the real complementary halves from the viewport")
            if item["end_frame"] < item["cut_frame"]+params["duration_seconds"]*fps:
                raise ValueError("Torn-paper window is shorter than the physical tear")
            hero = _layer(after, params.get("incoming_hero_layer"), "Tear incoming hero")
            motion = hero.get("_physical_motion", hero.get("physical_motion", {}))
            actual_start = motion.get("start_frame")
            expected = item["cut_frame"]+params["hero_delay_seconds"]*fps
            if actual_start is None or abs(actual_start-expected) > 1:
                raise ValueError("Tear incoming hero needs its real physical entrance about .08 seconds after the cut")
            if "hero_start_frame" in params and params["hero_start_frame"] != actual_start:
                raise ValueError("Resolved tear hero_start_frame differs from the real physical entrance")
            params["hero_start_frame"] = actual_start
        elif name == "portal_flythrough":
            _layer(before, params.get("portal_layer"), "Portal aperture")
            params["anchor"] = pair(params.get("anchor", [.5, .5]), "Portal anchor", normalized=True)
            _range(params, "portal_start_scale", 1, 1e-9)
            _range(params, "portal_end_scale", 5.8, 1e-9)
            _range(params, "incoming_start_scale", 1, 1e-9)
            # The nested world is the already projected incoming composition.
            # Its viewport transform must be identity at takeover, not an
            # independently guessed camera value such as upstream 1.42.
            if params["incoming_start_scale"] != 1:
                raise ValueError("Incoming-world plate coordinates already include its camera; portal takeover scale must be exactly 1")
            for key, outer in (("inner_start_scale", "portal_start_scale"), ("inner_end_scale", "portal_end_scale")):
                target = 1/params[outer]
                if key in params and abs(number(params[key], key)-target) > 1e-12:
                    raise ValueError("Portal counter-scale does not match the actual incoming-world viewport")
                params[key] = target
            if params["portal_end_scale"] <= params["portal_start_scale"]:
                raise ValueError("A portal fly-through must enlarge its real aperture")
        elif name == "silhouette_lens_wipe":
            occluder = _layer(after, params.get("layer", item.get("passing_layer")), "Incoming silhouette")
            if occluder.get("role") != "foreground": raise ValueError("Lens wipe belongs to an incoming foreground layer")
            params["layer"] = occluder["id"]; item["passing_layer"] = occluder["id"]
            direction = params.get("direction", item.get("direction", "right"))
            if direction not in {"left", "right"}: raise ValueError("Lens wipe direction must be left or right")
            params["direction"] = direction; item["direction"] = direction
            _range(params, "cover_scale", 1, 1e-9)
            _range(params, "travel_px", width*1.35, 1e-9)
            _range(params, "blur_px", 14*width/720, 0)
            source_size = occluder.get("size")
            if not isinstance(source_size, (list, tuple)) or len(source_size) != 2:
                raise ValueError("The uncropped incoming silhouette needs its real explicit source-plane size")
            from .renderer import project, projected_points
            at_cut = project(occluder, after.get("camera", {}), item["cut_frame"], width, height)
            cover_pose = {**at_cut, "x": width/2, "y": height/2, "scale": at_cut["scale"]*params["cover_scale"]}
            w, h = source_size
            bounds = projected_points([[0, 0], [w, 0], [w, h], [0, h]], cover_pose, source_size)
            required_travel = float(bounds[:, 0].max()+2 if direction == "right" else width-bounds[:, 0].min()+2)
            params["travel_px"] = max(params["travel_px"], required_travel)
            if not isinstance(params.get("incoming_role"), str) or not params["incoming_role"].strip():
                raise ValueError("Incoming silhouette needs a concrete continuing role")
            persistence = params.get("persists_until_frame")
            if type(persistence) is not int or not item["end_frame"] < persistence <= after["end_frame"]:
                raise ValueError("Incoming silhouette must persist in its world after the wipe")
        elif name == "z_rotation_sweep":
            _range(params, "degrees", 38, 1e-9, 80)
            _range(params, "overscan_px", 160*width/720, 0)
            _range(params, "blur_px", 14*width/720, 0)
            _range(params, "outgoing_scale", 1.56, 1)
            _range(params, "incoming_scale", 1.50, 1)
        else:
            from .collage_secondary import prepare_secondary
            params = prepare_secondary(name, params, item=item, before=before, after=after,
                                       fps=fps, width=width, height=height, profile=profile)
        item["_collage"] = {"name": name, "params": params, "fps": fps, "width": width, "height": height,
                            "motion": deepcopy(profile["motion"]) if profile else None,
                            "seed": int(scene.get("seed", 0))+index*1019, "seam": seam}
    return out


def resolved_execution(item):
    """Resolved plan fields to copy into the matching Shot_Design boundary.

    Rendering observations are intentionally absent: copying a compiled plan
    must never manufacture a final-frame review or an artistic pass decision.
    """
    if "_collage" not in item: raise ValueError("Resolve the actual renderer transition before writing its ledger")
    record = item["_collage"]
    result = {"execution": {"name": record["name"], "parameters": deepcopy(record["params"])}}
    if record["seam"] is not None: result["seam"] = deepcopy(record["seam"])
    return result


def _record(renderer, item, **values):
    key = item.get("id", item["from"]+"/"+item["to"])
    renderer._collage_evidence[key] = {**renderer._collage_evidence.get(key, {}),
                                      "name": item["_collage"]["name"],
                                      "from": item["from"], "to": item["to"], **values}


def _check_coverage(array, label):
    minimum = float(array[..., 3].min())
    if minimum < 1-1e-7:
        raise ValueError(f"{label} exposes empty or translucent viewport pixels (minimum alpha {minimum:.6f})")
    return minimum


def _z_states(renderer, item, frame):
    record = item["_collage"]; params = record["params"]
    start, cut, end = (item[k] for k in ("start_frame", "cut_frame", "end_frame"))
    out = progress(frame, start, cut, "ANTICIPATE_EXIT_IN", record["motion"])
    incoming = progress(frame, cut, end, "EXPO_OUT_SNAP", record["motion"])
    result = []
    for side, u, angle, preferred in (("outgoing", out, -params["degrees"]*out, 1+(params["outgoing_scale"]-1)*out),
                                      ("incoming", incoming, params["degrees"]*(1-incoming), 1+(params["incoming_scale"]-1)*(1-incoming))):
        active = u if side == "outgoing" else 1-u
        seam = seam_state(item, frame, side)
        preferred = max(preferred, 1+2*params["overscan_px"]/min(renderer.width, renderer.height)*active)
        pose = {"rotation": angle, "scale": _cover_scale(renderer.width, renderer.height, angle,
                                                          seam["x"], seam["y"], preferred),
                "x": seam["x"], "y": seam["y"], "blur_px": max(params["blur_px"]*active, seam["blur_px"])}
        # Exactly settled endpoints restore the authored full composition.
        if active == 0 and seam["x"] == seam["y"] == 0: pose["scale"] = 1.
        result.append(pose)
    return result


def _portal_state(renderer, item, frame):
    record = item["_collage"]; params = record["params"]
    takeover = item["cut_frame"]-1 if renderer.cadence.enabled else item["cut_frame"]
    # Posterized delivery reserves a real pre-cut update for complete aperture
    # coverage. Its retained exposure may not blend back to a smaller hole.
    sampled_frame = (max(takeover, frame) if renderer.cadence.enabled
                     and getattr(renderer, "_render_frame_index", frame) >= takeover else frame)
    u = progress(sampled_frame, item["start_frame"], takeover, "ANTICIPATE_EXIT_IN", record["motion"])
    outer = params["portal_start_scale"]+(params["portal_end_scale"]-params["portal_start_scale"])*u
    inner = 1/outer
    anchor = np.asarray(params["anchor"])*[renderer.width, renderer.height]
    # Outer translation grows about the declared lens centre; nesting uses
    # the exact inverse transform, not a visually guessed correction.
    return outer, inner, anchor


def _portal_mask(renderer, item, before, frame):
    from .renderer import project, warp_plane
    params = item["_collage"]["params"]
    layer = _layer(before, params["portal_layer"], "Portal aperture")
    # Hold the actual aperture pose at the source start, then move that real
    # hollow shape. A filled ellipse or alpha box does not become a portal.
    source = renderer.source(layer, item["start_frame"])
    alpha = np.asarray(source, np.float32)[..., 3]/255
    if alpha.max() == 0: raise ValueError("Portal object has no painted silhouette")
    cache_key = ("portal-hole", hashlib.sha256(source.tobytes()).hexdigest())
    cache = renderer._collage_asset_cache
    if cache_key not in cache:
        cache[cache_key] = enclosed_hole(alpha)
        while len(cache) > 4: cache.popitem(last=False)
    hole = cache[cache_key]
    if not np.any(hole): raise ValueError("Portal object has no enclosed transparent aperture")
    outer, inner, anchor = _portal_state(renderer, item, frame)
    pose = project(layer, before.get("camera", {}), item["start_frame"], renderer.width, renderer.height)
    pose = {**pose, "x": float(anchor[0]+(pose["x"]-anchor[0])*outer),
            "y": float(anchor[1]+(pose["y"]-anchor[1])*outer), "scale": pose["scale"]*outer}
    packed = np.uint8(np.rint(hole*255))
    mask_image = Image.merge("RGBa", (Image.fromarray(packed),)*4)
    warped = warp_plane(mask_image, {**pose, "opacity": 1}, renderer.size, renderer.scale)
    mask = np.zeros((renderer.size[1], renderer.size[0], 1), np.float32)
    if warped:
        plane, x, y = warped; h, w = plane.shape[:2]; mask[y:y+h, x:x+w] = plane[..., 3:4]
    ring = warp_plane(source, pose, renderer.size, renderer.scale)
    coverage = np.zeros((renderer.size[1], renderer.size[0], 4), np.float32)
    if ring:
        plane, x, y = ring; h, w = plane.shape[:2]; coverage[y:y+h, x:x+w] = plane
    return mask, coverage, outer, inner


def enclosed_hole(alpha):
    """Four-connected outside flood fill; retain only real enclosed alpha holes.

    The scan-line flood avoids one Python object per image pixel and has no
    SciPy/OpenCV dependency. Antialiased hole edges remain partial coverage.
    """
    clear = alpha < .5
    height, width = clear.shape
    outside = np.zeros_like(clear)
    stack = [(int(x), 0) for x in np.flatnonzero(clear[0])]
    stack += [(int(x), height-1) for x in np.flatnonzero(clear[-1])]
    stack += [(0, int(y)) for y in np.flatnonzero(clear[:, 0])]
    stack += [(width-1, int(y)) for y in np.flatnonzero(clear[:, -1])]
    while stack:
        x, y = stack.pop()
        if outside[y, x] or not clear[y, x]: continue
        left = x
        while left > 0 and clear[y, left-1] and not outside[y, left-1]: left -= 1
        right = x
        while right+1 < width and clear[y, right+1] and not outside[y, right+1]: right += 1
        outside[y, left:right+1] = True
        for row in (y-1, y+1):
            if not 0 <= row < height: continue
            candidates = clear[row, left:right+1] & ~outside[row, left:right+1]
            starts = np.flatnonzero(candidates & np.concatenate(([True], ~candidates[:-1])))
            stack.extend((left+int(start), row) for start in starts)
    inner = clear & ~outside
    if not np.any(inner): return np.zeros_like(alpha)
    # Include the adjacent antialiased boundary; never include exterior clear.
    mask = Image.fromarray(np.uint8(inner)*255).filter(ImageFilter.MaxFilter(3))
    return np.asarray(mask, np.float32)/255*(1-alpha)


def _silhouette_pose(renderer, item, after, frame):
    from .renderer import project
    record = item["_collage"]; p = record["params"]; layer = _layer(after, p["layer"], "Incoming silhouette")
    cut, start, end = item["cut_frame"], item["start_frame"], item["end_frame"]
    direction = 1 if p["direction"] == "right" else -1
    cut_pose = project(layer, after.get("camera", {}), cut, renderer.width, renderer.height)
    cover = {**cut_pose, "x": renderer.width/2, "y": renderer.height/2,
             "scale": cut_pose["scale"]*p["cover_scale"]}
    if frame < cut:
        u = progress(frame, start, cut, "ANTICIPATE_EXIT_IN", record["motion"])
        pose = {**cover, "x": cover["x"]-direction*p["travel_px"]*(1-u)}
    else:
        u = progress(frame, cut, end, "EXPO_OUT_SNAP", record["motion"])
        target = project(layer, after.get("camera", {}), end, renderer.width, renderer.height)
        if (target["x"]-cover["x"])*direction <= 0:
            raise ValueError("Incoming silhouette must settle on the exit side in its actual authored world")
        pose = {**cover, **{key: cover.get(key, 0)+(target.get(key, 0)-cover.get(key, 0))*u
                            for key in ("x", "y", "scale", "scale_x", "scale_y", "rotation", "rotation_x", "rotation_y", "opacity", "focus_blur")}}
        if "perspective" in cover or "perspective" in target:
            pose["perspective"] = cover.get("perspective", 1050)+(target.get("perspective", 1050)-cover.get("perspective", 1050))*u
        if "pivot" in cover or "pivot" in target:
            pose["pivot"] = [a+(b-a)*u for a,b in zip(cover.get("pivot", [.5,.5]), target.get("pivot", [.5,.5]))]
    return pose, p["blur_px"]*math.sin(math.pi*u)


def _silhouette(renderer, item, after, frame):
    from .renderer import warp_plane
    p = item["_collage"]["params"]; layer = _layer(after, p["layer"], "Incoming silhouette")
    pose, blur = _silhouette_pose(renderer, item, after, frame)
    source = renderer.source(layer, frame)
    warped = warp_plane(source, pose, renderer.size, renderer.scale)
    result = np.zeros((renderer.size[1], renderer.size[0], 4), np.float32)
    if warped:
        plane, x, y = warped; h, w = plane.shape[:2]; result[y:y+h, x:x+w] = plane
    return blur_plate(result, blur*renderer.scale), pose


def render_execution(renderer, item, before, after, frame):
    record = item["_collage"]; name, params = record["name"], record["params"]
    cut = item["cut_frame"]
    if name == "torn_paper_rip":
        # The finished snapshot is applied by finish_execution, after the
        # incoming world has itself been finished exactly once.
        return world(renderer, before if frame < cut else after, frame)
    if name == "portal_flythrough":
        # Keep the real global clock: future words/counters may not appear
        # early just because their world is visible through the aperture.
        incoming_time = frame
        incoming = world(renderer, after, incoming_time)
        mask, ring, outer, inner = _portal_mask(renderer, item, before, min(frame, cut))
        takeover = cut-1 if renderer.cadence.enabled else cut
        if frame >= takeover or (renderer.cadence.enabled and getattr(renderer, "_render_frame_index", -1) >= takeover):
            _check_coverage(np.repeat(mask, 4, axis=2), "Portal aperture at takeover")
            _record(renderer, item, effective_scale=outer*inner, outer_scale=outer, inner_scale=inner,
                    target_scale=1., aperture_min_alpha=float(mask.min()),
                    takeover_frame=takeover, cadence_pre_cut_takeover=renderer.cadence.enabled,
                    incoming_frame=incoming_time, transform_scope="Analytically collapsed exact inverse nested viewport transform; not two resampled planes")
            return incoming
        outgoing = world(renderer, before, frame, exclude=(params["portal_layer"],))
        # Open the interior at the actual window entrance instead of swapping
        # its previously transparent hole to a different picture in one frame.
        opening_end = min(cut, item["start_frame"]+3)
        mask = mask*progress(frame, item["start_frame"], opening_end, "EXPO_OUT_SNAP", record["motion"])
        result = composite(incoming*mask+outgoing*(1-mask), ring)
        _record(renderer, item, effective_scale=outer*inner, outer_scale=outer, inner_scale=inner,
                target_scale=1., incoming_frame=incoming_time)
        return result
    if name == "silhouette_lens_wipe":
        occluder, pose = _silhouette(renderer, item, after, frame)
        # A single selected world is hidden under this actual incoming-owned
        # alpha plane. No extra opaque rectangle is invented to force a pass.
        under = world(renderer, before if frame < cut else after, frame,
                      exclude=(params["layer"],) if frame >= cut else ())
        result = composite(under, occluder)
        point_key = ("silhouette-cut-proof", renderer._collage_input_fingerprint, item["from"], item["to"])
        if point_key not in renderer._collage_asset_cache:
            centre_occluder, _ = _silhouette(renderer, item, after, cut)
            renderer._collage_asset_cache[point_key] = _check_coverage(centre_occluder, "Incoming silhouette at cut")
        minimum = renderer._collage_asset_cache[point_key]
        exposure_minimum = None
        if getattr(renderer, "_render_frame_index", None) == cut:
            exposure_key = ("silhouette-cut-exposure", renderer._collage_input_fingerprint,
                            item["from"], item["to"], tuple(renderer._render_sample_times))
            if exposure_key not in renderer._collage_asset_cache:
                exposed = sum(_silhouette(renderer, item, after, time)[0]
                              for time in renderer._render_sample_times)/len(renderer._render_sample_times)
                renderer._collage_asset_cache[exposure_key] = _check_coverage(exposed, "Incoming silhouette across the actual cut exposure")
            exposure_minimum = renderer._collage_asset_cache[exposure_key]
        # Persist means real visible coverage at every authored integer frame
        # through the declared interval, not only two endpoint probes or a
        # role string. This is alpha coverage, not recognition or playback.
        cache_key = ("silhouette-persistence", renderer._collage_input_fingerprint,
                     item["from"], item["to"], params["layer"])
        if cache_key not in renderer._collage_asset_cache:
            checks = []
            for time in range(item["end_frame"], params["persists_until_frame"]):
                count = int(np.count_nonzero(layer_world(renderer, after, params["layer"], time)[..., 3] > 0))
                if count == 0:
                    raise ValueError(f"Incoming silhouette is not visible in its world after the passing transition at frame {time}")
                checks.append({"frame": time, "covered_pixels": count})
            renderer._collage_asset_cache[cache_key] = checks
            while len(renderer._collage_asset_cache) > 4: renderer._collage_asset_cache.popitem(last=False)
        checks = renderer._collage_asset_cache[cache_key]
        _record(renderer, item, cut_min_alpha=minimum, cut_delivery_exposure_min_alpha=exposure_minimum,
                cut_proof_input_fingerprint=renderer._collage_input_fingerprint, owner=after["id"],
                layer=params["layer"], incoming_role=params["incoming_role"],
                persists_until_frame=params["persists_until_frame"], pose=pose,
                persistence_alpha_checks=checks,
                persistence_input_fingerprint=renderer._collage_input_fingerprint,
                persistence_scope="Actual positive alpha at every integer frame of the declared interval; not object recognition, subframe coverage or playback")
        return result
    if name == "z_rotation_sweep":
        poses = _z_states(renderer, item, frame)
        planes = [transform_plate(renderer, world(renderer, shot, frame), **pose)
                  for shot, pose in zip((before, after), poses)]
        minima = [_check_coverage(plane, "Rotating plate corners") for plane in planes]
        if item["type"] == "foreground_match_cut": result = planes[frame >= cut]
        else:
            u = progress(frame, item["start_frame"], item["end_frame"], "WHIP_BELL_INOUT", record["motion"])
            result = planes[0]*(1-u)+planes[1]*u
        _record(renderer, item, plate_transforms=poses, minimum_alpha=minima,
                overscan_scope="Source composition enlarged by calculated viewport support, not black corner fill")
        return result
    from .collage_secondary import render_secondary
    result = render_secondary(renderer, item, before, after, frame)
    _record(renderer, item, parameters=params,
            scope="Execution rendered at actual temporal sample; no artistic acceptance inferred")
    return result


def _tear_material(renderer, item):
    """New fibres belong to the outgoing delivered sheet, including its era."""
    source = renderer.delivery_source_frame(item["cut_frame"]-1)
    profile = renderer.profile
    if profile is not None and profile.get("look_preset"):
        from .collage_looks import profile_at_frame
        profile = profile_at_frame(profile, source, scene=renderer.scene)
    settings = profile["finishing"] if profile is not None else renderer.scene.get("finishing", {})
    grade = settings.get("grade", {})
    metadata = {"source_frame": source, "chapter": profile.get("_active_chapter") if profile else None,
                "look_preset": profile.get("look_preset") if profile else None,
                "profile_sha256": profile.get("_runtime", {}).get("sha256") if profile else None,
                "numeric_grade_parameters": grade,
                "numeric_grade_sha256": hashlib.sha256(json.dumps(grade, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                "scope": "Outgoing snapshot material selected at its actual retained source frame; new fibre pigment only"}
    return profile, grade, metadata


def _tear_planes(renderer, item, snapshot, frame, *, finishing=True):
    params = item["_collage"]["params"]; cut = item["cut_frame"]
    duration = params["duration_seconds"]*item["_collage"]["fps"]
    amount = progress(frame, cut, cut+duration, "ease_in_out_cubic", item["_collage"]["motion"])
    pixels = np.asarray(snapshot.convert("RGBA"), np.float32)/255
    # The halves are strictly complementary; the first delivered frame is
    # returned directly, avoiding a needless raster reconstruction round trip.
    mask = jagged_reveal(renderer, .5, item["_collage"]["seed"], roughness_px=params["roughness_px"])
    pieces = []
    for side, selector in ((-1, mask), (1, 1-mask)):
        part = pixels*selector
        if math.floor(frame+.5) >= cut+1:
            edge = Image.fromarray(np.uint8(np.rint(selector[..., 0]*255)))
            width = max(1, round((renderer.profile["component_skin"]["line_width"] if renderer.profile else 1)*renderer.scale))
            dilated = np.asarray(edge.filter(ImageFilter.MaxFilter(2*width+1)), np.float32)/255
            fringe = np.maximum(0., dilated-selector[..., 0])[..., None]
            # Fibres are a physical extension at the torn edge, coloured from
            # the active paper role; there is no blank replacement snapshot.
            material_profile, grade, _ = _tear_material(renderer, item)
            pigment = field(renderer, "paper", profile=material_profile)
            if finishing:
                from .finishing import numeric_grade
                alpha = pigment[..., 3:4]
                rgb = np.divide(pigment[..., :3], alpha, out=np.zeros_like(pigment[..., :3]), where=alpha > 0)
                pigment[..., :3] = numeric_grade(rgb, grade)*alpha
            fibre = pigment*fringe
            part = composite(fibre, part)
        pieces.append(transform_plate(renderer, part, x=side*params["distance_px"]*amount,
                                      rotation=side*params["rotation_degrees"]*amount))
    return pieces


def finish_execution(renderer, item, image, frame, *, finishing):
    """Apply only effects whose source contract requires a delivered raster."""
    if item["_collage"]["name"] != "torn_paper_rip" or frame < item["cut_frame"]:
        return image
    snapshot, snapshot_evidence = renderer.delivered_snapshot(item["cut_frame"]-1, finishing=finishing)
    digest = hashlib.sha256(snapshot.tobytes()).hexdigest()
    if frame == item["cut_frame"]:
        _record(renderer, item, snapshot_output_frame=item["cut_frame"]-1,
                snapshot_source_frame=snapshot_evidence.get("source_frame", item["cut_frame"]-1),
                snapshot_rgb_sha256=digest, first_frame_rgb_sha256=digest,
                exact_first_frame=True, fibre_edges_visible=False,
                finish_scope="Already delivered raster reused byte-for-byte; no second grade",
                snapshot_evidence=snapshot_evidence)
        return snapshot.copy()
    base = np.asarray(image.convert("RGBA"), np.float32)/255
    accumulator = np.zeros_like(base)
    times = renderer._render_sample_times or [float(frame)]
    for time in times:
        exposure = base.copy()
        for plane in _tear_planes(renderer, item, snapshot, time, finishing=finishing): exposure = composite(exposure, plane)
        accumulator += exposure
    result = Image.fromarray(np.uint8(np.rint(np.clip(accumulator[..., :3]/len(times), 0, 1)*255)), "RGB")
    _record(renderer, item, snapshot_output_frame=item["cut_frame"]-1,
            snapshot_source_frame=snapshot_evidence.get("source_frame", item["cut_frame"]-1),
            snapshot_rgb_sha256=digest, exact_first_frame=False, fibre_edges_visible=True,
            finish_scope="Incoming world finished once; already delivered snapshot halves composited afterward",
            fibre_finishing="New outgoing-sheet paper pigment receives that outgoing profile's numeric grade once; snapshot grade/grain is retained without a second full-frame pass",
            fibre_material_profile={**_tear_material(renderer, item)[2], "numeric_grade_applied": bool(finishing)},
            snapshot_evidence=snapshot_evidence)
    return result


def exposure_controls(renderer, item, before, after, frame):
    """Native geometric probes, separate from raster-content/beauty claims."""
    name = item["_collage"]["name"]; p = item["_collage"]["params"]
    if name == "z_rotation_sweep":
        return [("z_rotation_"+str(i), plate_points(renderer, **pose))
                for i, pose in enumerate(_z_states(renderer, item, frame))]
    if name == "torn_paper_rip":
        u = progress(frame, item["cut_frame"], item["cut_frame"]+p["duration_seconds"]*item["_collage"]["fps"],
                     "ease_in_out_cubic", item["_collage"]["motion"])
        return [("torn_half_"+str(side), plate_points(renderer, x=side*p["distance_px"]*u,
                                                     rotation=side*p["rotation_degrees"]*u)) for side in (-1, 1)]
    if name == "portal_flythrough":
        from .renderer import project, projected_points
        layer = _layer(before, p["portal_layer"], "Portal aperture")
        outer, _, anchor = _portal_state(renderer, item, min(frame, item["cut_frame"]))
        pose = project(layer, before.get("camera", {}), item["start_frame"], renderer.width, renderer.height)
        pose = {**pose, "x": float(anchor[0]+(pose["x"]-anchor[0])*outer),
                "y": float(anchor[1]+(pose["y"]-anchor[1])*outer), "scale": pose["scale"]*outer}
        w, h = layer.get("size", (renderer.width, renderer.height))
        return [("portal_plane", projected_points([[0, 0], [w, 0], [w, h], [0, h]], pose, (w, h)))]
    if name == "silhouette_lens_wipe":
        from .renderer import projected_points
        layer = _layer(after, p["layer"], "Incoming silhouette")
        pose, _ = _silhouette_pose(renderer, item, after, frame)
        w, h = layer.get("size", (renderer.width, renderer.height))
        return [("incoming_silhouette", projected_points([[0, 0], [w, 0], [w, h], [0, h]], pose, (w, h)))]
    from .collage_secondary import exposure_controls as secondary_controls
    return secondary_controls(renderer, item, before, after, frame)
