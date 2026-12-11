#!/usr/bin/env python3
"""Check actual thumbnail pixels, exact type evidence and the saved small preview.

The result is an objective production check, never a human legibility, semantic
or aesthetic approval. This local checker performs no optical text recognition.
Its required glyph masks are regenerated from the profile's exact font files;
unrecorded text or extra objects in artwork still require visual inspection.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageColor, ImageFilter, ImageOps

MOTION_SCRIPTS = Path(__file__).resolve().parents[2] / "direct-mental-world-motion" / "scripts"
if str(MOTION_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(MOTION_SCRIPTS))
from look_profile import load_profile
from compositor.typography import load_font, render_type

SCHEMA = "documentary-thumbnail/1"
REPORT_SCHEMA = "documentary-thumbnail-check/1"
MASTER_SIZE = (1280, 720)
PREVIEW_SIZE = (168, 94)
CONTENT_BOX = [0, 0, 167, 94]
MAX_FILE_BYTES = 64 * 1024 * 1024
MIN_GLYPH_HEIGHT = 9.0
MIN_WORD_INK_HEIGHT = 8
MIN_EDGE_CLEARANCE = 3
MIN_MASTER_CONTRAST = 4.5
MIN_PREVIEW_CONTRAST = 3.0
TYPE_FIELDS = frozenset({"size", "text", "font", "font_size", "font_index", "font_role",
                         "color", "tracking", "line_spacing", "padding", "align",
                         "vertical_align", "wrap"})


def _normalized(text):
    return " ".join(text.split())


def _local(value, base):
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise ValueError("Every evidence record needs an explicit local path")
    raw = str(value)
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw) or raw.startswith(("data:", "file:")) or any(ord(c) < 32 for c in raw):
        raise ValueError("Evidence paths must be local, without a URL or control characters")
    path = Path(raw).expanduser()
    return (path if path.is_absolute() else Path(base) / path).resolve()


def _bytes(path):
    path = Path(path)
    if not path.is_file() or not 0 < path.stat().st_size <= MAX_FILE_BYTES:
        raise ValueError(f"Missing, empty or oversized evidence file: {path}")
    return path.read_bytes()


def _sha(path):
    return hashlib.sha256(_bytes(path)).hexdigest()


def _json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"Duplicate JSON field: {key}")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError(f"Nonfinite JSON number: {value}")
    data = json.loads(_bytes(path).decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)
    if not isinstance(data, dict):
        raise ValueError("Thumbnail manifest must be a JSON object")
    return data


def _record(record, base, label, *, supplied=None):
    if not isinstance(record, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(record.get("sha256", ""))):
        raise ValueError(f"{label} needs a local path and an exact lowercase SHA-256")
    declared = _local(record.get("path"), base)
    path = _local(supplied, Path.cwd()) if supplied is not None else declared
    digest = _sha(path)
    if digest != record["sha256"]:
        raise ValueError(f"{label} bytes differ from the manifest SHA-256")
    # An explicit input may be a relocated identical copy. The declaration is
    # still local; a changed or missing separately declared original is refused.
    if declared != path and _sha(declared) != digest:
        raise ValueError(f"{label} supplied and declared files differ")
    return path


def _image(path, expected, label, *, mask=False):
    try:
        with Image.open(path) as opened:
            if opened.format != "PNG" or getattr(opened, "n_frames", 1) != 1:
                raise ValueError(f"{label} must be one lossless PNG image")
            if opened.size != tuple(expected):
                raise ValueError(f"{label} dimensions must be {expected[0]}×{expected[1]}")
            if opened.getexif().get(274, 1) != 1:
                raise ValueError(f"{label} must have its orientation applied to the saved pixels")
            if mask:
                if opened.mode != "L":
                    raise ValueError(f"{label} must be an 8-bit grayscale glyph-coverage mask")
                return opened.copy()
            if opened.mode not in {"RGB", "RGBA"}:
                raise ValueError(f"{label} must contain 8-bit RGB delivery pixels")
            if opened.mode == "RGBA" and opened.getchannel("A").getextrema()[0] != 255:
                raise ValueError(f"{label} must already be composited over its opaque delivery background")
            return opened.convert("RGB")
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Cannot decode {label}: {exc}") from exc


def _preview(master, profile):
    role = profile["thumbnail"]["background_role"]
    background = ImageColor.getrgb(profile["palette"][role])
    result = Image.new("RGB", PREVIEW_SIZE, background)
    contained = ImageOps.contain(master, PREVIEW_SIZE, Image.Resampling.LANCZOS)
    if contained.size != tuple(CONTENT_BOX[2:]):
        raise ValueError("The local Pillow containment result differs from the recorded preview contract")
    result.paste(contained, (0, 0))
    return result


def _preview_mask(mask):
    result = Image.new("L", PREVIEW_SIZE)
    result.paste(mask.resize(tuple(CONTENT_BOX[2:]), Image.Resampling.LANCZOS), (0, 0))
    return result


def _luminance(image):
    rgb = np.asarray(image, dtype=np.float32) / 255
    linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    return linear @ np.array([.2126, .7152, .0722], dtype=np.float32)


def _local_contrast(image, mask, *, small):
    """Conservative foreground/background percentiles around actual glyph ink.

    Fine grain and edge antialiasing do not become the declared text colour.
    Near-glyph background variation remains part of the measurement. This is a
    local production heuristic in encoded-sRGB delivery, not a WCAG certificate.
    """
    a = np.asarray(mask)
    core = a >= (160 if small else 224)
    outer = np.asarray(mask.filter(ImageFilter.MaxFilter(7 if small else 31))) > 16
    inner = np.asarray(mask.filter(ImageFilter.MaxFilter(3 if small else 7))) > 16
    ring = outer & ~inner
    if int(core.sum()) < 4 or int(ring.sum()) < 8:
        raise ValueError("Text lacks enough actual glyph-core or surrounding-background pixels for contrast measurement")
    y = _luminance(image)
    foreground, background = y[core], y[ring]
    light_text = float(np.median(foreground)) >= float(np.median(background))
    if light_text:
        lighter, darker = np.percentile(foreground, 10), np.percentile(background, 90)
    else:
        lighter, darker = np.percentile(background, 10), np.percentile(foreground, 90)
    ratio = max(1.0, float((lighter + .05) / (darker + .05)))
    return {"ratio": round(ratio, 4), "polarity": "light_on_dark" if light_text else "dark_on_light",
            "glyph_core_pixels": int(core.sum()), "background_ring_pixels": int(ring.sum()),
            "method": "10th-percentile lighter ink/background versus 90th-percentile darker ink/background; linear sRGB"}


def _text_region(record, profile, base):
    if not isinstance(record, dict) or not isinstance(record.get("id"), str) or not record["id"].strip():
        raise ValueError("Every text region needs a nonempty id")
    if record.get("font_role") != "display":
        raise ValueError("Thumbnail headline regions must use the profile's display font")
    text = record.get("text")
    spec = record.get("spec")
    if not isinstance(text, str) or not text.strip() or not isinstance(spec, dict) or set(spec) - TYPE_FIELDS:
        raise ValueError("Text regions need exact text and a supported static render_type specification")
    if spec.get("text") != text:
        raise ValueError("Text-region copy differs from its exact type specification")
    position = record.get("position")
    if not isinstance(position, list) or len(position) != 2 or any(type(v) is not int or v < 0 for v in position):
        raise ValueError("Text position must contain two nonnegative integer delivery coordinates")
    size = spec.get("size")
    if not isinstance(size, list) or len(size) != 2 or any(type(v) is not int or v <= 0 for v in size):
        raise ValueError("Text size must contain two positive integer dimensions")
    if any(p + s > limit for p, s, limit in zip(position, size, MASTER_SIZE)):
        raise ValueError("Text plane extends beyond the thumbnail; recompose rather than clipping exact copy")
    for field in ("tracking", "line_spacing"):
        if spec.get(field) != profile["component_skin"][field]:
            raise ValueError(f"Text {field} differs from look_profile.json")
    expected = profile["fonts"]["display"]["sha256"]
    if record.get("font_sha256") != expected:
        raise ValueError("Text font SHA-256 differs from the profile's exact display font")
    declared_font = _local(spec.get("font"), base)
    if _sha(declared_font) != expected:
        raise ValueError("Declared text font bytes differ from the profile's exact display font")
    exact = deepcopy(spec)
    exact["font"] = profile["_runtime"]["fonts"]["display"]
    role = profile["thumbnail"]["text_role"]
    expected_colour = ImageColor.getcolor(profile["palette"][role], "RGBA")
    if "color" in exact:
        if not isinstance(exact["color"], str) or ImageColor.getcolor(exact["color"], "RGBA") != expected_colour:
            raise ValueError("Text colour differs from the profile thumbnail text role")
    exact["color"] = profile["palette"][role]
    if "copy_budget" in profile:
        exact.update(_copy_budget=profile["copy_budget"], copy_kind="thumbnail")
    raster = render_type(exact, frame=0, fps=24, asset_root=base)
    expected_mask = Image.new("L", MASTER_SIZE)
    expected_mask.paste(raster.getchannel("A"), tuple(position))
    mask_path = _record(record.get("mask"), base, "Glyph mask")
    mask = _image(mask_path, MASTER_SIZE, "Glyph mask", mask=True)
    if mask.tobytes() != expected_mask.tobytes():
        raise ValueError("Glyph mask does not match exact copy, profile font and recorded type geometry")
    if not mask.getbbox():
        raise ValueError("The actual glyph mask is empty")
    font, actual_path = load_font(exact, base)
    heights = []
    for character in text:
        if character.isalnum():
            ink = font.getmask(character).getbbox()
            if ink is None:
                raise ValueError("A visible alphanumeric glyph has no ink in the exact font")
            heights.append((ink[3] - ink[1]) * CONTENT_BOX[3] / MASTER_SIZE[1])
    if not heights:
        raise ValueError("Thumbnail headline needs readable letters or digits")
    words = []
    for word in raster.info["words"]:
        a, b, c, d = word["box"]
        x, y = position
        bounds = [max(0, math.floor(a + x)), max(0, math.floor(b + y)),
                  min(MASTER_SIZE[0], math.ceil(c + x)), min(MASTER_SIZE[1], math.ceil(d + y))]
        isolated = Image.new("L", MASTER_SIZE)
        isolated.paste(mask.crop(tuple(bounds)), tuple(bounds[:2]))
        reduced = _preview_mask(isolated)
        ink = reduced.point(lambda v: 255 if v >= 64 else 0).getbbox()
        words.append({"text": word["text"], "native_box": [a + x, b + y, c + x, d + y],
                      "preview_ink_box": list(ink) if ink else None,
                      "preview_ink_height": ink[3] - ink[1] if ink else 0,
                      "mask": isolated, "preview_mask": reduced})
    return {"id": record["id"], "text": text, "font_path": actual_path, "font_sha256": expected,
            "minimum_preview_glyph_height": min(heights), "words": words, "mask": mask}


def check_thumbnail(manifest_path, image_path=None, preview_path=None, *, profile_path=None):
    """Return JSON-safe objective evidence; invalid or stale inputs fail closed.

    Paths in the manifest resolve against its directory. An optional independent
    ``profile_path`` binds the check to the film's expected look profile.
    ``status=valid`` never means a person has read the actual small thumbnail.
    """
    report = {"schema": REPORT_SCHEMA, "status": "invalid", "errors": [], "warnings": [], "checks": {},
              "manual_review_required": True,
              "manual_review": {"status": "not_performed", "items": [
                  "Read every word in the saved 168×94 image without zooming.",
                  "Recognize one dominant hero and the intended curiosity proposition.",
                  "Check undisclosed text, incidental labels, factual truth and actual asset rights.",
                  "Compare hierarchy, material quality and distinct concepts with the brand board."]},
              "scope": "Exact local files, profile/font identity, regenerated glyph geometry and actual-pixel heuristics; no optical text recognition, aesthetic approval or platform-overlay certification."}
    checks, errors = report["checks"], report["errors"]
    try:
        manifest_path = _local(manifest_path, Path.cwd())
        manifest = _json(manifest_path)
        report["manifest"] = str(manifest_path)
        if manifest.get("schema") != SCHEMA:
            raise ValueError(f"Thumbnail manifest schema must be {SCHEMA}")
        base = manifest_path.parent
        selected_profile = _record(manifest.get("profile"), base, "Look profile", supplied=profile_path)
        profile = load_profile(selected_profile)
        checks["profile"] = {"path": str(selected_profile), "sha256": _sha(selected_profile), "brand": profile["brand"],
                             "font_assets_and_grade": "validated by the shared look-profile loader"}
        master_path = _record(manifest.get("image"), base, "Thumbnail image", supplied=image_path)
        small_path = _record(manifest.get("preview"), base, "Thumbnail preview", supplied=preview_path)
        master = _image(master_path, MASTER_SIZE, "Thumbnail")
        small = _image(small_path, PREVIEW_SIZE, "Thumbnail preview")
        if manifest["image"].get("size") != list(MASTER_SIZE) or manifest["preview"].get("size") != list(PREVIEW_SIZE):
            errors.append("Recorded dimensions do not match the required master and preview sizes")
        if manifest["preview"].get("method") != "contain_lanczos" or manifest["preview"].get("content_box") != CONTENT_BOX:
            errors.append("Preview needs the documented proportional containment method and exact content box")
        reproduced = _preview(master, profile)
        identical = reproduced.tobytes() == small.tobytes()
        if not identical:
            errors.append("Saved preview is not the exact proportional reduction of the current master image")
        checks["images"] = {"master": {"path": str(master_path), "size": list(master.size), "sha256": _sha(master_path)},
                            "preview": {"path": str(small_path), "size": list(small.size), "sha256": _sha(small_path)},
                            "preview_pixels_reproduced": identical, "content_box": CONTENT_BOX,
                            "colour_measurement": "Encoded sRGB delivery values; no print-profile certification"}
        headline, visible = manifest.get("headline"), manifest.get("visible_text")
        if not isinstance(headline, str) or not headline.strip() or not isinstance(visible, list) or not visible or any(not isinstance(t, str) or not t.strip() for t in visible):
            raise ValueError("Headline and complete visible_text inventory must contain nonempty exact strings")
        count = len(" ".join(visible).split())
        if not 2 <= len(headline.split()) <= 4 or not 2 <= count <= 4:
            errors.append("Thumbnail must contain 2–4 visible words in total, including embedded labels")
        if count > profile["thumbnail"]["max_words"]:
            errors.append("Visible word count exceeds the look profile max_words setting")
        if _normalized(headline) != _normalized(" ".join(visible)):
            errors.append("The visible-text inventory must preserve the exact headline without additional small copy")
        checks["copy"] = {"headline": headline, "visible_text": visible, "declared_word_count": count,
                          "profile_max_words": profile["thumbnail"]["max_words"],
                          "comparison": "Whitespace normalized; case and punctuation retained", "unrecorded_raster_text": "requires visual inspection"}
        heroes = manifest.get("heroes")
        if not isinstance(heroes, list) or len(heroes) != 1 or not isinstance(heroes[0], dict):
            raise ValueError("Thumbnail must declare exactly one hero")
        hero = heroes[0]
        if not isinstance(hero.get("id"), str) or not hero["id"].strip() or hero.get("kind") not in {"object", "product", "document", "person"}:
            raise ValueError("Hero requires an id and an object, product, document or person kind")
        hero_path = _record(hero, base, "Hero source")
        if not isinstance(hero.get("rights"), dict) or not hero["rights"]:
            raise ValueError("Hero requires an explicit rights/provenance record")
        checks["hero"] = {"declared_count": 1, "id": hero["id"], "kind": hero["kind"], "path": str(hero_path),
                          "sha256": _sha(hero_path), "rights_record_present": True,
                          "actual_identity_dominance_and_permission": "requires visual and rights review"}
        regions = manifest.get("text_regions")
        if not isinstance(regions, list) or not 1 <= len(regions) <= 4 or any(not isinstance(row, dict) for row in regions):
            raise ValueError("Thumbnail needs one to four exact text regions with glyph evidence")
        if len({row.get("id") for row in regions if isinstance(row, dict)}) != len(regions):
            raise ValueError("Text-region ids must be unique")
        if _normalized(" ".join(str(row.get("text", "")) for row in regions)) != _normalized(" ".join(visible)):
            errors.append("Exact type-region copy differs from the visible-text inventory")
        combined = Image.new("L", MASTER_SIZE)
        measured = []
        for record in regions:
            region = _text_region(record, profile, base)
            if np.any((np.asarray(combined) > 32) & (np.asarray(region["mask"]) > 32)):
                errors.append("Separate headline text regions overlap actual glyph ink")
            combined = Image.fromarray(np.maximum(np.asarray(combined), np.asarray(region["mask"])), "L")
            if region["minimum_preview_glyph_height"] < MIN_GLYPH_HEIGHT:
                errors.append(f"{region['id']}: exact font glyphs are smaller than {MIN_GLYPH_HEIGHT:g}px in the preview")
            rows = []
            for word in region["words"]:
                if word["preview_ink_height"] < MIN_WORD_INK_HEIGHT:
                    errors.append(f"{region['id']}: {word['text']!r} has less than {MIN_WORD_INK_HEIGHT}px of actual reduced ink height")
                full_contrast = _local_contrast(master, word["mask"], small=False)
                small_contrast = _local_contrast(small, word["preview_mask"], small=True)
                if full_contrast["ratio"] < MIN_MASTER_CONTRAST:
                    errors.append(f"{region['id']}: {word['text']!r} native local text contrast is below {MIN_MASTER_CONTRAST:g}:1")
                if small_contrast["ratio"] < MIN_PREVIEW_CONTRAST:
                    errors.append(f"{region['id']}: {word['text']!r} preview local text contrast is below {MIN_PREVIEW_CONTRAST:g}:1")
                if MIN_MASTER_CONTRAST <= full_contrast["ratio"] < 7:
                    report["warnings"].append(f"{word['text']!r} passes the minimum but is below the thumbnail recipe's 7:1 contrast target")
                rows.append({key: value for key, value in word.items() if key not in {"mask", "preview_mask"}} |
                            {"native_contrast": full_contrast, "preview_contrast": small_contrast})
            measured.append({key: value for key, value in region.items() if key not in {"mask", "words"}} | {"words": rows})
        checks["typography"] = {"mask_reproduction": "exact pixel equality to profile-font render", "regions": measured,
                                "minimum_preview_glyph_height": MIN_GLYPH_HEIGHT, "minimum_preview_word_ink_height": MIN_WORD_INK_HEIGHT,
                                "contrast_floors": {"native": MIN_MASTER_CONTRAST, "preview": MIN_PREVIEW_CONTRAST}}
        small_mask = _preview_mask(combined).point(lambda value: 255 if value >= 32 else 0)
        box = small_mask.getbbox()
        if box is None:
            raise ValueError("Saved preview has no measurable headline glyph coverage")
        margins = [box[0], box[1], CONTENT_BOX[2] - box[2], CONTENT_BOX[3] - box[3]]
        if min(margins) < MIN_EDGE_CLEARANCE:
            errors.append(f"Actual preview glyphs need at least {MIN_EDGE_CLEARANCE}px clear space from every content edge")
        checks["clear_space"] = {"preview_ink_box": list(box), "margins_left_top_right_bottom": margins,
                                 "minimum_pixels": MIN_EDGE_CLEARANCE, "platform_controls": "not supplied; no overlay certification"}
    except (ValueError, OSError, TypeError, KeyError, UnicodeError, OverflowError) as exc:
        errors.append(str(exc))
    report["status"] = "valid" if not errors else "invalid"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest_path", nargs="?", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--image", type=Path, help="Actual 1280×720 PNG; defaults to the manifest's local path")
    parser.add_argument("--preview", type=Path, help="Actual 168×94 PNG; defaults to the manifest's local path")
    parser.add_argument("--look-profile", type=Path, help="Optional independently selected film profile")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if bool(args.manifest_path) == bool(args.manifest):
        parser.error("Supply exactly one positional manifest or --manifest")
    manifest = (args.manifest or args.manifest_path).resolve()
    report = check_thumbnail(manifest, args.image, args.preview, profile_path=args.look_profile)
    encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        output = args.output.resolve()
        protected = {manifest, *(_local(value, Path.cwd()) for value in (args.image, args.preview, args.look_profile) if value is not None)}
        for key in ("master", "preview"):
            value = report["checks"].get("images", {}).get(key, {}).get("path")
            if value: protected.add(Path(value))
        value = report["checks"].get("profile", {}).get("path")
        if value: protected.add(Path(value))
        if output in protected:
            parser.error("Report output cannot replace a checked input file")
        if output.exists():
            try:
                own_report = _json(output).get("schema") == REPORT_SCHEMA
            except (ValueError, OSError, UnicodeError):
                own_report = False
            if not own_report:
                parser.error("Report output already exists and is not a thumbnail-check report")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    return 0 if report["status"] == "valid" else 1


if __name__ == "__main__":
    raise SystemExit(main())
