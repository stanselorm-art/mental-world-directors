"""Deterministic physical collage motion, shared by native and HTML plates.

Adapted motion recipes and named concepts from 99phx/documentary-collage-motion,
commit c2c32f4f26680fad736008cfea066403c24473c7:
skills/documentary-collage-motion/references/01-motion-and-easing.md,
skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md,
skills/documentary-collage-motion/SKILL.md and rules/AGENTS.md.
Copyright (c) 2026 Paul Dantas. MIT; retained notice:
third_party/documentary-collage-motion/LICENSE.

This is a Python/Pillow implementation, not a GSAP or hosted-app dependency.
Time is always an absolute frame. Settle/contact frames are inclusive instants;
shot/export ends remain exclusive. The only discrete clocks are visibility,
the three contact-shake frames and explicit sheet/pose swaps. All geometry is
evaluated at the actual continuous exposure time, independent of render order.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageOps

from .easing import ease

PRESETS = frozenset({"rise_snap", "heavy_drop", "perspective_toss", "mask_reveal",
                     "hand_follow_path", "stopmotion_bg_swap", "stamp_pop"})
MOTION_FIELDS = frozenset({"physical_motion", "idle_motion", "puppet", "pivot"})
RESIDUAL_KINDS = frozenset({"push_in", "pull_out", "lateral", "micro_rotation", "expand", "dramatic_hold"})
DEFAULT_SECONDS = {"rise_snap": .30, "heavy_drop": .48, "perspective_toss": .36,
                   "mask_reveal": .34, "hand_follow_path": 1.06,
                   "stopmotion_bg_swap": 1.20, "stamp_pop": .32}
CURVE_DESCRIPTIONS = {
    "rise_snap": {"entry":"power4.out: 1-(1-t)^4"},
    "heavy_drop": {"entry":"power3.in: t^3","rebound":"power2.out: 1-(1-t)^2","settle":"piecewise quadratic bounce.out"},
    "perspective_toss": {"entry":"power4.out: 1-(1-t)^4"},
    "mask_reveal": {"entry":"expo.out: 1-2^(-10*t), with exact 0 and 1 endpoints"},
    "hand_follow_path": {"entry":"authored path_easing, default ease_in_out_cubic; one arc-length progress"},
    "stopmotion_bg_swap": {"entry":"steps(1) at exact authored swap frames"},
    "stamp_pop": {"entry":"back.out(s): 1+(s+1)*(t-1)^3+s*(t-1)^2; s limited by profile overshoot"},
}
PARAMETERS = {
    "rise_snap": {"offset_y", "rotation_from", "rotation_to", "scale_from"},
    "heavy_drop": {"offset_y", "rotation_from", "rotation_contact", "rotation_rebound",
                   "rotation_to", "scale_from", "rebound_y", "shake_px", "rebound_peak_frame"},
    "perspective_toss": {"offset_x", "offset_y", "rotation_x", "rotation_y", "rotation_from",
                         "rotation_to", "scale_from", "perspective"},
    "mask_reveal": {"direction", "brush_edge", "edge_px"},
    "hand_follow_path": {"points", "path", "nib", "hand_size", "stroke_role", "stroke_width",
                         "wrist_degrees", "wrist_rotation", "path_easing"},
    "stopmotion_bg_swap": {"sheets", "interval_seconds", "swap_frames"},
    "stamp_pop": {"scale_from", "back_strength"},
}


def number(value, label, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    if positive and value <= 0:
        raise ValueError(f"{label} must be positive")
    return float(value)


def frame_number(value, label):
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a nonnegative global integer frame")
    return value


def seconds_frames(seconds, fps):
    """Positive durations rounded half up, never Python's ties-to-even."""
    value = Fraction(str(seconds)) * Fraction(str(fps))
    if value <= 0: raise ValueError("Motion duration must be positive")
    return max(1, (2*value.numerator + value.denominator)//(2*value.denominator))


def cue_frame(frame):
    return math.floor(float(frame)+.5)


def preset_weights(profile):
    """Documented art-direction weights, derived only from the profile."""
    weights = {name: 1. for name in sorted(PRESETS)}
    archetypes = (profile or {}).get("brand", {}).get("archetypes", [])
    primary = archetypes[0] if archetypes else None
    if primary in {"Ruler", "Hero"}:
        weights.update(heavy_drop=5., mask_reveal=4., stamp_pop=.5, perspective_toss=.5)
    elif primary in {"Jester", "Outlaw"}:
        weights.update(stamp_pop=5., perspective_toss=4., heavy_drop=2.)
    elif primary in {"Sage", "Caregiver"}:
        weights.update(hand_follow_path=6., mask_reveal=3., rise_snap=2.)
    elif primary in {"Magician", "Creator"}:
        weights.update(perspective_toss=4., hand_follow_path=3., mask_reveal=3.)
    elif primary in {"Explorer", "Everyman", "Lover", "Innocent"}:
        weights.update(rise_snap=4., mask_reveal=3., stopmotion_bg_swap=2.)
    return weights


def select_preset(profile, *, seed=0, identity="", eligible=None):
    weights = preset_weights(profile)
    choices = sorted(PRESETS if eligible is None else eligible)
    if not choices or any(name not in PRESETS for name in choices):
        raise ValueError("Preset selection needs known eligible physical presets")
    value = int.from_bytes(hashlib.sha256(f"{seed}|{identity}".encode()).digest()[:8], "big")/2**64
    target = value*sum(weights[name] for name in choices)
    for name in choices:
        target -= weights[name]
        if target < 0: return name
    return choices[-1]


def profile_motion_context(profile):
    """A small serializable binding; no brand-specific literal styling."""
    if profile is None: return {}
    return {"motion": deepcopy(profile["motion"]), "sound": deepcopy(profile["sound"]),
            "palette": deepcopy(profile["palette"]), "textures": deepcopy(profile["textures"]),
            "line_width": profile["component_skin"]["line_width"],
            "brand": {"archetypes": deepcopy(profile["brand"].get("archetypes", []))}}


def _pair(value, label, *, normalized=False):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label} needs two coordinates")
    result = [number(item, label) for item in value]
    if normalized and any(not 0 <= item <= 1 for item in result):
        raise ValueError(f"{label} coordinates must lie in [0,1]")
    return result


