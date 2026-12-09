"""Collage source-layout and decoded-tail warnings; no visual acceptance.

Original implementation for Documentary_Collage_Integration_Brief Sections 2.1
and 2.4. Geometry/copy rules inspect a hash-bound compositor scene, not OCR or
image recognition. Movie motion is measured separately from these declarations.

The sustained-motion and anti-card review concepts adapt
99phx/documentary-collage-motion, commit
c2c32f4f26680fad736008cfea066403c24473c7, rules/AGENTS.md and
skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md.
Copyright (c) 2026 Paul Dantas, MIT; the full notice is retained in
third_party/documentary-collage-motion/LICENSE. The measurements are an original
FFmpeg/NumPy implementation for this repository's source-bound review contract.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageFilter


SOURCE_FIELDS = ("text", "title", "subtitle", "deck", "caption", "label", "source", "citation", "footnote", "attribution", "cta")
MAX_LAYOUT_SAMPLES = 64
MAX_TAIL_POSES_PER_LAYER = 2048
MAX_TAIL_POSES = 100000


def _digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _read(path):
    path = Path(path).expanduser().resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Collage scene/receipt must be a regular JSON file of at most 64 MiB")
    raw = path.read_bytes()
    data = json.loads(raw)
    json.dumps(data, allow_nan=False)
    return path, data, hashlib.sha256(raw).hexdigest()


def _recorded_path(value, root, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(label + " has no recorded local path")
    path = Path(value)
    return (path if path.is_absolute() else root / path).resolve()


def load_scene_evidence(scene, render_manifest, encode_report, *, video, movie_hash, plan, size, fps):
    """Verify scene → completed render receipt → exact current encoded movie.

    Render metadata is provenance, not independent proof that every declared
    primitive remained visible. Actual-frame review remains mandatory.
    """
    if scene is None and render_manifest is None and encode_report is None:
        return {"status": "unverified", "reason": "No bound scene/render receipt supplied; layout content was not recognized from pixels",
                "scene": None, "files": {}, "holds": []}
    if scene is None or render_manifest is None:
        raise ValueError("Collage source analysis requires both scene and render_manifest; an arbitrary scene filename is not movie provenance")
    scene_path, authored, scene_hash = _read(scene)
    render_path, receipt, render_hash = _read(render_manifest)
    files = {str(scene_path): scene_hash, str(render_path): render_hash}
    if not isinstance(authored, dict) or authored.get("schema") != "mental-world-compositor/1":
        raise ValueError("Collage source scene must use mental-world-compositor/1")
    if not isinstance(receipt, dict) or receipt.get("schema") != "mental-world-render/1":
        raise ValueError("Collage render receipt must use mental-world-render/1")
    payload = receipt.get("inputs")
    if not isinstance(payload, dict) or payload.get("scene") != authored:
        raise ValueError("Scene differs from the render receipt's immutable input scene")
    if _recorded_path(receipt.get("scene_path"), render_path.parent, "Render scene") != scene_path:
        raise ValueError("Render receipt names a different scene path")
    # The original compositor uses compact JSON for picture fingerprints and
    # the default separators when delivery_audio is part of the fingerprint.
    options = {} if "delivery_audio" in payload else {"separators": (",", ":")}
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False, **options).encode()).hexdigest()
    if receipt.get("fingerprint") != fingerprint:
        raise ValueError("Render receipt input fingerprint does not match its actual source payload")
    if (receipt.get("status") != "complete" or receipt.get("delivery_role") != "master" or
            receipt.get("completed_frame_count") != plan["total_frames"] or payload.get("scale") != 1):
        raise ValueError("Collage layout analysis requires a complete native master render receipt")
    total = plan["total_frames"]
    if (receipt.get("total_frames") != total or authored.get("total_frames") != total or
            Fraction(str(receipt.get("fps"))) != fps or Fraction(str(authored.get("fps"))) != fps or
            receipt.get("actual_size") != list(size) or (authored.get("width"), authored.get("height")) != tuple(size)):
        raise ValueError("Scene/render receipt geometry or clock differs from the actual movie plan")
    if not isinstance(receipt.get("frames"), dict) or set(receipt["frames"]) != {str(i) for i in range(total)}:
        raise ValueError("Render receipt does not cover every native master frame")
    expected_shots = [(s["id"], s["start_frame"], s["end_frame"]) for s in plan["shots"]]
    actual_shots = [(s.get("id"), s.get("start_frame"), s.get("end_frame")) for s in authored.get("shots", [])]
    if actual_shots != expected_shots:
        raise ValueError("Scene shot identities/ranges differ from the current design ledger")
    if encode_report is not None:
        encode_path, encoded, encode_hash = _read(encode_report)
        files[str(encode_path)] = encode_hash
        if not isinstance(encoded, dict) or encoded.get("picture_checkpoint_sha256") != render_hash:
            raise ValueError("Final encode report does not bind this exact picture checkpoint")
        encode_root = encode_path.parent
    else:
        encoded, encode_root = receipt.get("encode"), render_path.parent
    if not isinstance(encoded, dict) or encoded.get("status") != "complete" or encoded.get("sha256") != movie_hash:
        raise ValueError("Encode receipt does not bind the actual current movie SHA-256")
    if _recorded_path(encoded.get("path"), encode_root, "Encoded movie") != Path(video).resolve():
        raise ValueError("Encode receipt names a different movie path; no source-chain verification was granted")
    decoded = encoded.get("decode", {})
    if (decoded.get("decoded_frames") != total or Fraction(str(decoded.get("fps"))) != fps or
            decoded.get("size") != list(size) or decoded.get("pts_verified") is not True):
        raise ValueError("Encode receipt does not record complete decoding on this exact grid")
    assets = payload.get("assets")
    if not isinstance(assets, dict):
        raise ValueError("Render receipt has no immutable asset inventory")
    from compositor.renderer import scene_assets
    recorded_assets = {_recorded_path(name, scene_path.parent, "Render asset") for name in assets}
    if recorded_assets != set(scene_assets(authored, scene_path.parent)):
        raise ValueError("Render asset inventory differs from the actual scene's referenced assets")
    for name, expected in assets.items():
        path = _recorded_path(name, scene_path.parent, "Render asset")
        if not path.is_file() or _digest(path) != expected:
            raise ValueError("A scene asset changed or is unavailable: " + str(path))
        files[str(path)] = expected
    # Resolve supplied brand roles with the normal local binding code. This
    # does not render pictures or reinterpret the supplied palette.
    from compositor.profile_skin import bind_scene
    from compositor.physical_motion import prepare_scene
    from compositor.renderer import validate_scene
    resolved, profile = bind_scene(authored, scene_path.parent)
    resolved = prepare_scene(resolved, profile)
    validate_scene(resolved)
    return {"status": "source_chain_hash_verified", "scene": resolved, "files": files,
            "scene_path": str(scene_path), "scene_sha256": scene_hash, "render_manifest": str(render_path),
            "render_manifest_sha256": render_hash, "render_fingerprint": fingerprint,
            "encode_report": str(encode_path) if encode_report is not None else None,
            "movie_sha256": movie_hash, "assets_verified": len(assets),
            "scope": "Recorded source/asset and encoder hash chain; authored geometry/copy is inspected automatically, not recognized from movie pixels. Source declarations do not prove visibility or artistic quality."}


def public_scene_evidence(evidence):
    return {key: deepcopy(value) for key, value in evidence.items() if key not in {"scene", "files", "holds"}}


def structural_signature(rgb):
    """Same BOX/one-pixel-blur model as quality_metrics.motion_difference.

    A bounded 96×54 RGB signature lets the tail keep its own cumulative anchor
    without retaining a fourth native frame. Grain is never counted as life.
    """
    height, width = rgb.shape[:2]
    scale = min(1, 96 / width, 54 / height)
    size = max(1, round(width * scale)), max(1, round(height * scale))
    image = Image.fromarray(np.asarray(rgb, dtype=np.uint8), "RGB").resize(size, Image.Resampling.BOX)
    return np.asarray(image.filter(ImageFilter.GaussianBlur(1)), dtype=np.float32) / 255


class TailMotion:
    """Measure all frames in each shot's last 40%; state is reset per shot."""
    def __init__(self, shot, fps, threshold):
        self.start = shot["start_frame"] + (3 * (shot["end_frame"] - shot["start_frame"])) // 5
        self.end, self.fps, self.threshold = shot["end_frame"], fps, threshold
        self.frames = self.pairs = self.identical = self.stationary = 0
        self.max_difference = self.max_anchor_difference = 0.
        self.previous = self.anchor = None

    def observe(self, frame, rgb, identical_to_previous):
        if not self.start <= frame < self.end:
            return None
        signature = structural_signature(rgb)
        difference = anchor_difference = None
        if self.previous is not None:
            difference = float(np.mean(np.abs(signature - self.previous), dtype=np.float64))
            anchor_difference = float(np.mean(np.abs(signature - self.anchor), dtype=np.float64))
            self.pairs += 1
            self.identical += int(identical_to_previous)
            self.stationary += int(difference <= self.threshold and anchor_difference <= self.threshold)
            self.max_difference = max(self.max_difference, difference)
            self.max_anchor_difference = max(self.max_anchor_difference, anchor_difference)
        else:
            self.anchor = signature
        self.previous = signature
        self.frames += 1
        return {"motion_difference": difference, "anchor_difference": anchor_difference}

    def result(self):
        if self.frames != self.end - self.start:
            raise ValueError("Last-40% motion analysis did not observe the full shot tail")
        # Finished shots retain only numbers, never their image signatures.
        self.previous = self.anchor = None
        return {"start_frame": self.start, "end_frame_exclusive": self.end,
                "duration_seconds": float(Fraction(self.end - self.start, 1) / self.fps),
                "frame_count": self.frames, "pair_count": self.pairs, "identical_pairs": self.identical,
                "structurally_stationary_pairs": self.stationary, "maximum_difference": self.max_difference,
                "maximum_anchor_difference": self.max_anchor_difference, "threshold": self.threshold,
                "exactly_static": self.pairs > 0 and self.identical == self.pairs,
                "structurally_static": self.pairs > 0 and self.stationary == self.pairs,
                "status": "measured" if self.pairs else "unverified",
                "method": "Last 40%, floor-rounded start; every decoded pair plus cumulative first-tail-frame anchor, BOX to at most 96×54 and Gaussian blur 1 px",
                "limit": "Exact equality is a pixel fact; structural stillness is a grain-resistant warning heuristic that may miss subtle/local motion. It is not a semantic or aesthetic decision."}


