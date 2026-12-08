#!/usr/bin/env python3
"""Verify exact recovered publication bytes without rendering or network access.

Run in a Git checkout containing the recorded baseline, with the repository's
existing Pillow dependency. Historical inventories remain immutable; only the
old canonical comparison preview has an explicit location override. Source
archive references are recorded recovery provenance, not a fresh archive audit.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys

from PIL import Image


PREFIX = "examples/documentary-demo/completion/"
MANIFEST = PREFIX + "full-resolution-publication.json"
BASELINE = "6a6f359cb219cb28806d42c20da22cf58bfb7da4"
CANONICAL = "examples/documentary-demo/brand_comparison"


def verify(repo, output=None):
    failures, checked, images = [], {}, {}

    def require(condition, message):
        if not condition:
            failures.append(message)

    def local(relative):
        value = PurePosixPath(relative)
        if value.is_absolute() or ".." in value.parts:
            raise ValueError("Nonportable repository path: " + relative)
        path = repo.joinpath(*value.parts)
        if path.is_symlink() or not path.resolve().is_relative_to(repo):
            raise ValueError("Evidence path must be a local regular file: " + relative)
        return path

    def document(relative):
        return json.loads(local(relative).read_text())

    def check_file(row, relative=None):
        relative = relative or row["path"]
        if relative not in checked:
            path = local(relative)
            if not path.is_file():
                failures.append("Missing file: " + relative)
                return None
            data = path.read_bytes()
            checked[relative] = {
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "git_blob_sha1": hashlib.sha1(
                    ("blob " + str(len(data)) + "\0").encode() + data
                ).hexdigest(),
            }
        actual = checked[relative]
        size = row.get("size_bytes", row.get("bytes"))
        if size is not None:
            require(actual["size_bytes"] == size, "Size mismatch: " + relative)
        for key in ("sha256", "git_blob_sha1"):
            if key in row:
                require(actual[key] == row[key], key + " mismatch: " + relative)
        return actual

    def check_image(relative, expected):
        if relative not in images:
            with Image.open(local(relative)) as image:
                images[relative] = {"format": image.format, "width": image.width,
                                    "height": image.height}
                image.verify()
        require(images[relative] == expected, "Image format/dimensions mismatch: " + relative)

    manifest = document(MANIFEST)
    require(manifest["baseline_repository_commit"] == BASELINE, "Unexpected baseline")
    for row in manifest["historical_inputs_unchanged"]:
        check_file(row)
    external = document(PREFIX + "external-evidence.json")
    exact = document(PREFIX + "publication-exact-copies.json")
    preview = document(PREFIX + "preview-manifest.json")
    historical = {r["original_repository_path"]: r for r in external["external_full_records"]}
    previews = {r["path"]: r for r in preview["records"]}
    recovered = {r["path"]: r for r in manifest["recovered_records"]}
    missing = {r["path"]: r for r in manifest["unavailable_records"]}
    require(len(historical) == 57, "Historical external inventory must contain 57 paths")
    require(len(recovered) == len(manifest["recovered_records"]) == 55,
            "Recovered inventory must contain 55 distinct paths")
    require(len(missing) == 3, "Three unavailable originals must remain explicit")
    require(set(historical) == (set(recovered) - {CANONICAL + ".jpg"}) | set(missing),
            "Recovered and unavailable sets do not reconcile to the historical inventory")
    require(not set(recovered) & set(missing), "Recovered and unavailable paths overlap")
    for path, row in historical.items():
        current = recovered.get(path, missing.get(path, {}))
        require(all(current.get(k) == row[k] for k in ("sha256", "size_bytes")),
                "Historical target mismatch: " + path)
    for path in missing:
        require(not local(path).exists(), "Unavailable original has substitute bytes: " + path)

    full_sidecar = document(PREFIX + "comparison-extraction-full.json")
    for path, row in recovered.items():
        check_file(row)
        source = row["source"]
        if source["kind"] == "delivered_archive_member":
            require(source["member_sha256"] == row["sha256"] and
                    source["member_size_bytes"] == row["size_bytes"],
                    "Recorded member identity mismatch: " + path)
        else:
            require(source["sha256"] == row["sha256"] and
                    source["size_bytes"] == row["size_bytes"],
                    "Recorded standalone identity mismatch: " + path)
        if path.endswith(".png"):
            anchor = previews[historical[path]["repository_preview"]]
            require(anchor["source_sha256"] == row["sha256"], "Preview source mismatch: " + path)
            expected = {"format": "PNG", "width": anchor["source_width"],
                        "height": anchor["source_height"]}
            require(row["image"] == expected, "Current image metadata lacks its historical anchor")
            check_image(path, expected)
        elif path.endswith(".jpg"):
            anchor = full_sidecar["image"]
            require((row["sha256"], row["size_bytes"]) ==
                    (anchor["sha256"], anchor["size_bytes"]), "Full comparison identity mismatch")
            check_image(path, {"format": "JPEG", "width": anchor["size"][0],
                               "height": anchor["size"][1]})
        elif path.endswith(".json"):
            document(path)
    require(sum(r["size_bytes"] for r in recovered.values()) == 67_464_100,
            "Recovered total byte count differs")
    require(len({r["git_blob_sha1"] for r in recovered.values()}) == 54,
            "Recovered unique Git object count differs")
    require(Counter(Path(p).suffix for p in recovered) == {".png": 34, ".jpg": 1, ".json": 20},
            "Recovered format counts differ")

    require(exact["count"] == len(exact["records"]) == 62, "Expected 62 original exact copies")
    for row in exact["records"]:
        check_file(row)
    relocation = {r["historical_path"]: r["preserved_path"]
                  for r in manifest["preserved_compact_publication"]}
    require(set(relocation) == {CANONICAL + ".jpg", CANONICAL + ".json"},
            "Unexpected compact-publication relocation")
    for row in manifest["preserved_compact_publication"]:
        check_file(row, row["preserved_path"])
        original = subprocess.check_output(["git", "show", BASELINE + ":" + row["historical_path"]], cwd=repo)
        require(original == local(row["preserved_path"]).read_bytes(), "Archived compact bytes differ from baseline")
    require(preview["count"] == len(preview["records"]) == 35, "Expected 35 preserved previews")
    for row in preview["records"]:
        path = relocation.get(row["path"], row["path"])
        check_file(row, path)
        check_image(path, {"format": "JPEG", "width": row["width"], "height": row["height"]})
    for row in document(PREFIX + "preview-checks.json")["files"]:
        check_file(row, relocation.get(row["path"], row["path"]))
    historical_preview = document(PREFIX + "comparison-history.json")["repository_preview"]
    check_file(historical_preview, relocation[historical_preview["path"]])
    old_wrapper = document(relocation[CANONICAL + ".json"])
    check_file(old_wrapper["preview"], relocation[old_wrapper["preview"]["path"]])

    sidecar = manifest["additional_exact_canonical_sidecar"]
    check_file(sidecar)
    require(local(sidecar["path"]).read_bytes() == local(sidecar["byte_identical_source"]).read_bytes(),
            "Canonical full sidecar is not the original exact JSON")
    mapping = {(r["side"], r["frame"]): r for r in manifest["comparison_extraction_mapping"]}
    require(len(mapping) == 14, "Comparison requires all 14 extraction mappings")
    for pair in full_sidecar["pairs"]:
        for side, brand in (("left", "northvale"), ("right", "voltcrate")):
            source = pair[side]
            row = mapping.get((side, pair["frame"]), {})
            path = PREFIX + brand + "/frames/" + PurePosixPath(source["path"]).name
            require(row.get("published_path") == path and row.get("original_extraction_path") == source["path"],
                    "Extraction path mapping differs")
            require(all(row.get(k) == source[k] for k in ("sha256", "size_bytes", "width", "height")),
                    "Extraction identity mapping differs")
            check_file(source, path)
    for row in manifest["existing_brand_boards_unchanged"]:
        check_file(row)
        check_image(row["path"], {"format": "PNG", "width": 1800, "height": 3043})

    inventory = document(manifest["frozen_source_inventory"])
    require(inventory["count"] == len(inventory["files"]) == 167, "Expected 167 historical source entries")
    checksum = hashlib.sha256(json.dumps(inventory["files"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    require(checksum == inventory["inventory_sha256"], "Frozen inventory checksum differs")
    for row in inventory["files"]:
        check_file(row)
    require(local(manifest["frozen_source_inventory"]).read_bytes() ==
            local(manifest["frozen_source_inventory"].replace("sources-before.json", "sources-after.json")).read_bytes(),
            "Historical before/after source inventories differ")

    changed = set(subprocess.check_output(["git", "diff", "--name-only", "-z", BASELINE, "--"], cwd=repo).decode().split("\0"))
    changed.update(subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=repo).decode().split("\0"))
    changed.discard("")
    if output is not None and output.is_relative_to(repo):
        changed.add(output.relative_to(repo).as_posix())  # This run writes that audit result after verification.
    permitted = set(manifest["permitted_changed_paths"])
    require(changed == permitted, "Changed-file scope differs: " + repr(sorted(changed ^ permitted)))
    require(set(local(PREFIX + "full-resolution-changed-files.txt").read_text().splitlines()) == changed,
            "Published change list differs from the prepared tree")
    frozen_paths = {r["path"] for r in inventory["files"]}
    require(not changed & frozen_paths, "A frozen source file changed")
    new_python = sorted(p for p in changed if p.endswith(".py"))
    require(new_python == [PREFIX + "verify_full_resolution_publication.py"],
            "Only the audit verifier may be added as Python source")
    for path in changed - ({output.relative_to(repo).as_posix()} if output and output.is_relative_to(repo) else set()):
        require(local(path).is_file(), "Publication change is not a file: " + path)

    return {
        "schema": "documentary-full-resolution-local-checks/1",
        "status": "verified_with_three_declared_unavailable_originals" if not failures else "failed",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "baseline_commit": BASELINE,
        "manifest_sha256": hashlib.sha256(local(MANIFEST).read_bytes()).hexdigest(),
        "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "counts": {"historical_external_records": 57, "recovered_historical_records": 54,
                   "additional_full_comparison_images": 1, "recovered_full_records": 55,
                   "target_full_records": 58, "unavailable_originals": 3,
                   "recovered_size_bytes": 67_464_100, "unique_recovered_git_objects": 54,
                   "full_pngs": 34, "full_jpegs": 1, "exact_copies_unchanged": 62,
                   "previews_preserved": 35, "brand_boards_unchanged": 2,
                   "frozen_source_files_unchanged": 167, "added_audit_verifiers": len(new_python),
                   "changed_files": len(changed), "unique_files_hashed": len(checked)},
        "changed_paths": sorted(changed),
        "unavailable_records": manifest["unavailable_records"],
        "failure_count": len(failures), "failures": failures,
        "scope": "Local file/hash/dimension/provenance-mapping checks only. The output report is included in its prepared change list without a circular self-hash.",
        "fresh_archive_member_verification": False,
        "remote_verification_performed": False,
        "historical_803_check_suite_rerun": False,
        "render_performed": False, "visual_review_performed": False,
        "continuous_playback_performed": False, "listening_performed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    repo = args.repo.resolve()
    output = args.output.resolve() if args.output else None
    result = verify(repo, output)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 1 if result["failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
