#!/usr/bin/env python3
"""Validate declared shot identity, boundary contracts and evidence integrity, not beauty."""
# Collage execution/seam contract adapted from Paul Dantas (2026), MIT:
# documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/references/03-transitions-catalog.md and
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md.
# Retained notice: third_party/documentary-collage-motion/LICENSE; SOURCE_NOTES.md.
from __future__ import annotations
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import sys

SCHEMA = "mental-world-shot-design/1"
OPERATIONS = {"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"}
# Deliberately stdlib-only. The renderer has an independently checked copy so
# loading this authoring gate never pulls Pillow/NumPy into the plan validator.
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
STATE = ("x", "y", "scale", "vx", "vy", "scale_rate", "rotation", "omega", "opacity")
DELTAS = ("composition_delta", "action_or_relationship_delta", "meaning_delta")
PLACEHOLDERS = {"", "tbd", "todo", "n/a", "none", "unique", "different", "same", "unchanged"}


def _number(low=None, high=None, positive=False, integer=False):
    rule = {"type": "integer" if integer else "number"}
    if low is not None:
        rule["minimum"] = low
    if high is not None:
        rule["maximum"] = high
    if positive:
        rule["exclusiveMinimum"] = 0
    return rule


_TEXT = {"type": "string", "minLength": 1, "pattern": r"\S"}
_POINT = {"type": "array", "items": _number(0, 1), "minItems": 2, "maxItems": 2}
_PIXEL_POINT = {"type": "array", "items": _number(), "minItems": 2, "maxItems": 2}
_PIXEL_BOUNDS = {"type": "array", "items": _number(), "minItems": 4, "maxItems": 4}
_LAYER_REFERENCES = {"type": "array", "uniqueItems": True, "items": {
    "type": "object", "properties": {"shot_id": _TEXT, "layer_id": _TEXT},
    "required": ["shot_id", "layer_id"], "additionalProperties": False}}


def _parameters(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required), "additionalProperties": False}


