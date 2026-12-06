#!/usr/bin/env python3
"""Validate declared style subjects and local image evidence, without vision.

This opt-in companion does not change the timeline/layout schemas. It checks a
complete declared inventory, hashes, rights declarations and context evidence.
It cannot determine who a photograph depicts, authenticate a licence or prove
that an asserted action occurred. Actual image and final-output review remain
required. A mode selection never permits ordinary B-roll or changes shot math.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from PIL import Image

from asset_manifest import confined_file, file_sha256, load_manifest, require_asset

SCHEMA = "mental-world-style-brief/1"
REPORT_SCHEMA = "mental-world-style-validation/1"
MODES = frozenset({"mental_world", "documentary"})
IMAGE_KINDS = frozenset({"photo", "cutout", "texture", "logo"})
ORIGINS = frozenset({"camera_original", "photographic_cutout", "authored_illustration"})
NOTICE = (
    "Validated declarations and local file bindings only. No automatic visual "
    "recognition, identity verification, historical authentication, licence "
    "authentication or legal-rights determination was performed. Review the "
    "actual images, contextual use and visible labels in the final output."
)


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ValueError(f"{name} must be a nonempty string")
    return value


def _enum(value, options, name):
    if not isinstance(value, str) or value not in options:
        raise ValueError(f"{name} must be one of: {', '.join(sorted(options))}")
    return value


def _boolean(value, name):
    if type(value) is not bool:
        raise ValueError(f"{name} must be an explicit boolean")
    return value


def _confirmed(value, name):
    if value is not True:
        raise ValueError(f"{name} must be explicitly confirmed true; do not invent a confirmation")


def _hash(value, name):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
        raise ValueError(f"{name} must be a SHA-256 hex digest")
    return value.lower()


def _unknown(record, allowed, name):
    if not isinstance(record, dict):
        raise ValueError(f"{name} must be an object")
    extra = set(record) - set(allowed)
    if extra:
        raise ValueError(f"{name} has unknown fields: {', '.join(sorted(extra))}")


def _identifiers(records, name):
    if not isinstance(records, list):
        raise ValueError(f"{name} must be an explicit array")
    found = set()
    for record in records:
        if not isinstance(record, dict):
            raise ValueError(f"Every {name} entry must be an object")
        identity = _text(record.get("id"), name + ".id")
        if identity != identity.strip() or identity in found:
            raise ValueError(f"{name} IDs must be unique and have no surrounding whitespace")
        found.add(identity)
    return found


def _photo_source(record):
    """Reject known contradictory provenance; do not pretend to detect fakes."""
    kind = record["source"]["kind"].casefold()
    tokens = set(re.findall(r"[a-z0-9]+", kind))
    if tokens & {"generated", "procedural", "synthetic", "illustration", "illustrated", "render", "rendered", "rendering", "deepfake"}:
        raise ValueError(f"{record['id']}: declared photographic origin contradicts its generated/procedural source.kind")
    # Acquisition descriptions such as user_supplied, licensed_stock and
    # archival_scan remain valid; source.kind is not repurposed as an enum.


def _raster(path):
    try:
        with Image.open(path) as image:
            result = {"format": image.format, "size": list(image.size)}
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("Style subject images must be still images; this is not a B-roll/video exception")
            image.verify()
    except (OSError, SyntaxError) as exc:
        raise ValueError(f"Declared photo/cutout is not a readable still raster image: {path}") from exc
    return result


def _label(image):
    text = _text(image.get("label"), image["id"] + ".label")
    # This is a declared wording gate, not an OCR or visibility certificate.
    if "illustrative reconstruction" not in " ".join(text.casefold().split()):
        raise ValueError(f"{image['id']}: label must explicitly say 'Illustrative reconstruction'")
    return text


def _context(image, loaded, source_id, subject_ids):
    context = image.get("context")
    allowed = {"statement", "source_asset_id", "subject_ids", "evidence_path", "evidence_sha256"}
    _unknown(context, allowed, image["id"] + ".context")
    _text(context.get("statement"), image["id"] + ".context.statement")
    if context.get("source_asset_id") != source_id:
        raise ValueError(f"{image['id']}: context must bind the actual source asset {source_id}")
    bound_subjects = context.get("subject_ids")
    if not isinstance(bound_subjects, list) or any(not isinstance(value, str) for value in bound_subjects) or set(bound_subjects) != subject_ids or len(set(bound_subjects)) != len(bound_subjects):
        raise ValueError(f"{image['id']}: context.subject_ids must bind every depicted real person")
    path = confined_file(loaded["root"], context.get("evidence_path"), "context evidence path")
    expected = _hash(context.get("evidence_sha256"), "context evidence hash")
    if file_sha256(path) != expected:
        raise ValueError(f"{image['id']}: context evidence hash changed")
    return {**deepcopy(context), "resolved_evidence_path": str(path)}


def validate_style_mode(brief, *, asset_manifest=None):
    """Check a style-brief dict or JSON path and return a declarations-only report.

    Image/rights/context paths resolve through the asset manifest, never through
    a network locator. An omitted style_mode retains mental_world. Existing
    project/layout validators remain independent; they do not invoke this gate.
    """
    path = None
    if isinstance(brief, (str, Path)):
        path = Path(brief).expanduser().resolve()
        raw = path.read_bytes()
        document = json.loads(raw.decode("utf-8"))
        source_hash = hashlib.sha256(raw).hexdigest()
    else:
        document = deepcopy(brief)
        raw = json.dumps(document, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
        source_hash = hashlib.sha256(raw).hexdigest()
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ValueError(f"Style brief schema must be {SCHEMA}")
    json.dumps(document, allow_nan=False)
    mode = _enum(document.get("style_mode", "mental_world"), MODES, "style_mode")
    _confirmed(document.get("inventory_complete"), "inventory_complete")
    if mode == "documentary":
        _text(document.get("documentary_opt_in"), "documentary_opt_in (the existing authorizing instruction or explicit selection)")
    elif "documentary_opt_in" in document:
        raise ValueError("documentary_opt_in conflicts with mental_world; resolve the mode explicitly")

    subjects = document.get("subjects")
    subject_ids = _identifiers(subjects, "subjects")
    if not subject_ids:
        raise ValueError("Declare at least one object, word or permitted documentary subject")
    real_people, fictional_people = set(), set()
    for subject in subjects:
        _unknown(subject, {"id", "kind", "description", "identity"}, "subject")
        kind = _enum(subject.get("kind"), {"object", "word", "person"}, subject["id"] + ".kind")
        _text(subject.get("description"), subject["id"] + ".description")
        if kind == "person":
            if mode == "mental_world":
                raise ValueError("mental_world retains inanimate subjects only; human subjects require explicit documentary mode")
            identity = _enum(subject.get("identity"), {"real", "fictional"}, subject["id"] + ".identity")
            (real_people if identity == "real" else fictional_people).add(subject["id"])
        elif "identity" in subject:
            raise ValueError("identity applies to person subjects only; do not hide a person in an object/word record")

    images = document.get("used_images")
    _identifiers(images, "used_images")
    if images and asset_manifest is None:
        raise ValueError("Every used image needs a validated local asset manifest")
    loaded = load_manifest(asset_manifest) if asset_manifest is not None else None
    used_assets, evidence, represented = set(), [], set()
    allowed = {"id", "asset_id", "subject_ids", "contains_real_people", "origin", "depiction", "treatment", "label",
               "original_asset_id", "rights_confirmed", "identity_confirmed", "actions_confirmed", "context"}
    for image in images:
        _unknown(image, allowed, "used image")
        image_id = image["id"]
        references = image.get("subject_ids")
        if not isinstance(references, list) or any(not isinstance(value, str) for value in references) or len(set(references)) != len(references) or not set(references) <= subject_ids:
            raise ValueError(f"{image_id}: subject_ids must be unique declared subjects (empty is allowed for non-person background material)")
        represented.update(references)
        depicted_real, depicted_fictional = set(references) & real_people, set(references) & fictional_people
        contains_real = _boolean(image.get("contains_real_people"), image_id + ".contains_real_people")
        if contains_real != bool(depicted_real):
            raise ValueError(f"{image_id}: contains_real_people conflicts with the declared person inventory")
        if mode == "mental_world" and contains_real:
            raise ValueError("mental_world cannot contain an undeclared real-person image")
        origin = _enum(image.get("origin"), ORIGINS, image_id + ".origin")
        depiction = _enum(image.get("depiction"), {"photographic", "nonphotographic"}, image_id + ".depiction")
        treatment = _enum(image.get("treatment"), {"source_image", "illustrative_reconstruction"}, image_id + ".treatment")
        label = _label(image) if treatment == "illustrative_reconstruction" else None
        if treatment != "illustrative_reconstruction" and "label" in image:
            raise ValueError(f"{image_id}: reconstruction label needs treatment=illustrative_reconstruction")
        record, image_path = require_asset(loaded, _text(image.get("asset_id"), image_id + ".asset_id"))
        if record["kind"] not in IMAGE_KINDS:
            raise ValueError(f"{image_id}: asset kind is not an image kind")
        used_assets.add(record["id"])
        item = {"id": image_id, "asset_id": record["id"], "sha256": record["sha256"],
                "path": str(image_path), "asset_kind": record["kind"], "subject_ids": references,
                "contains_real_people": contains_real, "origin": origin, "depiction": depiction,
                "treatment": treatment, "label": label, "source": record["source"], "rights": record["rights"]}
        if record["kind"] in {"photo", "cutout"}:
            item["raster"] = _raster(image_path)
        if depicted_fictional and (origin != "authored_illustration" or depiction != "nonphotographic" or treatment != "illustrative_reconstruction"):
            raise ValueError(f"{image_id}: fictional people need a clearly labeled nonphotographic illustrative reconstruction")
        if contains_real:
            if record["kind"] not in {"photo", "cutout"}:
                raise ValueError(f"{image_id}: a real-person image must bind an actual photo/cutout raster asset")
            for confirmation in ("rights_confirmed", "identity_confirmed", "actions_confirmed"):
                _confirmed(image.get(confirmation), image_id + "." + confirmation)
            source_id = record["id"]
            if origin == "authored_illustration":
                if depiction != "nonphotographic" or treatment != "illustrative_reconstruction":
                    raise ValueError(f"{image_id}: a real-person illustration must be nonphotographic and visibly labeled; fabricated photographs are prohibited")
                if "original_asset_id" in image:
                    raise ValueError(f"{image_id}: original_asset_id is reserved for a photographic cutout; bind illustration context to its actual asset")
            elif origin == "photographic_cutout":
                if record["kind"] != "cutout":
                    raise ValueError(f"{image_id}: photographic_cutout origin requires a cutout asset")
                original, original_path = require_asset(loaded, _text(image.get("original_asset_id"), image_id + ".original_asset_id"), kind="photo")
                _photo_source(original)
                _photo_source(record)
                source_id = original["id"]
                if source_id == record["id"]:
                    raise ValueError("A cutout cannot be its own original photograph")
                item["original"] = {"asset_id": source_id, "path": str(original_path), "sha256": original["sha256"],
                                    "source": original["source"], "rights": original["rights"], "raster": _raster(original_path)}
                used_assets.add(source_id)
            else:
                if record["kind"] != "photo":
                    raise ValueError(f"{image_id}: camera_original origin requires a photo asset")
                _photo_source(record)
                if "original_asset_id" in image:
                    raise ValueError(f"{image_id}: a camera original must not claim another original_asset_id")
            context = _context(image, loaded, source_id, depicted_real)
            if Path(context["resolved_evidence_path"]) in {image_path, Path(item.get("original", {}).get("path", image_path))}:
                raise ValueError("Context evidence must be a separate record, not the image bytes themselves")
            item.update({"context": context, "rights_confirmed": True, "identity_confirmed": True, "actions_confirmed": True})
        else:
            person_only = {"rights_confirmed", "identity_confirmed", "actions_confirmed", "context"} & set(image)
            if person_only:
                raise ValueError(f"{image_id}: real-person confirmations/context require declared real-person subjects")
            if "original_asset_id" in image:
                original, original_path = require_asset(loaded, image["original_asset_id"], kind="photo")
                used_assets.add(original["id"])
                item["original"] = {"asset_id": original["id"], "sha256": original["sha256"], "path": str(original_path)}
        evidence.append(item)
    if not (real_people | fictional_people) <= represented:
        raise ValueError("Every declared person needs a corresponding used image and its required evidence")

    # Recheck after decoding all referenced images; stale evidence never passes.
    for asset_id in used_assets:
        require_asset(loaded, asset_id)
    for item in evidence:
        if "context" in item and file_sha256(item["context"]["resolved_evidence_path"]) != item["context"]["evidence_sha256"].lower():
            raise ValueError("Context evidence changed during style validation")
    if path is not None and file_sha256(path) != source_hash:
        raise ValueError("Style brief changed during validation")
    return {"schema": REPORT_SCHEMA, "status": "declarations_valid_review_required", "style_mode": mode,
            "mode_source": "explicit" if "style_mode" in document else "default",
            "documentary_opt_in": document.get("documentary_opt_in"), "inventory_complete_declaration": True,
            "brief": {"path": None if path is None else str(path), "sha256": source_hash},
            "asset_manifest": None if loaded is None else {"path": str(loaded["path"]), "sha256": loaded["sha256"]},
            "subjects": deepcopy(subjects), "used_images": evidence, "validated_image_uses": len(evidence),
            "actual_visual_review": "not_performed", "ordinary_broll_allowed": False,
            "other_rules_changed": False, "notice": NOTICE}


def _save_report(path, report):
    """Publish a complete report exclusively, preserving all existing files."""
    output = Path(path).expanduser()
    if output.exists() or output.is_symlink():
        raise ValueError("Report output already exists; sources and existing reports are never overwritten")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=output.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(report, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
        # Hard-link publication is atomic and fails if a destination appeared.
        # No shell, source overwrite, or partial final JSON is involved.
        os.link(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path, help="Complete mental-world-style-brief/1 JSON inventory")
    parser.add_argument("--assets", type=Path, help="Existing local mental-world-assets/1 manifest")
    parser.add_argument("--output", type=Path, help="New validation report path; existing files are preserved")
    args = parser.parse_args(argv)
    try:
        report = validate_style_mode(args.brief, asset_manifest=args.assets)
        if args.output:
            _save_report(args.output, report)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
