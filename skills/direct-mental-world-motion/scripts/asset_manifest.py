#!/usr/bin/env python3
"""Validate local asset bytes and documented usage permissions, without network.

This verifies declarations and supporting files. It cannot establish legal
ownership, confirm that a licence grant is genuine, or certify visual quality.
Asset and evidence paths are relative to the manifest's containing directory.
"""
# The video kind supports the local roto-studio adaptation from Paul Dantas,
# MIT, 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/scripts/roto_studio.py. Existing rights,
# path and hash validation remains this project's original implementation.
# Notice: third_party/documentary-collage-motion/LICENSE and SOURCE_NOTES.md.
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys
import tempfile

SCHEMA = "mental-world-assets/1"
KINDS = frozenset({"photo", "cutout", "mask", "texture", "video", "music", "sfx", "voice", "font", "logo", "license"})
RIGHTS_STATUSES = frozenset({"owned", "licensed", "public_domain"})
NOTICE = "This validates documented declarations, local evidence and hashes; it does not prove legal ownership or authenticate a licence grant."


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _text(value, label, *, empty=False):
    if not isinstance(value, str) or (not empty and not value.strip()) or "\x00" in value:
        raise ValueError(f"{label} must be {'a' if empty else 'a nonempty'} string")
    return value


def _checksum(value, label):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
        raise ValueError(f"{label} must be a SHA-256 hex digest")
    return value.lower()


def confined_file(root, value, label="asset path"):
    """Resolve portable relative paths; reject escapes on either host platform."""
    value = _text(value, label)
    if value != value.strip() or any(ord(c) < 32 for c in value):
        raise ValueError(f"{label} contains surrounding whitespace or control characters")
    normalized = value.replace("\\", "/")
    windows = PureWindowsPath(value)
    posix = PurePosixPath(normalized)
    if windows.drive or windows.root or posix.is_absolute() or ":" in normalized:
        raise ValueError(f"{label} must be local and relative to the manifest directory")
    if ".." in posix.parts or normalized in ("", ".") or normalized.startswith("~"):
        raise ValueError(f"{label} cannot contain traversal or home-directory expansion")
    root = Path(root).resolve()
    try:
        path = (root / Path(*posix.parts)).resolve()
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"{label} cannot be resolved safely") from exc
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"{label} resolves outside the manifest directory") from exc
    if not path.is_file():
        raise ValueError(f"{label} is not an existing regular file: {value}")
    return path


def _verify_file(root, path_text, expected, label):
    path = confined_file(root, path_text, label)
    expected = _checksum(expected, label+" sha256")
    actual = file_sha256(path)
    if actual != expected:
        raise ValueError(f"{label} hash changed: {path_text}")
    return path


def _record(root, record, project_use):
    if not isinstance(record, dict):
        raise ValueError("Each asset must be an object")
    asset_id = _text(record.get("id"), "asset id")
    if asset_id != asset_id.strip():
        raise ValueError("Asset ids cannot contain surrounding whitespace")
    if not isinstance(record.get("kind"), str) or record["kind"] not in KINDS:
        raise ValueError(f"{asset_id}: unsupported asset kind")
    source = record.get("source")
    if not isinstance(source, dict):
        raise ValueError(f"{asset_id}: source must identify kind, creator and locator")
    for key in ("kind", "creator", "locator"):
        _text(source.get(key), f"{asset_id}: source.{key}")
    rights = record.get("rights")
    if not isinstance(rights, dict) or not isinstance(rights.get("status"), str) or rights["status"] not in RIGHTS_STATUSES:
        raise ValueError(f"{asset_id}: unknown or missing rights; confirm permission before use")
    _text(rights.get("license"), f"{asset_id}: rights.license")
    _text(rights.get("attribution"), f"{asset_id}: rights.attribution", empty=True)
    for key in ("allows_derivatives", "allows_commercial"):
        if type(rights.get(key)) is not bool:
            raise ValueError(f"{asset_id}: rights.{key} must be an explicit boolean")
    if not rights["allows_derivatives"]:
        raise ValueError(f"{asset_id}: this production requires derivative-use permission")
    if project_use == "commercial" and not rights["allows_commercial"]:
        raise ValueError(f"{asset_id}: commercial use is not permitted by the declaration")
    has_evidence = "evidence_path" in rights or "evidence_sha256" in rights
    if has_evidence:
        _verify_file(root, rights.get("evidence_path"), rights.get("evidence_sha256"), f"{asset_id}: rights evidence")
    declaration = rights.get("owned_declaration")
    if declaration is not None:
        if rights["status"] != "owned":
            raise ValueError(f"{asset_id}: owned_declaration only supports owned status")
        _text(declaration, f"{asset_id}: owned_declaration")
    if not has_evidence and (rights["status"] != "owned" or declaration is None):
        raise ValueError(f"{asset_id}: local evidence with its SHA-256 is required")
    if "category" in record:
        _text(record["category"], f"{asset_id}: category")
    path = _verify_file(root, record.get("path"), record.get("sha256"), f"{asset_id}: asset")
    return path


