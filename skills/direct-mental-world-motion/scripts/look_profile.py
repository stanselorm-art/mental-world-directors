"""Local Documentary Grade profile contract, validation and runtime resolution.

A profile is data, never executable branding. Every asset is confined to its
profile directory and bound by SHA-256. Validation remeasures contrast and the
actual LUT; a saved success flag is not evidence. This module uses only the
existing Pillow/NumPy runtime and the standard library, with no package fetches.
"""
# Collage look/cadence concepts adapted from Paul Dantas (2026), MIT,
# documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7:
# skills/documentary-collage-motion/references/02-colors-and-looks.md and
# skills/documentary-collage-motion/scripts/style_grade.py.
# Full notice: third_party/documentary-collage-motion/LICENSE; SOURCE_NOTES.md.
# Optional type guidance follows the same source's 05-typography-and-modules.md.
from __future__ import annotations

import colorsys
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import numpy as np
from PIL import ImageFont
from asset_manifest import confined_file, file_sha256
from compositor.finishing import numeric_grade

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas/documentary-look-profile.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
CRAFT = deepcopy(SCHEMA["properties"]["craft"]["const"])
PALETTE_ROLES = tuple(SCHEMA["properties"]["palette"]["properties"])
FONT_ROLES = ("display", "text", "numerals")
SEMANTIC_SECTIONS = ("brand", "palette", "brand_colors", "fonts", "textures", "finishing", "grade", "motion", "transition_preferences", "component_skin", "sound", "thumbnail", "craft",
                     "look_preset", "cadence", "cadence_phase", "preset_calibration", "era_split", "collage_typography", "sound_palette", "marks_per_minute", "copy_budget", "speech_wps")
LOOK_PRESETS = ("archival_crt", "parchment_scrapbook", "era_split", "cyanotype_blueprint", "broadsheet_microfilm", "war_room_telemetry")
CADENCES = ("smooth", "posterize_10", "posterize_12")
CONTRAST_PAIRS = (("ink", "base"), ("paper_ink", "paper"), ("accent_ink", "primary_accent"))
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
NEUTRAL_PALETTE = {"base": "#171A1D", "ink": "#F3F4F2", "primary_accent": "#B7C9C8", "secondary_accent": "#8B999E", "warning": "#C59E97", "paper": "#EEEDE8", "paper_ink": "#24282A", "accent_ink": "#171A1D"}


class ProfileError(ValueError):
    """An incomplete, unsafe or contradictory local look profile."""


def strict_json_loads(data):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ProfileError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    def bad(value):
        raise ProfileError(f"Non-finite JSON number: {value}")
    try:
        return json.loads(data, object_pairs_hook=pairs, parse_constant=bad)
    except (ValueError, UnicodeError) as exc:
        raise ProfileError(f"Invalid JSON: {exc}") from exc


def read_json(path):
    path = Path(path)
    if not path.is_file():
        raise ProfileError(f"Missing local JSON file: {path}")
    raw = path.read_bytes()
    if len(raw) > 16 * 1024 * 1024:
        raise ProfileError("JSON input exceeds the 16 MiB local data limit")
    return strict_json_loads(raw)


def pointer_escape(value):
    return str(value).replace("~", "~0").replace("/", "~1")


def leaves(value, pointer=""):
    """Yield JSON pointers, including empty containers and null leaves."""
    if isinstance(value, dict) and value:
        for key, item in value.items():
            yield from leaves(item, pointer + "/" + pointer_escape(key))
    elif isinstance(value, list) and value:
        for index, item in enumerate(value):
            yield from leaves(item, pointer + "/" + str(index))
    else:
        yield pointer, value


def semantic_leaves(profile):
    for section in SEMANTIC_SECTIONS:
        if section in profile:
            yield from leaves(profile[section], "/" + section)


def _same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def look_variants(profile):
    """Yield each physical preset's resolved data without copying brand identity.

    The top-level era record is an orchestration choice. Its first chapter is
    intentionally also the ordinary top-level still/packaging look.
    """
    if profile.get("look_preset") == "era_split":
        for index, chapter in enumerate(profile.get("era_split", {}).get("chapters", [])):
            yield f"/era_split/chapters/{index}", chapter["preset"], chapter
    elif profile.get("look_preset") is not None:
        yield "", profile["look_preset"], profile