def _words(text):
    return re.findall(r"\b[\w]+(?:['’\-][\w]+)*\b", text, re.UNICODE)


def _sentences(text):
    # Punctuation followed by whitespace/end avoids splitting decimal values.
    # Three-word fragments avoid treating initials as complete sentences.
    pieces = re.split(r"[.!?]+[\"'”’\)\]]*(?:\s+|$)", text.strip())
    return sum(len(_words(piece)) >= 3 for piece in pieces)


def _numeric(value):
    return type(value) in (int, float) and math.isfinite(value)


def _box(item, size):
    value = item.get("box", [2, 2, size[0] - 3, size[1] - 3])
    if not isinstance(value, (list, tuple)) or len(value) != 4 or not all(_numeric(v) for v in value):
        return None
    x0, y0, x1, y1 = map(float, value)
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def _opaque(fill):
    if fill is None:
        return False
    try:
        from compositor.renderer import rgba
        return rgba(fill)[3] >= 192
    except (ValueError, TypeError):
        return False


def _bounds(layer, shot, frame, scene):
    """Current source-plane bounds after its declared camera and transform."""
    from compositor.renderer import project, projected_points
    size = layer.get("size", [256, 256])
    if not isinstance(size, (list, tuple)) or len(size) != 2 or not all(_numeric(v) and v > 0 for v in size):
        return None
    transform = project(layer, shot.get("camera", {}), frame, scene["width"], scene["height"])
    if transform["opacity"] <= 0 or abs(transform["scale"] * transform["scale_x"] * transform["scale_y"]) < 1e-8:
        return None
    corners = projected_points([[0, 0], [size[0], 0], [size[0], size[1]], [0, size[1]]], transform, size)
    box = (min(p[0] for p in corners), min(p[1] for p in corners), max(p[0] for p in corners), max(p[1] for p in corners))
    return box if box[2] > 0 and box[3] > 0 and box[0] < scene["width"] and box[1] < scene["height"] else None