def _local_path(value):
    if not isinstance(value, str) or not value.strip() or "://" in value:
        raise ValueError("Physical motion assets must be local paths")
    return value


def motion_assets(layer):
    raw = layer.get("physical_motion", {})
    if not isinstance(raw, dict): raise ValueError("physical_motion must be an object")
    params = raw.get("parameters", {})
    if not isinstance(params, dict): raise ValueError("Physical motion parameters must be an object")
    return [_local_path(value) for value in params.get("sheets", [])]


def _paths(params, size):
    from .components import parse_svg_path
    if ("points" in params) == ("path" in params):
        raise ValueError("hand_follow_path needs exactly one points array or SVG path")
    if "path" in params:
        paths = parse_svg_path(params["path"], samples_per_curve=64)
    else:
        values = params["points"]
        if not isinstance(values, list) or len(values) < 2:
            raise ValueError("A handwriting path needs at least two points")
        paths = [[_pair(value, "Path point") for value in values]]
    if not sum(math.dist(a,b) for line in paths for a,b in zip(line,line[1:])) > 0:
        raise ValueError("Handwriting path must have a positive length")
    # An SVG move command carries no path length. A disconnected second
    # subpath would teleport a visible nib and cannot have a finite exposure.
    # Pen lifts are separate authored stroke intervals, never an invented line
    # joining two unrelated glyph outlines.
    if any(math.dist(a[-1],b[0])>1e-8 for a,b in zip(paths,paths[1:])):
        raise ValueError("Handwriting needs one continuous stroke; author disconnected pen lifts as separate timed strokes")
    if any(not 0 <= x <= size[0] or not 0 <= y <= size[1] for line in paths for x,y in line):
        raise ValueError("Handwriting path coordinates must fit the source plane")
    return paths


