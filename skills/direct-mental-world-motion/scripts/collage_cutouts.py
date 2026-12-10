#!/usr/bin/env python3
"""Local rights-bound cutouts, photo dioramas, rotoscoping and paper puppets.

Adapted craft: Paul Dantas (2026), MIT, 99phx/documentary-collage-motion,
commit c2c32f4f26680fad736008cfea066403c24473c7, source files:
skills/documentary-collage-motion/scripts/roto_studio.py;
skills/documentary-collage-motion/references/04-cutout-and-rotoscoping.md;
skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md.
Notice retained in third_party/documentary-collage-motion/LICENSE.

The provenance, local-only adapters, NumPy reconstruction/contour algorithms,
sequence contracts and parent-aware puppet evaluator are original integration
code. No package, model or image is fetched. Preparation never grants Gate 1.
"""
from __future__ import annotations

import argparse
from collections import deque
from copy import deepcopy
from fractions import Fraction
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import PIL
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageOps
from PIL.PngImagePlugin import PngInfo

from asset_manifest import confined_file, file_sha256, load_manifest, require_asset
from compositor.collage_looks import (PRE_GRADE_MARKER, _read_marker, grade_identity,
                                     pregrade_asset, profile_for_chapter, stamp_pregrade)
from compositor.finishing import numeric_grade
from compositor.profile_skin import profile_from, profile_evidence
import prepare_cutouts as legacy

SCHEMA = "documentary-collage-cutout/1"
SEQUENCE_SCHEMA = "documentary-raster-sequence/1"
MODES = ("clean", "torn_paper", "selective_color", "split25d", "roto_video", "puppet_parts")
MODEL_KINDS = ("birefnet-general", "u2net_human_seg", "u2net_custom")