def _shape_patterns(layer):
    size = layer.get("size", [256, 256])
    primitives = layer.get("primitives", [layer])
    rectangles, stripes = [], []
    for i, primitive in enumerate(primitives):
        if not isinstance(primitive, dict):
            continue
        shape = primitive.get("shape", "rectangle")
        box = _box(primitive, size)
        if shape in {"rect", "rectangle", "rounded_rectangle"} and box and _opaque(primitive.get("fill")):
            rectangles.append((i, primitive, box))
            stripes.append((i, primitive.get("fill"), box))
        if shape == "line" and _opaque(primitive.get("fill", primitive.get("stroke"))):
            points = primitive.get("points")
            width = primitive.get("stroke_width", primitive.get("width", 1))
            if (isinstance(points, list) and len(points) == 2 and
                    all(isinstance(p, (list, tuple)) and len(p) == 2 and all(_numeric(v) for v in p) for p in points)
                    and _numeric(width) and width > 0 and abs(points[1][0] - points[0][0]) <= width):
                x = (points[0][0] + points[1][0]) / 2
                stripes.append((i, primitive.get("fill", primitive.get("stroke")),
                                (x-width/2, min(p[1] for p in points), x+width/2, max(p[1] for p in points))))
    findings = []
    for i, panel, box in rectangles:
        x0, y0, x1, y1 = box
        width, height = x1-x0, y1-y0
        radius = panel.get("radius", 16)
        if panel.get("shape") == "rounded_rectangle" and _numeric(radius) and radius >= .45 * height and width >= 1.5 * height:
            findings.append(("pill_or_kicker_badge", {"primitive_index": i, "box": list(box), "radius": radius, "geometry_rule": "Rounded rectangle with radius at least 45% of height and width at least 1.5× height"}))
        if width < .25 * size[0] or height < .2 * size[1]:
            continue
        for j, fill, strip in stripes:
            if i == j or fill == panel.get("fill"):
                continue
            sx0, sy0, sx1, sy1 = strip
            vertical_overlap = max(0, min(y1, sy1) - max(y0, sy0))
            edge_distance = min(abs(sx0-x0), abs(sx1-x1))
            if (0 < sx1-sx0 <= min(.15*width, .35*height) and vertical_overlap >= .65*height
                    and edge_distance <= max(2, .12*width) and sx0 >= x0-2 and sx1 <= x1+2):
                findings.append(("boxed_ui_side_border", {"panel_primitive": i, "stripe_primitive": j, "panel_box": list(box), "stripe_box": list(strip), "geometry_rule": "Opaque rectangular panel plus a contrasting narrow vertical rectangle/line at its side"}))
                break
    return findings