def prepare_layer(layer, *, fps, width, height, shot_start, shot_end, profile=None, seed=0):
    """Validate and resolve one optional motion record without mutating input."""
    if not any(key in layer for key in MOTION_FIELDS): return layer
    try:fps=Fraction(str(fps))
    except (ValueError,ZeroDivisionError) as exc:raise ValueError("Physical FPS must be a positive rational number") from exc
    if fps<=0:raise ValueError("Physical FPS must be positive")
    out = deepcopy(layer)
    context = profile_motion_context(profile) if profile is not None else deepcopy(layer.get("_physical_profile", layer.get("_physical_context",{}).get("profile",{})))
    motion = context.get("motion", layer.get("_profile_motion", {}))
    speed = number(motion.get("speed", 1), "Profile motion speed", positive=True)
    overshoot = number(motion.get("overshoot", .12), "Profile motion overshoot")
    if overshoot < 0: raise ValueError("Motion overshoot cannot be negative")
    out["_physical_context"] = {"fps": str(Fraction(str(fps))), "width": width, "height": height,
                                  "shot_start": shot_start, "shot_end": shot_end,
                                  "speed": speed, "overshoot": overshoot, "profile": context}
    if "pivot" in out: out["pivot"] = _pair(out["pivot"], "Pivot", normalized=True)
    if "idle_motion" in out:
        idle = out["idle_motion"]
        if not isinstance(idle, dict) or set(idle)-{"kind", "amplitude", "period_frames", "start_frame"}:
            raise ValueError("idle_motion needs kind/amplitude/period_frames/start_frame")
        if layer.get("kind") == "text" or layer.get("component",layer.get("type")) in {"newspaper_headline", "chapter_card", "title_sting"}:
            raise ValueError("Idle float must never be applied to a headline or text plane")
        if idle.get("kind") not in {"rotation", "y"}: raise ValueError("Idle kind must be rotation or y")
        idle["amplitude"] = number(idle.get("amplitude", 3 if idle["kind"] == "rotation" else 6), "Idle amplitude", positive=True)
        if idle["amplitude"] > (3 if idle["kind"] == "rotation" else 6):
            raise ValueError("Idle amplitude exceeds the physical craft range")
        idle["period_frames"] = frame_number(idle.get("period_frames", seconds_frames(min(1.8,max(1.2,1.5/speed)), fps)), "Idle period")
        seconds = idle["period_frames"]/float(fps)
        if not 1.2-1/float(fps) <= seconds <= 1.8+1/float(fps): raise ValueError("Idle period must be 1.2–1.8 seconds")
        idle["start_frame"] = frame_number(idle.get("start_frame", shot_start), "Idle start")
    if "puppet" in out:
        puppet = out["puppet"]
        if not isinstance(puppet, dict) or set(puppet)-{"part", "amplitude_degrees", "period_frames", "start_frame"}:
            raise ValueError("Puppet needs part/amplitude_degrees/period_frames/start_frame")
        if "pivot" not in out or puppet.get("part") not in {"head", "torso", "arm", "prop"}:
            raise ValueError("A puppet part needs an explicit joint pivot and head/torso/arm/prop role")
        if layer.get("kind") == "text": raise ValueError("Text cannot be a puppet part")
        puppet["amplitude_degrees"] = number(puppet.get("amplitude_degrees", 4+4*min(1.,overshoot/.25)), "Puppet amplitude")
        if not 4 <= puppet["amplitude_degrees"] <= 8: raise ValueError("Puppet micro-rotation must be 4–8 degrees")
        puppet["period_frames"] = frame_number(puppet.get("period_frames", seconds_frames(1.5, fps)), "Puppet period")
        if puppet["period_frames"] < 2: raise ValueError("Puppet period needs two frames")
        puppet["start_frame"] = frame_number(puppet.get("start_frame", shot_start), "Puppet start")
    if "physical_motion" not in out: return out
    raw = out["physical_motion"]
    if not isinstance(raw, dict) or set(raw)-{"preset", "start_frame", "settle_frame", "contact_frame", "parameters", "residual"}:
        raise ValueError("Unknown physical_motion fields")
    preset = raw.get("preset")
    params = deepcopy(raw.get("parameters", {}))
    if not isinstance(params, dict): raise ValueError("Physical motion parameters must be an object")
    if preset == "auto":
        eligible = set(PRESETS)-{"hand_follow_path", "stopmotion_bg_swap"}
        # Auto choices cannot guess missing handwriting/sheet assets. Explicit
        # params still have to be valid for the selected physical operation.
        preset = select_preset(context, seed=seed, identity=layer.get("id", ""), eligible=eligible)
    if preset not in PRESETS: raise ValueError("Unknown physical entrance preset")
    if set(params)-PARAMETERS[preset]: raise ValueError(f"Unknown {preset} parameters: {sorted(set(params)-PARAMETERS[preset])}")
    start = frame_number(raw.get("start_frame", shot_start), "Physical start")
    settle = frame_number(raw.get("settle_frame", start+seconds_frames(DEFAULT_SECONDS[preset], fps)), "Physical settle")
    if not shot_start <= start < settle < shot_end:
        raise ValueError("Physical entrance start/settle must fit the shot's global half-open interval")
    record = {"preset": preset, "requested_preset": raw["preset"], "start_frame": start, "settle_frame": settle,
              "parameters": params, "preset_weights": preset_weights(context),
              "coordinate_reference": [720, 1280], "short_edge_scale": min(width, height)/720,
              "speed": speed, "overshoot": overshoot, "profile_sound": deepcopy(context.get("sound", {})),
              "curves":{**CURVE_DESCRIPTIONS[preset],"time_warp":"speed*t/(1+(speed-1)*t), preserving fixed endpoints",
                        "residual":"NEVER_DEAD_DRIFT (linear)"}}
    for name, value in params.items():
        if name not in {"direction", "brush_edge", "points", "path", "nib", "hand_size", "stroke_role", "path_easing", "sheets", "swap_frames"}:
            number(value, f"{preset}.{name}")
    if "scale_from" in params and params["scale_from"] <= 0: raise ValueError("Entrance scale must be positive")
    if preset != "heavy_drop" and "contact_frame" in raw: raise ValueError("Only heavy_drop has contact_frame")
    if preset == "heavy_drop":
        contact = frame_number(raw.get("contact_frame", start+seconds_frames(.28, fps)), "Drop contact")
        peak = frame_number(params.get("rebound_peak_frame", contact+seconds_frames(.08, fps)), "Drop rebound peak")
        if not start < contact < peak < settle: raise ValueError("Drop needs start < contact < rebound peak < settle")
        amplitude = params.get("shake_px", 13.)
        if not 8 <= amplitude <= 14: raise ValueError("Contact camera shake must be 8–14 reference pixels")
        record.update(contact_frame=contact, rebound_peak_frame=peak, shake_px=float(amplitude))
        record["curves"]["rebound_strength"] = min(1.,overshoot/.12)
    if preset == "perspective_toss":
        for field, default in (("rotation_x",24), ("rotation_y",56)):
            if abs(params.get(field,default)) >= 85: raise ValueError("A toss must remain on the visible side of its projective plane")
        number(params.get("perspective",1050), "Perspective", positive=True)
    if preset == "mask_reveal":
        if params.get("direction", "right") not in {"left", "right", "up", "down"}: raise ValueError("Mask direction must be left/right/up/down")
        if type(params.get("brush_edge", False)) is not bool: raise ValueError("brush_edge must be boolean")
        if params.get("edge_px", 3) < 0: raise ValueError("Mask edge size cannot be negative")
    if preset == "stamp_pop" and not 0 <= params.get("back_strength",1.8) <= 3:
        raise ValueError("Stamp back_strength must lie in [0,3]")
    if preset == "stamp_pop":record["curves"]["back_strength"] = params.get("back_strength",1.8)*min(1.,overshoot/.12)
    if preset == "hand_follow_path":
        if layer.get("kind") != "image": raise ValueError("hand_follow_path requires a local hand image layer")
        size = layer.get("size")
        if not isinstance(size,(list,tuple)) or len(size)!=2: raise ValueError("Hand path needs an explicit source-plane size")
        params["nib"] = _pair(params.get("nib"), "Calibrated pen nib", normalized=True)
        hand_size = params.get("hand_size")
        if not isinstance(hand_size,(list,tuple)) or len(hand_size)!=2 or any(type(v)is not int or v<=0 for v in hand_size):
            raise ValueError("Hand path needs positive integer hand_size")
        if math.prod(hand_size) > 64_000_000: raise ValueError("Hand image is too large")
        record["paths"] = _paths(params, size)
        ease(params.get("path_easing", "ease_in_out_cubic"), .5)
        record["curves"]["path_easing"] = params.get("path_easing","ease_in_out_cubic")
        if abs(params.get("wrist_degrees", 5)) > 5: raise ValueError("Wrist wobble is bounded to five degrees")
        if "stroke_width" in params and params["stroke_width"] <= 0: raise ValueError("Stroke width must be positive")
        role = params.get("stroke_role", "primary_accent")
        if context and role not in context.get("palette", {}): raise ValueError("Handwriting stroke must select a profile palette role")
    if preset == "stopmotion_bg_swap":
        if layer.get("role") != "background" or layer.get("kind") != "image":
            raise ValueError("Sheet swaps belong to an image background layer")
        sheets = params.get("sheets")
        if not isinstance(sheets,list) or len(sheets)!=4 or len(set(sheets))!=4:
            raise ValueError("Stop-motion needs four distinct local sheet paths")
        params["sheets"] = [_local_path(value) for value in sheets]
        interval = params.get("interval_seconds", .4)
        if not .36 <= interval <= .44: raise ValueError("Sheet interval must be .36–.44 seconds")
        swaps = params.get("swap_frames", [start+seconds_frames(interval*i,fps) for i in (1,2,3)])
        if not isinstance(swaps,list) or len(swaps)!=3: raise ValueError("Four sheets need three swap frames")
        swaps = [frame_number(value,"Sheet swap") for value in swaps]
        if not start < swaps[0] < swaps[1] < swaps[2] < shot_end: raise ValueError("Sheet swaps must be ordered inside the shot")
        if any(not .36-1/float(fps) <= (b-a)/float(fps) <= .44+1/float(fps) for a,b in zip([start,*swaps],swaps)):
            raise ValueError("Every sheet swap must use the .36–.44 second cadence")
        record["swap_frames"] = swaps
        if "settle_frame" in raw and settle!=swaps[-1]:
            raise ValueError("An explicit sheet settle_frame must equal the final swap frame")
        record["settle_frame"] = settle = swaps[-1]
    residual = deepcopy(raw.get("residual", {"kind":"push_in", "end_frame":shot_end-1}))
    if not isinstance(residual,dict) or set(residual)-{"kind","amount","end_frame","reason"} or residual.get("kind") not in RESIDUAL_KINDS:
        raise ValueError("Unknown residual motion; deliberate holds need dramatic_hold and reason")
    residual["end_frame"] = frame_number(residual.get("end_frame",shot_end-1),"Residual end")
    if not settle <= residual["end_frame"] < shot_end: raise ValueError("Residual end must lie between settle and the last shot frame")
    if residual["kind"] == "dramatic_hold":
        if not isinstance(residual.get("reason"),str) or not residual["reason"].strip():
            raise ValueError("A dramatic hold needs its authored reason")
        if "amount" in residual: raise ValueError("A dramatic hold has no movement amount")
    elif "reason" in residual: raise ValueError("Only a deliberate dramatic hold has a hold reason")
    if "amount" in residual: number(residual["amount"],"Residual amount")
    if residual["kind"] in {"push_in","pull_out","expand"} and "amount" in residual and not 0 < residual["amount"] <= .25:
        raise ValueError("Residual scale amount must be positive and at most .25")
    if residual["kind"] in {"lateral","micro_rotation"} and residual.get("amount",1)==0:
        raise ValueError("Zero motion needs an explicit dramatic_hold reason")
    record["residual"] = residual
    if residual["kind"]!="dramatic_hold":
        defaults={"push_in":.06,"pull_out":.06,"expand":.06,"lateral":16.,"micro_rotation":.6}
        residual["resolved_amount"]=residual.get("amount",defaults[residual["kind"]]*speed)
    if residual["kind"]=="dramatic_hold":record["curves"]["residual"]="Deliberate static hold: "+residual["reason"]
    out["_physical_motion"] = record
    return out