# Also embedded verbatim in the JSON authoring schema. Values are declarations;
# renderer validation still resolves real layers, homographies and coverage.
EXECUTION_PARAMETERS = {
    "torn_paper_rip": _parameters({
        "duration_seconds": _number(.40, .48), "distance_px": _number(positive=True),
        "rotation_degrees": _number(0, 30), "roughness_px": _number(0),
        "hero_delay_seconds": _number(.06, .10), "incoming_hero_layer": _TEXT,
        "hero_start_frame": _number(0, integer=True)}, ("incoming_hero_layer", "hero_start_frame")),
    "portal_flythrough": _parameters({
        "portal_layer": _TEXT, "anchor": _POINT, "portal_start_scale": _number(positive=True),
        "portal_end_scale": _number(positive=True), "incoming_start_scale": {"type": "number", "const": 1},
        "inner_start_scale": _number(positive=True), "inner_end_scale": _number(positive=True)},
        ("portal_layer", "portal_start_scale", "portal_end_scale", "incoming_start_scale", "inner_start_scale", "inner_end_scale")),
    "silhouette_lens_wipe": _parameters({
        "layer": _TEXT, "direction": {"type": "string", "enum": ["left", "right"]},
        "cover_scale": _number(positive=True), "travel_px": _number(positive=True), "blur_px": _number(0),
        "incoming_role": _TEXT, "persists_until_frame": _number(0, integer=True)},
        ("layer", "incoming_role", "persists_until_frame")),
    "z_rotation_sweep": _parameters({
        "degrees": _number(high=80, positive=True), "overscan_px": _number(0), "blur_px": _number(0),
        "outgoing_scale": _number(1), "incoming_scale": _number(1)}),
    "rack_focus_punch_in": _parameters({
        "outgoing_layer": _TEXT, "incoming_layer": _TEXT, "blur_px": _number(0), "source_layers": _LAYER_REFERENCES,
        "matched_source_path": _TEXT, "projected_scale_ratio": _number(1.8, 2.6), "focus_frames": _number(positive=True)},
        ("outgoing_layer", "incoming_layer", "source_layers", "matched_source_path", "projected_scale_ratio", "focus_frames")),
    "match_zoom_out": _parameters({
        "outgoing_layer": _TEXT, "incoming_layer": _TEXT, "frame_layer": _TEXT, "blur_px": _number(0),
        "source_layers": _LAYER_REFERENCES, "matched_source_path": _TEXT,
        "projected_scale_ratio": {**_number(positive=True), "exclusiveMaximum": .85},
        "frame_bounds_at_cut": _PIXEL_BOUNDS, "picture_bounds_at_cut": _PIXEL_BOUNDS},
        ("outgoing_layer", "incoming_layer", "frame_layer", "source_layers", "matched_source_path",
         "projected_scale_ratio", "frame_bounds_at_cut", "picture_bounds_at_cut")),
    "exponential_zoom_dive": _parameters({
        "anchor_layer": _TEXT, "anchor_at_cut": _PIXEL_POINT, "zoom": _number(1.8, 3.2),
        "blur_px": _number(0), "source_layers": _LAYER_REFERENCES}, ("anchor_layer", "anchor_at_cut", "source_layers")),
    "crumple_toss": _parameters({
        "container_back_layer": _TEXT, "occluder_layer": _TEXT,
        "opening_box": {"type": "array", "minItems": 4, "maxItems": 4,
            "prefixItems": [_number(0), _number(0), _number(positive=True), _number(positive=True)]},
        "landing_box": {"type": "array", "minItems": 4, "maxItems": 4,
            "prefixItems": [_number(0), _number(0), _number(positive=True), _number(positive=True)]},
        "arc_height_px": _number(1), "crumple_seconds": _number(.30, .75), "toss_seconds": _number(.50, 1.2),
        "crumple_end_frame": _number(0), "toss_end_frame": _number(0), "container_entry_frame": _number(0),
        "fold_frames": {"type": "array", "items": _number(0), "minItems": 5, "maxItems": 5},
        "fold_scales": {"type": "array", "items": _number(positive=True), "const": [1, .85, .65, .45, .20]},
        "ball_scale": _number(high=.13, positive=True), "source_layers": _LAYER_REFERENCES},
        ("container_back_layer", "occluder_layer", "opening_box", "landing_box", "arc_height_px", "crumple_seconds", "toss_seconds", "crumple_end_frame", "toss_end_frame", "container_entry_frame",
         "fold_frames", "fold_scales", "ball_scale", "source_layers")),
    "torn_paper_expand": _parameters({"roughness_px": _number(0), "blur_px": _number(0), "source_layers": _LAYER_REFERENCES}),
    "burnt_edge_reveal": _parameters({"edge_width_px": _number(.5), "soot_strength": _number(.1, 1), "source_layers": _LAYER_REFERENCES}),
    "brush_reveal": _parameters({"bristle_width_px": _number(.5), "roughness_px": _number(1), "source_layers": _LAYER_REFERENCES}),
    "page_flip": _parameters({"hinge": {"type": "string", "enum": ["left", "right"]},
        "perspective_px": _number(positive=True), "shadow_strength": _number(0, .6), "source_layers": _LAYER_REFERENCES}),
    "match_position_dissolve": _parameters({
        "outgoing_layer": _TEXT, "incoming_layer": _TEXT, "outgoing_point": _POINT, "incoming_point": _POINT,
        "landmarks_at_cut": {"type": "array", "items": _PIXEL_POINT, "minItems": 2, "maxItems": 2},
        "landmark_error_px": _number(0, 2+1e-9), "source_layers": _LAYER_REFERENCES},
        ("outgoing_layer", "incoming_layer", "outgoing_point", "incoming_point", "landmarks_at_cut", "landmark_error_px", "source_layers")),
    "anchor_locked_montage": _parameters({
        "hero_layer": _TEXT, "outgoing_hero_layer": _TEXT,
        "background_layers": {"type": "array", "items": _TEXT, "minItems": 4, "uniqueItems": True},
        "cadence": {"type": "string", "enum": ["fixed_six_frames", "accelerating"]}, "jolt_scale": _number(1, 1.35),
        "hero_corners_at_cut": {"type": "array", "items": _PIXEL_POINT, "minItems": 4, "maxItems": 4},
        "tick_frames": {"type": "array", "items": _number(0, integer=True), "minItems": 4},
        "interval_frames": {"type": "array", "items": _number(1, integer=True), "minItems": 4},
        "cadence_end_frame": _number(0, integer=True), "rounding": {"type": "string", "const": "Cumulative rational seconds rounded to nearest master frame, ties upward"},
        "source_layers": _LAYER_REFERENCES},
        ("hero_layer", "outgoing_hero_layer", "background_layers", "cadence", "hero_corners_at_cut", "tick_frames",
         "interval_frames", "cadence_end_frame", "rounding", "source_layers")),
    "match_object_transfer": _parameters({"transfer_count": _number(1, integer=True), "source_layers": _LAYER_REFERENCES},
        ("transfer_count", "source_layers")),
    "halftone_print_in": _parameters({"cell_px": _number(2), "blur_px": _number(0),
        "print_frames": {"type": "array", "items": _number(0, integer=True), "minItems": 3, "maxItems": 3},
        "print_phases": {"type": "array", "minItems": 3, "maxItems": 3, "items": _parameters({
            "frame": _number(0, integer=True), "name": {"type": "string", "enum": ["coarse_impression", "registered_ink", "fine_settlement"]},
            "cell_multiplier": _number(positive=True), "coverage": _number(0, 1), "blur_multiplier": _number(0, 1)},
            ("frame", "name", "cell_multiplier", "coverage", "blur_multiplier"))},
        "source_layers": _LAYER_REFERENCES}, ("print_frames", "print_phases")),
    "hard_beat_cut": _parameters({"word_layer": _TEXT, "word": _TEXT,
        "blank_frames": {"type": "array", "items": _number(0, integer=True), "minItems": 3, "maxItems": 3},
        "syllable_frame": _number(0, integer=True), "source_layers": _LAYER_REFERENCES},
        ("word_layer", "word", "blank_frames", "syllable_frame", "source_layers")),
}
for _name in EXECUTION_PARAMETERS.keys() - {"torn_paper_rip", "portal_flythrough", "silhouette_lens_wipe", "z_rotation_sweep"}:
    EXECUTION_PARAMETERS[_name]["properties"]["evidence_scope"] = {"type": "string", "const":
        "Authored source/geometry checks; raster measurements are recorded at actual render samples"}


def finite_number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def parameter_errors(value, rule, label):
    """Validate the small explicit parameter vocabulary without dependencies."""
    errors = []
    kind = rule.get("type")
    correct = {"object": isinstance(value, dict), "array": isinstance(value, list),
               "string": isinstance(value, str), "number": type(value) in (int, float),
               "integer": type(value) is int, "boolean": type(value) is bool}.get(kind, False)
    if not correct:
        return [f"{label}: {kind} required"]
    if "const" in rule and value != rule["const"]:
        errors.append(f"{label}: must equal {rule['const']!r}")
    if "enum" in rule and value not in rule["enum"]:
        errors.append(f"{label}: unsupported value")
    if kind in {"number", "integer"}:
        if not finite_number(value):
            errors.append(f"{label}: finite number required")
        elif (("minimum" in rule and value < rule["minimum"])
              or ("maximum" in rule and value > rule["maximum"])
              or ("exclusiveMinimum" in rule and value <= rule["exclusiveMinimum"])
              or ("exclusiveMaximum" in rule and value >= rule["exclusiveMaximum"])):
            errors.append(f"{label}: outside the permitted range")
    elif kind == "string":
        if len(value) < rule.get("minLength", 0) or ("pattern" in rule and not re.search(rule["pattern"], value)):
            errors.append(f"{label}: nonblank text required")
    elif kind == "array":
        if not rule.get("minItems", 0) <= len(value) <= rule.get("maxItems", math.inf):
            errors.append(f"{label}: incorrect array length")
        if rule.get("uniqueItems") and len({json.dumps(item, sort_keys=True) for item in value}) != len(value):
            errors.append(f"{label}: duplicate array items")
        for index, item in enumerate(value):
            item_rule = rule.get("prefixItems", [])[index] if index < len(rule.get("prefixItems", [])) else rule.get("items")
            if isinstance(item_rule, dict):
                errors.extend(parameter_errors(item, item_rule, f"{label}[{index}]"))
    elif kind == "object":
        properties = rule.get("properties", {})
        for name in rule.get("required", []):
            if name not in value:
                errors.append(f"{label}.{name}: required field missing")
        if rule.get("additionalProperties") is False and set(value) - properties.keys():
            errors.append(f"{label}: unsupported fields {sorted(set(value) - properties.keys())}")
        for name in value.keys() & properties.keys():
            errors.extend(parameter_errors(value[name], properties[name], f"{label}.{name}"))
    return errors