def _spread(values, limit):
    values = sorted(set(values))
    if len(values) <= limit:
        return values
    return [values[(i * (len(values) - 1)) // (limit - 1)] for i in range(limit)]


def _layout_samples(shot):
    start, end = shot["start_frame"], shot["end_frame"]
    duration = end - start
    frames = {start, start+duration//4, start+duration//2, start+3*duration//5, end-1}
    for item in [shot.get("camera", {}), *shot.get("layers", [])]:
        for key in item.get("keyframes", []):
            frame = key.get("frame")
            if _numeric(frame):
                frame = math.floor(frame)
                frames.update((frame-1, frame, frame+1))
        physical = item.get("_physical_motion", {})
        for field in ("start_frame", "settle_frame", "contact_frame"):
            frame = physical.get(field)
            if type(frame) is int:
                frames.update((frame-1, frame, frame+1))
    return _spread((f for f in frames if start <= f < end), MAX_LAYOUT_SAMPLES)


def _source_tail_motion(shot, scene, remaining_poses):
    """Projected source evidence alongside, never in place of decoded motion.

    Camera, articulated pivots and physical residuals use the same evaluated
    projective corners as rendering. Texture/grain and interior component
    animation cannot establish corner motion and are explicitly outside scope.
    """
    from compositor.renderer import project, projected_points
    start = shot["start_frame"] + 3 * (shot["end_frame"] - shot["start_frame"]) // 5
    end = shot["end_frame"]
    rows, used = [], 0
    for layer in shot.get("layers", []):
        count = min(end-start, MAX_TAIL_POSES_PER_LAYER, max(0, remaining_poses-used))
        if count < 2:
            rows.append({"layer_id": layer["id"], "status": "unverified", "reason": "Fewer than two source poses fit the explicit bounded analysis"})
            continue
        frames = [start+i for i in range(count)] if count == end-start else [start+i*(end-start-1)//(count-1) for i in range(count)]
        anchor = None
        maximum, opacity_change, visible = 0., 0., 0
        size = layer.get("size", [256, 256])
        for frame in frames:
            pose = project(layer, shot.get("camera", {}), frame, scene["width"], scene["height"])
            # Zero scales are valid authored invisible entrance states; avoid
            # asking a perspective homography to invert a singular plane.
            if abs(pose["scale"] * pose["scale_x"] * pose["scale_y"]) < 1e-8:
                corners = np.repeat([[pose["x"], pose["y"]]], 4, axis=0)
            else:
                corners = projected_points([[0, 0], [size[0], 0], [size[0], size[1]], [0, size[1]]], pose, size)
            if anchor is None:
                anchor = corners, pose["opacity"]
            maximum = max(maximum, float(np.max(np.linalg.norm(corners-anchor[0], axis=1))))
            opacity_change = max(opacity_change, abs(pose["opacity"]-anchor[1]))
            visible += int(pose["opacity"] > 0 and np.max(corners[:, 0]) > 0 and np.min(corners[:, 0]) < scene["width"]
                           and np.max(corners[:, 1]) > 0 and np.min(corners[:, 1]) < scene["height"])
        used += len(frames)
        rows.append({"layer_id": layer["id"], "status": "source_projected", "start_frame": start, "end_frame_exclusive": end,
                     "sampled_frames": frames, "full_tail_frame_coverage": len(frames) == end-start,
                     "maximum_corner_displacement_px": maximum, "maximum_opacity_change": opacity_change,
                     "visible_samples": visible, "projected_motion_detected": maximum > .01 or opacity_change > .000001})
    return {"layers": rows, "pose_count": used,
            "scope": "Evaluated source corners/opacity including camera, perspective/pivot and physical motion; not pixel tracking, occlusion, component interior animation, texture or proof of visible motion. It never suppresses decoded static warnings.",
            "limits": {"max_poses_per_layer": MAX_TAIL_POSES_PER_LAYER, "max_poses_for_report": MAX_TAIL_POSES}}, used


def inspect_layout(evidence):
    """Automatically locate source-layout candidates; never demand violation tags."""
    scene = evidence.get("scene")
    if scene is None:
        return {"status": "unverified", "reason": evidence["reason"], "warnings": [], "shots": [], "dramatic_holds": []}
    warnings, shots, holds = [], [], []
    remaining_poses = MAX_TAIL_POSES
    for shot in scene["shots"]:
        samples = _layout_samples(shot)
        layers = shot.get("layers", [])
        text_rows, scanned, uninspected = [], [], []
        background_material = False
        layer_bounds = {layer["id"]: {str(frame): list(box) for frame in samples
                        if (box := _bounds(layer, shot, frame, scene)) is not None} for layer in layers}
        seen = set()
        def warn(code, layer, details):
            identity = (code, layer.get("id"), details.get("field"))
            if identity in seen:
                return
            seen.add(identity)
            warnings.append({"code": code, "shot_id": shot["id"], "layer_id": layer.get("id"),
                             "source_visible_sample_frames": [int(f) for f in layer_bounds[layer["id"]]],
                             "basis": "automatic hash-bound source inspection; not pixel UI recognition or proof of visibility", **details})
        for layer in layers:
            kind = layer.get("kind", "shape")
            bounds = layer_bounds[layer["id"]]
            if not bounds:
                uninspected.append({"layer_id": layer.get("id"), "reason": "No visible plane at the bounded source samples; authored copy/geometry is still inspected, but actual visibility requires native review"})
            scanned.append(layer.get("id"))
            if layer.get("role") == "background" and (kind in {"texture", "image"} or layer.get("surface_texture")):
                background_material = True
            if kind == "shape":
                for code, detail in _shape_patterns(layer):
                    warn(code, layer, {"message": "Source geometry matches a banned slideshow-layout candidate; inspect its actual film use", **detail})
            if kind == "image":
                uninspected.append({"layer_id": layer.get("id"), "reason": "Rasterized copy/layout is not recognized; inspect the actual image"})
            if kind not in {"text", "component"}:
                continue
            component = layer.get("component", layer.get("type"))
            if kind == "component" and component in {"document_callout", "quote_card", "lower_third"} and layer.get("paper", True):
                warn("boxed_ui_side_border", layer, {"message": "The bound component draws a boxed paper panel with a contrasting vertical side bar", "component": component})
            for field in SOURCE_FIELDS:
                text = layer.get(field)
                if not isinstance(text, str) or not text.strip():
                    continue
                words, sentences = len(_words(text)), _sentences(text)
                text_rows.append({"layer_id": layer.get("id"), "field": field, "text": text, "word_count": words,
                                  "sentence_count": sentences, "bounds_at_samples": bounds, "font_size": layer.get("font_size")})
                if sentences >= 2 or words >= 40:
                    warn("multi_sentence_text_wall", layer, {"message": "A source text block contains multiple sentence fragments or at least 40 words; review the reading burden", "field": field, "text": text, "word_count": words, "sentence_count": sentences})
                source_copy = field in {"source", "citation", "footnote"}
                footer_geometry = any(box[1] >= scene["height"] * .78 for box in bounds.values())
                footer_label = bool(re.match(r"\s*(?:sources?|references?|credits?)\s*:", text, re.I))
                footer_role = layer.get("text_role", layer.get("semantic_role")) in {"source_footer", "source_note", "citation", "footnote"}
                if source_copy or footer_role or footer_geometry and (footer_label or "https://" in text or "http://" in text):
                    warn("source_footer_strip", layer, {"message": "Source/citation copy is embedded as a footer-style source field or lower-frame strip", "field": field, "text": text, "bounds_at_samples": bounds})
            role = layer.get("text_role", layer.get("semantic_role"))
            if role in {"pill", "badge", "kicker"}:
                warn("pill_or_kicker_badge", layer, {"message": "The source text role is a pill, badge or kicker", "text_role": role})
        # A small short label just above a larger overlapping headline is a
        # kicker candidate even when its author supplied no semantic role.
        for row in text_rows:
            if row["field"] != "text" or not 1 <= row["word_count"] <= 8 or not _numeric(row["font_size"]):
                continue
            for heading in text_rows:
                if (heading["layer_id"] != row["layer_id"] and heading["field"] == "text" and _numeric(heading["font_size"])
                        and heading["font_size"] >= row["font_size"] * 1.8):
                    matched = []
                    for frame, a in row["bounds_at_samples"].items():
                        b = heading["bounds_at_samples"].get(frame)
                        if b and 0 <= b[1]-a[3] <= .12*scene["height"] and min(a[2], b[2]) > max(a[0], b[0]):
                            matched.append(int(frame))
                    if matched:
                        layer = next(l for l in layers if l.get("id") == row["layer_id"])
                        warn("pill_or_kicker_badge", layer, {"message": "A short small-type label is positioned immediately above a larger overlapping headline", "label": row["text"], "headline_layer": heading["layer_id"], "matching_sample_frames": matched})
                        break
        for layer in layers:
            physical = layer.get("_physical_motion", layer.get("physical_motion", {}))
            residual = physical.get("residual", {}) if isinstance(physical, dict) else {}
            if isinstance(residual, dict) and residual.get("kind") == "dramatic_hold":
                reason, start, end = residual.get("reason"), physical.get("settle_frame"), residual.get("end_frame")
                if not isinstance(reason, str) or not reason.strip() or type(start) is not int or type(end) is not int:
                    raise ValueError("A source dramatic hold needs exact integer bounds and a nonblank reason")
                holds.append({"shot_id": shot["id"], "start_frame": start, "end_frame": end + 1,
                              "reason": reason, "basis": "hash-bound layer physical_motion.residual; inclusive source end converted to half-open",
                              "layer_id": layer["id"], "scope": "This layer only; never a blanket exception for the shot or other authored motion"})
        tail_geometry, pose_count = _source_tail_motion(shot, scene, remaining_poses)
        remaining_poses -= pose_count
        shots.append({"id": shot["id"], "sample_frames": samples, "inspected_source_layers": scanned,
                      "uninspected_layers": uninspected, "text_blocks": text_rows,
                      "background_material_declared": background_material, "source_tail_motion": tail_geometry})
    return {"status": "source_layout_heuristics", "warnings": warnings, "shots": shots, "dramatic_holds": holds,
            "scope": "All authored source text fields and primitive geometry are inspected automatically; projected layout uses bounded start/quarter/mid/tail/end and keyframe samples. These checks do not recognize baked-image text, prove visibility or occlusion throughout a shot, or grant artistic acceptance.",
            "thresholds": {"pill_min_radius_height": .45, "pill_min_aspect": 1.5, "text_wall_min_sentences": 2, "text_wall_words_without_sentence_boundaries": 40,
                           "max_layout_samples_per_shot": MAX_LAYOUT_SAMPLES}}


def motion_findings(summaries, holds, *, fps, flat_threshold, long_hold_seconds):
    warnings = []
    for shot in summaries:
        tail = shot["tail_motion"]
        matching = [hold for hold in holds if hold["shot_id"] == shot["id"] and hold["start_frame"] <= tail["start_frame"] and hold["end_frame"] >= tail["end_frame_exclusive"]]
        tail["dramatic_hold"] = {"status": "authored_exception_requires_review", "records": matching} if matching else None
        if tail["status"] == "measured" and tail["structurally_static"] and not matching:
            warnings.append({"code": "last_40_percent_static", "shot_id": shot["id"], "message": "The complete last 40% has no detected structural motion; grain alone is not residual motion",
                             "start_frame": tail["start_frame"], "end_frame_exclusive": tail["end_frame_exclusive"],
                             "exactly_static": tail["exactly_static"], "maximum_anchor_difference": tail["maximum_anchor_difference"],
                             "threshold": tail["threshold"], "basis": "decoded native frames, reduced grain-resistant signature; subtle/local motion can be missed"})
        for run in shot["frozen_runs"]:
            if run["duration_seconds"] > long_hold_seconds:
                reasons = [hold for hold in holds if hold["shot_id"] == shot["id"] and hold["start_frame"] <= run["start_frame"] and hold["end_frame"] >= run["end_frame_exclusive"]]
                warnings.append({"code": "static_hold_over_four_seconds", "shot_id": shot["id"], **run,
                                 "message": "A measured structural hold exceeds four seconds; inspect its narrative purpose and retained motion",
                                 "declared_dramatic_holds": reasons, "basis": "decoded structural-motion heuristic; declared reasons do not waive review"})
        if shot["mean_near_flat_fraction"] > flat_threshold:
            warnings.append({"code": "flat_untextured_background", "shot_id": shot["id"], "message": "Native picture contains substantial near-flat area; inspect whether its background is genuinely textured or intentional negative space",
                             "fraction": shot["mean_near_flat_fraction"], "threshold": flat_threshold,
                             "basis": "native pixel texture heuristic, not material recognition or a proven background classification"})
    return warnings
