#!/usr/bin/env python3
"""Inventory every declared prepared asset and make honest Gate 1 review images.

Checkerboard-sheet concept adapted from Paul Dantas (2026), MIT,
99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
skills/documentary-collage-motion/scripts/tactile_studio.py (cmd_gate1_sheet)
and agents/collage-qa-reviewer.md. Notice retained at
third_party/documentary-collage-motion/LICENSE. Complete inventory expansion,
two native composites, pagination, source binding and warnings are original
integration code. No extraction metric grants visual approval.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from asset_manifest import confined_file, load_manifest, require_asset
from look_profile import load_profile
from compositor.collage_looks import _read_marker, grade_identity, profile_for_chapter
from compositor.profile_skin import profile_evidence

SCHEMA = "documentary-collage-evidence/1"
PLAN_SCHEMA = "documentary-gate1-plan/1"
INPUT_SCHEMA = "documentary-collage-gate1-inputs/1"
SHA = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            sha.update(block)
    return sha.hexdigest()


def local_file(value, root=None):
    if not isinstance(value, (str, Path)) or not str(value).strip() or "://" in str(value):
        raise ValueError("A source must be an explicit local file")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path(root or ".") / path
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Source must be a real nonsymlink file: {path}")
    return path.resolve()


def member_file(root, name):
    if not isinstance(name, str) or not name or "\\" in name:
        raise ValueError("Artifact members require portable relative paths")
    part = Path(name)
    if part.is_absolute() or any(piece in {"", ".", ".."} for piece in part.parts):
        raise ValueError("Artifact members must stay inside their package")
    root = Path(root).resolve()
    path = root / part
    if any(candidate.is_symlink() for candidate in (path, *path.parents) if candidate != root):
        raise ValueError("Artifact members cannot use symlinks")
    path = local_file(path)
    if not path.is_relative_to(root):
        raise ValueError("Artifact member escapes its package")
    return path


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"JSON repeats object key: {key}")
            result[key] = value
        return result
    value = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)
    json.dumps(value, allow_nan=False)
    return value


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False,
                               allow_nan=False) + "\n", encoding="utf-8")


def checked_hash(path, expected):
    if not isinstance(expected, str) or SHA.fullmatch(expected) is None:
        raise ValueError("Every pinned input needs its actual lowercase SHA-256")
    actual = digest(path)
    if actual != expected:
        raise ValueError(f"Input SHA-256 mismatch: {path}")
    return actual


class Sources:
    """A small before/after file snapshot; relative output sources are separate."""
    def __init__(self):
        self.rows = {}

    def add(self, role, path, expected=None):
        path = local_file(path)
        sha = checked_hash(path, expected) if expected is not None else digest(path)
        key = str(path)
        if key in self.rows and self.rows[key]["sha256"] != sha:
            raise ValueError(f"Source changed while collecting inputs: {path}")
        self.rows.setdefault(key, {"role": role, "path": key, "sha256": sha})
        return path

    def verify(self):
        for row in self.rows.values():
            checked_hash(local_file(row["path"]), row["sha256"])

    def values(self):
        return list(self.rows.values())


class OutputStage:
    """Publish only a complete package, preserving previous results."""
    def __init__(self, output):
        self.output = Path(output).expanduser().absolute()
        self._check()
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.path = Path(tempfile.mkdtemp(prefix=".collage-review-", dir=self.output.parent))

    def _check(self):
        if self.output.is_symlink() or self.output.exists() and (
                not self.output.is_dir() or any(self.output.iterdir())):
            raise ValueError("Use a new or empty output directory; existing review evidence is preserved")

    def publish(self):
        self._check()
        if self.output.exists():
            self.output.rmdir()
        os.replace(self.path, self.output)

    def close(self):
        if self.path.exists():
            shutil.rmtree(self.path)


def record_image(stage, filename, image, ident, role, scope, frames, **extra):
    path = Path(stage) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", compress_level=3)
    return {"id": ident, "file": filename, "sha256": digest(path),
            "width": image.width, "height": image.height, "role": role,
            "scope": scope, "frames": list(frames), "cells": [], **extra}


def _positive(value, label):
    if type(value) is not int or value <= 0:
        raise ValueError(f"{label} must be a positive integer")
    return value


def _wrap(text, font, width):
    """Wrap every character; labels are never silently shortened."""
    lines, line = [], ""
    for character in str(text):
        if character == "\n":
            lines.append(line); line = ""; continue
        if line and font.getlength(line + character) > width:
            lines.append(line); line = character
        else:
            line += character
    lines.append(line)
    return lines


def make_sheets(stage, native_rows, profile, *, columns=4, rows_per_page=4,
                tile_width=320, tile_height=220, prefix="sheet"):
    """Paginate all native images; every thumbnail points at its native file."""
    for label, value in (("columns", columns), ("rows_per_page", rows_per_page),
                         ("tile_width", tile_width), ("tile_height", tile_height)):
        _positive(value, label)
    if tile_width < 96 or tile_height < 64:
        raise ValueError("Sheet tiles need at least 96 by 64 pixels")
    font = ImageFont.truetype(profile["_runtime"]["fonts"]["text"], 15)
    paper = ImageColor.getrgb(profile["palette"]["paper"])
    ink = ImageColor.getrgb(profile["palette"]["paper_ink"])
    gap, line_height, capacity = 12, 21, columns * rows_per_page
    result, display_geometry = [], []
    for page, offset in enumerate(range(0, len(native_rows), capacity), 1):
        chunk = native_rows[offset:offset + capacity]
        label_rows = [_wrap(row.get("label", row["id"]), font, tile_width) for row in chunk]
        line_count = max(map(len, label_rows))
        cell_height = tile_height + line_count * line_height + gap * 2
        page_columns = min(columns, len(chunk))
        page_rows = math.ceil(len(chunk) / page_columns)
        size = (page_columns * (tile_width + gap) + gap,
                page_rows * cell_height + gap)
        if size[0] * size[1] > 64_000_000:
            raise ValueError("Sheet exceeds 64 million pixels; reduce its page grid, not its asset inventory")
        canvas = Image.new("RGB", size, paper); draw = ImageDraw.Draw(canvas)
        cells = []
        for number, (row, lines) in enumerate(zip(chunk, label_rows)):
            x = gap + number % page_columns * (tile_width + gap)
            y = gap + number // page_columns * cell_height
            with Image.open(Path(stage) / row["file"]) as opened:
                image = opened.convert("RGB")
            image.thumbnail((tile_width, tile_height), Image.Resampling.LANCZOS)
            left, top = x + (tile_width - image.width) // 2, y + (tile_height - image.height) // 2
            canvas.paste(image, (left, top))
            box = [left, top, left + image.width, top + image.height]
            frame = row["frames"][0] if len(row["frames"]) == 1 else None
            cells.append({"image_id": row["id"], "sha256": row["sha256"],
                          "frame": frame, "box": box, "label": row.get("label", row["id"])})
            display_geometry.append({"image_id": row["id"], "sheet": page,
                                     "display_size": list(image.size),
                                     "source_size": [row["width"], row["height"]]})
            for line, value in enumerate(lines):
                draw.text((x, y + tile_height + gap + line * line_height), value, fill=ink, font=font)
        row = record_image(stage, f"sheets/{prefix}_{page:04d}.png", canvas,
                           f"{prefix}-{page:04d}", "contact_sheet", "reduced_sheet",
                           sorted({f for native in chunk for f in native["frames"]}))
        row["cells"] = cells
        result.append(row)
    return result, display_geometry


def _profile(spec, root, sources):
    if not isinstance(spec, dict) or set(spec) != {"path", "sha256"}:
        raise ValueError("look_profile requires exact path and sha256 fields")
    path = sources.add("look_profile", local_file(spec["path"], root), spec["sha256"])
    profile = load_profile(path)
    evidence = profile_evidence(profile)
    if evidence["profile_sha256"] != spec["sha256"]:
        raise ValueError("Loaded profile disagrees with its pinned identity")
    for filename, sha in evidence["assets"].items():
        sources.add("profile_asset", filename, sha)
    return profile, evidence


def _package_profile(data, profile, sources):
    if data.get("schema") == "documentary-collage-cutout/1":
        recorded = data.get("profile", {})
        sha, path, chapter = recorded.get("profile_sha256"), recorded.get("profile_path"), data.get("chapter_id")
        assets = recorded.get("assets")
        if not isinstance(assets, dict) or not assets:
            raise ValueError("Cutout receipt has no actual profile asset hashes")
        for filename, expected in assets.items():
            sources.add("profile_asset", filename, expected)
    else:
        recorded = data.get("look_profile", {})
        sha, path, chapter = recorded.get("sha256"), recorded.get("path"), recorded.get("chapter")
    if sha != profile["_runtime"]["sha256"]:
        raise ValueError("Prepared package belongs to a different look profile")
    sources.add("look_profile", path, sha)
    active = profile_for_chapter(profile, chapter)
    if data.get("schema") == "documentary-tactile-props/1" and active.get("look_preset"):
        if recorded.get("grade_identity") != grade_identity(active):
            raise ValueError("Tactile package chapter/grade identity disagrees with the active profile")
    return chapter


def _output_info(path, expected, sources):
    if not isinstance(expected, dict):
        raise ValueError("Producer output inventory must contain objects")
    sources.add("prepared_asset", path, expected.get("sha256"))
    length = expected.get("size_bytes", expected.get("bytes"))
    if length is not None and (type(length) is not int or length != path.stat().st_size):
        raise ValueError("Prepared output byte count does not match its receipt")


def expand_plan(plan_path, sources):
    """Resolve all packages/states; caller receives no output-selection switch."""
    plan_path = sources.add("asset_plan", plan_path)
    plan = read_json(plan_path)
    if not isinstance(plan, dict) or set(plan) != {"schema", "look_profile", "assets"} or plan["schema"] != PLAN_SCHEMA:
        raise ValueError(f"Require {PLAN_SCHEMA} with look_profile and all planned assets")
    profile, profile_record = _profile(plan["look_profile"], plan_path.parent, sources)
    entries = plan["assets"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("Gate 1 needs a nonempty planned asset inventory")
    assets, exclusions, identities = [], [], set()
    for entry in entries:
        common = {"id", "kind", "status", "label"}
        if not isinstance(entry, dict) or set(entry) - (common | {"receipt", "source", "profile_sha256", "chapter_id"}):
            raise ValueError("Unknown Gate 1 asset field")
        ident = entry.get("id")
        if not isinstance(ident, str) or ID.fullmatch(ident) is None or ident in identities:
            raise ValueError("Planned assets need distinct portable IDs")
        identities.add(ident)
        if entry.get("kind") not in {"cutout", "prop"} or entry.get("status") != "completed":
            raise ValueError(f"{ident}: every planned cutout/prop must be completed before Gate 1")
        if ("receipt" in entry) == ("source" in entry):
            raise ValueError("Use exactly one producer receipt or rights-manifest source per planned asset")
        if "receipt" in entry:
            spec = entry["receipt"]
            if not isinstance(spec, dict) or set(spec) != {"path", "sha256"}:
                raise ValueError("Producer receipt requires path and sha256")
            path = sources.add("producer_receipt", local_file(spec["path"], plan_path.parent), spec["sha256"])
            data = read_json(path)
            wanted = "documentary-collage-cutout/1" if entry["kind"] == "cutout" else "documentary-tactile-props/1"
            if not isinstance(data, dict) or data.get("schema") != wanted:
                raise ValueError("Prepared receipt schema disagrees with the planned asset kind")
            chapter = _package_profile(data, profile, sources)
            candidates = []
            if entry["kind"] == "cutout":
                outputs = data.get("outputs")
                if not isinstance(outputs, dict) or not outputs:
                    raise ValueError("Cutout receipt needs its complete output inventory")
                for name, row in outputs.items():
                    item = member_file(path.parent, name); _output_info(item, row, sources)
                    auxiliary = (name == "checkerboard.png" or name in {"mask.png", "alpha_mask.png"}
                                 or name.startswith("frames_in/"))
                    if item.suffix.lower() == ".png" and not auxiliary:
                        candidates.append((name, item, row))
                    else:
                        exclusions.append({"package_id": ident, "path": str(item), "sha256": digest(item),
                            "reason": "Verified raw input, mask or existing diagnostic" if auxiliary else "Verified non-raster delivery or metadata"})
            else:
                jobs = data.get("jobs")
                if not isinstance(jobs, list) or not jobs:
                    raise ValueError("Tactile receipt needs every completed job")
                job_ids = set()
                for job in jobs:
                    if not isinstance(job, dict) or not isinstance(job.get("id"), str) or job["id"] in job_ids:
                        raise ValueError("Tactile jobs require distinct IDs")
                    job_ids.add(job["id"])
                    if not isinstance(job.get("outputs"), list) or not job["outputs"]:
                        raise ValueError("Every tactile job needs completed output rasters")
                    for row in job["outputs"]:
                        if not isinstance(row, dict):
                            raise ValueError("Tactile output is not an object")
                        name = row.get("path"); item = member_file(path.parent, name)
                        _output_info(item, row, sources)
                        if item.suffix.lower() != ".png":
                            raise ValueError("A tactile output must be its prepared PNG")
                        candidates.append((name, item, row))
            if not candidates:
                raise ValueError("Prepared package has no reviewable picture output")
            # A receipt must not silently hide an already-produced state.
            # Tactile originals/rights files under sources/ are provenance,
            # not newly prepared outputs; the cutout producer inventories its
            # retained raw frames explicitly as auxiliary outputs.
            raster_files = {p.relative_to(path.parent).as_posix() for p in path.parent.rglob("*")
                            if p.is_file() and p.suffix.lower() == ".png"
                            and not (entry["kind"] == "prop" and p.relative_to(path.parent).parts[0] == "sources")}
            named_rasters = ({name for name in data["outputs"] if name.lower().endswith(".png")}
                             if entry["kind"] == "cutout" else {name for name, _, _ in candidates})
            if raster_files != named_rasters:
                raise ValueError("Producer receipt does not enumerate every actual prepared raster/state")
            names = set()
            for name, item, row in candidates:
                if name in names:
                    raise ValueError("A prepared output appears more than once in its package")
                names.add(name)
                assets.append({"id": ident + "/" + name, "path": str(item), "sha256": digest(item),
                    "package_id": ident, "kind": entry["kind"], "chapter_id": chapter,
                    "label": str(entry.get("label", ident)) + "/" + name,
                    "producer_receipt_sha256": spec["sha256"], "expected": deepcopy(row)})
        else:
            spec = entry["source"]
            if not isinstance(spec, dict) or set(spec) != {"manifest", "asset_id"}:
                raise ValueError("Standalone assets need a rights manifest and exact asset_id")
            if entry.get("profile_sha256") != profile["_runtime"]["sha256"]:
                raise ValueError("Standalone prepared asset needs the actual authored profile association")
            manifest_path = sources.add("rights_manifest", local_file(spec["manifest"], plan_path.parent))
            loaded = load_manifest(manifest_path)
            record, item = require_asset(loaded, spec["asset_id"])
            if record["kind"] not in {"cutout", "photo", "texture"}:
                raise ValueError("Standalone Gate 1 assets must be prepared picture assets")
            sources.add("prepared_asset", item, record["sha256"])
            for declared in loaded["data"]["assets"]:
                sources.add("declared_asset", confined_file(loaded["root"], declared["path"]), declared["sha256"])
                rights = declared["rights"]
                if "evidence_path" in rights:
                    sources.add("rights_evidence", confined_file(loaded["root"], rights["evidence_path"]), rights["evidence_sha256"])
            chapter = entry.get("chapter_id")
            profile_for_chapter(profile, chapter)
            assets.append({"id": ident, "path": str(item), "sha256": record["sha256"],
                "package_id": ident, "kind": entry["kind"], "chapter_id": chapter,
                "label": str(entry.get("label", ident)), "expected": {},
                "profile_association": "Authored declaration bound to actual profile bytes; visual brand fit is unreviewed"})
    if len({row["id"] for row in assets}) != len(assets):
        raise ValueError("Expanded Gate 1 asset IDs are not unique")
    return plan, profile, profile_record, assets, exclusions


def checker_colours(profile):
    """Brand-tinted diagnostic light/dark values, not a second art direction."""
    weights = np.array([.2126, .7152, .0722])
    def tone(role, level):
        rgb = np.asarray(ImageColor.getrgb(profile["palette"][role]), dtype=np.float64) / 255
        light = float(rgb @ weights)
        rgb = rgb * (level / light) if light > level else rgb + (1 - rgb) * ((level - light) / max(1e-12, 1 - light))
        return tuple(np.rint(np.clip(rgb, 0, 1) * 255).astype(np.uint8).tolist())
    return {"light": [tone("paper", .90), tone("paper", .74)],
            "dark": [tone("paper_ink", .10), tone("paper_ink", .24)]}


def checker_image(size, colours, square=16):
    width, height = size
    xx = np.arange(width)[None, :] // square
    yy = np.arange(height)[:, None] // square
    pixels = np.asarray(colours, dtype=np.uint8)[(xx + yy) % 2]
    return Image.fromarray(pixels, "RGB")


def alpha_measurements(image):
    alpha = np.asarray(image.getchannel("A"))
    supported = alpha > 0
    coordinates = np.argwhere(supported)
    bbox = None
    rectangular = False
    if len(coordinates):
        top, left = coordinates.min(axis=0); bottom, right = coordinates.max(axis=0) + 1
        bbox = [int(left), int(top), int(right), int(bottom)]
        rectangular = bool(np.all(supported[top:bottom, left:right]))
    return {"transparent_pixels": int(np.count_nonzero(alpha == 0)),
            "opaque_pixels": int(np.count_nonzero(alpha == 255)),
            "partial_pixels": int(np.count_nonzero((alpha > 0) & (alpha < 255))),
            "support_bbox": bbox, "rectangular_support": rectangular,
            "alpha_sha256": hashlib.sha256(alpha.tobytes()).hexdigest()}


def build_gate1(plan_path, output_dir, *, columns=4, rows_per_page=4, tile_width=320, tile_height=220):
    sources = Sources()
    sources.add("generator_code", __file__)
    scripts = Path(__file__).resolve().parent
    for name in ("asset_manifest.py", "look_profile.py", "make_brand_grade.py",
                 "compositor/collage_looks.py", "compositor/profile_skin.py", "compositor/finishing.py"):
        sources.add("generator_dependency", scripts / name)
    sources.add("profile_schema", scripts.parent / "schemas/documentary-look-profile.schema.json")
    plan, profile, profile_record, assets, excluded = expand_plan(local_file(plan_path), sources)
    stage = OutputStage(output_dir)
    images, coverage, warnings, input_rows = [], [], [], []
    colours = checker_colours(profile)
    try:
        for number, item in enumerate(assets, 1):
            path = local_file(item["path"]); checked_hash(path, item["sha256"])
            with Image.open(path) as opened:
                if getattr(opened, "n_frames", 1) != 1:
                    raise ValueError("Animated source files need explicit per-state PNGs; no frames may be omitted")
                if opened.getexif().get(274, 1) != 1:
                    raise ValueError("Prepare EXIF orientation before Gate 1; do not reinterpret prepared coordinates")
                original_mode = opened.mode
                source = opened.convert("RGBA")
                marker = _read_marker(source)
                source.load()
            if source.width * source.height > 64_000_000:
                raise ValueError("Native asset exceeds 64 million pixels; prepare an actual delivery-sized source")
            expected = item["expected"]
            size = expected.get("dimensions", expected.get("size"))
            if size is not None and list(source.size) != size:
                raise ValueError("Prepared raster dimensions disagree with its receipt")
            if expected.get("mode", original_mode) != original_mode:
                raise ValueError("Prepared raster mode disagrees with its receipt")
            if "pregrade" in expected and marker != expected["pregrade"]:
                raise ValueError("Prepared raster pregrade receipt disagrees with its output inventory")
            stats = alpha_measurements(source)
            note = None
            if stats["transparent_pixels"] == 0:
                note = ("fully_opaque_rectangle", "This raster has no transparent pixels. Inspect whether an opaque document/background is intended or an unwanted box remains.")
            elif stats["support_bbox"] is None:
                note = ("empty_alpha", "The asset is fully transparent; inspect whether this declared prepared layer is intentional or missing.")
            elif stats["rectangular_support"]:
                note = ("rectangular_alpha_support", "The visible support is rectangular. Inspect for fitted source padding or an unintended opaque box; legitimate documents can also be rectangular.")
            if note:
                warnings.append({"severity": "warning", "asset_id": item["id"], "code": note[0], "message": note[1]})
            links = {"id": item["id"]}
            for variant in ("light", "dark"):
                background = checker_image(source.size, colours[variant]).convert("RGBA")
                background.alpha_composite(source)
                ident = f"asset-{number:06d}-{variant}"
                row = record_image(stage.path, f"native/{ident}.png", background.convert("RGB"),
                    ident, "asset_checker", "native", [], asset_id=item["id"], variant=variant,
                    label=f"{item['label']} · {variant} · {source.width}×{source.height}")
                images.append(row); links[variant + "_image_id"] = ident
            coverage.append(links)
            input_rows.append({k: deepcopy(v) for k, v in item.items() if k != "expected"})
            input_rows[-1].update(width=source.width, height=source.height, mode=original_mode,
                                 alpha=stats, pregrade_receipt_verified=marker is not None,
                                 pregrade_receipt=marker)
        sheets, display = make_sheets(stage.path, images, profile, columns=columns,
            rows_per_page=rows_per_page, tile_width=tile_width, tile_height=tile_height)
        inventory = {"schema": INPUT_SCHEMA, "assets": input_rows,
                     "plan_sha256": digest(local_file(plan_path)),
                     "declared_package_ids": [row["id"] for row in plan["assets"]],
                     "verified_auxiliary_exclusions": excluded}
        write_json(stage.path / "asset_inventory.json", inventory)
        sources.verify()
        result = {"schema": SCHEMA, "gate": "gate1", "status": "generated_review_required",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "scope": "Every prepared raster/state expanded from the complete supplied plan, each at native dimensions on both light and dark checkerboards. Reduced sheets are navigation; no image has been visually approved.",
            "sources": sources.values() + [{"role": "asset_inventory", "path": "asset_inventory.json",
                                            "sha256": digest(stage.path / "asset_inventory.json")}],
            "coverage": {"assets": coverage}, "images": images + sheets,
            "metadata": {"profile": profile_record, "warnings": warnings,
                "asset_count": len(input_rows), "native_image_count": len(images), "sheet_count": len(sheets),
                "checker_colours": colours, "checker_scope": "Diagnostic luminance targets tinted from profile paper/ink; original source pixels and alpha are unchanged",
                "native_compositing": "Straight source alpha composited once at 1:1 on each checker; no crop, scale, erosion or colour grade",
                "sheet_display_geometry": display, "verified_auxiliary_exclusions": excluded,
                "source_integrity": "All pinned inputs rehashed after preparation",
                "inspection": "unperformed", "limits": ["Completeness covers the supplied hashed plan, not undisclosed project assets.", "Opaque-box measurements are warnings, not defect or quality decisions.", "Image generation glyphs, hair/finger loss, halos, 3D alignment and rotation corners require actual image inspection."]}}
        write_json(stage.path / "evidence.json", result)
        sources.verify(); stage.publish()
        return result
    finally:
        stage.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", help="Complete documentary-gate1-plan/1 JSON")
    parser.add_argument("--out", required=True)
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--rows-per-page", type=int, default=4)
    parser.add_argument("--tile-width", type=int, default=320)
    parser.add_argument("--tile-height", type=int, default=220)
    args = parser.parse_args(argv)
    try:
        report = build_gate1(args.plan, args.out, columns=args.columns, rows_per_page=args.rows_per_page,
                             tile_width=args.tile_width, tile_height=args.tile_height)
        print(json.dumps({"status": report["status"], "assets": len(report["coverage"]["assets"]),
                          "images": len(report["images"]), "evidence": str(Path(args.out).absolute() / "evidence.json")}, indent=2))
        return 0
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