def _time_progress(frame, start, end, speed=1):
    t = min(1., max(0., (float(frame)-start)/(end-start)))
    return speed*t/(1+(speed-1)*t)


def _bounce(t):
    # Robert Penner's familiar normalized bounce, written directly; no runtime
    # engine dependency. Profile overshoot=0 disables this rebound entirely.
    n, d = 7.5625, 2.75
    if t < 1/d: return n*t*t
    if t < 2/d: t-=1.5/d; return n*t*t+.75
    if t < 2.5/d: t-=2.25/d; return n*t*t+.9375
    t-=2.625/d
    return n*t*t+.984375


def hand_path_state(record, frame):
    """One arc-length progress controls both the visible stroke and exact nib."""
    from .components import partial_route
    params = record["parameters"]
    t = _time_progress(frame,record["start_frame"],record["settle_frame"],record["speed"])
    progress = ease(params.get("path_easing","ease_in_out_cubic"),t)
    visible = partial_route(record["paths"],progress)
    point = visible[-1][-1] if visible else record["paths"][0][0]
    angle = params.get("wrist_rotation",-5)+math.sin(progress*math.tau)*params.get("wrist_degrees",5)
    return {"progress":progress,"paths":visible,"nib_point":list(point),"rotation":angle}


def hand_transform(record,frame):
    state=hand_path_state(record,frame)
    return {"x":state["nib_point"][0],"y":state["nib_point"][1],"scale":1.,"scale_x":1.,"scale_y":1.,
            "rotation":state["rotation"],"opacity":float(cue_frame(frame)>=record["start_frame"]),
            "pivot":record["parameters"]["nib"]}


