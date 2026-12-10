#!/usr/bin/env python3
# Adapted from 99phx/documentary-collage-motion at c2c32f4 (MIT, Paul Dantas)
# skills/documentary-collage-motion/references/02-colors-and-looks.md
"""Build three documentary propositions and a matching editable 4:5 flyer.

All brand decisions come from one validated local look profile. Exact source
assets and notices are retained; final PNGs use the motion companion's actual
material, typography and finishing code. Objective checks never approve the
saved small image on behalf of a viewer.

The optional collage material/finish wiring follows the original adaptations of
99phx/documentary-collage-motion reference02 and style_grade.py, source commit
c2c32f4f26680fad736008cfea066403c24473c7. Preserve its MIT notice at
third_party/documentary-collage-motion/LICENSE (Copyright (c) 2026 Paul Dantas).
"""
from __future__ import annotations

import argparse
import base64
from copy import deepcopy
from functools import lru_cache
from html import escape
import hashlib
import importlib
import importlib.util
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps, PngImagePlugin


SCHEMA = "documentary-packaging/1"
SEED = 76103
MASTER_SIZE = (1280, 720)
FLYER_SIZE = (1080, 1350)
COMPOSITIONS = {
    "hero_right": {"mechanism": "concealed_receipt", "meaning": "A receipt emerges from beneath the hero, exposing a consequence hidden by the outward promise."},
    "hero_left": {"mechanism": "broken_connection", "meaning": "A visibly interrupted tether separates the hero from the promise on the opposite side."},
    "hero_center": {"mechanism": "obscured_growth", "meaning": "The hero conceals the lower part of a rising symbolic structure, questioning what success leaves unseen."},
}
REDISTRIBUTABLE_FONTS = frozenset({"OFL-1.1", "Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0"})


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def local(value, base=None):
    if not isinstance(value, (str, os.PathLike)) or not str(value).strip():
        raise ValueError("Supply an explicit local path")
    raw = str(value)
    candidate = Path(raw).expanduser()
    native_drive = bool(re.fullmatch(r"[a-zA-Z]:", candidate.drive)) and candidate.is_absolute()
    if (any(ord(c) < 32 for c in raw) or raw.startswith(("\\\\", "//"))
            or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", raw) and not native_drive):
        raise ValueError("Packaging paths must be local and contain no control characters")
    path = candidate
    path = ((Path(base) / path) if base is not None and not path.is_absolute() else path).absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Packaging paths must not follow symlinks")
    return path.resolve()


def exact_text(value, label):
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 and c != "\n" for c in value):
        raise ValueError(f"{label} requires nonempty exact copy without control characters")
    return value


def read_json(path):
    path = local(path)
    if not path.is_file() or not 0 < path.stat().st_size <= 16 * 1024 * 1024:
        raise ValueError("JSON input is missing, empty or larger than 16 MiB")
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError(f"Duplicate JSON key: {key}")
            out[key] = value
        return out
    def invalid(value):
        raise ValueError(f"Nonfinite JSON value: {value}")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs, parse_constant=invalid)


def save_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def save_png(image, path):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    chunks = PngImagePlugin.PngInfo()
    if image.mode in {"RGB", "RGBA"}:
        chunks.add(b"sRGB", b"\x00")
    image.save(path, format="PNG", pnginfo=chunks, compress_level=6)


def record(path, root):
    return {"path": Path(path).relative_to(root).as_posix(), "sha256": sha(path), "bytes": Path(path).stat().st_size}


