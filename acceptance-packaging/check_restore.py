#!/usr/bin/env python3
"""Focused restore checks; all generated test movies live in temporary directories."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile
from unittest import mock

import restore_films as restore


def fixture(root):
    repo, package = root / "repo", root / "package"
    blocks = [b"first exact part\n" * 31, b"second exact part\n" * 37]
    film = {"tier": "A", "output": "examples/documentary-grade-demo/acceptance/tier-a/film.mp4",
            "bytes": sum(map(len, blocks)), "sha256": hashlib.sha256(b"".join(blocks)).hexdigest(), "parts": []}
    for index, block in enumerate(blocks, 1):
        relative = f"parts/tier-a/film.mp4.part-{index:03d}"
        path = package / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(block)
        film["parts"].append({"index": index, "path": relative, "bytes": len(block), "sha256": hashlib.sha256(block).hexdigest()})
    return repo, package, film, b"".join(blocks)


def no_temporary(output):
    assert not list(output.parent.glob(".film-restore-*.tmp"))


def failure_case(kind):
    with tempfile.TemporaryDirectory() as temporary:
        repo, package, film, complete = fixture(Path(temporary))
        part = package / film["parts"][1]["path"]
        output = repo / film["output"]
        kept = None
        if kind == "missing_part":
            part.unlink()
        elif kind == "corrupt_part":
            data = part.read_bytes(); part.write_bytes(b"!" + data[1:])
        elif kind == "truncated_part":
            part.write_bytes(part.read_bytes()[:-1])
        elif kind == "oversized_part":
            part.write_bytes(part.read_bytes() + b"!")
        elif kind == "wrong_complete_hash":
            film["sha256"] = "0" * 64
        elif kind == "existing_unrelated_output":
            output.parent.mkdir(parents=True); kept = b"retain this unrelated output"; output.write_bytes(kept)
        try:
            restore.restore_film(repo, package, film)
        except (ValueError, OSError) as exc:
            assert output.read_bytes() == kept if kept is not None else not output.exists()
            no_temporary(output)
            return {"expected_failure": str(exc), "partial_output_absent": kept is None, "existing_output_preserved": kept is not None}
        raise AssertionError("Expected restoration to fail")


def existing_without_parts():
    with tempfile.TemporaryDirectory() as temporary:
        repo, package, film, complete = fixture(Path(temporary))
        restore.restore_film(repo, package, film)
        output = repo / film["output"]
        before = output.stat().st_mtime_ns
        for part in film["parts"]:
            (package / part["path"]).unlink()
        result = restore.restore_film(repo, package, film)
        assert result["status"] == "verified_existing" and output.stat().st_mtime_ns == before
        assert output.read_bytes() == complete
        return {"status": result["status"], "output_unchanged": True}


def publication_race(valid):
    with tempfile.TemporaryDirectory() as temporary:
        repo, package, film, complete = fixture(Path(temporary))
        output = repo / film["output"]
        winner = complete if valid else b"unrelated concurrent winner"
        def competing_writer(source, destination):
            Path(destination).write_bytes(winner)
            raise FileExistsError("simulated concurrent creation")
        with mock.patch.object(restore.os, "link", side_effect=competing_writer):
            if valid:
                result = restore.restore_film(repo, package, film)
                assert result["status"] == "verified_existing_after_race"
            else:
                try:
                    restore.restore_film(repo, package, film)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Unrelated concurrent output was accepted")
        assert output.read_bytes() == winner
        no_temporary(output)
        return {"concurrent_output_preserved": True, "verified_winner": valid}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and args.output.exists():
        raise ValueError("Preserve the previous check report; choose a new output")
    package = Path(__file__).resolve().parent
    manifest_path = package / "film-parts.json"
    manifest = restore.load_manifest(manifest_path)
    checks = []
    for film in manifest["films"]:
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            first = restore.restore_film(repo, package, film)
            output = repo / film["output"]
            observed = restore.digest(output)
            assert first["status"] == "restored" and observed == film["sha256"]
            assert output.stat().st_size == film["bytes"]
            before = output.stat().st_mtime_ns
            second = restore.restore_film(repo, package, film)
            assert second["status"] == "verified_existing" and output.stat().st_mtime_ns == before
            no_temporary(output)
            checks.append({"id": "real_roundtrip_and_skip_tier_" + film["tier"], "status": "passed",
                           "bytes": film["bytes"], "sha256": observed, "part_count": len(film["parts"]),
                           "largest_part_bytes": max(part["bytes"] for part in film["parts"]),
                           "existing_output_unchanged": True})
    for kind in ("missing_part", "corrupt_part", "truncated_part", "oversized_part", "wrong_complete_hash", "existing_unrelated_output"):
        checks.append({"id": kind, "status": "passed", **failure_case(kind)})
    checks.append({"id": "verified_existing_without_parts", "status": "passed", "result": existing_without_parts()})
    checks.append({"id": "concurrent_unrelated_output", "status": "passed", **publication_race(False)})
    checks.append({"id": "concurrent_verified_output", "status": "passed", **publication_race(True)})
    report = {"schema": "mental-world-film-restore-checks/1", "created_utc": datetime.now(timezone.utc).isoformat(),
              "status": "passed", "total": len(checks), "passed": len(checks), "checks": checks,
              "helper_sha256": restore.digest(package / "restore_films.py"), "manifest_sha256": restore.digest(manifest_path),
              "check_script_sha256": restore.digest(Path(__file__).resolve()),
              "scope": "Focused byte-restoration and no-overwrite checks. Actual supplied movie parts are round-tripped; error/race cases use small temporary fixtures. No production rendering, full regression rerun or artistic review."}
    payload = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    print(payload)


if __name__ == "__main__":
    main()
