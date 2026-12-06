#!/usr/bin/env python3
"""Bind separately recorded visual observations to existing native film evidence.

This helper does not identify objects or invent their positions. Supply a JSON
observation record made after inspecting the actual final movie's native PNGs.
Run the detached Section 15 triage afterwards for complete-pixel verification.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    project = args.project.resolve(strict=True)
    review = project / "review"
    movie = project / "film.mp4"
    base_path = review / "annotations.json"
    output = review / "section15-annotations.json"
    if output.exists():
        raise ValueError("Section 15 annotations already exist; preserve them")
    if not (review / "report.json").is_file():
        raise ValueError("Wait for the complete original Section 14 review export")
    original_hash = digest(base_path)
    movie_hash = digest(movie)
    base = json.loads(base_path.read_text())
    index = json.loads((review / "evidence/index.json").read_text())
    observations = json.loads(args.observations.read_text())
    if (base.get("schema") != "mental-world-quality-annotations/1" or
        base.get("video_sha256") != movie_hash or observations.get("movie_sha256") != movie_hash):
        raise ValueError("Base annotations and observed positions must name the current final movie")
    if (index.get("status") != "extracted_only" or
        index.get("source", {}).get("video_sha256") != movie_hash or
        index.get("source", {}).get("plan_sha256") != base.get("plan_sha256") or
        index.get("extraction", {}).get("full_resolution") is not True):
        raise ValueError("Use completed native evidence extracted from this exact movie and plan")
    if not isinstance(observations.get("inspection_method"), str) or not observations["inspection_method"].strip():
        raise ValueError("Record the actual visual inspection method")
    records = {item["frame"]: item for item in index["frames"]}
    data = deepcopy(base)
    for category in ("match_cut_anchors", "passing_motion"):
        data[category] = deepcopy(observations[category])
        for item in data[category]:
            samples = [item["outgoing"], item["incoming"]] if category == "match_cut_anchors" else item["samples"]
            for sample in samples:
                if set(sample) != {"frame", "position"}:
                    raise ValueError("Input samples contain only observed frame and native position")
                record = records[sample["frame"]]
                path = (review / "evidence" / record["file"]).resolve(strict=True)
                relative = path.relative_to(review).as_posix()
                if path.suffix.lower() != ".png" or digest(path) != record["sha256"]:
                    raise ValueError("Native extracted-frame evidence is missing or changed")
                sample["image"] = {"path": relative, "sha256": record["sha256"], "render_sha256": movie_hash}
    if digest(base_path) != original_hash or digest(movie) != movie_hash:
        raise ValueError("Original movie/annotations changed while preparing the observations")
    with output.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"output": str(output), "sha256": digest(output), "original_annotations_sha256": original_hash,
                      "movie_sha256": movie_hash, "observations_sha256": digest(args.observations),
                      "scope": "Prepared annotations; decoded-pixel and transition triage must run next"}, indent=2))


if __name__ == "__main__":
    main()