def _script(name):
    path = Path(__file__).resolve().with_name(name + ".py")
    spec = importlib.util.spec_from_file_location("_documentary_packaging_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def shared_modules(motion_skill=None):
    finisher = _script("finish_still")
    root = finisher.resolve_motion_skill(motion_skill)
    scripts = root / "scripts"
    sys.path.insert(0, str(scripts))
    modules = {}
    for key, name in (("profile", "look_profile"), ("skin", "compositor.profile_skin"),
                      ("type", "compositor.typography"), ("finish", "compositor.finishing"),
                      ("looks", "compositor.collage_looks"),
                      ("renderer", "compositor.renderer"), ("style", "validate_style_mode"),
                      ("metrics", "quality_metrics")):
        module = importlib.import_module(name)
        if not Path(module.__file__).resolve().is_relative_to(scripts):
            raise ValueError("Another motion-companion installation is already loaded; start a fresh process with the selected companion")
        modules[key] = module
    return root, modules


def _input_brief(value, profile, modules):
    if isinstance(value, (str, Path)):
        source = local(value); brief = read_json(source); base = source.parent
        original = source.read_bytes()
    else:
        brief = deepcopy(value); base = Path.cwd(); source = None
        original = (json.dumps(brief, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    allowed = {"schema", "style_mode", "concepts", "recommended_concept", "recommendation_reason", "hero", "flyer"}
    if not isinstance(brief, dict) or set(brief) - allowed:
        raise ValueError("Packaging brief has unsupported fields")
    if brief.get("schema", "documentary-packaging-brief/1") != "documentary-packaging-brief/1":
        raise ValueError("Packaging brief schema must be documentary-packaging-brief/1")
    if brief.get("style_mode", "documentary") not in {"documentary", "mental_world"}:
        raise ValueError("style_mode must be documentary or mental_world")
    concepts = brief.get("concepts")
    if not isinstance(concepts, list) or len(concepts) != 3:
        raise ValueError("Author exactly three thumbnail concepts with distinct propositions")
    for item in concepts:
        if not isinstance(item, dict) or set(item) != {"id", "headline", "proposition", "composition"}:
            raise ValueError("Each concept needs exactly id, headline, proposition and composition")
        if not isinstance(item["id"], str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", item["id"]):
            raise ValueError("Concept id must be a lowercase filename-safe name")
        for field in ("headline", "proposition"):
            exact_text(item[field], field)
        if not 2 <= len(item["headline"].split()) <= profile["thumbnail"]["max_words"]:
            raise ValueError("Every headline must contain 2–4 visible words within the profile maximum")
        if item["composition"] not in COMPOSITIONS:
            raise ValueError("composition must be hero_right, hero_left or hero_center")
    if len({item["id"] for item in concepts}) != 3 or len({item["composition"] for item in concepts}) != 3:
        raise ValueError("Use three unique ids and the three distinct spatial relationships, not crops of one arrangement")
    if len({" ".join(item["proposition"].casefold().split()) for item in concepts}) != 3:
        raise ValueError("The three concepts must make different propositions")
    if brief.get("recommended_concept") not in {item["id"] for item in concepts}:
        raise ValueError("recommended_concept must identify one authored concept")
    if "recommendation_reason" in brief:
        exact_text(brief["recommendation_reason"], "recommendation_reason")
    flyer = brief.get("flyer")
    if not isinstance(flyer, dict) or set(flyer) != {"title", "subtitle", "footer"}:
        raise ValueError("flyer needs exactly title, subtitle and footer")
    for key, value in flyer.items():
        exact_text(value, "flyer." + key)
    hero = brief.get("hero")
    hero_fields = {"id", "path", "sha256", "kind", "description", "source", "rights", "visible_text", "style_brief", "asset_manifest", "subject_id", "image_id"}
    if not isinstance(hero, dict) or set(hero) - hero_fields:
        raise ValueError("hero needs one local source, hash, provenance and rights record")
    path = local(hero.get("path"), base)
    if not path.is_file() or not 0 < path.stat().st_size <= 64 * 1024 * 1024 or hero.get("sha256") != sha(path):
        raise ValueError("Hero file is missing, oversized or differs from its exact SHA-256")
    kind = hero.get("kind", "object")
    if kind not in {"object", "product", "document", "person"}:
        raise ValueError("Hero kind must be object, product, document or person")
    exact_text(hero.get("source"), "hero.source")
    rights = hero.get("rights")
    if not isinstance(rights, (str, dict)) or not rights:
        raise ValueError("Hero rights must be explicitly recorded")
    if isinstance(rights, str):
        exact_text(rights, "hero.rights")
    embedded = hero.get("visible_text", [])
    if not isinstance(embedded, list) or any(not isinstance(s, str) or not s.strip() for s in embedded):
        raise ValueError("hero.visible_text must list every embedded word or be an explicit empty list")
    if embedded:
        raise ValueError("This exact 2–4-word headline route needs a hero without embedded text; select another authorized asset or author a combined-copy layout")
    evidence = None
    if kind == "person":
        if brief.get("style_mode", "documentary") != "documentary":
            raise ValueError("A person hero requires the explicitly selected documentary route")
        evidence = modules["style"].validate_style_mode(local(hero.get("style_brief"), base),
            asset_manifest=local(hero.get("asset_manifest"), base))
        subject = next((row for row in evidence["subjects"] if row["id"] == hero.get("subject_id")), None)
        image = next((row for row in evidence["used_images"] if row["id"] == hero.get("image_id")), None)
        if (evidence["style_mode"] != "documentary" or subject is None or subject["kind"] != "person"
                or image is None or subject["id"] not in image["subject_ids"]
                or image["sha256"] != hero["sha256"]):
            raise ValueError("Person hero is not bound to the actual authorized image and subject")
        if image.get("label"):
            raise ValueError("A reconstruction needs its visible disclosure in the 2–4-word budget; author another layout instead of omitting that label")
    return brief, path, original, source, evidence


def _copy_profile(profile, target):
    source_root = Path(profile["_runtime"]["root"])
    target.mkdir(parents=True)
    for role, font in profile["fonts"].items():
        if font["license"] not in REDISTRIBUTABLE_FONTS:
            raise ValueError(f"{role} font's embedding/redistribution licence is not recognized: {font['license']}; supply an explicitly redistributable brand font")
    protected = {profile["_runtime"]["profile_path"]: profile["_runtime"]["sha256"]}
    (target / "look_profile.json").write_bytes(Path(profile["_runtime"]["profile_path"]).read_bytes())
    for value in profile["_runtime"]["assets"]:
        source = local(value)
        relative = source.relative_to(source_root)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
        protected[str(source)] = sha(source)
    return protected


def _hero_image(path):
    with Image.open(path) as source:
        if getattr(source, "n_frames", 1) != 1 or source.width * source.height > 16_777_216:
            raise ValueError("Hero must be one still of at most 16 million pixels")
        image = ImageOps.exif_transpose(source).copy()
        icc = source.info.get("icc_profile")
    if icc:
        from PIL import ImageCms
        alpha = image.convert("RGBA").getchannel("A")
        converted = ImageCms.profileToProfile(image.convert("RGB") if image.mode not in {"RGB", "CMYK", "LAB", "L"} else image,
            ImageCms.ImageCmsProfile(BytesIO(icc)), ImageCms.createProfile("sRGB"), outputMode="RGB")
        image = converted.convert("RGBA"); image.putalpha(alpha)
    elif image.mode in {"CMYK", "LAB"}:
        raise ValueError("CMYK or LAB hero needs its actual ICC profile; no untagged conversion is assumed")
    image = image.convert("RGBA")
    bounds = image.getchannel("A").getbbox()
    if bounds is None:
        raise ValueError("Hero is completely transparent")
    return image.crop(bounds), list(bounds), "ICC converted to sRGB" if icc else "Assumed sRGB; no source ICC profile"


def _rgb(value):
    return ImageColor.getrgb(value)


def _svg_color(value):
    rgb = _rgb(value) if isinstance(value, str) else value[:3]
    return "rgb(" + ",".join(str(int(c)) for c in rgb) + ")"


def _uri(path, mime):
    return "data:" + mime + ";base64," + base64.b64encode(Path(path).read_bytes()).decode("ascii")


def balance_paragraph(spec, rendered, typography, asset_root):
    """Reflow an automatic final-word orphan without changing copy or type.

    A dynamic programme retains the existing line count and exact font size.
    Only whole-word line breaks move. Deliberately supplied line breaks remain
    authoritative, and an impossible equal-size reflow requires recomposition.
    """
    lines = {}
    for word in rendered.info["words"]:
        lines.setdefault(word["box"][1], []).append(word["text"])
    record = {"status": "unchanged", "source_text": spec["text"],
              "font_size_preserved": spec["font_size"], "line_count": len(lines)}
    if "\n" in spec["text"]:
        return spec, rendered, {**record, "reason": "Explicit author line breaks are preserved"}
    if len(lines) < 2 or len(list(lines.values())[-1]) != 1:
        return spec, rendered, {**record, "reason": "No automatic final one-word orphan"}
    font, _ = typography.load_font(spec, asset_root)
    _, right, _, left = typography._padding(spec["padding"])
    maximum = spec["size"][0] - left - right
    tracking = spec["tracking"]
    tokens = spec["text"].split()
    count = len(lines)
    target = typography.text_width(" ".join(tokens), font, tracking) / count

    @lru_cache(maxsize=None)
    def partition(first, remaining):
        if remaining == 1:
            if len(tokens) - first < 2:
                return None
            line = " ".join(tokens[first:])
            width = typography.text_width(line, font, tracking)
            return ((width - target) ** 2, (line,)) if width <= maximum else None
        best = None
        for last in range(first + 1, len(tokens)):
            # One token for each intermediate line, then at least two on last.
            if len(tokens) - last < remaining:
                continue
            line = " ".join(tokens[first:last])
            width = typography.text_width(line, font, tracking)
            if width > maximum:
                continue
            tail = partition(last, remaining - 1)
            if tail is None:
                continue
            candidate = ((width - target) ** 2 + tail[0], (line, *tail[1]))
            if best is None or candidate < best:
                best = candidate
        return best

    result = partition(0, count)
    if result is None:
        raise ValueError("The body paragraph leaves a final one-word orphan with no fitting same-size reflow; recompose its box or authorize different copy")
    definition = {**spec, "text": "\n".join(result[1])}
    raster = typography.render_type(definition, frame=0, fps=24, asset_root=asset_root)
    return definition, raster, {**record, "status": "balanced_line_breaks",
        "lines": list(result[1]), "normalized_copy_preserved": " ".join(definition["text"].split()) == " ".join(spec["text"].split()),
        "reason": "Whole-word line breaks balance an automatically wrapped final one-word orphan"}


class Composition:
    def __init__(self, size, profile, modules, directory, identity):
        self.size, self.profile, self.modules = size, profile, modules
        self.directory, self.identity = directory, identity
        self.nodes, self.type_records, self.asset_records = [], [], []
        self.filters = []
        palette, thumbnail = profile["palette"], profile["thumbnail"]
        self.background = palette[thumbnail["background_role"]]
        self.ink, self.accent = palette[thumbnail["text_role"]], palette[thumbnail["accent_role"]]
        style = modules["skin"].skin_component({"component": "document_callout", "size": list(size)}, profile)
        style["paper_color"] = self.background
        self.canvas = modules["skin"].material_plane(size, style, SEED)
        if profile.get("look_preset"):
            self.canvas = modules["looks"].apply_preset_material(
                self.canvas, profile,
                layer={"id": "packaging-background", "kind": "texture", "role": "background",
                       "material_roles": {"background_role": thumbnail["background_role"],
                                          "ink_role": thumbnail["text_role"],
                                          "accent_role": thumbnail["accent_role"]}},
                frame=0, seed=SEED)
        background = directory / "assets" / (identity + "-background.png")
        save_png(self.canvas, background)
        self.nodes.append(f'<image id="material-background" x="0" y="0" width="{size[0]}" height="{size[1]}" href="{_uri(background, "image/png")}"/>')
        self.asset_records.append({"file": background.relative_to(directory).as_posix(), "sha256": sha(background)})

    def polygon(self, points, fill, opacity=1):
        color = _rgb(fill) if isinstance(fill, str) else tuple(fill[:3])
        layer = Image.new("RGBA", self.size)
        ImageDraw.Draw(layer).polygon(points, fill=(*color, round(255 * opacity)))
        self.canvas.alpha_composite(layer)
        encoded = " ".join(f"{x:.3f},{y:.3f}" for x, y in points)
        self.nodes.append(f'<polygon points="{encoded}" fill="{_svg_color(color)}" opacity="{opacity:.6f}"/>')

    def line(self, points, fill, width, opacity=1):
        color = _rgb(fill) if isinstance(fill, str) else tuple(fill[:3])
        layer = Image.new("RGBA", self.size)
        ImageDraw.Draw(layer).line(points, fill=(*color, round(255 * opacity)), width=max(1, round(width)), joint="curve")
        self.canvas.alpha_composite(layer)
        encoded = " ".join(f"{x:.3f},{y:.3f}" for x, y in points)
        self.nodes.append(f'<polyline points="{encoded}" fill="none" stroke="{_svg_color(color)}" stroke-width="{width:.3f}" stroke-linejoin="round" opacity="{opacity:.6f}"/>')

    def ellipse(self, box, fill, opacity=1):
        color = _rgb(fill) if isinstance(fill, str) else tuple(fill[:3])
        layer = Image.new("RGBA", self.size)
        ImageDraw.Draw(layer).ellipse(box, fill=(*color, round(255 * opacity)))
        self.canvas.alpha_composite(layer)
        x, y, right, bottom = box
        self.nodes.append(f'<ellipse cx="{(x+right)/2:.3f}" cy="{(y+bottom)/2:.3f}" rx="{(right-x)/2:.3f}" ry="{(bottom-y)/2:.3f}" fill="{_svg_color(color)}" opacity="{opacity:.6f}"/>')

    def add_hero(self, hero, box, source_path, crop):
        x, y, width, height = map(round, box)
        image = ImageOps.contain(hero, (width, height), Image.Resampling.LANCZOS)
        position = (x + (width - image.width) // 2, y + (height - image.height) // 2)
        if position[0] < 0 or position[1] < 0 or position[0] + image.width > self.size[0] or position[1] + image.height > self.size[1]:
            raise ValueError("Hero would be clipped; recompose its actual visible bounds")
        treatment = self.profile["thumbnail"]["hero_treatment"]
        radius = {"paper_object": 12, "metal_object": 5, "cutout": 9}[treatment]
        opacity = self.profile["component_skin"]["shadow_opacity"]
        mask = Image.new("L", self.size)
        offset = round(9 + self.profile["motion"]["speed"] * 5)
        mask.paste(image.getchannel("A"), (position[0] + offset, position[1] + offset))
        mask = mask.filter(ImageFilter.GaussianBlur(radius)).point(lambda value: round(value * opacity))
        shadow = Image.new("RGBA", self.size, tuple(round(c * .25) for c in _rgb(self.background)) + (0,))
        shadow.putalpha(mask); self.canvas.alpha_composite(shadow)
        shadow_path = self.directory / "assets" / (self.identity + "-contact-shadow.png")
        save_png(shadow, shadow_path)
        self.nodes.append(f'<image id="contact-shadow" x="0" y="0" width="{self.size[0]}" height="{self.size[1]}" href="{_uri(shadow_path, "image/png")}"/>')
        self.asset_records.append({"file": shadow_path.relative_to(self.directory).as_posix(), "sha256": sha(shadow_path)})
        self.canvas.alpha_composite(image, position)
        # The lossless render derivative retains EXIF orientation, ICC handling
        # and the alpha-bound crop consistently in both SVG and native output.
        # Its separate original is never overwritten or mislabelled as edited.
        normalized = self.directory / "assets/hero-render.png"
        self.nodes.append(f'<image id="hero" x="{position[0]}" y="{position[1]}" width="{image.width}" height="{image.height}" href="{_uri(normalized, "image/png")}"/>')
        self.asset_records.append({"file": normalized.relative_to(self.directory).as_posix(), "sha256": sha(normalized)})
        self.asset_records.append({"file": source_path.relative_to(self.directory).as_posix(), "sha256": sha(source_path)})
        return {"source_crop": crop, "box": [*position, image.width, image.height], "treatment": treatment,
                "contact_shadow": {"radius": radius, "opacity": opacity, "offset": offset}, "original_bytes_retained": True}

    def add_type(self, identity, text, box, *, role="display", maximum=164, minimum=24, align="left"):
        x, y, width, height = map(round, box)
        font = self.profile["fonts"][role]
        font_path = "direction/" + font["path"]
        skin = self.profile["component_skin"]
        plane = None
        for pixels in range(maximum, minimum - 1, -1):
            spec = {"size": [width, height], "text": text, "font": font_path, "font_size": pixels,
                    "color": self.ink, "padding": 4, "align": align, "vertical_align": "middle",
                    "tracking": skin["tracking"], "line_spacing": skin["line_spacing"], "wrap": True}
            try:
                plane = self.modules["type"].render_type(spec, frame=0, fps=24, asset_root=self.directory)
                break
            except ValueError as exc:
                if "overflow" not in str(exc).lower():
                    raise
        if plane is None:
            raise ValueError(f"{identity}: exact copy does not fit at a useful size; shorten authorized copy or recompose")
        paragraph = None
        if role == "text":
            spec, plane, paragraph = balance_paragraph(spec, plane, self.modules["type"], self.directory)
        mask = Image.new("L", self.size); mask.paste(plane.getchannel("A"), (x, y))
        support, filter_attribute = None, ""
        collage = self.profile["finishing"].get("collage")
        if self.profile.get("look_preset") and collage is not None:
            preblur = collage["pre_blur_px"]
            fringe = self.profile["finishing"]["aberration_px"]
            if preblur or fringe:
                # An actual brand-ground underprint separates type from noisy
                # paper before the unchanged optical finish. It does not make
                # the letters heavier, exempt them from CRT effects, or change
                # the original glyph-core mask used for decoded-pixel checks.
                radius = max(1, math.ceil(skin["line_width"]+3*preblur+fringe))
                support_mask = mask.filter(ImageFilter.MaxFilter(2*radius+1))
                backing = Image.new("RGBA", self.size, _rgb(self.background)+(255,))
                backing.putalpha(support_mask)
                self.canvas.alpha_composite(backing)
                support_path = self.directory / "masks" / (self.identity+"-"+identity+"-underprint.png")
                save_png(support_mask, support_path)
                support = {"method": "brand_background_glyph_underprint", "radius_px": radius,
                    "color_role": self.profile["thumbnail"]["background_role"], "color": self.background,
                    "source_settings": {"pre_blur_px": preblur, "aberration_px": fringe,
                                        "component_line_width": skin["line_width"]},
                    "support_mask": record(support_path, self.directory),
                    "glyph_mask_changed": False, "stage": "editable prefinish before shared finish once",
                    "reason": "Separate actual glyphs from textured ground while retaining the complete optical treatment"}
                filter_id = self.identity+"-"+identity+"-underprint"
                self.filters.append(f'<filter id="{escape(filter_id)}" filterUnits="userSpaceOnUse" x="0" y="0" width="{self.size[0]}" height="{self.size[1]}" color-interpolation-filters="sRGB"><feMorphology in="SourceAlpha" operator="dilate" radius="{radius}" result="glyph-support"/><feFlood flood-color="{_svg_color(self.background)}" result="brand-ground"/><feComposite in="brand-ground" in2="glyph-support" operator="in" result="underprint"/><feMerge><feMergeNode in="underprint"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
                filter_attribute = f' filter="url(#{escape(filter_id)})"'
        self.canvas.alpha_composite(plane, (x, y))
        mask_path = self.directory / "masks" / (self.identity + "-" + identity + ".png")
        save_png(mask, mask_path)
        exact_font, _ = self.modules["type"].load_font(spec, self.directory)
        ascent, _ = exact_font.getmetrics()
        lines = {}
        for word in plane.info["words"]:
            lines.setdefault(word["box"][1], []).append(word)
        spans = []
        for top, words in lines.items():
            # Explicit x positions retain the native word advances and wrapping.
            for index, word in enumerate(words):
                content = word["text"]
                spans.append(f'<tspan x="{x+word["box"][0]:.6f}" y="{y+top+ascent:.6f}">{escape(content)}</tspan>')
        self.nodes.append(f'<text id="{escape(identity)}" font-family="{escape(font["family"])}" font-size="{pixels}" letter-spacing="{skin["tracking"]}" fill="{_svg_color(self.ink)}" xml:space="preserve"{filter_attribute}>{" ".join(spans)}</text>')
        item = {"id": identity, "text": spec["text"], "font_role": role, "font_sha256": font["sha256"],
                "position": [x, y], "spec": spec, "mask": record(mask_path, self.directory),
                "words": deepcopy(plane.info["words"]), "line_count": plane.info["line_count"]}
        if paragraph is not None:
            item["paragraph_layout"] = paragraph
        if support is not None:
            item["optical_underprint"] = support
        self.type_records.append(item)
        return item

    def add_logo(self, box):
        logo = self.profile["brand"]["logo"]
        if not logo:
            return None
        x, y, width, height = map(round, box)
        path = self.directory / "direction" / logo["path"]
        image = self.modules["renderer"].open_local_image(path, (width, height))
        image = ImageOps.contain(image, (width, height), Image.Resampling.LANCZOS)
        position = (x + (width - image.width) // 2, y + (height - image.height) // 2)
        self.canvas.alpha_composite(image, position)
        self.nodes.append(f'<image id="exact-brand-logo" x="{x}" y="{y}" width="{width}" height="{height}" preserveAspectRatio="xMidYMid meet" href="{_uri(path, "image/svg+xml")}"/>')
        self.asset_records.append({"file": path.relative_to(self.directory).as_posix(), "sha256": sha(path)})
        return {"path": path.relative_to(self.directory).as_posix(), "sha256": logo["sha256"], "box": list(box),
                "original_vector_unchanged": True, "rasterizer": "local FFmpeg/librsvg"}

    def save(self, stem):
        prefinish = self.directory / (stem + "-prefinish.png")
        save_png(self.canvas.convert("RGB"), prefinish)
        finished = self.modules["finish"].finish_frame(
            self.canvas.convert("RGB"), self.profile["finishing"], frame=0, seed=SEED,
            profile=self.profile)
        final = self.directory / (stem + ".png")
        save_png(finished, final)
        faces, font_records, seen = [], [], set()
        for region in self.type_records:
            font = self.profile["fonts"][region["font_role"]]
            if font["sha256"] in seen:
                continue
            seen.add(font["sha256"])
            path = self.directory / "direction" / font["path"]
            faces.append("@font-face{font-family:'" + font["family"].replace("'", "\\'") + "';src:url('" + _uri(path, "font/ttf") + "');}")
            font_records.append({"role": region["font_role"], "family": font["family"],
                "file": "direction/" + font["path"], "sha256": font["sha256"],
                "license": "direction/" + font["license_path"], "license_id": font["license"], "embedded": True})
        source = self.directory / (stem + ".svg")
        metadata = {"source_stage": "editable pre-finish composition", "final_png": final.name,
                    "profile_sha256": self.profile["_runtime"]["sha256"], "finishing": self.profile["finishing"],
                    "note": "Exact text, shapes and original image/vector assets remain editable. Regenerate the final PNG after edits; the deterministic spatial finish is applied once outside this SVG."}
        if self.profile.get("look_preset"):
            metadata["collage_look"] = {"preset": self.profile["look_preset"],
                "chapter": self.profile.get("era_split", {}).get("chapters", [{}])[0].get("id"),
                "frame": 0, "cadence_scope": "Single still; no temporal holds or audio are generated"}
        source.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.size[0]}" height="{self.size[1]}" viewBox="0 0 {self.size[0]} {self.size[1]}">\n<metadata>{escape(json.dumps(metadata, ensure_ascii=False))}</metadata>\n<defs><style>{escape("".join(faces))}</style>{"".join(self.filters)}</defs>\n' + "\n".join(self.nodes) + "\n</svg>\n", encoding="utf-8")
        return finished, final, source, font_records, prefinish


def mechanism(art, kind, *, flyer=False):
    """Original nonnumeric geometry; each relation develops a different thought."""
    w, h = art.size
    motion, skin = art.profile["motion"], art.profile["component_skin"]
    lean = max(-12., min(12., (motion["speed"] - 1) * 16 + motion["overshoot"] * 35))
    stroke = max(2, skin["line_width"] * 2)
    accent, base = art.accent, art.background
    if flyer and kind == "hero_right":
        points = [(w * .2, h * .68), (w * .68, h * .62), (w * .79, h * .84), (w * .28, h * .88)]
        art.polygon(points, accent, .22)
        for index in range(5):
            y = h * (.77 + index * .018)
            art.line([(w * .24, y), (w * (.61 - index * .035), y - 48 + lean)], accent, stroke)
        art.line([(w * .16, h * .78), (w * .16, h * .88), (w * .58, h * .88)], accent, stroke)
    elif flyer and kind == "hero_left":
        art.line([(w * .12, h * .83), (w * .39, h * .83), (w * .52, h * .74), (w * .57, h * .78)], accent, stroke * 5)
        art.line([(w * .64, h * .72), (w * .7, h * .76), (w * .91, h * .66)], accent, stroke * 5)
        art.line([(w * .54, h * .69), (w * .58, h * .73)], accent, stroke)
    elif flyer:
        for index, top in enumerate((.79, .71, .63, .55)):
            x = w * (.20 + index * .16)
            art.polygon([(x, h * .86), (x + w * .11, h * .86), (x + w * .11, h * top), (x, h * top + lean)], accent, .32 if index < 3 else .65)
        art.line([(w * .17, h * .87), (w * .84, h * .87)], accent, stroke)
    elif kind == "hero_right":
        art.polygon([(790, 370), (1125, 420), (1095, 654), (665, 604 + lean)], accent, .22)
        for index in range(5):
            y = 536 + index * 21
            art.line([(702, y), (976 - index * 20, y + 25 + lean)], accent, stroke)
        art.line([(650, 518), (650, 643), (1094, 686)], accent, stroke)
    elif kind == "hero_left":
        art.line([(76, 562), (320, 562 + lean), (492, 449), (538, 494)], accent, stroke * 5)
        art.line([(616, 441), (665, 486), (701, 461)], accent, stroke * 5)
        art.line([(528, 422), (554, 453)], accent, stroke)
        art.line([(579, 502), (601, 527)], accent, stroke)
        art.ellipse((54, 540, 98, 584), base)
        art.ellipse((63, 549, 89, 575), accent)
    else:
        for index, top in enumerate((548, 474, 396, 310)):
            x = 300 + index * 151
            art.polygon([(x, 650), (x + 98, 650), (x + 98, top), (x, top + lean)], accent, .32 if index < 3 else .65)
        art.line([(278, 652), (967, 652)], accent, stroke)
    return {"kind": COMPOSITIONS[kind]["mechanism"],
            "directional_offset_px": lean, "motion_source": deepcopy(motion),
            "data_claim": "Symbolic relationship only; no axes, measurements or quantitative claim"}


def _preview(image, profile):
    reduced = ImageOps.contain(image, (168, 94), Image.Resampling.LANCZOS)
    result = Image.new("RGB", (168, 94), _rgb(profile["palette"][profile["thumbnail"]["background_role"]]))
    result.paste(reduced, (0, 0))
    return result


def _replace_stage(value, stage, output):
    if isinstance(value, dict):
        return {key: _replace_stage(item, stage, output) for key, item in value.items()}
    if isinstance(value, list):
        return [_replace_stage(item, stage, output) for item in value]
    if isinstance(value, str) and value.startswith(str(stage)):
        return str(output) + value[len(str(stage)):]
    return value


def _publish(stage, out):
    out.mkdir(exist_ok=False)
    files, directories = [], []
    try:
        for source in sorted(stage.rglob("*"), key=lambda p: (p.name == "package-report.json", p.as_posix())):
            destination = out / source.relative_to(stage)
            if source.is_dir():
                destination.mkdir(exist_ok=False); directories.append(destination)
            else:
                os.link(source, destination); files.append(destination)
    except BaseException:
        for path in reversed(files):
            path.unlink(missing_ok=True)
        for path in reversed(directories):
            try: path.rmdir()
            except OSError: pass
        try: out.rmdir()
        except OSError: pass
        raise


def build_package(brief, look_profile, output_dir, *, motion_skill=None):
    """Render an exact three-concept package into a new directory, never overwrite.

    Inputs may be a brief dictionary or local JSON path and one validated profile
    path. Output paths are relative to the returned package root. The helper does
    not generate a voice, score, shot count or timing schedule for static work.
    """
    out = local(output_dir)
    if out.exists():
        raise ValueError("Output already exists; choose a new directory and preserve the previous package")
    companion, modules = shared_modules(motion_skill)
    profile_path = local(look_profile)
    profile = modules["profile"].load_profile(profile_path)
    data, hero_path, original_brief, brief_path, person_evidence = _input_brief(brief, profile, modules)
    palette = profile["palette"]
    background = _rgb(palette[profile["thumbnail"]["background_role"]])
    linear = np.asarray(background, dtype=float) / 255
    linear = np.where(linear <= .04045, linear / 12.92, ((linear + .055) / 1.055) ** 2.4)
    if float(linear @ np.array([.2126, .7152, .0722])) > .18:
        raise ValueError("Documentary thumbnails need a dark profile background role; record a deliberate profile override before packaging")
    original_hero, crop, color_handling = _hero_image(hero_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".documentary-package-", dir=out.parent))
    try:
        protected = _copy_profile(profile, stage / "direction")
        protected[str(hero_path)] = data["hero"]["sha256"]
        if brief_path is not None:
            protected[str(brief_path)] = hashlib.sha256(original_brief).hexdigest()
        if person_evidence is not None:
            for item in (person_evidence["brief"], person_evidence["asset_manifest"], *person_evidence["used_images"]):
                protected[item["path"]] = item["sha256"]
                if item.get("original"):
                    protected[item["original"]["path"]] = item["original"]["sha256"]
                if item.get("context"):
                    protected[item["context"]["resolved_evidence_path"]] = item["context"]["evidence_sha256"]
        copied_profile = modules["profile"].load_profile(stage / "direction/look_profile.json")
        (stage / "assets").mkdir()
        hero = stage / "assets" / ("hero" + hero_path.suffix.lower())
        hero.write_bytes(hero_path.read_bytes())
        save_png(original_hero, stage / "assets/hero-render.png")
        (stage / "sources").mkdir()
        (stage / "sources/brief.original.json").write_bytes(original_brief)
        portable = deepcopy(data); portable["hero"]["path"] = hero.relative_to(stage).as_posix()
        if person_evidence is not None:
            # Retain explicit references to sensitive rights/context evidence;
            # do not silently publish the rest of an unrelated asset library.
            portable["hero"]["style_brief"] = person_evidence["brief"]["path"]
            portable["hero"]["asset_manifest"] = person_evidence["asset_manifest"]["path"]
        save_json(stage / "brief.json", portable)
        checker, flyer_checker = _script("check_thumbnail"), _script("check_flyer")
        results = []
        hero_rights = data["hero"]["rights"] if isinstance(data["hero"]["rights"], dict) else {"statement": data["hero"]["rights"]}
        hero_rights = {**hero_rights, "source": data["hero"]["source"], "record_scope": "Supplied declarations; actual permission and depicted identity require review"}
        for concept in data["concepts"]:
            identity = concept["id"]; stem = "thumbnail-" + identity
            composition = Composition(MASTER_SIZE, copied_profile, modules, stage, stem)
            relationship = mechanism(composition, concept["composition"])
            if concept["composition"] == "hero_right":
                hero_box, text_box = (690, 160, 550, 410), (64, 66, 596, 578)
                line_text = "\n".join(concept["headline"].split())
            elif concept["composition"] == "hero_left":
                hero_box, text_box = (55, 166, 550, 410), (674, 66, 550, 578)
                line_text = "\n".join(concept["headline"].split())
            else:
                hero_box, text_box = (420, 418, 500, 235), (100, 35, 1080, 290)
                words = concept["headline"].split()
                split = max(1, len(words) - 1)
                line_text = " ".join(words[:split]) + "\n" + " ".join(words[split:])
            hero_transform = composition.add_hero(original_hero, hero_box, hero, crop)
            region = composition.add_type("headline", line_text, text_box, maximum=184, minimum=86,
                align="center" if concept["composition"] == "hero_center" else "left")
            finished, image_path, source_path, font_records, prefinish = composition.save(stem)
            preview_path = stage / (stem + "-168x94.png"); save_png(_preview(finished, copied_profile), preview_path)
            manifest = {"schema": "documentary-thumbnail/1", "headline": concept["headline"],
                "visible_text": [concept["headline"]], "profile": record(stage / "direction/look_profile.json", stage),
                "image": {**record(image_path, stage), "size": list(MASTER_SIZE)},
                "preview": {**record(preview_path, stage), "size": [168, 94], "method": "contain_lanczos", "content_box": [0, 0, 167, 94]},
                "heroes": [{"id": data["hero"].get("id", "film-hero"), "kind": data["hero"].get("kind", "object"),
                    **record(hero, stage), "rights": hero_rights}], "text_regions": [region],
                "concept": {**concept, **COMPOSITIONS[concept["composition"]]}, "hero_transform": hero_transform,
                "mechanism": relationship, "fonts": font_records, "source": record(source_path, stage),
                "prefinish": record(prefinish, stage), "brand_settings": {key: deepcopy(profile[key]) for key in ("palette", "textures", "motion", "sound", "thumbnail", "finishing")},
                "sound_scope": "Static identity metadata only; this image contains no audio", "manual_review": "not_performed"}
            manifest_path = stage / (stem + ".json"); save_json(manifest_path, manifest)
            checked = checker.check_thumbnail(manifest_path, image_path, preview_path)
            if checked["status"] != "valid":
                raise ValueError(identity + " fails thumbnail checks: " + "; ".join(checked["errors"]))
            check_path = stage / (stem + "-check.json")
            save_json(check_path, _replace_stage(checked, stage, out))
            results.append({**concept, "image": image_path.name, "preview": preview_path.name,
                "source": source_path.name, "manifest": manifest_path.name, "checks": check_path.name,
                "check_status": checked["status"], "mechanism": relationship,
                "image_sha256": sha(image_path), "preview_sha256": sha(preview_path),
                "manual_review_required": True})
        selected = next(row for row in results if row["id"] == data["recommended_concept"])
        for source, name in ((selected["image"], "thumbnail.png"), (selected["preview"], "thumbnail-168x94.png"), (selected["source"], "thumbnail.svg")):
            (stage / name).write_bytes((stage / source).read_bytes())
        flyer = Composition(FLYER_SIZE, copied_profile, modules, stage, "flyer")
        relationship = mechanism(flyer, selected["composition"], flyer=True)
        hero_transform = flyer.add_hero(original_hero, (160, 570, 790, 535), hero, crop)
        copy = data["flyer"]
        flyer.add_type("title", copy["title"], (72, 67, 936, 315), maximum=126, minimum=68)
        flyer.add_type("subtitle", copy["subtitle"], (78, 402, 840, 132), role="text", maximum=40, minimum=28)
        flyer.add_type("footer", copy["footer"], (78, 1214, 760, 66), role="text", maximum=30, minimum=24)
        logo = flyer.add_logo((890, 1168, 112, 112))
        flyer.line([(78, 1135), (1002, 1135)], flyer.accent, max(2, profile["component_skin"]["line_width"] * 1.5))
        flyer_image, flyer_path, flyer_source, fonts, prefinish = flyer.save("flyer")
        layers = {"background": {"visible": "Profile-derived dark material, grade, grain and vignette", "meaning": "The creator's coherent documentary world"},
                  "midground": {"visible": relationship["kind"].replace("_", " ") + " and contact shadow", "meaning": COMPOSITIONS[selected["composition"]]["meaning"]},
                  "foreground": {"visible": "The same authorized film hero, exact title and supporting copy, exact creator mark", "meaning": "The original film's proposition, recomposed for portrait reading"}}
        flyer_manifest = {"name": copy["title"], "style_mode": data.get("style_mode", "documentary"),
            "canvas": {"width": 1080, "height": 1350, "aspect_ratio": "4:5", "color_space": "sRGB"},
            "copy": {key: {"text": value, "svg_id": key} for key, value in copy.items()},
            "layers": layers, "fonts": fonts, "assets": flyer.asset_records,
            "alt_text": copy["title"] + ": the same original film hero is recomposed with the " + relationship["kind"].replace("_", " ") + " in the creator's material and colour world.",
            "profile": record(stage / "direction/look_profile.json", stage), "hero_transform": hero_transform,
            "logo": logo, "mechanism": relationship, "text_regions": flyer.type_records,
            "prefinish": record(prefinish, stage), "finishing": deepcopy(profile["finishing"]),
            "source_scope": "Editable pre-finish SVG; final PNG receives the exact shared finishing chain once", "manual_review": "not_performed"}
        flyer_manifest_path = stage / "flyer-layout.json"; save_json(flyer_manifest_path, flyer_manifest)
        flyer_checked = flyer_checker.check(flyer_manifest_path, flyer_path, flyer_source)
        if flyer_checked["status"] != "passed":
            raise ValueError("Flyer fails exact source checks: " + "; ".join(flyer_checked["errors"]))
        contrast = []
        for region in flyer.type_records:
            with Image.open(stage / region["mask"]["path"]) as mask:
                measurement = modules["metrics"].text_contrast(flyer_image,
                    region=[*region["position"], *region["spec"]["size"]], foreground_mask=mask, text_size="body")
            contrast.append({"id": region["id"], **measurement})
            if measurement["status"] != "measured" or measurement["ratio"] < 4.5:
                raise ValueError("Flyer " + region["id"] + " has unverified or insufficient actual glyph contrast; recompose the image")
        flyer_checked["checks"]["actual_native_glyph_contrast"] = contrast
        save_json(stage / "flyer-check.json", _replace_stage(flyer_checked, stage, out))
        sheet = Image.new("RGB", (1280, 720 * 3), _rgb(palette[profile["thumbnail"]["background_role"]]))
        small_sheet = Image.new("RGB", (168 * 3, 94), _rgb(palette[profile["thumbnail"]["background_role"]]))
        for index, result in enumerate(results):
            with Image.open(stage / result["image"]) as image: sheet.paste(image, (0, index * 720))
            with Image.open(stage / result["preview"]) as image: small_sheet.paste(image, (index * 168, 0))
        sheet.save(stage / "concepts-contact-sheet.jpg", quality=94, subsampling=0)
        save_png(small_sheet, stage / "concepts-168x94.png")
        notices = ["# Documentary packaging sources", "", "This package retains original source bytes and their notices. No material was acquired during rendering.", "", "## Hero", "", str(data["hero"]["source"]), "", str(data["hero"]["rights"]), "", "## Fonts", ""]
        for role, font in profile["fonts"].items():
            notices.append(f"- {role}: {font['family']} — {font['license']}; exact notice `direction/{font['license_path']}`; source: {font['source']}")
        if logo:
            item = profile["brand"]["logo"]
            notices.extend(["", "## Exact creator mark", "", f"{item['license']}; notice `direction/{item['license_path']}`. {item['source']}"])
        notices.extend(["", "## Original local work", "", "Procedural texture and relationship geometry are rendered by this repository's local code. The SVG retains live text, vector geometry, original embedded assets and exact fonts. It is the editable pre-finish composition; `brief.json` plus the copied profile reproduce the final PNG through the shared finisher.", "", "Source and rights records are declarations, not automatic legal or identity authentication.", ""])
        (stage / "SOURCE_NOTES.md").write_text("\n".join(notices), encoding="utf-8")
        report = {"schema": SCHEMA, "status": "rendered_review_required", "quality_pass": None,
            "profile_sha256": profile["_runtime"]["sha256"], "thumbnail_sha256": sha(stage / "thumbnail.png"), "flyer_sha256": sha(flyer_path),
            "brand": deepcopy(profile["brand"]), "concepts": results,
            "recommended_concept": selected["id"],
            "recommendation": data.get("recommendation_reason", "The authored brief selects this proposition: " + selected["proposition"] + ". " + COMPOSITIONS[selected["composition"]]["meaning"]),
            "outputs": {"thumbnail": "thumbnail.png", "thumbnail_preview": "thumbnail-168x94.png", "thumbnail_source": "thumbnail.svg",
                "flyer": "flyer.png", "flyer_source": "flyer.svg", "flyer_manifest": "flyer-layout.json", "flyer_checks": "flyer-check.json",
                "concepts_contact_sheet": "concepts-contact-sheet.jpg", "concepts_small": "concepts-168x94.png", "profile": "direction/look_profile.json",
                "brief": "brief.json", "source_notes": "SOURCE_NOTES.md", "packaging_report": "package-report.json"},
            "flyer_checks": {"status": flyer_checked["status"], "errors": flyer_checked["errors"], "warnings": flyer_checked["warnings"]},
            "brand_settings": {key: deepcopy(profile[key]) for key in ("palette", "fonts", "textures", "motion", "sound", "thumbnail", "finishing")},
            "static_scope": "Motion personality informs frozen directional geometry. Sound settings are retained as matching-film identity metadata; this still-only package generates no audio, timing schedule or shot formula.",
            "hero": {"original": record(hero, stage), "rights": hero_rights, "color_handling": color_handling,
                "embedded_text_inventory": data["hero"].get("visible_text", []), "inventory_basis": "explicit author declaration" if "visible_text" in data["hero"] else "assumed empty for the supplied original hero; verify visually", "person_evidence": person_evidence,
                "rights_archive": "Original external style/rights/context evidence remains at the explicitly recorded paths" if person_evidence else "Object hero source and rights declaration are bundled"},
            "craft": deepcopy(profile["craft"]), "companion": {"path": str(companion), "modules": {key: {"path": str(Path(module.__file__).resolve()), "sha256": sha(module.__file__)} for key, module in modules.items()}},
            "generator": {"path": str(Path(__file__).resolve()), "sha256": sha(__file__)}, "seed": SEED,
            "manual_review": {"status": "not_performed", "required": ["Read every saved 168×94 concept without zooming", "Compare all three propositions and one-hero hierarchy", "Inspect the native flyer, exact logo and all visible copy", "Verify actual source rights and any factual claims"]},
            "editable_source": "Live SVG text, vector relationship geometry, separate original hero, exact logo vector, original fonts/notices, material planes and complete JSON brief. Deterministic finish is regenerated after edits; a PNG is not an editable document.",
            "limits": ["Numerical passes do not certify beauty, visual readability, ownership or audience response", "SVG is the editable pre-finish composition; raster finishing is reproduced by the recorded shared code", "Digital sRGB delivery only; no print profile or bleed was requested"]}
        save_json(stage / "package-report.json", report)
        for path, expected in protected.items():
            if not Path(path).is_file() or sha(path) != expected:
                raise ValueError("A protected source changed during packaging; no package was published")
        _publish(stage, out)
        return report
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", required=True, help="Authored local documentary-packaging-brief/1 JSON")
    parser.add_argument("--look-profile", required=True, help="Validated direction/look_profile.json")
    parser.add_argument("--out", required=True, help="New package directory; existing work is preserved")
    parser.add_argument("--motion-skill", help="Existing local direct-mental-world-motion companion")
    args = parser.parse_args(argv)
    try:
        report = build_package(args.brief, args.look_profile, args.out, motion_skill=args.motion_skill)
    except (ValueError, OSError, TypeError, KeyError, ImportError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
