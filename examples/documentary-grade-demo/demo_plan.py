"""The demo's fixed authored story windows around its measured narration.

This adapts the unchanged timing helper; it does not replace its equation or
pretend the editorial cut positions are recognized word boundaries. Different
narration needs a new authored plan, not silent retiming of this example.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys

FPS = 24
BPM = 140
NARRATION_DURATION = Fraction(2903, 200)
BOUNDS = (0, 27, 49, 87, 115, 149, 171, 197, 234, 275, 298, 322, 349)
WORD_RANGES = ((0, 2), (2, 5), (5, 9), (9, 11), (11, 16), (16, 19),
               (19, 22), (22, 28), (28, 33), (33, 35), (35, 37), (37, 40))
UNITS = ("delay", "hidden-system", "workshop-intake", "seven-handoffs", "workshop-destination",
         "missing-note", "stopped-line", "replace-handoffs", "shared-record", "fewer-steps",
         "clear-ownership", "work-moving-again")


def _timing_module(motion_skill):
    directory = str(Path(motion_skill).resolve() / "scripts")
    if directory not in sys.path:
        sys.path.insert(0, directory)
    module = importlib.import_module("plan_timing")
    if Path(module.__file__).resolve() != Path(directory) / "plan_timing.py":
        raise ValueError("A different plan_timing module is already loaded; use a clean process with this companion")
    return module


def _normalized(text):
    return "".join(re.findall(r"[a-z0-9]+", str(text).casefold()))


def build_demo_plan(audio, *, motion_skill, script_path, ffmpeg=None, ffprobe=None):
    """Return (normalized art/audio plan, unchanged-helper timing plan)."""
    timing = _timing_module(motion_skill)
    script_path = Path(script_path).resolve()
    script_bytes = script_path.read_bytes()
    tokens = script_bytes.decode("utf-8").split()
    expected = (Path(__file__).resolve().parent / "script.txt").read_text(encoding="utf-8").split()
    if tokens != expected or len(tokens) != 40:
        raise ValueError("This authored demo requires its exact forty-word script; changed narration needs a new plan")
    narration = timing.measure_audio(audio["voice_path"], ffmpeg=ffmpeg, ffprobe=ffprobe)
    duration = timing.duration_fraction(narration)
    if duration != NARRATION_DURATION:
        raise ValueError(f"Bundled narration must measure exactly {NARRATION_DURATION} seconds; found {duration}. Do not pad or retime it to fit the demo.")
    supplied = audio["timing"]
    if supplied.get("timing_basis") != "synthetic_timing":
        raise ValueError("The bundled voice requires its actual synthetic_timing artifact, not an invented audio_alignment label")
    if supplied.get("voice_sha256") != narration["sha256"]:
        raise ValueError("Synthetic word cues do not bind this measured narration's exact bytes")
    canonical = json.loads((Path(__file__).resolve().parent / "assets/voice/timing.json").read_text(encoding="utf-8"))["words"]
    words = supplied.get("words")
    if not isinstance(words, list) or len(words) != len(tokens):
        raise ValueError("Actual synthesis timing must cover every word of the exact demo script")
    quantized, previous = [], Fraction(0)
    for index, (token, word) in enumerate(zip(tokens, words)):
        if not isinstance(word, dict) or _normalized(word.get("text", word.get("normalized_text"))) != _normalized(token):
            raise ValueError(f"Synthesis word {index} does not match the canonical script")
        start, end = Fraction(str(word["start"])), Fraction(str(word["end"]))
        if (start, end) != (Fraction(str(canonical[index]["start"])), Fraction(str(canonical[index]["end"]))):
            raise ValueError("Synthetic word cues differ from the bundled voice's actual synthesis timings")
        if not 0 <= previous <= start < end <= duration:
            raise ValueError("Synthesis word times are not increasing intervals inside the measured narration")
        first, last = timing.half_up(start * FPS), timing.half_up(end * FPS)
        if first >= last:
            raise ValueError("A synthesis word has no representable duration on the demo frame grid; do not invent a promoted cue")
        quantized.append({"index": index, "text": token, "start": float(start), "end": float(end),
                          "start_frame": first, "end_frame": last, "timing_basis": "synthetic_timing"})
        previous = end
    segments = []
    for index, (first, last) in enumerate(WORD_RANGES):
        segments.append({"text": " ".join(tokens[first:last]), "start_seconds": str(Fraction(BOUNDS[index], FPS)),
                         "end_seconds": str(duration if index == len(WORD_RANGES) - 1 else Fraction(BOUNDS[index + 1], FPS)),
                         "importance": 1, "timing_basis": "authored_visual_window"})
    raw = timing.build_plan(narration, fps_value=str(FPS), segments=segments, bpm_value=BPM)
    if raw["equation"]["chosen_shots"] != 12 or raw["timing"]["frame_count"] != BOUNDS[-1]:
        raise ValueError("Measured formula/frame budget differs from the authored demo; no override was applied")
    shots = []
    for index, (first, last) in enumerate(WORD_RANGES):
        helper = raw["shots"][index]
        if (helper["start_frame"], helper["end_frame_exclusive"]) != BOUNDS[index:index + 2]:
            raise ValueError("Unchanged timing helper did not preserve the explicit authored frame windows")
        shots.append({"id": f"S{index + 1:02d}", "start_frame": BOUNDS[index], "end_frame": BOUNDS[index + 1],
                      "phrase": segments[index]["text"], "word_indices": list(range(first, last)), "unit": UNITS[index],
                      "window_basis": "authored_visual_window", "timing_scaffold_id": helper["id"]})
    plan = {"schema": "mental-world-demo-plan/1", "fps": str(FPS), "bpm": BPM,
            "width": 1920, "height": 1080, "seed": 13014, "total_frames": BOUNDS[-1],
            "narration": narration, "formula": deepcopy(raw["equation"]), "shot_count": len(shots),
            "script": {"path": str(script_path), "sha256": hashlib.sha256(script_bytes).hexdigest(), "text": script_bytes.decode("utf-8")},
            "words": quantized, "timing_basis": "synthetic_timing", "shots": shots,
            "notice": "Word cues are actual local synthesis times. Shot windows are authored editorial choices, not recognized/forced word alignment. The one-frame ceiling covers all narration samples without padding its formula duration."}
    return plan, raw


def build_manifests(plan, timing_plan, art, *, motion_skill):
    """Adapt concrete authored geometry into existing strict design contracts.

    These comparisons describe the authored plan, never a reviewed final movie.
    No final evidence or passing visual observations are synthesized here.
    """
    _timing_module(motion_skill)
    from compositor.easing import keyframes
    from compositor.renderer import LAYER_DEFAULTS, CAMERA_DEFAULTS, validate_scene
    from validate_choreography import validate as validate_choreography
    from validate_shot_design import validate as validate_design
    from validate_timeline import validate_manifest as validate_timing
    scene = art["scene"]
    validate_scene(scene)
    if (scene["width"], scene["height"], str(scene["fps"]), scene["total_frames"]) != (1920, 1080, "24", plan["total_frames"]):
        raise ValueError("Demo artwork changed the locked 1080p/24fps master budget")
    records = art["shot_records"]
    if [row["id"] for row in records] != [row["id"] for row in plan["shots"]]:
        raise ValueError("Authored art records must cover the exact twelve planned shots in order")
    closest = (None, "S01", "S02", "S03", "S03", "S03", "S04", "S04", "S08", "S05", "S06", "S07")
    ledger = {"schema": "mental-world-shot-design/1", "fps": plan["fps"], "total_frames": plan["total_frames"],
              "expected_shots": plan["shot_count"], "shots": [], "read_holds": [], "boundaries": [],
              "authored_scope": "Original fictional plan and comparisons; visual uniqueness/continuity acceptance is pending actual final-movie review."}
    choreography = {"fps": plan["fps"], "narration_seconds": str(NARRATION_DURATION), "total_frames": plan["total_frames"],
                    "picture_tail_frames": 0, "shots": [], "read_groups": [], "settlement_groups": []}
    directed = deepcopy(timing_plan)
    def meaning(record):
        value = record["meaning"]
        return value["foreground"] if isinstance(value, dict) else value
    def layer_meanings(record):
        result = {}
        for role in ("background", "midground", "foreground"):
            value = record["layer_roles"][role]
            result[role] = (record["meaning"][role] + " Visible layers: " + ", ".join(value)) if isinstance(value, list) else value
        return result
    for index, (shot, record, rendered) in enumerate(zip(plan["shots"], records, scene["shots"])):
        sid, start, end = shot["id"], shot["start_frame"], shot["end_frame"]
        if (rendered["id"], rendered["start_frame"], rendered["end_frame"]) != (sid, start, end):
            raise ValueError("Artwork shot frame bounds differ from the unchanged timing allocation")
        prior = records[:index]
        design = {"tableau_key": record["visual_proposition"], "motif_group": record["motif_group"],
                  "subject_roles": record["subject_roles"], "spatial_structure": record["composition"],
                  "focal_hierarchy": record.get("focal_hierarchy", record["camera_intent"]),
                  "dominant_action": record["dominant_action"], "meaning": meaning(record),
                  "layer_roles": layer_meanings(record)}
        comparisons = [{"prior": other["id"],
                        "composition_delta": f"{sid}: {record['composition']} Previous {other['id']}: {other['composition']}",
                        "action_or_relationship_delta": f"{sid}: {record['dominant_action']} Previous {other['id']}: {other['dominant_action']}",
                        "meaning_delta": f"{sid}: {meaning(record)} Previous {other['id']}: {meaning(other)}"} for other in prior]
        ledger["shots"].append({"id": sid, "start_frame": start, "end_frame": end, "script_unit": shot["phrase"],
                                "design": design, "audit": {"scope": "all_prior_shots", "compared_through": prior[-1]["id"] if prior else None,
                                "closest_prior": closest[index], "same_motif_prior": [other["id"] for other in prior if other["motif_group"] == record["motif_group"]],
                                "comparisons": comparisons}})
        action = {"start_frame": record["action_start_frame"], "settled_from_frame": record["hold_start_frame"]}
        if record.get("contact"):
            action.update(contact_frame=record["contact"]["frame"],
                          first_consequence_frame=record["contact"]["first_consequence_frame"])
        ledger["shots"][-1]["action"] = action
        hold_start, hold_end = record["hold_start_frame"], record["hold_end_frame"]
        if not start <= record["action_start_frame"] <= record["action_end_frame"] <= hold_start < hold_end <= end:
            raise ValueError(f"{sid}: authored action/settlement bounds are inconsistent")
        copies, cues, events = [], [], []
        type_layers = {layer["id"]: layer for layer in rendered["layers"] if layer.get("kind") == "text"}
        described_layers = set()
        for copy in record["visible_copy"]:
            layer = type_layers.get(copy["layer_id"])
            if layer is None or layer.get("text") != copy["text"]:
                raise ValueError(f"{sid}: declared readable copy does not match its actual native text layer")
            described_layers.add(copy["layer_id"])
            first, last = copy["start_frame"], copy["end_frame"]
            # Use exact arithmetic for the mandatory .25 + .3*words duration.
            reading_frames = (Fraction(1, 4) + Fraction(3, 10) * len(copy["text"].split())) * FPS
            minimum = -(-reading_frames.numerator // reading_frames.denominator)
            copies.append({"id": copy["id"], "text": copy["text"], "start_frame": first - start,
                           "end_frame": last - start, "min_read_frames": minimum})
            ledger["read_holds"].append({"id": sid + ":" + copy["id"], "text": copy["text"], "start_frame": first, "end_frame": last})
            for word in layer.get("words", []):
                left, right = max(start, word["start_frame"]), min(end, word["end_frame"])
                if left < right:
                    cues.append({"word": word["text"], "start_frame": left - start, "end_frame": right - start,
                                 "source_start_frame": word["start_frame"], "source_end_frame": word["end_frame"],
                                 "timing_basis": "synthetic_timing"})
        if described_layers != set(type_layers):
            raise ValueError(f"{sid}: every actual native text layer needs an explicit readable-copy record")
        tracks = [("camera", rendered.get("camera", {}), CAMERA_DEFAULTS, "Ambient perspective drift carries depth without substituting for the meaningful action.")]
        tracks.extend((layer["role"], layer, LAYER_DEFAULTS, record["dominant_action"]) for layer in rendered["layers"])
        for role, track, defaults, purpose in tracks:
            rows = track.get("keyframes", [])
            for before, after in zip(rows, rows[1:]):
                first, last = max(start, before["frame"]), min(end, after["frame"])
                if first >= last:
                    continue
                a, b = keyframes(track, first, defaults), keyframes(track, last, defaults)
                changed = [key for key in defaults if a[key] != b[key]
                           and not (track.get("kind") == "text" and key == "opacity")]
                if not changed:
                    continue
                if role in {"camera", "atmosphere"}:
                    phase = "ambient"
                elif first >= hold_end:
                    phase = "exit"
                else:
                    phase = "entrance" if first == start else "action"
                events.append({"layer": "background" if role == "atmosphere" else role,
                               "property": track.get("id", "camera") + ":" + ",".join(changed),
                               "start_frame": first - start, "end_frame": last - start,
                               "from": {key: a[key] for key in changed}, "to": {key: b[key] for key in changed},
                               "phase": phase, "purpose": purpose})
        transition = None
        if index < len(records) - 1:
            item = scene["transitions"][index]
            frames = item["end_frame"] - item["start_frame"]
            transition = {"type": item["type"], "duration_frames": frames,
                          "reason": art["boundary_records"][index]["semantic_cause"],
                          "anchor": art["boundary_records"][index]["handoff"]["incoming_anchor"]}
            if frames:
                transition["global_window"] = {"start_frame": item["start_frame"], "end_frame": item["end_frame"]}
            directed["shots"][index]["transition_to_next"] = {"id": item["type"], "duration_frames": frames, "reason": transition["reason"]}
        directed["shots"][index]["direction_status"] = "authored_plan_pending_final_visual_review"
        choreography["shots"].append({"id": sid, "kind": "shot", "unit": shot["unit"], "start_frame": start, "end_frame": end,
                                       "layers": {key: {"purpose": value} for key, value in layer_meanings(record).items()},
                                       "hold": {"start_frame": hold_start - start, "end_frame": hold_end - start},
                                       "events": events, "copy": copies, "word_cues": cues, "transition": transition})
    for index, record in enumerate(art["boundary_records"]):
        transition = scene["transitions"][index]
        first, cut, last = (transition[key] for key in ("start_frame", "cut_frame", "end_frame"))
        if first == cut == last:
            first, last = cut - 1, cut + 1
        ledger["boundaries"].append({"id": f"B{index + 1:02d}", "from": transition["from"], "to": transition["to"],
                                      "start_frame": first, "cut_frame": cut, "end_frame": last, "operation": transition["type"],
                                      "semantic_cause": record["semantic_cause"], "motion_path": record["motion_path"],
                                      "handoff": deepcopy(record["handoff"]), "protected_copy": deepcopy(record.get("protected_copy", [])),
                                      "render_transition": deepcopy(transition)})
    reports = {"timing": validate_timing(directed, require_directed=True),
               "shot_design": validate_design(ledger, stage="plan", expected_shots=plan["shot_count"]),
               "choreography": validate_choreography(choreography, expected_shots=plan["shot_count"])}
    bad = {key: value for key, value in reports.items() if value["status"] != "valid"}
    if bad:
        import json
        raise ValueError("Actual authored demo failed existing plan gates: " + json.dumps(bad, indent=2))
    return ledger, choreography, directed, reports