def _json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n", encoding="utf-8")


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _finite(value, label, low=None, high=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    if low is not None and value < low or high is not None and value > high:
        raise ValueError(f"{label} is outside its allowed range")
    return float(value)


def _integer(value, label, low=0):
    if type(value) is not int or value < low:
        raise ValueError(f"{label} must be an integer >= {low}")
    return value


def _rate(value):
    try:
        if isinstance(value, bool): raise ValueError("Boolean rate")
        if isinstance(value, dict):
            if set(value) != {"numerator", "denominator"}: raise ValueError("Rate fields")
            rate = Fraction(_integer(value["numerator"], "fps numerator", 1), _integer(value["denominator"], "fps denominator", 1))
        else:
            rate = Fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError("FPS must be a positive exact rational") from exc
    if rate <= 0: raise ValueError("FPS must be positive")
    return rate


def _pixels(image):
    return hashlib.sha256(image.convert("RGBA").tobytes()).hexdigest()


class _Inputs:
    """Keep actual selected files and permissions verifiable through publication."""
    def __init__(self, manifest):
        loaded = load_manifest(manifest)
        self.primary = loaded
        self.manifests = {str(loaded["path"]): loaded}
        self.selected = {}
        self.files = {}

    def asset(self, value, kind=None):
        if isinstance(value, str):
            loaded, identity = self.primary, value
        elif isinstance(value, dict) and set(value) == {"manifest", "asset_id"}:
            path = str(Path(value["manifest"]).expanduser().resolve())
            if path not in self.manifests: self.manifests[path] = load_manifest(path)
            loaded, identity = self.manifests[path], value["asset_id"]
        else:
            raise ValueError("An asset reference needs an ID or {manifest, asset_id}")
        record, path = require_asset(loaded, identity, kind)
        self.selected[(str(loaded["path"]), identity)] = kind
        return loaded, record, path

    def file(self, path, expected):
        path = Path(path).resolve()
        if not path.is_file() or file_sha256(path) != expected:
            raise ValueError(f"Auxiliary input hash changed or file is absent: {path}")
        if str(path) in self.files and self.files[str(path)] != expected:
            raise ValueError("One input path has conflicting expected identities")
        self.files[str(path)] = expected
        return path

    def verify(self):
        for (manifest, identity), kind in self.selected.items():
            require_asset(self.manifests[manifest], identity, kind)
        for path, expected in self.files.items():
            if file_sha256(path) != expected: raise ValueError("Auxiliary source changed during processing")

    def evidence(self):
        return {"manifests": [{"path": path, "sha256": loaded["sha256"],
                "selected_ids": sorted(identity for owner, identity in self.selected if owner == path)}
                for path, loaded in sorted(self.manifests.items())], "auxiliary_files": dict(sorted(self.files.items()))}


def _active_profile(value, chapter):
    profile = profile_from(value)
    if profile.get("look_preset") == "era_split":
        if not isinstance(chapter, str) or not chapter.strip():
            raise ValueError("Select the actual authored era chapter for source preparation")
        return profile_for_chapter(profile, chapter)
    if chapter is not None and chapter != profile.get("_active_chapter"):
        raise ValueError("The selected profile has no such chapter")
    return profile


def _open_image(path, expected):
    raw = legacy._verified_bytes(path, expected)
    with Image.open(BytesIO(raw)) as opened:
        prior = _read_marker(opened.convert("RGBA"))
        oriented_rgb = ImageOps.exif_transpose(opened).convert("RGB")
    image, metadata = legacy._image(raw)
    if prior is not None:
        if metadata.get("source_icc_sha256") and image.convert("RGB").tobytes() != oriented_rgb.tobytes():
            raise ValueError("ICC conversion would change an already-pregraded source; use its retained unprepared original")
        image, prior = stamp_pregrade(image, prior, operation="verified source EXIF orientation and colour handling")
    return image, metadata, prior


def _provider_evidence(source, inputs, record, image):
    ref = source.get("image_provenance")
    if ref is None: return None
    if not isinstance(ref, dict) or set(ref) != {"path", "sha256", "asset_id"}:
        raise ValueError("Image provenance needs path, sha256 and the exact image asset_id")
    path = confined_file(inputs.primary["root"], ref["path"], "image-provider provenance")
    inputs.file(path, ref["sha256"])
    data = _read_json(path)
    if data.get("schema") != "documentary-image-provenance/1": raise ValueError("Unknown image-provider provenance")
    matches = [row for row in data.get("images", []) if row.get("asset_id") == ref["asset_id"]]
    if len(matches) != 1: raise ValueError("Image-provider provenance must identify exactly one output")
    row = matches[0]
    if row.get("output", {}).get("sha256") != record["sha256"]:
        raise ValueError("Provider evidence is not bound to the selected source output")
    original = inputs.file(row["original"]["path"], row["original"]["sha256"])
    with Image.open(original) as raw:
        oriented = ImageOps.exif_transpose(raw).convert("RGBA")
        original_alpha = oriented.getchannel("A").getextrema()[0] < 255
        if row.get("original_dimensions") != list(oriented.size): raise ValueError("Provider original dimensions disagree with pixels")
    if type(row.get("is_cutout")) is not bool or row["is_cutout"] != original_alpha:
        raise ValueError("Provider's pre-fit alpha declaration disagrees with retained pixels")
    return {"provenance_path": str(path), "provenance_sha256": ref["sha256"], "image_id": ref["asset_id"],
            "original_path": str(original), "original_sha256": row["original"]["sha256"],
            "original_had_alpha": original_alpha,
            "is_padding": not original_alpha and image.getchannel("A").getextrema()[0] < 255,
            "pregrade": deepcopy(row.get("pregrade")), "look_profile_sha256": row.get("look_profile_sha256")}


def _adopt_provider_pregrade(image, evidence, profile):
    prior = _read_marker(image)
    if prior is not None or evidence is None: return image, prior
    recipe = evidence.get("pregrade")
    required = {"blend", "parameters", "neutral_key_background_protected", "master_grade_still_required"}
    if not isinstance(recipe, dict) or set(recipe) != required or recipe["blend"] != .18 or recipe["master_grade_still_required"] is not True or type(recipe["neutral_key_background_protected"]) is not bool:
        raise ValueError("Markerless provider output lacks its exact legacy recipe; use the retained original")
    with Image.open(evidence["original_path"]) as raw: original = ImageOps.exif_transpose(raw).convert("RGBA")
    fitted = original
    if original.size != image.size:
        contained = ImageOps.contain(original, image.size, Image.Resampling.LANCZOS)
        fitted = Image.new("RGBA", image.size)
        fitted.alpha_composite(contained, ((image.width-contained.width)//2, (image.height-contained.height)//2))
    array = np.asarray(fitted).copy(); rgb = array[..., :3]/255.0
    corrected = rgb*.82+numeric_grade(rgb, recipe["parameters"])*.18
    if recipe["neutral_key_background_protected"]:
        neutral = np.max(np.abs(array[..., :3].astype(np.int16)-128), axis=-1) <= 1
        corrected[neutral] = rgb[neutral]
    array[..., :3] = np.clip(np.rint(corrected*255), 0, 255).astype(np.uint8)
    if not np.array_equal(array, np.asarray(image.convert("RGBA"))):
        raise ValueError("Provider recipe and retained original do not reproduce the actual output pixels")
    same = (not profile.get("look_preset") and evidence["look_profile_sha256"] == profile["_runtime"]["sha256"]
            and recipe["parameters"] == profile["grade"]["parameters"])
    lut = profile["grade"].get("lut_sha256") if same else None
    identity = grade_identity({"grade": {"parameters": recipe["parameters"], "lut_sha256": lut}})
    receipt = {"schema": "documentary-asset-pregrade/1", "application": "verified_existing_provider_treatment",
        "grade_identity": identity, "look_preset": None, "chapter_id": None, "lut_sha256": lut,
        "look_profile_sha256": evidence["look_profile_sha256"], "parameters": deepcopy(recipe["parameters"]), "blend": .18,
        "input_pixels_sha256": _pixels(fitted), "input_size": list(fitted.size),
        "neutral_key_background_protected": recipe["neutral_key_background_protected"], "master_grade_still_required": True,
        "provider_replay": {"provenance_sha256": evidence["provenance_sha256"], "original_sha256": evidence["original_sha256"],
                            "all_rgba_pixels_equal": True, "additional_grade_applications": 0}}
    return stamp_pregrade(image, receipt)


def _prepare_colour(image, profile, *, preserve_key=True, policy="error", reason=None):
    if profile.get("look_preset"):
        return pregrade_asset(image, profile, preserve_neutral_key=preserve_key, existing=policy, reason=reason)
    # The explicit studio route supports an existing no-preset profile too.
    # The original legacy prepare_cutout route does not pass through this code.
    prior, identity = _read_marker(image), grade_identity(profile)
    if prior:
        same = prior.get("grade_identity") == identity and prior.get("chapter_id") is None
        preserved = (prior.get("application") == "preserved_existing_treatment" and prior.get("requested_grade_identity") == identity
                     and prior.get("requested_chapter_id") is None and bool(prior.get("preservation_reason")))
        if not same and not preserved and (policy != "preserve_existing" or not isinstance(reason, str) or not reason.strip()):
            raise ValueError("Source is prepared for a different grade; author a variant or explicitly preserve its treatment")
        receipt = {**deepcopy(prior), "application": "already_applied" if same else "preserved_existing_treatment"}
        if not same: receipt.update(requested_grade_identity=identity, requested_chapter_id=None,
                                    preservation_reason=prior["preservation_reason"] if preserved else reason.strip())
        return image.copy(), receipt
    array = np.asarray(image.convert("RGBA")).copy(); rgb = array[..., :3]/255.0
    corrected = rgb*.82+numeric_grade(rgb, profile["grade"]["parameters"])*.18
    if preserve_key:
        neutral = np.max(np.abs(array[..., :3].astype(np.int16)-128), axis=-1) <= 1
        corrected[neutral] = rgb[neutral]
    array[..., :3] = np.clip(np.rint(corrected*255), 0, 255).astype(np.uint8)
    receipt = {"schema": "documentary-asset-pregrade/1", "application": "applied_once", "grade_identity": identity,
        "look_preset": None, "chapter_id": None, "lut_sha256": profile["grade"].get("lut_sha256"),
        "look_profile_sha256": profile["_runtime"]["sha256"], "parameters": deepcopy(profile["grade"]["parameters"]),
        "blend": .18, "input_pixels_sha256": _pixels(image), "input_size": list(image.size),
        "neutral_key_background_protected": preserve_key, "master_grade_still_required": True}
    return stamp_pregrade(Image.fromarray(array, "RGBA"), receipt)


def fill_main_contour(mask):
    """Largest 8-connected run component with enclosed holes filled in NumPy."""
    mask = np.asarray(mask, bool)
    parents, areas, runs, previous = [], [], [], []
    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]; index = parents[index]
        return index
    for y, row in enumerate(mask):
        changes = np.diff(np.pad(row.astype(np.int8), (1, 1)))
        current = []
        for start, end in zip(np.flatnonzero(changes == 1), np.flatnonzero(changes == -1)):
            index = len(parents); parents.append(index); areas.append(int(end-start)); runs.append((y, int(start), int(end))); current.append(index)
            for before in previous:
                _, left, right = runs[before]
                if right < start: continue
                if left > end: break
                a, b = root(index), root(before)
                if a != b: parents[b] = a; areas[a] += areas[b]
        previous = current
    if not runs: raise ValueError("No foreground remains after the video threshold")
    winner = max({root(i) for i in range(len(runs))}, key=lambda i: areas[i])
    result = np.zeros_like(mask)
    for i, (y, start, end) in enumerate(runs):
        if root(i) == winner: result[y, start:end] = True
    yy, xx = np.where(result); y0, y1, x0, x1 = yy.min(), yy.max()+1, xx.min(), xx.max()+1
    crop = np.pad(result[y0:y1, x0:x1], 1); outside = np.zeros_like(crop)
    queue = deque([(0, 0)]); outside[0, 0] = True
    while queue:
        y, x = queue.popleft()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            a, b = y+dy, x+dx
            if 0 <= a < crop.shape[0] and 0 <= b < crop.shape[1] and not crop[a, b] and not outside[a, b]:
                outside[a, b] = True; queue.append((a, b))
    result[y0:y1, x0:x1] = ~outside[1:-1, 1:-1]
    return result


def clean_alpha(mask, *, erode_px=1, feather_px=.8, solid=False):
    if type(erode_px) is not int or erode_px not in (0, 1, 2): raise ValueError("Collage erosion must be 0, 1 or 2 pixels")
    feather_px = _finite(feather_px, "feather_px", 0, 4)
    original = np.asarray(mask.convert("L")); alpha = original.copy()
    if solid:
        binary = Image.fromarray(np.uint8(alpha > 65)*255, "L")
        closed = np.asarray(binary.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))) > 0
        alpha = np.uint8(fill_main_contour(closed))*255
    if erode_px:
        p = erode_px; padded = np.pad(alpha, p)
        alpha = np.minimum.reduce([padded[p+y:p+y+alpha.shape[0], p+x:p+x+alpha.shape[1]]
                for y in range(-p, p+1) for x in range(-p, p+1) if x*x+y*y <= p*p])
    if feather_px:
        alpha = np.asarray(Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(feather_px)), np.float32)
        alpha = np.uint8(np.rint(np.clip((alpha-10)*255/235, 0, 255)))
    if not solid: alpha = np.minimum(original, alpha)
    if not np.any(alpha): raise ValueError("Edge cleanup leaves an empty subject")
    return Image.fromarray(alpha, "L")


def _optional_cv2():
    try: import cv2
    except ImportError: return None
    return cv2


