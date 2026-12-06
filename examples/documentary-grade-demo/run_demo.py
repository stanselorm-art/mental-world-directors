#!/usr/bin/env python3
"""Render the fictional Northline demo with existing local tools, without network.

Default: native 1920x1080, 24 fps, three temporal samples and four audio stems.
--preview creates a separate 480x270 movie; it never substitutes for the master.
The final review rubric remains unscored until the actual movie is inspected.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile

from PIL import Image
import numpy as np

PACKAGE = Path(__file__).resolve().parent
REPOSITORY = PACKAGE.parents[1]
STATE_SCHEMA = "mental-world-demo-run/1"
RUBRIC = ("Layering/depth", "Camera", "Finishing", "Typography/information design",
          "Editing rhythm", "Sound design", "Voice", "Writing", "Brand fit")


def local_path(path):
    """Reject leaf and parent links before resolution can conceal either."""
    path = Path(path).expanduser().absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError(f"A demo source or output path cannot use a symlink: {path}")
    return path.resolve()


def digest(path):
    result = hashlib.sha256()
    with local_path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def write_json(path, data):
    path = local_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
        local_path(path)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def read_json(path):
    path = local_path(path)
    if not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError(f"Missing or oversized local JSON: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def companion(path=None):
    root = local_path(path if path is not None else REPOSITORY / "skills/direct-mental-world-motion")
    required = ["scripts/render_scene.py", "scripts/plan_timing.py", "scripts/validate_shot_design.py"]
    if any(not (root / item).is_file() for item in required):
        raise ValueError("The existing motion skill is missing; use --motion-skill with the local repository copy. No installation is attempted.")
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    return root


def source_snapshot(motion_skill):
    paths = {PACKAGE / "brief.json", PACKAGE / "script.txt", *PACKAGE.glob("*.py")}
    paths.update(path for path in (PACKAGE / "assets").rglob("*") if path.is_file())
    paths.update(path for path in (PACKAGE / "notices").rglob("*") if path.is_file())
    paths.update((motion_skill / "scripts").rglob("*.py"))
    font_root = motion_skill / "scripts/compositor/examples/assets"
    paths.update(font_root / name for name in ("DejaVuSans.ttf", "DejaVuSerif-Bold.ttf", "DejaVu-LICENSE.txt"))
    return [{"path": str(local_path(path)), "sha256": digest(path)} for path in sorted(paths)]


def verify_records(records, *, root=None):
    base = local_path(root) if root is not None else None
    for record in records:
        path = Path(record["path"])
        if base is not None:
            if path.is_absolute():
                raise ValueError("Project checkpoint records must use relative paths")
            path = local_path(base / path)
            if not path.is_relative_to(base):
                raise ValueError("Project checkpoint path escapes its output directory")
        else:
            path = local_path(path)
        if not path.is_file() or digest(path) != record["sha256"]:
            raise ValueError(f"Checkpoint source/artifact changed or is missing: {path}. Preserve this work and use a new output after resolving the change.")


def artifacts(directory, *, exclude=()):
    directory = local_path(directory)
    return [{"path": path.relative_to(directory).as_posix(), "sha256": digest(path)}
            for path in sorted(directory.rglob("*")) if path.is_file() and path.relative_to(directory).as_posix() not in exclude]


def sound_events(plan, art):
    """Map authored visual actions and real synthesis cues to explicit sounds."""
    events = [{"id": "world-air", "category": "room_tone", "start_seconds": "0",
               "duration": str(Fraction(plan["total_frames"], 24)), "gain_db": -31,
               "visual_id": "workshop-world", "purpose": "A continuous restrained workshop air bed establishes the shared material world; discrete camera cues are separate."}]
    categories = ("ratchet", "mechanical_click", "paper_rustle", "page_turn", "paper_rustle", "mechanical_click",
                  "impact", "paper_rustle", "mechanical_click", "ratchet", "impact", "whoosh")
    for index, row in enumerate(art["shot_records"]):
        shot = art["scene"]["shots"][index]
        camera_keys = shot["camera"]["keyframes"]
        moving = [(left, right) for left, right in zip(camera_keys, camera_keys[1:])
                  if any(left.get(axis, 1 if axis == "zoom" else 0) != right.get(axis, 1 if axis == "zoom" else 0)
                         for axis in ("x", "y", "zoom"))]
        if not moving:
            raise ValueError(f"No actual camera move supports the planned camera sound in {row['id']}")
        left, right = moving[0]
        onset = max(shot["start_frame"], left["frame"]) + 2
        remaining = shot["end_frame"] - onset
        events.append({"id": "camera-" + row["id"], "visual_type": "camera.lateral_drift",
                       "category": "paper_rustle", "cue_frame": onset, "anchor": "start", "offset_frames": 0,
                       "duration": str(min(Fraction(remaining, 24), Fraction(1, 2))), "gain_db": -36,
                       "pan": -.25 if right.get("x", 0) < left.get("x", 0) else .25,
                       "visual_id": row["id"] + ":camera",
                       "purpose": f"A quiet paper-air movement follows this shot's eased lateral camera travel from x={left.get('x', 0)} to x={right.get('x', 0)}, with its accompanying small zoom; it starts two frames after the moving interval enters the shot."})
        cue = row.get("contact", {}).get("frame") if row.get("contact") else row["action_end_frame"]
        category = categories[index]
        events.append({"id": "mechanism-" + row["id"], "category": category, "cue_frame": cue,
                       "duration": .18 if category == "mechanical_click" else .34,
                       "gain_db": -21 if category == "impact" else -25, "anchor": "peak", "offset_frames": 0,
                       "visual_id": row["id"] + ":major-action", "purpose": row["dominant_action"]})
        for copy in row["visible_copy"]:
            for number, cue_record in enumerate(copy.get("word_cues", [])):
                events.append({"id": f"type-{row['id']}-{number}", "category": "mechanical_click",
                               "visual_type": "type.pop", "cue_frame": cue_record["highlight_frame"],
                               "duration": .06, "gain_db": -34, "visual_id": copy["layer_id"],
                               "purpose": "Quiet tactile accent on the actual synthesized word: " + cue_record["word"]})
    for index, boundary in enumerate(art["boundary_records"]):
        events.append({"id": f"transition-B{index + 1:02d}", "visual_type": "transition." + boundary["type"],
                       "cue_frame": boundary["cut_frame"], "gain_db": -29,
                       "visual_id": boundary["from"] + "->" + boundary["to"], "purpose": boundary["semantic_cause"]})
    return {"schema": "mental-world-sfx-events/1", "fps": plan["fps"], "total_frames": plan["total_frames"],
            "sample_rate": 48000, "seed": 130147, "events": events}


def _apply_plates(out, scene, plate_manifest):
    from blender_plates import check_plate
    out = local_path(out)
    data = read_json(plate_manifest) if isinstance(plate_manifest, (str, Path)) else plate_manifest
    if data.get("schema") != "mental-world-demo-3d-plates/1" or data.get("status") != "rendered_review_required":
        raise ValueError("Tier A requires the actual completed local 3D plate manifest")
    root = local_path(data.get("project_root", ""))
    if not data.get("project_root") or not root.is_dir():
        raise ValueError("Plate manifest must record its actual project_root for relative plate paths")
    rows = data.get("plates")
    if not isinstance(rows, list) or [row.get("shot_id") for row in rows] != [shot["id"] for shot in scene["shots"]]:
        raise ValueError("Tier A plates must cover the identical twelve-shot plan in order")
    inputs = data.get("inputs")
    if not isinstance(inputs, dict) or data.get("fingerprint") != hashlib.sha256(json.dumps(inputs, sort_keys=True, allow_nan=False).encode()).hexdigest():
        raise ValueError("Tier A manifest must retain its actual source/geometry fingerprint")
    heroes = inputs.get("heroes")
    authored = read_json(out / "art-metadata.json").get("heroes")
    if not isinstance(heroes, list) or not isinstance(authored, list) or len(heroes) != len(rows) or len(authored) != len(rows):
        raise ValueError("Tier A needs complete authored geometry for all twelve plates")
    if any(any(old.get(key) != new.get(key) for key in ("shot_id", "motif", "size", "bbox", "anchor", "layer_id"))
           for old, new in zip(heroes, authored)):
        raise ValueError("Tier A plate geometry does not fit this scene's actual hero geometry")
    texture = data.get("texture")
    if not isinstance(texture, dict) or set(texture) != {"path", "sha256"}:
        raise ValueError("Tier A must retain the actual prepared material texture")
    verify_records([texture], root=root)
    result = deepcopy(scene)
    used = [{"path": str(local_path(root / texture["path"])), "sha256": texture["sha256"]}]
    for shot, hero, row in zip(result["shots"], heroes, rows):
        # Verify the six canonical files, real RGBA/crop relationship, editable
        # BLENDER header, render record, source request and all hashes. A list
        # of twelve renamed PNGs is not evidence of an actual 3D workflow.
        check_plate(root, root / "assets/plates-3d", hero, row)
        path = local_path(root / row["path"])
        if not path.is_relative_to(root) or not path.is_file() or digest(path) != row["sha256"]:
            raise ValueError("A supplied 3D plate escaped its project or changed hash")
        with Image.open(path) as image:
            image.load()
            if image.mode != "RGBA" or image.size != (1920, 1080) or image.getchannel("A").getextrema()[1] == 0:
                raise ValueError("Tier A hero plate must be nonempty native 1920x1080 RGBA")
        layer = next(item for item in shot["layers"] if item["id"] == shot["hero_layer"])
        layer["path"] = path.relative_to(out).as_posix() if path.is_relative_to(out) else str(path)
        used.extend({"path": str(local_path(root / item["path"])), "sha256": item["sha256"]} for item in row["artifacts"])
    result["plate_scope"] = "Original static Blender geometry plates within the same independently animated 2.5D scene; not a claim of fully animated 3D geometry."
    return result, used


def prepare_project(out, *, tier="B", resume=False, motion_skill=None, ffmpeg=None, ffprobe=None, blender=None, plates=None):
    """Prepare immutable sources, actual audio, authored plans and native styles."""
    root = companion(motion_skill)
    from detect_environment import detect_environment
    from compositor.renderer import Renderer
    from audio_demo import prepare_audio, build_audio
    from demo_art import build_art
    from demo_plan import build_demo_plan, build_manifests
    out = local_path(out)
    if out == PACKAGE or out.is_relative_to(PACKAGE) or out == root or out.is_relative_to(root):
        raise ValueError("Use a separate project output directory; do not overwrite the bundled example or skill sources")
    if tier not in {"A", "B"} or tier == "B" and (blender or plates):
        raise ValueError("Select tier A for Blender/3D plate rendering; Tier B uses Python/Pillow/NumPy/FFmpeg for production")
    sources = source_snapshot(root)
    state_path = out / "project-state.json"
    if out.exists():
        if not resume or not state_path.is_file():
            raise ValueError("Output already exists; use a new folder or --resume with this demo's matching checkpoint")
        state = read_json(state_path)
        if state.get("schema") != STATE_SCHEMA or state.get("tier") != tier or state.get("sources") != sources:
            raise ValueError("Demo code, bundled inputs or tier changed; preserve the existing output and start a new project")
        verify_records(sources)
        if state.get("preparation") != "complete":
            raise ValueError("Preparation was interrupted before its immutable checkpoint. Partial files are preserved; prepare a new output. Completed render passes can be resumed after preparation succeeds.")
        verify_records(state["prepared_artifacts"], root=out)
        verify_records(state.get("external_inputs", []))
        return state
    out.mkdir(parents=True, exist_ok=False)
    state = {"schema": STATE_SCHEMA, "tier": tier, "sources": sources, "preparation": "incomplete", "renders": {},
             "output_root": str(out), "motion_skill": str(root), "external_inputs": []}
    write_json(state_path, state)
    try:
        shutil.copyfile(PACKAGE / "brief.json", out / "brief.json")
        shutil.copyfile(PACKAGE / "script.txt", out / "script.txt")
        environment = detect_environment(project_dir=out, ffmpeg=ffmpeg, ffprobe=ffprobe, blender=blender if tier == "A" else None)
        if not (environment["capabilities"].get("python_compositor") and environment["capabilities"].get("video_encoding")):
            raise ValueError("Existing local Python/Pillow/NumPy/FFmpeg capabilities are insufficient for Tier B; no installation is attempted")
        environment["demo_selected_tier"] = tier
        environment["demo_probe_scope"] = "The detector may inspect installed optional tool versions, including Blender and Node. Tier B renders with Python/Pillow/NumPy/FFmpeg only and does not depend on or install those optional tools."
        write_json(out / "environment.json", environment)
        voice = prepare_audio(out, fps=24, ffmpeg=ffmpeg, ffprobe=ffprobe)
        plan, raw_timing = build_demo_plan(voice, motion_skill=root, script_path=out / "script.txt", ffmpeg=ffmpeg, ffprobe=ffprobe)
        write_json(out / "demo-plan.json", plan)
        write_json(out / "word-timing.json", voice["timing"])
        art = build_art(out, plan, plan["words"], motion_skill=root)
        write_json(out / "art-metadata.json", art.get("art_provenance", {"heroes": [item["hero_geometry"] for item in art["shot_records"]]}))
        write_json(out / "art-direction.json", {key: value for key, value in art.items() if key != "scene"})
        ledger, choreography, directed, validations = build_manifests(plan, raw_timing, art, motion_skill=root)
        write_json(out / "scene.json", art["scene"])
        write_json(out / "timing-plan.json", directed)
        write_json(out / "shot-ledger.json", ledger)
        write_json(out / "choreography.json", choreography)
        write_json(out / "plan-validation.json", validations)
        scene = art["scene"]
        scene_path = out / "scene.json"
        if tier == "A":
            if plates:
                plate_path = local_path(plates)
                plate_data = read_json(plate_path)
                state["external_inputs"].append({"path": str(plate_path), "sha256": digest(plate_path)})
            else:
                from blender_plates import build_plates
                plate_data = build_plates(out, plan, blender=blender, art_metadata=out / "art-metadata.json")
            scene, external = _apply_plates(out, scene, plate_data)
            state["external_inputs"].extend(item for item in external if not Path(item["path"]).is_relative_to(out))
            scene_path = out / "scene-tier-a.json"
            write_json(scene_path, scene)
        events = sound_events(plan, art)
        write_json(out / "sfx-events.json", events)
        audio = build_audio(out, plan, events, ffmpeg=ffmpeg, ffprobe=ffprobe)
        write_json(out / "audio-summary.json", audio)
        renderer = Renderer(scene, out, subframes=3)
        styles = out / "style-frames"; styles.mkdir()
        style_records = []
        for frame in art["style_frame_indices"]:
            path = styles / f"frame-{frame:06d}.png"
            renderer.render(frame).save(path, compress_level=6)
            style_records.append({"frame": frame, "path": path.relative_to(out).as_posix(), "sha256": digest(path), "size": [1920, 1080]})
        write_json(styles / "index.json", {"status": "rendered_review_required", "quality_pass": None, "frames": style_records})
        verify_records(sources)
        state.update(preparation="complete", scene=scene_path.relative_to(out).as_posix(),
                     audio_master=str(audio["master_path"]), total_frames=plan["total_frames"], fps=plan["fps"],
                     prepared_artifacts=artifacts(out, exclude=("project-state.json",)))
        write_json(state_path, state)
        return state
    except BaseException as exc:
        state["preparation_error"] = str(exc)
        write_json(state_path, state)
        raise


def _existing_render(out, directory, movie, scene_path, audio, preview):
    """Reuse only a completed matching render whose every saved frame still fits."""
    from compositor.cli import frame_valid
    from compositor.renderer import Renderer, fingerprint
    checkpoint = directory / "checkpoint.json"
    if not checkpoint.is_file():
        return None
    report = read_json(checkpoint)
    if report.get("status") != "complete" or "encode" not in report:
        return None
    scene = read_json(scene_path)
    renderer = Renderer(scene, out, scale=.25 if preview else 1, subframes=3)
    _, payload = fingerprint(scene, out, renderer.scale, 3)
    payload["delivery_audio"] = {"path": str(Path(audio).resolve()), "sha256": digest(audio)}
    expected = hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()
    if report.get("fingerprint") != expected or not movie.is_file() or digest(movie) != report["encode"].get("sha256"):
        raise ValueError("Completed render fingerprint/movie changed; preserve it and use a new output")
    if len(report.get("frames", {})) != scene["total_frames"] or any(not frame_valid(directory, frame, report["frames"].get(str(frame)), renderer.size) for frame in range(scene["total_frames"])):
        return None  # The real renderer will repair missing/invalid owned frames.
    return report


def render_project_passes(out, state, *, preview=False, chunk_frames=12, pass_seconds=45, max_passes=None, ffmpeg=None, ffprobe=None):
    from compositor.cli import render_project
    if type(chunk_frames) is not int or not 1 <= chunk_frames <= 60 * 24:
        raise ValueError("chunk_frames must be positive and at most sixty seconds of picture")
    if isinstance(pass_seconds, bool) or not isinstance(pass_seconds, (int, float)) or not math.isfinite(pass_seconds) or not 0 < pass_seconds <= 3600:
        raise ValueError("pass_seconds must be a positive bounded wall-clock budget (at most3600)")
    if max_passes is not None and (type(max_passes) is not int or max_passes < 1):
        raise ValueError("max_passes must be a positive integer")
    mode = "preview" if preview else "master"
    directory = out / mode
    movie = directory / "film.mp4" if preview else out / "film.mp4"
    scene_path, audio = out / state["scene"], state["audio_master"]
    existing = _existing_render(out, directory, movie, scene_path, audio, preview)
    if existing:
        return existing
    passes, report = 0, None
    while True:
        checkpoint = directory / "checkpoint.json"
        previous = read_json(checkpoint) if checkpoint.is_file() else {}
        # Request all master frames each pass, but the renderer stops at its
        # wall budget and atomically checkpoints every chunk. Global indexing
        # and full frame/hash checks preserve the same image across resumes.
        report = render_project(scene_path, directory, start=0, end=state["total_frames"],
                                chunk_frames=chunk_frames, resume=checkpoint.is_file(), preview=preview,
                                subframes=3, time_limit_seconds=pass_seconds, encode_video=str(movie),
                                audio=audio, ffmpeg=ffmpeg, ffprobe=ffprobe, crf=16)
        passes += 1
        state["renders"][mode] = {"status": report["status"], "completed_frames": report["completed_frame_count"],
                                  "total_frames": state["total_frames"], "checkpoint": str(checkpoint),
                                  "movie": str(movie) if report.get("encode") else None,
                                  "delivery_role": mode, "last_stop_reason": report["stop_reason"]}
        write_json(out / "project-state.json", state)
        print(json.dumps({"stage": mode, "pass": passes, "completed_frames": report["completed_frame_count"],
                          "total_frames": state["total_frames"], "status": report["status"]}), flush=True)
        if report["status"] == "complete" and report.get("encode"):
            return report
        if max_passes is not None and passes >= max_passes:
            return report
        if report["completed_frame_count"] == previous.get("completed_frame_count", -1) and not report.get("encode"):
            # All frames may be complete but the bounded encoder cannot finish.
            # Do not loop forever: allow a larger recorded pass budget on resume.
            report["notice"] = "No new frame/encode progress in this bounded pass; resume with a sufficient --pass-seconds budget."
            return report


def _verified_copy(source, destination, expected):
    """Copy exact bytes atomically; never replace a changed review artifact."""
    source, destination = local_path(source), local_path(destination)
    if digest(source) != expected:
        raise ValueError(f"Review source hash changed: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if digest(destination) != expected:
            raise ValueError(f"Existing review copy changed: {destination}")
        return
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
            with source.open("rb") as original:
                shutil.copyfileobj(original, stream)
            stream.flush(); os.fsync(stream.fileno())
        if digest(temporary) != expected or digest(source) != expected:
            raise ValueError(f"Review source changed while copying: {source}")
        local_path(destination)
        if destination.exists():
            if digest(destination) != expected:
                raise ValueError(f"Existing review copy changed: {destination}")
        else:
            os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def review_sound_buses(out, review, audio):
    """Package cue evidence and its three actual buses inside the review root.

    The triage contract confines all cue artifacts to the annotation directory,
    including absolute paths. Retain the byte-identical original cue report as
    provenance, then change only the bus paths in the review-local cue inventory.
    """
    out, review = local_path(out), local_path(review)
    if not review.is_relative_to(out):
        raise ValueError("Review audio evidence must remain inside the project")
    cue = local_path(audio["cue_report_path"])
    if not cue.is_relative_to(out):
        raise ValueError("The source SFX cue report must belong to this project")
    cue_hash = digest(cue)
    cues = read_json(cue)
    files = cues.get("files")
    if (cues.get("schema") != "mental-world-sfx-cues/1" or not isinstance(files, dict)
            or not {"sfx", "sub", "ambience"} <= set(files)):
        raise ValueError("The SFX cue report must bind all three actual audio buses")
    records = []
    for name in ("sfx", "sub", "ambience"):
        record = files[name]
        if not isinstance(record, dict) or not isinstance(record.get("path"), str) or not isinstance(record.get("sha256"), str):
            raise ValueError(f"Missing path/hash for the {name} audio bus")
        path = Path(record["path"])
        source = local_path(path if path.is_absolute() else cue.parent / path)
        if not source.is_relative_to(out):
            raise ValueError(f"The {name} source audio bus must belong to this project")
        if digest(source) != record["sha256"]:
            raise ValueError(f"The {name} source audio bus hash changed")
        records.append((name, source, record["sha256"]))
    if digest(cue) != cue_hash:
        raise ValueError("The source SFX cue report changed while reading it")
    original_copy = review / "sfx-cues-source.json"
    _verified_copy(cue, original_copy, cue_hash)
    copied = deepcopy(cues)
    provenance = []
    for name, source, expected in records:
        destination = review / "audio-buses" / (name + ".wav")
        _verified_copy(source, destination, expected)
        relative = destination.relative_to(review).as_posix()
        copied["files"][name]["path"] = relative
        provenance.append({"bus": name, "source_path": str(source), "review_path": relative, "sha256": expected})
    copied["review_provenance"] = {
        "source_cue": {"path": str(cue), "sha256": cue_hash, "byte_identical_copy": original_copy.name},
        "audio_buses": provenance,
        "scope": "Byte-identical sound buses; only inventory paths are relocated. This is not a listening assessment.",
    }
    cue_copy = review / "sfx-cues.json"
    if cue_copy.exists():
        if read_json(cue_copy) != copied:
            raise ValueError("Existing review cue inventory changed; preserve it and use a fresh review")
    else:
        write_json(cue_copy, copied)
    return {"path": cue_copy.name, "sha256": digest(cue_copy)}


def review_project(out, state, *, ffmpeg=None, ffprobe=None):
    """Create native final-movie evidence and unscored review records."""
    from compositor.renderer import Renderer
    from extract_review_evidence import extract
    from quality_triage import quality_triage
    from validate_shot_design import plan_digest
    movie, ledger_path = out / "film.mp4", out / "shot-ledger.json"
    review = out / "review"; review.mkdir(exist_ok=True)
    completion = review / "report.json"
    if completion.exists():
        report = read_json(completion)
        if report["movie"]["sha256"] != digest(movie):
            raise ValueError("Existing review belongs to another movie; do not reuse its observations")
        verify_records(report["artifacts"], root=out)
        return report
    evidence_dir = review / "evidence"
    if (evidence_dir / "index.json").is_file():
        evidence = read_json(evidence_dir / "index.json")
        if evidence["source"]["video_sha256"] != digest(movie) or evidence["source"]["manifest_sha256"] != digest(ledger_path):
            raise ValueError("Existing extracted evidence is stale")
        saved = [*evidence["frames"], *evidence["files"], *evidence["sheets"]]
        verify_records([{"path": item["file"], "sha256": item["sha256"]} for item in saved], root=evidence_dir)
    else:
        evidence = extract(argparse.Namespace(video=movie, manifest=ledger_path, out=evidence_dir,
                    full_shots="S07,S11", extra_frames="", max_edge=1920, full_resolution=True, ffmpeg=ffmpeg, ffprobe=ffprobe))
    ledger, scene, art = read_json(ledger_path), read_json(out / state["scene"]), read_json(out / "art-direction.json")
    annotations = {"schema": "mental-world-quality-annotations/1", "video_sha256": digest(movie), "plan_sha256": plan_digest(ledger),
                   "fps": state["fps"], "total_frames": state["total_frames"], "intentional_fades": [], "motivated_cuts": [],
                   "text_regions": [], "logo_regions": [], "meaningful_visual_events": []}
    for boundary in ledger["boundaries"]:
        if boundary["operation"] == "fade":
            annotations["intentional_fades"].append({"id": boundary["id"], "start_frame": boundary["start_frame"],
                                                    "end_frame": boundary["end_frame"], "reason": boundary["semantic_cause"]})
    renderer = Renderer(scene, out, subframes=3)
    masks = review / "masks"; masks.mkdir(exist_ok=True)
    for shot, record in zip(scene["shots"], art["shot_records"]):
        annotations["meaningful_visual_events"].append({"id": "result-" + shot["id"], "shot_id": shot["id"],
              "frame": min(shot["end_frame"] - 1, record["action_end_frame"]), "new_information": record["dominant_action"]})
        for copy in record["visible_copy"]:
            frame = (copy["start_frame"] + copy["end_frame"] - 1) // 2
            # Actual source geometry projected through the same camera and
            # shutter; these are glyph coverage masks, not declared ink colors.
            alpha = sum(renderer.shot(shot, time, only_layer=copy["layer_id"])[..., 3]
                        for time in renderer.sample_times(frame)) / renderer.subframes
            mask = Image.fromarray(np.uint8(np.rint(np.clip(alpha, 0, 1) * 255)), "L")
            box = mask.getbbox()
            if box is None:
                raise ValueError("An authored reading sample contains no actual visible type")
            left, top = max(0, box[0] - 5), max(0, box[1] - 5)
            right, bottom = min(1920, box[2] + 5), min(1080, box[3] + 5)
            path = masks / (shot["id"] + ".png"); mask.save(path)
            annotations["text_regions"].append({"id": "type-" + shot["id"], "frame": frame,
                    "region": [left, top, right - left, bottom - top], "text_size": "large",
                    "foreground_mask": {"path": path.relative_to(review).as_posix(), "sha256": digest(path)}})
    audio = read_json(out / "audio-summary.json")
    annotations["sfx_cues"] = review_sound_buses(out, review, audio)
    write_json(review / "annotations.json", annotations)
    triage_path = review / "triage.json"
    if triage_path.exists():
        triage = read_json(triage_path)
        if triage["source"]["video_sha256"] != digest(movie) or triage["annotations"]["sha256"] != digest(review / "annotations.json"):
            raise ValueError("Existing triage is stale")
    else:
        triage = quality_triage(movie, ledger_path, triage_path, annotations=review / "annotations.json", ffmpeg=ffmpeg, ffprobe=ffprobe, timeout=600)
    rubric = {"schema": "mental-world-demo-review/1", "status": "pending_actual_review", "movie_sha256": digest(movie),
              "rubric": [{"category": category, "score": None, "evidence": [], "status": "unverified"} for category in RUBRIC],
              "visual_review": "not_performed_by_generator", "listening_review": "not_performed_by_generator",
              "required_next_step": "Inspect the actual native frames, every complete boundary, normal-speed film and sound; record concrete observations, failures/fixes and scores. Scores do not waive existing gates.",
              "known_limits": ["Bundled synthetic Flite narration has limited human performance nuance.",
                               "Original procedural music/SFX are reproducible demonstration material, not a licensed acoustic recording library."]}
    write_json(review / "self-score.json", rubric)
    report = {"schema": "mental-world-demo-delivery/1", "status": "rendered_pending_visual_and_listening_review", "quality_pass": None,
              "tier": state["tier"], "movie": {"path": "film.mp4", "sha256": digest(movie), "width": 1920, "height": 1080, "fps": "24", "frames": 349},
              "technical_evidence": {"native_extracted_frames": evidence["extraction"]["selected_frames"], "triage_warning_count": triage["warning_count"],
                                     "plan_validation": "plan-validation.json", "audio_measurement": audio["mix_report_path"],
                                     "final_shot_design_visual_acceptance": "pending_actual_review"},
              "self_score_rubric": "review/self-score.json", "artifacts": artifacts(review, exclude=("report.json",))}
    for item in report["artifacts"]:
        item["path"] = "review/" + item["path"]
    write_json(completion, report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--tier", choices=("A", "B"), default="B")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--chunk-frames", type=int, default=12)
    parser.add_argument("--pass-seconds", type=float, default=45)
    parser.add_argument("--max-passes", type=int)
    parser.add_argument("--motion-skill", type=Path)
    parser.add_argument("--ffmpeg")
    parser.add_argument("--ffprobe")
    parser.add_argument("--blender")
    parser.add_argument("--plates", type=Path)
    args = parser.parse_args(argv)
    if args.prepare_only and args.preview:
        parser.error("--prepare-only and --preview name different execution scopes")
    try:
        state = prepare_project(args.out, tier=args.tier, resume=args.resume, motion_skill=args.motion_skill,
                                ffmpeg=args.ffmpeg, ffprobe=args.ffprobe, blender=args.blender, plates=args.plates)
        out = args.out.expanduser().resolve()
        if args.prepare_only:
            print(json.dumps({"status": "prepared", "finished_movie": False, "output": str(out), "shots": 12, "frames": 349}))
            return 0
        render = render_project_passes(out, state, preview=args.preview, chunk_frames=args.chunk_frames,
                                       pass_seconds=args.pass_seconds, max_passes=args.max_passes, ffmpeg=args.ffmpeg, ffprobe=args.ffprobe)
        if render["status"] != "complete" or "encode" not in render:
            print(json.dumps({"status": "checkpointed_incomplete", "finished_movie": False, "output": str(out),
                              "notice": render.get("notice", "Resume the unchanged project to continue its missing frames.")}))
            return 75
        if args.preview:
            print(json.dumps({"status": "preview_complete", "delivery_master": False, "path": str(out / "preview/film.mp4")}))
            return 0
        report = review_project(out, state, ffmpeg=args.ffmpeg, ffprobe=args.ffprobe)
        print(json.dumps({"status": report["status"], "quality_pass": None, "movie": str(out / "film.mp4"), "report": str(out / "review/report.json")}))
        return 0
    except (ValueError, OSError, RuntimeError, KeyError, ImportError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