def normalized(value):
    return " ".join(value.casefold().split()) if isinstance(value, str) else ""


def normalize_operation(operation, execution=None):
    """Normalize the explicit collage alias without changing the hashed plan."""
    name = execution.get("name") if isinstance(execution, dict) else None
    if operation == "cut" and isinstance(name, str) and name in EXECUTION_OPERATIONS:
        return "foreground_match_cut"
    return operation


def one_word(value):
    return isinstance(value, str) and value == value.strip() and len(value.split()) == 1 and any(c.isalnum() for c in value)


def secondary_geometry_errors(name, params, boundary, fps, master_size=None):
    """Check arithmetic of resolved declarations, never infer source pixels."""
    errors = []
    start, cut, end = (boundary[key] for key in ("start_frame", "cut_frame", "end_frame"))
    outgoing, incoming = boundary["from"], boundary["to"]
    source_layers = {(row["shot_id"], row["layer_id"]) for row in params.get("source_layers", [])}
    expected = set()
    if name in {"rack_focus_punch_in", "match_zoom_out", "match_position_dissolve"}:
        expected = {(outgoing, params["outgoing_layer"]), (incoming, params["incoming_layer"])}
    if name == "rack_focus_punch_in":
        if not math.isclose(params["focus_frames"], .30*fps, rel_tol=0, abs_tol=1e-9) or params["focus_frames"] > end-cut:
            errors.append("rack focus must record and contain its .30-second incoming focus settlement")
    elif name == "match_zoom_out":
        expected.add((incoming, params["frame_layer"]))
        a, b = params["frame_bounds_at_cut"], params["picture_bounds_at_cut"]
        if (params["frame_layer"] == params["incoming_layer"] or not (a[0] < b[0] < b[2] < a[2] and a[1] < b[1] < b[3] < a[3])):
            errors.append("match zoom's separate frame must surround the complete picture bounds")
    elif name == "match_position_dissolve":
        a, b = params["landmarks_at_cut"]
        measured = math.dist(a, b)
        if measured > 2+1e-9 or not math.isclose(measured, params["landmark_error_px"], rel_tol=0, abs_tol=1e-9):
            errors.append("match-position declared landmarks must be within two native pixels and agree with landmark_error_px")
    elif name == "exponential_zoom_dive":
        expected = {(outgoing, params["anchor_layer"])}
    elif name == "crumple_toss":
        expected = {(incoming, params["container_back_layer"]), (incoming, params["occluder_layer"])}
        fold_duration = params["crumple_seconds"]*fps
        fold_end = start+fold_duration
        toss_end = fold_end+params["toss_seconds"]*fps
        if (not math.isclose(fold_end, params["crumple_end_frame"], rel_tol=0, abs_tol=1e-9)
                or not math.isclose(toss_end, params["toss_end_frame"], rel_tol=0, abs_tol=1e-9) or toss_end > end+1e-9
                or any(not math.isclose(frame, start+fold_duration*i/5, rel_tol=0, abs_tol=1e-9) for i, frame in enumerate(params["fold_frames"]))):
            errors.append("crumple timing must contain the five declared folds and complete toss without retiming the handoff")
        opening = params["opening_box"]
        if (params["container_back_layer"] == params["occluder_layer"]
                or opening[1]+opening[3] > params["landing_box"][1]
                or not fold_end < params["container_entry_frame"] < toss_end):
            errors.append("crumple requires distinct container back/front layers, an opening above the landing, and entry during the toss")
        if not master_size:
            errors.append("crumple ledger requires actual master width and height for its native-pixel trajectory")
        else:
            width, height = master_size
            x, y, w, h = params["landing_box"]
            if x+w > width or y+h > height or opening[0]+opening[2] > width or opening[1]+opening[3] > height:
                errors.append("crumple landing and opening boxes must fit inside the delivered master")
            expected_scale = min(.13, min(w, h)/math.hypot(width, height)*.88)
            if not math.isclose(params["ball_scale"], expected_scale, rel_tol=0, abs_tol=1e-9):
                errors.append("crumple ball_scale must match the declared landing box and master dimensions")
            aa = 4*params["arc_height_px"]
            bb = y+h/2-height/2-aa
            cc = height/2-(opening[1]+opening[3]/2)
            discriminant = bb*bb-4*aa*cc
            entry = (-bb+math.sqrt(discriminant))/(2*aa) if discriminant >= 0 else math.inf
            entry_x = width/2+(x+w/2-width/2)*entry
            expected_entry = fold_end+entry*params["toss_seconds"]*fps
            if (not 0 < entry < 1 or not opening[0] < entry_x < opening[0]+opening[2]
                    or not math.isclose(params["container_entry_frame"], expected_entry, rel_tol=0, abs_tol=1e-9)):
                errors.append("crumple descending trajectory must enter its declared opening at container_entry_frame")
    elif name == "anchor_locked_montage":
        backgrounds = params["background_layers"]
        expected = {(outgoing, params["outgoing_hero_layer"]), (incoming, params["hero_layer"])} | {(incoming, layer) for layer in backgrounds}
        if params["hero_layer"] in backgrounds:
            errors.append("montage hero cannot also be a swapped background")
        if params["cadence"] == "fixed_six_frames":
            intervals = [6]*len(backgrounds)
        else:
            if len(backgrounds) < 6:
                errors.append("accelerating montage requires at least six distinct backgrounds")
            seconds = [Fraction(value) for value in (".38", ".32", ".28", ".24", ".22")]
            seconds += [seconds[-1]]*max(0, len(backgrounds)-len(seconds))
            cumulative, frames = Fraction(0), [0]
            for duration in seconds[:len(backgrounds)]:
                cumulative += duration*fps
                frames.append(math.floor(cumulative+Fraction(1, 2)))
            intervals = [b-a for a, b in zip(frames, frames[1:])]
        ticks = [cut+sum(intervals[:i]) for i in range(len(backgrounds))]
        final = cut+sum(intervals)
        if params["interval_frames"] != intervals or params["tick_frames"] != ticks or params["cadence_end_frame"] != final or final > end:
            errors.append("montage cadence/ticks must match its actual background count and fit the transition window")
        corners = params["hero_corners_at_cut"]
        area = abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(corners, corners[1:]+corners[:1])))/2
        if area <= 1e-9:
            errors.append("montage registered hero corners must enclose a nonzero area")
    elif name == "match_object_transfer":
        count = params["transfer_count"]
        if len(source_layers) != 2*count or any(sum(row[0] == sid for row in source_layers) != count for sid in (outgoing, incoming)):
            errors.append("match-object source layers must contain one outgoing/incoming pair per registered transfer")
        expected = source_layers
    elif name == "halftone_print_in":
        if params["print_frames"] != [cut, cut+1, cut+2] or end < cut+3:
            errors.append("halftone print_frames must be exactly the first three incoming frames")
        phases = [{"frame": cut+i, "name": name, "cell_multiplier": cell, "coverage": coverage, "blur_multiplier": blur}
                  for i, (name, cell, coverage, blur) in enumerate((
                      ("coarse_impression", 1.5, 1., 1.), ("registered_ink", 1., .72, .5), ("fine_settlement", .65, .36, .25)))]
        if params["print_phases"] != phases:
            errors.append("halftone print_phases must record the three distinct coarse, registered and fine states")
    elif name == "hard_beat_cut":
        expected = {(incoming, params["word_layer"])}
        if params["blank_frames"] != [cut-3, cut-2, cut-1] or start > cut-3 or params["syllable_frame"] != cut:
            errors.append("hard-beat blank_frames must be the three paper frames immediately before its exact syllable cut")
        seam = boundary.get("seam")
        if isinstance(seam, dict) and params["word"] != seam.get("word"):
            errors.append("hard-beat resolved word must exactly match the dry seam word")
    if source_layers != expected:
        errors.append("resolved source_layers must match the linked shots and the execution's actual named inputs")
    if master_size:
        width, _ = master_size
        if name == "page_flip" and params.get("perspective_px", width*1.01) < width*1.01:
            errors.append("page-flip perspective must exceed the master width by at least one percent")
        if name == "halftone_print_in" and params.get("blur_px", 0) > 2*width/720:
            errors.append("halftone blur exceeds its resolution-scaled two-pixel reference limit")
    return errors


