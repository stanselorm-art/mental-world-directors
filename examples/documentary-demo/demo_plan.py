"""Measured, frame-exact plan for the original sixty-second fictional story.

The unchanged approved equation chooses fifty shots. These authored windows
then place those shots on real word starts from the bundled synthesis result.
No silence, narration retiming, smaller shot count or alignment label is invented.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "skills/direct-mental-world-motion/scripts"))
import plan_timing as timing
from demo_art import BLUEPRINTS

FPS = 24
DURATION = Fraction(6013, 100)
CUT_WORDS = (0, 3, 8, 10, 14, 18, 24, 27, 30, 33, 37, 41, 45, 49,
             53, 56, 59, 62, 67, 71, 73, 75, 77, 80, 82, 83, 86, 88,
             92, 96, 100, 102, 105, 108, 111, 114, 119, 121, 124, 128,
             133, 139, 142, 146, 149, 151, 155, 159, 163, 166)


def normalized(text):
    return "".join(re.findall(r"[a-z0-9]+", str(text).casefold()))


def reading_frames(text):
    return timing.ceil_frames((Fraction(1, 4) + Fraction(3, 10) * len(text.split())) * FPS)


def handoff_state(pose, frame, fps):
    """Sample a real pose and express its derivatives in the ledger's seconds.

    Pose evaluation uses global frames. The centred 0.02-frame sample interval
    therefore lasts 0.02/fps seconds, including at noninteger rational FPS.
    Historical rendered evidence is not rewritten when producing a new ledger.
    """
    rate = Fraction(str(fps))
    if rate <= 0:
        raise ValueError("Handoff frame rate must be positive")
    half_step = Fraction(1, 100)
    center = Fraction(str(frame))
    state = dict(pose(frame))
    earlier = pose(float(center - half_step))
    later = pose(float(center + half_step))
    per_second = float(rate / (2 * half_step))
    for coordinate, derivative in (("x", "vx"), ("y", "vy"),
                                   ("scale", "scale_rate"), ("rotation", "omega")):
        state[derivative] = (later[coordinate] - earlier[coordinate]) * per_second
    return state


def build_demo_plan(audio, *, bpm, fps=FPS, ffmpeg=None, ffprobe=None):
    if fps not in (24, 30):
        raise ValueError("This measured demo supports 24 or 30 master frames per second")
    if bpm not in (100, 140):
        raise ValueError("The supplied demo kits declare 100 or 140 BPM; use a newly authored plan for another kit")
    script_bytes = (HERE / "script.txt").read_bytes()
    tokens = script_bytes.decode("utf-8").split()
    source = json.loads((HERE / "assets/voice/timing.json").read_text())
    narration = timing.measure_audio(audio["voice_path"], ffmpeg=ffmpeg, ffprobe=ffprobe)
    duration = timing.duration_fraction(narration)
    if duration != DURATION or len(tokens) != 171:
        raise ValueError("This authored plan needs its exact 171-word, unpadded 60.13-second narration")
    supplied = audio["timing"]
    if supplied["timing_basis"] != "synthetic_timing" or supplied["voice_sha256"] != narration["sha256"]:
        raise ValueError("Synthetic timings must bind the exact measured voice bytes")
    if source["script_sha256"] != hashlib.sha256(script_bytes).hexdigest():
        raise ValueError("The original script changed; this fixture must be re-authored explicitly")
    words = []
    previous = Fraction(0)
    if len(supplied["words"]) != len(tokens):
        raise ValueError("Every spoken word needs its original synthesis timing")
    for index, (token, word, original) in enumerate(zip(tokens, supplied["words"], source["words"])):
        first, last = Fraction(str(word["start"])), Fraction(str(word["end"]))
        if (first, last) != (Fraction(str(original["start"])), Fraction(str(original["end"]))):
            raise ValueError("Word cues differ from the actual utterance's saved segment boundaries")
        if normalized(word.get("text", word.get("normalized_text"))) != normalized(token) or not previous <= first < last <= duration:
            raise ValueError(f"Invalid word interval or script match at word {index}")
        a, b = timing.half_up(first * fps), timing.half_up(last * fps)
        words.append({"index": index, "text": token, "normalized_text": normalized(token),
                      "start": float(first), "end": float(last), "start_frame": a, "end_frame": b,
                      "renderable_interval": b > a, "timing_basis": "synthetic_timing",
                      "first_syllable_stress": original["first_syllable_stress"]})
        previous = last
    bounds = [0] + [words[index]["start_frame"] for index in CUT_WORDS[1:]] + [timing.ceil_frames(duration * fps)]
    segments = []
    for index, first in enumerate(CUT_WORDS):
        last = CUT_WORDS[index + 1] if index + 1 < len(CUT_WORDS) else len(tokens)
        segments.append({"text": " ".join(tokens[first:last]), "start_seconds": str(Fraction(bounds[index], fps)),
                         "end_seconds": str(duration if index == 49 else Fraction(bounds[index + 1], fps)),
                         "importance": 1, "timing_basis": "authored_visual_window"})
    raw = timing.build_plan(narration, fps_value=str(fps), segments=segments, bpm_value=bpm)
    if raw["equation"]["chosen_shots"] != 50 or raw["timing"]["frame_count"] != {24: 1444, 30: 1804}[fps]:
        raise ValueError("The unchanged formula or measured picture budget differs; no override is applied")
    shots = []
    for index, first in enumerate(CUT_WORDS):
        last = CUT_WORDS[index + 1] if index < 49 else len(tokens)
        helper = raw["shots"][index]
        if (helper["start_frame"], helper["end_frame_exclusive"]) != (bounds[index], bounds[index + 1]):
            raise ValueError("The timing helper did not preserve the authored word-boundary windows")
        headline, hero, context, component, meaning = BLUEPRINTS[index]
        shots.append({"id": f"S{index + 1:02d}", "start_frame": bounds[index], "end_frame": bounds[index + 1],
                      "phrase": segments[index]["text"], "word_indices": list(range(first, last)),
                      "unit": f"proposition-{index + 1:02d}", "headline": headline, "component": component,
                      "window_basis": "authored_visual_window", "timing_scaffold_id": helper["id"],
                      "cut_word": words[first], "meaning": meaning})
    plan = {"schema": "documentary-demo-plan/1", "fps": str(fps), "bpm": bpm,
            "width": 1920, "height": 1080, "seed": 61027, "total_frames": bounds[-1],
            "voice_path": str(Path(audio["voice_path"]).resolve()), "narration": narration,
            "formula": deepcopy(raw["equation"]), "shot_count": len(shots),
            "script": {"path": str(HERE / "script.txt"), "sha256": hashlib.sha256(script_bytes).hexdigest(), "text": script_bytes.decode("utf-8")},
            "words": words, "timing_basis": "synthetic_timing", "shots": shots,
            "chapter_frames": [bounds[index] for index in (6, 28, 40)],
            "title_frame": bounds[5], "end_card_frame": bounds[49],
            "notice": "Actual local synthesis word times; authored editorial windows. Zero-frame rounded articles remain in the timing evidence and are not promoted into invented highlight intervals. Synthesis stress flags are not independent human prosody assessment."}
    return plan, raw


def build_manifests(plan, raw, scene, records, *, asset_root):
    """Validate real copy/geometry against the unchanged production contracts."""
    from compositor.renderer import Renderer
    from validate_timeline import validate_manifest
    from validate_shot_design import validate as validate_design
    from validate_choreography import validate as validate_choreography
    renderer = Renderer(scene, asset_root)
    ledger = {"schema": "mental-world-shot-design/1", "fps": plan["fps"], "total_frames": plan["total_frames"],
              "expected_shots": 50, "shots": [], "read_holds": [], "boundaries": [],
              "authored_scope": "Authored geometry and source integrity; final visual uniqueness and boundary review are separate evidence."}
    choreography = {"fps": plan["fps"], "narration_seconds": str(DURATION), "total_frames": plan["total_frames"],
                    "picture_tail_frames": 0, "shots": [], "read_groups": [], "settlement_groups": []}
    directed = deepcopy(raw)
    disclosure = "ASTER RELAY  /  FICTIONAL STORY"
    group = {"id": "fiction-disclosure", "text": disclosure, "min_read_frames": reading_frames(disclosure),
             "continuity_reason": "Identical plane, global camera curve and profile in every shot; one protected full-opacity overlay remains above the registered world transfer.", "segments": []}
    chart_group = {"id": "coverage-chart", "text": records[21]["visible_copy"],
                   "min_read_frames": reading_frames(records[21]["visible_copy"]),
                   "continuity_reason": "The exact information plane and global camera curve carry from parcel growth into dashboard reporting; labels, values, reveal clock and position are unchanged.", "segments": []}
    ledger["read_holds"].append({"id": "fiction-disclosure", "text": disclosure, "start_frame": 0, "end_frame": plan["total_frames"]})
    for index, (shot, record, rendered) in enumerate(zip(plan["shots"], records, renderer.scene["shots"])):
        sid, start, end = shot["id"], shot["start_frame"], shot["end_frame"]
        prior = records[:index]
        incoming_motion = scene["transitions"][index-1] if index else None
        action = ((" ".join(row["meaning"] for row in incoming_motion["anchor_transfers"]) + " ") if incoming_motion else "") + record["authored_action"]
        design = {"tableau_key": f"{record['hero']}-with-{record['context']}-{record['component']}",
                  "motif_group": record["motif_group"], "subject_roles": record["subject_roles"],
                  "spatial_structure": record["composition"], "focal_hierarchy": "foreground information, physical hero, distant context, small atmospheric plane",
                  "dominant_action": action, "meaning": record["meaning"], "layer_roles": record["layers"]}
        comparisons = [{"prior": other["id"], "composition_delta": record["composition"] + "; previous: " + other["composition"],
                        "action_or_relationship_delta": action + f" Previously {other['hero']} related to {other['context']} through {other['component']}.",
                        "meaning_delta": record["meaning"] + " Previously: " + other["meaning"]} for other in prior]
        ledger["shots"].append({"id": sid, "start_frame": start, "end_frame": end, "script_unit": shot["phrase"], "design": design,
             "audit": {"scope": "all_prior_shots", "compared_through": prior[-1]["id"] if prior else None,
                       "closest_prior": next((item["id"] for item in reversed(prior) if item["motif_group"] == record["motif_group"]), prior[-1]["id"] if prior else None),
                       "same_motif_prior": [item["id"] for item in prior if item["motif_group"] == record["motif_group"]], "comparisons": comparisons},
             "action": {"start_frame": start, "settled_from_frame": record["action_end_frame"]}})
        copies = [{"id": "disclosure", "text": disclosure, "start_frame": 0, "end_frame": end - start,
                   "min_read_frames": reading_frames(disclosure), "read_group": "fiction-disclosure"}]
        group["segments"].append({"shot_id": sid, "copy_id": "disclosure"})
        visible = record["visible_copy"]
        if visible:
            first, last = record["copy_start_frame"], record["copy_end_frame"]
            copy = {"id": "information", "text": visible, "start_frame": first - start, "end_frame": last - start,
                    "min_read_frames": reading_frames(visible)}
            if index in (21, 22):
                copy["read_group"] = "coverage-chart"
                chart_group["segments"].append({"shot_id": sid, "copy_id": "information"})
                if index == 21:
                    ledger["read_holds"].append({"id": "coverage-chart", "text": visible, "start_frame": first, "end_frame": records[22]["copy_end_frame"]})
            else:
                ledger["read_holds"].append({"id": sid + ":information", "text": visible, "start_frame": first, "end_frame": last})
            copies.append(copy)
        duration = end - start
        action_end = record["action_end_frame"] - start
        incoming_states = None
        if incoming_motion:
            bound_transition = renderer.scene["transitions"][index-1]
            pair = renderer.scene["shots"][index-1:index+1]
            incoming_states = [{"layers": [row["outgoing_layer"], row["incoming_layer"]],
                                "at_cut": renderer.transfer(bound_transition, row, *pair, start, pixels=False)[0],
                                "at_settlement": renderer.transfer(bound_transition, row, *pair, incoming_motion["end_frame"], pixels=False)[0]}
                               for row in bound_transition["anchor_transfers"]]
        events = [{"layer": "midground", "property": "registered object silhouette and pose" if incoming_motion else "hero translation and rotation", "start_frame": 0, "end_frame": action_end,
                   "from": {"global_frame": start, "registered_objects": incoming_states,
                            "entry_vectors": record["entry_vectors"]},
                   "to": {"global_frame": start+action_end, "registered_objects": incoming_states,
                          "settled_geometry": record["settled_geometry"]},
                   "phase": "entrance", "purpose": action},
                  {"layer": "camera", "property": "global perspective curve", "start_frame": 0, "end_frame": duration,
                   "from": {"time": start}, "to": {"time": end}, "phase": "ambient", "purpose": "One shared, profile-eased camera curve alternates story-led movements and deliberate holds, preserving carried copy and three physical depth ratios."}]
        if record["component"] != "type" and index != 22:
            content = next(item for item in rendered["layers"] if item["id"] == "information")
            reveal = max(1, min(duration, content["end_frame"] - start - 1))
            events.append({"layer": "foreground", "property": "component reveal", "start_frame": 0, "end_frame": reveal,
                           "from": 0, "to": 1, "phase": "action", "purpose": "Reveal the plotted route, rule, numeral or exact logo using the profile motion personality."})
            action_end = max(action_end, reveal)
        cues = []
        for word in record["timed_words"]:
            a, b = max(start, word["start_frame"]), min(end, word["end_frame"])
            if a < b:
                cues.append({"word": word["text"], "start_frame": a - start, "end_frame": b - start,
                             "source_start_frame": word["start_frame"], "source_end_frame": word["end_frame"], "timing_basis": "synthetic_timing"})
        transition = None
        if index < 49:
            item = scene["transitions"][index]
            transition = {"type": item["type"], "duration_frames": item["end_frame"] - item["start_frame"],
                          "reason": record["meaning"] + " The next proposition follows: " + records[index + 1]["meaning"],
                          "anchor": item["anchor_transfers"][0]["outgoing_object"] + " → " + item["anchor_transfers"][0]["incoming_object"] + "; one registered source-plane centre",
                          "global_window": {"start_frame": item["start_frame"], "end_frame": item["end_frame"]}}
            directed["shots"][index]["transition_to_next"] = {"id": item["type"], "duration_frames": transition["duration_frames"], "reason": transition["reason"]}
        hold_end = scene["transitions"][index]["start_frame"] - start if index < 49 else duration
        choreography["shots"].append({"id": sid, "kind": "shot", "unit": shot["unit"], "start_frame": start, "end_frame": end,
                                     "layers": {key: {"purpose": value} for key, value in record["layers"].items()},
                                     "hold": {"start_frame": action_end, "end_frame": hold_end}, "events": events, "copy": copies,
                                     "word_cues": cues, "transition": transition})
        directed["shots"][index]["direction_status"] = "authored_plan_pending_final_visual_review"
    choreography["read_groups"] = [group, chart_group]
    for index, transition in enumerate(scene["transitions"]):
        cut, typ = transition["cut_frame"], transition["type"]
        protected = [{"id": item["id"], "strategy": "persistent_overlay",
                      "implementation": "Copy is excluded from world masks and composited above moving objects. One painted-bounds surface grows and settles; blank material turns over before the cut while complete text rows and graphics retain their original backing without stacked alpha. Editorial ownership is selected at the output-frame centre; geometry keeps fractional camera samples. Identical carried chart/disclosure planes retain their exact cue clock."}
                     for item in ledger["read_holds"] if item["start_frame"] < transition["end_frame"] and item["end_frame"] > transition["start_frame"]]
        rendered_transition = renderer.scene["transitions"][index]
        pair = renderer.scene["shots"][index:index+2]
        anchor = rendered_transition["anchor_transfers"][0]
        def pose(frame):
            transform, size, depth = renderer.transfer(rendered_transition, anchor, *pair, frame, pixels=False)
            return {"x": transform["x"]/scene["width"], "y": transform["y"]/scene["height"],
                    "scale": transform["scale_x"]*size[0]/scene["width"],
                    "rotation": transform["rotation"], "opacity": transform["opacity"]}
        state = handoff_state(pose, cut, plan["fps"])
        ledger["boundaries"].append({"id": f"B{index + 1:02d}", "from": transition["from"], "to": transition["to"],
              "start_frame": transition["start_frame"], "cut_frame": cut, "end_frame": transition["end_frame"], "operation": typ,
              "semantic_cause": records[index]["meaning"] + " Then: " + records[index + 1]["meaning"],
              "motion_path": " ".join(row["meaning"] for row in transition["anchor_transfers"]) + " Each pair uses one continuously positioned, scaled, rotated and silhouette-registered plane; the camera follows the shared global clock.",
              "handoff": {"frame": cut, "kind": "object", "owner": "shared",
                          "outgoing_anchor": anchor["outgoing_object"] + " registered source-plane centre",
                          "incoming_anchor": anchor["incoming_object"] + " registered source-plane centre",
                          "out_state": state, "in_state": deepcopy(state)},
              "protected_copy": protected, "render_transition": deepcopy(transition)})
    reports = {"timing": validate_manifest(directed, require_directed=True),
               "shot_design": validate_design(ledger, stage="plan", expected_shots=50),
               "choreography": validate_choreography(choreography, expected_shots=50)}
    failures = {key: value for key, value in reports.items() if value["status"] != "valid"}
    if failures:
        raise ValueError("Authored plan fails existing gates: " + json.dumps(failures, indent=2))
    return ledger, choreography, directed, reports
