#!/usr/bin/env python3
# Adapted from 99phx/documentary-collage-motion at c2c32f4 (MIT, Paul Dantas)
# skills/documentary-collage-motion/references/07-production-playbook-and-gotchas.md
"""Build source-bound review evidence for the two documentary collage demos.

Run gate1 before animation, gate2 before encoding and gate3 on film.mp4.
The compact screening contains every reduced checker, preflight, progression,
overview and showpiece sheet. A screening opinion is never a native review.
Use native for the additional full boundary inspection package.

The gate topics and motion measurements derive from Paul Dantas's MIT work in
99phx/documentary-collage-motion, c2c32f4f26680fad736008cfea066403c24473c7,
agents/collage-qa-reviewer.md and skills/documentary-collage-motion/scripts/
audit_motion.py. See third_party/documentary-collage-motion/LICENSE.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "skills/direct-mental-world-motion/scripts"
for directory in (HERE, SCRIPTS):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import audit_motion
import collage_gate2
import collage_gate3
import collage_review
from compositor.cadence import Cadence
from compositor.profile_skin import profile_evidence
import extract_review_evidence as native
from gate1_sheet import (SCHEMA, INPUT_SCHEMA, Sources, OutputStage, alpha_measurements,
                         checker_colours, checker_image, digest, make_sheets, read_json,
                         record_image, write_json, checked_hash)
from image_provider import ImageSession, PLAN_SCHEMA, PROVENANCE_SCHEMA, _digest
from look_profile import load_profile
from media_tools import resolve_tool, tool_command


def utc():
    return datetime.now(timezone.utc).isoformat()


def inputs(root):
    """Read a finished plan without changing its state or requiring a factory."""
    src = Sources()
    plan = read_json(src.add("image_plan", root / "image_plan.json"))
    if (plan.get("schema") != PLAN_SCHEMA or plan.get("status") != "complete"
            or plan["state_sha256"] != _digest({k: v for k, v in plan.items() if k != "state_sha256"})
            or not plan["images"] or plan["total_images"] != len(plan["images"])
            or plan["completed_images"] != len(plan["images"])):
        raise ValueError("Complete and verify every image in image_plan.json before review")
    profile_ref = plan["look_profile"]
    profile = load_profile(src.add("look_profile", profile_ref["path"], profile_ref["sha256"]))
    for name, sha in profile_evidence(profile)["assets"].items():
        src.add("profile_asset", name, sha)
    journal = read_json(src.add("provenance", root / "provenance.json"))
    credits = src.add("image_credits", root / "CREDITS.md")
    rows = {record["asset_id"]: record for record in journal["images"]}
    if (journal["schema"] != PROVENANCE_SCHEMA or len(rows) != len(journal["images"])
            or len(rows) != len(plan["images"]) or set(rows) != {r["id"] for r in plan["images"]}
            or credits.read_bytes() != ImageSession._credit_bytes(journal)):
        raise ValueError("Check image credits, provenance and inventory against the plan")
    for row in plan["images"]:
        record = rows[row["id"]]
        if (row["status"] != "done" or record != row["result"]["provenance"]
                or record["request_sha256"] != row["request"]["request_sha256"]
                or record["look_profile_sha256"] != profile_ref["sha256"]):
            raise ValueError("Image or profile differs from its planned provenance")
        for key in ("original", "output"):
            ref = record[key]
            path = src.add(key, ref["path"], ref["sha256"])
            if key == "output" and path != (root / row["out_path"]).resolve():
                raise ValueError("Prepared plate differs from its planned destination")
        for key in ("rights_evidence", "release_evidence"):
            ref = record.get("rights", {}).get(key)
            if ref:
                src.add(key, ref["path"], ref["sha256"])
    for module in ("gate1_sheet.py", "image_provider.py", "collage_gate2.py", "collage_gate3.py",
                   "audit_motion.py", "compositor/cadence.py"):
        src.add("dependency", SCRIPTS / module)
    src.add("generator_code", __file__)
    return plan, profile, src


def publish(stage, gate, sources, coverage, images, metadata, scope, local_sources):
    manifest = {"schema": SCHEMA, "gate": gate, "status": "generated_review_required",
                "created_utc": utc(), "scope": scope, "sources": sources.values() + [
                    {"role": role, "path": name, "sha256": digest(stage.path / name)}
                    for role, name in local_sources.items()],
                "coverage": coverage, "images": images, "metadata": metadata}
    write_json(stage.path / "evidence.json", manifest)
    sources.verify()
    stage.publish()
    collage_review.build_inventory(stage.output / "evidence.json", stage.output / "inventory.json")
    return manifest


def gate1(root):
    """Use the exact image-provider rights ledger for project-generated artwork."""
    root = Path(root).resolve()
    plan, profile, sources = inputs(root)
    stage = OutputStage(root / "gate1")
    colours = checker_colours(profile)
    assets, native_rows, coverage, warnings = [], [], [], []
    try:
        for index, row in enumerate(plan["images"], 1):
            aid = row["id"]
            original = row["result"]["provenance"]
            image_ref = original["output"]
            with Image.open(image_ref["path"]) as opened:
                if (opened.format != "PNG" or opened.n_frames != 1
                        or list(opened.size) != row["request"]["size"]):
                    raise ValueError(f"{aid} needs the exact single planned PNG")
                picture = opened.convert("RGBA")
            stats = alpha_measurements(picture)
            assets.append({"id": aid, **image_ref, "alpha": stats, "provider": original["provider"],
                           "kind": row["purpose"], "request_sha256": row["request"]["request_sha256"]})
            if not stats["support_bbox"] or stats["rectangular_support"] or not stats["transparent_pixels"]:
                warnings.append({"asset": aid, "reason": "Inspect empty or rectangular support against the intended plate."})
            pair = {"id": aid}
            for variant in ("light", "dark"):
                ident = f"asset-{index:03}-{variant}"
                canvas = checker_image(picture.size, colours[variant]).convert("RGBA")
                canvas.alpha_composite(picture)
                native_rows.append(record_image(stage.path, f"native/{ident}.png", canvas.convert("RGB"),
                    ident, "asset_checker", "native", [], asset_id=aid, variant=variant, label=f"{aid} · {variant}"))
                pair[variant + "_image_id"] = ident
            coverage.append(pair)
        sheets, _ = make_sheets(stage.path, native_rows, profile, columns=6, rows_per_page=6,
                                tile_width=240, tile_height=186, prefix="checker")
        write_json(stage.path / "asset_inventory.json", {"schema": INPUT_SCHEMA, "assets": assets,
                   "plan_sha256": digest(root / "image_plan.json")})
        return publish(stage, "gate1", sources, {"assets": coverage}, native_rows + sheets,
                       {"warnings": warnings, "inspection": "unperformed", "asset_count": len(assets)},
                       "All completed demo plates on light and dark checkerboards. Inspect intentional opaque backgrounds and photographic prints separately from cutouts.",
                       {"asset_inventory": "asset_inventory.json"})
    finally:
        stage.close()


def ledger(plan, scenes):
    """Translate the real demo clock into the native extraction contract."""
    clock = scenes["cadence_clock"]
    shots = plan["shots"]
    if (clock.fps != Fraction(str(plan["fps"])) or clock.total_frames != plan["total_frames"]
            or clock.cuts != tuple(shot["start_frame"] for shot in shots)
            or len(scenes["transitions"]) != len(shots) - 1):
        raise ValueError("Demo scene cadence or transitions disagree with the shot ledger")
    if "ledger" in scenes:
        directed = scenes["ledger"]
        if ([(row["id"], row["start_frame"], row["end_frame"]) for row in directed["shots"]]
                != [(row["id"], row["start_frame"], row["end_frame"]) for row in shots]):
            raise ValueError("The directed ledger must describe the same shots as the render")
        return {**directed, "clock": clock.describe()}
    keys = ("id", "from", "to", "start_frame", "cut_frame", "end_frame", "execution", "handoff")
    boundaries = [{**{k: t[k] for k in keys if t.get(k) is not None}, "operation": t["type"]}
                  for t in scenes["transitions"]]
    return {"schema": "mental-world-shot-design/1", "expected_shots": plan.get("shot_count", len(shots)),
            "shots": shots, "boundaries": boundaries, "fps": str(clock.fps), "total_frames": clock.total_frames,
            "width": plan["width"], "height": plan["height"], "clock": clock.describe(),
            "scope": "Extraction ledger using the demo's authored intervals. Design approval is separate."}


def gate2(root, plan, scenes, *, render=None):
    """Use the film renderer at delivery size and include both seam mechanisms."""
    root = Path(root).resolve()
    _, profile, sources = inputs(root)
    if render is None:
        from collage_story import render_frame as render
    for code in [HERE / name for name in ("collage_story.py", "demo_art.py", "demo_plan.py")
                 if (HERE / name).is_file()] + sorted((SCRIPTS / "compositor").glob("*.py")):
        sources.add("renderer_code", code)
    scene = ledger(plan, scenes)
    stage = OutputStage(root / "gate2")
    try:
        scene_path = stage.path / "scene.json"
        write_json(scene_path, scene)
        native.load_plan(scene_path)
        _, _, specials, _ = collage_gate3.selections(scene)
        # At preflight reserve eight timestamps for the tear and strongest
        # rotation. Final screening includes every auxiliary sweep as well.
        angle = {b["id"]: abs(b.get("execution", {}).get("parameters", {}).get("degrees", 0))
                 for b in scene["boundaries"]}
        primary = [row for row in specials if row["execution"] == "torn_paper_rip"][:1]
        other = [row for row in specials if row["execution"] != "torn_paper_rip"]
        if other:
            primary.append(max(other, key=lambda row: angle[row["id"]]))
        risks = {f: row["execution"] for row in primary for f in row["frames"]}
        marks = [{"frame": f, "reason": f"Inspect continuity and readable copy during {name}"}
                 for f, name in sorted(risks.items())]
        write_json(stage.path / "landmarks.json", {"schema": collage_gate2.LANDMARK_SCHEMA,
                   "scene_sha256": digest(scene_path), "timestamps": marks})
        timestamps = collage_gate2.select_frames(scene["total_frames"], risks)
        native_rows = []
        size = (scene["width"], scene["height"])
        for frame in timestamps:
            picture = render(scenes, frame, size=size)
            if not isinstance(picture, Image.Image) or picture.size != size:
                raise ValueError("Preflight must render the actual film dimensions")
            native_rows.append(record_image(stage.path, f"frames/frame_{frame:08}.png", picture.convert("RGB"),
                               f"frame-{frame:08}", "keyframe", "native", [frame], label=f"Frame {frame}"))
        sheets, _ = make_sheets(stage.path, native_rows, profile, columns=4, rows_per_page=6,
                                tile_width=360, tile_height=203, prefix="preflight")
        coverage = {"total_frames": scene["total_frames"], "fps": scene["fps"],
                    "timestamp_frames": timestamps, "native_image_ids": [row["id"] for row in native_rows]}
        return publish(stage, "gate2", sources, coverage, native_rows + sheets,
                       {"inspection": "unperformed", "sampling": [scenes["cadence_clock"].frame_record(f) for f in timestamps]},
                       "Native pre-encode demo frames including the actual showpiece windows.",
                       {"scene": "scene.json", "authored_landmarks": "landmarks.json"})
    finally:
        stage.close()


def _selected(movie, out, info, frames, keep, ffmpeg):
    """Only retain full RGB rasters for the overview and showpieces."""
    command = tool_command(ffmpeg, ["-hide_banner", "-nostdin", "-loglevel", "error", "-xerror",
        "-threads", "1", "-filter_threads", "1", "-copyts", "-noautorotate", "-protocol_whitelist", "file,pipe",
        "-i", str(movie), "-map", "0:v:0", "-an", "-sn", "-dn",
        "-vf", "format=rgb24,select='" + native.select_expression(frames) + "'",
        "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "pipe:1"])
    write_json(out / "select-command.json", command)
    w, h = info["size"]
    rows = {}
    with (out / "select.log").open("wb") as log:
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log) as proc:
            try:
                for f in frames:
                    raw = audit_motion._read_frame(proc.stdout, w * h * 3)
                    if not raw or hashlib.sha256(raw).hexdigest() != info["frames"][f]["decoded_rgb_sha256"]:
                        raise ValueError(f"Frame {f} differs from the motion audit's decoded pixels")
                    im = Image.frombytes("RGB", (w, h), raw)
                    if f not in keep:
                        im.thumbnail((380, 214), Image.Resampling.LANCZOS)
                    path = "frames" if f in keep else "progression"
                    rows[f] = record_image(out, f"{path}/frame_{f:08}.png", im, f"frame-{f:08}",
                                           "sample", "native" if f in keep else "reduced_frame", [f], label=f"Frame {f}")
                if proc.stdout.read(1) or proc.wait():
                    raise ValueError("Unexpected frame count or failed selection decode")
            except BaseException:
                proc.kill()
                raise
    return rows


def _motion(movie, out, scene, clock):
    ffmpeg = resolve_tool("ffmpeg", required=True)
    measured = audit_motion.stream_metrics(movie, out / "decode", ffmpeg, resolve_tool("ffprobe"),
                                          expected_fps=scene["fps"], expected_count=scene["total_frames"])
    if measured["size"] != (scene["width"], scene["height"]):
        raise ValueError("Movie geometry differs from the scene")
    frames, fps = measured["frames"], measured["fps"]
    cuts = audit_motion.cut_candidates(frames, fps)
    shots = audit_motion.shot_measurements(audit_motion._shots(scene, None, cuts, len(frames)), frames, fps)
    cadence = audit_motion.cadence_measurements(clock, frames, fps)
    report = {"schema": "collage-demo-motion/1", "status": "measured_review_required",
              "fps": str(fps), "size": measured["size"], "frame_count": len(frames),
              "cadence": cadence, "thresholds": audit_motion.THRESHOLDS, "automatic_cut_candidates": cuts,
              "shots": shots, "frame_metrics": frames, "video_sha256": digest(movie),
              "scope": "Sequential native RGB measurements against the actual demo cadence. No visual verdict, listening or playback approval."}
    write_json(out / "motion.json", report)
    return measured, ffmpeg


def _sheets(out, samples, profile, overview, shots, specials):
    def sheet(rows, prefix, columns, page_rows, width):
        return make_sheets(out, rows, profile, columns=columns, rows_per_page=page_rows,
                           tile_width=width, tile_height=round(width*9/16), prefix=prefix)[0]

    sheets = sheet([samples[i] for i in overview], "overview", 4, 6, 360)
    progression = [{**samples[f], "label": f"{s['id']} · frame {f}"} for s in shots for f in s["frames"]]
    sheets.extend(sheet(progression, "progression", 6, 5, 248))
    for i, row in enumerate(specials, 1):
        strip = [{**samples[f], "label": f"{row['id']} · {row['execution']} · frame {f}"} for f in row["frames"]]
        sheets.extend(sheet(strip, f"{i:02}-{row['execution']}", 4, 1, 440))
    return sheets


def _clock(scene):
    obj = scene["clock"]
    events = tuple((r["frame"], r["reason"], r["source"]["kind"], r["source"]["id"])
                   for r in obj["additional_update_events"])
    return Cadence(obj["mode"], obj["phase_frames"], Fraction(scene["fps"]), scene["total_frames"],
                   tuple(obj["cut_anchors"]), events)


def gate3(root, plan=None, scenes=None, *, full=False):
    """Extract the compact film evidence. The optional full path retains every boundary frame."""
    root = Path(root).resolve()
    _, profile, sources = inputs(root)
    movie = sources.add("movie", root / "film.mp4")
    scene_path = sources.add("scene", root / "gate2/scene.json")
    scene, _, _ = native.load_plan(scene_path)
    if plan is not None and scene != json.loads(json.dumps(ledger(plan, scenes))):
        raise ValueError("The encoded plan differs from the preflight scene")
    clock = _clock(scene)
    overview, shots, specials, frames = collage_gate3.selections(scene)
    if "torn_paper_rip" not in {s["execution"] for s in specials} or len(specials) < 2:
        raise ValueError("The demo needs a paper rip and a second showpiece")
    keep = set(overview) | {f for row in specials for f in row["frames"]}
    stage = OutputStage(root / "gate3")
    try:
        measured, ffmpeg = _motion(movie, stage.path, scene, clock)
        samples = _selected(movie, stage.path, measured, frames, keep, ffmpeg)
        sheets = _sheets(stage.path, samples, profile, overview, shots, specials)
        result = {"schema": "collage-demo-screening-evidence/1", "gate": "gate3", "created_utc": utc(),
                  "status": "generated_review_required", "sources": sources.values(),
                  "scope": "Compact screening from film.mp4. Progression thumbnails do not replace full native boundary review.",
                  "coverage": {"timestamp_frames": overview, "shots": shots, "showpieces": specials},
                  "images": list(samples.values()) + sheets, "motion_sha256": digest(stage.path / "motion.json")}
        write_json(stage.path / "evidence.json", result)
        sources.verify()
        stage.publish()
    finally:
        stage.close()
    make_screening(root)
    if full:
        native_gate(root)
    return result


def native_gate(root):
    """Keep formal native review evidence independent of the compact screening."""
    root = Path(root).resolve()
    out = root / "gate3-native"
    evidence = collage_gate3.build_gate3(root / "film.mp4", root / "gate2/scene.json", out)
    collage_review.build_inventory(out / "evidence.json", out / "inventory.json")
    return evidence


def _screening(root):
    images, evidence = [], []
    for gate in ("gate1", "gate2", "gate3"):
        path = root / gate / "evidence.json"
        manifest = read_json(path)
        if manifest["gate"] != gate or manifest["status"] != "generated_review_required":
            raise ValueError(f"Require actual {gate} evidence")
        evidence.append({"gate": gate, "sha256": digest(path)})
        for source in manifest["sources"]:
            checked_hash(path.parent / source["path"], source["sha256"])
        if gate == "gate3":
            checked_hash(path.parent / "motion.json", manifest["motion_sha256"])
        for row in manifest["images"]:
            if row["scope"] != "reduced_sheet":
                continue
            checked_hash(path.parent / row["file"], row["sha256"])
            images.append({"id": gate + "-" + row["id"], "file": gate + "/" + row["file"],
                           "scope": "reduced_sheet", "sha256": row["sha256"], "frames": row["frames"]})
    return {"schema": "collage-demo-reduced-screening/1", "gate": "reduced_screening", "images": images,
            "evidence": evidence, "scope": "Open every listed sheet. This review can judge visible framing, progression and seams at sheet resolution only."}


def make_screening(root):
    root = Path(root).resolve()
    index = root / "screening.json"
    notes = root / "screening-notes.json"
    if index.exists() or notes.exists():
        raise ValueError("Keep the previous inspection. Use a separate run directory.")
    write_json(index, _screening(root))
    write_json(notes, {"schema": collage_review.NOTES_SCHEMA, "inventory_sha256": digest(index),
                       "gate": "reduced_screening", "reviewer": "", "judged_utc": None,
                       "scope": "image_review_only", "acknowledgments": [], "strengths": [], "findings": [],
                       "verdict": None, "verdict_reason": None})


def report(root):
    """Format actual reviewed sheet observations. Do not infer judgments from metrics."""
    root = Path(root).resolve()
    index, notes = root / "screening.json", read_json(root / "screening-notes.json")
    inventory = _screening(root)
    if read_json(index) != inventory:
        raise ValueError("Screening inventory differs from the evidence")
    counts = collage_review._notes(notes, inventory, digest(index))
    result = collage_review.format_report(notes).replace(
        "# Collage second-opinion review",
        "# Reduced-sheet screening only\n\nThis opinion covers the displayed sheets. Native review, playback, listening and rubric acceptance remain separate.")
    with (root / "screening-review.md").open("x", encoding="utf-8") as handle:
        handle.write(result)
    return {"scope": "reduced_screening", "sheets": len(inventory["images"]),
            "verdict": notes["verdict"], "counts": counts, "native_review": "separate_required"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("gate1", "gate2", "gate3", "native", "report"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--voice", type=Path, help="Saved timing and voice_path used to build the demo for Gate 2")
    args = parser.parse_args(argv)
    if args.task == "gate2":
        if args.voice is None:
            parser.error("gate2 needs --voice pointing at the saved demo timing report")
        from collage_images import paths
        from collage_story import build_story
        image_plan, profile, _ = inputs(args.root.resolve())
        plan, _, scenes = build_story(profile, paths(image_plan), read_json(args.voice))
        result = gate2(args.root, plan, scenes)
    elif args.task == "report":
        details = report(args.root)
        print(json.dumps(details))
        return 0 if details["verdict"] == "PASS" else 1
    else:
        result = {"gate1": gate1, "gate3": gate3, "native": native_gate}[args.task](args.root)
    print(json.dumps({"gate": result["gate"], "status": result["status"], "images": len(result["images"]),
                      "output": str(args.root.resolve())}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
