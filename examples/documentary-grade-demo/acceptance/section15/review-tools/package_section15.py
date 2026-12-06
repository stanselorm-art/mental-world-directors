#!/usr/bin/env python3
"""Copy separate Section 15 evidence into a new directory; preserve Section 14.

Example after the Section 14 commit:
  python package_section15.py --destination REPO/examples/documentary-grade-demo/acceptance/section15
Reports retain their original bytes and provenance paths. Relative annotation
dependencies are copied so checks can be rerun using the adjacent Section 14 movie.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tempfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    destination = args.destination.resolve()
    if destination.exists():
        raise ValueError("Refusing to alter an existing destination: " + str(destination))
    for tier in ("tier-a", "tier-b"):
        if destination.is_relative_to(source / tier):
            raise ValueError("The destination must remain separate from original tier evidence")
    inventory, preserved, movies = {}, {}, []

    def add(path, relative, expected=None):
        path = Path(path).resolve(strict=True)
        relative = Path(relative)
        if relative.is_absolute() or ".." in relative.parts or not path.is_file():
            raise ValueError("Invalid artifact path")
        actual = digest(path)
        if expected is not None and actual != expected:
            raise ValueError("Stale source artifact: " + str(path))
        record = {"path": relative.as_posix(), "sha256": actual,
                  "bytes": path.stat().st_size, "original_path": str(path)}
        prior = inventory.setdefault(record["path"], record)
        if prior != record:
            raise ValueError("Conflicting artifact destination: " + record["path"])

    summary_path = source / "section15-final-verification.json"
    summary = read(summary_path)
    add(source / "SECTION15_ACCEPTANCE.md", "README.md")
    add(summary_path, summary_path.name)
    for name in ("record_section15_observations.py", "prepare_section15_annotations.py", "package_section15.py"):
        add(source / name, Path("review-tools") / name)

    for result in summary["tiers"]:
        tier = "tier-" + result["tier"].lower()
        project = source / tier
        review = (project / "review").resolve()
        movie = project / "film.mp4"
        preserved[movie] = result["movie"]["sha256"]
        movies.append({"tier": result["tier"], "path": "../" + tier + "/film.mp4",
                       "sha256": result["movie"]["sha256"], "retention": "Existing Section 14 artifact; not copied or modified"})
        report_path = source / (tier + "-section15-triage.json")
        report = read(report_path)
        boundary_path = source / (tier + "-section15-boundary-review.json")
        boundary = read(boundary_path)
        if (report["status"] != "triage_only" or report["quality_pass"] is not None or
                report["source"]["video_sha256"] != preserved[movie] or
                report["decode"]["decoded_frames"] != 349 or
                report["decode"]["transition_frame_images_verified"] != 7 or
                report["decode"]["every_pts_checked"] is not True or
                dict(Counter(w["code"] for w in report["warnings"])) != result["warnings_by_code"]):
            raise ValueError("The completed Section 15 report no longer matches the reviewed packet")
        add(report_path, report_path.name, result["triage"]["sha256"])
        add(boundary_path, boundary_path.name, result["visual_boundary_review"]["sha256"])
        observation_path = source / (tier + "-section15-observations.json")
        observations = read(observation_path)
        if observations["movie_sha256"] != preserved[movie]:
            raise ValueError("Observed positions refer to a different movie")
        add(observation_path, observation_path.name)
        add(review / "section15-annotations.json", Path(tier) / "review/section15-annotations.json", report["annotations"]["sha256"])
        for name, expected in boundary["original_review_artifacts_sha256"].items():
            preserved[review / name] = expected
        preserved[project / "shot-ledger.json"] = report["source"]["manifest_sha256"]
        add(review / "evidence/index.json", Path(tier) / "review/evidence/index.json", boundary["native_evidence_index"]["sha256"])
        for artifact in report["annotations"]["artifacts"]:
            path = Path(artifact["path"]).resolve(strict=True)
            relative = path.relative_to(review)
            add(path, Path(tier) / "review" / relative, artifact["sha256"])
        for item in boundary["boundaries"]:
            for sample in item["samples"]:
                if sample["render_sha256"] != preserved[movie]:
                    raise ValueError("Boundary sample belongs to another movie")
                path = Path(sample["path"]).resolve(strict=True)
                add(path, Path(tier) / "review" / path.relative_to(review), sample["sha256"])
        sidecar = Path(report["sidecar"])
        if sidecar.is_absolute() or ".." in sidecar.parts:
            raise ValueError("Report sidecar must remain inside the source packet")
        for artifact in report["files"]:
            relative = sidecar / artifact["path"]
            add(source / relative, relative, artifact["sha256"])

    section14_manifest = destination.parent / "section14-artifacts.json"
    if section14_manifest.is_file():
        preserved[section14_manifest] = digest(section14_manifest)

    def verify_preserved():
        for path, expected in preserved.items():
            if digest(path) != expected:
                raise ValueError("Original Section 14 evidence changed: " + str(path))

    verify_preserved()
    files = sorted(inventory.values(), key=lambda x: x["path"])
    total_bytes = sum(item["bytes"] for item in files)
    if args.dry_run:
        print(json.dumps({"status": "dry_run_valid", "files": len(files), "bytes": total_bytes,
                          "destination": str(destination), "original_files_verified": len(preserved)}, indent=2))
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="section15-package-", dir=destination.parent))
    try:
        for item in files:
            target = staging / item["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(item["original_path"], target)
            if digest(target) != item["sha256"]:
                raise ValueError("Copied artifact failed its hash check: " + item["path"])
        verify_preserved()
        manifest = {
            "schema": "mental-world-section15-artifacts/1",
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "scope": "Exact separate Section 15 evidence copies; no existing Section 14 artifact or claim is rewritten. This inventory excludes itself.",
            "movies": movies, "files": files, "total_bytes": total_bytes,
            "preserved_originals": [{"path": str(p), "sha256": h, "unchanged": True}
                                    for p, h in sorted(preserved.items())],
            "portability": "Reports keep original provenance paths. Relative annotation dependencies and all 12 reviewed boundary PNGs per tier are retained. Movies/shot ledgers are supplied by adjacent Section 14 evidence.",
            "quality_pass": None,
        }
        (staging / "section15-artifacts.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if destination.exists():
            raise ValueError("The destination appeared during copying; preserving it")
        staging.rename(destination)
    except BaseException:
        if staging.exists():
            shutil.rmtree(staging)
        raise
    print(json.dumps({"status": "copied_separately", "destination": str(destination),
                      "files": len(files), "bytes": total_bytes,
                      "manifest_sha256": digest(destination / "section15-artifacts.json"),
                      "original_files_unchanged": len(preserved)}, indent=2))


if __name__ == "__main__":
    main()
