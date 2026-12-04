#!/usr/bin/env python3
"""Find user-approved aesthetic/world assignments without replacing manual overrides."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import unicodedata
from typing import Any

DEFAULT_CATALOGUE = Path(__file__).resolve().parents[1] / "references" / "world-catalogue.json"


def normalise(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def load_catalogue(path: Path | str = DEFAULT_CATALOGUE) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("aesthetics"), list):
        raise ValueError("Catalogue must contain an aesthetics array.")
    taxonomy = data.get("worldTaxonomy", {})
    options = taxonomy.get("worldOptions") if isinstance(taxonomy, dict) else None
    if not isinstance(options, list) or any(not isinstance(x, dict) or not x.get("id") for x in options):
        raise ValueError("Catalogue requires worldTaxonomy.worldOptions with IDs.")
    valid_ids = {x["id"] for x in options}
    for item in data["aesthetics"]:
        if not isinstance(item, dict) or not isinstance(item.get("aesthetic"), str):
            raise ValueError("Every aesthetic needs an exact aesthetic name.")
        if item.get("approvedWorldId") not in valid_ids:
            raise ValueError(f"Unknown approvedWorldId for {item['aesthetic']}.")
    return data


def select(data: dict, names: list[str] | None = None, worlds: list[str] | None = None,
           search: str | None = None) -> list[dict]:
    """Exact names ORed; exact approved world IDs ORed; filter types ANDed."""
    names, worlds = names or [], worlds or []
    if any(not isinstance(x, str) or not x.strip() for x in names + worlds):
        raise ValueError("Names and world IDs cannot be blank.")
    valid_ids = {x["id"] for x in data["worldTaxonomy"]["worldOptions"]}
    unknown = sorted(set(worlds) - valid_ids)
    if unknown:
        raise ValueError(f"Unknown approved world ID(s): {', '.join(unknown)}. Use --list-worlds.")
    wanted = {normalise(x) for x in names}
    needle = normalise(search) if search is not None else None
    if search is not None and not needle:
        raise ValueError("--search cannot be blank.")
    return [r for r in data["aesthetics"]
            if (not wanted or normalise(r["aesthetic"]) in wanted)
            and (not worlds or r["approvedWorldId"] in worlds)
            and (needle is None or needle in normalise(r["aesthetic"]))]


def result_record(record: dict, raw: bool = False) -> dict:
    image = record.get("image") if isinstance(record.get("image"), dict) else {}
    urls = []
    for value in [record.get("sourceImageUrl"), image.get("sourceUrl")]:
        if isinstance(value, str) and value and value not in urls:
            urls.append(value)
    prediction = record.get("gptPrediction") if isinstance(record.get("gptPrediction"), dict) else {}
    result = {k: record.get(k) for k in ["id", "aesthetic", "approvedWorldId", "approvedWorldLabel", "category", "worlds", "source"]}
    result.update({
        "manualOverride": record.get("source") == "manual-override",
        "predictionDiffers": bool(prediction.get("predictedWorldId") and prediction["predictedWorldId"] != record.get("approvedWorldId")),
        "provenanceURLs": {"page": record.get("sourcePageUrl"), "images": urls},
        "imageAvailability": {"status": "remote_reference_url" if urls else "filename_only" if image.get("filename") else "no_reference",
                              "filename": image.get("filename"), "mimeType": image.get("mimeType"),
                              "embedded": False, "visuallyInspected": False},
        "countriesOfOrigin": record.get("countriesOfOrigin", []),
        "cultures": record.get("cultures", []),
    })
    if raw:
        result["sourceRecord"] = record
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", help="One exact aesthetic name (quote spaces).")
    parser.add_argument("--name", action="append", default=[], help="Repeat for multiple exact names.")
    parser.add_argument("--world", action="append", default=[], help="Repeat exact approvedWorldIds; never searches superseded predictions.")
    parser.add_argument("--search", help="Explicit case-insensitive substring search of aesthetic names.")
    parser.add_argument("--list-worlds", action="store_true")
    parser.add_argument("--catalogue", type=Path, default=DEFAULT_CATALOGUE)
    parser.add_argument("--raw", action="store_true", help="Include each original source record and prediction provenance.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        data = load_catalogue(args.catalogue)
        names = ([args.query] if args.query else []) + args.name
        if args.list_worlds:
            result = {"status": "ok", "worlds": data["worldTaxonomy"]["worldOptions"]}
        else:
            found = select(data, names, args.world, args.search)
            missing = [name for name in names if not any(normalise(r["aesthetic"]) == normalise(name) for r in found)]
            result = {
                "status": "ok" if found and not missing else "no_match" if not found else "partial_match",
                "catalogue": str(args.catalogue.resolve()), "exportedAt": data.get("exportedAt"),
                "filters": {"exactNames": names, "approvedWorldIds": args.world, "substring": args.search},
                "count": len(found), "unmatchedNames": missing,
                "matches": [result_record(r, args.raw) for r in found],
                "limit": "Approved user assignments control routing. Predictions and cultural metadata are provenance; URLs do not prove visual inspection or external verification.",
            }
        code = 0 if result["status"] == "ok" else 1
    except (OSError, ValueError, TypeError, KeyError) as exc:
        result, code = {"status": "error", "errors": [str(exc)]}, 2
    payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