def raster_motion_points(layer,frame):
    """Internal hand corners/nib for exposure bounds, without rendering pixels."""
    record=layer.get("_physical_motion")
    if not record or record["preset"]!="hand_follow_path":return None
    transform=hand_transform(record,frame)
    if not transform["opacity"]:return None
    w,h=record["parameters"]["hand_size"]
    points=np.array([[0,0],[w,0],[w,h],[0,h],[w*transform["pivot"][0],h*transform["pivot"][1]]],np.float64)
    points-=np.array([w*transform["pivot"][0],h*transform["pivot"][1]])
    angle=math.radians(transform["rotation"]);c,s=math.cos(angle),math.sin(angle)
    return points@np.array([[c,s],[-s,c]])+np.array([transform["x"],transform["y"]])


def evaluate_motion(layer, frame, width=None, height=None, fps=None):
    """Return additive pose and multiplicative scale/visibility at any time."""
    context = layer.get("_physical_context", {})
    width, height = width or context.get("width",720), height or context.get("height",1280)
    unit = min(width,height)/720
    pose = {"x":0.,"y":0.,"rotation":0.,"rotation_x":0.,"rotation_y":0.,"scale":1.,"opacity":1.}
    if "pivot" in layer: pose["pivot"] = list(layer["pivot"])
    record = layer.get("_physical_motion")
    if record:
        preset, p = record["preset"], record["parameters"]
        start, settle = record["start_frame"], record["settle_frame"]
        t = _time_progress(frame,start,settle,record["speed"])
        u = 1-(1-t)**4
        pose["opacity"] = float(cue_frame(frame)>=start)
        if preset == "rise_snap":
            pose.update(y=p.get("offset_y",480)*unit*(1-u),
                        rotation=p.get("rotation_from",10)*(1-u)+p.get("rotation_to",-2)*u,
                        scale=p.get("scale_from",1.12)*(1-u)+u)
        elif preset == "heavy_drop":
            contact, peak = record["contact_frame"],record["rebound_peak_frame"]
            rebound_strength = min(1.,record["overshoot"]/.12)
            if frame <= contact:
                u = _time_progress(frame,start,contact,record["speed"])**3
                pose.update(y=p.get("offset_y",-760)*unit*(1-u),
                            rotation=p.get("rotation_from",-12)*(1-u)+p.get("rotation_contact",-1.5)*u,
                            scale=p.get("scale_from",1.18)*(1-u)+u)
            elif frame < peak:
                u = 1-(1-_time_progress(frame,contact,peak,record["speed"]))**2
                pose.update(y=p.get("rebound_y",-22)*unit*u*rebound_strength,
                            rotation=p.get("rotation_contact",-1.5)+(p.get("rotation_rebound",1.2)-p.get("rotation_contact",-1.5))*u*rebound_strength)
            else:
                u = _bounce(_time_progress(frame,peak,settle,record["speed"]))
                pose.update(y=p.get("rebound_y",-22)*unit*(1-u)*rebound_strength,
                            rotation=p.get("rotation_contact",-1.5)*(1-rebound_strength)+(p.get("rotation_rebound",1.2)*(1-u)+p.get("rotation_to",-1.2)*u)*rebound_strength)
        elif preset == "perspective_toss":
            pose.update(x=p.get("offset_x",-340)*unit*(1-u),y=p.get("offset_y",-160)*unit*(1-u),
                        rotation_x=p.get("rotation_x",24)*(1-u),rotation_y=p.get("rotation_y",56)*(1-u),
                        rotation=p.get("rotation_from",-18)*(1-u)+p.get("rotation_to",-4)*u,
                        scale=p.get("scale_from",1.44)*(1-u)+u,perspective=p.get("perspective",1050)*unit)
        elif preset == "stamp_pop":
            strength = p.get("back_strength",1.8)*min(1.,record["overshoot"]/.12)
            u = t if t in (0.,1.) else 1+(strength+1)*(t-1)**3+strength*(t-1)**2
            pose["scale"] = p.get("scale_from",1.7)*(1-u)+u
        residual = record["residual"]
        if frame > settle and residual["kind"] != "dramatic_hold" and residual["end_frame"] > settle:
            r = min(1.,(float(frame)-settle)/(residual["end_frame"]-settle))
            kind = residual["kind"]
            amount=residual["resolved_amount"]
            if kind in {"push_in","expand"}: pose["scale"] *= 1+amount*r
            elif kind == "pull_out": pose["scale"] *= 1-amount*r
            elif kind == "lateral": pose["x"] += amount*unit*r
            elif kind == "micro_rotation": pose["rotation"] += amount*r
    for name in ("idle_motion","puppet"):
        item = layer.get(name)
        if not item: continue
        if frame < item["start_frame"]: continue
        wave = math.sin((float(frame)-item["start_frame"])*math.tau/item["period_frames"])
        if name=="puppet": pose["rotation"] += item["amplitude_degrees"]*wave
        elif item["kind"]=="rotation": pose["rotation"] += item["amplitude"]*wave
        else: pose["y"] += item["amplitude"]*unit*wave
    return pose


