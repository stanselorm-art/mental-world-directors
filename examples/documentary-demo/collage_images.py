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
from collage_props import BLUEPRINTS, save_prop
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


def drawing_contract():
    sources = [HERE / n for n in ("collage_props.py", "demo_art.py", "procedural_objects.py")]
    sources.extend(SCRIPTS / n for n in ("compositor/backgrounds.py", "collage_cutouts.py",
                                          "prepare_cutouts.py", "asset_manifest.py",
                                          "compositor/collage_looks.py", "compositor/finishing.py"))
    return dict(id="aster-relay", version="2", description="Local registered graphic planes and tactile object drawings",
                render=save_prop, source_files=sources)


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
        elif n == 8 and role == "context" and not web:
            row.update(purpose="diorama_plate", cutout_ready=False,
                       prompt="Fictional market miniature after separating the bicycles with split25d")
        elif not n:
            row.update(prompt="Macro texture covering the entire frame in the exact brand BASE colour. Dark and nearly uniform. Very subtle fine fibres, no deckled borders, cuts, items or decoration")
        else:
            row["prompt"] = SUBJECTS[item] + ". A distinct fictional paper model for this story beat: " + BLUEPRINTS[n-1][4]
        yield row


SUBJECTS = {
    "warehouse": "Miniature parcel depot with loading dock",
    "parcel": "One express parcel wrapped with contrasting string",
    "route": "Folded miniature road map with a curving highlighted route between pins",
    "clock": "Analog desk clock with plain ticks, hands and a clean blank dial",
    "ticket": "Perforated blank delivery ticket with one circular punch",
    "market": "Small market stall with a striped awning and fruit crates",
    "parcel_stack": "Tower of differently sized tied parcels",
    "ledger": "Open ruled bookkeeping ledger with a ribbon bookmark and blank rows",
    "bicycle": "Complete courier bicycle with a parcel on its rear rack",
    "handshake": "Two jacketed forearms clasping hands in agreement",
    "people": "Small group of fictional adult Black customers in cut-paper profile",
    "checklist": "Clipboard with check marks down the side and blank spaces",
    "shelf": "Sorting shelf containing rows of envelopes and ledgers",
    "districts": "Scale-model district plan of interlocking neighbourhood tiles",
    "dashboard": "Small instrument panel with an analog status gauge and rising bars",
    "stamp": "Rubber office stamp with a bright rounded handle on a contrasting pad",
    "envelope": "Opened business envelope with a blank slip inside",
    "rain": "Dark thundercloud with a fringe of oversized raindrops",
    "bridge": "Miniature single-span truss bridge crossing a sliver of water",
    "barrier": "Striped temporary road closure barricade with warning light",
    "notice": "Blank folded public notice pinned to a cork board",
    "coins": "A small heap of abstract circular paper tokens",
}


def session(root, inputs=None):
    caps = json.loads((inputs/"capabilities.json").read_text()) if inputs else None
    return ImageSession(root, capabilities=caps, generation_enabled=bool(inputs),
                        procedural_factory=drawing_contract())


def sheet_rows(requests):
    """Group nine distinct cutouts on one square source, keeping a row per plate."""
    pending = [r for r in requests if r["subject_kind"] == "fictional" and r["cutout_ready"]]
    for offset in range(0, len(pending), 9):
        group = pending[offset:offset+9]
        if len(group) != 9:
            continue  # Individual prompts remain intact for any partial final batch.
        lines = []
        for i, r in enumerate(group):
            recipe = r["procedural_recipe"]
            n, role = recipe["number"], recipe["role"]
            motif = BLUEPRINTS[n-1][1 if role == "hero" else 2]
            description = ARTWORK[n] if role == "hero" and n in ARTWORK else SUBJECTS[motif]
            lines.append(f"Row {i//3+1} column {i%3+1} — {description}")
        prompt = ("A themed collection of delivery-service miniatures. Read in order. " +
                  ". ".join(lines) + ". Use distinct angles, poses, construction and details "
                  "even for objects of the same family. All people are invented adult paper dolls.")
        for i, r in enumerate(group):
            r.update(purpose="cutout_sheet", prompt=prompt, aspect="1:1", size=[900, 900])
            r["procedural_recipe"]["sheet"] = dict(index=offset//9+1, cell=i)
    return requests


def plan_images(root, profile, inputs=None, *, sheets=False):
    web = None
    if inputs:
        web = json.loads((inputs / "source.json").read_text())
        web["path"] = str((inputs / web["path"]).resolve())
        evidence = inputs / web["metadata"].pop("evidence_file")
        web["metadata"]["rights_evidence"] = {"path": str(evidence.resolve()), "sha256": file_sha256(evidence)}
    requests = list(rows(web))
    if sheets:
        if not inputs:
            raise ValueError("Generated cutout sheets need mixed inputs")
        sheet_rows(requests)
    return session(root, inputs).create_plan(requests, look_profile=profile)


def accept(root, profile, inputs, ident, path=None, reason=None):
    request = json.loads((root / "handoffs" / (ident+".request.json")).read_text())["request"]
    result = dict(schema=RESULT_SCHEMA, request_sha256=request["request_sha256"])
    if reason:
        result.update(status="refused", reason=reason)
    else:
        result.update(path=str(Path(path).resolve()), prompt_used=request["prompt_used"],
                      extract_neutral_key=request["cutout_ready"])
        if request["purpose"] == "cutout_sheet":
            # Only explicitly inspected source bytes can inherit these repair masks.
            key = file_sha256(path)
            cell = request["procedural_recipe"]["sheet"]["cell"]
            repairs = json.loads((HERE / "voltcrate-masks.json").read_text(encoding="utf8"))
            local = inputs / "opacity-masks.json"
            if local.is_file():
                repairs.update(json.loads(local.read_text(encoding="utf8")))
            polygons = repairs.get(key, {}).get(str(cell))
            if polygons:
                result["opacity_repair"] = dict(source_sha256=key, cell=cell, polygons=polygons)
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


def accept_sheet(root, profile, inputs, index, path):
    """Complete a grid one cutout at a time, including after interruption."""
    # Reconcile a journal write that may have preceded an interrupted plan save.
    plan = session(root, inputs).run_plan(look_profile=profile)
    group = [r for r in plan["images"] if r["procedural_recipe"].get("sheet", {}).get("index") == index]
    cells = [r["procedural_recipe"]["sheet"]["cell"] for r in group]
    if (cells != list(range(9)) or len({r["request"]["prompt_used"] for r in group}) != 1
            or any(r["purpose"] != "cutout_sheet" for r in group)):
        raise ValueError("Expected nine cells with one planned prompt in row-major order")
    digest = file_sha256(path)
    for r in group:
        if r["status"] == "done":
            previous = r["result"]["provenance"]
            if (previous["provider_kind"] in {"host","connector","local_model"}
                    and previous["original"]["sha256"] != digest):
                raise ValueError("A different original was already registered for this sheet")
        elif r["status"] != "awaiting_external_result":
            raise ValueError("Run images before accepting a sheet")
    for r in group:
        if r["status"] == "awaiting_external_result":
            accept(root, profile, inputs, r["id"], path)
