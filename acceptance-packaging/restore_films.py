#!/usr/bin/env python3
"""Restore the exact acceptance MP4s from tracked parts using only Python's standard library."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

SCHEMA = "mental-world-acceptance-film-parts/1"
PART_LIMIT = 24 * 1024 * 1024
BUFFER = 1024 * 1024


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(BUFFER), b""):
            value.update(block)
    return value.hexdigest()


def confined(root: Path, value: str) -> Path:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("Paths must be nonempty relative POSIX paths")
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("A manifest path escapes its allowed directory")
    target = root / relative
    target.resolve().relative_to(root.resolve())
    return target


def validate_film(film: dict) -> None:
    if not isinstance(film, dict) or film.get("tier") not in ("A", "B"):
        raise ValueError("Each film needs tier A or B")
    expected_output = f"examples/documentary-grade-demo/acceptance/tier-{film['tier'].lower()}/film.mp4"
    if film.get("output") != expected_output:
        raise ValueError("The output must be the tier's original acceptance movie path")
    if type(film.get("bytes")) is not int or film["bytes"] <= 0:
        raise ValueError("Film size must be a positive integer")
    if not isinstance(film.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", film["sha256"]):
        raise ValueError("Film SHA-256 is invalid")
    parts = film.get("parts")
    if not isinstance(parts, list) or not parts:
        raise ValueError("Each film needs an ordered nonempty part list")
    total = 0
    for index, part in enumerate(parts, 1):
        expected_path = f"parts/tier-{film['tier'].lower()}/film.mp4.part-{index:03d}"
        if (not isinstance(part, dict) or type(part.get("index")) is not int or
                part["index"] != index or part.get("path") != expected_path):
            raise ValueError("Parts must use consecutive indices and their declared tier paths")
        if type(part.get("bytes")) is not int or not 0 < part["bytes"] < PART_LIMIT:
            raise ValueError("Every part must be positive and smaller than 24 MiB")
        if not isinstance(part.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", part["sha256"]):
            raise ValueError("Part SHA-256 is invalid")
        total += part["bytes"]
    if total != film["bytes"]:
        raise ValueError("Part sizes do not sum to the complete film size")


def load_manifest(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema") != SCHEMA or
            data.get("part_size_limit_exclusive_bytes") != PART_LIMIT):
        raise ValueError("Unsupported film-parts manifest")
    films = data.get("films")
    if not isinstance(films, list) or len(films) != 2:
        raise ValueError("The manifest must describe both acceptance films")
    for film in films:
        validate_film(film)
    if {film["tier"] for film in films} != {"A", "B"}:
        raise ValueError("The manifest must contain each tier exactly once")
    return data


def verified_existing(path: Path, film: dict) -> bool:
    if not os.path.lexists(path):
        return False
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Refusing a nonregular or symlink output: {path}")
    if path.stat().st_size != film["bytes"] or digest(path) != film["sha256"]:
        raise ValueError(f"Refusing to overwrite an existing film with different bytes: {path}")
    return True


def restore_film(repo_root: Path, package_root: Path, film: dict) -> dict:
    validate_film(film)
    output = confined(repo_root, film["output"])
    result = {"tier": film["tier"], "path": str(output), "bytes": film["bytes"], "sha256": film["sha256"]}
    # A complete verified output does not require its parts to still be present.
    if verified_existing(output, film):
        return dict(result, status="verified_existing")
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".film-restore-", suffix=".tmp", dir=output.parent)
    temporary = Path(temporary_name)
    overall, total = hashlib.sha256(), 0
    try:
        with os.fdopen(descriptor, "wb") as destination:
            for part in film["parts"]:
                path = confined(package_root, part["path"])
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"Missing or nonregular film part: {path}")
                part_hash, part_bytes = hashlib.sha256(), 0
                with path.open("rb") as source:
                    for block in iter(lambda: source.read(BUFFER), b""):
                        part_bytes += len(block)
                        if part_bytes > part["bytes"]:
                            raise ValueError(f"Film part exceeds its declared size: {path}")
                        part_hash.update(block)
                        overall.update(block)
                        destination.write(block)
                        total += len(block)
                if part_bytes != part["bytes"] or part_hash.hexdigest() != part["sha256"]:
                    raise ValueError(f"Film part size/hash mismatch: {path}")
            if total != film["bytes"] or overall.hexdigest() != film["sha256"]:
                raise ValueError("Restored film size/hash does not match the original encoded movie")
            destination.flush()
            os.fsync(destination.fileno())
        try:
            # Same-directory hard linking publishes atomically without replacing
            # a file created concurrently. No partially written film is exposed.
            os.link(temporary, output)
            status = "restored"
        except FileExistsError:
            if not verified_existing(output, film):
                raise ValueError("The output changed during atomic publication")
            status = "verified_existing_after_race"
        except OSError as exc:
            raise OSError("Atomic no-overwrite publication is unavailable; the movie was not published") from exc
        return dict(result, status=status)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tier", choices=("A", "B", "all"), default="all")
    args = parser.parse_args(argv)
    package = Path(__file__).resolve().parent
    try:
        data = load_manifest(package / "film-parts.json")
        films = [film for film in data["films"] if args.tier in ("all", film["tier"])]
        results = [restore_film(package.parent, package, film) for film in films]
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps({"status": "complete", "films": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