def shake_offset(camera, frame):
    """Three discrete delivery-frame positions, shared by the whole camera."""
    x,y=0.,0.
    for record in camera.get("_physical_shakes",[]):
        index=cue_frame(frame)-record["contact_frame"]
        if 0<=index<3:
            dx,dy=((-5/13,1),(6/13,-8/13),(-2/13,4/13))[index]
            x+=dx*record["amplitude"];y+=dy*record["amplitude"]
    return x,y


def events_for_layer(layer):
    record=layer.get("_physical_motion")
    if not record:return []
    name,start,settle=record["preset"],record["start_frame"],record["settle_frame"]
    bases={"rise_snap":("soft_whoosh",max(0,start-2),settle+1),"heavy_drop":("impact",record.get("contact_frame",start),record.get("contact_frame",start)+1),
           "perspective_toss":("paper_swoosh",start,settle+1),"mask_reveal":("brush_stroke",start,settle+1),
           "hand_follow_path":("pen_scratch",start,settle+1),"stamp_pop":("stamp_slam",start,start+1)}
    rows=[("paper_rustle",frame,frame+1) for frame in record["swap_frames"]] if name=="stopmotion_bg_swap" else [bases[name]]
    result=[{"id":f"{layer.get('id','layer')}:{name}:{i}","target":layer.get("id","layer"),"preset":name,
             "family":family,"start_frame":first,"end_frame":last,"sync_frame":first,
             "profile_sound":deepcopy(record["profile_sound"]),
             "scope":"Authored physical timing; a later sound stage must render and measure the actual PCM"}
            for i,(family,first,last) in enumerate(rows)]
    if name=="rise_snap":
        result[0].update(peak_speed_frame=start,arrival_frame=settle,requested_sync_frame=start-2,
                         timing_rule="Whoosh anticipates entrance peak speed by two frames; negative pre-roll is clamped to film frame zero",
                         preroll_clamped=start<2)
    return result