def optional_style_errors(profile):
    """Validate opted-in orchestration; actual scene correspondence is separate."""
    errors = []
    preset = profile.get("look_preset")
    if preset is None:
        if "era_split" in profile or "preset_calibration" in profile or "collage" in profile["finishing"]:
            errors.append("Collage finish/calibration/chapters require an explicit look_preset")
        return errors
    if any(key not in profile for key in ("cadence", "cadence_phase", "preset_calibration")):
        errors.append("An opted-in look_preset requires resolved cadence, cadence_phase and preset_calibration")
    if preset != "era_split":
        if "era_split" in profile:
            errors.append("era_split chapters require look_preset era_split")
        return errors
    chapters = profile.get("era_split", {}).get("chapters", [])
    if len(chapters) < 2:
        return errors+["era_split requires at least two resolved chapters"]
    seen, previous = set(), -1
    for index, chapter in enumerate(chapters):
        label = f"/era_split/chapters/{index}"
        identity, start = chapter["id"], chapter["start_frame"]
        if identity in seen:
            errors.append(f"{label}: repeated chapter ID")
        seen.add(identity)
        if (index == 0 and start != 0) or start <= previous:
            errors.append(f"{label}: chapters must start at zero and increase strictly")
        previous = start
        boundary = chapter["boundary"]
        if index == 0:
            if boundary is not None:
                errors.append(f"{label}: the opening chapter has no preceding boundary")
        elif boundary is None or boundary["from"] == boundary["to"]:
            errors.append(f"{label}: a later chapter needs distinct adjacent from/to IDs and motivation")
    first = chapters[0]
    for key in ("textures", "finishing", "grade", "preset_calibration"):
        if not _same(profile.get(key), first[key]):
            errors.append(f"/{key}: an era profile's top-level look must equal its opening chapter")
    return errors


def calibration_value(profile, variant, pointer):
    """Read a declared recipe's actual resolved target, retaining JSON types."""
    value = profile if pointer == "/cadence" else variant
    for token in pointer.strip("/").split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def reconcile_calibration(profile):
    """Keep source requests intact while exposing actual kit/clamp results."""
    for _, _, variant in look_variants(profile):
        for row in variant["preset_calibration"]["values"]:
            try:
                actual = calibration_value(profile, variant, row["path"])
            except (KeyError, IndexError, TypeError, ValueError):
                # Grade artifacts are generated later in the build; their
                # source intent remains unchanged until that exact step.
                continue
            if not _same(row["applied"], actual):
                row["applied"] = deepcopy(actual)
                suffix = " Resolved supplied styling/user choice or craft repair changed the applied starting value; original source request is retained."
                if suffix not in row["reason"]:
                    row["reason"] += suffix
    if profile.get("look_preset") == "era_split":
        profile["preset_calibration"] = deepcopy(profile["era_split"]["chapters"][0]["preset_calibration"])


def calibration_errors(profile):
    errors = []
    from compositor.collage_looks import preset_bundle
    for prefix, preset, variant in look_variants(profile):
        calibration = variant["preset_calibration"]
        expected = preset_bundle(preset, profile["palette"])["preset_calibration"]
        if calibration["preset"] != preset or not _same(calibration["source"], expected["source"]):
            errors.append(f"{prefix}/preset_calibration: original pinned source/preset identity changed")
        rows = calibration["values"]
        if [row["path"] for row in rows] != [row["path"] for row in expected["values"]]:
            errors.append(f"{prefix}/preset_calibration: every original calibration path must be retained exactly once")
            continue
        for row, source in zip(rows, expected["values"]):
            if not _same(row["requested"], source["requested"]) or row["units"] != source["units"]:
                errors.append(f"{prefix}/preset_calibration{row['path']}: source request or units changed")
            try:
                actual = calibration_value(profile, variant, row["path"])
                if not _same(row["applied"], actual):
                    errors.append(f"{prefix}/preset_calibration{row['path']}: applied value differs from the actual resolved profile")
            except (KeyError, IndexError, TypeError, ValueError):
                errors.append(f"{prefix}/preset_calibration{row['path']}: resolved target is missing")
        if "collage" not in variant["finishing"]:
            errors.append(f"{prefix}/finishing: preset requires its complete collage material settings")
        else:
            if variant["finishing"]["collage"]["fringe_center_px"] > variant["finishing"]["aberration_px"]:
                errors.append(f"{prefix}/finishing/collage/fringe_center_px: centre fringe exceeds the fixed edge amount")
        grade = variant["grade"]
        if grade.get("look_preset") != preset or "asset_pregrade" not in grade:
            errors.append(f"{prefix}/grade: preset requires matching generated look identity and measured asset_pregrade")
        if not _same(variant["finishing"]["grade"], grade["parameters"]):
            errors.append(f"{prefix}/finishing/grade: must exactly equal this chapter's grade.parameters")
    return errors


