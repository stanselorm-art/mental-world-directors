#!/usr/bin/env python3
"""Original two-brand demonstration sound, entirely from local inputs.

The bundled stock synthetic voice is decoded, never synthesized at runtime.
Its recorded word metadata is synthetic_timing, not perceptual alignment.
Score, SFX processing, room and four-stem gains use the validated look profile.
Numeric verification does not claim that a person listened to the result.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import wave

import numpy as np


DEMO = Path(__file__).resolve().parent
REPO = DEMO.parents[1]
SCRIPTS = REPO / "skills" / "direct-mental-world-motion" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from look_profile import load_profile
from compositor.profile_skin import profile_assets, profile_keyframes
from make_documentary_score import synthesize_score
from media_tools import resolve_tool, tool_command
from mix_audio import mix_audio, wav_stats
from plan_timing import equation_values, half_up, measure_audio, parse_fps
from sfx_kit import PLACEMENTS, collage_events, render_events, sound_identity, _wav
from compositor.cadence import Cadence
from sound_profile import colour_layers


RATE = 48000
SOURCE_RATE = 16000
SOURCE_SAMPLES = 962080
VOICE_SAMPLES = SOURCE_SAMPLES * 3
VOICE_DURATION = Fraction(SOURCE_SAMPLES, SOURCE_RATE)
BUNDLE_TIMING_SHA256 = "74ea29063289f58f38621042909afb18c12997ffb6674d96bf1e3523d11fe0a1"
CC0_INVENTORY = REPO / "assets" / "sfx" / "cc0" / "inventory.json"


def digest(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def _json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def _local(path):
    if not isinstance(path, (str, Path)) or "://" in str(path) or "\0" in str(path):
        raise ValueError("Demo sound uses explicit local files only")
    path = Path(path).expanduser().absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Demo sound paths must not follow symlinks")
    return path.resolve()


def _fresh_directory(path):
    path = _local(path)
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError(f"Existing audio work is preserved; choose a fresh output directory: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def _unchanged(inputs):
    for path, expected in inputs.items():
        if not Path(path).is_file() or digest(path) != expected:
            raise ValueError(f"An audio source changed during production: {path}")


def load_voice_bundle():
    """Verify the committed source metadata and all corresponding local bytes."""
    timing_path = _local(DEMO / "assets" / "voice" / "timing.json")
    if digest(timing_path) != BUNDLE_TIMING_SHA256:
        raise ValueError("Bundled synthesis timing changed from this authored fixture's SHA-256")
    data = json.loads(timing_path.read_text(encoding="utf-8"))
    if data.get("schema") != "documentary-demo-synthetic-voice/1" or data.get("timing_basis") != "synthetic_timing":
        raise ValueError("Unsupported demonstration synthesis-timing record")
    if data.get("voice_file") != "narration.flac" or data.get("runtime_synthesis_required") is not False:
        raise ValueError("This fixture only decodes its fixed bundled narration; runtime synthesis is not required")
    source = _local(timing_path.parent / "narration.flac")
    script = _local(DEMO / "script.txt")
    notice = _local(DEMO / "notices" / "FLITE-DEBIAN-COPYRIGHT.txt")
    provenance = _local(DEMO / "notices" / "VOICE-PROVENANCE.md")
    for path, key in ((source, "voice_sha256"), (script, "script_sha256"), (notice, "notice_sha256")):
        if digest(path) != data.get(key):
            raise ValueError(f"Bundled voice/script/notice bytes changed: {path.name}")
    text = script.read_text(encoding="utf-8")
    if data.get("script") != text:
        raise ValueError("The complete exact script differs from its recorded synthesized text")
    source_pcm = data.get("source_pcm", {})
    if (source_pcm.get("sample_rate"), source_pcm.get("sample_count"), source_pcm.get("channels"), source_pcm.get("sample_width")) != (SOURCE_RATE, SOURCE_SAMPLES, 1, 2):
        raise ValueError("Unexpected bundled original PCM dimensions")
    if data.get("duration_seconds") != float(VOICE_DURATION):
        raise ValueError("Recorded voice duration differs from its exact source sample clock")
    words, tokens = data.get("words"), text.split()
    if not isinstance(words, list) or len(words) != len(tokens) or len(words) != 171:
        raise ValueError("Synthesis metadata must cover every one of the original 171 words")
    previous = 0.0
    for index, (word, token) in enumerate(zip(words, tokens)):
        first, last = word.get("start"), word.get("end")
        if word.get("index") != index or word.get("text") != token or word.get("normalized_text") != re.sub(r"[^a-z]", "", token.lower()):
            raise ValueError("Synthesis word indices/text differ from the exact original script")
        if type(first) not in (int, float) or type(last) not in (int, float) or not math.isfinite(first) or not math.isfinite(last) or not previous <= first < last <= float(VOICE_DURATION):
            raise ValueError("Synthesis word intervals must be finite, ordered and inside the real voice")
        if word.get("first_syllable_stress") not in {"0", "1", "2"}:
            raise ValueError("Unrecognized recorded synthesis stress flag")
        previous = last
    inputs = {str(path): digest(path) for path in (timing_path, source, script, notice, provenance, Path(__file__))}
    return data, inputs


def _decode(binary, source, rate, codec):
    format_name = {"pcm_s16le": "s16le", "pcm_s24le": "s24le"}[codec]
    command = tool_command(binary, ["-hide_banner", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
        "-i", str(source), "-map", "0:a:0", "-vn", "-sn", "-dn", "-ac", "1", "-ar", str(rate),
        "-c:a", codec, "-f", format_name, "pipe:1"])
    result = subprocess.run(command, capture_output=True, check=False, timeout=60, shell=False)
    if result.returncode:
        raise ValueError("Local bundled voice decode failed: " + result.stderr.decode("utf-8", "replace")[-3000:])
    return result.stdout, command


def prepare_voice(outputdir, *, fps=24, ffmpeg=None, ffprobe=None):
    """Return exact unpadded PCM24 voice, original word cues and measured timing.

    outputdir may be new or empty; all files are preserved on a later failure.
    No synthesizer, model, service or network operation is used by this route.
    """
    fps = parse_fps(fps)
    if fps not in {24, 30}:
        raise ValueError("Demo narration uses a 24 or 30 fps delivery clock")
    data, inputs = load_voice_bundle()
    binary = resolve_tool("ffmpeg", ffmpeg, required=True)
    source = DEMO / "assets" / "voice" / "narration.flac"
    original, command_original = _decode(binary, source, SOURCE_RATE, "pcm_s16le")
    if len(original) != SOURCE_SAMPLES * 2 or hashlib.sha256(original).hexdigest() != data["source_pcm"]["payload_sha256"]:
        raise ValueError("Decoded FLAC payload differs from the original recorded synthesis PCM")
    pcm, command_resample = _decode(binary, source, RATE, "pcm_s24le")
    if len(pcm) != VOICE_SAMPLES * 3:
        raise ValueError("Resampling changed the unpadded narration duration")
    _unchanged(inputs)
    root = _fresh_directory(outputdir)
    voice = root / "narration.wav"
    with wave.open(str(voice), "wb") as stream:
        stream.setparams((1, 3, RATE, VOICE_SAMPLES, "NONE", "not compressed"))
        stream.writeframes(pcm)
    script = root / "script.txt"
    script.write_bytes((DEMO / "script.txt").read_bytes())
    (root / "FLITE-DEBIAN-COPYRIGHT.txt").write_bytes((DEMO / "notices" / "FLITE-DEBIAN-COPYRIGHT.txt").read_bytes())
    (root / "VOICE-PROVENANCE.md").write_bytes((DEMO / "notices" / "VOICE-PROVENANCE.md").read_bytes())
    narration = measure_audio(voice, ffmpeg=binary, ffprobe=ffprobe)
    expected = {"numerator": VOICE_DURATION.numerator, "denominator": VOICE_DURATION.denominator}
    if narration["duration_fraction"] != expected:
        raise ValueError("The independently measured WAV differs from the original narration clock")
    with wave.open(str(voice), "rb") as stream:
        if (stream.getframerate(), stream.getnchannels(), stream.getsampwidth(), stream.getnframes()) != (RATE, 1, 3, VOICE_SAMPLES):
            raise ValueError("Saved voice PCM dimensions changed")
        payload_hash = hashlib.sha256(stream.readframes(VOICE_SAMPLES + 1)).hexdigest()
    if payload_hash != hashlib.sha256(pcm).hexdigest() or digest(voice) != narration["sha256"]:
        raise ValueError("Saved voice bytes differ from the decoder output")
    words, conflicts = [], []
    for item in data["words"]:
        word = {**item, "start_seconds": item["start"], "end_seconds": item["end"],
                "start_frame": half_up(Fraction(str(item["start"])) * fps),
                "end_frame": half_up(Fraction(str(item["end"])) * fps)}
        if word["end_frame"] <= word["start_frame"]:
            conflicts.append({"index": word["index"], "text": word["text"], "reason": "No positive full-frame interval; do not invent an extended word timestamp"})
        words.append(word)
    timing = {"schema": "documentary-demo-word-cues/1", "timing_basis": "synthetic_timing", "method": data["timing_method"],
              "fps": str(fps), "words": words, "frame_conflicts": conflicts, "script": data["script"],
              "script_sha256": data["script_sha256"], "voice_sha256": narration["sha256"],
              "duration_seconds": narration["duration_seconds"], "source_timing_sha256": BUNDLE_TIMING_SHA256,
              "limitations": data["limits"] + ["First-syllable stress is an engine linguistic flag, not a listening assessment."],
              "rounding": f"Actual source seconds multiplied by {fps}, half up. Subframe conflicts remain explicit"}
    timing_path = root / "word-cues.json"
    _json(timing_path, timing)
    report = {"schema": "documentary-demo-voice-source/1", "status": "decoded_measured", "voice_path": str(voice),
              "script_path": str(script), "timing_path": str(timing_path), "timing": timing, "narration": narration,
              "sample_rate": RATE, "sample_count": VOICE_SAMPLES, "source_inputs": inputs,
              "source_voice": data["engine"], "original_pcm_sha256": hashlib.sha256(original).hexdigest(),
              "decoded_pcm_sha256": payload_hash, "payload_verified": True, "padding_samples": 0,
              "time_stretching": False, "runtime_synthesis": False, "network_used": False,
              "commands": [command_original, command_resample], "listening_review": "not_performed",
              "report_path": str(root / "source-report.json"), "performance_limit": "Stock compact 16 kHz synthetic narration; natural performance and intelligibility require actual listening."}
    _unchanged(inputs)
    _json(root / "source-report.json", report)
    return report


def _check_plan(plan, profile, ffmpeg=None, ffprobe=None):
    if not isinstance(plan, dict):
        raise ValueError("Demo sound requires an authored plan object")
    frames, fps = plan.get("total_frames"), parse_fps(plan.get("fps", 24))
    if type(frames) is not int or fps not in {24, 30} or frames != math.ceil(VOICE_DURATION * fps):
        raise ValueError("Demo sound must preserve the exact 24 or 30 fps voice-derived timeline")
    voice = _local(plan.get("voice_path", plan.get("narration", {}).get("path")))
    source_report = voice.parent / "source-report.json"
    prepared = json.loads(source_report.read_text(encoding="utf-8"))
    if prepared.get("schema") != "documentary-demo-voice-source/1" or _local(prepared.get("voice_path")) != voice:
        raise ValueError("Plan voice is not the prepared unpadded local master")
    actual = measure_audio(voice, ffmpeg=ffmpeg, ffprobe=ffprobe)
    if prepared.get("narration", {}).get("sha256") != actual["sha256"] or prepared.get("sample_count") != VOICE_SAMPLES:
        raise ValueError("Prepared narration bytes changed, including a same-duration substitution")
    if actual["duration_fraction"] != {"numerator": VOICE_DURATION.numerator, "denominator": VOICE_DURATION.denominator}:
        raise ValueError("Narration duration differs from the original source")
    if plan.get("narration") and plan["narration"].get("sha256") != actual["sha256"]:
        raise ValueError("Plan narration SHA-256 differs from actual voice bytes")
    data, inputs = load_voice_bundle()
    words = plan.get("words", plan.get("timing", {}).get("words"))
    if plan.get("timing_basis", plan.get("timing", {}).get("timing_basis")) != "synthetic_timing" or not isinstance(words, list) or len(words) != len(data["words"]):
        raise ValueError("Plan must preserve complete original synthetic_timing word evidence")
    saved_timing = json.loads(Path(prepared["timing_path"]).read_text(encoding="utf-8"))
    if saved_timing != prepared["timing"]:
        raise ValueError("Prepared timing sidecar differs from its source report")
    for supplied, original, saved in zip(words, data["words"], saved_timing["words"]):
        if any(supplied.get(key) != original[key] or saved.get(key) != original[key] for key in ("index", "text", "normalized_text", "start", "end")):
            raise ValueError("Plan word times differ from actual original synthesis metadata")
        for key in ("start_frame", "end_frame"):
            expected = half_up(Fraction(str(original["start" if key == "start_frame" else "end"])) * fps)
            if supplied.get(key) != expected or saved.get(key) != expected:
                raise ValueError("Word frames differ from their original global timing")
    equation = equation_values(VOICE_DURATION, profile["sound"]["bpm"])
    if plan.get("bpm", profile["sound"]["bpm"]) != profile["sound"]["bpm"] or plan.get("formula", {}).get("bpm", profile["sound"]["bpm"]) != profile["sound"]["bpm"]:
        raise ValueError("Score tempo must be the same project BPM used by the approved timing formula")
    shots = plan.get("shots")
    if not isinstance(shots, list) or len(shots) != equation["rounded_shots"]:
        raise ValueError("Sound plan must use the unchanged measured-duration/BPM shot count")
    normalized, cursor, ids = [], 0, set()
    for item in shots:
        first, last = item.get("start_frame", item.get("start")), item.get("end_frame", item.get("end"))
        identifier = item.get("id")
        if not isinstance(identifier, str) or not identifier or identifier in ids or type(first) is not int or type(last) is not int or first != cursor or not first < last <= frames:
            raise ValueError("Sound shot bounds must cover the exact global timeline without gaps or repeats")
        ids.add(identifier)
        cursor = last
        normalized.append({**item, "start_frame": first, "end_frame": last})
    if cursor != frames:
        raise ValueError("Sound plan does not cover the full picture")
    for path in (source_report, voice, Path(prepared["timing_path"]), Path(prepared["script_path"]), *profile_assets(profile)):
        inputs[str(path)] = digest(path)
    for filename in ("make_documentary_score.py", "sound_profile.py", "sfx_kit.py", "cc0_sfx.py", "mix_audio.py", "plan_timing.py", "media_tools.py",
                     "compositor/profile_skin.py", "compositor/easing.py"):
        inputs[str(SCRIPTS / filename)] = digest(SCRIPTS / filename)
    return {**plan, "shots": normalized, "words": words, "fps": str(fps)}, voice, inputs, prepared


def camera_activity(shot, profile):
    """Find actual camera changes on the authored half-frame picture clock.

    Include interior states: a camera can move away and return to its starting
    pose. The profile controls interpolation just as it does in the renderer.
    This is curve evidence, not a claim that a movement was perceptually heard
    or seen. Sound events still use the film's integer-frame cue clock.
    """
    first, last = shot["start_frame"], shot["end_frame"]
    defaults = {"x": 0, "y": 0, "z": 0, "zoom": 1, "rotation": 0,
                "focus_z": 0, "focus_blur": 0}
    camera = {**shot.get("camera", {}), "_profile_motion": profile["motion"]}
    times = sorted({first + step / 2 for step in range(2 * (last - first))}
                   | {float(row["frame"]) for row in camera.get("keyframes", [])
                      if first <= row["frame"] < last})
    poses = [profile_keyframes(camera, time, defaults) for time in times]
    moving = [key for key in defaults
              if max(pose[key] for pose in poses) - min(pose[key] for pose in poses) > 1e-9]
    cue = None
    if moving:
        changed = next(index for index in range(1, len(poses))
                       if any(poses[index][key] != poses[index - 1][key]
                              for key in moving))
        cue = math.floor(times[changed - 1])
    return {"shot": shot["id"], "status": "moving" if moving else "held",
            "moving_properties": moving, "cue_frame": cue,
            "sampled_frame_range": [times[0], times[-1]], "base_sample_spacing_frames": .5,
            "includes_internal_keyframes": True, "sample_count": len(times)}


def make_events(plan, profile, *, cadence=None):
    """Map authored camera, graphic, boundary and actually timed headline moves."""
    if not isinstance(profile, dict) or "_runtime" not in profile:
        profile = load_profile(profile)
    fps = parse_fps(plan["fps"])
    records, coverage = [], {"camera": [], "hero": [], "graphic": [], "transition": [], "word_type": []}
    scene = plan.get("scene")
    if scene is not None and (not isinstance(scene, dict) or scene.get("total_frames") != plan["total_frames"] or parse_fps(scene.get("fps")) != fps):
        raise ValueError("Actual sound-to-picture scene uses a different clock")
    scene_shots = {shot["id"]: shot for shot in scene.get("shots", [])} if scene else {}
    art = plan.get("art_direction", [])
    if isinstance(art, dict):
        art = art.get("shots", art.get("records", []))
    if not isinstance(art, list):
        raise ValueError("Art direction must contain actual per-shot records")
    art_records = {row["id"]: row for row in art}
    if scene and (set(scene_shots) != {shot["id"] for shot in plan["shots"]} or art_records and set(art_records) != set(scene_shots)):
        raise ValueError("Scene/art records must cover every authored shot exactly")
    transitions = {row["to"]: row for row in (scene.get("transitions", []) if scene else plan.get("transitions", []))}
    carried, camera_states = [], []
    preference = next((value for value in profile["transition_preferences"] if value in {"dissolve", "wipe"}), "dissolve")
    for index, shot in enumerate(plan["shots"]):
        first, last, identifier = shot["start_frame"], shot["end_frame"], shot["id"]
        duration = float(Fraction(last - first, 1) / fps)
        entry = 4 if last - first >= 23 else 2
        art_record = art_records.get(identifier, {})
        hero_frame = art_record.get("action_end_frame", first + entry)
        if type(hero_frame) is not int or not first <= hero_frame < last:
            raise ValueError("Hero sound settlement must remain inside its actual shot")
        information = next((layer for layer in scene_shots.get(identifier, {}).get("layers", []) if layer.get("id") == "information"), None)
        if scene and information is None:
            raise ValueError("The authored demo scene is missing its information plane")
        camera = (camera_activity(scene_shots[identifier], profile) if scene else
                  {"shot": identifier, "status": "unverified", "reason": "No actual camera curve supplied"})
        camera_states.append(camera)
        if camera["status"] == "moving":
            camera_id = f"camera-{identifier}"
            records.append({"id": camera_id, "visual_id": identifier + ":camera", "visual_type": "camera.parallax_push",
                            "category": "paper_rustle", "cue_frame": camera["cue_frame"], "offset_frames": 0, "anchor": "start",
                            "duration": min(.18, duration / 3), "gain_db": -36,
                            "purpose": "Quiet material movement accompanies a changing, profile-eased camera curve"})
            coverage["camera"].append(camera_id)
        hero_id = f"hero-{identifier}"
        records.append({"id": hero_id, "visual_id": identifier + ":hero", "visual_type": "camera.document_slide",
                        "category": "paper_rustle", "cue_frame": hero_frame, "offset_frames": 0,
                        "duration": min(.16, duration / 3), "gain_db": -32,
                        "purpose": "The physical hero reaches its actual authored translation/rotation settlement"})
        coverage["hero"].append(hero_id)
        component = shot.get("component")
        visual_type = "type.pop" if component == "type" else "graphic." + str(component)
        if visual_type not in PLACEMENTS:
            raise ValueError(f"No documented local SFX placement for component: {component}")
        defaults = PLACEMENTS[visual_type]
        graphic_id = f"graphic-{identifier}"
        reveal_end = information.get("end_frame") if information else None
        is_carried = information is not None and type(reveal_end) is int and reveal_end <= first
        graphic_frame = min(last - 1, max(first, reveal_end - 1)) if type(reveal_end) is int else first if information else min(last - 1, first + entry)
        if is_carried:
            carried.append({"shot": identifier, "component": component, "reason": "The exact information plane carries across the cut without a new reveal; hero and boundary cues remain."})
        else:
            records.append({"id": graphic_id, "visual_id": identifier + ":graphic", "visual_type": visual_type,
                            "cue_frame": graphic_frame, "offset_frames": 0,
                            "duration": min(.3, defaults["duration"], duration / 2), "gain_db": defaults["gain_db"] - 3,
                            "purpose": "The actual information plane reaches its authored reveal endpoint, or appears at the cut when static"})
            coverage["graphic"].append(graphic_id)
        visible = shot.get("headline", shot.get("text", "")).split()
        timed = []
        for token in visible:
            normalized = token.lower().strip(".,:?!")
            candidates = [word for word in plan["words"] if word["index"] in shot.get("word_indices", []) and word["normalized_text"].lower() == normalized]
            if not candidates:
                timed = []
                break
            timed.append(candidates[0])
        if information is not None:
            timed = []
            for actual_word in information.get("words", []):
                candidates = [word for word in plan["words"] if word["index"] in shot.get("word_indices", [])
                              and word["start_frame"] == actual_word.get("start_frame")
                              and word["end_frame"] == actual_word.get("end_frame")
                              and word["normalized_text"].lower() == actual_word.get("text", "").lower().strip(".,:?!")]
                if len(candidates) != 1:
                    raise ValueError("Rendered kinetic word is not bound to one original synthesis interval")
                timed.append(candidates[0])
        if timed and component in {"type", "document_callout"} and all(a["end_frame"] <= b["start_frame"] for a, b in zip(timed, timed[1:])):
            for word in timed:
                key = f"word-{identifier}-{word['index']}"
                records.append({"id": key, "visual_id": f"{identifier}:word:{word['index']}", "visual_type": "type.pop",
                                "cue_frame": word["start_frame"], "offset_frames": 0, "duration": .06, "gain_db": -34,
                                "purpose": "Exact visible headline token follows its recorded synthesis word cue"})
                coverage["word_type"].append(key)
        if index:
            before = plan["shots"][index - 1]
            transition = transitions.get(identifier, {"type": preference, "cut_frame": first})
            kind = "transition." + transition["type"]
            if kind not in PLACEMENTS or transition.get("cut_frame", first) != first:
                raise ValueError("Transition sound must follow the actual authored adjacent boundary")
            defaults = PLACEMENTS[kind]
            key = f"transition-{before['id']}-{identifier}"
            if scene:
                a, b = transition.get("start_frame"), transition.get("end_frame")
                if type(a) is not int or type(b) is not int or not before["start_frame"] <= a <= first <= b <= last:
                    raise ValueError("Transition cue window differs from the actual adjacent shots")
                effect_length = min(.3, defaults["duration"], max(.08, float(Fraction(b - a, 1) / fps) + .1))
            else:
                effect_length = min(.3, defaults["duration"], duration / 2)
            records.append({"id": key, "visual_id": before["id"] + "->" + identifier, "visual_type": kind,
                            "cue_frame": first, "offset_frames": 0, "duration": effect_length,
                            "gain_db": defaults["gain_db"] - 3, "purpose": "Motivated adjacent-shot transition at its exact global boundary"})
            coverage["transition"].append(key)
    motion = plan.get("motion_events", [])
    if motion:
        if cadence is None:
            cadence = Cadence.from_scene(scene or plan, profile)
        rows = collage_events(motion, fps, plan["total_frames"], cadence)
        # Replace the single fallback click at a reveal with the actual
        # sequence of authored steps. Unrelated hero and camera cues survive.
        actions = {(event.get("shot_id"), event.get("component")) for event in motion}
        superseded = set()
        for i, shot in enumerate(plan["shots"]):
            sid = shot["id"]
            if (sid, shot["component"]) in actions:
                superseded.add(f"graphic-{sid}")
            if i and (sid, "transition") in actions:
                superseded.add(f"transition-{plan['shots'][i - 1]['id']}-{sid}")
        records = [row for row in records if row["id"] not in superseded]
        for name in ("graphic", "transition"):
            coverage[name] = [key for key in coverage[name] if key not in superseded]
        coverage["foley"] = [row["id"] for row in rows]
        records.extend(rows)
    extras = plan.get("sfx_events", [])
    if isinstance(extras, dict):
        if extras.get("schema") != "mental-world-sfx-events/1" or extras.get("total_frames") != plan["total_frames"] or parse_fps(extras.get("fps")) != fps:
            raise ValueError("Explicit visual SFX event document uses a different clock")
        extras = extras.get("events", [])
    if not isinstance(extras, list):
        raise ValueError("sfx_events must be an explicit event list or full local event document")
    indexed = {row["id"]: row for row in records}
    seen = set()
    for event in extras:
        if not isinstance(event, dict) or not isinstance(event.get("id"), str) or event["id"] in seen:
            raise ValueError("Additional authored SFX need unique explicit IDs")
        seen.add(event["id"])
        if event["id"] in indexed and event.get("visual_id") != indexed[event["id"]]["visual_id"]:
            raise ValueError("An SFX override cannot silently change the visual event it represents")
        indexed[event["id"]] = deepcopy(event)
    document = {"schema": "mental-world-sfx-events/1", "fps": str(fps), "total_frames": plan["total_frames"],
                "sample_rate": RATE, "seed": 73319, "events": list(indexed.values())}
    return document, {"camera_count": len(coverage["camera"]), "hero_count": len(coverage["hero"]), "graphic_count": len(coverage["graphic"]),
                      "transition_count": len(coverage["transition"]), "word_type_count": len(coverage["word_type"]),
                      "event_ids": coverage, "carried_components": carried, "actual_scene_supplied": scene is not None,
                      "camera_states": camera_states,
                      "held_camera_count": sum(row["status"] == "held" for row in camera_states),
                      "unverified_camera_count": sum(row["status"] == "unverified" for row in camera_states),
                      "scope": "Changing supplied camera curves, authored hero settlements, actual information reveals, adjacent boundaries and rendered kinetic headline tokens. Held or unavailable camera curves produce no camera cue. This is event-map coverage, not acoustic or visual detection."}


def _read_pcm24(path, expected):
    with wave.open(str(path), "rb") as stream:
        if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate(), stream.getnframes()) != (2, 3, RATE, expected):
            raise ValueError("An SFX bus has unexpected PCM dimensions")
        raw = np.frombuffer(stream.readframes(expected), dtype=np.uint8).reshape(-1, 3)
    values = raw[:, 0].astype(np.int32) | (raw[:, 1].astype(np.int32) << 8) | (raw[:, 2].astype(np.int32) << 16)
    values = (values ^ 0x800000) - 0x800000
    return values.reshape(-1, 2).astype(np.float32) / (2 ** 23)


def _ambience(profile, count, cue_ambience, *, seed=73161):
    sound = profile["sound"]
    source_count = math.ceil(count * sound["sfx_pitch"]) + 2
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, 1, (source_count, 2)).astype(np.float32)
    frequencies = np.fft.rfftfreq(source_count, 1 / RATE)
    cutoff = 80 + 1100 * sound["sfx_brightness"]
    low = 1 / np.sqrt(1 + (frequencies / cutoff) ** 4)
    high = frequencies ** 2 / (frequencies ** 2 + 35 ** 2)
    room = np.fft.irfft(np.fft.rfft(noise, axis=0) * (low * high)[:, None], n=source_count, axis=0).astype(np.float32)
    room *= .16 / max(float(np.abs(room).max()), 1e-12)
    coloured, transform = colour_layers({"ambience": room}, sound, RATE)
    result = coloured["ambience"][:count].copy()
    if len(result) != count:
        raise ValueError("Profile-processed ambience does not cover the picture clock")
    fade = min(round(.35 * RATE), count // 2)
    result[:fade] *= np.linspace(0, 1, fade)[:, None]
    result[-fade:] *= np.linspace(1, 0, fade)[:, None]
    result += cue_ambience
    if not np.isfinite(result).all() or float(np.abs(result).max()) >= 1:
        raise ValueError("Combined ambience would clip; reduce authored event levels")
    return result, {"schema": "documentary-demo-ambience/1", "authorship": "Original seeded local filtered-noise room bed plus any documented ambience cues",
                    "profile_sha256": profile["_runtime"]["sha256"], "seed": seed, "source_samples": source_count,
                    "sample_rate": RATE, "sample_count": count, "source_lowpass_hz": cutoff, "source_highpass_hz": 35,
                    "profile_transform": transform, "discarded_tail_samples": len(coloured["ambience"]) - count,
                    "envelope_fade_samples": fade, "listening_review": "not_performed"}


def build_sound(plan, profile_path, outputdir, *, ffmpeg=None, ffprobe=None, cadence=None):
    """Produce original profile score, CC0/procedural cues, four stems and master."""
    profile = load_profile(_local(profile_path))
    plan, voice, inputs, prepared = _check_plan(plan, profile, ffmpeg, ffprobe)
    fps = parse_fps(plan["fps"])
    count = Fraction(plan["total_frames"] * RATE, 1) / fps
    if count.denominator != 1 or count < VOICE_SAMPLES:
        raise ValueError("Picture sound must have an exact 48 kHz endpoint covering all unpadded narration")
    count = int(count)
    document, coverage = make_events(plan, profile, cadence=cadence)

    def from_24(frame):
        return half_up(frame * fps / 24)

    chapter_frames = plan.get("chapter_frames", [from_24(f) for f in (227, 803, 1139)])
    if not isinstance(chapter_frames, list) or len(chapter_frames) != 3 or chapter_frames != sorted(set(chapter_frames)) or any(type(frame) is not int or not 0 < frame < plan["total_frames"] for frame in chapter_frames):
        raise ValueError("This authored story needs its three ordered chapter starts")
    chapters = plan.get("music_chapters", [{"id": "cold_open", "start_frame": 0, "energy": .48},
               *[{"id": name, "start_frame": frame, "energy": energy} for name, frame, energy in zip(
                   ("origin", "crisis", "consequences"), chapter_frames, (.58, .9, .55))],
               {"id": "reflection", "start_frame": plan.get("end_card_frame", from_24(1407)), "energy": .25}])
    drops = plan.get("music_drops", [[max(0, frame - 6), frame + 1] for frame in chapter_frames])
    root = _fresh_directory(outputdir)
    score_dir, cue_dir = root / "score", root / "cues"
    score_dir.mkdir()
    event_path = root / "sfx-events.json"
    _json(event_path, document)
    music, score = synthesize_score(profile, total_frames=plan["total_frames"], fps=plan["fps"], chapters=chapters,
                                    sting_frame=plan.get("title_frame", from_24(177)), drop_frames=drops, seed=73703)
    music_path = score_dir / "music-original.wav"
    _wav(music_path, music)
    del music
    score["rendered_wave"] = {"path": str(music_path), "sha256": digest(music_path), **wav_stats(music_path, expected_samples=count)}
    score_path = score_dir / "score.json"
    _json(score_path, score)
    cues = render_events(event_path, cue_dir, ffmpeg=ffmpeg, cc0_inventory=CC0_INVENTORY, look_profile=profile_path)
    if cues["sample_count"] != count:
        raise ValueError("Cue buses do not match the actual picture clock")
    sources = {event["provenance"]["source"] for event in cues["events"]}
    if not {"vendored_cc0_asset", "procedural_local"} <= sources:
        raise ValueError("The demonstration must actually use both verified CC0 and original procedural SFX")
    for event in cues["events"]:
        if event["provenance"].get("brand_sound", {}).get("profile_sha256") != profile["_runtime"]["sha256"]:
            raise ValueError("A rendered sound cue omitted the current profile's timbre processing")
    ambient, ambient_report = _ambience(profile, count, _read_pcm24(cue_dir / "ambience.wav", count))
    ambient_path = score_dir / "ambience-original.wav"
    _wav(ambient_path, ambient)
    del ambient
    ambient_report.update(path=str(ambient_path), sha256=digest(ambient_path), cue_ambience_sha256=digest(cue_dir / "ambience.wav"))
    ambient_report_path = score_dir / "ambience.json"
    _json(ambient_report_path, ambient_report)
    mixed = mix_audio(voice, music_path, cue_dir / "sfx.wav", ambient_path, root / "mix", samples=count,
                      sub=cue_dir / "sub.wav", voice_prepared=False, ffmpeg=ffmpeg, ffprobe=ffprobe, look_profile=profile_path)
    _unchanged(inputs)
    report = {"schema": "documentary-demo-sound/1", "status": "technical_checks_passed_review_required",
              "profile_sha256": profile["_runtime"]["sha256"], "sound_identity": sound_identity(profile),
              "sample_rate": RATE, "sample_count": count, "total_frames": plan["total_frames"], "fps": plan["fps"],
              "bpm": profile["sound"]["bpm"], "voice_path": str(voice), "master_path": str(root / "mix/mix_master.wav"),
              "aac_path": str(root / "mix/mix_aac_320k.m4a"),
              "stems": {name: str(root / "mix" / (name + ".wav")) for name in ("voice", "music", "sfx", "ambience")},
              "mix_report_path": str(root / "mix/mix_report.json"), "score_report_path": str(score_path),
              "sfx_events_path": str(event_path), "sfx_report_path": str(cue_dir / "cues.json"), "cue_report_path": str(cue_dir / "cues.json"),
              "ambience_report_path": str(ambient_report_path), "event_coverage": coverage, "cue_source_kinds": sorted(sources),
              "source_inputs": inputs, "unpadded_narration_sample_count": VOICE_SAMPLES,
              "narration_padding_in_stem_samples": count - VOICE_SAMPLES,
              "pcm_loudness": mixed["mastering"]["pcm_measurement"], "aac_loudness": mixed["mastering"]["aac_measurement"],
              "reconstruction": mixed["reconstruction"], "listening_review": "not_performed", "network_used": False,
              "scope": "Actual PCM and AAC test-encode measurements; final muxed audio still needs its own meter pass. Stock synthetic voice and procedural instrumentation are not recorded human performances or listening-verified craft scores.",
              "report_path": str(root / "sound-report.json")}
    _json(root / "sound-report.json", report)
    return report