def prepare_scene(scene, profile=None):
    if not any(any(key in layer for key in MOTION_FIELDS) for shot in scene.get("shots",[]) for layer in shot.get("layers",[])):
        return scene
    out=deepcopy(scene);events=[]
    for shot in out["shots"]:
        shakes=[]
        for index,layer in enumerate(shot["layers"]):
            layer=prepare_layer(layer,fps=out.get("fps",30),width=out["width"],height=out["height"],
                                shot_start=shot["start_frame"],shot_end=shot["end_frame"],profile=profile,seed=out.get("seed",0))
            shot["layers"][index]=layer
            for event in events_for_layer(layer):events.append({**event,"shot_id":shot["id"],"id":shot["id"]+":"+event["id"]})
            record=layer.get("_physical_motion")
            if record and record["preset"]=="heavy_drop":
                shakes.append({"layer_id":layer["id"],"contact_frame":record["contact_frame"],
                               "amplitude":record["shake_px"]*record["short_edge_scale"]})
        if shakes:shot.setdefault("camera",{})["_physical_shakes"]=shakes
    out["_physical_events"]=events
    return out


def raster_phase(layer, frame):
    """None for geometry-only motion; otherwise an exact cache classification."""
    record=layer.get("_physical_motion")
    if not record:return None
    preset=record["preset"]
    if preset=="stopmotion_bg_swap":
        index=sum(cue_frame(frame)>=value for value in record["swap_frames"])
        return False,f"physical_sheet_{index}"
    if preset not in {"mask_reveal","hand_follow_path"}:return None
    if frame<=record["start_frame"]:return False,"physical_before"
    if frame>=record["settle_frame"]:return False,"physical_after"
    return True,"physical_active"


def source_image_spec(layer, frame):
    """Select local source/size before decoding, without rewriting the layer."""
    record=layer.get("_physical_motion")
    if record and record["preset"]=="stopmotion_bg_swap":
        index=sum(cue_frame(frame)>=value for value in record["swap_frames"])
        return record["parameters"]["sheets"][index],layer.get("size")
    if record and record["preset"]=="hand_follow_path":
        return layer["path"],record["parameters"]["hand_size"]
    return layer["path"],layer.get("size")