def schema_errors(value, schema=None, pointer=""):
    """Validate the exact subset used by the shipped Draft-2020-12 schema.

    Tests additionally use an independent jsonschema implementation. Production
    does not require that optional package. Unknown fields are rejected where
    the contract is closed; open evidence records still reject non-finite data.
    """
    schema = SCHEMA if schema is None else schema
    errors = []
    here = pointer or "/"
    if isinstance(value, float) and not math.isfinite(value):
        return [f"{here}: number must be finite"]
    if "anyOf" in schema:
        outcomes = [schema_errors(value, item, pointer) for item in schema["anyOf"]]
        if all(outcomes):
            errors.append(f"{here}: does not match an allowed shape ({outcomes[0][0]})")
        return errors
    if "const" in schema:
        try:
            matches = _same(value, schema["const"])
        except (ValueError, TypeError):
            matches = False
        if not matches:
            errors.append(f"{here}: differs from the immutable contract")
    if "enum" in schema and not any(_same(value, candidate) for candidate in schema["enum"]):
        errors.append(f"{here}: value must be one of {schema['enum']}")
    expected = schema.get("type")
    types = expected if isinstance(expected, list) else [expected] if expected else []
    matches = {"object": isinstance(value, dict), "array": isinstance(value, list), "string": isinstance(value, str), "number": isinstance(value, (int, float)) and not isinstance(value, bool), "integer": isinstance(value, int) and not isinstance(value, bool), "boolean": isinstance(value, bool), "null": value is None}
    if types and not any(matches.get(kind, False) for kind in types):
        return errors + [f"{here}: expected {' or '.join(types)}"]
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{here}: missing {key}")
        props = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, item in value.items():
            child = pointer + "/" + pointer_escape(key)
            if not isinstance(key, str):
                errors.append(f"{here}: JSON object keys must be strings")
                continue
            if "propertyNames" in schema:
                errors.extend(schema_errors(key, schema["propertyNames"], child))
            if key in props:
                errors.extend(schema_errors(item, props[key], child))
            elif additional is False:
                errors.append(f"{child}: unknown field")
            else:
                errors.extend(schema_errors(item, additional if isinstance(additional, dict) else {}, child))
    elif isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", float("inf")):
            errors.append(f"{here}: invalid number of items")
        if schema.get("uniqueItems"):
            encoded = [json.dumps(item, sort_keys=True, allow_nan=False) for item in value]
            if len(set(encoded)) != len(encoded):
                errors.append(f"{here}: duplicate items")
        for index, item in enumerate(value):
            errors.extend(schema_errors(item, schema.get("items", {}), pointer + "/" + str(index)))
    elif isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or (schema.get("minLength", 0) and not value.strip()):
            errors.append(f"{here}: empty text is not allowed")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{here}: invalid format")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if value < schema.get("minimum", -float("inf")) or value > schema.get("maximum", float("inf")):
            errors.append(f"{here}: outside the allowed range")
        if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
            errors.append(f"{here}: must be greater than {schema['exclusiveMinimum']}")
    return errors


def color_rgb(value):
    if not isinstance(value, str) or HEX.fullmatch(value) is None:
        raise ProfileError("Palette values must be exact opaque six-digit hex colours")
    return tuple(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5))


def rgb_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(float(v) * 255))):02X}" for v in rgb)


def contrast_ratio(first, second):
    def luminance(value):
        rgb = np.asarray(color_rgb(value), dtype=np.float64)
        linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
        return float(linear @ np.array([.2126, .7152, .0722]))
    low, high = sorted((luminance(first), luminance(second)))
    return (high + .05) / (low + .05)


