#!/usr/bin/env python3
"""Check a flyer manifest, PNG container and editable SVG without rendering it.

Standard library only. This verifies declarations and file structure, not visual
legibility, factual truth, font licensing rights or artistic quality.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib

MAX_BYTES = 64 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def normalized(value: str) -> str:
    return " ".join(value.split())


def read_bytes(path: Path) -> bytes:
    if not path.is_file():
        raise ValueError(f"Missing file: {path}")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"File exceeds the 64 MiB inspection limit: {path}")
    return path.read_bytes()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def local_path(value: str, base: Path) -> Path:
    path = Path(value)
    return (path if path.is_absolute() else base / path).resolve()


def png_info(data: bytes) -> dict:
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("Image is not a PNG")
    pos, chunks, info, idat_size = 8, [], None, 0
    while pos + 12 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        kind = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if end > len(data):
            raise ValueError("Truncated PNG chunk")
        payload = data[pos + 8:pos + 8 + length]
        crc = struct.unpack_from(">I", data, pos + 8 + length)[0]
        if zlib.crc32(kind + payload) & 0xFFFFFFFF != crc:
            raise ValueError(f"PNG CRC mismatch in {kind.decode('ascii', errors='replace')}")
        if not chunks and kind != b"IHDR":
            raise ValueError("PNG does not start with IHDR")
        if kind == b"IHDR":
            if info is not None or length != 13:
                raise ValueError("Invalid or duplicate PNG IHDR")
            w, h, bit, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            if not w or not h or compression != 0 or filtering != 0 or interlace not in (0, 1):
                raise ValueError("Invalid PNG header")
            valid_bits = {0: {1, 2, 4, 8, 16}, 2: {8, 16}, 3: {1, 2, 4, 8}, 4: {8, 16}, 6: {8, 16}}
            if bit not in valid_bits.get(color, set()):
                raise ValueError("Invalid PNG bit depth or color type")
            info = {"width": w, "height": h, "bit_depth": bit, "color_type": color,
                    "interlaced": bool(interlace)}
        if kind == b"IDAT":
            idat_size += length
        chunks.append(kind.decode("ascii", errors="replace"))
        pos = end
        if kind == b"IEND":
            if length or pos != len(data):
                raise ValueError("Invalid PNG end or trailing bytes")
            break
    if not info or not idat_size or not chunks or chunks[-1] != "IEND":
        raise ValueError("PNG lacks an image-data stream or valid end")
    info.update({"chunk_crc_checks": "passed", "chunk_counts": dict(Counter(chunks)),
                 "embedded_srgb_chunk": "sRGB" in chunks, "embedded_icc_profile": "iCCP" in chunks,
                 "pixel_decoding": "not performed; inspect the rendered image separately"})
    return info


def sfnt_families(data: bytes) -> set[str]:
    """Read TrueType/OpenType name-table family names; do not infer from filenames."""
    if len(data) < 12 or data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
        return set()
    count = struct.unpack_from(">H", data, 4)[0]
    for i in range(count):
        p = 12 + 16 * i
        if p + 16 > len(data):
            return set()
        tag, _, offset, length = struct.unpack_from(">4sIII", data, p)
        if tag != b"name":
            continue
        table = data[offset:offset + length]
        if len(table) < 6:
            return set()
        _, n, storage = struct.unpack_from(">HHH", table)
        names = set()
        for j in range(n):
            q = 6 + 12 * j
            if q + 12 > len(table):
                return names
            platform, _, _, name_id, size, start = struct.unpack_from(">HHHHHH", table, q)
            if name_id not in (1, 16):
                continue
            raw = table[storage + start:storage + start + size]
            try:
                name = raw.decode("utf-16-be" if platform in (0, 3) else "mac_roman").strip()
            except UnicodeError:
                continue
            if name:
                names.add(name)
        return names
    return set()


def data_uri(value: str) -> bytes:
    head, sep, body = value.partition(",")
    if not sep or not head.startswith("data:"):
        raise ValueError("Invalid embedded data URI")
    data = base64.b64decode(body, validate=True) if ";base64" in head.lower() else urllib.parse.unquote_to_bytes(body)
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Embedded asset is empty or exceeds 64 MiB")
    return data


def text_content(element: ET.Element) -> str:
    parts = [element.text or ""]
    for index, child in enumerate(element):
        # Explicit nonzero vertical movement represents a line break in typical
        # editable flyer text. Ordinary nested spans remain contiguous.
        dy = child.attrib.get("dy", "0").strip()
        line_break = index > 0 and (dy not in ("", "0", "0px") or "y" in child.attrib)
        if line_break:
            parts.append(" ")
        parts.extend([text_content(child), child.tail or ""])
    return "".join(parts)


def matches_blocks(expected: str, blocks: list[str]) -> bool:
    if expected in blocks:
        return True
    # A declared phrase may wrap across consecutive SVG text elements. Compare
    # complete blocks, never a permissive substring such as "Sale" in "No Sale".
    for start in range(len(blocks)):
        joined = ""
        for block in blocks[start:]:
            joined = (joined + " " + block).strip()
            if joined == expected:
                return True
            if len(joined) >= len(expected):
                break
    return False


def check(manifest_path: Path, image_path: Path, source_path: Path) -> dict:
    errors, warnings, checks = [], [], {}
    manifest = json.loads(read_bytes(manifest_path).decode("utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object")
    base = manifest_path.parent
    canvas = manifest.get("canvas", {})
    if not isinstance(canvas, dict):
        raise ValueError("canvas must be an object")
    width, height = canvas.get("width"), canvas.get("height")
    if any(type(v) is not int or v <= 0 for v in (width, height)):
        errors.append("canvas.width and canvas.height must be positive integers")
    if not isinstance(manifest.get("name"), str) or not manifest["name"].strip():
        errors.append("name must be a nonempty string")
    if not isinstance(canvas.get("color_space"), str) or not canvas["color_space"].strip():
        errors.append("canvas.color_space must state the intended color space")
    png = png_info(read_bytes(image_path))
    checks["png"] = png
    if (width, height) != (png["width"], png["height"]):
        errors.append("PNG dimensions do not match the manifest")
    ratio = canvas.get("aspect_ratio")
    if ratio is not None:
        try:
            a, b = [int(v) for v in str(ratio).split(":")]
            if a <= 0 or b <= 0 or png["width"] * b != png["height"] * a:
                errors.append("PNG aspect ratio does not match canvas.aspect_ratio")
        except (ValueError, TypeError):
            errors.append("canvas.aspect_ratio must use positive integers such as 4:5")
    checks["color_space"] = {"declared": canvas.get("color_space"),
                             "profile_conversion_or_press_readiness": "not verified"}
    if not png["embedded_srgb_chunk"] and not png["embedded_icc_profile"]:
        warnings.append("The intended color space is declared, but no sRGB/ICC PNG chunk was found")

    svg = read_bytes(source_path).decode("utf-8")
    if re.search(r"<!DOCTYPE|<!ENTITY", svg, re.I):
        raise ValueError("SVG DTD/entity declarations are outside this checker's supported input")
    root = ET.fromstring(svg)
    if root.tag.split("}")[-1] != "svg":
        raise ValueError("Source is not an SVG document")
    view = root.attrib.get("viewBox", "").replace(",", " ").split()
    try:
        view_values = [float(v) for v in view]
        if len(view_values) != 4 or not all(math.isfinite(v) for v in view_values):
            raise ValueError()
        if view_values[2:] != [width, height]:
            errors.append("SVG viewBox dimensions do not match the manifest canvas")
    except (TypeError, ValueError):
        errors.append("SVG must declare a finite four-number viewBox")
    for key, expected_dimension in (("width", width), ("height", height)):
        value = root.attrib.get(key, "")
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:px)?", value):
            if float(value.removesuffix("px")) != expected_dimension:
                errors.append(f"SVG {key} in pixels does not match the manifest canvas")

    text_nodes = [e for e in root.iter() if e.tag.split("}")[-1] == "text"]
    blocks = [normalized(text_content(e)) for e in text_nodes]
    blocks = [v for v in blocks if v]
    copy = manifest.get("copy")
    copy_checks = []
    if not isinstance(copy, dict) or not copy:
        errors.append("copy must be a nonempty mapping of roles to exact strings or text records")
    else:
        for role, item in copy.items():
            value = item.get("text") if isinstance(item, dict) else item
            if not isinstance(value, str) or not normalized(value):
                errors.append(f"copy.{role} must contain nonempty exact text")
                continue
            expected = normalized(value)
            svg_id = item.get("svg_id") if isinstance(item, dict) else None
            found = [normalized(text_content(e)) for e in text_nodes if e.attrib.get("id") == svg_id] if svg_id else blocks
            passed = matches_blocks(expected, found)
            copy_checks.append({"role": role, "expected": value, "matched": passed, "svg_id": svg_id})
            if not passed:
                errors.append(f"Exact normalized copy is missing from SVG text: {role}")
    checks["copy"] = {"comparison": "whitespace normalized; case and punctuation preserved", "items": copy_checks,
                      "svg_text_blocks": blocks, "raster_OCR": "not performed"}

    layer_checks = {}
    layers = manifest.get("layers", {})
    for layer in ("background", "midground", "foreground"):
        item = layers.get(layer) if isinstance(layers, dict) else None
        valid = isinstance(item, str) and bool(item.strip())
        if isinstance(item, dict):
            valid = bool(item.get("visible") or item.get("visible_elements")) and bool(item.get("meaning"))
        layer_checks[layer] = bool(valid)
        if not valid:
            errors.append(f"Missing descriptive layers.{layer} record")
    checks["layers"] = {"declared": layer_checks, "actual_visual_presence": "requires visual inspection"}

    css = "\n".join("".join(e.itertext()) for e in root.iter() if e.tag.split("}")[-1] == "style")
    family_declarations = re.findall(r"font-family\s*:\s*([^;}]+)", css, re.I)
    for element in root.iter():
        if element.attrib.get("font-family"):
            family_declarations.append(element.attrib["font-family"])
        family_declarations.extend(re.findall(r"font-family\s*:\s*([^;}]+)", element.attrib.get("style", ""), re.I))
    declared_svg_families = {part.strip().strip("'\"") for declaration in family_declarations for part in declaration.split(",")}
    faces = []
    for block in re.findall(r"@font-face\s*\{([^}]+)\}", css, re.I):
        family = re.search(r"font-family\s*:\s*([^;]+)", block, re.I)
        url = re.search(r"url\(\s*(['\"]?)(.*?)\1\s*\)", block, re.I | re.S)
        if family and url:
            fam = family.group(1).strip().strip("'\"")
            uri = url.group(2).strip()
            try:
                embedded = uri.startswith("data:")
                if not embedded and re.match(r"[a-z][a-z0-9+.-]*:", uri, re.I):
                    raise ValueError("Remote font URLs are not inspected; package the font locally")
                payload = data_uri(uri) if embedded else read_bytes(local_path(urllib.parse.unquote(uri), source_path.parent))
                names = sfnt_families(payload)
                if names and fam not in names:
                    errors.append(f"CSS font family {fam!r} does not match its embedded font's name table")
                faces.append({"family": fam, "embedded": embedded, "sha256": sha(payload), "name_table_families": sorted(names)})
            except (ValueError, OSError) as exc:
                errors.append(f"Font face {fam}: {exc}")
    font_decl = manifest.get("fonts")
    global_embedded = font_decl.get("embedded", False) if isinstance(font_decl, dict) else False
    records = []
    if isinstance(font_decl, list):
        records = font_decl
    elif isinstance(font_decl, dict):
        records = [{"role": role, "file": value} if isinstance(value, str) else dict(value, role=role)
                   for role, value in font_decl.items() if isinstance(value, (str, dict))]
    if not records:
        errors.append("fonts must declare at least one real font file or structured font record")
    checked_fonts = []
    for record in records:
        if not isinstance(record, dict):
            errors.append("Each fonts item must be an object")
            continue
        role, file_name = record.get("role", "unspecified"), record.get("file")
        family, path, font_sha = record.get("family"), None, None
        if family is not None and (not isinstance(family, str) or not family.strip()):
            errors.append(f"Font {role}: family must be a nonempty string")
            family = None
        if file_name:
            path = local_path(str(file_name), base)
            if not path.is_file() and len(Path(str(file_name)).parts) == 1:
                path = local_path(str(Path("Fonts") / str(file_name)), base)
            try:
                payload = read_bytes(path)
                font_sha = sha(payload)
                actual_families = sfnt_families(payload)
                if family and actual_families and family not in actual_families:
                    errors.append(f"Font {role}: family does not match file metadata")
                if not family and actual_families:
                    matches = [f["family"] for f in faces if f["sha256"] == font_sha]
                    family = matches[0] if matches else sorted(actual_families)[0]
            except (OSError, ValueError) as exc:
                errors.append(f"Font {role}: {exc}")
        if not family:
            errors.append(f"Font {role}: supply a family or an inspectable TrueType/OpenType file")
        matched = [f for f in faces if f["family"] == family and (font_sha is None or f["sha256"] == font_sha)]
        require_embedded = record.get("embedded", global_embedded)
        if require_embedded and not any(f["embedded"] for f in matched):
            errors.append(f"Font {role}: declared embedding is not matched by SVG bytes and family")
        if family and family not in declared_svg_families:
            errors.append(f"Font {role}: no matching SVG family declaration found")
        license_path, license_status = None, "not found"
        if record.get("license"):
            license_path = local_path(str(record["license"]), base)
            license_status = "explicit declaration"
        elif path and family:
            for candidate in (path.with_name(str(family) + "-OFL.txt"), path.parent / "OFL.txt", path.parent / "LICENSE.txt"):
                if candidate.is_file():
                    license_path, license_status = candidate, "discovered nearby; not explicitly linked in manifest"
                    break
        if license_path:
            try:
                if not read_bytes(license_path).strip():
                    raise ValueError("License file is empty")
            except (OSError, ValueError) as exc:
                errors.append(f"Font {role}: {exc}")
        else:
            errors.append(f"Font {role}: declare and package its license file")
        checked_fonts.append({"role": role, "family": family, "file": str(path) if path else None,
                              "sha256": font_sha, "matched_svg_face": bool(matched),
                              "license_file": str(license_path) if license_path else None,
                              "license_record": license_status})
    checks["fonts"] = {"declared_files": checked_fonts, "svg_faces": faces,
                       "actual_renderer_font_selection_and_licensing_rights": "not verified"}

    embedded_images, linked_images = [], []
    for element in root.iter():
        if element.tag.split("}")[-1] != "image":
            continue
        href = element.attrib.get("href") or element.attrib.get("{http://www.w3.org/1999/xlink}href", "")
        try:
            if href.startswith("data:"):
                payload = data_uri(href)
                embedded_images.append({"id": element.attrib.get("id"), "sha256": sha(payload), "bytes": len(payload)})
            else:
                if re.match(r"[a-z][a-z0-9+.-]*:", href, re.I) or not href:
                    raise ValueError("SVG image must be embedded or reference a packaged local file")
                path = local_path(urllib.parse.unquote(href.split("#")[0]), source_path.parent)
                payload = read_bytes(path)
                linked_images.append({"id": element.attrib.get("id"), "path": str(path), "sha256": sha(payload)})
        except (OSError, ValueError) as exc:
            errors.append(f"SVG image {element.attrib.get('id', '(unnamed)')}: {exc}")
    assets = manifest.get("assets", [])
    if not isinstance(assets, list):
        errors.append("assets must be a list when supplied")
        assets = []
    art = manifest.get("art")
    if isinstance(art, dict):
        assets = [art] + assets
    asset_checks = []
    for record in assets:
        if not isinstance(record, dict):
            errors.append("Each asset must be an object")
            continue
        expected = record.get("sha256")
        if isinstance(expected, str):
            expected = expected.lower()
        available = embedded_images + linked_images
        match = next((v for v in available if expected and v["sha256"] == expected), None)
        path_name = record.get("file") or record.get("path")
        if match is None and path_name:
            path = local_path(str(path_name), base)
            if path.is_file():
                payload = read_bytes(path)
                match = {"path": str(path), "sha256": sha(payload)}
        if expected and (not re.fullmatch(r"[0-9a-fA-F]{64}", str(expected)) or not match or match["sha256"].lower() != expected.lower()):
            errors.append(f"Asset hash not matched: {path_name or record.get('svg_id', '(unnamed)')}")
        elif not expected and path_name and not match:
            errors.append(f"Declared asset is unavailable; package its file or supply its embedded SHA-256: {path_name}")
        asset_checks.append({"file": path_name, "expected_sha256": expected, "matched": match})
    checks["assets"] = {"declared": asset_checks, "embedded_images": embedded_images, "linked_images": linked_images,
                        "logo_geometry_and_clear_space": "requires separate comparison and visual inspection"}
    return {"status": "passed" if not errors else "failed", "manifest": str(manifest_path),
            "image": str(image_path), "source": str(source_path), "errors": errors,
            "warnings": warnings, "checks": checks,
            "unverified": ["Visual beauty, hierarchy, contrast and small-size readability", "Accuracy of factual claims and contacts",
                           "Actual rendered font substitution", "Logo identity/geometry and clear space", "Print-profile conversion",
                           "Layer meanings being successfully communicated"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest_path", nargs="?", type=Path)
    parser.add_argument("--manifest", type=Path, help="JSON manifest (alternative to positional path)")
    parser.add_argument("--image", required=True, type=Path, help="Rendered PNG")
    parser.add_argument("--source", required=True, type=Path, help="Editable SVG with text nodes")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()
    if bool(args.manifest_path) == bool(args.manifest):
        parser.error("Supply exactly one positional manifest or --manifest")
    manifest = (args.manifest or args.manifest_path).resolve()
    try:
        report = check(manifest, args.image.resolve(), args.source.resolve())
    except (ValueError, OSError, ET.ParseError, struct.error) as exc:
        report = {"status": "failed", "errors": [str(exc)], "warnings": [], "checks": {}}
    encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