def verify_sheet_sources(layer, asset_root):
    """Reject renamed/metadata-only duplicate sheets using delivered source RGBa."""
    record=layer.get("_physical_motion")
    if not record or record["preset"]!="stopmotion_bg_swap":return
    from .renderer import open_local_image,associated_image,premultiply
    records=[]
    for value in record["parameters"]["sheets"]:
        path=(Path(asset_root)/value).resolve()
        image=open_local_image(path,layer.get("size"))
        if "size" in layer:
            size=tuple(layer["size"]);fit=layer.get("fit","contain")
            if fit=="cover":image=ImageOps.fit(image,size,method=Image.Resampling.LANCZOS)
            elif fit=="stretch":image=image.resize(size,Image.Resampling.LANCZOS)
            elif fit=="contain":
                part=ImageOps.contain(image,size,Image.Resampling.LANCZOS);image=Image.new("RGBA",size)
                image.alpha_composite(part,((size[0]-part.width)//2,(size[1]-part.height)//2))
            else:raise ValueError("Image fit must be contain, cover or stretch")
        packed=associated_image(premultiply(image))
        records.append({"path":str(path),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                        "visible_pixels_sha256":hashlib.sha256(packed.tobytes()).hexdigest(),"size":list(packed.size)})
    if len({(tuple(row["size"]),row["visible_pixels_sha256"]) for row in records})!=4:
        raise ValueError("Stop-motion sheets must have four distinct decoded visible pixel images; different paths alone are insufficient")
    record["verified_sheet_sources"]=records


def apply_raster_motion(image, layer, frame):
    """Real alpha reveal or common-path ink+hand pixels on a native plane."""
    record=layer.get("_physical_motion")
    if not record:return image
    preset,p=record["preset"],record["parameters"]
    metadata=dict(image.info)
    if preset=="mask_reveal":
        t=_time_progress(frame,record["start_frame"],record["settle_frame"],record["speed"])
        progress=0. if t==0 else 1. if t==1 else 1-2**(-10*t)
        y,x=np.mgrid[:image.height,:image.width]
        direction=p.get("direction","right")
        axis=(x+.5)/image.width if direction in {"right","left"} else (y+.5)/image.height
        if direction in {"left","up"}:axis=1-axis
        if p.get("brush_edge",False) and 0<progress<1:
            across=y if direction in {"right","left"} else x
            span=image.width if direction in {"right","left"} else image.height
            material=layer.get("_physical_context",{}).get("profile",{}).get("textures",{})
            rough=p.get("edge_px",3)*record["short_edge_scale"]*(material.get("strength",.035)/.035)
            seed=layer.get("seed",0)
            axis=axis+(np.sin(across*.37+seed)+.4*np.sin(across*.91+seed*.7))*rough/span
        mask=Image.fromarray(np.uint8(axis<=progress)*255,"L")
        image=image.copy();image.putalpha(ImageChops.multiply(image.getchannel("A"),mask))
        metadata["physical_raster"]={"preset":preset,"progress":progress,"direction":direction}
    elif preset=="hand_follow_path":
        from .renderer import warp_plane, premultiply, unpremultiply, composite
        state=hand_path_state(record,frame)
        size=tuple(layer["size"]);stroke=Image.new("RGBA",size)
        profile=layer.get("_physical_context",{}).get("profile",{})
        palette=profile.get("palette",{})
        role=p.get("stroke_role","primary_accent")
        color=palette.get(role,layer.get("stroke"))
        if color is None:raise ValueError("Handwriting requires a bound profile palette or an explicit unbranded stroke color")
        width=max(1,round(profile.get("line_width",p.get("stroke_width",2))*record["short_edge_scale"]))
        draw=ImageDraw.Draw(stroke)
        for line in state["paths"]:draw.line([tuple(point) for point in line],fill=color,width=width,joint="curve")
        transform=hand_transform(record,frame)
        canvas=premultiply(stroke)
        warped=warp_plane(premultiply(image),transform,size)
        if warped:
            plane,x,y=warped;h,w=plane.shape[:2]
            canvas[y:y+h,x:x+w]=composite(canvas[y:y+h,x:x+w],plane)
        image=unpremultiply(canvas)
        metadata["physical_raster"]={"preset":preset,"progress":state["progress"],"nib_point":state["nib_point"],
                                     "stroke_endpoint":state["nib_point"],"hand_transform":transform,
                                     "path_sampling":"64 segments per authored SVG curve; shared arc-length polyline for stroke and nib"}
    elif preset=="stopmotion_bg_swap":
        index=sum(cue_frame(frame)>=value for value in record["swap_frames"])
        metadata["physical_raster"]={"preset":preset,"sheet_index":index,"source_path":p["sheets"][index]}
    image.info.update(metadata)
    return image


def diorama_depths(*, focal_length=1200, width=1920, height=1080):
    """Map four source planes to the fixed three-role camera depth grammar.

    The source's 1/1.35/1.8/3.5 are independent plane/action weights, not a
    licence to break the foreground/midground camera ratio. The lens crossing
    obtains its extra speed from object motion, explicitly separate from depth.
    """
    focal=number(focal_length,"Focal length",positive=True);unit=min(width,height)/720
    rows={"background":(.45,1.),"midground":(1.,1.35),"hero":(1.8,1.8),"occluder":(2.3,3.5)}
    return {name:{"z":focal/ratio-focal,"camera_ratio":ratio,"source_action_weight":source,
                  "local_crossing_ratio":max(0.,source-ratio) if name=="occluder" else 0.,
                  "blur_px":18*unit if name=="occluder" else 0.,
                  "role":"foreground" if name in {"hero","occluder"} else name}
            for name,(ratio,source) in rows.items()}