def tint_for_contrast(foreground, background, minimum=4.5):
    """Nearest passing quantized HSL-lightness tint; hue/saturation stay fixed.

    Quantization can perturb measured hue slightly. Both the exact float hue
    and the measured output hue are recorded rather than claiming no rounding.
    """
    h, lightness, saturation = colorsys.rgb_to_hls(*color_rgb(foreground))
    if contrast_ratio(foreground, background) >= minimum:
        return foreground, None
    choices = []
    # Search the whole interval: contrast can be reachable on either side.
    for step in range(4097):
        candidate_lightness = step / 4096
        candidate = rgb_hex(colorsys.hls_to_rgb(h, candidate_lightness, saturation))
        ratio = contrast_ratio(candidate, background)
        if ratio >= minimum:
            choices.append((abs(candidate_lightness - lightness), candidate_lightness, candidate, ratio))
    if not choices:
        raise ProfileError(f"No hue-preserving tint can reach contrast {minimum:g}")
    _, result_lightness, result, ratio = min(choices)
    h_out, _, s_out = colorsys.rgb_to_hls(*color_rgb(result))
    hue_difference = min(abs(h - h_out), 1 - abs(h - h_out)) * 360 if saturation and s_out else 0.0
    return result, {"kind": "contrast_tint", "before": foreground, "after": result, "background": background, "contrast_before": contrast_ratio(foreground, background), "contrast_after": ratio, "minimum": minimum, "method": "HSL lightness only before 8-bit sRGB quantization", "hue_degrees": h * 360, "saturation": saturation, "lightness_before": lightness, "lightness_after": result_lightness, "quantized_hue_delta_degrees": hue_difference, "original_brand_hex_retained": True}


def _mark(profile, pointer, reason, kind="derived"):
    profile.setdefault("provenance", {})[pointer] = {"kind": kind, "reference": "documentary-grade.md / brand-look-system.md", "reason": reason}


def repair_style(profile, *, contrast_target=4.7):
    """Repair amounts/tints in memory before regenerating a profile's grade.

    Approved source hexes remain in brand_colors and source_resolution. Invalid
    shapes, hue changes, fixed-craft changes and non-finite values are errors.
    """
    changes = []
    for front, back in CONTRAST_PAIRS:
        background = profile["palette"][back]
        achievable = max(contrast_ratio("#000000", background), contrast_ratio("#FFFFFF", background))
        target = contrast_target if achievable >= contrast_target else 4.5
        result, record = tint_for_contrast(profile["palette"][front], background, target)
        if record:
            pointer = "/palette/" + front
            profile["palette"][front] = result
            record["pointer"] = pointer
            record["requested_headroom"] = contrast_target
            record["reason"] = "Readable text role; the exact supplied brand colour remains in the protected originals"
            changes.append(record)
            _mark(profile, pointer, record["reason"])
    schema = SCHEMA["properties"]["finishing"]
    def clamp(value, shape, pointer):
        if isinstance(value, dict):
            for key in list(value):
                if key in shape.get("properties", {}):
                    value[key] = clamp(value[key], shape["properties"][key], pointer + "/" + key)
            return value
        if shape.get("type") in {"number", "integer"}:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ProfileError(f"{pointer}: must be a finite number")
            result = min(shape.get("maximum", float("inf")), max(shape.get("minimum", -float("inf")), value))
            if result != value:
                changes.append({"kind": "craft_bound", "pointer": pointer, "before": value, "after": result, "reason": "Brand amount constrained by the fixed Documentary Grade craft range"})
                _mark(profile, pointer, "Requested amount clamped to the fixed Documentary Grade craft range")
            return result
        return value
    # Grade parameters come only from the generator, never independent clamps.
    variants = list(look_variants(profile)) if profile.get("look_preset") == "era_split" else [("", None, profile)]
    for prefix, _, variant in variants:
        finish = variant["finishing"]
        for key in finish:
            if key != "grade" and key in schema["properties"]:
                finish[key] = clamp(finish[key], schema["properties"][key], prefix + "/finishing/" + key)
        if "collage" in finish:
            centre, edge = finish["collage"]["fringe_center_px"], finish["aberration_px"]
            if centre > edge:
                pointer = prefix + "/finishing/collage/fringe_center_px"
                finish["collage"]["fringe_center_px"] = edge
                reason = "Preserve the supplied edge amount; centre fringe cannot exceed its edge fringe"
                changes.append({"kind": "fringe_relation", "pointer": pointer, "before": centre, "after": edge, "reason": reason})
                _mark(profile, pointer, reason)
    if profile.get("look_preset") == "era_split":
        for key in ("textures", "finishing", "grade", "preset_calibration"):
            profile[key] = deepcopy(profile["era_split"]["chapters"][0][key])
    if profile.get("look_preset"):
        reconcile_calibration(profile)
    profile.setdefault("adjustments", []).extend(changes)
    return changes