def _document(data):
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError(f"Asset manifest schema must be {SCHEMA}")
    if not isinstance(data.get("project_use"), str) or data["project_use"] not in {"commercial", "noncommercial"}:
        raise ValueError("project_use must be commercial or noncommercial")
    json.dumps(data, allow_nan=False)
    records = data.get("assets")
    if not isinstance(records, list) or not records:
        raise ValueError("Asset manifest needs a nonempty assets list")
    ids = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Each asset must be an object")
        ids.append(_text(record.get("id"), "asset id"))
    if len(set(ids)) != len(ids):
        raise ValueError("Asset IDs must be unique")
    return records


def load_manifest(path):
    """Load and verify every declared source/evidence file; no material is fetched."""
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"Asset manifest does not exist: {path}")
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Asset manifest must be UTF-8 JSON") from exc
    root = path.parent
    records = _document(data)
    for record in records:
        _record(root, record, data["project_use"])
    # A file replaced while it was being inspected does not become trusted.
    if path.read_bytes() != raw:
        raise ValueError("Asset manifest changed while being validated")
    return {"data": data, "path": path, "root": root,
            "sha256": hashlib.sha256(raw).hexdigest(), "assets": {record["id"]: record for record in records}}


def require_asset(loaded, asset_id, kind=None):
    """Return a copied record and local path after rechecking selected evidence.

    Refresh from the unchanged on-disk manifest rather than trusting a mutable
    caller's in-memory rights dictionary. Inputs must still match at use time.
    """
    if not isinstance(loaded, dict) or any(k not in loaded for k in ("data", "path", "root", "sha256", "assets")):
        raise ValueError("Use load_manifest() before selecting an asset")
    path = Path(loaded["path"]).resolve()
    if path.parent != Path(loaded["root"]).resolve() or file_sha256(path) != loaded["sha256"]:
        raise ValueError("Asset manifest changed after validation; reload it")
    data = json.loads(path.read_text(encoding="utf-8"))
    records = _document(data)
    matches = [record for record in records if record["id"] == asset_id]
    if not matches:
        raise ValueError(f"Unknown asset id: {asset_id}")
    record = matches[0]
    if kind is not None:
        if not isinstance(kind, str) or kind not in KINDS:
            raise ValueError("Required asset kind is unsupported")
        if record["kind"] != kind:
            raise ValueError(f"{asset_id}: expected kind {kind}, found {record['kind']}")
    asset_path = _record(path.parent, record, data["project_use"])
    if file_sha256(path) != loaded["sha256"]:
        raise ValueError("Asset manifest changed during asset selection")
    return deepcopy(record), asset_path


def _write_report(path, report, loaded):
    path = Path(path).absolute()
    if path.is_symlink():
        raise ValueError("Report output cannot be a symlink")
    protected = {loaded["path"]}
    for item in loaded["data"]["assets"]:
        protected.add(confined_file(loaded["root"], item["path"]))
        if "evidence_path" in item["rights"]:
            protected.add(confined_file(loaded["root"], item["rights"]["evidence_path"]))
    if path.resolve() in protected:
        raise ValueError("Report output cannot replace the manifest, an asset or rights evidence")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(report, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("--asset", help="Select and reverify one asset ID")
    parser.add_argument("--kind", choices=sorted(KINDS))
    parser.add_argument("--output", help="Write the same JSON report atomically")
    args = parser.parse_args()
    if args.kind and not args.asset:
        parser.error("--kind requires --asset")
    try:
        loaded = load_manifest(args.manifest)
        ids = [args.asset] if args.asset else list(loaded["assets"])
        selected = []
        for asset_id in ids:
            item, path = require_asset(loaded, asset_id, args.kind)
            selected.append({"id": item["id"], "path": str(path), "kind": item["kind"], "sha256": file_sha256(path),
                             "rights_status": item["rights"]["status"], "license": item["rights"]["license"]})
        report = {"schema": "mental-world-assets-check/1", "status": "valid", "manifest": str(loaded["path"]),
                  "manifest_sha256": loaded["sha256"], "project_use": loaded["data"]["project_use"],
                  "validated_assets": len(loaded["assets"]), "selected_assets": selected, "notice": NOTICE}
        if args.output:
            _write_report(args.output, report, loaded)
        print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
        return 0
    except (ValueError, OSError) as exc:
        print(json.dumps({"status": "error", "error": str(exc), "notice": NOTICE}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
