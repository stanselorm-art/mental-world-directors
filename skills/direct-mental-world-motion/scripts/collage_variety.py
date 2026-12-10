#!/usr/bin/env python3
"""Compare an authored scene plan against the user's previous film.

The between-film variety concept adapts references/08-creative-remix-engine.md
from 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7.
Copyright (c) 2026 Paul Dantas. MIT notice retained at
third_party/documentary-collage-motion/LICENSE. The source binding, actual scene
compilation and conservative comparison below are original integration code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from compositor.collage_transitions import SHOWPIECES
from compositor.renderer import Renderer, fingerprint

ARCHETYPES = frozenset({
    "street_diorama", "desk_flat_lay", "investigation_wall", "gallery_wall",
    "mechanism_cutaway", "living_archive", "sculptural_radar",
})
SCHEMA = "documentary-collage-staging/1"


def _read(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    value = json.loads(raw)
    json.dumps(value, allow_nan=False)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value, {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest()}


def _label(value):
    return isinstance(value, str) and value.strip() and value == value.strip()


def inventory(staging):
    """Resolve one actual scene, preserving authored—not inferred—scene labels."""
    record, source = _read(staging)
    if set(record) != {"schema", "film_id", "scene", "scene_sha256", "shots"} or record["schema"] != SCHEMA:
        raise ValueError(f"Require the exact {SCHEMA} fields")
    if not _label(record["film_id"]) or not _label(record["scene"]) or "://" in record["scene"]:
        raise ValueError("Require a film identity and actual local scene")
    scene_path = Path(source["path"]).parent / record["scene"]
    scene, scene_source = _read(scene_path)
    if scene_source["sha256"] != record["scene_sha256"]:
        raise ValueError("Scene identity changed after the asset plan was written")
    if not isinstance(scene.get("look_profile"), str):
        raise ValueError("Staging requires an actual local look profile")
    root = Path(scene_source["path"]).parent
    renderer = Renderer(scene, root)
    profile = renderer.profile
    preset = profile.get("look_preset")
    if not preset:
        raise ValueError("Choose a collage preset before comparing films")
    # New chapter dates, a palette swap or more repetitions of a finish are
    # not a new hybrid. Count the actual sequence of distinct finish changes.
    materials = []
    for item in (profile["era_split"]["chapters"] if preset == "era_split" else [{"preset": preset}]):
        if not materials or materials[-1] != item["preset"]:
            materials.append(item["preset"])
    shots = record["shots"]
    ids = [shot["id"] for shot in renderer.scene["shots"]]
    if not isinstance(shots, list) or len(shots) != len(ids):
        raise ValueError("Supply one staging record per actual shot")
    for row, shot_id in zip(shots, ids):
        if (not isinstance(row, dict) or set(row) != {"shot_id", "archetype", "action"}
                or row["shot_id"] != shot_id or row["archetype"] not in ARCHETYPES
                or not _label(row["action"])):
            raise ValueError(f"{shot_id}: require its actual ordered ID, known archetype and visible action")
    pieces = []
    for transition in renderer.scene.get("transitions", []):
        name = transition.get("execution", {}).get("name")
        if name in SHOWPIECES:
            pieces.append({"from": transition["from"], "to": transition["to"],
                           "frame": transition["cut_frame"], "execution": name})
    picture, _ = fingerprint(scene, root, 1, renderer.subframes)
    for identity in (source, scene_source):
        if hashlib.sha256(Path(identity["path"]).read_bytes()).hexdigest() != identity["sha256"]:
            raise ValueError("Staging or scene changed during comparison")
    return {"film_id": record["film_id"], "staging": source, "scene": scene_source,
            "profile_sha256": profile["_runtime"]["sha256"], "picture_fingerprint": picture,
            "finish_sequence": materials, "archetypes": sorted({row["archetype"] for row in shots}),
            "shots": shots, "showpieces": sorted({row["execution"] for row in pieces}),
            "showpiece_boundaries": pieces}


def compare(current, previous=None):
    """Count new choices, not label changes, repetitions or alternate exports."""
    now = inventory(current)
    prior = inventory(previous) if previous is not None else None
    result = {"schema": "documentary-collage-variety/1", "current": now, "previous": prior,
              "requirements": {"different_finish": True, "new_archetypes": 2, "new_showpieces": 2},
              "scope": "Authored staging and compiled choices only. Previous-film identity is supplied by the director. No shot, continuity or visual approval is inferred."}
    if prior is None:
        return {**result, "status": "unverified_previous_film_unavailable"}
    if now["film_id"] == prior["film_id"] or now["picture_fingerprint"] == prior["picture_fingerprint"]:
        return {**result, "status": "same_film_not_a_comparison"}
    archetypes = sorted(set(now["archetypes"]) - set(prior["archetypes"]))
    executions = sorted(set(now["showpieces"]) - set(prior["showpieces"]))
    changed = now["finish_sequence"] != prior["finish_sequence"]
    meets = changed and len(archetypes) >= 2 and len(executions) >= 2
    return {**result, "different_finish": changed, "new_archetypes": archetypes,
            "new_showpieces": executions, "status": "meets_planning_rule" if meets else "revise_choices"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = compare(args.current, args.previous)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
    except (ValueError, TypeError, OSError, KeyError) as error:
        parser.error(str(error))
    print(result["status"])
    return 0 if result["status"] == "meets_planning_rule" else 1


if __name__ == "__main__":
    raise SystemExit(main())
