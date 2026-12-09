#!/usr/bin/env python3
"""Build and verify a local palette-derived sRGB grade and an actual 3D LUT.

The compositor's existing numeric_grade is the transform's single definition.
The .cube grid has red changing fastest and uses trilinear interpolation. Both
numeric and LUT paths are measured against every palette/original brand swatch
in CIELAB D65 DeltaE76, before any spatial finishing or delivery encoding.

Opt-in collage grade intent and the light source pregrade are adapted from
99phx/documentary-collage-motion, references/02-colors-and-looks.md and
scripts/style_grade.py, commit c2c32f4f26680fad736008cfea066403c24473c7.
Copyright (c) 2026 Paul Dantas, MIT; retained notice:
third_party/documentary-collage-motion/LICENSE. Colour protection, LUT
verification and quantized composed-route measurements are local adaptations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from compositor.finishing import numeric_grade, rgb_to_lab


SCHEMA = "documentary-brand-grade/1"
DELTA_E_LIMIT = 6.0
_DESIGN_LIMIT = 5.75
_MAX_CUBE_BYTES = 32 * 1024 * 1024
_DEFAULT_OPTIONS = {"strength": 1.0, "contrast": 1.04, "gamma": 1.0,
                    "saturation": 1.0, "shadow_strength": 0.06,
                    "highlight_strength": 0.04, "lut_size": 33}
_BOUNDS = {"strength": (0.0, 1.0), "contrast": (0.8, 1.25),
           "gamma": (0.8, 1.2), "saturation": (0.75, 1.25),
           "shadow_strength": (0.0, 0.12), "highlight_strength": (0.0, 0.12)}
_PALETTE_ORDER = ("base", "ink", "primary_accent", "secondary_accent",
                  "warning", "paper", "paper_ink", "accent_ink")


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _local_path(value, label):
    if not isinstance(value, (str, Path)) or not str(value).strip() or "://" in str(value) or "\0" in str(value):
        raise ValueError(f"{label} must be an explicit local path")
    return Path(value).expanduser().absolute()


def _hex(value):
    if not isinstance(value, str) or re.fullmatch(r"#[0-9A-Fa-f]{6}", value) is None:
        raise ValueError("Palette and original brand colors must be opaque six-digit hex strings")
    return np.array([int(value[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float64) / 255


def _options(value):
    if value is not None and not isinstance(value, dict):
        raise ValueError("Grade options must be a JSON object")
    allowed = set(_DEFAULT_OPTIONS)|{"soft_contrast"}
    if set(value or {}) - allowed:
        raise ValueError("Unknown grade option: " + ", ".join(sorted(set(value) - allowed)))
    result = {**_DEFAULT_OPTIONS, **(value or {})}
    for key, (low, high) in _BOUNDS.items():
        number = result[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not low <= number <= high:
            raise ValueError(f"{key} must be a finite number from {low} to {high}")
        result[key] = float(number)
    if "soft_contrast" in result:
        number = result["soft_contrast"]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number) or not .8 <= number <= 1.25:
            raise ValueError("soft_contrast must be a finite number from.8 to1.25")
        result["soft_contrast"] = float(number)
    if type(result["lut_size"]) is not int or result["lut_size"] not in (17, 33, 65):
        raise ValueError("Production lut_size must be 17, 33 or 65")
    return result


def _samples(palette, brand_colors=None):
    if not isinstance(palette, dict) or not {"base", "paper"} <= set(palette):
        raise ValueError("The palette requires base and paper roles")
    if not 2 <= len(palette) <= 128 or any(not isinstance(k, str) or not k.strip() for k in palette):
        raise ValueError("The palette must contain 2 to 128 named color roles")
    order = [k for k in _PALETTE_ORDER if k in palette] + sorted(set(palette) - set(_PALETTE_ORDER))
    records = [{"label": role, "source_hex": palette[role], "origin": "palette"} for role in order]
    seen = {tuple(_hex(record["source_hex"])) for record in records}
    if brand_colors is not None:
        if not isinstance(brand_colors, (list, tuple)) or len(brand_colors) > 128:
            raise ValueError("Original brand_colors must be a list of at most 128 hex colors")
        for index, color in enumerate(brand_colors):
            key = tuple(_hex(color))
            if key not in seen:
                records.append({"label": f"original_{index + 1:02d}", "source_hex": color, "origin": "original_brand"})
                seen.add(key)
    return records, np.asarray([_hex(r["source_hex"]) for r in records])


def _parameters(palette, options, strength):
    # A contrast change is centred on normalized mid-grey, using only the
    # lift/gain controls already implemented by the compositor.
    gain = 1 + (options["contrast"] - 1) * strength
    gamma = 1 + (options["gamma"] - 1) * strength
    base, paper = _hex(palette["base"]), _hex(palette["paper"])
    weights = np.array([0.2126, 0.7152, 0.0722])
    shadow = (base - base @ weights) * options["shadow_strength"] * strength
    highlight = (paper - paper @ weights) * options["highlight_strength"] * strength
    result = {"lift": [float(0.5 / gain - 0.5)] * 3, "gamma": [float(gamma)] * 3,
            "gain": [float(gain)] * 3,
            "saturation": float(1 + (options["saturation"] - 1) * strength),
            "shadow_tint": shadow.tolist(), "highlight_tint": highlight.tolist()}
    if "soft_contrast" in options:
        result["soft_contrast"] = float(1+(options["soft_contrast"]-1)*strength)
    return result


def _rgb(value):
    values = np.asarray(value, dtype=np.float64)
    if values.ndim < 1 or values.shape[-1] != 3 or not np.all(np.isfinite(values)) or np.any(values < 0) or np.any(values > 1):
        raise ValueError("Grade RGB input must contain finite normalized channels from 0 to 1")
    return values


def _hex_rgb(rgb):
    values = np.uint8(np.rint(np.clip(rgb, 0, 1) * 255))
    return "#" + "".join(f"{int(v):02X}" for v in values)


def _measurement(records, original, transformed, route):
    # Convert through actual 8-bit channels, then float64, exactly as the
    # compositor's brand_drift check does. Keeping a float32 quotient would
    # otherwise report a small nonzero drift for identical hex colours.
    quantized = np.rint(np.clip(transformed, 0, 1) * 255).astype(np.uint8) / 255.0
    delta = np.linalg.norm(rgb_to_lab(original) - rgb_to_lab(quantized), axis=-1)
    continuous = np.linalg.norm(rgb_to_lab(original) - rgb_to_lab(transformed), axis=-1)
    maximum = max(float(delta.max()), float(continuous.max()))
    return {"route": route, "method": "CIELAB DeltaE76", "illuminant": "D65",
            "color_space": "normalized sRGB", "threshold": DELTA_E_LIMIT,
            "maximum_delta_e": maximum, "maximum_quantized_delta_e": float(delta.max()),
            "maximum_continuous_delta_e": float(continuous.max()), "passed": maximum <= DELTA_E_LIMIT,
            "patches": [{**record, "before": _hex_rgb(before), "after": _hex_rgb(after),
                         "delta_e": float(de), "continuous_delta_e": float(dc)}
                        for record, before, after, de, dc in zip(records, original, quantized, delta, continuous)],
            "scope": "Grade-only color patches, including 8-bit quantization; no spatial finish, logo-position or encoded-film quality claim."}


def _sample_grid(rgb, size, evaluate):
    values = _rgb(rgb)
    shape = values.shape
    scaled = values.reshape(-1, 3) * (size - 1)
    low = np.floor(scaled).astype(np.int64)
    high = np.minimum(low + 1, size - 1)
    weight = scaled - low
    result = np.zeros_like(scaled)
    for b in (0, 1):
        for g in (0, 1):
            for r in (0, 1):
                flags = np.array([r, g, b], dtype=bool)
                indices = np.where(flags, high, low)
                factors = np.where(flags, weight, 1 - weight).prod(axis=-1)
                result += evaluate(indices) * factors[:, None]
    return result.reshape(shape)


def _grid_samples(rgb, parameters, size):
    return _sample_grid(rgb, size, lambda indices: numeric_grade(indices / (size - 1), parameters))


def derive_grade(palette, options=None, *, brand_colors=None, preset=None, pregrade_blend=.18):
    """Resolve a conservative palette-derived grade without writing files.

    The requested transform is reduced as a whole until both numeric patches
    and samples of its intended LUT grid meet a conservative 5.75 margin.
    Exported-file validation still runs separately in generate_grade().
    """
    intent = None
    if preset is not None:
        from compositor.collage_looks import preset_bundle
        bundle = preset_bundle(preset, palette)
        intent = bundle["grade_intent"]
        options = {**bundle["grade_options"], **(options or {})}
        if isinstance(pregrade_blend, bool) or not isinstance(pregrade_blend, (int, float)) or not math.isfinite(pregrade_blend) or not 0 <= pregrade_blend <= .3:
            raise ValueError("Preset asset pregrade blend must be0–.3")
    resolved = _options(options)
    records, original = _samples(palette, brand_colors)
    strength = resolved["strength"]
    adjustments = []
    for attempt in range(66):
        parameters = _parameters(palette, resolved, strength)
        if intent is not None:
            parameters["lift"] = [float(value+target*strength) for value, target in zip(parameters["lift"], intent["lift"])]
            parameters["gain"] = [float(value*(1+(target-1)*strength)) for value, target in zip(parameters["gain"], intent["gain"])]
        numeric = _measurement(records, original, numeric_grade(original, parameters), "numeric_grade")
        lut = _measurement(records, original, _grid_samples(original, parameters, resolved["lut_size"]), "sampled_LUT_grid_before_export")
        maximum = max(numeric["maximum_delta_e"], lut["maximum_delta_e"])
        if preset is not None:
            pregraded = np.rint(np.clip(original*(1-pregrade_blend)+numeric_grade(original, parameters)*pregrade_blend, 0, 1)*255)/255
            combined_numeric = _measurement(records, original, numeric_grade(pregraded, parameters), "quantized_asset_pregrade_then_numeric_master")
            combined_lut = _measurement(records, original, _grid_samples(pregraded, parameters, resolved["lut_size"]), "quantized_asset_pregrade_then_intended_LUT_master")
            maximum = max(maximum, combined_numeric["maximum_delta_e"], combined_lut["maximum_delta_e"])
        if maximum <= _DESIGN_LIMIT:
            break
        strength = strength * 0.8 if attempt < 64 else 0.0
    else:
        raise ValueError("Could not construct a brand-preserving grade")
    if strength != resolved["strength"]:
        adjustments.append({"path": "grade.options.strength", "requested": resolved["strength"], "applied": strength,
                            "reason": "Reduced the complete transform to preserve palette and original brand colors in numeric and trilinear LUT paths.",
                            "acceptance_delta_e": DELTA_E_LIMIT, "design_margin_delta_e": _DESIGN_LIMIT})
    result = {"schema": SCHEMA, "options": resolved, "parameters": parameters,
            "requested_strength": resolved["strength"], "applied_strength": strength,
            "adjustments": adjustments, "numeric_drift": numeric, "lut_drift": lut,
            "protected_original_hexes": list(brand_colors or []),
            "color_space": "normalized sRGB", "interpolation": "trilinear",
            "sample_order": "red-fastest; table axes blue, green, red, RGB-channel"}
    if preset is not None:
        result.update(look_preset=preset, intent=intent,
                      asset_pregrade={"blend": float(pregrade_blend), "measurement": {
                          "passed": combined_numeric["passed"] and combined_lut["passed"],
                          "maximum_delta_e": max(combined_numeric["maximum_delta_e"], combined_lut["maximum_delta_e"]),
                          "numeric_drift": combined_numeric, "lut_drift": combined_lut,
                          "scope": "Intended LUT grid before export; actual file verification is mandatory in generate_grade"}})
        if strength != resolved["strength"]:
            result["adjustments"][-1]["reason"] = "Reduced the entire preset transform to protect palette/original colours through both the master-only and actual quantized asset-pregrade→master paths."
    if "soft_contrast" in resolved and parameters["soft_contrast"] != resolved["soft_contrast"]:
        result["adjustments"].append({"path": "grade.parameters.soft_contrast", "requested": resolved["soft_contrast"],
                                      "applied": parameters["soft_contrast"],
                                      "reason": "The requested endpoint-normalized S-curve is attenuated with the complete measured transform, toward identity slope1."})
    return result


def _cube_grid(parameters, size):
    axis = np.linspace(0, 1, size, dtype=np.float64)
    blue, green, red = np.meshgrid(axis, axis, axis, indexing="ij")
    return numeric_grade(np.stack((red, green, blue), axis=-1), parameters)


def _write_cube(path, parameters, size, title):
    grid = _cube_grid(parameters, size)
    with Path(path).open("x", encoding="ascii", newline="\n") as stream:
        stream.write(f'TITLE "{title}"\nLUT_3D_SIZE {size}\nDOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n')
        stream.write("# normalized sRGB; red changes fastest; use trilinear interpolation\n")
        for row in grid.reshape(-1, 3):
            stream.write(" ".join(f"{float(channel):.9f}" for channel in row) + "\n")


def read_cube(path, expected_sha256=None):
    """Read a bounded local normalized-sRGB 3D .cube file and verify its hash.

    expected_sha256 is required when checking a recorded profile. Without it,
    this function validates syntax and returns the actual digest; it cannot
    determine whether a syntactically valid file has changed since a prior use.
    """
    source = _local_path(path, "LUT")
    if source.is_symlink() or not source.is_file():
        raise ValueError("LUT must be a regular local file, not a symlink")
    before = source.stat()
    if before.st_size > _MAX_CUBE_BYTES:
        raise ValueError("LUT exceeds the 32 MiB safety limit")
    raw = source.read_bytes()
    actual_sha = _sha(raw)
    if expected_sha256 is not None:
        if not isinstance(expected_sha256, str) or re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256) is None:
            raise ValueError("Expected LUT SHA-256 must contain 64 hexadecimal characters")
        if actual_sha != expected_sha256.lower():
            raise ValueError("LUT SHA-256 changed from the recorded profile")
    try:
        source_text = raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ValueError("LUT must be UTF-8/ASCII text") from exc
    seen, data, size, title = set(), [], None, ""
    domain_min, domain_max = [0.0] * 3, [1.0] * 3
    for line_number, line in enumerate(source_text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        first = stripped.split(None, 1)[0]
        if first in {"TITLE", "LUT_3D_SIZE", "DOMAIN_MIN", "DOMAIN_MAX"}:
            if data or first in seen:
                raise ValueError(f"Duplicate or late LUT header at line {line_number}")
            seen.add(first)
            try:
                tokens = shlex.split(stripped, comments=True)
                if first == "TITLE":
                    if len(tokens) != 2:
                        raise ValueError("TITLE needs one string")
                    title = tokens[1]
                elif first == "LUT_3D_SIZE":
                    if len(tokens) != 2 or re.fullmatch(r"\d+", tokens[1]) is None:
                        raise ValueError("LUT_3D_SIZE needs one integer")
                    size = int(tokens[1])
                    if not 2 <= size <= 65:
                        raise ValueError("LUT grid size must be from 2 to 65")
                else:
                    if len(tokens) != 4:
                        raise ValueError("LUT domain needs three channels")
                    channels = [float(v) for v in tokens[1:]]
                    if first == "DOMAIN_MIN":
                        domain_min = channels
                    else:
                        domain_max = channels
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f"Invalid LUT header at line {line_number}: {exc}") from exc
        else:
            if size is None:
                raise ValueError(f"LUT data needs a size header first (line {line_number})")
            try:
                row = [float(v) for v in stripped.split("#", 1)[0].split()]
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"Invalid or unsupported LUT directive at line {line_number}") from exc
            if len(row) != 3 or any(not math.isfinite(v) or not 0 <= v <= 1 for v in row):
                raise ValueError(f"LUT row {line_number} must have three finite normalized channels")
            data.append(row)
            if len(data) > size ** 3:
                raise ValueError("LUT has more rows than its declared grid")
    if size is None or len(data) != size ** 3:
        raise ValueError("LUT row count does not match its declared three-dimensional grid")
    if domain_min != [0.0] * 3 or domain_max != [1.0] * 3:
        raise ValueError("Only the normalized sRGB domain [0,1] is supported")
    after = source.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("LUT changed while it was being read")
    return {"path": str(source.resolve()), "sha256": actual_sha, "size": size, "title": title,
            "domain_min": domain_min, "domain_max": domain_max,
            "table": np.asarray(data, dtype=np.float64).reshape(size, size, size, 3),
            "interpolation": "trilinear", "sample_order": "red-fastest"}


def apply_cube(rgb, cube):
    """Apply a previously parsed LUT to normalized RGB using trilinear sampling."""
    if not isinstance(cube, dict) or type(cube.get("size")) is not int or not 2 <= cube["size"] <= 65:
        raise ValueError("Use read_cube() before applying a LUT")
    size, table = cube["size"], np.asarray(cube.get("table"), dtype=np.float64)
    if table.shape != (size, size, size, 3) or not np.all(np.isfinite(table)) or np.any(table < 0) or np.any(table > 1):
        raise ValueError("LUT table is invalid")
    return _sample_grid(rgb, size, lambda indices: table[indices[:, 2], indices[:, 1], indices[:, 0]])


def verify_grade(palette, parameters, lut_path, expected_sha256=None, *, brand_colors=None):
    """Measure actual numeric/LUT patches and require both paths to agree.

    The grid-node comparison checks the entire exported LUT against the numeric
    definition, not only the brand patches. No spatial finish is scored here.
    """
    records, original = _samples(palette, brand_colors)
    cube = read_cube(lut_path, expected_sha256)
    numeric_rgb = numeric_grade(original, parameters)
    lut_rgb = apply_cube(original, cube)
    numeric = _measurement(records, original, numeric_rgb, "numeric_grade")
    lut = _measurement(records, original, lut_rgb, "exported_cube_trilinear")
    node_error = float(np.max(np.abs(cube["table"] - _cube_grid(parameters, cube["size"]))))
    route_error = float(np.max(np.linalg.norm(rgb_to_lab(numeric_rgb) - rgb_to_lab(lut_rgb), axis=-1)))
    matched = node_error <= 0.000002
    maximum = max(numeric["maximum_delta_e"], lut["maximum_delta_e"])
    return {"passed": bool(numeric["passed"] and lut["passed"] and matched),
            "threshold": DELTA_E_LIMIT, "maximum_delta_e": maximum,
            "numeric_drift": numeric, "lut_drift": lut,
            "lut_matches_parameters": matched, "maximum_grid_channel_error": node_error,
            "maximum_numeric_lut_delta_e": route_error, "lut_size": cube["size"],
            "lut_sha256": cube["sha256"], "interpolation": "trilinear",
            "scope": "Grade-only color protection and transform agreement. Spatial finishing and actual encoded media need separate review."}


def verify_asset_pregrade(palette, parameters, lut_path, expected_sha256=None, *, blend=.18, brand_colors=None):
    """Remeasure the real 8-bit asset preparation followed by the saved LUT."""
    if isinstance(blend, bool) or not isinstance(blend, (int, float)) or not math.isfinite(blend) or not 0 <= blend <= .3:
        raise ValueError("Asset pregrade blend must be0–.3")
    records, original = _samples(palette, brand_colors)
    cube = read_cube(lut_path, expected_sha256)
    first = original*(1-blend)+numeric_grade(original, parameters)*blend
    quantized = np.rint(np.clip(first, 0, 1)*255)/255
    numeric = _measurement(records, original, numeric_grade(quantized, parameters), "actual_8bit_asset_pregrade_then_numeric_master")
    lut = _measurement(records, original, apply_cube(quantized, cube), "actual_8bit_asset_pregrade_then_exported_LUT_master")
    source = _measurement(records, original, quantized, "actual_8bit_asset_pregrade_only")
    error = float(np.max(np.abs(cube["table"]-_cube_grid(parameters, cube["size"]))))
    matched = error <= .000002
    maximum = max(numeric["maximum_delta_e"], lut["maximum_delta_e"], source["maximum_delta_e"])
    return {"passed": bool(numeric["passed"] and lut["passed"] and source["passed"] and matched),
            "threshold": DELTA_E_LIMIT, "maximum_delta_e": maximum,
            "numeric_drift": numeric, "lut_drift": lut, "pregrade_drift": source,
            "lut_matches_parameters": matched, "maximum_grid_channel_error": error,
            "lut_sha256": cube["sha256"], "blend": float(blend),
            "scope": "Actual quantized8-bit RGBA asset colour preparation, then numeric/actual exported-LUT master. Spatial materials/optics/encoding and preserved cross-era treatments are reviewed separately."}


def _preview_font(font_path):
    if font_path is None:
        return ImageFont.load_default(size=20), {"source": "Pillow built-in technical-label font", "brand_specimen": False}
    path = _local_path(font_path, "Preview font")
    if not path.is_file():
        raise ValueError("The explicitly selected preview font is missing")
    raw = path.read_bytes()
    try:
        font = ImageFont.truetype(str(path), 22)
    except (ValueError, OSError) as exc:
        raise ValueError("The explicitly selected preview font could not be loaded") from exc
    return font, {"source": "explicit local profile font", "file": path.name, "sha256": _sha(raw), "brand_specimen": True}


def _preview(path, palette, measurement, font):
    patches = measurement["lut_drift"]["patches"]
    width, header, row_height, footer = 1280, 160, 92, 96
    background = palette["base"]
    ink = palette.get("ink", palette["paper"])
    accent = palette.get("primary_accent", ink)
    picture = Image.new("RGB", (width, header + row_height * len(patches) + footer), background)
    draw = ImageDraw.Draw(picture)
    draw.text((40, 24), "BRAND GRADE / NUMERIC + EXPORTED LUT", fill=ink, font=font)
    draw.text((40, 62), "sRGB / CIELAB D65 / dE76 <= 6 / trilinear .cube", fill=ink, font=font)
    draw.text((300, 112), "ORIGINAL", fill=ink, font=font)
    draw.text((630, 112), "GRADED", fill=ink, font=font)
    draw.text((965, 112), "MEASURED dE76", fill=ink, font=font)
    boxes = []
    for index, patch in enumerate(patches):
        y = header + index * row_height
        draw.text((40, y + 22), patch["label"], fill=ink, font=font)
        before_box, after_box = [300, y + 5, 590, y + 68], [630, y + 5, 920, y + 68]
        draw.rectangle(before_box, fill=patch["before"])
        draw.rectangle(after_box, fill=patch["after"])
        draw.text((965, y + 10), f'{patch["delta_e"]:.3f}', fill=accent, font=font)
        draw.text((965, y + 40), patch["after"], fill=ink, font=font)
        boxes.append({"label": patch["label"], "before_box": before_box, "after_box": after_box})
    y = header + row_height * len(patches) + 12
    draw.text((40, y), "Grade-only patches; inspect spatial finish and encoded output separately.", fill=ink, font=font)
    picture.save(path, format="PNG")
    return {"width": picture.width, "height": picture.height, "patch_boxes": boxes}


def generate_grade(palette, output_dir, *, brand_colors=None, font_path=None, options=None, name="brand_grade", preset=None, pregrade_blend=.18):
    """Write a LUT, before/after chart and JSON evidence with exclusive outputs.

    Returned artifact paths are relative to output_dir, so a profile beside
    these files remains portable. The JSON report does not contain its own hash;
    report_sha256 is returned to its caller for the enclosing profile to retain.
    """
    if not isinstance(name, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", name) is None:
        raise ValueError("Grade output name must be a short local filename stem")
    derived = derive_grade(palette, options, brand_colors=brand_colors, preset=preset, pregrade_blend=pregrade_blend)
    font, font_record = _preview_font(font_path)
    output = _local_path(output_dir, "Grade output directory")
    if output.is_symlink() or (output.exists() and not output.is_dir()):
        raise ValueError("Grade output must be a regular directory")
    output.mkdir(parents=True, exist_ok=True)
    names = {"lut_path": name + ".cube", "preview_path": name + ".png", "report_path": name + ".json"}
    if any((output / n).exists() or (output / n).is_symlink() for n in names.values()):
        raise ValueError("Grade outputs already exist; use a new directory or name")
    with tempfile.TemporaryDirectory(prefix=".grade-", dir=output) as temporary:
        stage = Path(temporary)
        cube_path = stage / names["lut_path"]
        _write_cube(cube_path, derived["parameters"], derived["options"]["lut_size"], name)
        cube_hash = _sha(cube_path.read_bytes())
        measurement = verify_grade(palette, derived["parameters"], cube_path, cube_hash, brand_colors=brand_colors)
        if not measurement["passed"]:
            raise ValueError("The actual exported grade failed brand-color or transform-agreement verification")
        if preset is not None:
            preparation = verify_asset_pregrade(palette, derived["parameters"], cube_path, cube_hash,
                                                blend=pregrade_blend, brand_colors=brand_colors)
            if not preparation["passed"]:
                raise ValueError("The actual pregrade→master colour path failed protected-colour verification")
            derived["asset_pregrade"] = {"blend": float(pregrade_blend), "measurement": preparation}
        preview_layout = _preview(stage / names["preview_path"], palette, measurement, font)
        record = {**derived, **names, "measurement": measurement,
                  "numeric_drift": measurement["numeric_drift"], "lut_drift": measurement["lut_drift"],
                  "lut_sha256": cube_hash, "preview_sha256": _sha((stage / names["preview_path"]).read_bytes()),
                  "preview_font": font_record, "preview_layout": preview_layout}
        report_path = stage / names["report_path"]
        report_path.write_text(json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        record["report_sha256"] = _sha(report_path.read_bytes())
        published = []
        try:
            for name in names.values():
                target = output / name
                os.link(stage / name, target)
                published.append(target)
        except BaseException:
            for target in published:
                target.unlink()
            raise
    return record


def build_grade(palette, output_dir, options=None, font_path=None, *, brand_colors=None, name="brand_grade", preset=None, pregrade_blend=.18):
    """Positional convenience alias for generate_grade()."""
    return generate_grade(palette, output_dir, brand_colors=brand_colors, font_path=font_path, options=options, name=name,
                          preset=preset, pregrade_blend=pregrade_blend)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--profile", help="Local look_profile.json; uses its palette, originals, display font and grade options")
    source.add_argument("--palette", help="Local palette JSON object for profile construction")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--options", help="Local JSON grade-option overrides")
    parser.add_argument("--font", help="With --palette, an explicit local font for technical chart labels; no substitution on failure")
    parser.add_argument("--name", default="brand_grade")
    from compositor.collage_looks import PRESETS
    parser.add_argument("--preset", choices=[value for value in PRESETS if value != "era_split"], help="Opt-in calibrated brand-preserving collage look")
    parser.add_argument("--chapter", help="Actual chapter ID when grading an era_split profile")
    parser.add_argument("--pregrade-blend", type=float, default=.18)
    args = parser.parse_args(argv)
    try:
        originals, options, font_path, preset = None, None, args.font, args.preset
        selected = _local_path(args.profile or args.palette, "Grade input")
        data = json.loads(selected.read_text(encoding="utf-8"))
        if args.profile:
            if args.font:
                raise ValueError("--font is only valid with --palette; profile charts use the recorded display font")
            if not isinstance(data, dict) or data.get("schema") != "documentary-look-profile/1":
                raise ValueError("Expected a documentary-look-profile/1 input")
            if data.get("look_preset") == "era_split":
                from compositor.collage_looks import profile_for_chapter
                data = profile_for_chapter(data, args.chapter)
            elif args.chapter:
                raise ValueError("--chapter requires an era_split profile")
            preset = preset or data.get("look_preset")
            palette, originals = data["palette"], data.get("brand_colors")
            options = data.get("grade", {}).get("options")
            font_record = data.get("fonts", {}).get("display", {})
            if not isinstance(font_record, dict) or not isinstance(font_record.get("path"), str):
                raise ValueError("Profile is missing an explicit display font")
            font_file = Path(font_record["path"])
            font_file = font_file if font_file.is_absolute() else selected.parent / font_file
            font_file = _local_path(font_file, "Profile display font")
            if _sha(font_file.read_bytes()) != font_record.get("sha256"):
                raise ValueError("Profile display font changed from its recorded SHA-256")
            font_path = font_file
        else:
            if args.chapter: raise ValueError("--chapter requires a resolved era_split profile")
            palette = data
        if args.options:
            override = json.loads(_local_path(args.options, "Grade options").read_text(encoding="utf-8"))
            if not isinstance(override, dict):
                raise ValueError("Grade options must be a JSON object")
            options = {**(options or {}), **override}
        record = generate_grade(palette, args.output_dir, brand_colors=originals, font_path=font_path, options=options, name=args.name,
                                preset=preset, pregrade_blend=args.pregrade_blend)
        print(json.dumps({"status": "grade_created", "output_dir": str(Path(args.output_dir).absolute()),
                          "lut_path": record["lut_path"], "preview_path": record["preview_path"],
                          "report_path": record["report_path"], "maximum_delta_e": record["measurement"]["maximum_delta_e"],
                          "applied_strength": record["applied_strength"]}, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
