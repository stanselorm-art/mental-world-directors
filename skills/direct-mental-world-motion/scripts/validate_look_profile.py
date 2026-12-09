#!/usr/bin/env python3
"""Validate a local look profile, or write a complete repaired copy with evidence."""
# Optional era/style repair follows Paul Dantas (2026), MIT, pinned at
# c2c32f4f26680fad736008cfea066403c24473c7, skills/documentary-collage-motion/
# references/02-colors-and-looks.md and scripts/style_grade.py.
# Full notice: third_party/documentary-collage-motion/LICENSE; SOURCE_NOTES.md.
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import tempfile

from asset_manifest import confined_file, file_sha256
from look_profile import ProfileError, read_json, repair_style, schema_errors, validate_profile, look_variants


def repair_profile(path, output, *, overwrite=False):
    """Repair tint/range issues into a new complete profile and regenerate grade.

    Existing source bytes and rights must match their recorded hashes. Craft,
    missing fields, unknown values, provenance gaps and resource tampering are
    not repaired. The input profile is preserved unless its exact output path
    is explicitly requested with overwrite=True.
    """
    from build_look_profile import (_bundle_record, _finish_origins,
        _generate_all_profile_grades, _json_bytes, _publish, _snapshot)
    path, output = Path(path).resolve(), Path(output).absolute()
    if output.suffix.lower() != ".json":
        raise ProfileError("Repaired output must be a JSON file")
    if output.exists() and not overwrite:
        raise ProfileError("Repair output exists; use a new path or explicit --overwrite")
    original = read_json(path)
    profile = deepcopy(original)
    changes = repair_style(profile)
    errors = schema_errors(profile)
    if errors:
        raise ProfileError("Only tint/range repairs are automatic:\n" + "\n".join(errors))
    # Reject provenance loss or grade-parameter disagreement before rebuilding.
    basic = validate_profile(profile, path.parent, check_files=False)
    if basic["errors"]:
        raise ProfileError("Profile has issues beyond automatic style repairs:\n" + "\n".join(basic["errors"]))
    grade_variants = list(look_variants(original)) if original.get("look_preset") == "era_split" else [("", None, original)]
    for prefix, _, variant in grade_variants:
        for field in ("lut", "preview", "report"):
            source = confined_file(path.parent, variant["grade"][field + "_path"], "original grade " + field)
            if file_sha256(source) != variant["grade"][field + "_sha256"]:
                raise ProfileError(f"Cannot repair a profile whose grade assets changed ({prefix or '/'}); restore or rebuild from the source kit")
    output.parent.mkdir(parents=True, exist_ok=True)
    asset_dir = output.stem + ".assets"
    with tempfile.TemporaryDirectory(prefix=".look-repair-", dir=output.parent) as temporary:
        stage = Path(temporary)
        for role, record in original["fonts"].items():
            profile["fonts"][role] = _bundle_record(record, path.parent, stage, asset_dir, role)
        if original["brand"]["logo"]:
            profile["brand"]["logo"] = _bundle_record(original["brand"]["logo"], path.parent, stage, asset_dir, "logo", logo=True)
        profile["source_resolution"]["snapshots"] = []
        for index, record in enumerate(original["source_resolution"].get("snapshots", [])):
            source = confined_file(path.parent, record["path"], "original source snapshot")
            if file_sha256(source) != record["sha256"]:
                raise ProfileError("Source snapshot changed; restore it before repairing")
            target = stage / asset_dir / "sources" / f"retained-{index:02d}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
            profile["source_resolution"]["snapshots"].append({"kind": record.get("kind", "retained source"), "path": target.relative_to(stage).as_posix(), "sha256": file_sha256(target)})
        _snapshot(profile, stage, asset_dir, "profile-before-repair", original)
        profile["source_resolution"]["repair"] = {"previous_profile_sha256": file_sha256(path), "changes": len(changes), "reason": "Explicit validator repair: readable role tints and fixed craft amount bounds; original brand colours retained"}
        _generate_all_profile_grades(profile, stage, asset_dir, original["grade"]["options"])
        # Rebuild provenance only for new generated evidence; retain all source
        # decisions and explicit repair explanations for actual style values.
        old_origins = deepcopy(profile["provenance"])
        profile["provenance"] = {p: r for p, r in old_origins.items() if not p.startswith("/grade/") and not p.startswith("/finishing/grade/") and not (p.startswith("/era_split/chapters/") and "/grade/" in p)}
        _finish_origins(profile, profile["provenance"])
        report = validate_profile(profile, stage)
        if not report["passed"]:
            raise ProfileError("Repaired profile failed measured validation:\n" + "\n".join(report["errors"]))
        _publish(profile, stage, output, asset_dir, overwrite)
    return profile


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", help="Local look_profile.json")
    parser.add_argument("--report", help="Write measured validation JSON to a new file")
    parser.add_argument("--repair", action="store_true", help="Repair tints/ranges and regenerate all grade evidence")
    parser.add_argument("--output", help="New repaired profile path; required with --repair")
    parser.add_argument("--overwrite", action="store_true", help="Replace only a complete, intact owned output")
    args = parser.parse_args(argv)
    try:
        path = Path(args.profile).resolve()
        if args.repair:
            if not args.output:
                parser.error("--repair requires --output so the candidate is reviewable")
            repair_profile(path, args.output, overwrite=args.overwrite)
            path = Path(args.output).resolve()
        elif args.output or args.overwrite:
            parser.error("--output/--overwrite require --repair")
        report = validate_profile(read_json(path), path.parent)
        data = {key: value for key, value in report.items() if key not in {"profile", "assets"}}
        data["profile"] = str(path)
        if args.report:
            target = Path(args.report)
            with target.open("x", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False, allow_nan=False)
                handle.write("\n")
        print(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False))
        return 0 if report["passed"] else 2
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"passed": False, "errors": [str(exc)]}, indent=2))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