def validate_svg(path):
    raw = Path(path).read_bytes()
    if len(raw) > 2 * 1024 * 1024 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ProfileError("Logo SVG must be a small standalone vector without document entities")
    try:
        tree = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ProfileError(f"Invalid logo SVG: {exc}") from exc
    if tree.tag.split("}")[-1] != "svg":
        raise ProfileError("Logo must be an SVG vector")
    forbidden = {"script", "foreignObject", "image", "text", "textPath", "style", "animate", "animateTransform", "set"}
    for element in tree.iter():
        if element.tag.split("}")[-1] in forbidden:
            raise ProfileError("Logo must be exact standalone vector paths; external assets, scripts and live font text are not supported")
        for key, value in element.attrib.items():
            local = key.split("}")[-1].lower()
            if local.startswith("on") or (local == "href" and not value.startswith("#")) or re.search(r"url\(\s*['\"]?(?!#)", value, re.I):
                raise ProfileError("Logo SVG contains an external or executable reference")
    return True


def _asset(root, record, field, digest_field, label):
    path = confined_file(root, record[field], label)
    if file_sha256(path) != record[digest_field]:
        raise ProfileError(f"{label}: SHA-256 does not match the recorded original")
    return path


def _validate_collage_grades(profile, root, *, check_files):
    """Remeasure each chapter, including the actual quantized asset route."""
    from make_brand_grade import verify_grade, verify_asset_pregrade, read_cube, apply_cube
    errors, measurements, assets = [], [], []
    for prefix, preset, variant in look_variants(profile):
        grade = variant["grade"]
        row = {"path": prefix or "/", "preset": preset, "contrast": []}
        try:
            cube = None
            if check_files:
                lut = _asset(root, grade, "lut_path", "lut_sha256", prefix + " grade LUT")
                assets.append(str(lut))
                for field in ("preview", "report"):
                    assets.append(str(_asset(root, grade, field + "_path", field + "_sha256", prefix + " grade " + field)))
                recorded = read_json(root / grade["report_path"])
                for field in ("parameters", "look_preset", "intent"):
                    if not _same(recorded.get(field), grade.get(field)):
                        errors.append(f"{prefix}/grade/{field}: original measured grade report differs from this chapter")
                if recorded.get("asset_pregrade", {}).get("blend") != grade["asset_pregrade"]["blend"]:
                    errors.append(f"{prefix}/grade/asset_pregrade: measured source blend differs from this chapter")
                row["master"] = verify_grade(profile["palette"], grade["parameters"], lut, grade["lut_sha256"], brand_colors=profile["brand_colors"])
                row["asset_pregrade"] = verify_asset_pregrade(profile["palette"], grade["parameters"], lut, grade["lut_sha256"], blend=grade["asset_pregrade"]["blend"], brand_colors=profile["brand_colors"])
                if not row["master"]["passed"] or not row["asset_pregrade"]["passed"]:
                    errors.append(f"{prefix}/grade: actual master or quantized asset-pregrade/master route violates ΔE76 ≤6 or LUT/parameters agreement")
                cube = read_cube(lut, grade["lut_sha256"])
            pairs = list(CONTRAST_PAIRS)
            thumb = profile["thumbnail"]
            pair = (thumb["text_role"], thumb["background_role"])
            if pair not in pairs:
                pairs.append(pair)
            for foreground, background in pairs:
                raw = np.asarray([color_rgb(profile["palette"][foreground]), color_rgb(profile["palette"][background])])
                parameters, blend = grade["parameters"], grade["asset_pregrade"]["blend"]
                pregraded = np.rint(np.clip(raw * (1 - blend) + numeric_grade(raw, parameters) * blend, 0, 1) * 255) / 255
                routes = {"before_grade": raw, "after_numeric_grade": numeric_grade(raw, parameters), "after_asset_pregrade_numeric_master": numeric_grade(pregraded, parameters)}
                if cube is not None:
                    routes.update(after_lut=apply_cube(raw, cube), after_asset_pregrade_lut_master=apply_cube(pregraded, cube))
                ratios = {name: contrast_ratio(rgb_hex(rgb[0]), rgb_hex(rgb[1])) for name, rgb in routes.items()}
                row["contrast"].append({"foreground": foreground, "background": background, "minimum": 4.5, **ratios})
                if min(ratios.values()) < 4.5:
                    errors.append(f"{prefix}/grade: {foreground}/{background} text contrast is below 4.5 in an actual numeric/LUT or quantized pregrade route")
        except (ValueError, OSError, KeyError, TypeError) as exc:
            errors.append(f"{prefix}/grade: {exc}")
        measurements.append(row)
    return errors, measurements, assets


