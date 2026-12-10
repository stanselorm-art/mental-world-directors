#!/usr/bin/env python3
"""Brand-derived tactile assets with actual geometry and local source receipts.

Paper, Polaroid and alternating broadsheet/ledger concepts are adapted from
99phx/documentary-collage-motion, scripts/tactile_studio.py, within its
skills/documentary-collage-motion/ directory at commit
c2c32f4f26680fad736008cfea066403c24473c7. References 04-cutout-and-rotoscoping.md,
06-assets-and-prompts.md and 09-v2-physical-craft-and-seams.md inform layering
and source handling. Copyright (c) 2026 Paul Dantas, MIT; retained notice:
third_party/documentary-collage-motion/LICENSE.

Upstream has no museum-frame, ribbon, occluder-window, Voronoi-crumple or
diagram-variant functions. Those algorithms below are original implementations
of the integration brief. Pillow replaces upstream OpenCV paper interpolation;
licensed profile fonts replace macOS font discovery. No output claims to be a
real historical document, publication, patent or photograph.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageOps, PngImagePlugin

from asset_manifest import confined_file, file_sha256, load_manifest, require_asset
from look_profile import load_profile
from compositor.collage_looks import (PRE_GRADE_MARKER, _read_marker, grade_identity,
                                     pregrade_asset, profile_for_chapter, stamp_pregrade)
from compositor.typography import render_type

SCHEMA = "documentary-tactile-props/1"
SOURCE_COMMIT = "c2c32f4f26680fad736008cfea066403c24473c7"
KINDS = ("polaroid", "stopmotion_sheets", "museum_frame", "sculptural_ribbon",
         "occluder_window", "crumple_sprites", "texture", "diagram_variants")
NOTICE = ("Original illustrative procedural assets. Input rights are verified local declarations, "
          "not authenticated ownership. Technical evidence does not approve appearance; Gate 1 inspection is required.")
JOB_FIELDS = {
    "polaroid": {"source", "caption", "tag", "fit"},
    "stopmotion_sheets": {"topic"},
    "museum_frame": {"border_fraction", "mount_fraction", "fillet_fraction", "frame_role"},
    "sculptural_ribbon": {"shells"},
    "occluder_window": {"variant"},
    "crumple_sprites": {"states", "source"},
    "texture": {"texture", "opacity"},
    "diagram_variants": {"source"},
}


def _number(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label} must be finite and between {low} and {high}")
    return float(value)


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 and c != "\n" for c in value):
        raise ValueError(f"{label} must be nonempty text without control characters")
    return value.strip()


def _size(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2 or any(type(n) is not int or n < 32 for n in value) or math.prod(value) > 16_777_216:
        raise ValueError("Prop size needs two integers of at least 32 pixels and at most 16 million total pixels")
    return tuple(value)


def _local(value):
    if not isinstance(value, (str, os.PathLike)) or "://" in str(value) or any(ord(c) < 32 for c in str(value)):
        raise ValueError("Use a real local path")
    path = Path(value).expanduser().absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Tactile paths may not follow symbolic links")
    return path


def _json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")


def _profile(value, chapter):
    if isinstance(value, dict):
        runtime = value.get("_runtime", {})
        if not runtime.get("profile_path"):
            raise ValueError("Use a profile path or the result of load_profile")
        loaded = load_profile(runtime["profile_path"])
        if loaded["_runtime"]["sha256"] != runtime.get("sha256"):
            raise ValueError("The actual look profile changed")
        chapter = chapter or value.get("_active_chapter")
    else:
        loaded = load_profile(_local(value))
    return profile_for_chapter(loaded, chapter)


def _colour(profile, role):
    if not isinstance(role, str) or role not in profile["palette"]:
        raise ValueError("A prop colour must name an actual profile palette role")
    return np.asarray(ImageColor.getrgb(profile["palette"][role]), np.float32)/255


def _rgb(profile, role):
    return tuple(np.rint(_colour(profile, role)*255).astype(np.uint8).tolist())


def _image(rgb, alpha=None):
    rgb = np.asarray(rgb, np.float32)
    if alpha is None:
        alpha = np.ones(rgb.shape[:2], np.float32)
    rgba = np.concatenate((rgb, np.asarray(alpha)[..., None]), axis=2)
    return Image.fromarray(np.uint8(np.rint(np.clip(rgba, 0, 1)*255)), "RGBA")


def _noise(size, seed):
    """Multiscale paper fibres, never Voronoi cells on a flat background."""
    w, h = size
    rng = np.random.default_rng(seed)
    field = np.zeros((h, w), np.float32)
    for divisor, weight in ((72, .46), (24, .28), (7, .16)):
        low = rng.normal(0, 1, (max(2, math.ceil(h/divisor)), max(2, math.ceil(w/divisor)))).astype(np.float32)
        field += np.asarray(Image.fromarray(low, "F").resize(size, Image.Resampling.BICUBIC), np.float32)*weight
    field += rng.normal(0, .10, (h, w)).astype(np.float32)
    field += rng.normal(0, .05, (h, 1)).astype(np.float32)
    field -= float(field.mean())
    return np.clip(field, -2.5, 2.5)


def _paper(size, profile, seed, *, role="paper", aged=False):
    w, h = size
    strength = float(profile["textures"]["strength"])
    rgb = np.broadcast_to(_colour(profile, role), (h, w, 3)).copy()
    rgb *= 1+_noise(size, seed)[..., None]*strength*.9
    if aged:
        yy, xx = np.mgrid[:h, :w]
        edge = np.minimum.reduce((xx, yy, w-1-xx, h-1-yy))/min(size)
        aging = np.exp(-edge/.045)*min(.16, .04+strength)
        rgb = rgb*(1-aging[..., None])+_colour(profile, "paper_ink")*aging[..., None]*.35
    return _image(rgb)


def _label(canvas, text, box, profile, *, role="text", color_role="paper_ink", maximum=28):
    x, y, w, h = map(round, box)
    if min(x, y) < 0 or min(w, h) <= 0 or x+w > canvas.width or y+h > canvas.height:
        raise ValueError("A prop caption box must fit its actual canvas")
    text = _text(text, "Prop caption")
    for pixels in range(max(8, int(maximum)), 7, -1):
        spec = {"size": [w, h], "text": text, "font": profile["_runtime"]["fonts"][role],
                "font_size": pixels, "color": profile["palette"][color_role], "padding": 2,
                "tracking": profile["component_skin"]["tracking"],
                "line_spacing": profile["component_skin"]["line_spacing"], "wrap": True,
                "vertical_align": "middle"}
        try:
            raster = render_type(spec, frame=0, fps=30, asset_root=profile["_runtime"]["root"])
            break
        except ValueError as exc:
            if "overflow" not in str(exc).lower():
                raise
    else:
        raise ValueError("The complete authored caption does not fit; recompose instead of truncating it")
    canvas.alpha_composite(raster, (x, y))
    return {"text": text, "box": [x, y, w, h], "font_role": role,
            "font_sha256": profile["fonts"][role]["sha256"], "font_size": pixels,
            "color_role": color_role, "words": deepcopy(raster.info["words"])}


def _prepared(image, profile, *, prior=None, operation=None):
    if prior is None:
        return pregrade_asset(image, profile)
    return stamp_pregrade(image, prior, operation=operation)


def _composition_receipt(image, paper_receipt, source_receipt, operation):
    if paper_receipt is None and source_receipt is None:
        return image, None
    receipt = deepcopy(paper_receipt or source_receipt)
    receipt["composition_treatments"] = [
        {"role": "paper_and_type", "grade_identity": paper_receipt["grade_identity"] if paper_receipt else None,
         "pregrade_applied": paper_receipt is not None},
        {"role": "authorized_source", "receipt": deepcopy(source_receipt)}]
    return stamp_pregrade(image, receipt, operation=operation)


def _save(image, stage, filename, role, extra=None):
    path = stage/filename
    chunks = PngImagePlugin.PngInfo()
    if PRE_GRADE_MARKER in image.info:
        chunks.add_text(PRE_GRADE_MARKER, image.info[PRE_GRADE_MARKER])
    if image.mode in {"RGB", "RGBA"}:
        chunks.add(b"sRGB", b"\x00")
    with path.open("xb") as stream:
        image.save(stream, format="PNG", pnginfo=chunks, compress_level=6)
    result = {"role": role, "path": filename, "sha256": file_sha256(path),
              "size_bytes": path.stat().st_size, "size": list(image.size), "mode": image.mode}
    if image.mode == "RGBA":
        alpha = np.asarray(image.getchannel("A"))
        bounds = image.getchannel("A").getbbox()
        result["alpha"] = {"transparent_pixels": int(np.count_nonzero(alpha == 0)),
                           "opaque_pixels": int(np.count_nonzero(alpha == 255)),
                           "bounds": list(bounds) if bounds else None}
    if image.info.get("asset_pregrade"):
        result["pregrade"] = deepcopy(image.info["asset_pregrade"])
    if extra:
        result.update(extra)
    return result


def _input(source, stage, ident, *, diagram=False):
    allowed = {"manifest", "asset_id", "pregrade_policy", "pregrade_reason"}
    if not isinstance(source, dict) or set(source)-allowed or not {"manifest", "asset_id"} <= set(source):
        raise ValueError("Source needs an existing asset manifest and exact asset_id")
    policy = source.get("pregrade_policy", "error")
    if policy not in {"error", "preserve_existing"}:
        raise ValueError("Unknown existing-source pregrade policy")
    if policy == "preserve_existing":
        _text(source.get("pregrade_reason"), "Pregrade preservation reason")
    loaded = load_manifest(_local(source["manifest"]))
    record, path = require_asset(loaded, source["asset_id"])
    if record["kind"] not in {"photo", "cutout", "texture"}:
        raise ValueError("A tactile source must be an authorized still image")
    if diagram and record["rights"]["status"] != "public_domain" and record["source"]["kind"] not in {"owned", "user", "user_supplied", "original_procedural"}:
        raise ValueError("Diagram variants require a user-supplied/original or declared public-domain diagram")
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != record["sha256"]:
        raise ValueError("Source image changed after manifest validation")
    if len(data) > 64*1024*1024:
        raise ValueError("Source image exceeds 64 MiB")
    with Image.open(BytesIO(data)) as opened:
        if getattr(opened, "n_frames", 1) != 1 or opened.width*opened.height > 16_777_216:
            raise ValueError("Use one source still of at most 16 million pixels")
        prior = _read_marker(opened.convert("RGBA"))
        image = ImageOps.exif_transpose(opened)
        orientation = opened.getexif().get(274, 1)
        icc = opened.info.get("icc_profile")
        if icc:
            from PIL import ImageCms
            alpha = image.convert("RGBA").getchannel("A")
            original_rgb = image.convert("RGB").tobytes()
            color_source = image if image.mode in {"RGB", "CMYK", "LAB", "L"} else image.convert("RGB")
            try:
                image = ImageCms.profileToProfile(color_source, ImageCms.ImageCmsProfile(BytesIO(icc)),
                    ImageCms.createProfile("sRGB"), outputMode="RGB").convert("RGBA")
            except Exception as exc:
                raise ValueError("The source ICC profile cannot be converted to sRGB") from exc
            image.putalpha(alpha)
            if prior and image.convert("RGB").tobytes() != original_rgb:
                raise ValueError("ICC conversion changes an already-pregraded source; use its retained unprepared original")
        else:
            image = image.convert("RGBA")
        if prior:
            image, prior = stamp_pregrade(image, prior, operation="EXIF orientation and verified source colour handling")
    original = stage/"sources"/(ident+"-"+digest[:16]+path.suffix.lower())
    original.parent.mkdir(parents=True, exist_ok=True)
    original.write_bytes(data)
    evidence = []
    if record["rights"].get("evidence_path"):
        proof = confined_file(loaded["root"], record["rights"]["evidence_path"])
        proof_bytes = proof.read_bytes()
        proof_sha = hashlib.sha256(proof_bytes).hexdigest()
        if proof_sha != record["rights"]["evidence_sha256"]:
            raise ValueError("Source rights evidence changed")
        copy = stage/"sources"/(ident+"-rights-"+proof_sha[:16]+proof.suffix.lower())
        copy.write_bytes(proof_bytes)
        evidence.append({"path": copy.relative_to(stage).as_posix(), "sha256": proof_sha})
    return image, {"manifest_path": str(loaded["path"]), "manifest_sha256": loaded["sha256"],
        "asset_id": record["id"], "source_path": str(path),
        "original": {"path": original.relative_to(stage).as_posix(), "sha256": digest},
        "source": deepcopy(record["source"]), "rights": deepcopy(record["rights"]), "rights_evidence": evidence,
        "source_pregrade": prior, "exif_orientation": orientation, "icc_conversion": bool(icc)}, source


def _prepare_source(image, profile, request):
    if not profile.get("look_preset"):
        prior = _read_marker(image)
        if prior:
            identity = grade_identity(profile)
            same = prior.get("grade_identity") == identity and prior.get("chapter_id") is None
            if not same and request.get("pregrade_policy") != "preserve_existing":
                raise ValueError("Source is already prepared for a different grade/chapter; explicitly preserve its treatment")
            receipt = {**deepcopy(prior), "application": "already_applied" if same else "preserved_existing_treatment",
                       "requested_grade_identity": identity, "requested_chapter_id": None}
            if not same:
                receipt["preservation_reason"] = _text(request.get("pregrade_reason"), "Pregrade preservation reason")
            return image, receipt
    return pregrade_asset(image, profile, existing=request.get("pregrade_policy", "error"),
                          reason=request.get("pregrade_reason"))


def _polaroid(job, size, profile, seed, stage):
    source, provenance, request = _input(job["source"], stage, job["id"])
    source, source_receipt = _prepare_source(source, profile, request)
    fit = job.get("fit", "contain")
    if fit not in {"contain", "cover"}:
        raise ValueError("Polaroid fit must be contain or explicitly authored cover")
    w, h = size
    x, y = round(w*.058), round(h*.052)
    ww, hh = w-2*x, round(h*.712)
    card = _paper(size, profile, seed, aged=True)
    draw = ImageDraw.Draw(card)
    stroke = max(1, round(profile["component_skin"]["line_width"]))
    draw.rectangle([x-1, y-1, x+ww, y+hh], fill=_rgb(profile, "base")+(255,))
    draw.rectangle([1, 1, w-2, h-2], outline=_rgb(profile, "paper_ink")+(255,), width=stroke)
    captions = []
    if job.get("tag"):
        captions.append(_label(card, job["tag"], (x, h*.785, ww, h*.055), profile,
                               role="numerals", maximum=max(10, h*.032)))
    captions.append(_label(card, job["caption"], (x, h*.85, ww, h*.105), profile,
                           role="display", maximum=max(12, h*.055)))
    card, paper_receipt = _prepared(card, profile)
    part = (ImageOps.contain(source, (ww, hh), Image.Resampling.LANCZOS) if fit == "contain" else
            ImageOps.fit(source, (ww, hh), Image.Resampling.LANCZOS))
    position = (x+(ww-part.width)//2, y+(hh-part.height)//2)
    card.alpha_composite(part, position)
    card, _ = _composition_receipt(card, paper_receipt, source_receipt,
        "Compose independently prepared paper/type and authorized image; preserve explicit source treatment")
    return [("polaroid", card, {})], {"source": provenance, "window": [x, y, ww, hh],
        "photo_box": [*position, part.width, part.height], "fit": fit, "source_cropped": fit == "cover",
        "captions": captions, "algorithm": "Adapted matte paper and Polaroid layout; exact brand fonts and no fixed sepia filter"}


def _sheets(job, size, profile, seed, stage):
    topic = _text(job.get("topic", "ILLUSTRATIVE RECORD"), "Sheet topic")
    mastheads = ("FICTIONAL FIELD NOTES A", "ILLUSTRATIVE LEDGER B",
                 "FICTIONAL FIELD NOTES C", "ILLUSTRATIVE LEDGER D")
    rotation_scale = .65+.35*float(profile["motion"]["speed"])
    angles = [value*rotation_scale for value in (-5.5, 4.8, -3.2, 6.2)]
    outputs, records = [], []
    w, h = size
    for index, (masthead, angle) in enumerate(zip(mastheads, angles)):
        radians = math.radians(angle)
        cw = math.ceil(abs(w*math.cos(radians))+abs(h*math.sin(radians)))+12
        ch = math.ceil(abs(h*math.cos(radians))+abs(w*math.sin(radians)))+12
        page = _paper((cw, ch), profile, seed+index*71, aged=True)
        draw = ImageDraw.Draw(page)
        left, top = (cw-w)//2, (ch-h)//2
        pad = max(8, round(w*.065))
        texts = [_label(page, masthead, (left+pad, top+h*.035, w-2*pad, h*.12), profile,
                        role="display", maximum=max(12, w*.07)),
                 _label(page, topic, (left+pad, top+h*.17, w-2*pad, h*.08), profile,
                        maximum=max(10, w*.028))]
        ink, accent = _rgb(profile, "paper_ink"), _rgb(profile, "primary_accent")
        line = max(1, round(profile["component_skin"]["line_width"]*.5))
        draw.line([(left+pad, top+h*.16), (left+w-pad, top+h*.16)], fill=ink, width=line)
        style = "broadsheet" if index%2 == 0 else "ledger"
        if style == "broadsheet":
            column_width = (w-2*pad)/3
            for column in range(3):
                xx = left+pad+column*column_width
                if column:
                    draw.line([(xx-4, top+h*.29), (xx-4, top+h*.94)], fill=ink, width=1)
                texts.append(_label(page, f"STUDY {index+1} / {column+1}",
                    (xx, top+h*.29, column_width-9, h*.07), profile,
                    role="numerals", maximum=max(8, w*.024)))
                faint = tuple(round(a*.7+b*.3) for a, b in zip(ink, _rgb(profile, "paper")))
                for n in range(max(3, int(h/24))):
                    yy = top+h*.39+n*max(8, h*.026)
                    if yy >= top+h*.94:
                        break
                    length = column_width*(.58+.29*((n*7+column*3+index)%11)/10)
                    draw.line([(xx, yy), (xx+length-8, yy)], fill=faint, width=1+(n%4 == 0))
        else:
            for fraction in (0, .30, .58, .78, 1):
                xx = left+pad+(w-2*pad)*fraction
                draw.line([(xx, top+h*.29), (xx, top+h*.94)], fill=accent if fraction in (.30, .78) else ink, width=line)
            for n, fraction in enumerate(np.arange(.35, .94, .075)):
                yy = top+h*fraction
                draw.line([(left+pad, yy), (left+w-pad, yy)], fill=ink, width=1)
                texts.append(_label(page, "STUDY "+str(n+1),
                    (left+pad+4, yy-h*.047, (w-2*pad)*.29-8, h*.045), profile,
                    role="numerals", maximum=max(8, w*.022)))
                for mark in range((n+index)%5+2):
                    xx = left+pad+(w-2*pad)*.36+mark*max(3, w*.015)
                    draw.line([(xx, yy-h*.035), (xx, yy-h*.012)], fill=accent, width=line)
        page = page.rotate(angle, Image.Resampling.BICUBIC, expand=False, fillcolor=_rgb(profile, "paper")+(255,))
        page = page.crop(((cw-w)//2, (ch-h)//2, (cw-w)//2+w, (ch-h)//2+h))
        page, _ = _prepared(page, profile)
        outputs.append((f"sheet_{index+1:02d}", page, {}))
        records.append({"style": style, "rotation_degrees": angle, "masthead": masthead,
                        "illustrative": True, "real_publication": False,
                        "text_before_rotation": texts, "cover_canvas": [cw, ch]})
    return outputs, {"sheets": records,
        "disclosure": "Four original illustrative study sheets, symbolic marks only; no real masthead or purported financial accounts",
        "algorithm": "Adapted alternating broadsheet/ledger construction, with brand type, real rotation coverage and invented study layouts"}


def _frame(job, size, profile, seed, stage):
    w, h = size
    short = min(size)
    border = max(2, round(short*_number(job.get("border_fraction", .11), "Frame border fraction", .025, .22)))
    mount = max(2, round(short*_number(job.get("mount_fraction", .07), "Mount fraction", .015, .18)))
    fillet = max(1, round(short*_number(job.get("fillet_fraction", .012), "Fillet fraction", .002, .035)))
    inset = border+mount+fillet
    if 2*inset >= short-8:
        raise ValueError("Frame, mount and fillet leave no usable hollow centre")
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    distances = np.stack((xx, yy, w-1-xx, h-1-yy))
    side = np.argmin(distances, axis=0)
    distance = distances.min(axis=0)
    t = np.clip(distance/border, 0, 1)
    elevation = .55*np.sin(math.pi*t)**2+.20*np.sin(3*math.pi*t)**2-.06*np.exp(-((t-.22)/.025)**2)
    dy, dx = np.gradient(elevation)
    normals = np.stack((-dx*5, -dy*5, np.ones_like(dx)), axis=-1)
    normals /= np.linalg.norm(normals, axis=-1)[..., None]
    light = np.array([-.55, -.75, 1.1], np.float32)
    light /= np.linalg.norm(light)
    lambert = np.clip(normals@light, 0, 1)
    frame_role = job.get("frame_role", "primary_accent")
    rgb = _colour(profile, frame_role)*(.42+.58*lambert[..., None])
    rgb += _colour(profile, "paper")*(lambert**28)[..., None]*.16
    ordered = np.partition(distances, 1, axis=0)
    mitres = (ordered[1]-ordered[0] < .9)&(distance < border)
    rgb[mitres] *= .67
    mount_mask = (distance >= border)&(distance < border+mount)
    paper = np.asarray(_paper(size, profile, seed).convert("RGB"), np.float32)/255
    rgb[mount_mask] = paper[mount_mask]
    fillet_mask = (distance >= border+mount)&(distance < inset)
    rgb[fillet_mask] = _colour(profile, "base")*.7+_colour(profile, frame_role)*.3
    frame, _ = _prepared(_image(rgb, (distance < inset).astype(np.float32)), profile)
    aperture = Image.fromarray(np.uint8((distance >= inset)*255), "L")
    return [("frame", frame, {}), ("aperture_mask", aperture, {})], {
        "aperture": [inset, inset, w-2*inset, h-2*inset], "border_px": border,
        "mount_px": mount, "fillet_px": fillet, "frame_role": frame_role,
        "light_vector": light.tolist(), "mitre_pixels": int(np.count_nonzero(mitres)),
        "edge_sectors": [int(np.count_nonzero((side == n)&(distance < border))) for n in range(4)],
        "algorithm": "Original edge-distance moulding, directional normal shading and four mitred joints; genuinely transparent centre"}


def _ribbons(job, size, profile, seed, stage):
    w, h = size
    shells = job.get("shells", [
        {"center_y": .28, "amplitude": .13, "phase": .2, "tilt": -.10, "half_width": .16},
        {"center_y": .57, "amplitude": .16, "phase": 2.1, "tilt": .08, "half_width": .18},
        {"center_y": .83, "amplitude": .12, "phase": 4.1, "tilt": -.07, "half_width": .16}])
    if not isinstance(shells, list) or len(shells) < 2:
        raise ValueError("Sculptural ribbons need at least two authored overlapping shells")
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    canvas = np.asarray(_paper(size, profile, seed, role="base").convert("RGB"), np.float32)/255
    outputs, resolved = [], []
    for index, spec in enumerate(shells):
        if not isinstance(spec, dict) or set(spec) != {"center_y", "amplitude", "phase", "tilt", "half_width"}:
            raise ValueError("Each shell needs center_y, amplitude, phase, tilt and half_width")
        center = _number(spec["center_y"], "Shell centre", -.5, 1.5)
        amplitude = _number(spec["amplitude"], "Shell amplitude", 0, .4)
        phase = _number(spec["phase"], "Shell phase", -100, 100)
        tilt = _number(spec["tilt"], "Shell tilt", -.5, .5)
        half = _number(spec["half_width"], "Shell half-width", .03, .45)*h
        curve = h*(center+amplitude*np.sin(xx/w*math.pi*1.7+phase)+tilt*(xx/w-.5))
        u = (yy-curve)/half
        alpha = np.clip((1-np.abs(u))*min(half, 2.5), 0, 1)
        cylinder = np.sqrt(np.clip(1-u*u, 0, 1))
        dy, dx = np.gradient(cylinder)
        normals = np.stack((-dx*half*.65, -dy*half*.65, np.ones_like(dx)), axis=-1)
        normals /= np.linalg.norm(normals, axis=-1)[..., None]
        light = np.array([-.45, -.75, 1.2], np.float32)
        light /= np.linalg.norm(light)
        diffuse = np.clip(normals@light, 0, 1)
        rgb = (_colour(profile, "base")*.88+_colour(profile, "primary_accent")*.12)*(.42+.58*diffuse[..., None])
        edge = np.exp(-((u+.98)*half/1.15)**2)
        rgb += _colour(profile, "ink")*(diffuse**38*.10+edge*.20)[..., None]
        rgb *= 1+_noise(size, seed+index*31)[..., None]*profile["textures"]["strength"]*.3
        mask = Image.fromarray(np.uint8(np.rint(alpha*255)), "L")
        shadow = Image.new("L", size)
        offset = max(2, round(min(size)*.012))
        shadow.paste(mask, (offset, offset))
        shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, min(size)*.014)))
        ao = np.asarray(shadow, np.float32)/255*profile["component_skin"]["shadow_opacity"]*.65
        canvas *= 1-ao[..., None]
        canvas = canvas*(1-alpha[..., None])+np.clip(rgb, 0, 1)*alpha[..., None]
        shell, _ = _prepared(_image(rgb, alpha), profile)
        outputs.extend([(f"shell_{index+1:02d}", shell, {}),
                        (f"ao_{index+1:02d}", Image.fromarray(np.uint8(np.rint(ao*255)), "L"), {})])
        resolved.append({**spec, "specular_edge_px": 1.15, "ao_offset_px": offset,
                         "visible_pixels": int(np.count_nonzero(alpha)), "light_vector": light.tolist()})
    finished, _ = _prepared(_image(canvas), profile)
    return [("background", finished, {}), *outputs], {"shells": resolved,
        "algorithm": "Original curved-shell normal shading, narrow specular rims and per-shell ambient occlusion"}


def _window(job, size, profile, seed, stage):
    variant = job.get("variant", "bin")
    if variant not in {"mailbox", "safe", "bin", "folder", "silo"}:
        raise ValueError("Occluder variant must be mailbox, safe, bin, folder or silo")
    w, h = size
    outer, opening = Image.new("L", size), Image.new("L", size)
    od, hd = ImageDraw.Draw(outer), ImageDraw.Draw(opening)
    if variant == "bin":
        od.polygon([(w*.16, h*.30), (w*.84, h*.30), (w*.72, h*.91), (w*.28, h*.91)], fill=255)
        od.ellipse([w*.16, h*.20, w*.84, h*.43], fill=255)
        hd.ellipse([w*.22, h*.245, w*.78, h*.365], fill=255)
        passage, landing = [w*.34, h*.275, w*.32, h*.055], [w*.37, h*.67, w*.26, h*.16]
    elif variant == "mailbox":
        od.rounded_rectangle([w*.13, h*.16, w*.87, h*.86], radius=w*.19, fill=255)
        hd.rounded_rectangle([w*.23, h*.25, w*.77, h*.50], radius=w*.06, fill=255)
        passage, landing = [w*.28, h*.30, w*.44, h*.14], [w*.33, h*.64, w*.34, h*.14]
    elif variant == "safe":
        od.rectangle([w*.13, h*.12, w*.87, h*.91], fill=255)
        hd.rectangle([w*.24, h*.24, w*.76, h*.50], fill=255)
        passage, landing = [w*.28, h*.28, w*.44, h*.17], [w*.32, h*.66, w*.36, h*.16]
    elif variant == "folder":
        od.polygon([(w*.10, h*.30), (w*.38, h*.30), (w*.43, h*.22), (w*.68, h*.22),
                    (w*.72, h*.30), (w*.90, h*.30), (w*.90, h*.88), (w*.10, h*.88)], fill=255)
        hd.rectangle([w*.18, h*.36, w*.82, h*.53], fill=255)
        passage, landing = [w*.23, h*.39, w*.54, h*.095], [w*.29, h*.68, w*.42, h*.13]
    else:
        od.rectangle([w*.25, h*.27, w*.75, h*.88], fill=255)
        od.ellipse([w*.25, h*.15, w*.75, h*.40], fill=255)
        od.ellipse([w*.25, h*.76, w*.75, h*.97], fill=255)
        hd.ellipse([w*.31, h*.19, w*.69, h*.33], fill=255)
        passage, landing = [w*.39, h*.23, w*.22, h*.06], [w*.35, h*.65, w*.30, h*.16]
    mask, hole = np.asarray(outer, np.float32)/255, np.asarray(opening, np.float32)/255
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    relief = .62+.30*np.sin(xx/w*math.pi)+.08*(1-yy/h)
    rgb = np.broadcast_to(_colour(profile, "primary_accent"), (h, w, 3)).copy()*relief[..., None]
    rgb *= 1+_noise(size, seed)[..., None]*profile["textures"]["strength"]*.4
    back_rgb = rgb*.58
    back_rgb[hole > .5] = _colour(profile, "base")*.65
    back, _ = _prepared(_image(back_rgb, mask), profile)
    rim = np.asarray(opening.filter(ImageFilter.MaxFilter(5)), np.float32)/255-hole
    front_rgb = np.clip(rgb+rim[..., None]*_colour(profile, "paper")*.18, 0, 1)
    front_alpha = mask*(1-hole)
    front = _image(front_rgb, front_alpha)
    detail = ImageDraw.Draw(front)
    line = max(1, round(profile["component_skin"]["line_width"]))
    if variant in {"bin", "silo"}:
        for fraction in (.36, .50, .64):
            detail.line([(w*fraction, h*.48), (w*fraction, h*.84)], fill=_rgb(profile, "base")+(255,), width=line)
    elif variant == "safe":
        detail.ellipse([w*.62, h*.61, w*.78, h*.77], outline=_rgb(profile, "base")+(255,), width=line*2)
        detail.line([(w*.70, h*.63), (w*.70, h*.75)], fill=_rgb(profile, "paper")+(255,), width=line)
    else:
        detail.line([(w*.24, h*.57), (w*.76, h*.57)], fill=_rgb(profile, "base")+(255,), width=line)
    front.putalpha(Image.fromarray(np.uint8(np.rint(front_alpha*255)), "L"))
    front, _ = _prepared(front, profile)
    passage, landing = [round(v) for v in passage], [round(v) for v in landing]
    px, py, pw, ph = passage
    lx, ly, lw, lh = landing
    f, b = np.asarray(front.getchannel("A")), np.asarray(back.getchannel("A"))
    if min(pw, ph, lw, lh) <= 0 or np.any(f[py:py+ph, px:px+pw]) or np.any(b[py:py+ph, px:px+pw] != 255) or np.any(f[ly:ly+lh, lx:lx+lw] != 255):
        raise ValueError("Actual occluder pixels lack a clear opening and covered landing")
    return [("prop_back", back, {}), ("opening_mask", opening, {}), ("prop_front", front, {})], {
        "variant": variant, "layer_order": ["prop_back", "moving_object", "prop_front"],
        "opening_box": passage, "opening_mask_bounds": list(opening.getbbox()), "landing_box": landing,
        "actual_opening_front_alpha_max": int(f[py:py+ph, px:px+pw].max()),
        "actual_opening_back_alpha_min": int(b[py:py+ph, px:px+pw].min()),
        "actual_landing_front_alpha_min": int(f[ly:ly+lh, lx:lx+lw].min()),
        "algorithm": "Original matched back/cavity/front rasters with a real transparent opening and an opaque lower occluder"}


def _voronoi_creases(size, seed, sites=19):
    """Used only for crumples: nearest and second-nearest distances form ridges."""
    w, h = size
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    xx, yy = xx/(w-1), yy/(h-1)
    rng = np.random.default_rng(seed)
    points = rng.uniform(0, 1, (sites, 2))
    nearest = np.full((h, w), np.inf, np.float32)
    second = nearest.copy()
    cell = np.zeros((h, w), np.int16)
    for index, (x, y) in enumerate(points):
        distance = (xx-x)**2+(yy-y)**2
        first = distance < nearest
        second = np.where(first, nearest, np.minimum(second, distance))
        nearest = np.minimum(nearest, distance)
        cell[first] = index
    creases = np.exp(-((np.sqrt(second)-np.sqrt(nearest))/.018)**2)
    elevation = rng.uniform(.25, .85, sites)[cell]-.23*creases
    return creases.astype(np.float32), elevation.astype(np.float32), points.tolist()


def _sample(rgb, x, y):
    h, w = rgb.shape[:2]
    x, y = np.clip(x, 0, w-1), np.clip(y, 0, h-1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    x1, y1 = np.minimum(x0+1, w-1), np.minimum(y0+1, h-1)
    u, v = (x-x0)[..., None], (y-y0)[..., None]
    return rgb[y0, x0]*(1-u)*(1-v)+rgb[y0, x1]*u*(1-v)+rgb[y1, x0]*(1-u)*v+rgb[y1, x1]*u*v


def _crumples(job, size, profile, seed, stage):
    states = job.get("states", 5)
    if type(states) is not int or states not in {4, 5}:
        raise ValueError("A crumple requires exactly 4 or 5 discrete states")
    source, receipt = _prepared(_paper(size, profile, seed, aged=True), profile)
    provenance, source_box = None, None
    if job.get("source"):
        supplied, provenance, request = _input(job["source"], stage, job["id"])
        supplied, source_receipt = _prepare_source(supplied, profile, request)
        placed = ImageOps.contain(supplied, size, Image.Resampling.LANCZOS)
        position = ((size[0]-placed.width)//2, (size[1]-placed.height)//2)
        source.alpha_composite(placed, position)
        source_box = [*position, placed.width, placed.height]
        source, receipt = _composition_receipt(source, receipt, source_receipt,
            "Contain authorized source on prepared paper, preserving alpha/aspect and explicit prior treatment; no second source grade")
    rgb = np.asarray(source.convert("RGB"), np.float32)/255
    w, h = size
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    crease, elevation, points = _voronoi_creases(size, seed+83)
    dy, dx = np.gradient(elevation)
    outputs, records = [], []
    for index in range(states):
        amount = index/(states-1)
        halfw, halfh = w*(.44-.19*amount), h*(.42-.17*amount)
        angle = np.linspace(0, 2*math.pi, 160, endpoint=False)
        exponent = 12*(1-amount)+2.15*amount
        radius = (np.abs(np.cos(angle))**exponent+np.abs(np.sin(angle))**exponent)**(-1/exponent)
        radius *= 1+amount*(.075*np.sin(5*angle+.7)+.045*np.sin(9*angle+seed*.1))
        polygon = list(zip(w/2+halfw*radius*np.cos(angle), h/2+halfh*radius*np.sin(angle)))
        mask = Image.new("L", size)
        ImageDraw.Draw(mask).polygon(polygon, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(.38))
        alpha = np.asarray(mask, np.float32)/255
        sx = ((xx-w/2)/halfw/2+.5)*(w-1)+dx*w*amount*.14
        sy = ((yy-h/2)/halfh/2+.5)*(h-1)+dy*h*amount*.14
        warped = _sample(rgb, sx, sy)
        normals = np.stack((-dx*17*amount, -dy*17*amount, np.ones_like(dx)), axis=-1)
        normals /= np.linalg.norm(normals, axis=-1)[..., None]
        light = np.array([-.5, -.65, 1.1], np.float32)
        light /= np.linalg.norm(light)
        shading = np.clip(normals@light, 0, 1)
        warped *= (1-amount*.42+amount*.44*shading-amount*.30*crease)[..., None]
        warped += _colour(profile, "paper")*(np.maximum(0, shading-.86)*amount*.18)[..., None]
        image = _image(warped, alpha)
        if receipt:
            image, _ = stamp_pregrade(image, receipt,
                operation=f"Crumple state {index+1}/{states}: actual source warp, Voronoi relief and physical silhouette; no second grade")
        outputs.append((f"state_{index+1:02d}", image, {"state_index": index, "discrete": True}))
        crease_map = Image.fromarray(np.uint8(np.rint(np.clip(crease*amount*alpha, 0, 1)*255)), "L")
        outputs.append((f"crease_{index+1:02d}", crease_map, {}))
        records.append({"state_index": index, "amount": amount,
                        "visible_area_pixels": int(np.count_nonzero(alpha >= .5)),
                        "bounds": list(mask.getbbox()), "voronoi_crease_amount": amount})
    return outputs, {"states": records, "source": provenance, "source_box": source_box, "voronoi_sites": points,
        "algorithm": "Original discrete compacting silhouettes and actual source warps; Voronoi creases are restricted to crumples",
        "animation_scope": "Assets only; select states at authored frame ticks, never crossfade them"}


def _texture(job, size, profile, seed, stage):
    kind = job.get("texture", "matte_paper")
    if kind not in {"matte_paper", "chalk_dust", "halftone"}:
        raise ValueError("Texture must be matte_paper, chalk_dust or halftone")
    if kind != "halftone" and "opacity" in job:
        raise ValueError("Only the 5 px halftone overlay has an authored opacity parameter")
    w, h = size
    if kind == "matte_paper":
        image = _paper(size, profile, seed)
        evidence = {"algorithm": "Three spatial octaves plus fine fibres; no Voronoi on flat paper", "blend_mode": "normal"}
    elif kind == "chalk_dust":
        rng = np.random.default_rng(seed+311)
        alpha = np.clip((_noise(size, seed)+.6)*rng.random((h, w))*.22, 0, .6)*(profile["textures"]["strength"]/.05)
        image = _image(np.broadcast_to(_colour(profile, "ink"), (h, w, 3)), np.clip(alpha, 0, 1))
        evidence = {"algorithm": "Original multiscale chalk clusters with fine stochastic particles", "blend_mode": "normal", "ink_role": "ink"}
    else:
        opacity = _number(job.get("opacity", .22), "Halftone multiply opacity", .20, .24)
        yy, xx = np.mgrid[:h, :w].astype(np.float32)
        dots = np.clip(2.05-np.hypot(xx%5-2, yy%5-2), 0, 1)
        image = _image(np.broadcast_to(_colour(profile, "paper_ink"), (h, w, 3)), dots*opacity)
        evidence = {"algorithm": "Original antialiased regular halftone overlay", "dot_period_px": 5,
                    "opacity": opacity, "blend_mode": "multiply", "ink_role": "paper_ink"}
    image, _ = _prepared(image, profile)
    return [(kind, image, {"blend_mode": evidence["blend_mode"]})], evidence


def _diagrams(job, size, profile, seed, stage):
    source, provenance, _ = _input(job["source"], stage, job["id"], diagram=True)
    source = ImageOps.contain(source, size, Image.Resampling.LANCZOS)
    array = np.asarray(source, np.float32)/255
    luma = array[..., :3]@np.array([.2126, .7152, .0722], np.float32)
    coverage = (1-luma)*array[..., 3]
    if float(np.max(coverage)) < .05:
        raise ValueError("Diagram has no measurable dark ink; supply ink-on-light or transparent drawing")
    ink = np.zeros((size[1], size[0]), np.float32)
    position = ((size[0]-source.width)//2, (size[1]-source.height)//2)
    x, y = position
    ink[y:y+source.height, x:x+source.width] = coverage
    paper = np.asarray(_paper(size, profile, seed, aged=True).convert("RGB"), np.float32)/255
    parchment = paper*(1-ink[..., None])+_colour(profile, "paper_ink")*ink[..., None]
    board = np.asarray(_paper(size, profile, seed+1, role="base").convert("RGB"), np.float32)/255
    chalk_coverage = ink*(.92+.08*np.clip(_noise(size, seed+2), -1, 1))
    chalk = board*(1-chalk_coverage[..., None])+_colour(profile, "paper")*chalk_coverage[..., None]
    faint = _image(np.broadcast_to(_colour(profile, "paper_ink"), (*ink.shape, 3)), ink*.22)
    outputs = []
    for name, image in (("ink_on_parchment", _image(parchment)), ("chalk_on_board", _image(chalk)), ("faint_ink_overlay", faint)):
        image, _ = _prepared(image, profile)
        outputs.append((name, image, {"blend_mode": "normal"}))
    return outputs, {"source": provenance, "source_box": [*position, source.width, source.height],
        "ink_coverage_sha256": hashlib.sha256(np.uint8(np.rint(ink*255)).tobytes()).hexdigest(),
        "algorithm": "Original structure-preserving luminance/alpha ink extraction and brand recolouring; source markings are not invented",
        "variants": ["ink_on_parchment", "chalk_on_board", "faint_ink_overlay"]}


_GENERATORS = {"polaroid": _polaroid, "stopmotion_sheets": _sheets, "museum_frame": _frame,
               "sculptural_ribbon": _ribbons, "occluder_window": _window,
               "crumple_sprites": _crumples, "texture": _texture, "diagram_variants": _diagrams}


def _recheck_inputs(report, profile):
    current = load_profile(profile["_runtime"]["profile_path"])
    if current["_runtime"]["sha256"] != profile["_runtime"]["sha256"]:
        raise ValueError("Look profile changed during prop construction")
    for row in report["jobs"]:
        source = row["geometry_and_provenance"].get("source")
        if source:
            manifest = load_manifest(source["manifest_path"])
            if manifest["sha256"] != source["manifest_sha256"]:
                raise ValueError("Source manifest changed during prop construction")
            _, path = require_asset(manifest, source["asset_id"])
            if file_sha256(path) != source["original"]["sha256"]:
                raise ValueError("Source changed during prop construction")


def build_props(look_profile, output_dir, jobs, *, chapter=None, seed=42):
    """Build every declared job in a new local artifact directory.

    Source is {manifest, asset_id[, pregrade_policy, pregrade_reason]}. An era
    chapter must be selected explicitly. Returned geometry and hashes are
    measurements, not visual approval. The caller retains all planned jobs.
    """
    profile = _profile(look_profile, chapter)
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("Seed must be a nonnegative 63-bit integer")
    if not isinstance(jobs, list) or not jobs:
        raise ValueError("Declare every required tactile job in a nonempty list")
    output = _local(output_dir)
    if output.exists():
        raise ValueError("Tactile output exists; use a new directory and preserve earlier work")
    identities = set()
    for job in jobs:
        if not isinstance(job, dict) or job.get("kind") not in KINDS:
            raise ValueError("Unknown tactile job kind")
        ident = job.get("id")
        if not isinstance(ident, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", ident) is None or ident in identities:
            raise ValueError("Each tactile job needs a distinct portable ID")
        identities.add(ident)
        if set(job)-({"id", "kind", "size"}|JOB_FIELDS[job["kind"]]):
            raise ValueError("Unexpected parameter for tactile job "+ident)
        if job["kind"] in {"polaroid", "diagram_variants"} and "source" not in job:
            raise ValueError("This tactile job needs an authorized source")
        if job["kind"] == "polaroid":
            _text(job.get("caption"), "Polaroid caption")
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".tactile-", dir=output.parent))
    report = {"schema": SCHEMA, "status": "generated_review_required", "quality_pass": None,
        "look_profile": {"path": profile["_runtime"]["profile_path"], "sha256": profile["_runtime"]["sha256"],
                         "look_preset": profile.get("look_preset"), "chapter": profile.get("_active_chapter"),
                         "grade_identity": grade_identity(profile) if profile.get("look_preset") else None},
        "seed": seed, "jobs": [], "notice": NOTICE,
        "source_code": {"path": str(Path(__file__).resolve()), "sha256": file_sha256(__file__),
                        "upstream": "99phx/documentary-collage-motion", "commit": SOURCE_COMMIT, "license": "MIT"},
        "grade_scope": "Selected-preset source pregrade at most once, with explicit derived-operation receipts. No master spatial finish is applied here; the compositor applies its actual master once.",
        "manual_review": "not_performed"}
    reserved = False
    try:
        for index, job in enumerate(jobs):
            default = (520, 624) if job["kind"] == "polaroid" else (960, 540) if job["kind"] in {"sculptural_ribbon", "stopmotion_sheets"} else (512, 512)
            size = _size(job.get("size", default))
            job_seed = (seed+index*997)%(2**63)
            images, metadata = _GENERATORS[job["kind"]](job, size, profile, job_seed, stage)
            outputs = [_save(image, stage, job["id"]+"-"+role+".png", role, extra) for role, image, extra in images]
            report["jobs"].append({"id": job["id"], "kind": job["kind"], "parameters": deepcopy(job),
                "seed": job_seed, "size": list(size), "outputs": outputs,
                "geometry_and_provenance": metadata, "gate1": "unreviewed"})
        _recheck_inputs(report, profile)
        notes = ["# Tactile prop source notes", "", NOTICE, "",
            "Paper, Polaroid and broadsheet layout concepts adapted from Paul Dantas's MIT-licensed tactile_studio.py at "+SOURCE_COMMIT+".",
            "Museum moulding, ribbons, windows, crumples, overlays and diagram algorithms are new local implementations; those functions do not exist in the upstream script.",
            "Colours, exact fonts and material strength come from the recorded profile. Original inputs and supplied rights evidence are retained under sources/.", ""]
        for row in report["jobs"]:
            notes.extend(["## "+row["id"], "", row["geometry_and_provenance"]["algorithm"], ""])
            source = row["geometry_and_provenance"].get("source")
            if source:
                notes.extend(["Source: "+source["source"]["locator"], "Licence: "+source["rights"]["license"],
                              "Attribution: "+source["rights"]["attribution"], ""])
        (stage/"SOURCE_NOTES.md").write_text("\n".join(notes), encoding="utf-8")
        notice = Path(__file__).resolve().parents[3]/"third_party/documentary-collage-motion/LICENSE"
        (stage/"UPSTREAM_LICENSE.txt").write_bytes(notice.read_bytes())
        _json(stage/"props.json", report)
        # Reserve exclusively; never replace even an empty directory that
        # appeared while generation was running. Publish the manifest last.
        _local(output).mkdir()
        reserved = True
        for child in sorted(stage.iterdir(), key=lambda p: p.name == "props.json"):
            shutil.move(str(child), output/child.name)
    except Exception:
        if reserved:
            shutil.rmtree(output)
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--spec", required=True, help="Local JSON array containing all tactile jobs")
    parser.add_argument("--out", required=True, help="New output directory")
    parser.add_argument("--chapter", help="Actual authored era ID")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    try:
        spec = _local(args.spec)
        jobs = json.loads(spec.read_text(encoding="utf-8"))
        if isinstance(jobs, list):
            for job in jobs:
                if isinstance(job, dict) and isinstance(job.get("source"), dict) and "manifest" in job["source"]:
                    path = Path(job["source"]["manifest"])
                    if not path.is_absolute():
                        job["source"]["manifest"] = str(spec.parent/path)
        report = build_props(args.profile, args.out, jobs, chapter=args.chapter, seed=args.seed)
        print(json.dumps({"status": report["status"], "jobs": len(report["jobs"]),
                          "output": str(_local(args.out)), "manifest": "props.json",
                          "manual_review": report["manual_review"]}, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