def stabilize_alpha(current, previous=None, *, current_rgb=None, previous_rgb=None, method="auto"):
    if method not in {"auto", "flow", "blend"}: raise ValueError("Temporal method must be auto, flow or blend")
    alpha = np.asarray(current, np.float32)
    if previous is None: return current.copy(), {"method": "first_frame", "motion_compensated": False, "changed_coverage_pixels": 0}
    before = np.asarray(previous, np.float32)
    if before.shape != alpha.shape: raise ValueError("Temporal mask dimensions changed")
    cv2 = _optional_cv2() if method != "blend" else None
    if method == "flow" and cv2 is None: raise ValueError("Requested optical flow is unavailable")
    if cv2 is not None:
        if current_rgb is None or previous_rgb is None: raise ValueError("Flow requires actual current and previous source images")
        now = cv2.cvtColor(np.asarray(current_rgb.convert("RGB")), cv2.COLOR_RGB2GRAY)
        old = cv2.cvtColor(np.asarray(previous_rgb.convert("RGB")), cv2.COLOR_RGB2GRAY)
        flow = cv2.calcOpticalFlowFarneback(now, old, None, .5, 3, 15, 3, 5, 1.2, 0)
        yy, xx = np.indices(alpha.shape, dtype=np.float32)
        before = cv2.remap(before, xx+flow[..., 0], yy+flow[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    weight = np.where(np.abs(alpha-before) < 75, .35, .08)
    out = np.uint8(np.rint(np.clip(alpha*(1-weight)+before*weight, 0, 255)))
    return Image.fromarray(out, "L"), {"method": "opencv_backward_flow_adaptive_blend" if cv2 is not None else "numpy_temporal_blend",
        "motion_compensated": cv2 is not None, "stable_previous_weight": .35, "disocclusion_previous_weight": .08,
        "changed_coverage_pixels": int(np.count_nonzero(out != np.asarray(current))),
        "maximum_coverage_change": int(np.max(np.abs(out.astype(np.int16)-np.asarray(current, np.int16)))),
        "disclosure": "Motion-guided previous-mask warp" if cv2 is not None else "Simpler temporal blend; inspect moving edges, no motion compensation"}


def _mask_asset(value, inputs, size):
    loaded, record, path = inputs.asset(value, "mask")
    image, metadata = legacy._image(legacy._verified_bytes(path, record["sha256"]), color=False)
    if image.size != size: raise ValueError("Mask must match the actual oriented/extracted source size; masks are never stretched")
    coverage = np.asarray(image.convert("L"), np.float32)*np.asarray(image.getchannel("A"), np.float32)/255
    return Image.fromarray(np.uint8(np.rint(coverage)), "L"), {"manifest_path": str(loaded["path"]),
        "manifest_sha256": loaded["sha256"], "record": record, "image": metadata}


def _model_config(value, inputs, video):
    if not isinstance(value, dict) or set(value)-{"path", "license_path", "license_confirmed", "kind", "sha256", "license_sha256"}:
        raise ValueError("Local model requires path, license_path, license_confirmed and optional exact kind")
    kind = value.get("kind", "u2net_human_seg" if video else "birefnet-general")
    if kind not in MODEL_KINDS: raise ValueError("Unsupported local matting architecture")
    config = legacy._model_configuration(value.get("path"), value.get("license_path"), value.get("license_confirmed", False))
    for name in ("sha256", "license_sha256"):
        if name in value and value[name] != config[name]: raise ValueError("Configured model/licence identity changed")
    inputs.file(config["path"], config["sha256"]); inputs.file(config["license_path"], config["license_sha256"])
    config.update(model_kind=kind, architecture=kind, execution="serialized CPUExecutionProvider; no retrieval")
    return config


def matte(image, inputs, *, mask=None, method="auto", model=None, key="#808080", key_tolerance=.1,
          key_softness=.05, erode_px=1, feather_px=.8, video=False, source_alpha_role="auto", padding_evidence=None):
    if method not in legacy.METHODS: raise ValueError("Unknown matting method")
    if source_alpha_role not in {"auto", "silhouette", "padding"}: raise ValueError("source_alpha_role must be auto, silhouette or padding")
    _finite(key_tolerance, "key_tolerance", 0, 1); _finite(key_softness, "key_softness", 0, 1)
    original = image.getchannel("A"); stats = legacy._alpha_statistics(original)
    if stats["maximum"] == 0: raise ValueError("Source is completely transparent")
    padding = source_alpha_role == "padding" or source_alpha_role == "auto" and bool(padding_evidence and padding_evidence["is_padding"])
    usable = stats["minimum"] < 255 and not padding
    notes, model_info, mask_info = [], None, None
    if padding: notes.append("Declared or verified fit padding is not a subject silhouette; extract coverage within the original support")
    elif usable and stats["partial_pixels"] == 0:
        box = original.getbbox()
        if stats["opaque_pixels"] == (box[2]-box[0])*(box[3]-box[1]):
            notes.append("Existing alpha is an opaque rectangle: inspect genuine rectangular art versus fitted padding; grey clothing is not keyed by inference")
    selected = method
    if selected == "auto":
        if usable: selected = "alpha"
        elif mask is not None: selected = "mask"
        elif model is not None and legacy._model_available(): selected = "rembg"
        else:
            selected = "colorkey"
            if model is not None: notes.append("Optional local inference packages are unavailable; no model was fetched or executed")
    if selected == "alpha":
        if not usable: raise ValueError("No genuine existing silhouette alpha; use an explicit mask/model/key")
        coverage = original.copy()
    elif selected == "mask":
        if mask is None: raise ValueError("Explicit mask method requires a licensed mask reference")
        coverage, mask_info = _mask_asset(mask, inputs, image.size)
    elif selected == "rembg":
        config = _model_config(model, inputs, video)
        coverage, execution = legacy._model_mask(image, config)
        model_info = {"configuration": config, "execution": execution}
    else:
        coverage = legacy.color_key(image, key, key_tolerance, key_softness)
        notes.append("NumPy colour key: neutral-grey subject surfaces need a supplied mask; this is not semantic segmentation")
    if selected != "alpha":
        coverage = Image.fromarray(np.uint8(np.rint(np.asarray(coverage, np.float32)*np.asarray(original, np.float32)/255)), "L")
    before = legacy._alpha_statistics(coverage)
    cleaned = clean_alpha(coverage, erode_px=erode_px, feather_px=feather_px, solid=video)
    return cleaned, {"method_requested": method, "method_used": selected, "selection_notes": notes,
        "source_alpha_role": source_alpha_role, "source_alpha_interpretation": "padding" if padding else "silhouette" if usable else "opaque",
        "padding_evidence": padding_evidence, "mask_source": mask_info, "model": model_info,
        "cleanup": {"erode_px": erode_px, "feather_px": feather_px, "remap": [10, 235], "video_main_contour": video},
        "alpha": {"source": stats, "before_cleanup": before, "after_cleanup": legacy._alpha_statistics(cleaned)}}


def diffusion_fill(image, hole, *, iterations=160):
    """Bounded multiscale harmonic reconstruction; known pixels stay exact."""
    _integer(iterations, "diffusion iterations", 1)
    rgb = np.asarray(image.convert("RGB"), np.float32); mask = np.asarray(hole, bool)
    if mask.shape != rgb.shape[:2] or not mask.any() or mask.all():
        raise ValueError("Inpaint needs a nonempty hole with visible surrounding background")
    ys, xs = np.where(mask); margin = 24
    y0, y1 = max(0, int(ys.min())-margin), min(rgb.shape[0], int(ys.max())+margin+1)
    x0, x1 = max(0, int(xs.min())-margin), min(rgb.shape[1], int(xs.max())+margin+1)
    region, local = rgb[y0:y1, x0:x1], mask[y0:y1, x0:x1]
    value = region.copy(); value[local] = region[~local].mean(axis=0)
    sizes = []; width, height = local.shape[1], local.shape[0]
    while min(width, height) > 48:
        width, height = max(2, width//2), max(2, height//2); sizes.append((width, height))
    sizes = list(reversed(sizes))+[(local.shape[1], local.shape[0])]
    residual = 0.
    for size in sizes:
        known = np.asarray(Image.fromarray(np.uint8(region)).resize(size, Image.Resampling.BILINEAR), np.float32)
        missing = np.asarray(Image.fromarray(np.uint8(local)*255).resize(size, Image.Resampling.NEAREST)) > 0
        value = np.asarray(Image.fromarray(np.uint8(np.clip(value, 0, 255))).resize(size, Image.Resampling.BILINEAR), np.float32).copy()
        value[~missing] = known[~missing]
        for _ in range(iterations):
            p = np.pad(value, ((1, 1), (1, 1), (0, 0)), mode="edge")
            mean = (p[:-2, 1:-1]+p[2:, 1:-1]+p[1:-1, :-2]+p[1:-1, 2:])*.25
            residual = float(np.max(np.abs(mean[missing]-value[missing]))) if missing.any() else 0.
            value[missing] = mean[missing]
            if residual < .01: break
    result = rgb.copy(); crop = result[y0:y1, x0:x1]; crop[local] = value[local]
    result = np.uint8(np.rint(np.clip(result, 0, 255)))
    blur = np.asarray(Image.fromarray(result).filter(ImageFilter.GaussianBlur(1.25)))
    result[mask] = blur[mask]
    return Image.fromarray(result, "RGB"), {"method": "numpy_multiscale_diffusion", "quality": "lower_quality_reconstruction",
        "maximum_iterations_per_level": iterations, "levels": [list(size) for size in sizes], "last_iteration_max_change": residual,
        "disclosure": "Unseen background is reconstructed, not recovered documentary evidence"}


def inpaint_background(image, alpha, *, method="auto"):
    if method not in {"auto", "opencv", "numpy"}: raise ValueError("Inpaint method must be auto, opencv or numpy")
    hole = np.asarray(alpha.filter(ImageFilter.MaxFilter(19))) > 30
    cv2 = _optional_cv2() if method != "numpy" else None
    if cv2 is None:
        if method == "opencv": raise ValueError("Requested local OpenCV inpaint is unavailable")
        return diffusion_fill(image, hole)
    rgb = np.asarray(image.convert("RGB"))
    result = cv2.inpaint(rgb, np.uint8(hole)*255, 12, cv2.INPAINT_TELEA); result[~hole] = rgb[~hole]
    return Image.fromarray(result, "RGB"), {"method": "opencv_telea", "radius_px": 12,
        "quality": "reconstruction_requires_review", "disclosure": "The hidden background is reconstructed, not archival evidence"}


def _distance_outside(alpha, reach):
    """Exact bounded Euclidean distance from vertical minima and nearby columns."""
    inside = np.asarray(alpha) > 128
    if not inside.any(): raise ValueError("Torn border requires visible subject support")
    h, w = inside.shape; rows = np.arange(h)[:, None]
    above = np.maximum.accumulate(np.where(inside, rows, -h), axis=0)
    below = np.minimum.accumulate(np.where(inside, rows, 2*h)[::-1], axis=0)[::-1]
    vertical = np.minimum(np.minimum(rows-above, below-rows), reach+1).astype(np.float32)**2
    radius = math.ceil(reach); padded = np.pad(vertical, ((0, 0), (radius, radius)), constant_values=(reach+1)**2)
    squared = np.full((h, w), (reach+1)**2, np.float32)
    for dx in range(-radius, radius+1):
        np.minimum(squared, padded[:, radius+dx:radius+dx+w]+dx*dx, out=squared)
    return np.sqrt(squared)


def torn_paper(image, alpha, profile, *, border_px=16, seed=0):
    border_px = _finite(border_px, "border_px", 14, 18); _integer(seed, "seed")
    width, height = image.size; rng = np.random.default_rng(seed)
    distance = _distance_outside(alpha, math.ceil(border_px*1.7+2)); noise = np.zeros((height, width), np.float32)
    for cell, weight in ((32, .35), (10, .22), (4, .12)):
        values = rng.normal(0, 1, (max(2, height//cell), max(2, width//cell))).astype(np.float32)
        noise += np.asarray(Image.fromarray(values, "F").resize((width, height), Image.Resampling.BICUBIC))*weight
    deckle = np.clip(border_px*(1+noise), border_px*.35, border_px*1.65)
    mask = np.maximum(np.uint8(distance <= deckle)*255, np.asarray(alpha))
    mask = Image.fromarray(mask, "L").filter(ImageFilter.GaussianBlur(.7))
    paper = np.asarray(ImageColor.getrgb(profile["palette"]["paper"]), np.float32)
    ink = np.asarray(ImageColor.getrgb(profile["palette"]["paper_ink"]), np.float32)
    strength = float(profile["textures"]["strength"])
    grain = rng.normal(0, 7*strength, (height, width, 1)).astype(np.float32)
    edge = np.clip(1-np.abs(distance-deckle)/4, 0, 1)[..., None]*.16
    rgb = np.clip(paper*(1-edge)+ink*edge+grain, 0, 255)
    board = Image.fromarray(np.dstack((np.uint8(np.rint(rgb)), np.asarray(mask))), "RGBA")
    board, paper_receipt = _prepare_colour(board, profile, preserve_key=False)
    subject = image.copy().convert("RGBA"); subject.putalpha(alpha); board.alpha_composite(subject)
    return board, {"method": "three_octave_deckle", "border_px": border_px, "octaves": [32, 10, 4],
        "paper_role": "paper", "edge_role": "paper_ink", "fibre_from_profile_strength": strength,
        "canvas_aligned": True, "paper_pregrade": paper_receipt,
        "component_treatment": "Prepare new paper separately, then composite the prepared subject without regrading it"}


def shadows(alpha, profile, *, placement="ground"):
    if placement not in {"ground", "desk", "wall"}: raise ValueError("Shadow placement must be ground, desk or wall")
    box = alpha.getbbox()
    if box is None: raise ValueError("Shadow requires actual subject support")
    x0, y0, x1, y1 = box; opacity = float(profile["component_skin"]["shadow_opacity"])
    base = np.array(ImageColor.getrgb(profile["palette"]["base"]), float)
    accent = np.array(ImageColor.getrgb(profile["palette"]["primary_accent"]), float)
    colour = tuple(np.uint8(np.rint(base*.9+accent*.1)))
    offset, blur = ((0, 18), 28) if placement == "ground" else ((12, 18), 22)
    moved = alpha.transform(alpha.size, Image.Transform.AFFINE, (1, 0, -offset[0], 0, 1, -offset[1]), Image.Resampling.BICUBIC, fillcolor=0)
    moved = moved.filter(ImageFilter.GaussianBlur(blur))
    drop = Image.new("RGBA", alpha.size, (*colour, 0)); drop.putalpha(Image.fromarray(np.uint8(np.rint(np.asarray(moved, np.float32)*opacity)), "L"))
    foot = (round((x0+x1)/2), y1-1); contact = Image.new("RGBA", alpha.size, (*colour, 0))
    if placement == "ground":
        mask = Image.new("L", alpha.size); half = (x1-x0)*.37; radius = max(7, min(11, (y1-y0)*.035))
        ImageDraw.Draw(mask).ellipse((foot[0]-half, foot[1]-radius, foot[0]+half, foot[1]+radius), fill=round(255*min(1, opacity*1.4)))
        contact.putalpha(mask.filter(ImageFilter.GaussianBlur(5)))
    return contact, drop, {"placement": placement, "foot_anchor": list(foot), "directional_offset": list(offset),
        "directional_blur_px": blur, "opacity": opacity, "colour_from_roles": {"base": .9, "primary_accent": .1},
        "scope": "Geometric support anchor, not anatomical foot detection; separate editable compositing layers"}


def _save_png(stage, name, image, receipt, operation, outputs):
    if receipt is not None: image, receipt = stamp_pregrade(image, receipt, operation=operation)
    path = stage/name; path.parent.mkdir(parents=True, exist_ok=True)
    metadata = PngInfo()
    if image.info.get(PRE_GRADE_MARKER): metadata.add_text(PRE_GRADE_MARKER, image.info[PRE_GRADE_MARKER])
    image.save(path, format="PNG", compress_level=6, pnginfo=metadata)
    outputs[name] = {"sha256": file_sha256(path), "size_bytes": path.stat().st_size, "dimensions": list(image.size), "mode": image.mode}
    if receipt is not None: outputs[name]["pregrade"] = receipt
    return image


def _checkerboard(image, profile):
    scale = min(1, 700/max(image.size)); size = tuple(max(1, round(v*scale)) for v in image.size)
    thumb = image.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
    yy, xx = np.indices((size[1], size[0])); field = ((xx//18+yy//18)%2)[..., None]
    paper = np.array(ImageColor.getrgb(profile["palette"]["paper"])); base = np.array(ImageColor.getrgb(profile["palette"]["base"]))
    preview = Image.new("RGB", (size[0]*2, size[1]))
    for index in range(2):
        cells = field if index == 0 else 1-field
        panel = Image.fromarray(np.uint8(paper*(1-cells)+base*cells), "RGB").convert("RGBA")
        panel.alpha_composite(thumb); preview.paste(panel.convert("RGB"), (size[0]*index, 0))
    return preview


def _still_outputs(stage, image, alpha, receipt, profile, mode, *, border_px, placement, seed, inpaint, outputs):
    geometry = {"source_size": list(image.size), "source_origin": [0, 0], "output_size": list(image.size)}
    if mode in {"clean", "torn_paper"}:
        padding = math.ceil(28*3+18+border_px+3); size = (image.width+padding*2, image.height+padding*2)
        plate = Image.new("RGBA", size); plate.alpha_composite(image, (padding, padding))
        mask = Image.new("L", size); mask.paste(alpha, (padding, padding)); material = {}
        if mode == "clean": hero = plate.copy(); hero.putalpha(mask); name = "cutout.png"
        else: hero, material = torn_paper(plate, mask, profile, border_px=border_px, seed=seed); name = "torn_paper.png"
        _save_png(stage, name, hero, receipt, "alpha cleanup and aligned padded "+mode, outputs)
        contact, drop, info = shadows(hero.getchannel("A"), profile, placement=placement)
        for name, picture in (("mask.png", mask), ("contact_shadow.png", contact), ("drop_shadow.png", drop), ("checkerboard.png", _checkerboard(hero, profile))):
            _save_png(stage, name, picture, None, None, outputs)
        geometry.update(source_origin=[padding, padding], padding_px=padding, output_size=list(size))
        return geometry, {"material": material, "shadows": info}
    if mode == "selective_color":
        rgb = np.asarray(image.convert("RGB"), np.float32); a = np.asarray(alpha, np.float32)[..., None]/255
        grey = (rgb @ np.array([.2126, .7152, .0722], np.float32))*.92
        result = Image.fromarray(np.uint8(np.rint(np.clip(rgb*a+grey[..., None]*(1-a), 0, 255))), "RGB")
        _save_png(stage, "selective_color.png", result, receipt, "selected subject over fully desaturated archival ground", outputs)
        _save_png(stage, "mask.png", alpha, None, None, outputs)
        return geometry, {"colour_subjects": 1, "background": {"fully_desaturated_before_master": True, "luminance_multiplier": .92}}
    hero = image.copy(); hero.putalpha(alpha)
    _save_png(stage, "hero_cutout.png", hero, receipt, "original-coordinate silhouette", outputs)
    torn, material = torn_paper(image, alpha, profile, border_px=border_px, seed=seed)
    _save_png(stage, "hero_torn.png", torn, receipt, "aligned profile paper border", outputs)
    background, fill = inpaint_background(image, alpha, method=inpaint)
    _save_png(stage, "bg_clean_inpainted.png", background, receipt, "subject removed by "+fill["method"], outputs)
    grey = np.rint(np.asarray(background, np.float32) @ np.array([.2126, .7152, .0722], np.float32)).astype(np.uint8)
    _save_png(stage, "bg_bw_inpainted.png", Image.fromarray(np.repeat(grey[..., None], 3, axis=-1), "RGB"), receipt, "desaturated reconstructed background", outputs)
    _save_png(stage, "alpha_mask.png", alpha, None, None, outputs)
    _save_png(stage, "checkerboard.png", _checkerboard(hero, profile), None, None, outputs)
    return geometry, {"material": material, "inpaint": fill, "alignment": "Original width, height and source coordinates; no crop or hidden offset"}


def _run(command, commands, *, timeout=180):
    command = list(map(str, command)); commands.append(command)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, shell=False, env=env, timeout=timeout)
    if result.returncode: raise ValueError("Local media command failed: "+result.stderr.decode(errors="replace")[-2400:])
    return result.stdout


def _media_tools():
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe: raise ValueError("Rotoscoping requires the already-installed local FFmpeg and FFprobe")
    return ffmpeg, ffprobe


def _sequence(stage, name, mode, frames, size, fps, source, profile, outputs):
    value = {"schema": SEQUENCE_SCHEMA, "fps": {"numerator": fps.numerator, "denominator": fps.denominator},
        "width": size[0], "height": size[1], "frame_count": len(frames), "mode": mode,
        "track": "foreground" if mode == "RGBA" else "background", "frames": frames,
        "source": {**source, "extracted_frame_count": len(frames)},
        "look_profile_sha256": profile["_runtime"]["sha256"], "chapter_id": profile.get("_active_chapter")}
    _json(stage/name, value)
    outputs[name] = {"sha256": file_sha256(stage/name), "size_bytes": (stage/name).stat().st_size, "schema": SEQUENCE_SCHEMA, "frames": len(frames)}
    return value


def verify_video_pair(stage, foreground_paths, fps, commands):
    """Measure actual keyframes, timestamps and decoded alpha from both exports."""
    ffmpeg, ffprobe = _media_tools(); records = {}
    for name in ("fg_alpha.webm", "bg_source.mp4"):
        probe = json.loads(_run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_streams", "-show_frames",
            "-show_entries", "stream=codec_name,width,height,avg_frame_rate:frame=key_frame,pict_type,best_effort_timestamp_time", "-of", "json", stage/name], commands))
        streams, frames = probe.get("streams", []), probe.get("frames", [])
        if len(streams) != 1 or len(frames) != len(foreground_paths): raise ValueError("Encoded track changed actual frame count")
        if any(row.get("key_frame") != 1 or row.get("pict_type") != "I" for row in frames):
            raise ValueError("Every exported track frame must be an actual independently seekable keyframe")
        if _rate(streams[0]["avg_frame_rate"]) != fps: raise ValueError("Encoded track rate differs from the sequence clock")
        drift = max(abs(float(row["best_effort_timestamp_time"])-float(Fraction(index, 1)/fps)) for index, row in enumerate(frames))
        if drift > max(.001, 1/float(fps)*.02): raise ValueError("Encoded track timestamps drift from their exact frame clock")
        records[name] = {"codec": streams[0]["codec_name"], "frame_count": len(frames), "all_keyframes": True,
            "all_picture_type_I": True, "fps": str(fps), "maximum_timestamp_error_seconds": drift,
            "dimensions": [streams[0]["width"], streams[0]["height"]]}
    with Image.open(foreground_paths[0]) as first: width, height = first.size
    if any(row["dimensions"] != [width, height] for row in records.values()): raise ValueError("Encoded track dimensions changed")
    # The default VP9 decoder can discard the alpha side stream. Force libvpx.
    command = [ffmpeg, "-v", "error", "-threads", "1", "-c:v", "libvpx-vp9", "-i", str(stage/"fg_alpha.webm"),
               "-f", "rawvideo", "-pix_fmt", "rgba", "-threads", "1", "pipe:1"]
    commands.append(command)
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    count = width*height*4; rows = []
    try:
        for index, path in enumerate(foreground_paths):
            blocks = []; remaining = count
            while remaining:
                block = process.stdout.read(remaining)
                if not block: raise ValueError("Encoded alpha decoded fewer frames than the PNG sequence")
                blocks.append(block); remaining -= len(block)
            array = np.frombuffer(b"".join(blocks), np.uint8).reshape(height, width, 4)
            with Image.open(path) as image: expected = np.asarray(image.convert("RGBA"))[..., 3]
            actual = array[..., 3]; difference = np.abs(actual.astype(np.int16)-expected.astype(np.int16))
            maximum = int(difference.max())
            core = int(difference[expected == 255].max()) if np.any(expected == 255) else 0
            empty = int(difference[expected == 0].max()) if np.any(expected == 0) else 0
            if maximum > 1 or core or empty:
                raise ValueError("Decoded alpha changed opaque/empty support or exceeded one feather code value")
            rows.append({"index": index, "minimum": int(actual.min()), "maximum": int(actual.max()),
                "alpha_sha256": hashlib.sha256(actual.tobytes()).hexdigest(), "maximum_source_alpha_error": maximum,
                "opaque_core_error": core, "transparent_background_error": empty})
        if process.stdout.read(1): raise ValueError("Encoded foreground decoded extra frames")
        error = process.stderr.read(); code = process.wait(timeout=30)
        if code: raise ValueError("Explicit VP9 alpha decode failed: "+error.decode(errors="replace")[-1500:])
    finally:
        if process.poll() is None: process.kill(); process.wait()
        process.stdout.close(); process.stderr.close()
    if not any(row["minimum"] == 0 for row in rows) or not any(row["maximum"] == 255 for row in rows):
        raise ValueError("Foreground sequence needs actual transparent and opaque support")
    records["fg_alpha.webm"]["decoded_alpha"] = {"decoder": "libvpx-vp9", "verified_frames": len(rows), "frames": rows,
        "allowed_feather_rounding_code_values": 1, "scope": "PNG masks are exact; encoded opaque/empty alpha is exact. libvpx may round a feather sample by one 8-bit value."}
    records["scope"] = "Technical measurements, not semantic matte or visual acceptance"
    return records


def _roto_video(stage, path, inputs, record, profile, *, mask, method, model, key, key_tolerance, key_softness,
                erode_px, feather_px, source_alpha_role, start, duration, fps, width, temporal, policy, reason, outputs):
    ffmpeg, ffprobe = _media_tools(); commands = []
    probe = json.loads(_run([ffprobe, "-v", "error", "-show_streams", "-of", "json", path], commands))
    streams = [row for row in probe.get("streams", []) if row.get("codec_type") == "video"]
    if len(streams) != 1: raise ValueError("Rotoscoping requires one selected real video stream")
    stream = streams[0]; rate = _rate(fps if fps is not None else stream.get("avg_frame_rate"))
    start = _finite(start, "start seconds", 0)
    if duration is not None: duration = _finite(duration, "duration seconds", .000001)
    if width is not None: _integer(width, "extraction width", 2)
    for name in ("frames_in", "frames_rgba", "frames_background"): (stage/name).mkdir()
    command = [ffmpeg, "-v", "error", "-threads", "1"]
    if stream.get("codec_name") == "vp9" and str(stream.get("tags", {}).get("alpha_mode", "0")) == "1":
        command.extend(["-c:v", "libvpx-vp9"])
    command.extend(["-i", str(path), "-ss", format(start, ".12f")])
    if duration is not None: command.extend(["-t", format(duration, ".12f")])
    filters = ["fps="+str(rate)]
    if width is not None: filters.append(f"scale={width}:-2:flags=lanczos")
    command.extend(["-vf", ",".join(filters), "-pix_fmt", "rgba", "-start_number", "0", "-threads", "1", str(stage/"frames_in/frame_%08d.png")])
    _run(command, commands)
    paths = sorted((stage/"frames_in").glob("frame_*.png"))
    if not paths: raise ValueError("The requested video interval yielded no frames")
    if isinstance(mask, list) and len(mask) != len(paths): raise ValueError("Per-frame masks must cover every extracted source frame")
    foreground, background, fg_paths, frame_reports = [], [], [], []
    previous = previous_rgb = extracted_size = size = None
    for index, source_path in enumerate(paths):
        with Image.open(source_path) as opened: image = opened.convert("RGBA")
        if extracted_size is None: extracted_size = image.size; size = ((image.width+1)//2*2, (image.height+1)//2*2)
        if image.size != extracted_size: raise ValueError("Decoded source dimensions changed")
        # User masks and flow remain in source coordinates. Padding never
        # creates a false silhouette or changes the expected user-mask size.
        alpha, selection = matte(image, inputs, mask=mask[index] if isinstance(mask, list) else mask,
            method=method, model=model, key=key, key_tolerance=key_tolerance, key_softness=key_softness,
            erode_px=erode_px, feather_px=0, video=True, source_alpha_role=source_alpha_role)
        blended, stability = stabilize_alpha(alpha, previous, current_rgb=image, previous_rgb=previous_rgb, method=temporal)
        # Main-contour threshold/close/fill already ran before stabilization.
        # Repeating that threshold would erase all continuous blend coverage.
        alpha = clean_alpha(blended, erode_px=0, feather_px=feather_px, solid=False)
        previous, previous_rgb = alpha, image
        prepared, receipt = _prepare_colour(image, profile, policy=policy, reason=reason)
        subject = prepared.copy(); subject.putalpha(alpha)
        fg = Image.new("RGBA", size); fg.alpha_composite(subject, (0, 0))
        bg = Image.new("RGBA", size, profile["palette"]["base"]); bg.alpha_composite(prepared, (0, 0)); bg = bg.convert("RGB")
        fg_name, bg_name = f"frames_rgba/frame_{index:08d}.png", f"frames_background/frame_{index:08d}.png"
        _save_png(stage, fg_name, fg, receipt, "solid contour then continuous temporal coverage, feather and explicit codec padding", outputs)
        _save_png(stage, bg_name, bg, receipt, "matching opaque background at the same source timestamp", outputs)
        foreground.append({"index": index, "path": fg_name, "sha256": outputs[fg_name]["sha256"]})
        background.append({"index": index, "path": bg_name, "sha256": outputs[bg_name]["sha256"]}); fg_paths.append(stage/fg_name)
        frame_reports.append({"index": index, "local_timestamp": str(Fraction(index, 1)/rate), "source_png_sha256": file_sha256(source_path),
            "matting": selection, "temporal": stability, "final_cleanup": {"feather_px": feather_px, "solid_threshold_repeated": False},
            "alpha": legacy._alpha_statistics(fg.getchannel("A")),
            "output_padding": {"right": size[0]-image.width, "bottom": size[1]-image.height, "applied_after_matting": True}})
        outputs[source_path.relative_to(stage).as_posix()] = {"sha256": file_sha256(source_path), "size_bytes": source_path.stat().st_size,
                                                             "dimensions": list(image.size), "mode": "RGBA"}
    identity = {"manifest_sha256": inputs.primary["sha256"], "asset_id": record["id"], "sha256": record["sha256"], "start_seconds": str(Fraction(str(start)))}
    _sequence(stage, "foreground.sequence.json", "RGBA", foreground, size, rate, identity, profile, outputs)
    _sequence(stage, "background.sequence.json", "RGB", background, size, rate, identity, profile, outputs)
    _run([ffmpeg, "-v", "error", "-framerate", str(rate), "-start_number", "0", "-i", stage/"frames_rgba/frame_%08d.png",
          "-c:v", "libvpx-vp9", "-threads", "1", "-g", "1", "-pix_fmt", "yuva420p", "-auto-alt-ref", "0", "-lossless", "1", "-an", stage/"fg_alpha.webm"], commands)
    _run([ffmpeg, "-v", "error", "-framerate", str(rate), "-start_number", "0", "-i", stage/"frames_background/frame_%08d.png",
          "-c:v", "libx264", "-threads", "1", "-g", "1", "-keyint_min", "1", "-bf", "0", "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-crf", "17", "-an", stage/"bg_source.mp4"], commands)
    verified = verify_video_pair(stage, fg_paths, rate, commands)
    for name in ("fg_alpha.webm", "bg_source.mp4"):
        outputs[name] = {"sha256": file_sha256(stage/name), "size_bytes": (stage/name).stat().st_size, "frame_count": len(paths)}
    with Image.open(fg_paths[0]) as first: _save_png(stage, "checkerboard.png", _checkerboard(first, profile), None, None, outputs)
    geometry = {"source_size": [stream["width"], stream["height"]], "source_origin": [0, 0], "extracted_size": list(extracted_size),
        "output_size": list(size), "right_bottom_even_padding": extracted_size != size,
        "right_bottom_padding_pixels": [size[0]-extracted_size[0], size[1]-extracted_size[1]], "requested_width": width}
    return geometry, {"source_video": {name: stream.get(name) for name in ("codec_name", "avg_frame_rate", "pix_fmt", "color_range", "color_space", "color_transfer", "color_primaries")},
        "fps": str(rate), "requested_start_seconds": str(Fraction(str(start))), "requested_duration_seconds": duration,
        "frame_count": len(paths), "frames": frame_reports, "exports": verified, "commands": commands,
        "audio": "Source audio remains in the original; paired compositing tracks intentionally contain no audio",
        "timing": "Matching local-zero sequences with explicit original trim and any requested rate conversion"}


def puppet_matrices(rig, frame):
    """Pure joint evaluation. Every pivot is in original-source pixel space."""
    time = _finite(frame, "puppet frame"); parts = {part["id"]: part for part in rig["parts"]}; resolved = {}; visiting = set()
    def evaluate(identity):
        if identity in resolved: return resolved[identity]
        if identity in visiting or identity not in parts: raise ValueError("Puppet parent graph is missing a part or contains a cycle")
        visiting.add(identity); part = parts[identity]; x, y = part["pivot_source_pixels"]
        if rig["animation"]["kind"] == "two_step": angle = part["pose_degrees"][int(math.floor(time+.5))%2]
        else: angle = part["amplitude_degrees"]*math.sin(math.tau*time/part["period_frames"]+part["phase_radians"])
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        matrix = np.array([[c, -s, x-c*x+s*y], [s, c, y-s*x-c*y], [0, 0, 1]], np.float64)
        if part["parent"] is not None: matrix = evaluate(part["parent"]) @ matrix
        visiting.remove(identity); resolved[identity] = matrix; return matrix
    for identity in parts: evaluate(identity)
    return resolved


def _render_puppet(images, rig, frame):
    size = tuple(rig["source_size"]); samples = rig["animation"]["motion_blur_subframes"]
    shutter = rig["animation"]["shutter_frames"]
    accumulated = np.zeros((size[1], size[0], 4), np.float32)
    for offset in np.linspace(-shutter/2, shutter/2, samples) if samples > 1 else [0]:
        matrices = puppet_matrices(rig, frame+float(offset)); canvas = Image.new("RGBA", size)
        for part in rig["parts"]:
            inverse = np.linalg.inv(matrices[part["id"]])
            # Associated-alpha sampling avoids pulling invisible RGB into edges.
            packed = images[part["id"]].convert("RGBa")
            warped = packed.transform(size, Image.Transform.AFFINE, tuple(inverse[:2].ravel()), Image.Resampling.BICUBIC, fillcolor=(0, 0, 0, 0))
            canvas.alpha_composite(warped.convert("RGBA"))
        array = np.asarray(canvas, np.float32)/255; array[..., :3] *= array[..., 3:4]
        accumulated += array/samples
    alpha = np.clip(accumulated[..., 3:4], 0, 1)
    rgb = np.divide(accumulated[..., :3], alpha, out=np.zeros_like(accumulated[..., :3]), where=alpha > 1e-8)
    return Image.fromarray(np.uint8(np.rint(np.clip(np.concatenate((rgb, alpha), axis=-1), 0, 1)*255)), "RGBA")


def _puppet_outputs(stage, image, alpha, receipt, profile, inputs, record, parts, animation, outputs):
    if not isinstance(parts, list) or len(parts) < 2:
        raise ValueError("puppet_parts requires at least two authored masks/polygons and joint pivots; anatomy is never guessed")
    if animation is not None and not isinstance(animation, dict): raise ValueError("Puppet animation must be an object")
    animation = deepcopy(animation or {})
    if set(animation)-{"kind", "fps", "duration_seconds"}: raise ValueError("Puppet animation permits kind, fps and duration_seconds")
    kind = animation.get("kind", "micro_rotations")
    if kind not in {"micro_rotations", "two_step"}: raise ValueError("Puppet animation must be micro_rotations or two_step")
    rate = _rate(animation.get("fps", 12 if kind == "two_step" else 30))
    duration = _finite(animation.get("duration_seconds", 1.5), "puppet duration", .000001)
    count = math.ceil(Fraction(str(duration))*rate)
    amplitude = 4+4*min(1, float(profile["motion"]["overshoot"])/.25)
    period = max(2, round(float(rate)*1.5/max(.01, float(profile["motion"]["speed"]))))
    rig = {"schema": "documentary-paper-puppet/1", "source_size": list(image.size), "source_asset_id": record["id"],
        "source_sha256": record["sha256"], "look_profile_sha256": profile["_runtime"]["sha256"], "chapter_id": profile.get("_active_chapter"),
        "parts": [], "animation": {"kind": kind, "fps": str(rate), "duration_seconds": duration, "frame_count": count,
                                    "motion_blur_subframes": 1 if kind == "two_step" else 3, "shutter_frames": 0 if kind == "two_step" else .5},
        "scope": "Authored source masks, explicit joint pivots and real parent transforms; no anatomy inference"}
    images = {}; union = np.zeros((image.height, image.width), np.uint8)
    allowed = {"id", "part", "mask", "polygon", "pivot", "parent", "amplitude_degrees", "period_frames", "phase_radians", "pose_degrees"}
    for authored in parts:
        if not isinstance(authored, dict) or set(authored)-allowed or not {"id", "part", "pivot"} <= set(authored):
            raise ValueError("Each part needs id, role, source-pixel pivot and exactly one mask or polygon")
        identity = authored["id"]
        if not isinstance(identity, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", identity) or identity in images:
            raise ValueError("Puppet part IDs must be unique portable identifiers")
        if authored["part"] not in {"head", "torso", "arm", "prop"}: raise ValueError("Unknown puppet part role")
        pivot = authored["pivot"]
        if not isinstance(pivot, list) or len(pivot) != 2: raise ValueError("Pivot needs original x/y pixels")
        pivot = [_finite(pivot[0], "pivot x", 0, image.width), _finite(pivot[1], "pivot y", 0, image.height)]
        if ("mask" in authored) == ("polygon" in authored): raise ValueError("Part needs exactly one mask or polygon")
        if "mask" in authored:
            selected, evidence = _mask_asset(authored["mask"], inputs, image.size)
        else:
            polygon = authored["polygon"]
            if not isinstance(polygon, list) or len(polygon) < 3: raise ValueError("Part polygon needs at least three points")
            coordinates = []
            for point in polygon:
                if not isinstance(point, list) or len(point) != 2: raise ValueError("Polygon point needs x/y")
                coordinates.append((_finite(point[0], "polygon x", 0, image.width), _finite(point[1], "polygon y", 0, image.height)))
            selected = Image.new("L", image.size); ImageDraw.Draw(selected).polygon(coordinates, fill=255)
            evidence = {"method": "explicit_author_polygon", "points": deepcopy(polygon)}
        coverage = np.minimum(np.asarray(alpha), np.asarray(selected))
        if not coverage.any(): raise ValueError("Puppet part selection misses the actual subject")
        union = np.maximum(union, coverage); part = image.copy(); part.putalpha(Image.fromarray(coverage, "L"))
        name = "parts/"+identity+".png"
        images[identity] = _save_png(stage, name, part, receipt, "authored "+authored["part"]+" at original coordinates", outputs)
        amount = _finite(authored.get("amplitude_degrees", 0 if authored["part"] in {"torso", "prop"} else amplitude), "puppet amplitude", 0, 8)
        if amount and amount < 4: raise ValueError("Moving puppet parts use 4–8 degrees; zero keeps a rigid carrier")
        poses = authored.get("pose_degrees", [-amount, amount])
        if not isinstance(poses, list) or len(poses) != 2: raise ValueError("Two-step poses need two angles")
        poses = [_finite(value, "pose angle", -8, 8) for value in poses]
        parent = authored.get("parent")
        if parent is not None and not isinstance(parent, str): raise ValueError("Parent must identify another actual part")
        rig["parts"].append({"id": identity, "part": authored["part"], "path": name, "sha256": outputs[name]["sha256"],
            "parent": parent, "pivot_source_pixels": pivot, "pivot": [pivot[0]/image.width, pivot[1]/image.height],
            "mask_evidence": evidence, "alpha": legacy._alpha_statistics(Image.fromarray(coverage, "L")),
            "amplitude_degrees": amount, "period_frames": _integer(authored.get("period_frames", period), "puppet period", 2),
            "phase_radians": _finite(authored.get("phase_radians", 0), "puppet phase"), "pose_degrees": poses})
    puppet_matrices(rig, 0)  # Validate all parent references and cycles before frame production.
    rig["subject_coverage"] = {"source_nonzero_pixels": int(np.count_nonzero(np.asarray(alpha))), "parts_union_pixels": int(np.count_nonzero(union)),
        "uncovered_source_pixels": int(np.count_nonzero((np.asarray(alpha) > 0) & (union == 0))),
        "scope": "Missing areas remain visible for review; the studio does not invent unselected body parts"}
    rows = []
    for frame in range(count):
        picture = _render_puppet(images, rig, frame); name = f"puppet_frames/frame_{frame:08d}.png"
        _save_png(stage, name, picture, receipt, "parent-aware paper puppet at the recorded shutter", outputs)
        rows.append({"index": frame, "path": name, "sha256": outputs[name]["sha256"]})
    source = {"manifest_sha256": inputs.primary["sha256"], "asset_id": record["id"], "sha256": record["sha256"], "start_seconds": "0"}
    _sequence(stage, "puppet.sequence.json", "RGBA", rows, image.size, rate, source, profile, outputs)
    _json(stage/"puppet_rig.json", rig); outputs["puppet_rig.json"] = {"sha256": file_sha256(stage/"puppet_rig.json"),
        "size_bytes": (stage/"puppet_rig.json").stat().st_size, "schema": rig["schema"]}
    with Image.open(stage/rows[0]["path"]) as first: _save_png(stage, "checkerboard.png", _checkerboard(first, profile), None, None, outputs)
    return {"source_size": list(image.size), "source_origin": [0, 0], "output_size": list(image.size)}, {"rig": rig, "sequence": "puppet.sequence.json", "evaluated_frames": count}


def process_cutout(source, output_dir, look_profile, mode="clean", mask=None, *, look_chapter=None,
                   method="auto", model=None, key="#808080", key_tolerance=.1, key_softness=.05,
                   erode_px=1, feather_px=.8, border_px=16, placement="ground", seed=0,
                   inpaint="auto", temporal="auto", start=0, duration=None, fps=None, width=None,
                   parts=None, animation=None, source_alpha_role="auto", pregrade_policy="error", pregrade_reason=None):
    """Prepare one licensed local source into a new atomic output directory.

    source: {manifest, asset_id, image_provenance?}. A mask is an ID, a separate
    {manifest, asset_id}, or one reference per extracted video frame.
    """
    if mode not in MODES: raise ValueError("Unknown collage cutout mode")
    if not isinstance(source, dict) or set(source)-{"manifest", "asset_id", "image_provenance"} or not {"manifest", "asset_id"} <= set(source):
        raise ValueError("Source requires manifest and asset_id; loose paths do not establish rights")
    if pregrade_policy not in {"error", "preserve_existing"}: raise ValueError("Unknown existing-pregrade policy")
    if pregrade_policy == "preserve_existing" and (not isinstance(pregrade_reason, str) or not pregrade_reason.strip()):
        raise ValueError("Preserving a different treatment requires an explicit reason")
    _integer(seed, "seed"); _finite(border_px, "border_px", 14, 18)
    # Validate cleanup even if an otherwise successful route could hide it.
    clean_alpha(Image.new("L", (7, 7), 255), erode_px=erode_px, feather_px=feather_px)
    profile = _active_profile(look_profile, look_chapter); inputs = _Inputs(source["manifest"])
    _, record, path = inputs.asset(source["asset_id"])
    if record["kind"] not in ({"video"} if mode == "roto_video" else {"photo", "cutout", "texture"}):
        raise ValueError("Use a video asset for roto_video or photo/cutout/texture for still modes; official logos have a separate vector route")
    out = Path(output_dir).expanduser().absolute()
    if out.is_symlink() or out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("Use a new or empty output directory; existing results are preserved")
    out.parent.mkdir(parents=True, exist_ok=True); stage = Path(tempfile.mkdtemp(prefix=".collage-cutout-", dir=out.parent)); outputs = {}
    profile_record = profile_evidence(profile)
    processing_files = [Path(__file__).resolve(), Path(legacy.__file__).resolve(), Path(__file__).parent/"asset_manifest.py",
                        Path(__file__).parent/"compositor/collage_looks.py", Path(__file__).parent/"compositor/finishing.py"]
    processor = {str(file): file_sha256(file) for file in processing_files}
    report = {"schema": SCHEMA, "mode": mode, "source": record, "manifest_sha256": inputs.primary["sha256"],
        "profile": profile_record, "chapter_id": profile.get("_active_chapter"), "processor_sources": processor,
        "tools": {"python": sys.version.split()[0], "pillow": PIL.__version__, "numpy": np.__version__},
        "parameters": {"method_requested": method, "source_alpha_role": source_alpha_role, "seed": seed,
                       "erode_px": erode_px, "feather_px": feather_px}, "outputs": outputs,
        "gate1": "unreviewed", "notice": "Prepared assets and measured hashes do not prove visual quality, ownership or authenticity"}
    try:
        if mode == "roto_video":
            geometry, details = _roto_video(stage, path, inputs, record, profile, mask=mask, method=method, model=model,
                key=key, key_tolerance=key_tolerance, key_softness=key_softness, erode_px=erode_px, feather_px=feather_px,
                source_alpha_role=source_alpha_role, start=start, duration=duration, fps=fps, width=width, temporal=temporal,
                policy=pregrade_policy, reason=pregrade_reason, outputs=outputs)
        else:
            image, source_info, prior = _open_image(path, record["sha256"])
            padding = _provider_evidence(source, inputs, record, image)
            image, prior = _adopt_provider_pregrade(image, padding, profile)
            alpha, selection = matte(image, inputs, mask=mask, method=method, model=model, key=key, key_tolerance=key_tolerance,
                key_softness=key_softness, erode_px=erode_px, feather_px=feather_px, source_alpha_role=source_alpha_role, padding_evidence=padding)
            image, receipt = _prepare_colour(image, profile, policy=pregrade_policy, reason=pregrade_reason)
            report.update(source_image=source_info, matting=selection, source_pregrade=prior, pregrade=receipt)
            report["parameters"]["method_used"] = selection["method_used"]
            if mode == "puppet_parts":
                geometry, details = _puppet_outputs(stage, image, alpha, receipt, profile, inputs, record, parts, animation, outputs)
            else:
                geometry, details = _still_outputs(stage, image, alpha, receipt, profile, mode,
                    border_px=border_px, placement=placement, seed=seed, inpaint=inpaint, outputs=outputs)
        report.update(geometry=geometry, details=details, input_evidence=inputs.evidence())
        inputs.verify()
        for file, expected in {**profile_record["assets"], **processor}.items():
            if file_sha256(file) != expected: raise ValueError("Profile or processor changed during asset preparation")
        _json(stage/"provenance.json", report)
        if out.is_symlink() or out.exists() and (not out.is_dir() or any(out.iterdir())):
            raise ValueError("Output changed during processing; existing artifacts are preserved")
        if out.exists(): out.rmdir()
        os.replace(stage, out)
        return report
    finally:
        if stage.exists(): shutil.rmtree(stage)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True); parser.add_argument("--asset", required=True)
    parser.add_argument("--look-profile", required=True); parser.add_argument("--look-chapter")
    parser.add_argument("--mode", choices=MODES, default="clean"); parser.add_argument("--out", required=True)
    parser.add_argument("--options", help="Local JSON object with mode, mask, model, part and animation options")
    parser.add_argument("--image-provenance", help="Local JSON object: path, sha256, image asset_id")
    args = parser.parse_args(argv)
    try:
        options = _read_json(args.options) if args.options else {}
        if not isinstance(options, dict): raise ValueError("Studio options must be a JSON object")
        if set(options) & {"source", "output_dir", "look_profile", "mode", "look_chapter"}:
            raise ValueError("Use explicit CLI arguments for source, output, profile, mode and chapter")
        source = {"manifest": args.manifest, "asset_id": args.asset}
        if args.image_provenance: source["image_provenance"] = _read_json(args.image_provenance)
        report = process_cutout(source, args.out, args.look_profile, args.mode, look_chapter=args.look_chapter, **options)
        print(json.dumps({"status": "prepared", "mode": args.mode, "output": str(Path(args.out).absolute()),
            "provenance": str(Path(args.out).absolute()/"provenance.json"), "outputs": len(report["outputs"]), "gate1": report["gate1"]}, indent=2))
        return 0
    except (ValueError, OSError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr); return 2


if __name__ == "__main__": raise SystemExit(main())