def validate_profile(profile, root, repair=False, *, check_files=True):
    """Return measured validation and a copy; never trust recorded pass flags.

    With repair=True, candidate tint/range fixes are returned in ``profile``.
    A changed palette requires fresh grade/chart artifacts before publishing;
    the CLI's --repair route performs that complete rebuild into a new path.
    """
    candidate = deepcopy(profile)
    candidate.pop("_runtime", None)
    errors, warnings, measurements, assets = [], [], {}, []
    changed = []
    if repair:
        try:
            changed = repair_style(candidate)
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(f"Repair could not resolve an invalid shape: {exc}")
    errors.extend(schema_errors(candidate))
    if errors:
        return {"passed": False, "errors": errors, "warnings": warnings, "measurements": measurements, "profile": candidate, "assets": [], "rebuild_required": bool(changed)}
    if "copy_budget" in candidate:
        budget = candidate["copy_budget"]
        if budget["characters"]["median"] > budget["characters"]["p90"]:
            errors.append("Copy budget median exceeds p90")
        if set(budget["punctuation"]["used"]) & set(budget["punctuation"]["never"]):
            errors.append("Punctuation rules conflict")
        if any(len(line)>budget["characters"]["p90"] for line in budget["examples"]):
            errors.append("Example exceeds the brand's copy budget")
    if "speech_wps" in candidate and candidate["speech_wps"][0]>candidate["speech_wps"][1]:
        errors.append("Invalid speech pace range")
    optional_errors = optional_style_errors(candidate)
    errors.extend(optional_errors)
    if "collage_typography" in candidate or set(candidate["fonts"]) - set(FONT_ROLES):
        from compositor.collage_typography import COLLAGE_FONT_ROLES, typography_errors, check_font_record
        errors.extend(typography_errors(candidate))
        resolutions = candidate["source_resolution"].get("collage_font_resolution")
        if not isinstance(resolutions, dict) or set(resolutions) != set(COLLAGE_FONT_ROLES):
            errors.append("/source_resolution/collage_font_resolution: require all four actual role decisions")
        else:
            measured = {}
            for role in COLLAGE_FONT_ROLES:
                try:
                    font, resolution = candidate["fonts"][role], resolutions[role]
                    if not isinstance(resolution, dict) or resolution.get("role") != role:
                        raise ProfileError("Role decision does not name this font role")
                    method = resolution.get("method")
                    if method not in {"explicit_brand_role", "reuse_compatible_bound_brand_face", "closest_eligible_local_OFL_role"}:
                        raise ProfileError("Unknown or missing role-resolution method")
                    if (resolution.get("selected_sha256") != font["sha256"] or resolution.get("selected_family") != font["family"]
                            or not isinstance(resolution.get("reason"), str) or not resolution["reason"].strip()):
                        raise ProfileError("Font decision does not bind the actual family, bytes and reason")
                    substitutions = [item for item in candidate["source_resolution"]["font_substitutions"] if item.get("role") == role]
                    fallback = method == "closest_eligible_local_OFL_role"
                    if fallback and (substitutions != [resolution] or font["license"] != "OFL-1.1"):
                        raise ProfileError("A fallback requires its exact recorded OFL substitution")
                    if not fallback and substitutions:
                        raise ProfileError("An explicit or reused brand face cannot be labelled as an automatic replacement")
                    if method == "reuse_compatible_bound_brand_face":
                        previous = resolution.get("source_role")
                        if previous not in FONT_ROLES or any(candidate["fonts"][previous][key] != font[key] for key in ("sha256", "license_sha256", "license")):
                            raise ProfileError("Reused brand font does not match the original role's exact licensed bytes")
                    if check_files:
                        actual = check_font_record(font, root, role, fallback=fallback)
                        if not _same(actual, resolution.get("actual_traits")):
                            raise ProfileError("Recorded font traits differ from the actual embedded face or measured advances")
                        measured[role] = actual
                except (ValueError, OSError, KeyError, TypeError, UnicodeError) as exc:
                    errors.append(f"/fonts/{role}: {exc}")
            if check_files:
                measurements["collage_typography"] = {"roles": measured, "scope": "Exact local face and rights hashes, SFNT traits and sampled advances; visual legibility requires review"}
    if not optional_errors and candidate.get("look_preset"):
        errors.extend(calibration_errors(candidate))
    for pointer, _ in semantic_leaves(candidate):
        if pointer not in candidate["provenance"]:
            errors.append(f"{pointer}: missing per-value provenance")
    if not _same(candidate["finishing"]["grade"], candidate["grade"]["parameters"]):
        errors.append("/finishing/grade: must exactly equal grade.parameters")
    easing = candidate["motion"]["easing"]
    if isinstance(easing, list) and (not 0 <= easing[0] <= 1 or not 0 <= easing[2] <= 1):
        errors.append("/motion/easing: Bézier time control points must be in [0,1]")
    if candidate["brand"]["identity_source"] == "confirmed_descriptor" and candidate["source_resolution"].get("descriptor_confirmed") is not True:
        errors.append("Confirmed descriptor identity lacks explicit confirmation evidence")
    original_palette = candidate["source_resolution"].get("original_palette", {})
    if isinstance(original_palette, dict):
        for value in original_palette.values():
            if value not in candidate["brand_colors"]:
                errors.append("An exact supplied palette value is missing from brand_colors")
    measurements["contrast"] = []
    for foreground, background in CONTRAST_PAIRS:
        before = contrast_ratio(candidate["palette"][foreground], candidate["palette"][background])
        rgb = np.asarray([color_rgb(candidate["palette"][foreground]), color_rgb(candidate["palette"][background])])
        after_rgb = numeric_grade(rgb, candidate["grade"]["parameters"])
        after = contrast_ratio(rgb_hex(after_rgb[0]), rgb_hex(after_rgb[1]))
        measurements["contrast"].append({"foreground": foreground, "background": background, "before_grade": before, "after_numeric_grade": after, "minimum": 4.5})
        if min(before, after) < 4.5:
            errors.append(f"{foreground}/{background}: text contrast is below 4.5 before or after grading")
    thumb = candidate["thumbnail"]
    thumb_rgb = numeric_grade([color_rgb(candidate["palette"][thumb["text_role"]]), color_rgb(candidate["palette"][thumb["background_role"]])], candidate["grade"]["parameters"])
    if min(contrast_ratio(candidate["palette"][thumb["text_role"]], candidate["palette"][thumb["background_role"]]), contrast_ratio(rgb_hex(thumb_rgb[0]), rgb_hex(thumb_rgb[1]))) < 4.5:
        errors.append("/thumbnail: selected text/background roles do not meet 4.5 contrast")
    if check_files:
        root = Path(root).resolve()
        for role, font in candidate["fonts"].items():
            try:
                path = _asset(root, font, "path", "sha256", f"{role} font")
                notice = _asset(root, font, "license_path", "license_sha256", f"{role} font licence")
                if not notice.read_text(encoding="utf-8").strip():
                    raise ProfileError("Font licence notice is empty")
                if path.suffix.lower() not in {".ttf", ".otf", ".ttc"}:
                    raise ProfileError("Font must be a local TTF, OTF or TTC file")
                ImageFont.truetype(str(path), 32)
                assets.extend((str(path), str(notice)))
            except (ValueError, OSError, KeyError, UnicodeError) as exc:
                errors.append(f"/fonts/{role}: {exc}")
        logo = candidate["brand"]["logo"]
        if logo:
            try:
                path = _asset(root, logo, "path", "sha256", "logo")
                notice = _asset(root, logo, "license_path", "license_sha256", "logo rights notice")
                if not notice.read_text(encoding="utf-8").strip():
                    raise ProfileError("Logo rights notice is empty")
                validate_svg(path)
                assets.extend((str(path), str(notice)))
            except (ValueError, OSError, KeyError, UnicodeError) as exc:
                errors.append(f"/brand/logo: {exc}")
        try:
            from make_brand_grade import verify_grade, read_cube, apply_cube
            grade = candidate["grade"]
            lut = _asset(root, grade, "lut_path", "lut_sha256", "grade LUT")
            for field in ("preview", "report"):
                assets.append(str(_asset(root, grade, field + "_path", field + "_sha256", "grade " + field)))
            assets.append(str(lut))
            measurement = verify_grade(candidate["palette"], grade["parameters"], lut, grade["lut_sha256"], brand_colors=candidate["brand_colors"])
            measurements["grade"] = measurement
            if not measurement["passed"]:
                errors.append("Grade does not preserve all protected colours within ΔE76 ≤6 or LUT/parameters disagree")
            cube = read_cube(lut, grade["lut_sha256"])
            for record in measurements["contrast"]:
                rgb = np.asarray([color_rgb(candidate["palette"][record["foreground"]]), color_rgb(candidate["palette"][record["background"]])])
                actual = apply_cube(rgb, cube)
                ratio = contrast_ratio(rgb_hex(actual[0]), rgb_hex(actual[1]))
                record["after_lut"] = ratio
                if ratio < 4.5:
                    errors.append(f"{record['foreground']}/{record['background']}: actual LUT contrast is below 4.5")
            recorded_report = read_json(root / grade["report_path"])
            if not _same(recorded_report.get("parameters"), grade["parameters"]):
                errors.append("Grade report parameters differ from the profile")
        except (ValueError, OSError, KeyError, TypeError) as exc:
            errors.append(f"/grade: {exc}")
        typography_sources = {}
        for source in candidate["source_resolution"].get("snapshots", []):
            try:
                snapshot_path = _asset(root, source, "path", "sha256", "source snapshot")
                assets.append(str(snapshot_path))
                if "collage_typography" in candidate and source["kind"] in {
                        "brand-kit", "confirmed-descriptor", "font-catalog",
                        "collage-font-catalog", "explicit-render-choices"}:
                    if source["kind"] in typography_sources:
                        raise ProfileError("Duplicate typography source snapshot")
                    typography_sources[source["kind"]] = read_json(snapshot_path)
                if source["kind"] == "brand-kit":
                    supplied = read_json(snapshot_path)
                    original = supplied.get("palette", supplied.get("brand", {}).get("palette", {}))
                    if original != candidate["source_resolution"]["original_palette"]:
                        errors.append("Original palette metadata differs from the exact supplied kit snapshot")
                elif source["kind"] == "brand-engine-result":
                    supplied = read_json(snapshot_path)
                    if any(row["hex"] not in candidate["brand_colors"] for row in supplied["palette"]["colours"]):
                        errors.append("An exact brand-engine colour is missing from protected originals")
            except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
                errors.append(f"/source_resolution/snapshots: {exc}")
        if "collage_typography" in candidate:
            from compositor.collage_typography import verify_role_sources
            try:
                verify_role_sources(candidate, root, typography_sources)
            except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
                errors.append(f"/source_resolution/collage_font_resolution: {exc}")
    else:
        warnings.append("File, font-rights and actual LUT checks were not requested; this is not a production validation")
    if candidate.get("look_preset") and not optional_errors:
        extra_errors, extra_measurements, extra_assets = _validate_collage_grades(candidate, Path(root).resolve(), check_files=check_files)
        errors.extend(extra_errors)
        measurements["collage_grades"] = extra_measurements
        assets.extend(extra_assets)
        if candidate["look_preset"] == "era_split":
            measurements["chapter_binding"] = {"status": "requires_scene", "scope": "Profile chapter metadata and grade assets verified; real adjacent shot/cut correspondence is checked by bind_scene before rendering"}
    if changed:
        warnings.append("Candidate repairs changed styling; regenerate grade, chart and evidence before publishing")
    return {"passed": not errors and not changed, "errors": errors, "warnings": warnings, "measurements": measurements, "profile": candidate, "assets": sorted(set(assets)), "rebuild_required": bool(changed)}


def load_profile(path):
    """Load and validate a local immutable snapshot, adding resolved runtime data."""
    path = Path(path).resolve()
    raw = path.read_bytes()
    if len(raw) > 16 * 1024 * 1024:
        raise ProfileError("Profile is too large")
    profile = strict_json_loads(raw)
    report = validate_profile(profile, path.parent)
    if not report["passed"]:
        raise ProfileError("Invalid look profile:\n" + "\n".join(report["errors"] + report["warnings"]))
    if path.read_bytes() != raw:
        raise ProfileError("Profile changed during validation; reload the new snapshot")
    profile = report["profile"]
    logo = profile["brand"]["logo"]
    profile["_runtime"] = {"profile_path": str(path), "root": str(path.parent), "sha256": hashlib.sha256(raw).hexdigest(), "fonts": {role: str(confined_file(path.parent, font["path"], role + " font")) for role, font in profile["fonts"].items()}, "lut_path": str(confined_file(path.parent, profile["grade"]["lut_path"], "grade LUT")), "logo_path": str(confined_file(path.parent, logo["path"], "logo")) if logo else None, "assets": report["assets"], "validation": report["measurements"]}
    return profile
