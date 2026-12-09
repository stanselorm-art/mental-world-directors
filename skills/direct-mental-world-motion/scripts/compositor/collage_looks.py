"""Brand-derived collage materials, calibrated preset intent and asset receipts.

Adapted from 99phx/documentary-collage-motion at
c2c32f4f26680fad736008cfea066403c24473c7, references/02-colors-and-looks.md
and scripts/style_grade.py. Copyright (c) 2026 Paul Dantas, MIT; retained
notice: third_party/documentary-collage-motion/LICENSE. No OpenCV dependency.

The source measurements describe other films. They are recorded starting
intent, not acceptance criteria or permission to exceed Documentary Grade
bounds. Every material colour is resolved from the active brand palette.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter


PRESETS = ("archival_crt", "parchment_scrapbook", "era_split", "cyanotype_blueprint",
           "broadsheet_microfilm", "war_room_telemetry")
PRE_GRADE_MARKER = "documentary_collage_pregrade"
_SOURCE = {"repo": "99phx/documentary-collage-motion",
           "commit": "c2c32f4f26680fad736008cfea066403c24473c7",
           "files": ["skills/documentary-collage-motion/references/02-colors-and-looks.md",
                     "skills/documentary-collage-motion/scripts/style_grade.py"],
           "reference_width": 720, "reference_height": 1280}
_COLLAGE_DEFAULTS = {
    "pre_blur_px": 0., "scanlines": {"cycles_per_height": 238., "depth": 0.},
    "fringe_center_px": 0., "paper_multiply": 0.,
    "material": {"kind": "none", "strength": 0., "background_role": "base",
                 "ink_role": "paper", "accent_role": "primary_accent"},
}


def _finite(value, label, low=None, high=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    if low is not None and value < low or high is not None and value > high:
        raise ValueError(f"{label} is outside its allowed range")
    return float(value)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _pixels(image):
    return hashlib.sha256(image.convert("RGBA").tobytes()).hexdigest()


def _colour(palette, role):
    if not isinstance(role, str) or role not in palette:
        raise ValueError(f"Missing actual brand palette role: {role}")
    value = palette[role]
    if not isinstance(value, str) or len(value) != 7 or not value.startswith("#"):
        raise ValueError("Collage palette roles require opaque six-digit hex colours")
    return np.asarray(ImageColor.getrgb(value), np.float32)/255


def resolved_collage_settings(value):
    """Strict new settings only; absence does not change old finishing defaults."""
    if not isinstance(value, dict) or set(value)-set(_COLLAGE_DEFAULTS):
        raise ValueError("Unknown or malformed collage finishing setting")
    out = deepcopy(_COLLAGE_DEFAULTS)
    for key, member in value.items():
        if isinstance(out[key], dict):
            if not isinstance(member, dict) or set(member)-set(out[key]):
                raise ValueError(f"Unknown collage {key} setting")
            out[key].update(member)
        else: out[key] = member
    out["pre_blur_px"] = _finite(out["pre_blur_px"], "Collage pre-blur", 0, 1)
    out["scanlines"]["cycles_per_height"] = _finite(out["scanlines"]["cycles_per_height"], "Scanline cycles", 1, 2000)
    out["scanlines"]["depth"] = _finite(out["scanlines"]["depth"], "Scanline depth", 0, .15)
    out["fringe_center_px"] = _finite(out["fringe_center_px"], "Centre fringe", 0, 1.5)
    out["paper_multiply"] = _finite(out["paper_multiply"], "Paper multiplication", 0, .18)
    material = out["material"]
    if material["kind"] not in {"none", "cyanotype", "newsprint", "telemetry"}:
        raise ValueError("Unknown collage material treatment")
    material["strength"] = _finite(material["strength"], "Material strength", 0, 1)
    for role in ("background_role", "ink_role", "accent_role"):
        if not isinstance(material[role], str) or not material[role].strip():
            raise ValueError("Material colour settings must name palette roles")
    return out


def preset_bundle(name, palette):
    """Return starting overrides; supplied brand styling can override amounts.

    Numeric colour intent is independently attenuated by generate_grade.
    The bundle never replaces a palette role with an upstream fixed colour.
    """
    if name not in PRESETS or name == "era_split":
        raise ValueError("Choose a concrete preset; era_split requires authored chapters")
    for role in ("base", "paper", "paper_ink", "primary_accent"):
        _colour(palette, role)
    textures = {"paper_kind": "newsprint", "surface": "paper", "edge": "clean",
                "grain_character": "fine", "strength": .035}
    finish = {"collage": deepcopy(_COLLAGE_DEFAULTS), "aberration_px": 0.,
              "bloom": {"threshold": .84, "radius": 7., "strength": .04},
              "halation": {"radius": 7., "strength": .025, "color": palette["paper"]},
              "grain": {"strength": .01, "size": 1., "luminance_weight": .7},
              "vignette": {"strength": .16, "roundness": 1.5}}
    grade_options = {"contrast": 1.04, "saturation": 1.}
    intent = {"lift": [0., 0., 0.], "gain": [1., 1., 1.]}
    values = []
    def row(path, requested, applied, units, reason):
        values.append({"path": path, "requested": requested, "applied": applied,
                       "units": units, "reason": reason})
    if name == "archival_crt":
        finish["collage"].update(pre_blur_px=.38, fringe_center_px=.55,
                                  scanlines={"cycles_per_height": 238., "depth": .132})
        finish["aberration_px"] = 1.5
        finish["bloom"].update(threshold=.8, strength=.1)
        finish["vignette"]["strength"] = .1
        finish["grain"]["strength"] = 3.4/255
        row("/finishing/collage/pre_blur_px", .38, .38, "native_master_px", "Source optical pre-blur, before scanlines/fringe")
        row("/finishing/collage/scanlines/depth", .132, .132, "fraction", "Soft sinusoidal modulation; no opaque black scanlines")
        row("/finishing/aberration_px", 1.7, 1.5, "native_master_px", "Clamped to the fixed 1.5 px chromatic fringe ceiling")
        threshold = ((185/255+.055)/1.055)**2.4
        row("/finishing/bloom/threshold", threshold, .8, "linear_light", "Source185/255 is sRGB code value; convert to linear then clamp to .8–.9")
        row("/finishing/bloom/strength", .20, .1, "fraction", "Source .18–.22 glow exceeds the fixed .02–.1 bloom range")
        row("/finishing/vignette/strength", .03, .1, "fraction", "Near-zero source vignette raised to the fixed .1–.25 production range")
        row("/finishing/grain/strength", 3.4, 3.4/255, "source_code_value_sigma_to_normalized_sigma", "Source3.2–3.6 code values normalized to0–1")
        suggested_cadence = "posterize_10"
    elif name == "parchment_scrapbook":
        textures.update(paper_kind="parchment", edge="torn", strength=.05)
        finish["collage"]["paper_multiply"] = .15
        finish["vignette"]["strength"] = .25
        finish["grain"]["strength"] = 2./255
        grade_options.update(contrast=1., soft_contrast=1.12, saturation=.78)
        intent = {"lift": [.04, .03, .015], "gain": [1.07, .97, .83]}
        row("/finishing/vignette/strength", .65, .25, "fraction", "Source corners about .35 of centre conflict with the fixed .25 vignette ceiling")
        row("/finishing/collage/paper_multiply", .15, .15, "fraction", "Source12–18 percent paper multiplication, with brand-derived paper material")
        row("/grade/intent/gain", [1.07, .97, .83], [1.07, .97, .83], "starting_RGB_gain", "Only intent; final generated parameters are reduced by measured brand-colour protection")
        row("/grade/intent/lift", [.04, .03, .015], [.04, .03, .015], "starting_RGB_lift", "Only intent; no unverified separate warm filter is applied")
        row("/grade/options/saturation", .78, .78, "starting_fraction", "Source20–24 percent desaturation is attenuated with the complete transform when needed")
        row("/grade/options/soft_contrast", 1.12, 1.12, "midpoint_slope", "Endpoint-normalized soft S-curve; source contrast is not also applied as linear gain")
        suggested_cadence = "posterize_12"
    elif name == "cyanotype_blueprint":
        textures.update(paper_kind="parchment", edge="clean", strength=.025)
        finish["collage"]["material"].update(kind="cyanotype", strength=1.)
        finish["collage"]["paper_multiply"] = .035
        finish["grain"]["strength"] = .006
        suggested_cadence = "smooth"
        row("/finishing/collage/material/kind", "inverted blueprint line art", "cyanotype", "brand_roles", "Background or explicitly authored line-art sources only; foreground copy/logo colours are not repainted")
    elif name == "broadsheet_microfilm":
        textures.update(paper_kind="newsprint", edge="torn", strength=.055)
        finish["collage"]["material"].update(kind="newsprint", strength=.55,
                                               background_role="paper", ink_role="paper_ink")
        finish["collage"]["paper_multiply"] = .12
        finish["grain"]["strength"] = .012
        suggested_cadence = "smooth"
        row("/finishing/collage/material/kind", "newsprint and translucent highlighter", "newsprint", "brand_roles", "Procedural print texture; highlighter multiplication requires actual authored highlight_regions")
    else:
        textures.update(paper_kind="glossy", surface="metal", edge="clean", strength=.02)
        finish["collage"]["material"].update(kind="telemetry", strength=.18)
        finish["grain"]["strength"] = .006
        finish["bloom"]["strength"] = .06
        suggested_cadence = "smooth"
        row("/finishing/collage/material/kind", "dark grid, rings and contours", "telemetry", "brand_roles", "Faint procedural background instrumentation uses the active primary accent; no invented numeric readings")
    row("/cadence", suggested_cadence, "smooth", "mode", "Posterization remains opt-in; preset selection alone keeps the default smooth cadence")
    return {"textures": textures, "finishing": finish, "grade_options": grade_options,
            "grade_intent": intent, "cadence": "smooth",
            "preset_calibration": {"schema": "documentary-collage-calibration/1", "preset": name,
                "source": deepcopy(_SOURCE), "values": values,
                "scope": "Source starting defaults and craft clamps. Explicit supplied styling may override these defaults; actual generated colour parameters and measured grade evidence are authoritative."}}


def _chapters(profile):
    rows = profile.get("era_split", {}).get("chapters")
    if not isinstance(rows, list) or len(rows) < 2:
        raise ValueError("era_split needs at least two fully resolved chapters")
    previous, seen = -1, set()
    for index, chapter in enumerate(rows):
        if not isinstance(chapter, dict) or not isinstance(chapter.get("id"), str) or not chapter["id"].strip() or chapter["id"] in seen:
            raise ValueError("Era chapter IDs must be distinct nonempty strings")
        seen.add(chapter["id"])
        start = chapter.get("start_frame")
        if type(start) is not int or start <= previous or index == 0 and start != 0:
            raise ValueError("Era chapters start at zero and increase in exact master frames")
        previous = start
        if chapter.get("preset") not in PRESETS or chapter["preset"] == "era_split":
            raise ValueError("An era chapter needs a concrete look preset")
        if any(key not in chapter for key in ("textures", "finishing", "grade", "boundary")):
            raise ValueError("Every era chapter needs resolved texture, finishing and grade evidence")
        boundary = chapter["boundary"]
        if index == 0:
            if boundary is not None: raise ValueError("The opening era has no preceding boundary")
        elif not isinstance(boundary, dict) or any(not isinstance(boundary.get(key), str) or not boundary[key].strip() for key in ("from", "to", "motivation")):
            raise ValueError("Every era change needs its exact adjacent boundary and narrative motivation")
    return rows


def profile_for_chapter(profile, chapter_id):
    """Keep original brand/asset identity while selecting a resolved chapter."""
    if profile.get("look_preset") != "era_split":
        if chapter_id is not None: raise ValueError("A chapter selection requires an era_split profile")
        return profile
    chapter = next((row for row in _chapters(profile) if row["id"] == chapter_id), None)
    if chapter is None: raise ValueError("Select an actual authored era chapter")
    active = {**profile, **{key: chapter[key] for key in ("textures", "finishing", "grade")},
              "look_preset": chapter["preset"], "_active_chapter": chapter["id"]}
    if "preset_calibration" in chapter: active["preset_calibration"] = chapter["preset_calibration"]
    if "_runtime" in profile:
        runtime = dict(profile["_runtime"])
        if runtime.get("root") and chapter["grade"].get("lut_path"):
            root = Path(runtime["root"]).resolve()
            lut = (root/chapter["grade"]["lut_path"]).resolve()
            try: lut.relative_to(root)
            except ValueError as exc: raise ValueError("Chapter LUT escapes its validated profile root") from exc
            runtime["lut_path"] = str(lut)
        active["_runtime"] = runtime
    return active


def profile_at_frame(profile, frame, scene=None):
    if profile is None or profile.get("look_preset") != "era_split": return profile
    frame = _finite(frame, "Era frame", 0)
    rows = _chapters(profile)
    if scene is not None:
        transitions = {(row["from"], row["to"]): row for row in scene.get("transitions", [])}
        for row in rows[1:]:
            boundary = row["boundary"]
            actual = transitions.get((boundary["from"], boundary["to"]))
            if actual is None or actual.get("cut_frame") != row["start_frame"]:
                raise ValueError("An era change must land on its real authored adjacent scene cut")
        if rows[-1]["start_frame"] >= scene["total_frames"]:
            raise ValueError("An era chapter starts outside the film")
    chapter = next((row for row in reversed(rows) if row["start_frame"] <= frame), rows[0])
    return profile_for_chapter(profile, chapter["id"])


def grade_identity(profile):
    grade = profile["grade"]
    return _digest({"parameters": grade["parameters"], "lut_sha256": grade.get("lut_sha256"),
                    "look_preset": profile.get("look_preset"),
                    "blend": grade.get("asset_pregrade", {}).get("blend", .18)})


def _read_marker(image):
    value = image.info.get(PRE_GRADE_MARKER)
    if value is None: return None
    try: marker = json.loads(value) if isinstance(value, str) else deepcopy(value)
    except (ValueError, TypeError) as exc: raise ValueError("Malformed source pregrade receipt") from exc
    if not isinstance(marker, dict) or marker.get("schema") != "documentary-asset-pregrade/1":
        raise ValueError("Unknown source pregrade receipt")
    if marker.get("output_pixels_sha256") != _pixels(image) or marker.get("output_size") != list(image.size):
        raise ValueError("The pregrade receipt does not match the actual decoded source pixels")
    expected = _digest({"parameters": marker.get("parameters"), "lut_sha256": marker.get("lut_sha256"),
                        "look_preset": marker.get("look_preset"), "blend": marker.get("blend")})
    if marker.get("grade_identity") != expected:
        raise ValueError("The source pregrade receipt's transform identity is inconsistent")
    return marker


def stamp_pregrade(image, receipt, *, operation=None):
    """Bind an actual derived raster; keep prior receipt and resize history."""
    out = image.copy(); out.info.update(image.info)
    marker = deepcopy(receipt)
    if operation:
        marker.setdefault("following_operations", []).append({"operation": str(operation),
                    "parent_pixels_sha256": marker.get("output_pixels_sha256"), "output_size": list(out.size)})
    marker["output_pixels_sha256"], marker["output_size"] = _pixels(out), list(out.size)
    out.info[PRE_GRADE_MARKER] = json.dumps(marker, sort_keys=True, separators=(",", ":"), allow_nan=False)
    out.info["asset_pregrade"] = deepcopy(marker)
    return out, marker


def pregrade_asset(image, profile, *, preserve_neutral_key=False, existing="error", reason=None):
    """Prepare once, or verify an already prepared exact raster/grade pair.

    A carried asset from a different chapter requires an explicit policy and
    explanation. It is preserved, never silently warmed/cooled for a new era.
    The PNG receipt proves its recorded pixel/grade identity, not legal rights.
    """
    if not profile or not profile.get("look_preset"): return image, None
    if profile["look_preset"] == "era_split": raise ValueError("Select the actual asset's era chapter before pregrading")
    if existing not in {"error", "preserve_existing"}:
        raise ValueError("Unknown pregrade policy")
    prior = _read_marker(image)
    identity = grade_identity(profile)
    chapter = profile.get("_active_chapter")
    if prior:
        same = prior.get("grade_identity") == identity and prior.get("chapter_id") == chapter
        already_preserved = (prior.get("application") == "preserved_existing_treatment"
                             and prior.get("requested_grade_identity") == identity
                             and prior.get("requested_chapter_id") == chapter
                             and isinstance(prior.get("preservation_reason"), str) and prior["preservation_reason"].strip())
        if not same and not already_preserved and (existing != "preserve_existing" or not isinstance(reason, str) or not reason.strip()):
            raise ValueError("Source is already prepared for a different grade/chapter; author a variant or explicit preserve_existing treatment with a reason")
        receipt = {**deepcopy(prior), "application": "already_applied" if same else "preserved_existing_treatment",
                   "requested_grade_identity": identity, "requested_chapter_id": chapter}
        if not same: receipt["preservation_reason"] = prior["preservation_reason"] if already_preserved else reason.strip()
        out = image.copy(); out.info.update(image.info); out.info["asset_pregrade"] = receipt
        return out, receipt
    from .finishing import numeric_grade
    if type(preserve_neutral_key) is not bool: raise ValueError("Neutral-key preservation must be boolean")
    blend = _finite(profile["grade"].get("asset_pregrade", {}).get("blend", .18), "Asset pregrade blend", 0, .3)
    rgba = np.asarray(image.convert("RGBA")).copy()
    # Match the independently measured stored8-bit route exactly, including
    # rounding at half-code-value boundaries before the master transform.
    rgb = rgba[..., :3].astype(np.float64)/255
    corrected = rgb*(1-blend)+numeric_grade(rgb, profile["grade"]["parameters"])*blend
    if preserve_neutral_key:
        neutral = np.max(np.abs(rgba[..., :3].astype(np.int16)-128), axis=-1) <= 1
        corrected[neutral] = rgb[neutral]
    rgba[..., :3] = np.uint8(np.rint(np.clip(corrected, 0, 1)*255))
    out = Image.fromarray(rgba, "RGBA"); out.info.update(image.info)
    receipt = {"schema": "documentary-asset-pregrade/1", "application": "applied_once",
               "grade_identity": identity, "look_preset": profile["look_preset"], "chapter_id": chapter,
               "lut_sha256": profile["grade"].get("lut_sha256"),
               "look_profile_sha256": profile.get("_runtime", {}).get("sha256"),
               "parameters": deepcopy(profile["grade"]["parameters"]), "blend": blend,
               "input_pixels_sha256": _pixels(image), "input_size": list(image.size),
               "neutral_key_background_protected": preserve_neutral_key, "master_grade_still_required": True,
               "scope": "Actual decoded RGBA pregrade. Colour-protection measurements cover pregrade then this chapter's numeric/LUT master; spatial finish is reviewed separately."}
    return stamp_pregrade(out, receipt)


def apply_preset_material(image, profile, *, layer, frame, seed):
    """Treat only actual background or explicitly selected line-art sources."""
    if not profile or not profile.get("look_preset") or layer.get("asset_role") == "brand_logo": return image
    cfg = resolved_collage_settings(profile["finishing"]["collage"])
    material = dict(cfg["material"])
    role_overrides = layer.get("material_roles", {})
    if not isinstance(role_overrides, dict) or set(role_overrides)-{"background_role", "ink_role", "accent_role"}:
        raise ValueError("material_roles may override only actual background, ink and accent role selectors")
    material.update(role_overrides)
    choice = layer.get("preset_material", "auto")
    if choice not in {"auto", "none", "background", "line_art"}:
        raise ValueError("preset_material must be auto, none, background or line_art")
    applies = choice in {"background", "line_art"} or choice == "auto" and layer.get("role") == "background"
    if not applies or choice == "none" or material["kind"] == "none" or material["strength"] == 0: return image
    palette = profile["palette"]
    base, ink, accent = (_colour(palette, material[key]) for key in ("background_role", "ink_role", "accent_role"))
    array = np.asarray(image.convert("RGBA")).copy(); rgb = array[..., :3].astype(np.float32)/255
    h, w = rgb.shape[:2]
    luma = rgb@np.array([.2126, .7152, .0722], np.float32)
    yy, xx = np.indices((h, w), dtype=np.float32)
    strength = material["strength"]
    if material["kind"] == "cyanotype":
        if choice == "line_art":
            lines = np.clip(1-luma, 0, 1)[..., None]
            processed = base*(1-lines)+ink*lines
        else:
            # An already dark brand ground is not black ink on white paper.
            # Preserve its deep field; inversion is an explicit source role.
            gradient = ((np.abs(np.gradient(luma, axis=0)) if h > 1 else np.zeros_like(luma))
                        +(np.abs(np.gradient(luma, axis=1)) if w > 1 else np.zeros_like(luma)))
            lines = np.clip(gradient*.4, 0, .16)[..., None]
            processed = base*(.96+.04*luma[..., None])*(1-lines)+ink*lines
        rgb = rgb*(1-strength)+processed*strength
    elif material["kind"] == "newsprint":
        cell = max(2., min(w, h)/140)
        dot_distance = np.hypot(np.mod(xx, cell)-cell/2, np.mod(yy, cell)-cell/2)
        if choice == "line_art":
            density = np.clip(1-luma, 0, 1)
        else:
            # A material plane already carries the actual brand ground. Its
            # darkness is not image-ink coverage: inverting it would fill a
            # dark thumbnail with pale dots and erase its text contrast.
            # Use source relief for a faint print pattern on that same ground.
            base_luma = float(base@np.array([.2126, .7152, .0722], np.float32))
            density = np.clip(.04+np.abs(luma-base_luma)*.25, 0, .16)
        radius = np.sqrt(density/math.pi)*cell
        dots = np.clip(radius-dot_distance+.5, 0, 1)[..., None]
        if choice != "line_art": dots *= .08
        printed = base*(1-dots)+ink*dots
        rgb = rgb*(1-strength)+printed*strength
        for box in layer.get("highlight_regions", []):
            if not isinstance(box, (list, tuple)) or len(box) != 4:
                raise ValueError("A newsprint highlight needs normalized [x,y,width,height]")
            x, y, bw, bh = [_finite(value, "Highlight box", 0, 1) for value in box]
            if bw <= 0 or bh <= 0 or x+bw > 1 or y+bh > 1:
                raise ValueError("Newsprint highlight boxes must lie within the actual source")
            mask = ((xx >= x*w)&(xx < (x+bw)*w)&(yy >= y*h)&(yy < (y+bh)*h))[..., None]
            rgb = np.where(mask, rgb*((1-.28*strength)+accent*(.28*strength)), rgb)
    else:
        # Static brand-derived instruments, without fabricated labels/data.
        step = max(8., min(w, h)/10)
        grid = np.maximum(np.exp(-(np.mod(xx+step/2, step)-step/2)**2/.7),
                          np.exp(-(np.mod(yy+step/2, step)-step/2)**2/.7))
        distance = np.hypot(xx-w*.55, yy-h*.50)
        rings = np.exp(-(np.mod(distance+step*.8, step*1.6)-step*.8)**2/.9)
        terrain = np.sin(xx/max(w, 1)*11+seed*.01)+.65*np.cos(yy/max(h, 1)*13)+.35*np.sin((xx+yy)/max(w, h)*17)
        contours = np.exp(-(np.mod(terrain+.22, .44)-.22)**2/.0005)
        signal = np.maximum.reduce((grid*.38, rings*.65, contours*.32))[..., None]
        ground = base*.85+rgb*.15
        instrumented = ground*(1-signal*strength)+accent*signal*strength
        glow = np.asarray(Image.fromarray(np.uint8(np.rint(np.repeat(signal, 3, axis=2)*255)), "RGB").filter(ImageFilter.GaussianBlur(.7)), np.float32)/255
        rgb = np.clip(instrumented+glow*accent*min(.1, strength*.25), 0, 1)
    array[..., :3] = np.uint8(np.rint(np.clip(rgb, 0, 1)*255))
    out = Image.fromarray(array, "RGBA"); out.info.update(image.info)
    out.info["collage_material"] = {"kind": material["kind"], "strength": strength,
                                    "chapter_id": profile.get("_active_chapter"), "choice": choice,
                                    "palette_roles": {key: material[key] for key in ("background_role", "ink_role", "accent_role")},
                                    "material_roles_override": deepcopy(role_overrides),
                                    "scope": "Source-layer material only; no foreground-copy or brand-logo repaint"}
    return out


def optical_prepass(rgb, collage, *, scale, edge_fringe):
    """New preset-only optics before linear-light glow and final grain."""
    cfg = resolved_collage_settings(collage)
    h, w = rgb.shape[:2]
    blur = cfg["pre_blur_px"]*scale
    if blur:
        rgb = np.asarray(Image.fromarray(np.uint8(np.rint(np.clip(rgb, 0, 1)*255)), "RGB").filter(ImageFilter.GaussianBlur(blur)), np.float32)/255
    centre = cfg["fringe_center_px"]
    if centre > edge_fringe+1e-12: raise ValueError("Centre fringe may not exceed the actual clamped edge fringe")
    if edge_fringe:
        yy, xx = np.indices((h, w), dtype=np.float32)
        radial = np.sqrt(((xx-(w-1)/2)/max(1, (w-1)/2))**2/2+((yy-(h-1)/2)/max(1, (h-1)/2))**2/2)
        amount = (centre+(edge_fringe-centre)*np.clip(radial, 0, 1))*scale
        shifted = rgb.copy()
        # Output red samples to the right, therefore its visible edge moves
        # left; blue samples left and visibly moves right.
        for channel, direction in ((0, 1), (2, -1)):
            x = np.clip(xx+direction*amount, 0, w-1)
            low = np.floor(x).astype(int); high = np.minimum(low+1, w-1); mix = x-low
            shifted[..., channel] = rgb[np.arange(h)[:, None], low, channel]*(1-mix)+rgb[np.arange(h)[:, None], high, channel]*mix
        rgb = shifted
    lines = cfg["scanlines"]
    if lines["depth"]:
        # Integrate the sine over each delivered pixel. Preview scaling cannot
        # turn a fine source scanline into a high-contrast aliased stripe.
        frequency = lines["cycles_per_height"]/h
        row = np.arange(h, dtype=np.float32)+.5
        sine = np.sin(2*math.pi*row*frequency)*np.sinc(frequency)
        modulation = 1-lines["depth"]*.5*(1+sine)
        rgb = rgb*modulation[:, None, None]
    return np.clip(rgb, 0, 1)


def paper_finish(rgb, collage, profile, *, seed):
    amount = collage["paper_multiply"]
    if not amount: return rgb
    if not profile: raise ValueError("Collage paper finishing requires its actual brand profile")
    from .profile_skin import material_plane
    h, w = rgb.shape[:2]
    paper = _colour(profile["palette"], "paper")
    # Material-plane RGB belongs to this brand. Normalizing its luminance
    # separates actual fibre modulation from an unintended extra colour grade.
    spec = {**profile["textures"], "paper_color": profile["palette"]["paper"],
            "texture_strength": profile["textures"]["strength"]}
    texture = np.asarray(material_plane((w, h), spec, seed).convert("RGB"), np.float32)/255
    weights = np.array([.2126, .7152, .0722], np.float32)
    baseline = max(.01, float(paper@weights))
    relief = np.clip((texture@weights)/baseline, .7, 1.15)
    return np.clip(rgb*((1-amount)+amount*relief[..., None]), 0, 1)
