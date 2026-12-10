"""Plan the Aster Relay image inventory before drawing or acquiring anything."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
from asset_manifest import file_sha256
from build_look_profile import build_profile
from collage_props import BLUEPRINTS, SEED, render_prop
from image_provider import ImageSession, RESULT_SCHEMA
from look_profile import load_profile

CHOICES = {"northvale": ("parchment_scrapbook", "posterize_12"),
           "voltcrate": ("war_room_telemetry", "posterize_10")}
ARTWORK = {
    1: "A small fictional express parcel, wrapped in cream textured fibre paper, deep base-colour cloth binding, tied with one asymmetric accent-colour bow",
    22: "A precarious tower of five dented courier parcels bound together with crossing straps, precarious but still standing, corrugated kraft fibre and torn tape",
    35: "Fictional adult Black dispatcher in an unbranded dark uniform and cap with a contrasting accent vest, inspecting two cream blank sheets with a worried expression, standing, shoes visible",
    50: "The repaired fictional express parcel, partially open with a beautiful folded accent-colour paper route emerging in a zigzag like an accordion, tiny brass clasp and visible stitches",
}


def prepare_profile(directory, brand):
    path = Path(directory).resolve() / brand / "look_profile.json"
    kit = HERE / "brands" / brand / "brand_kit.json"
    preset, cadence = CHOICES[brand]
    if not path.exists():
        build_profile(str(kit), output=path, look_preset=preset, cadence=cadence,
                      project_bpm=json.loads(kit.read_text())["sound"]["bpm"])
    profile = load_profile(path)
    if (profile["look_preset"], profile["cadence"]) != (preset, cadence):
        raise ValueError("Existing profile differs from this demo treatment")
    return profile


def draw(request, profile, target):
    spec = request["procedural_recipe"]
    render_prop(profile, spec["number"], spec["role"]).save(target)
    return {"path": str(target), "seed": SEED if not spec["number"] else None,
            "interpretation": spec["description"]}


def drawing_contract():
    sources = [HERE / n for n in ("collage_props.py", "demo_art.py", "procedural_objects.py")]
    sources.append(SCRIPTS / "compositor/backgrounds.py")
    return dict(id="aster-relay", version="1", description="Local registered graphic planes and tactile object drawings",
                render=draw, source_files=sources)


def rows(web=None):
    for n, role in [(0, "backdrop")] + [(i, r) for i in range(1, len(BLUEPRINTS)+1) for r in ("hero", "context")]:
        item = BLUEPRINTS[n-1][1 if role == "hero" else 2] if n else "continuous paper ground"
        label = item.replace("_", " ") + (" for " + BLUEPRINTS[n-1][0] if n else "")
        recipe = dict(number=n, role=role, description=label)
        row = dict(id=f"s{n:02d}-{role}", shot_id=f"S{n:02d}" if n else "all",
                   purpose="cutout_object" if n else "texture", subject_kind="fictional",
                   prompt=label, size=[900, 620] if n else [2048, 1152],
                   aspect="45:31" if n else "16:9", cutout_ready=bool(n), procedural_recipe=recipe)
        if role == "hero" and n in ARTWORK:
            person = n == 35
            row.update(prompt=ARTWORK[n] + ". Tactile editorial cut-paper illustration with real fibre detail. Use richly coloured surfaces, avoid grey on the subject",
                       aspect="3:4" if person else "1:1", size=[768, 1024] if person else [1024, 1024],
                       purpose="cutout_person" if person else "cutout_object",
                       subject_type="person" if person else "object")
        elif role == "hero" and n == 44 and web:
            row.update(prompt="Wikimedia Commons CC0 pile of coins", subject_kind="real",
                       web=web, cutout_ready=False)
        else:
            recipe["geometry_constraint"] = ("Camera overscan and seeded surface registration" if not n else
                "Authored silhouette and anchor registration for the " + role + " plane of " + label)
        yield row


def session(root, inputs=None):
    caps = json.loads((inputs/"capabilities.json").read_text()) if inputs else None
    return ImageSession(root, capabilities=caps, generation_enabled=bool(inputs),
                        procedural_factory=drawing_contract())


def plan_images(root, profile, inputs=None):
    web = None
    if inputs:
        web = json.loads((inputs / "source.json").read_text())
        web["path"] = str((inputs / web["path"]).resolve())
        evidence = inputs / web["metadata"].pop("evidence_file")
        web["metadata"]["rights_evidence"] = {"path": str(evidence.resolve()), "sha256": file_sha256(evidence)}
    return session(root, inputs).create_plan(list(rows(web)), look_profile=profile)


def accept(root, profile, inputs, ident, path=None, reason=None):
    request = json.loads((root / "handoffs" / (ident+".request.json")).read_text())["request"]
    result = dict(schema=RESULT_SCHEMA, request_sha256=request["request_sha256"])
    if reason:
        result.update(status="refused", reason=reason)
    else:
        result.update(path=str(Path(path).resolve()), prompt_used=request["prompt_used"],
                      extract_neutral_key=True)
    return session(root, inputs).complete_handoff(ident, result, look_profile=profile)


def summary(plan):
    return dict(status=plan["status"], total=plan["total_images"], done=plan.get("completed_images", 0),
                providers=dict(Counter((r.get("result") or {}).get("provider", r["chosen_provider"])
                                       for r in plan["images"])), substitutions=plan.get("substitutions", []))


def paths(plan):
    if plan["status"] != "complete":
        raise ValueError("Every planned image must be ready before Gate 1")
    return {(r["request"]["procedural_recipe"]["number"], r["request"]["procedural_recipe"]["role"]):
            Path(r["result"]["path"]) for r in plan["images"]}