def collage_contract(boundary, incoming, fps, master_size=None):
    """Check declared execution geometry; this never certifies rendered pixels.

    All vectors use the same delivered-master pixel axes (right/down). The
    incoming world continues that vector; reversing it is not a matching seam.
    Returned source references are checked against final source hashes later.
    """
    errors, sources = [], []
    label = str(boundary.get("id", "boundary"))

    def fail(message):
        errors.append(f"{label}: {message}")

    def finite(value, field, low=None, high=None, positive=False):
        if not finite_number(value):
            fail(f"{field} must be a finite number")
            return False
        if (positive and value <= 0) or (low is not None and value < low) or (high is not None and value > high):
            fail(f"{field} is outside its permitted range")
            return False
        return True

    def strict(value, allowed, required, field):
        if not isinstance(value, dict):
            fail(f"{field} must be an object")
            return {}
        if set(value) - allowed:
            fail(f"{field} has unsupported fields: {sorted(set(value) - allowed)}")
        if required - value.keys():
            fail(f"{field} is missing required fields: {sorted(required - value.keys())}")
        return value

    execution = boundary.get("execution")
    operation = normalize_operation(boundary.get("operation"), execution)
    if "execution" not in boundary:
        if "seam" in boundary:
            fail("seam requires a named execution; it cannot silently change a legacy boundary")
        return operation, errors, sources
    execution = strict(execution, {"name", "parameters", "sources"}, {"name", "parameters"}, "execution")
    name = execution.get("name")
    if not isinstance(name, str) or name not in EXECUTION_OPERATIONS:
        fail("execution.name must be one of the 17 supported physical executions")
        return operation, errors, sources
    if not isinstance(operation, str) or operation not in EXECUTION_OPERATIONS[name]:
        fail(f"execution {name} contradicts the six transition meanings")
    params = execution.get("parameters")
    if not isinstance(params, dict):
        fail("execution.parameters must be an object")
        params = {}
    parameter_problems = parameter_errors(params, EXECUTION_PARAMETERS[name], f"{label}.execution.parameters")
    errors.extend(parameter_problems)
    start, cut, end = (boundary.get(key) for key in ("start_frame", "cut_frame", "end_frame"))
    timing = all(type(value) is int for value in (start, cut, end)) and start < cut < end
    if not timing:
        fail("collage execution requires nonempty lead-in and settlement windows")
    elif not parameter_problems and "source_layers" in EXECUTION_PARAMETERS[name]["properties"]:
        errors.extend(f"{label}: {message}" for message in secondary_geometry_errors(name, params, boundary, fps, master_size))
    numeric = finite_number
    if name == "portal_flythrough":
        target = params.get("incoming_start_scale")
        for edge in ("start", "end"):
            outer, inner = params.get(f"portal_{edge}_scale"), params.get(f"inner_{edge}_scale")
            if all(numeric(value) for value in (outer, inner, target)) and not math.isclose(outer*inner, target, rel_tol=0, abs_tol=1e-9):
                fail(f"portal {edge} effective-scale product must equal incoming_start_scale; declared snap-back is not allowed")
        a, b = params.get("portal_start_scale"), params.get("portal_end_scale")
        if all(numeric(value) for value in (a, b)) and b <= a:
            fail("portal aperture must enlarge from start to end")
    elif name == "torn_paper_rip" and timing:
        duration, delay, hero = params.get("duration_seconds", .44), params.get("hero_delay_seconds", .08), params.get("hero_start_frame")
        if numeric(duration) and cut+duration*fps > end+1e-9:
            fail("torn-paper window is shorter than the physical tear")
        if numeric(delay) and type(hero) is int and abs(hero-(cut+delay*fps)) > 1:
            fail("torn-paper incoming hero must start about .08 seconds after the cut, within one frame of its declared delay")
    elif name == "silhouette_lens_wipe" and timing:
        until = params.get("persists_until_frame")
        handoff = boundary.get("handoff") if isinstance(boundary.get("handoff"), dict) else {}
        if type(until) is not int or not end < until <= incoming.get("end_frame", end) or until != handoff.get("persists_until_frame"):
            fail("silhouette persistence must continue beyond the wipe and agree with its incoming-owned handoff")
    if "sources" in execution:
        raw_sources = execution["sources"]
        if not isinstance(raw_sources, list) or not raw_sources:
            fail("execution.sources must be a nonempty array when supplied")
        else:
            seen = set()
            for raw in raw_sources:
                source = strict(raw, {"shot_id", "layer_id", "path", "sha256"},
                                {"shot_id", "layer_id", "path", "sha256"}, "execution.source")
                for key in ("shot_id", "layer_id", "path"):
                    if not isinstance(source.get(key), str) or not source[key].strip():
                        fail(f"execution.source.{key} needs nonblank text")
                if source.get("shot_id") not in (boundary.get("from"), boundary.get("to")):
                    fail("execution.source must belong to a linked shot")
                sha = source.get("sha256")
                if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                    fail("execution.source requires a lowercase SHA-256")
                identity = (source.get("shot_id"), source.get("layer_id"))
                if all(isinstance(value, str) for value in identity):
                    if identity in seen:
                        fail("execution.sources repeats a shot/layer identity")
                    seen.add(identity)
                sources.append(source)

    seam = boundary.get("seam")
    if "seam" not in boundary:
        if operation == "foreground_match_cut":
            fail("non-flash cut execution requires a speed_blur seam; hard_beat_cut requires its authored dry exception")
        return operation, errors, sources
    if not isinstance(seam, dict):
        fail("seam must be an object")
        return operation, errors, sources
    if operation != "foreground_match_cut":
        fail("a cut seam is only valid for foreground_match_cut, not a continuous wipe/iris/passing/dissolve")
    if seam.get("kind") == "dry":
        strict(seam, {"kind", "word", "syllable_frame"}, {"kind", "word", "syllable_frame"}, "dry seam")
        if name != "hard_beat_cut":
            fail("dry seam is reserved for an authored hard_beat_cut one-word flash")
        word = seam.get("word")
        if not one_word(word):
            fail("dry seam.word must be exactly one spoken word")
        if type(seam.get("syllable_frame")) is not int or seam.get("syllable_frame") != cut:
            fail("dry seam syllable_frame must equal the exact global cut frame")
        duration = incoming.get("end_frame", 0) - incoming.get("start_frame", 0)
        active_copy, active_cues = [], []
        for key, target in (("copy", active_copy), ("word_cues", active_cues)):
            entries = incoming.get(key)
            if not isinstance(entries, list):
                fail(f"dry seam requires the actual incoming shot's {key} records")
                continue
            for entry in entries:
                if not isinstance(entry, dict):
                    fail(f"incoming {key} record must be an object")
                    continue
                a, b = entry.get("start_frame"), entry.get("end_frame")
                if type(a) is not int or type(b) is not int or not 0 <= a < b <= duration:
                    fail(f"incoming {key} requires valid shot-local frame bounds")
                elif a == 0:
                    target.append(entry)
        if len(active_copy) != 1 or normalized(active_copy[0].get("text")) != normalized(word) or not one_word(active_copy[0].get("text")):
            fail("dry seam requires exactly one visible incoming single-word copy record at local frame 0 matching seam.word")
        if len(active_cues) != 1 or normalized(active_cues[0].get("word")) != normalized(word):
            fail("dry seam requires exactly one matching authored word cue starting at local frame 0")
        return operation, errors, sources
    if seam.get("kind") != "speed_blur":
        fail("seam.kind must be speed_blur or the authored dry flash exception")
        return operation, errors, sources
    strict(seam, {"kind", "coordinate_space", "outgoing_vector", "incoming_vector", "outgoing_seconds", "incoming_seconds",
                  "blur_px", "distance_px", "outgoing_easing", "incoming_easing", "outgoing_unit", "incoming_unit"},
           {"kind", "outgoing_vector", "incoming_vector", "outgoing_seconds", "incoming_seconds", "blur_px"}, "speed_blur seam")
    if name == "hard_beat_cut":
        fail("hard_beat_cut must use the authored dry exception, not speed_blur")
    if seam.get("coordinate_space", "master_pixels") != "master_pixels":
        fail("seam vectors must share coordinate_space master_pixels")
    units = []
    for side in ("outgoing", "incoming"):
        vector = seam.get(f"{side}_vector")
        if not isinstance(vector, list) or len(vector) != 2 or not all(finite(v, f"{side}_vector") for v in vector):
            fail(f"{side}_vector must contain two finite master-pixel components")
            units.append(None)
            continue
        length = math.hypot(*vector)
        if length == 0 or not math.isfinite(length):
            fail(f"{side}_vector must be finite and nonzero")
            units.append(None)
            continue
        unit = [v/length for v in vector]
        units.append(unit)
        if f"{side}_unit" in seam:
            declared = seam[f"{side}_unit"]
            if (not isinstance(declared, list) or len(declared) != 2
                    or not all(finite_number(v) for v in declared)
                    or any(not math.isclose(x, y, rel_tol=0, abs_tol=1e-9) for x, y in zip(unit, declared))):
                fail(f"{side}_unit does not equal its normalized master-pixel vector")
    if all(unit is not None for unit in units) and any(not math.isclose(x, y, rel_tol=0, abs_tol=1e-9) for x, y in zip(*units)):
        fail("speed_blur outgoing and incoming vectors must have the same normalized direction")
    for side, low, high, available, easing in (
            ("outgoing", .20, .25, cut-start if timing else None, "ANTICIPATE_EXIT_IN"),
            ("incoming", .24, .26, end-cut if timing else None, "EXPO_OUT_SNAP")):
        seconds = seam.get(f"{side}_seconds")
        if finite(seconds, f"{side}_seconds", low, high) and available is not None and seconds*fps > available+1e-9:
            fail(f"{side} seam duration exceeds its authored boundary window")
        if seam.get(f"{side}_easing", easing) != easing:
            fail(f"{side}_easing must be {easing}")
    finite(seam.get("blur_px"), "seam.blur_px", positive=True)
    if "distance_px" in seam:
        finite(seam["distance_px"], "seam.distance_px", positive=True)
    return operation, errors, sources


