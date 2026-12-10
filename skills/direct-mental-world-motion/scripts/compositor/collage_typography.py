"""Opt-in collage type roles, exact local faces and resolution-aware guidance.

Role names/ranges adapt Paul Dantas's MIT references/05-typography-and-modules.md,
documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7. The short-edge
scaling, font-file inspection and brand-role resolution are original code.
Full notice: third_party/documentary-collage-motion/LICENSE; SOURCE_NOTES.md.
No font is downloaded, synthetically slanted, stretched or silently replaced.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import math
from pathlib import Path
import struct

from PIL import ImageFont

COLLAGE_FONT_ROLES = ("editorial_serif_italic", "headline_sans", "condensed_impact_caps", "typewriter_mono")
BASE_FONT_ROLES = ("display", "text", "numerals")
CATALOG_SCHEMA = "documentary-collage-font-catalog/1"
GUIDANCE = {
    "editorial_serif_italic": {"size_ranges_px": {"flash_callout": [36, 46], "date_year": [96, 116]},
        "tracking_em": 0, "recommended_case": "authored", "style_guidance": "italic", "weight_guidance": [400, 600]},
    "headline_sans": {"size_ranges_px": {"headline": [26, 44]},
        "tracking_em": .04, "recommended_case": "uppercase", "style_guidance": "upright", "weight_guidance": [700, 700]},
    "condensed_impact_caps": {"size_ranges_px": {"subject_behind": [120, 160], "stamp": [68, 84]},
        "tracking_em": .04, "recommended_case": "uppercase", "style_guidance": "upright", "weight_guidance": [700, 700]},
    "typewriter_mono": {"size_ranges_px": {"archival": [22, 34]},
        "tracking_em": 0, "recommended_case": "authored", "style_guidance": "upright", "weight_guidance": [400, 700]},
}


def typography_defaults():
    return {"enabled": True, "reference_short_edge": 720, "roles": deepcopy(GUIDANCE)}


def _sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _local(root, value):
    if not isinstance(value, str) or not value or Path(value).is_absolute() or ".." in Path(value).parts:
        raise ValueError("Font assets require confined local relative paths")
    root = Path(root).resolve()
    path = root / value
    if any(item.is_symlink() for item in (path, *path.parents)) or not path.is_file() or not path.resolve().is_relative_to(root):
        raise ValueError("Font asset is missing, escaped or symlinked")
    return path.resolve()


def inspect_font(path):
    """Read real SFNT metadata and advances using stdlib/Pillow only.

    The first face matches the existing profile font_index=0 contract. Unknown
    serif classification remains unknown; it is never inferred from a filename.
    The licence text is reported as metadata, not independent ownership proof.
    """
    path = Path(path)
    data = path.read_bytes()
    if len(data) > 64 * 1024 * 1024:
        raise ValueError("Font exceeds the 64 MiB inspection memory bound")
    def unpack(fmt, offset):
        size = struct.calcsize(fmt)
        if offset < 0 or offset + size > len(data):
            raise ValueError("Truncated SFNT font metadata")
        return struct.unpack_from(fmt, data, offset)
    offset = 0
    if data[:4] == b"ttcf":
        if unpack(">I", 8)[0] < 1:
            raise ValueError("Font collection has no first face")
        offset = unpack(">I", 12)[0]
    if data[offset:offset + 4] not in {b"\x00\x01\x00\x00", b"OTTO", b"true"}:
        raise ValueError("Require an actual TTF/OTF/TTC SFNT font")
    count = unpack(">H", offset + 4)[0]
    tables = {}
    for index in range(count):
        tag, _, start, size = unpack(">4sIII", offset + 12 + index * 16)
        if tag in tables or start + size > len(data):
            raise ValueError("Duplicate or truncated SFNT table")
        tables[tag] = (start, size)
    if any(tag not in tables for tag in (b"name", b"OS/2", b"post")):
        raise ValueError("Font lacks the name/OS2/post records needed for a truthful role match")
    start, length = tables[b"name"]
    _, names_count, strings = unpack(">HHH", start)
    names = {}
    for index in range(names_count):
        platform, encoding, language, ident, size, delta = unpack(">HHHHHH", start + 6 + index * 12)
        if ident not in {0, 1, 2, 5, 13, 14, 16, 17}:
            continue
        begin, end = start + strings + delta, start + strings + delta + size
        if begin < start or end > start + length:
            raise ValueError("Font name string exceeds its table")
        if platform not in {0, 1, 3}:
            continue
        try:
            text = data[begin:end].decode("utf-16-be" if platform in {0, 3} else "mac_roman")
        except UnicodeDecodeError:
            continue
        rank = (0 if platform == 3 and language in {0x409, 0} else 1 if platform == 0 else 2, platform, language)
        names.setdefault(ident, []).append((rank, text))
    named = {ident: min(values)[1] for ident, values in names.items()}
    start, length = tables[b"OS/2"]
    if length < 64 or tables[b"post"][1] < 16:
        raise ValueError("Font OS2/post role metadata is truncated")
    weight, width, embedding = unpack(">HHH", start + 4)
    family_class = unpack(">h", start + 30)[0]
    panose = list(data[start + 32:start + 42])
    flags = unpack(">H", start + 62)[0]
    post = tables[b"post"][0]
    angle = unpack(">i", post + 4)[0] / 65536
    fixed = bool(unpack(">I", post + 12)[0])
    category = "unknown"
    if (family_class >> 8) in {1, 2, 3, 4, 5, 7} or (panose[0] == 2 and 2 <= panose[1] <= 10):
        category = "serif"
    elif (family_class >> 8) == 8 or (panose[0] == 2 and 11 <= panose[1] <= 15):
        category = "sans"
    face = ImageFont.truetype(str(path), 64, index=0)
    family, style = face.getname()
    advances = [float(face.getlength(character)) for character in "iWm019"]
    mono = fixed and max(advances) - min(advances) <= 1 / 64
    return {"sha256": hashlib.sha256(data).hexdigest(), "family": family, "style": style,
            "font_version": named.get(5, "Version not recorded in font"), "copyright": named.get(0, "Copyright not recorded in font"),
            "license_text": named.get(13, ""), "license_url": named.get(14, ""),
            "weight_class": weight, "width_class": width, "embedding_flags": embedding,
            "category": category, "italic": bool(flags & 1) or angle != 0,
            "italic_angle": angle, "fixed_pitch_flag": fixed, "monospace": mono,
            "measured_advances_64px": dict(zip("iWm019", advances))}


def role_compatible(role, metadata):
    if role == "editorial_serif_italic":
        return metadata["category"] == "serif" and metadata["italic"]
    if role == "headline_sans":
        return metadata["category"] == "sans" and not metadata["italic"] and metadata["weight_class"] >= 600
    if role == "condensed_impact_caps":
        return 1 <= metadata["width_class"] < 5 and metadata["weight_class"] >= 600 and not metadata["italic"]
    if role == "typewriter_mono":
        return metadata["monospace"] and not metadata["italic"]
    raise ValueError("Unknown collage typography role: " + str(role))


def check_font_record(record, root, role=None, *, fallback=False):
    path, notice = _local(root, record["path"]), _local(root, record["license_path"])
    if _sha(path) != record["sha256"] or _sha(notice) != record["license_sha256"]:
        raise ValueError("Font or original licence notice changed")
    text = notice.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError("Font rights notice is empty")
    metadata = inspect_font(path)
    for key in ("family", "style", "font_version", "copyright"):
        if key in record and record[key] != metadata[key]:
            raise ValueError("Font " + key + " differs from the actual supplied file")
    if fallback and (record.get("license") != "OFL-1.1"
                     or not ("SIL OPEN FONT LICENSE" in text and "Version 1.1" in text or "License: OFL-1.1" in text)
                     or "Open Font License" not in metadata["license_text"]
                     or "Version 1.1" not in metadata["license_text"]):
        raise ValueError("Automatic collage font substitution requires actual matching OFL-1.1 evidence")
    if role is not None and not role_compatible(role, metadata):
        raise ValueError("Supplied face does not have the actual traits required for " + role)
    return metadata


def _base_order(role, explicit_base_roles):
    order = ("text", "display", "numerals") if role == "typewriter_mono" else BASE_FONT_ROLES
    return sorted(order, key=lambda name: name not in explicit_base_roles)


def choose_role(role, catalog, catalog_root, *, bound_fonts, bound_root, explicit_base_roles=(), engine=None):
    """Prefer compatible already-bound brand faces, then eligible local OFL.

    The font's actual role traits are mandatory. The existing engine's returned
    family shortlist only ranks eligible fallbacks; it never substitutes a
    nonitalic face for italic or a proportional face for a monospace role.
    """
    for source_role in _base_order(role, explicit_base_roles):
        record = bound_fonts[source_role]
        metadata = check_font_record(record, bound_root)
        if role_compatible(role, metadata):
            return record, Path(bound_root), {"role": role, "method": "reuse_compatible_bound_brand_face",
                "source_role": source_role, "selected_family": metadata["family"], "selected_sha256": metadata["sha256"],
                "actual_traits": metadata, "reason": "The already resolved brand face satisfies this role without synthetic distortion"}
    candidates = []
    matching_role = "secondary" if role == "typewriter_mono" else "primary"
    shortlist = engine.get("fonts", {}).get(matching_role, {}).get("candidates", []) if engine else []
    ranks = {row["fontName"].casefold(): i for i, row in enumerate(shortlist)}
    default_id = catalog["defaults"][role]
    for identity, record in catalog["fonts"].items():
        if record.get("license") != "OFL-1.1":
            continue
        metadata = check_font_record(record, catalog_root, fallback=True)
        if not role_compatible(role, metadata):
            continue
        candidates.append(((ranks.get(metadata["family"].casefold(), len(ranks) + 1), identity != default_id, identity), identity, record, metadata))
    if not candidates:
        raise ValueError("No verified local OFL face satisfies " + role + "; supply the actual licensed role font")
    _, identity, record, metadata = min(candidates, key=lambda row: row[0])
    return record, Path(catalog_root), {"role": role, "method": "closest_eligible_local_OFL_role",
        "selected_id": identity, "selected_family": metadata["family"], "selected_sha256": metadata["sha256"],
        "actual_traits": metadata, "eligible_candidates": [row[1] for row in sorted(candidates)],
        "engine_shortlist_rank": ranks.get(metadata["family"].casefold()),
        "reason": "No compatible bound brand face exists for this role; closest eligible locally installed OFL match, with brand shortlist priority and disclosed role default"}


def verify_role_sources(profile, root, snapshots):
    """Check decisions against the hashed inputs, not a second copy of a claim.

    The self-contained bundle contains the chosen files, not all rejected
    candidates. Verify the actual choice and grant against its input; do not
    claim to have remeasured excluded catalogue faces.
    """
    catalog = snapshots["collage-font-catalog"]
    if catalog["schema"] != CATALOG_SCHEMA:
        raise ValueError("Missing or invalid original collage font catalogue")
    supplied = {}
    identity = profile["brand"]["identity_source"]
    if identity == "kit":
        kit = snapshots["brand-kit"]
        supplied = {**kit.get("brand", {}), **kit}
    elif identity == "confirmed_descriptor":
        descriptor = snapshots["confirmed-descriptor"]
        supplied = (descriptor["creator_brand"] if descriptor.get("subject_company")
                    and not descriptor.get("subject_controls_look") else descriptor)
    if (supplied.get("collage_typography") is not True
            and snapshots.get("explicit-render-choices", {}).get("collage_typography") is not True):
        raise ValueError("No original collage typography opt-in was recorded")
    requests = supplied.get("fonts", {})
    explicit = {name for name in BASE_FONT_ROLES if requests.get(name) is not None}
    base_traits = {}
    for role in COLLAGE_FONT_ROLES:
        decision = profile["source_resolution"]["collage_font_resolution"][role]
        font, requested = profile["fonts"][role], requests.get(role)
        if requested is not None:
            if decision["method"] != "explicit_brand_role":
                raise ValueError(role + ": original brand face must not be replaced")
            if isinstance(requested, str):
                record = (catalog["fonts"][requested] if requested in catalog["fonts"]
                          else snapshots["font-catalog"]["fonts"][requested])
            else:
                record = requested
        else:
            if decision["method"] == "explicit_brand_role":
                raise ValueError(role + ": no explicit brand face was requested for this role")
            for name in _base_order(role, explicit):
                if name not in base_traits:
                    base_traits[name] = check_font_record(profile["fonts"][name], root)
                if role_compatible(role, base_traits[name]):
                    if (decision["method"] != "reuse_compatible_bound_brand_face"
                            or decision["source_role"] != name):
                        raise ValueError(role + ": compatible bound brand face was bypassed")
                    record = profile["fonts"][name]
                    break
            else:
                if decision["method"] != "closest_eligible_local_OFL_role":
                    raise ValueError(role + ": no compatible bound brand face exists")
                record = catalog["fonts"][decision["selected_id"]]
        if (record["license"] != font["license"] or record["source"] != font["source"]
                or any(key in record and record[key] != font[key] for key in ("sha256", "license_sha256"))):
            raise ValueError(role + ": selected font or grant differs from its original source record")


def typography_errors(profile):
    fonts = profile.get("fonts", {})
    optional = set(fonts) & set(COLLAGE_FONT_ROLES)
    settings = profile.get("collage_typography")
    if settings is None:
        return ["Collage font roles require explicit collage_typography opt-in"] if optional else []
    if not isinstance(settings, dict) or settings.get("enabled") is not True or optional != set(COLLAGE_FONT_ROLES):
        return ["Collage typography requires enabled:true and all four exact font roles"]
    errors = []
    for role, record in settings.get("roles", {}).items():
        for usage, values in record.get("size_ranges_px", {}).items():
            if len(values) == 2 and values[0] > values[1]:
                errors.append(role + "/" + usage + ": size guidance must increase")
        values = record.get("weight_guidance", [])
        if len(values) == 2 and values[0] > values[1]:
            errors.append(role + ": weight guidance must increase")
    return errors


def role_settings(profile, role, *, canvas_size, usage, font_size=None):
    """Resolve an explicit role without guessing brand appearance or canvas."""
    if role not in COLLAGE_FONT_ROLES or "_runtime" not in profile:
        raise ValueError("Use a loaded profile and an exact collage typography role")
    errors = typography_errors(profile)
    if errors or "collage_typography" not in profile:
        raise ValueError("Collage typography is not enabled: " + "; ".join(errors))
    if (not isinstance(canvas_size, (list, tuple)) or len(canvas_size) != 2
            or any(type(value) is not int or value <= 0 for value in canvas_size)):
        raise ValueError("canvas_size must be the explicit positive integer master dimensions")
    settings = profile["collage_typography"]
    record = settings["roles"][role]
    if usage not in record["size_ranges_px"]:
        raise ValueError("Unknown usage for collage typography role " + role)
    scale = min(canvas_size) / settings["reference_short_edge"]
    guidance = [value * scale for value in record["size_ranges_px"][usage]]
    if font_size is None:
        font_size = max(1, round(sum(guidance) / 2))
    if type(font_size) is not int or font_size <= 0:
        raise ValueError("font_size must be an explicit positive integer when supplied")
    font = profile["fonts"][role]
    runtime = profile["_runtime"]
    if role not in runtime["fonts"]:
        raise ValueError("The actual loaded role font is missing")
    tracking = record["tracking_em"] * font_size
    if not math.isfinite(tracking):
        raise ValueError("Role tracking is not finite")
    return {"font_role": role, "font": runtime["fonts"][role], "font_size": font_size,
            "tracking": tracking, "line_spacing": profile["component_skin"]["line_spacing"],
            "size_guidance_px": guidance, "recommended_case": record["recommended_case"],
            "typography_role_evidence": {"role": role, "usage": usage, "master_size": list(canvas_size),
                "reference_short_edge": settings["reference_short_edge"], "scale": scale,
                "font_sha256": font["sha256"], "license_sha256": font["license_sha256"], "profile_sha256": runtime["sha256"],
                "chosen_font_size": font_size, "size_guidance_px": guidance,
                "scope": "Actual bundled face and profile settings; range/case are guidance, never silent copy rewriting or a readability verdict"}}
