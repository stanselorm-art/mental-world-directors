#!/usr/bin/env python3
"""Select byte-verified, explicitly mapped local CC0 sounds without network.

The inventory's URLs are provenance only. Every source and licence file stays
inside the inventory directory, and selected inputs are rechecked at use time.
This validates documented declarations; it does not authenticate a rights grant
or judge a recording's suitability by listening.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from asset_manifest import confined_file, file_sha256

SCHEMA = "mental-world-cc0-sfx/1"
FAMILIES = frozenset({
    "whoosh", "riser", "sub_hit", "impact", "paper_rustle", "page_turn",
    "mechanical_click", "ratchet", "typewriter", "camera_shutter", "glitch", "room_tone",
})
_FORBIDDEN_SOURCE_KEYS = frozenset({"runtime", "runtime_url", "download_url", "download_to"})


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or value != value.strip() or "\0" in value:
        raise ValueError(f"{label} must be a nonempty trimmed string")
    return value


def _digest(value, length, label):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-fA-F]{" + str(length) + "}", value) is None:
        raise ValueError(f"{label} must be a {length}-character hexadecimal digest")
    return value.lower()


def _blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes([0]) + raw).hexdigest()


def _check_keys(value):
    if isinstance(value, dict):
        if set(value) & _FORBIDDEN_SOURCE_KEYS:
            raise ValueError("CC0 inventory cannot contain runtime or download instructions")
        for nested in value.values():
            _check_keys(nested)
    elif isinstance(value, list):
        for nested in value:
            _check_keys(nested)


def _document(data):
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError(f"CC0 inventory schema must be {SCHEMA}")
    json.dumps(data, allow_nan=False)
    _check_keys(data)
    upstream = data.get("upstream")
    if not isinstance(upstream, dict) or upstream.get("repository") != "Barty-Bart/motion-graphics":
        raise ValueError("CC0 inventory must identify the audited upstream repository")
    _digest(upstream.get("commit"), 40, "CC0 upstream commit")
    records = data.get("assets")
    if not isinstance(records, list) or not records:
        raise ValueError("CC0 inventory requires a nonempty assets list")
    ids, paths, categories, size = [], [], set(), 0
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("CC0 assets must be objects")
        ids.append(_text(record.get("id"), "CC0 asset id"))
        paths.append(_text(record.get("path"), "CC0 asset path"))
        categories.add(_text(record.get("category"), "CC0 category"))
        if type(record.get("size_bytes")) is not int or record["size_bytes"] <= 0:
            raise ValueError("CC0 size_bytes must be a positive integer")
        size += record["size_bytes"]
    if len(set(ids)) != len(ids) or len(set(paths)) != len(paths):
        raise ValueError("CC0 asset IDs and paths must be unique")
    if type(data.get("file_count")) is not int or data["file_count"] != len(records):
        raise ValueError("CC0 file_count does not match the inventory")
    if type(data.get("total_bytes")) is not int or data["total_bytes"] != size:
        raise ValueError("CC0 total_bytes does not match the inventory")
    aliases = data.get("family_aliases")
    if not isinstance(aliases, dict):
        raise ValueError("CC0 family_aliases must explicitly map supported sound families")
    for family, names in aliases.items():
        if family not in FAMILIES or not isinstance(names, list) or not names:
            raise ValueError("CC0 family mapping must contain a supported family and category list")
        if any(not isinstance(name, str) or name not in categories for name in names):
            raise ValueError("CC0 family mapping references a missing inventory category")
        if len(set(names)) != len(names):
            raise ValueError("CC0 category mappings cannot contain duplicates")
    kit = data.get("upstream_default_kit", [])
    if not isinstance(kit, list) or any(not isinstance(path, str) or path not in paths for path in kit):
        raise ValueError("CC0 default kit references an absent local asset")
    if len(set(kit)) != len(kit):
        raise ValueError("CC0 default kit cannot contain duplicates")
    fallbacks = data.get("procedural_fallback_families", [])
    if not isinstance(fallbacks, list) or any(not isinstance(family, str) or family not in FAMILIES for family in fallbacks):
        raise ValueError("CC0 procedural fallback families must be supported sound families")
    if set(fallbacks) & set(aliases):
        raise ValueError("CC0 mapped and procedural-only families cannot overlap")
    return records


def _proof(root, data):
    evidence = data.get("license_evidence")
    if not isinstance(evidence, dict):
        raise ValueError("CC0 inventory needs local licence evidence")
    path = confined_file(root, evidence.get("path"), "CC0 licence evidence")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != _digest(evidence.get("sha256"), 64, "CC0 licence SHA-256"):
        raise ValueError("CC0 licence evidence hash changed")
    if _blob_sha(raw) != _digest(evidence.get("git_blob_sha"), 40, "CC0 licence Git blob"):
        raise ValueError("CC0 licence evidence Git blob changed")
    try:
        text = raw.decode("utf-8")
    except UnicodeError as exc:
        raise ValueError("CC0 licence evidence must be UTF-8 text") from exc
    return path, text


def _record(root, record, data, proof):
    asset_id = record["id"]
    if record.get("kind") != "sfx":
        raise ValueError(f"{asset_id}: CC0 inventory assets must be sound effects")
    rights = record.get("rights")
    if (not isinstance(rights, dict) or rights.get("status") != "public_domain"
            or rights.get("license") != "CC0 1.0" or rights.get("spdx_id") != "CC0-1.0"):
        raise ValueError(f"{asset_id}: a documented CC0 1.0 declaration is required")
    if rights.get("allows_derivatives") is not True or rights.get("allows_commercial") is not True:
        raise ValueError(f"{asset_id}: CC0 derivative and commercial permissions must be explicit")
    if not isinstance(rights.get("attribution"), str):
        raise ValueError(f"{asset_id}: retain the upstream attribution")
    evidence_path = confined_file(root, rights.get("evidence_path"), f"{asset_id}: licence evidence")
    if evidence_path != proof[0] or _digest(rights.get("evidence_sha256"), 64, "CC0 evidence SHA-256") != data["license_evidence"]["sha256"].lower():
        raise ValueError(f"{asset_id}: rights evidence does not match the verified notice")
    if "| " + record["path"] + " |" not in proof[1]:
        raise ValueError(f"{asset_id}: the upstream notice has no per-file licence entry")
    source = record.get("source")
    if not isinstance(source, dict):
        raise ValueError(f"{asset_id}: source provenance is required")
    for name in ("kind", "creator", "locator", "original_source_url"):
        _text(source.get(name), f"{asset_id}: source.{name}")
    if source.get("upstream_commit") != data["upstream"]["commit"]:
        raise ValueError(f"{asset_id}: source commit differs from the inventory")
    if source.get("upstream_path") != "skills/sound-effects/sfx/" + record["path"]:
        raise ValueError(f"{asset_id}: source path differs from the vendored path")
    path = confined_file(root, record["path"], f"{asset_id}: CC0 audio")
    if path.stat().st_size != record["size_bytes"]:
        raise ValueError(f"{asset_id}: CC0 audio byte count changed")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != _digest(record.get("sha256"), 64, f"{asset_id}: SHA-256"):
        raise ValueError(f"{asset_id}: CC0 audio hash changed")
    if _blob_sha(raw) != _digest(record.get("git_blob_sha"), 40, f"{asset_id}: Git blob"):
        raise ValueError(f"{asset_id}: CC0 audio Git blob changed")
    if path.suffix.lower() != ".ogg" or not raw.startswith(b"OggS"):
        raise ValueError(f"{asset_id}: expected the original local OGG payload")
    return path


def _read(path):
    try:
        raw = Path(path).read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("CC0 inventory must be UTF-8 JSON") from exc
    _document(data)
    return raw, data


def load_inventory(path):
    """Validate every declared local audio file and licence before selection."""
    if "://" in str(path):
        raise ValueError("CC0 inventory must be a local path")
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"CC0 inventory does not exist: {path}")
    raw, data = _read(path)
    proof = _proof(path.parent, data)
    for record in data["assets"]:
        _record(path.parent, record, data, proof)
    if path.read_bytes() != raw:
        raise ValueError("CC0 inventory changed while being validated")
    return {"path": path, "root": path.parent, "sha256": hashlib.sha256(raw).hexdigest(),
            "data": data, "assets": {record["id"]: record for record in data["assets"]}}


def _current(loaded):
    if not isinstance(loaded, dict) or any(key not in loaded for key in ("path", "root", "sha256")):
        raise ValueError("Use load_inventory() before selecting a CC0 asset")
    path = Path(loaded["path"]).resolve()
    if path.parent != Path(loaded["root"]).resolve():
        raise ValueError("CC0 inventory directory changed after validation")
    raw, data = _read(path)
    if hashlib.sha256(raw).hexdigest() != loaded["sha256"]:
        raise ValueError("CC0 inventory changed after validation; reload it")
    return path, data


def require_asset(loaded, asset_id):
    """Re-read unchanged metadata and recheck the selected bytes and licence."""
    path, data = _current(loaded)
    matches = [record for record in data["assets"] if record["id"] == asset_id]
    if not matches:
        raise ValueError(f"Unknown CC0 asset id: {asset_id}")
    record = matches[0]
    actual = _record(path.parent, record, data, _proof(path.parent, data))
    if file_sha256(path) != loaded["sha256"]:
        raise ValueError("CC0 inventory changed during selection")
    return deepcopy(record), actual


def select_asset(loaded, category):
    """Select explicit category aliases, preferring the declared upstream kit.

    Missing family mappings return None. Invalid inventories or changed chosen
    inputs raise; they never silently fall back to procedural synthesis.
    """
    path, data = _current(loaded)
    aliases = data["family_aliases"].get(category, [])
    if not aliases:
        return None
    candidates = [record for record in data["assets"] if record["category"] in aliases]
    kit = data.get("upstream_default_kit", [])
    candidates.sort(key=lambda record: (
        aliases.index(record["category"]),
        kit.index(record["path"]) if record["path"] in kit else len(kit),
        record["id"],
    ))
    if not candidates:
        raise ValueError("CC0 mapped category has no local candidate")
    return require_asset(loaded, candidates[0]["id"])