def json_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def plan_digest(data):
    return json_digest({key: value for key, value in data.items() if key != "evidence"})


def sources_digest(records):
    return json_digest(sorted(({"path": x["path"], "sha256": x["sha256"]} for x in records),
                              key=lambda x: x["path"]))


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def validate(data, stage="plan", base_dir=Path("."), expected_shots=None):
    errors, scopes = [], set()
    shots, boundaries = [], []
    execution_sources, execution_names = [], {}

    def fail(message):
        errors.append(message)

    def result():
        return {"status": "invalid" if errors else "valid", "stage": stage,
                "scope": "declared_design_and_evidence_integrity" if stage == "final" else "declared_design_and_timeline",
                "shot_count": len(shots), "declared_all_prior_pairs": len(shots) * (len(shots) - 1) // 2,
                "boundary_count": len(boundaries), "recorded_review_scopes": sorted(scopes), "errors": errors,
                "declared_execution_count": len(execution_names),
                "visual_quality": "not_certified",
                "limit": "No rendered-image similarity detector or aesthetic judge is implemented. Declarations and file/hash links cannot prove that the render implements them. Inspect actual images and motion; sampled frames do not establish continuous playback quality."}

    def obj(value, label):
        if not isinstance(value, dict):
            fail(f"{label}: object required")
            return {}
        return value

    def array(value, label):
        if not isinstance(value, list):
            fail(f"{label}: array required")
            return []
        return value

    def string(value, label):
        if normalized(value) in PLACEHOLDERS:
            fail(f"{label}: concrete, nonblank text required")
            return ""
        return value

    def integer(value):
        return type(value) is int

    def interval(item, label, limit):
        start, end = item.get("start_frame"), item.get("end_frame")
        if not integer(start) or not integer(end) or not 0 <= start < end <= limit:
            fail(f"{label}: require integer global half-open bounds 0 <= start_frame < end_frame <= {limit}")
            return None
        return start, end

    data = obj(data, "manifest")
    if data.get("schema") != SCHEMA or stage not in {"plan", "final"}:
        fail(f"Require schema {SCHEMA!r} and stage plan or final; old ledgers are not accepted")
        return result()
    try:
        fps = Fraction(str(data.get("fps")))
        if fps <= 0:
            raise ValueError("nonpositive fps")
        plan_digest(data)  # Reject nonfinite numbers and non-JSON values anywhere.
    except (ValueError, TypeError, ZeroDivisionError):
        fail("fps must be positive (number or rational string); all values must be finite JSON")
        return result()
    total, count = data.get("total_frames"), data.get("expected_shots")
    if not integer(total) or total <= 0 or not integer(count) or count <= 0:
        fail("total_frames and expected_shots must be positive integers")
        return result()
    if expected_shots is not None and (not integer(expected_shots) or expected_shots != count):
        fail("expected_shots disagrees with the external approved formula count")
    shots = array(data.get("shots"), "shots")
    if "film_decisions" in data or any(isinstance(s, dict) and "cues" in s for s in shots):
        from visual_plan import validate_plan
        try:
            errors.extend(validate_plan(data))
        except (TypeError, AttributeError, KeyError, ValueError) as exc:
            fail("Malformed editorial fields: " + str(exc))
            return result()
    if len(shots) != count:
        fail("shots must contain exactly expected_shots entries")
    prior, keys, structures, motifs, bounds, cursor = [], {}, {}, {}, {}, 0
    for index, raw in enumerate(shots):
        shot = obj(raw, f"shots[{index}]")
        sid = string(shot.get("id"), f"shots[{index}].id")
        if sid in prior:
            fail(f"{sid}: duplicate shot ID")
        span = interval(shot, sid, total)
        if span:
            if span[0] != cursor:
                fail(f"{sid}: timeline gap/overlap; expected start_frame {cursor}")
            cursor, bounds[sid] = span[1], span
        string(shot.get("script_unit"), f"{sid}.script_unit")
        design = obj(shot.get("design"), f"{sid}.design")
        key = normalized(string(design.get("tableau_key"), f"{sid}.tableau_key"))
        motif = normalized(string(design.get("motif_group"), f"{sid}.motif_group"))
        roles = array(design.get("subject_roles"), f"{sid}.subject_roles")
        if not roles:
            fail(f"{sid}: subject_roles cannot be empty")
        roles = tuple(sorted(normalized(string(r, f"{sid}.subject_roles")) for r in roles))
        structure = normalized(string(design.get("spatial_structure"), f"{sid}.spatial_structure"))
        for field in ("focal_hierarchy", "dominant_action", "meaning"):
            string(design.get(field), f"{sid}.{field}")
        layers = obj(design.get("layer_roles"), f"{sid}.layer_roles")
        for layer in ("background", "midground", "foreground"):
            string(layers.get(layer), f"{sid}.layer_roles.{layer}")
        if key in keys:
            fail(f"{sid}: reused tableau_key from {keys[key]}; camera/copy variants are not new shots")
        signature = (roles, structure)
        if signature in structures:
            fail(f"{sid}: repeated subject/spatial tableau from {structures[signature]}; a renamed key does not fix reuse")
        keys[key], structures[signature] = sid, sid
        audit = obj(shot.get("audit"), f"{sid}.audit")
        if audit.get("scope") != "all_prior_shots" or audit.get("compared_through") != (prior[-1] if prior else None):
            fail(f"{sid}: audit must cover all prior shots through the preceding ID")
        closest = audit.get("closest_prior")
        if (prior and closest not in prior) or (not prior and closest is not None):
            fail(f"{sid}: closest_prior must be an earlier ID (null for the opening shot)")
        if array(audit.get("same_motif_prior"), f"{sid}.same_motif_prior") != motifs.get(motif, []):
            fail(f"{sid}: same_motif_prior must list every earlier member of this motif group")
        required = set(prior[-1:]) | ({closest} if isinstance(closest, str) and closest in prior else set())
        compared = set()
        for raw_comparison in array(audit.get("comparisons"), f"{sid}.comparisons"):
            comparison = obj(raw_comparison, f"{sid}.comparison")
            other = string(comparison.get("prior"), f"{sid}.comparison.prior")
            if other not in prior or other in compared:
                fail(f"{sid}: comparison must name a distinct earlier shot")
            compared.add(other)
            for field in DELTAS:
                string(comparison.get(field), f"{sid} vs {other}.{field}")
        if not required <= compared:
            fail(f"{sid}: missing comparisons for closest or adjacent earlier shots: {sorted(required - compared)}")
        motifs.setdefault(motif, []).append(sid)
        prior.append(sid)
    if cursor != total:
        fail("Shot timeline must end exactly at total_frames")

    holds = {}
    for raw in array(data.get("read_holds"), "read_holds"):
        hold = obj(raw, "read_hold")
        hid = string(hold.get("id"), "read_hold.id")
        if hid in holds:
            fail(f"{hid}: duplicate read-hold ID")
        string(hold.get("text"), f"{hid}.text")
        holds[hid] = interval(hold, hid, total)
    boundaries = array(data.get("boundaries"), "boundaries")
    if len(boundaries) != max(0, len(shots) - 1):
        fail("Exactly N-1 adjacent boundary records are required")
    boundary_bounds = {}
    for index, raw in enumerate(boundaries):
        boundary = obj(raw, f"boundaries[{index}]")
        bid = string(boundary.get("id"), f"boundaries[{index}].id")
        if bid in boundary_bounds:
            fail(f"{bid}: duplicate boundary ID")
        pair = (boundary.get("from"), boundary.get("to"))
        if index >= len(prior) - 1 or pair != tuple(prior[index:index + 2]):
            fail(f"{bid}: boundary must link the next adjacent shot pair in timeline order")
            continue
        if any(sid not in bounds for sid in pair):
            continue
        a, b = bounds[pair[0]], bounds[pair[1]]
        span = interval(boundary, bid, total)
        cut = boundary.get("cut_frame")
        operation = normalize_operation(boundary.get("operation"), boundary.get("execution"))
        if not isinstance(operation, str) or operation not in OPERATIONS:
            fail(f"{bid}: unsupported transition operation")
            operation = "invalid"
        if not span or not integer(cut) or not (a[0] <= span[0] <= cut == a[1] == b[0] < span[1] <= b[1]) or not (0 < span[0] and span[1] < total):
            fail(f"{bid}: transition must straddle the exact adjacent cut with before/after sample frames available")
            continue
        size = (data.get("width"), data.get("height"))
        master_size = size if all(type(value) is int and value > 0 for value in size) else None
        _, collage_errors, references = collage_contract(boundary, obj(shots[index+1], "incoming shot"), fps, master_size)
        errors.extend(collage_errors)
        execution_sources.extend((bid, item) for item in references)
        if isinstance(boundary.get("execution"), dict):
            name = boundary["execution"].get("name")
            if isinstance(name, str) and name in EXECUTION_OPERATIONS:
                execution_names[bid] = name
        for field in ("semantic_cause", "motion_path"):
            string(boundary.get(field), f"{bid}.{field}")
        handoff = obj(boundary.get("handoff"), f"{bid}.handoff")
        frame = handoff.get("frame")
        if not integer(frame) or not span[0] <= frame < span[1]:
            fail(f"{bid}: handoff.frame must be inside the transition")
        allowed = {"fade": {"field"}, "dissolve": {"field", "object"}, "foreground_match_cut": {"object"},
                   "wipe": {"edge", "object"}, "iris": {"aperture"}, "passing": {"object"}}
        if not isinstance(handoff.get("kind"), str) or handoff.get("kind") not in allowed.get(operation, set()):
            fail(f"{bid}: handoff kind does not describe this transition operation")
        for field in ("outgoing_anchor", "incoming_anchor"):
            string(handoff.get(field), f"{bid}.handoff.{field}")
        if not isinstance(handoff.get("owner"), str) or handoff.get("owner") not in {*pair, "shared"}:
            fail(f"{bid}: handoff owner must be a linked shot ID or shared")
        if operation == "passing":
            until = handoff.get("persists_until_frame")
            string(handoff.get("incoming_role"), f"{bid}.incoming_role")
            if handoff.get("owner") != pair[1] or not integer(until) or not span[1] < until <= b[1]:
                fail(f"{bid}: passing requires an incoming-owned object that persists beyond the transition")
        states = [obj(handoff.get(side), f"{bid}.{side}") for side in ("out_state", "in_state")]
        for name in STATE:
            values = [state.get(name) for state in states]
            if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
                fail(f"{bid}: both anchor states need finite {name}")
            elif any((name in {"x", "y", "opacity"} and not 0 <= v <= 1) or (name == "scale" and v <= 0) for v in values):
                fail(f"{bid}: invalid normalized position/opacity or nonpositive scale")
            elif not math.isclose(*values, rel_tol=0, abs_tol=1e-9):
                fail(f"{bid}: abrupt anchor reset in {name}; author a continuous handoff or a concealing transition")
        protected = {}
        for raw_copy in array(boundary.get("protected_copy"), f"{bid}.protected_copy"):
            copy = obj(raw_copy, f"{bid}.protected_copy entry")
            hid = string(copy.get("id"), f"{bid}.protected_copy.id")
            if hid in protected or not isinstance(copy.get("strategy"), str) or copy.get("strategy") not in {"persistent_overlay", "matched_transfer"}:
                fail(f"{bid}: duplicate copy protection or unsupported strategy")
            string(copy.get("implementation"), f"{bid}.copy implementation")
            protected[hid] = copy
        active = {hid for hid, hold in holds.items() if hold and hold[0] < span[1] and hold[1] > span[0]}
        if set(protected) != active:
            fail(f"{bid}: protected_copy must cover exactly the read holds intersecting this transition")
        boundary_bounds[bid] = (span[0] - 1, frame, span[1])

    if stage != "final" or errors:
        return result()
    evidence = obj(data.get("evidence"), "evidence")
    string(evidence.get("reviewer"), "evidence.reviewer")
    verified_paths = set()

    def artifact(raw, label, render_hash=None):
        item = obj(raw, label)
        path, sha = string(item.get("path"), f"{label}.path"), item.get("sha256")
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
            fail(f"{label}: lowercase SHA-256 required")
            return item
        try:
            resolved = (Path(base_dir) / path).resolve()
            if not resolved.is_file() or file_digest(resolved) != sha:
                fail(f"{label}: missing file or SHA-256 mismatch")
            if label.startswith("source") and resolved in verified_paths:
                fail(f"{label}: duplicate source path")
            verified_paths.add(resolved)
        except OSError as exc:
            fail(f"{label}: unreadable file ({exc})")
        if render_hash is not None and item.get("render_sha256") != render_hash:
            fail(f"{label}: evidence belongs to another render hash")
        return item

    sources = array(evidence.get("sources"), "evidence.sources")
    if not sources:
        fail("Final evidence needs source-file hashes")
    sources = [artifact(raw, f"source[{i}]") for i, raw in enumerate(sources)]
    for bid, reference in execution_sources:
        if not any(reference.get("path") == item.get("path") and reference.get("sha256") == item.get("sha256") for item in sources):
            fail(f"{bid}: execution source path/hash is not in the verified final source inventory")
    render = artifact(evidence.get("render"), "render")
    if render.get("plan_sha256") != plan_digest(data):
        fail("render: plan_sha256 mismatch; evidence is stale for this design contract")
    if all(isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str) for x in sources):
        if render.get("sources_sha256") != sources_digest(sources):
            fail("render: sources_sha256 mismatch")
    render_hash, key_hashes = render.get("sha256"), {}
    extraction = obj(evidence.get("extraction"), "evidence.extraction")
    for field in ("method", "command"):
        string(extraction.get(field), f"extraction.{field}")
    if extraction.get("render_sha256") != render_hash or extraction.get("frame_basis") != "zero_based_decoded_master_frame":
        fail("extraction: require the actual render hash and zero_based_decoded_master_frame convention")

    def reviews(key, expected, boundary=False):
        seen = set()
        for raw in array(evidence.get(key), f"evidence.{key}"):
            review = obj(raw, key)
            identity = string(review.get("id"), f"{key}.id")
            if identity not in expected or identity in seen:
                fail(f"{key}: unknown or repeated review ID {identity}")
                continue
            seen.add(identity)
            span = expected[identity]
            lo, hi = (span[0], span[2] + 1) if boundary else span
            scope = review.get("scope")
            if not isinstance(scope, str) or scope not in {"sampled_frames", "playback"}:
                fail(f"{identity}: label review scope sampled_frames or playback")
            else:
                scopes.add(scope)
            if review.get("decision") != "pass":
                fail(f"{identity}: review decision must be pass for its stated scope; failed/unverified/missing reviews are unresolved")
            string(review.get("observation"), f"{identity}.observation")
            string(review.get("copy_observation" if boundary else "comparison_observation"), f"{identity}.review finding")
            if "execution_evidence" in review:
                record = obj(review["execution_evidence"], f"{identity}.execution_evidence")
                if (not boundary or identity not in execution_names or record.get("name") != execution_names[identity]
                        or record.get("scope") != "renderer_diagnostics"):
                    fail(f"{identity}: execution evidence must name this boundary's execution with scope renderer_diagnostics")
                if set(record) != {"name", "scope", "record"}:
                    fail(f"{identity}: execution_evidence requires only name, scope and record")
                artifact(record.get("record"), f"{identity}.execution diagnostic record", render_hash)
            frames = {}
            for raw_sample in array(review.get("samples"), f"{identity}.samples"):
                sample = artifact(raw_sample, f"{identity}.sample", render_hash)
                frame = sample.get("frame")
                if not integer(frame) or not lo <= frame < hi or frame in frames:
                    fail(f"{identity}: sample frame outside review interval or repeated")
                    continue
                frames[frame] = sample.get("sha256") if isinstance(sample.get("sha256"), str) else ""
            if boundary and not set(span) <= frames.keys():
                fail(f"{identity}: exact before/handoff/after samples are required")
            if not boundary:
                key_frame = review.get("key_frame")
                if len(frames) < min(3, hi - lo) or not integer(key_frame) or key_frame not in frames:
                    fail(f"{identity}: need distinct action-state samples and a sampled key_frame")
                elif frames[key_frame] in key_hashes:
                    fail(f"{identity}: key-frame evidence reused from {key_hashes[frames[key_frame]]}")
                else:
                    key_hashes[frames[key_frame]] = identity
            if scope == "playback":
                clip = artifact(review.get("clip"), f"{identity}.playback clip", render_hash)
                clip_span = interval(clip, f"{identity}.clip", total)
                if not clip_span or clip_span[0] > lo or clip_span[1] < hi:
                    fail(f"{identity}: playback clip must cover the full reviewed interval")
        if seen != set(expected):
            fail(f"{key}: missing reviews {sorted(set(expected) - seen)}")

    reviews("shot_reviews", bounds)
    reviews("boundary_reviews", boundary_bounds, boundary=True)
    return result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--stage", required=True, choices=("plan", "final"))
    parser.add_argument("--expected-shots", type=int)
    args = parser.parse_args()
    try:
        report = validate(json.loads(args.manifest.read_text()), args.stage, args.manifest.parent, args.expected_shots)
    except (OSError, ValueError) as exc:
        report = {"status": "invalid", "errors": [str(exc)], "visual_quality": "not_certified"}
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "valid" else 1


if __name__ == "__main__":
    sys.exit(main())
