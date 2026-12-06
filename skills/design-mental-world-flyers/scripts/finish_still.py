#!/usr/bin/env python3
"""Finish one local still through the optional motion companion's shared code.

No narration, clock, service, model download or installation is involved. The
basic flyer workflow/checker does not depend on this optional renderer. Exact
source/font paths remain external references, not an automatic licence grant or
font redistribution. Rendered pixels and declared inventories still need review.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import importlib.util
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import types

import numpy as np
from PIL import Image, ImageDraw, ImageOps, PngImagePlugin, __version__ as PILLOW_VERSION

SCHEMA = "mental-world-still/1"
REPORT_SCHEMA = "mental-world-still-report/1"
MAX_PIXELS = 16_777_216
MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_FILE_BYTES = 128 * 1024 * 1024
MAX_LAYERS = 128
MODULE_FILES = {
    "compositor": "scripts/compositor/__init__.py",
    "textures": "scripts/compositor/textures.py",
    "finishing": "scripts/compositor/finishing.py",
    "typography": "scripts/compositor/typography.py",
    "quality_metrics": "scripts/quality_metrics.py",
    "asset_manifest": "scripts/asset_manifest.py",
    "style_mode": "scripts/validate_style_mode.py",
}


def _sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _path(value, base=None, *, label="file"):
    if not isinstance(value, (str, os.PathLike)) or not str(value).strip():
        raise ValueError(f"{label} needs an explicit local path")
    raw = str(value)
    if any(ord(char) < 32 for char in raw) or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw):
        raise ValueError(f"{label} must be a local path without URL/control characters")
    path = Path(raw).expanduser()
    return ((Path(base) / path) if base is not None and not path.is_absolute() else path).resolve()


def _record(path, *, maximum=MAX_FILE_BYTES):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError(f"Required local file is missing: {path}")
    size = path.stat().st_size
    if not 0 < size <= maximum:
        raise ValueError(f"File is empty or exceeds the {maximum}-byte inspection limit: {path}")
    return {"path": str(path), "sha256": _sha(path), "bytes": size}


def _check_unchanged(records):
    for record in records:
        path = Path(record["path"])
        if not path.is_file() or _sha(path) != record["sha256"]:
            raise ValueError(f"Source changed during finishing; no output was published: {path}")


def resolve_motion_skill(motion_skill=None):
    """Explicit path > MOTION_SKILL_DIR > repository sibling; never download."""
    if motion_skill is not None:
        value, origin = motion_skill, "explicit --motion-skill"
    elif "MOTION_SKILL_DIR" in os.environ:
        value, origin = os.environ["MOTION_SKILL_DIR"], "MOTION_SKILL_DIR"
    else:
        value = Path(__file__).resolve().parents[2] / "direct-mental-world-motion"
        origin = "repository sibling"
    path = _path(value, label=origin)
    required = ["SKILL.md", *MODULE_FILES.values()]
    missing = [name for name in required if not (path / name).is_file()]
    if missing:
        raise ValueError(f"Optional motion companion is unavailable at {path} ({origin}); missing {', '.join(missing)}. "
                         "Supply an existing companion with --motion-skill or MOTION_SKILL_DIR. "
                         "No download is attempted; the basic flyer checker remains standalone.")
    if re.search(r"^name:\s*direct-mental-world-motion\s*$", (path / "SKILL.md").read_text(encoding="utf-8"), re.M) is None:
        raise ValueError("The supplied companion SKILL.md does not name direct-mental-world-motion")
    return path


def load_shared_modules(motion_skill):
    """Load the actual companion files under an isolated, version-bound namespace.

    The returned dictionary exposes real modules, allowing callers/tests to
    inspect their __file__ values. No texture, grade or type implementation is
    copied into this script. The legacy style validator's one absolute import is
    temporarily bound to this same companion's asset module, then restored.
    """
    root = resolve_motion_skill(motion_skill)
    digest = hashlib.sha256(str(root).encode())
    for relative in MODULE_FILES.values():
        digest.update((root / relative).read_bytes())
    prefix = "_mental_world_still_" + digest.hexdigest()[:20]
    package = types.ModuleType(prefix)
    package.__path__ = [str(root / "scripts")]
    sys.modules[prefix] = package

    def load(name, path, *, package=False):
        spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=[str(path.parent)] if package else None)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        # Compile exact source bytes rather than accepting stale .pyc metadata.
        exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
        return module

    result = {"compositor": load(prefix + ".compositor", root / MODULE_FILES["compositor"], package=True)}
    for key in ("textures", "finishing", "typography"):
        result[key] = load(prefix + ".compositor." + key, root / MODULE_FILES[key])
    for key in ("quality_metrics", "asset_manifest"):
        result[key] = load(prefix + "." + key, root / MODULE_FILES[key])
    previous = sys.modules.get("asset_manifest")
    try:
        sys.modules["asset_manifest"] = result["asset_manifest"]
        result["style_mode"] = load(prefix + ".style_mode", root / MODULE_FILES["style_mode"])
    finally:
        if previous is None:
            sys.modules.pop("asset_manifest", None)
        else:
            sys.modules["asset_manifest"] = previous
    return result


def _object(value, allowed, name):
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise ValueError(f"{name} must be an object with only these fields: {', '.join(sorted(allowed))}")
    return value


def _text(value, label, *, empty=False):
    if not isinstance(value, str) or (not empty and not value.strip()) or "\x00" in value:
        raise ValueError(f"{label} must be {'a' if empty else 'a nonempty'} string")
    return value


def _size(value, label="size"):
    if not isinstance(value, list) or len(value) != 2 or any(type(v) is not int or v <= 0 for v in value):
        raise ValueError(f"{label} must have two positive integer dimensions")
    if value[0] * value[1] > MAX_PIXELS:
        raise ValueError(f"{label} exceeds the {MAX_PIXELS}-pixel local render limit")
    return tuple(value)


def _json(path):
    record = _record(path, maximum=MAX_JSON_BYTES)
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"Duplicate JSON field: {key}")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError(f"Nonfinite JSON number is not permitted: {value}")
    value = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=pairs, parse_constant=invalid)
    return value, record


def _read_base(path, size, alpha, rgba_color):
    try:
        with Image.open(path) as original:
            if getattr(original, "n_frames", 1) != 1:
                raise ValueError("Base input must be one still image, not an animation")
            if original.width * original.height > MAX_PIXELS:
                raise ValueError("Base image exceeds the local pixel limit")
            source = {"format": original.format, "original_mode": original.mode,
                      "original_size": list(original.size), "exif_orientation": original.getexif().get(274, 1)}
            profile = original.info.get("icc_profile")
            image = ImageOps.exif_transpose(original).copy()
        if image.size != size:
            raise ValueError(f"Config size {size} differs from the EXIF-oriented base {image.size}; no implicit crop, stretch or resize is allowed")
        if image.mode not in {"RGB", "RGBA", "P", "L", "LA", "1", "CMYK", "LAB"}:
            raise ValueError(f"Unsupported base image mode {image.mode}; prepare an 8-bit correctly tagged sRGB image")
        # LAB color cannot be converted through RGB before its ICC transform.
        # Alpha is independent of that color transform; palette transparency is
        # the only supported mode requiring RGBA expansion to recover coverage.
        if image.mode in {"RGBA", "LA"}:
            alpha_plane = image.getchannel("A")
        elif image.mode in {"P", "RGB", "L"} and "transparency" in image.info:
            alpha_plane = image.convert("RGBA").getchannel("A")
        else:
            alpha_plane = Image.new("L", image.size, 255)
        source["alpha_extrema"] = list(alpha_plane.getextrema())
        if profile:
            try:
                from PIL import ImageCms
                input_profile = ImageCms.ImageCmsProfile(BytesIO(profile))
                color_source = image if image.mode in {"RGB", "CMYK", "LAB", "L"} else image.convert("RGB")
                rgb = ImageCms.profileToProfile(color_source, input_profile, ImageCms.createProfile("sRGB"), outputMode="RGB")
            except Exception as exc:
                raise ValueError("Supplied ICC profile cannot be converted to sRGB with Pillow ImageCms; prepare a correctly tagged sRGB source") from exc
            source["color_handling"] = "ICC converted to sRGB with Pillow ImageCms"
            source["source_icc_sha256"] = hashlib.sha256(profile).hexdigest()
        else:
            if image.mode in {"CMYK", "LAB"}:
                raise ValueError("CMYK/LAB base requires its actual ICC profile; untagged conversion is not silently assumed")
            rgb = image.convert("RGB")
            source["color_handling"] = "Assumed sRGB: source has no ICC profile"
        rgba = rgb.convert("RGBA"); rgba.putalpha(alpha_plane)
        _object(alpha, {"mode", "color"}, "alpha")
        mode = alpha.get("mode", "reject")
        if not isinstance(mode, str) or mode not in {"reject", "matte"}:
            raise ValueError("alpha.mode must be reject or matte")
        if mode == "matte":
            color = rgba_color(alpha.get("color"))
            if color[3] != 255:
                raise ValueError("alpha matte must be an explicit opaque color")
            rgba = Image.alpha_composite(Image.new("RGBA", size, color), rgba)
            source["alpha"] = {"mode": "matte", "color": list(color), "result": "composited over the explicit opaque matte"}
        else:
            if "color" in alpha:
                raise ValueError("alpha.color applies only to mode=matte")
            if alpha_plane.getextrema()[0] != 255:
                raise ValueError("Base contains transparency; choose an explicit alpha matte color instead of silently discarding alpha")
            source["alpha"] = {"mode": "reject", "result": "verified fully opaque source"}
        return rgba, source
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Cannot decode the local base image: {path}") from exc


def _policy(config, base, modules):
    mode = config.get("style_mode", "mental_world")
    if not isinstance(mode, str) or mode not in {"mental_world", "documentary"}:
        raise ValueError("style_mode must be mental_world or documentary")
    records, validated, coverage = [], None, {}
    manifest_path = _path(config["asset_manifest"], base, label="asset_manifest") if "asset_manifest" in config else None
    if manifest_path:
        manifest_record = _record(manifest_path, maximum=MAX_JSON_BYTES)
        loaded = modules["asset_manifest"].load_manifest(manifest_path)
        if loaded["sha256"] != manifest_record["sha256"]:
            raise ValueError("Asset manifest changed while its finishing provenance was captured")
        records.append(manifest_record)
        for identity in loaded["assets"]:
            item, path = modules["asset_manifest"].require_asset(loaded, identity)
            record = _record(path)
            if record["sha256"] != item["sha256"].lower():
                raise ValueError("Manifest asset changed while its finishing provenance was captured")
            records.append(record)
            coverage[str(path)] = {"asset_id": item["id"], "kind": item["kind"], "sha256": item["sha256"], "rights": item["rights"]}
            if "evidence_path" in item["rights"]:
                proof = _record(modules["asset_manifest"].confined_file(loaded["root"], item["rights"]["evidence_path"]))
                if proof["sha256"] != item["rights"]["evidence_sha256"].lower():
                    raise ValueError("Rights evidence changed while its finishing provenance was captured")
                records.append(proof)
    if "style_brief" in config:
        path = _path(config["style_brief"], base, label="style_brief")
        records.append(_record(path, maximum=MAX_JSON_BYTES))
        validated = modules["style_mode"].validate_style_mode(path, asset_manifest=manifest_path)
        if validated["style_mode"] != mode:
            raise ValueError("Config style_mode and the validated style brief disagree")
        for image in validated["used_images"]:
            context = image.get("context")
            if context:
                proof = _record(context["resolved_evidence_path"])
                if proof["sha256"] != context["evidence_sha256"].lower():
                    raise ValueError("Context evidence changed while its finishing provenance was captured")
                records.append(proof)
    elif mode == "documentary":
        raise ValueError("documentary finishing needs its complete authorized style_brief and the source evidence required by that brief")
    return mode, validated, records, coverage


def _thumbnail(config, size, style_report):
    if "thumbnail" not in config:
        return None
    data = _object(config["thumbnail"], {"inventory_complete", "heroes", "base_visible_text"}, "thumbnail")
    if size != (1280, 720):
        raise ValueError("The YouTube thumbnail recipe requires exactly 1280x720")
    if data.get("inventory_complete") is not True:
        raise ValueError("thumbnail.inventory_complete must explicitly confirm the complete hero and visible-text declarations")
    heroes = data.get("heroes")
    if not isinstance(heroes, list) or len(heroes) != 1:
        raise ValueError("The thumbnail recipe requires exactly one declared face/person or object hero")
    hero = _object(heroes[0], {"id", "kind", "description", "subject_id", "image_id"}, "thumbnail hero")
    _text(hero.get("id"), "hero.id"); _text(hero.get("description"), "hero.description")
    if not isinstance(hero.get("kind"), str) or hero["kind"] not in {"object", "person"}:
        raise ValueError("Thumbnail hero.kind must be object or person")
    if hero["kind"] == "person":
        if config.get("style_mode", "mental_world") != "documentary" or style_report is None:
            raise ValueError("A person hero requires explicit documentary mode and validated image/source evidence")
        subject = next((item for item in style_report["subjects"] if item["id"] == hero.get("subject_id")), None)
        image = next((item for item in style_report["used_images"] if item["id"] == hero.get("image_id")), None)
        if subject is None or subject["kind"] != "person" or image is None or subject["id"] not in image["subject_ids"]:
            raise ValueError("Person hero must bind an eligible person subject and its actual validated used image")
    elif "subject_id" in hero or "image_id" in hero:
        raise ValueError("subject_id/image_id here apply only to a documentary person hero")
    embedded = data.get("base_visible_text")
    if not isinstance(embedded, list) or len(embedded) > 128:
        raise ValueError("thumbnail.base_visible_text must explicitly list all embedded/base-image text, including [] when absent")
    text_inventory = [{"source": "base_image_declaration", "text": _text(text, "base_visible_text entry")} for text in embedded]
    for item in config["layers"]:
        if item.get("type") == "text":
            text_inventory.append({"source": item.get("id"), "text": _text(item.get("text"), "text layer")})
    if hero["kind"] == "person" and image.get("label"):
        complete_copy = " ".join(" ".join(item["text"].split()) for item in text_inventory)
        if " ".join(image["label"].split()) not in complete_copy:
            raise ValueError("The documentary reconstruction label must be included in the complete visible thumbnail text inventory")
    count = sum(len(re.findall(r"\S+", item["text"])) for item in text_inventory)
    if count > 4:
        raise ValueError(f"Thumbnail has {count} declared visible words; at most four are allowed across base image, logos and overlay text")
    return {"hero": deepcopy(hero), "visible_word_count": count, "visible_text_inventory": text_inventory,
            "inventory_basis": "Whitespace-delimited words from the complete author declaration plus rendered overlay strings; no OCR, person or object recognition",
            "readability": "review_required", "extreme_contrast_target": 7.0,
            "preview": {"size": [168, 94], "content_box": [0, 0, 167, 94],
                        "method": "Lanczos contain fit; integer raster rounding, no intentional stretch or crop; one right padding pixel"}}


def _render_layers(image, config, base, modules):
    records, fonts, masks, ids = [], [], [], set()
    common = {"id", "type", "position", "size", "opacity"}
    type_fields = {"text", "font", "font_size", "font_index", "color", "padding", "align", "vertical_align", "tracking", "line_spacing", "wrap"}
    texture_options = {"paper": set(), "card": set(), "grain": set(),
                       "halftone": {"spacing", "radius", "angle", "dot_color"},
                       "dust": {"count", "velocity", "radius", "blur"},
                       "scratches": {"count", "velocity", "width", "blur"},
                       "light_leak": {"center", "radius", "drift_px_per_frame"}}
    for layer in config["layers"]:
        kind = layer.get("type") if isinstance(layer, dict) else None
        if not isinstance(kind, str) or kind not in {"text", "texture"}:
            raise ValueError("Every still layer must have type=text or type=texture")
        _object(layer, common | (type_fields if kind == "text" else {"kind", "options", "seed"}), "layer")
        identity = _text(layer.get("id"), "layer.id")
        if identity in ids:
            raise ValueError("Layer IDs must be unique")
        ids.add(identity)
        size = _size(layer.get("size"), identity + ".size")
        position = layer.get("position", [0, 0])
        if not isinstance(position, list) or len(position) != 2 or any(type(v) is not int or v < 0 for v in position):
            raise ValueError("Layer position must be two nonnegative integer pixels")
        x, y = position
        if x + size[0] > image.width or y + size[1] > image.height:
            raise ValueError(f"{identity}: layer lies outside the canvas; no silent clipping")
        opacity = modules["textures"].number(layer.get("opacity", 1), "layer opacity", 0, 1)
        record = {"id": identity, "type": kind, "size": list(size), "position": position, "opacity": opacity}
        if kind == "text":
            _text(layer.get("text"), identity + ".text")
            font_path = _path(layer.get("font"), base, label="exact font")
            font = _record(font_path)
            spec = {key: deepcopy(value) for key, value in layer.items() if key in type_fields | {"size"}}
            spec["font"] = str(font_path)
            plane = modules["typography"].render_type(spec, frame=0, fps=1, asset_root=base)
            font.update({"font_name": list(plane.info["font_name"]), "font_size": plane.info["font_size"], "layer_id": identity})
            fonts.append(font)
            record.update({"text": layer["text"], "font": font, "words": plane.info["words"], "line_count": plane.info["line_count"]})
        else:
            family = layer.get("kind")
            if not isinstance(family, str) or family not in texture_options:
                raise ValueError("Unknown shared texture family")
            options = _object(layer.get("options", {}), {"color", "base_color", "opacity", "strength"} | texture_options[family], "texture options")
            if "color" in options and "base_color" in options and options["color"] != options["base_color"]:
                raise ValueError("Texture color and base_color disagree")
            seed = layer.get("seed", config["seed"])
            if type(seed) is not int:
                raise ValueError("Texture seed must be an integer")
            plane = modules["textures"].texture(family, size, seed=seed, frame=0, options=options)
            record.update({"kind": family, "seed": seed, "options": deepcopy(options)})
        if opacity != 1:
            plane.putalpha(plane.getchannel("A").point([round(n * opacity) for n in range(256)]))
        if kind == "text":
            mask = plane.getchannel("A")
            if not mask.getbbox():
                raise ValueError(f"{identity}: text renders no visible pixels; zero-opacity copy is not a visible inventory")
            masks.append((identity, [x, y, *size], mask))
        image.alpha_composite(plane, (x, y))
        records.append(record)
    return image, records, fonts, masks


def _png(image, path):
    metadata = PngImagePlugin.PngInfo()
    metadata.add(b"sRGB", b"\x00")
    image.save(path, format="PNG", pnginfo=metadata, compress_level=9)


def _save_json(path, document):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(document, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n"); handle.flush(); os.fsync(handle.fileno())


def _publish(stage, out):
    """Exclusively reserve a fresh directory and publish complete files.

    finishing.json is the last completion record. Hard-link publication cannot
    overwrite a concurrently created destination. On failure remove only our
    successfully linked files, never another writer's content.
    """
    out.mkdir(exist_ok=False)
    created = []
    try:
        for source in sorted(stage.iterdir(), key=lambda item: item.name == "finishing.json"):
            target = out / source.name
            os.link(source, target)
            created.append(target)
    except BaseException:
        for target in created:
            target.unlink(missing_ok=True)
        try:
            out.rmdir()
        except OSError:
            pass
        raise


def finish_still(base_image, config_path, out, *, motion_skill=None):
    """Render one still and return its review-required provenance report.

    The base is never resized. Typography uses exact supplied font files; all
    layers precede the shared finishing chain. Thumbnail dimensions/word/hero
    inventories are objective/declaration gates, not an automatic beauty pass.
    Existing outputs, including empty directories and symlinks, are preserved.
    """
    requested_out = Path(out).expanduser()
    if requested_out.exists() or requested_out.is_symlink():
        raise ValueError("Output directory already exists; choose a new directory, never overwrite a source or prior result")
    out = _path(out, label="output directory")
    config_path = _path(config_path, label="config")
    base_image = _path(base_image, label="base image")
    config, config_record = _json(config_path)
    _object(config, {"schema", "size", "seed", "style_mode", "alpha", "brand_swatches", "finishing", "layers", "thumbnail", "style_brief", "asset_manifest"}, "config")
    if config.get("schema") != SCHEMA:
        raise ValueError(f"Still config schema must be {SCHEMA}")
    size = _size(config.get("size"))
    if type(config.get("seed")) is not int:
        raise ValueError("An explicit integer seed is required")
    if not isinstance(config.get("layers"), list) or len(config["layers"]) > MAX_LAYERS:
        raise ValueError(f"layers must be an explicit list with at most {MAX_LAYERS} items")
    if any(not isinstance(item, dict) for item in config["layers"]):
        raise ValueError("Every still layer must be an object")
    base_record = _record(base_image)
    companion = resolve_motion_skill(motion_skill)
    module_records = {key: _record(companion / value) for key, value in MODULE_FILES.items()}
    tool_record = _record(Path(__file__).resolve())
    modules = load_shared_modules(companion)
    settings = modules["finishing"].resolved_settings(config.get("finishing"))
    if settings["delivery_scale"] != 1:
        raise ValueError("Still finishing requires delivery_scale=1; mobile preview is derived separately from the final native image")
    colors = config.get("brand_swatches")
    if not isinstance(colors, list) or not 1 <= len(colors) <= 32:
        raise ValueError("brand_swatches must contain 1–32 explicit opaque colors")
    grade = modules["finishing"].brand_drift(colors, settings["grade"])
    if not grade["passed"]:
        raise ValueError(f"Numeric grade exceeds the brand Delta E 76 guard: {grade['maximum_delta_e']:.6f} > 6; reduce the grade before rendering")
    mode, style_report, evidence, manifest_coverage = _policy(config, config_path.parent, modules)
    thumbnail = _thumbnail(config, size, style_report)
    image, color_info = _read_base(base_image, size, config.get("alpha", {"mode": "reject"}), modules["textures"].rgba_color)
    image, layers, fonts, masks = _render_layers(image, config, config_path.parent, modules)
    final = modules["finishing"].finish_frame(image.convert("RGB"), settings, frame=0, seed=config["seed"])
    if final.mode != "RGB" or final.size != size:
        raise ValueError("Shared finishing returned an unexpected image mode or size")
    contrasts = []
    warnings = ["Inspect the actual final image at native and intended small size; technical rendering does not certify beauty or readability."]
    for identity, region, mask in masks:
        result = modules["quality_metrics"].text_contrast(final, region=region, foreground_mask=mask, text_size="body")
        contrasts.append({"layer_id": identity, **result})
        target = 7 if thumbnail is not None else result["threshold"]
        if result["ratio"] is None or result["ratio"] < target:
            warnings.append(f"{identity}: local text contrast is unverified or below the {target}:1 {'thumbnail design target' if thumbnail is not None else 'body-text warning threshold'}; inspect and recompose.")
    if thumbnail is not None:
        warnings.append("Thumbnail hero/text completeness is author-declared, not recognized. Inspect the actual 168x94 preview, including embedded words and reconstruction labels.")
        if not masks or thumbnail["visible_text_inventory"] and any(item["source"] == "base_image_declaration" for item in thumbnail["visible_text_inventory"]):
            warnings.append("Embedded base-image text has no generated glyph masks; its contrast and mobile readability remain unverified.")
    rights_items = []
    for role, record, kinds in [("base_image", base_record, {"photo", "cutout", "texture", "logo"}),
                                *(("font", font, {"font"}) for font in fonts)]:
        match = manifest_coverage.get(record["path"])
        covered = match is not None and match["kind"] in kinds and match["sha256"].lower() == record["sha256"]
        rights_items.append({"role": role, "path": record["path"], "sha256": record["sha256"],
                             "status": "documented_permission_checked" if covered else "unverified",
                             "manifest_record": deepcopy(match) if covered else None})
    if any(item["status"] == "unverified" for item in rights_items):
        warnings.append("One or more actual base/font inputs lack matching permission records in the supplied asset manifest; their rights remain unverified. Retain and review actual permissions before delivery.")
    editable = deepcopy(config)
    for layer in editable["layers"]:
        if layer["type"] == "text":
            layer["font"] = str(_path(layer["font"], config_path.parent))
    for key in ("style_brief", "asset_manifest"):
        if key in editable:
            editable[key] = str(_path(editable[key], config_path.parent))
    output_names = {"final": "final.png", "editable_spec": "editable-spec.json", "brand_chart": "brand-delta-e.png", "brand_report": "brand-delta-e.json"}
    if thumbnail is not None:
        output_names["preview"] = "preview-168x94.png"
    protected = [base_record, config_record, tool_record, *fonts, *evidence, *module_records.values()]
    if out in {Path(record["path"]) for record in protected}:
        raise ValueError("Output aliases a protected source")
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".finish-still-", dir=out.parent))
    try:
        _png(final, stage / output_names["final"])
        _save_json(stage / output_names["editable_spec"], editable)
        grade["chart"] = {"path": output_names["brand_chart"], "columns": ["original", "numeric_grade"], "rows": "same order as patches", "spatial_effects_included": False}
        _save_json(stage / output_names["brand_report"], grade)
        chart = Image.new("RGB", (512, 64 * len(grade["patches"])))
        draw = ImageDraw.Draw(chart)
        for index, patch in enumerate(grade["patches"]):
            draw.rectangle((0, index * 64, 255, index * 64 + 63), fill=patch["before"])
            draw.rectangle((256, index * 64, 511, index * 64 + 63), fill=patch["after"])
        _png(chart, stage / output_names["brand_chart"])
        if thumbnail is not None:
            preview = Image.new("RGB", (168, 94), (0, 0, 0))
            reduced = ImageOps.contain(final, (168, 94), method=Image.Resampling.LANCZOS)
            preview.paste(reduced, (0, 0))
            thumbnail["preview"]["content_box"] = [0, 0, reduced.width, reduced.height]
            thumbnail["preview"]["padding_color"] = "#000000"
            _png(preview, stage / output_names["preview"])
        outputs = {key: {"path": name, "sha256": _sha(stage / name), "bytes": (stage / name).stat().st_size} for key, name in output_names.items()}
        report = {"schema": REPORT_SCHEMA, "status": "rendered_review_required", "quality_pass": None,
                  "seed": config["seed"], "style_mode": mode, "style_validation": style_report,
                  "inputs": {"base_image": base_record, "config": config_record, "fonts": fonts, "evidence": evidence},
                  "source_rights": {"status": "documented_permissions_checked" if all(item["status"] != "unverified" for item in rights_items) else "unverified_or_incomplete",
                                    "inputs": rights_items, "notice": modules["asset_manifest"].NOTICE},
                  "companion": {"path": str(companion), "resolution": "explicit" if motion_skill is not None else "environment" if "MOTION_SKILL_DIR" in os.environ else "repository_sibling", "modules": module_records,
                                "shared_calls": ["textures.texture (when texture layers exist)", "typography.render_type (when type layers exist)", "finishing.finish_frame", "finishing.brand_drift", "quality_metrics.text_contrast (when type exists)"]},
                  "tool": tool_record, "runtime": {"python": sys.version.split()[0], "Pillow": PILLOW_VERSION, "NumPy": np.__version__},
                  "canvas": {"size": list(size), "color_space": "sRGB", **color_info},
                  "resolved_finishing": settings, "brand_grade": grade, "layers": layers,
                  "contrast": contrasts, "thumbnail": thumbnail, "outputs": outputs, "warnings": warnings,
                  "editable_source": {"spec": output_names["editable_spec"], "base_image": str(base_image), "external_paths": True,
                                      "note": "Exact local base/font/evidence paths are references; no font or licensed asset is automatically copied. Move assets only with permission and update paths. The base remains flattened; only declared overlay layers and finishing are editable."},
                  "reproduce": {"arguments": [sys.executable, str(Path(__file__).resolve()), "--image", str(base_image), "--config", str(out / output_names["editable_spec"]), "--out", "<new-output-directory>", "--motion-skill", str(companion)], "note": "Replace the output placeholder; matching source/code/runtime hashes and seed are required for pixel reproducibility."},
                  "scope": "Static SDR still only. No narration, BPM, shot-count calculation, OCR, automatic visual/identity authentication, beauty or small-size readability certification."}
        _save_json(stage / "finishing.json", report)
        _check_unchanged(protected)
        _publish(stage, out)
        return report
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, help="Existing local base still image")
    parser.add_argument("--config", required=True, help="mental-world-still/1 JSON file")
    parser.add_argument("--out", required=True, help="New output directory; never overwritten")
    parser.add_argument("--motion-skill", help="Existing direct-mental-world-motion skill directory")
    args = parser.parse_args(argv)
    try:
        report = finish_still(args.image, args.config, args.out, motion_skill=args.motion_skill)
    except (ValueError, OSError, TypeError, KeyError, ImportError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
