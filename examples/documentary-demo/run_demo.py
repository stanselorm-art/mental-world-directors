#!/usr/bin/env python3
"""Run the complete original film through the real documentary pipeline.

Each brand is a separate project with a shared script and unpadded narration.
Normal pipeline approval gates remain intact. --authorize-fictional-demo is
explicit execution permission for this fixture, never a visual/listening pass.
Use run_offline.py for inherited Linux network denial during the entire run.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MOTION = ROOT / "skills/direct-mental-world-motion"
FLYER = ROOT / "skills/design-mental-world-flyers"
sys.path.insert(0, str(MOTION / "scripts"))
from documentary_pipeline import Pipeline, StageResult, STAGES, BUILTIN_HANDLERS, read_json, file_hash
from look_profile import load_profile


def copy(ctx, source, name):
    source = ctx.track(source)
    destination = ctx.output(name)
    shutil.copyfile(source, destination)
    return destination


def demo_brief(ctx):
    value = read_json(ctx.input("brief"))
    kit = read_json(ctx.input("kit"))
    value.update(schema="documentary-brief/1", topic=value["title"], style_mode="documentary",
                 bpm=kit["sound"]["bpm"], target_seconds=60.13,
                 duration_status="authoring_target_not_measured_audio")
    return StageResult({"brief": ctx.write_json("brief.json", value)},
                       metadata={"factual": False, "subject": "Aster Relay", "creator_brand": ctx.options["brand"]})


def demo_research(ctx):
    sources = copy(ctx, ctx.input("sources"), "research/sources.md")
    script = ctx.input("script")
    claims = {"schema": "documentary-research/1", "factual": False, "unverified_claims": [],
              "source_pack_sha256": file_hash(sources), "script_sha256": file_hash(script),
              "claims": [{"id": "fictional-story", "claim": "The supplied original story and its explicit visual assumptions are fictional.",
                          "source": "research/sources.md and the exact original script", "confidence": "fictional"}],
              "scope": "No real company history or externally verified statistics are claimed."}
    return StageResult({"sources": sources, "claims": ctx.write_json("research/claims.json", claims)})


def demo_voice(ctx):
    from demo_audio import prepare_voice
    for source in (HERE / "assets/voice/narration.flac", HERE / "assets/voice/timing.json",
                   HERE / "notices/FLITE-DEBIAN-COPYRIGHT.txt", HERE / "script.txt"):
        ctx.track(source)
    result = prepare_voice(ctx.output("voice"))
    timing = ctx.write_json("synthetic-timing.json", result["timing"])
    measurement = ctx.write_json("voice-measurement.json", result["narration"])
    return StageResult({"voice": result["voice_path"], "alignment": timing, "measurement": measurement,
                        "provenance": result["report_path"], **ctx.collect(ctx.output("voice"), "voice_evidence")},
                       metadata={"timing_basis": "synthetic_timing", "performance": "stock_local_synthetic_voice", "listening_review": "not_performed"})


def demo_timing(ctx):
    from demo_plan import build_demo_plan
    voice = ctx.artifact("voice", "voice")
    alignment = read_json(ctx.artifact("voice", "alignment"))
    profile = load_profile(ctx.artifact("brand_look", "look_profile"))
    plan, timing = build_demo_plan({"voice_path": voice, "timing": alignment}, bpm=profile["sound"]["bpm"])
    return StageResult({"timing": ctx.write_json("timing-plan.json", timing),
                        "plan": ctx.write_json("demo-plan.json", plan),
                        "alignment": ctx.artifact("voice", "alignment")},
                       metadata={"shot_count": plan["shot_count"], "total_frames": plan["total_frames"],
                                 "unpadded_narration_seconds": 60.13, "timing_basis": "synthetic_timing"})


def demo_assets(ctx):
    from demo_art import BLUEPRINTS
    plan = read_json(ctx.artifact("timing", "plan"))
    request = copy(ctx, ctx.input("request"), "assets/REQUEST.md")
    rows = [{"shot_id": shot["id"], "user_assets": [],
             "procedural": [blueprint[1], blueprint[2], blueprint[3], "profile material", "atmosphere"],
             "source": "Original fictional geometric illustration authored in demo_art.py; no historical photograph or geographic fact implied",
             "meaning": blueprint[4]} for shot, blueprint in zip(plan["shots"], BLUEPRINTS)]
    return StageResult({"request": request, "asset_plan": ctx.write_json("asset-plan.json", {"schema": "documentary-asset-plan/1", "shots": rows})},
                       metadata={"missing_assets": [], "user_assets": False, "procedural_tableaux": 50})


def demo_ledger(ctx):
    from demo_art import build_scene
    from demo_plan import build_manifests
    plan = read_json(ctx.artifact("timing", "plan"))
    timing = read_json(ctx.artifact("timing", "timing"))
    profile = ctx.artifact("brand_look", "look_profile")
    directory = ctx.output("art")
    scene, records, assets = build_scene(plan, profile, directory)
    ledger, choreography, directed, validation = build_manifests(plan, timing, scene, records, asset_root=directory)
    return StageResult({"scene": directory / "scene.json", "art_direction": directory / "art-direction.json",
                        "procedural_assets": directory / "procedural-assets.json",
                        "ledger": ctx.write_json("shot-ledger.json", ledger),
                        "choreography": ctx.write_json("choreography.json", choreography),
                        "directed_timing": ctx.write_json("directed-timing.json", directed),
                        "validation": ctx.write_json("plan-validation.json", validation),
                        **ctx.collect(directory / "props", "prop")},
                       metadata={"scope": "Actual copy and authored geometry pass structural gates; final visual review remains separate."})


def demo_sound(ctx):
    from demo_audio import build_sound
    plan = read_json(ctx.artifact("timing", "plan"))
    scene = read_json(ctx.artifact("ledger", "scene"))
    records = read_json(ctx.artifact("ledger", "art_direction"))
    plan["voice_path"] = str(ctx.artifact("voice", "voice"))
    plan["scene"] = scene
    plan["art_direction"] = records
    result = build_sound(plan, ctx.artifact("brand_look", "look_profile"), ctx.output("sound"))
    return StageResult({"master": result["master_path"], "mix_report": result["mix_report_path"],
                        "score_report": result["score_report_path"], "sfx_report": result["sfx_report_path"],
                        **result["stems"], **ctx.collect(ctx.output("sound"), "sound_evidence")},
                       metadata={"profile_driven": True, "listening_review": "not_performed", "scope": "Measured mix and complete cue/score provenance; no automatic performance rating."})


def demo_deliver(ctx):
    # This import is deliberately local to delivery. Planning, film rendering
    # and sound use the motion skill; packaging uses its flyer companion.
    sys.path.insert(0, str(FLYER / "scripts"))
    from make_thumbnail import build_package
    from demo_art import prop
    profile_path = ctx.artifact("brand_look", "look_profile")
    profile = load_profile(profile_path)
    hero = ctx.output("packaging-hero.png")
    prop("parcel", profile, variant=0, cutout=True).save(hero)
    brief = {"concepts": [
        {"id": "hidden-cost", "headline": "THE HIDDEN COST", "proposition": "The hidden cost behind a simple delivery promise", "composition": "hero_right"},
        {"id": "broken-promise", "headline": "ONE BROKEN PROMISE", "proposition": "One missed promise can undermine the whole company", "composition": "hero_left"},
        {"id": "success-hides", "headline": "WHAT SUCCESS HIDES", "proposition": "A successful-looking metric conceals customer harm", "composition": "hero_center"}],
        "recommended_concept": "hidden-cost",
        "hero": {"path": str(hero), "sha256": file_hash(hero), "source": "original_procedural", "rights": "Original project artwork", "kind": "object", "visible_text": []},
        "flyer": {"title": "The Promise of Tomorrow", "subtitle": "A fictional documentary about the price of a promise.", "footer": "ASTER RELAY / FICTIONAL STORY"}}
    ctx.write_json("packaging-brief.json", brief)
    package_root = ctx.output("packaging")
    packaging = build_package(brief, profile_path, package_root, motion_skill=MOTION)
    files = []
    for stage in STAGES[:-1]:
        for role, record in ctx._pipeline.state["stages"][stage]["artifacts"].items():
            files.append({"stage": stage, "role": role, **record})
    delivery = {"schema": "documentary-demo-delivery/1", "files": files, "packaging": packaging,
                "approval_records": {name: ctx._pipeline.state["stages"][name].get("approval") for name in ("brand_look", "script", "styleframes")},
                "review": ctx._pipeline.state["stages"]["review"]["metadata"],
                "notice": "Executed fictional-demo authorization does not assert prior brand-board, script or style-frame visual approval. Artistic and listening limits remain in the review."}
    return StageResult({"manifest": ctx.write_json("delivery-manifest.json", delivery),
                        "thumbnail": package_root / packaging["outputs"]["thumbnail"],
                        "thumbnail_preview": package_root / packaging["outputs"]["thumbnail_preview"],
                        "flyer": package_root / packaging["outputs"]["flyer"],
                        "flyer_source": package_root / packaging["outputs"]["flyer_source"],
                        "packaging_report": package_root / "package-report.json",
                        **ctx.collect(ctx.workdir, "delivery_file")},
                       metadata={"scope": "Finished film, stems, project, research, brand board and complete packaging with bound technical evidence; inspect unresolved rubric limitations."})


HANDLERS = {"demo_brief": demo_brief, "demo_research": demo_research, "demo_voice": demo_voice,
            "demo_timing": demo_timing, "demo_assets": demo_assets, "demo_ledger": demo_ledger,
            "demo_sound": demo_sound, "demo_deliver": demo_deliver}


def config_for(brand, *, workers=1, rubric=None, annotations=None):
    if brand not in ("northvale", "voltcrate"):
        raise ValueError("Choose one of the two original fictional fixture kits")
    sources = sorted(str(path) for path in (MOTION / "scripts").rglob("*.py"))
    sources += [str(HERE / name) for name in ("demo_art.py", "demo_plan.py", "demo_audio.py")]
    stages = {
        "brief": {"handler": "demo_brief", "inputs": {"brief": str(HERE / "brief.json"), "kit": str(HERE / "brands" / brand / "brand_kit.json")}, "options": {"brand": brand}},
        "brand_look": {"inputs": {"kit": str(HERE / "brands" / brand / "brand_kit.json")}},
        "research": {"handler": "demo_research", "inputs": {"sources": str(HERE / "research/sources.md"), "script": str(HERE / "script.txt")}},
        "script": {"inputs": {"script": str(HERE / "script.txt")}},
        "voice": {"handler": "demo_voice"}, "timing": {"handler": "demo_timing"},
        "assets": {"handler": "demo_assets", "inputs": {"request": str(HERE / "assets/REQUEST.md")}},
        "ledger": {"handler": "demo_ledger"},
        "styleframes": {"options": {"frames": [20, 204, 240, 638, 810, 1000, 1427]}},
        "sequence": {"options": {"start_frame": 127, "duration_seconds": 12, "time_limit_seconds": 45, "chunk_frames": 12, "workers": workers}},
        "render": {"options": {"time_limit_seconds": 45, "chunk_frames": 24, "workers": workers}},
        "sound": {"handler": "demo_sound"}, "finish": {},
        "review": {"options": {"timeout": 600}, "inputs": {}},
        "deliver": {"handler": "demo_deliver", "source_files": sorted(str(path) for path in (FLYER / "scripts").glob("*.py"))}}
    if rubric: stages["review"]["inputs"]["rubric"] = str(Path(rubric).resolve())
    if annotations: stages["review"]["inputs"]["annotations"] = str(Path(annotations).resolve())
    return {"schema": "documentary-pipeline/1", "purpose": "fictional_demo", "options": {"brand": brand}, "source_files": sources, "stages": stages}


def run(brand, output, *, workers=1, until=None, one_pass=False, authorization=None, rubric=None, annotations=None):
    pipeline = Pipeline(output, config_for(brand, workers=workers, rubric=rubric, annotations=annotations),
                        handlers=HANDLERS, execution_authorization=authorization)
    while True:
        state = pipeline.run(until=until)
        active = state.get("next_stage")
        row = state["stages"].get(active, {}) if active else {}
        print(json.dumps({"brand": brand, "status": state["status"], "next_stage": active,
                          "progress": row.get("progress"), "revision": state["revision"], "project_state": str(pipeline.state_path)}), flush=True)
        if state["status"] != "incomplete" or one_pass:
            return state


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brand", required=True, choices=("northvale", "voltcrate"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--until", choices=STAGES)
    parser.add_argument("--one-pass", action="store_true")
    parser.add_argument("--authorize-fictional-demo", action="store_true", help="Record explicit execution permission for this fixture, without fabricating prior visual approval")
    parser.add_argument("--rubric", type=Path)
    parser.add_argument("--annotations", type=Path)
    args = parser.parse_args(argv)
    authorization = {"scope": "fictional_demo_execution", "actor": "user",
                     "statement": "Run the same original fictional documentary with both specified brand kits; continue, finish everything and commit."} if args.authorize_fictional_demo else None
    state = run(args.brand, args.out, workers=args.workers, until=args.until, one_pass=args.one_pass,
                authorization=authorization, rubric=args.rubric, annotations=args.annotations)
    return 0 if state["status"] in {"complete", "stopped"} else 75


if __name__ == "__main__":
    raise SystemExit(main())
