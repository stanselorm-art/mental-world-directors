#!/usr/bin/env python3
"""Exercise choreography boundaries and approved-world lookup with small real cases."""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
from validate_choreography import validate
from world_lookup import load_catalogue, result_record, select


def fixture() -> dict:
    shots = []
    for i in range(2):
        shots.append({
            "id": f"S{i + 1}", "kind": "shot", "unit": "Price depends on perspective" if i else "A clock makes accumulated value visible",
            "start_frame": i * 45, "end_frame": (i + 1) * 45,
            "layers": {"background": {"purpose": "A ritual mechanism makes time feel ordered"},
                       "midground": {"purpose": "A geared track accumulates units of value"},
                       "foreground": {"purpose": "An exact number reveals the perceived price"}},
            "events": [
                {"layer": "background", "phase": "ambient", "start_frame": 0, "end_frame": 45, "property": "rotation", "from": 0, "to": 3, "purpose": "Keep the world's slow mechanism alive"},
                {"layer": "foreground", "phase": "entrance", "start_frame": 0, "end_frame": 10, "property": "scale", "from": 0.8, "to": 1, "purpose": "Resolve attention on the value"},
                {"layer": "midground", "phase": "action", "start_frame": 10, "end_frame": 20, "property": "count", "from": 0, "to": 30, "purpose": "Convert time to purchasing value"},
            ],
            "hold": {"start_frame": 20, "end_frame": 35},
            "copy": [{"id": "price", "text": "$30", "start_frame": 20, "end_frame": 40, "min_read_frames": 18}],
            "word_cues": [{"word": "thirty", "start_frame": 19, "end_frame": 25}],
            "transition": {"type": "foreground_match_cut", "duration_frames": 4, "anchor": "Same round price token", "reason": "Carry identical value into a different scale of wealth"} if i == 0 else None,
        })
    return {"fps": 30, "total_frames": 90, "narration_seconds": 3, "shots": shots}


def continuous_fixture() -> dict:
    data = fixture()
    first, second = data["shots"]
    first["copy"] = [{"id": "perspective", "text": "PERSPECTIVE", "start_frame": 30, "end_frame": 45, "min_read_frames": 30, "read_group": "continuous-title"}]
    second["copy"] = [{"id": "perspective", "text": "PERSPECTIVE", "start_frame": 0, "end_frame": 25, "min_read_frames": 30, "read_group": "continuous-title"}]
    data["read_groups"] = [{"id": "continuous-title", "text": "PERSPECTIVE", "min_read_frames": 35,
                            "continuity_reason": "The title remains pinned and unobscured while the world changes behind it",
                            "segments": [{"shot_id": "S1", "copy_id": "perspective"}, {"shot_id": "S2", "copy_id": "perspective"}]}]
    return data


def settlement_fixture() -> dict:
    data = fixture()
    for shot in data["shots"]:
        shot.update(unit="The same calendar accumulates days", settlement_group="calendar", hold=None)
    data["shots"][0]["events"][2]["end_frame"] = 45
    data["settlement_groups"] = [{"id": "calendar", "unit": "The same calendar accumulates days",
                                  "reason": "A detail cut preserves the same phrase clock; the calendar settles in the second view",
                                  "shot_ids": ["S1", "S2"], "hold": {"start_frame": 65, "end_frame": 80}}]
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results = []
    def check(name, fn):
        try:
            if fn() is not True:
                raise AssertionError("Expected check to pass")
            results.append({"check": name, "status": "passed"})
        except Exception as exc:
            results.append({"check": name, "status": "FAILED", "error": str(exc)})
    def bad(name, mutation, source=None):
        def run():
            doc = copy.deepcopy(source if source is not None else fixture())
            mutation(doc)
            return validate(doc, 2)["status"] == "invalid"
        check(name, run)

    check("Complete two-shot choreography with ambient motion during holds", lambda: validate(fixture(), 2)["status"] == "valid")
    check("Declared expected shot count enforced", lambda: validate(fixture(), 3)["status"] == "invalid")
    for invalid in [0, -1, True, float("nan"), float("inf"), "0/1"]:
        bad(f"Reject invalid FPS {invalid}", lambda d, v=invalid: d.update(fps=v))
    for fps in ["30000/1001", {"numerator": 30000, "denominator": 1001}]:
        check(f"Exact rational FPS accepts its ceil frame budget: {fps}", lambda fps=fps: validate(dict(fixture(), fps=fps), 2)["status"] == "valid")
    bad("Reject a one-frame editorial gap", lambda d: d["shots"][1].update(start_frame=46))
    bad("Reject a one-frame overlap", lambda d: d["shots"][1].update(start_frame=44))
    bad("Reject counting an entrance as a shot", lambda d: d["shots"][0].update(kind="entrance"))
    bad("Reject duplicate shot ID", lambda d: d["shots"][1].update(id="S1"))
    bad("Reject missing layer meaning", lambda d: d["shots"][0]["layers"]["midground"].update(purpose=" "))
    bad("Reject entrance extending into readable hold", lambda d: d["shots"][0]["events"][1].update(end_frame=24))
    bad("Reject zero rendered held frames", lambda d: d["shots"][0].update(hold={"start_frame": 20, "end_frame": 20}))
    bad("Reject hold entirely consumed by outgoing transition", lambda d: d["shots"][0].update(hold={"start_frame": 41, "end_frame": 45}))
    bad("Reject word cue outside its shot", lambda d: d["shots"][0]["word_cues"][0].update(end_frame=46))
    bad("Reject nonfinite event parameter", lambda d: d["shots"][0]["events"][0].update(to=float("nan")))
    bad("Reject unsupported transition", lambda d: d["shots"][0]["transition"].update(type="spin"))
    bad("Reject reasonless transition", lambda d: d["shots"][0]["transition"].update(reason=""))
    bad("Reject unreadable isolated copy", lambda d: d["shots"][0]["copy"][0].update(min_read_frames=21))
    check("Continuous readable title may span two shorter shots", lambda: validate(continuous_fixture(), 2)["status"] == "valid")
    bad("Interrupted read-group durations cannot be summed", lambda d: d["shots"][1]["copy"][0].update(start_frame=1), continuous_fixture())
    bad("Changed words are not a continuous read", lambda d: d["shots"][1]["copy"][0].update(text="WEALTH"), continuous_fixture())
    bad("Read group cannot lower member read budget", lambda d: (d["read_groups"][0].update(min_read_frames=1), d["shots"][0]["copy"][0].update(min_read_frames=41)), continuous_fixture())
    bad("Reject padded audio duration without declared picture tail", lambda d: d.update(narration_seconds=2.9))
    check("Explicit justified picture tail stays outside narration duration", lambda: validate(dict(fixture(), narration_seconds=2.9, picture_tail_frames=3, picture_tail_reason="Let the final word settle visually"), 2)["status"] == "valid")
    bad("Reject unexplained picture tail", lambda d: d.update(narration_seconds=2.9, picture_tail_frames=3))
    check("Subframe coverage uses ceil without padding one more frame", lambda: validate(dict(fixture(), narration_seconds="2.999"), 2)["status"] == "valid")
    bad("Reject narration requiring an additional covered frame", lambda d: d.update(narration_seconds="3.001"))
    check("A declared continuous action settles after two editorial views", lambda: validate(settlement_fixture(), 2)["status"] == "valid")
    bad("Reject sequence hold before the last major action ends", lambda d: d["settlement_groups"][0]["hold"].update(start_frame=64), settlement_fixture())
    bad("Reject missing settlement member", lambda d: d["settlement_groups"][0].update(shot_ids=["S1", "missing-shot"]), settlement_fixture())
    def settlement_gap():
        doc = settlement_fixture()
        middle = copy.deepcopy(fixture()["shots"][1])
        middle["id"] = "intervening-view"
        final = doc["shots"][1]
        final.update(start_frame=90, end_frame=135)
        doc["shots"].insert(1, middle)
        doc.update(total_frames=135, narration_seconds=4.5)
        doc["settlement_groups"][0]["hold"] = {"start_frame": 110, "end_frame": 125}
        report = validate(doc, 3)
        return report["status"] == "invalid" and any("settlement_groups[0]: member shots have a gap" in item for item in report["errors"])
    check("Settlement cannot skip an intervening editorial view", settlement_gap)
    def centered_fixture():
        doc = fixture()
        doc["shots"][0]["hold"] = {"start_frame": 42, "end_frame": 45}
        doc["shots"][0]["transition"].update(type="dissolve", global_window={"start_frame": 43, "end_frame": 47})
        return doc
    check("Explicit centered bridge retains its real pre-transition held frame", lambda: validate(centered_fixture(), 2)["status"] == "valid")
    bad("Reject global transition window with wrong duration", lambda d: d["shots"][0]["transition"]["global_window"].update(end_frame=48), centered_fixture())
    bad("Reject transition window outside adjacent cut", lambda d: d["shots"][0]["transition"].update(global_window={"start_frame": 46, "end_frame": 50}), centered_fixture())

    for operation in ("fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"):
        def six_meanings(operation=operation):
            doc = fixture()
            doc["shots"][0]["transition"]["type"] = operation
            return validate(doc, 2)["status"] == "valid"
        check(f"Documentary upgrade preserves the transition vocabulary: {operation}", six_meanings)
    bad("Atmosphere cannot replace the semantic midground", lambda d: d["shots"][0]["layers"].update(midground={"purpose": ""}, atmosphere={"purpose": "Dust gives depth"}))
    bad("Finishing metadata cannot excuse a missing settlement hold", lambda d: (d["shots"][0].update(hold=None), d.update(finishing={"grain": 0.01})))

    catalogue = load_catalogue()
    check("Catalogue contains the supplied 300 records", lambda: len(catalogue["aesthetics"]) == 300)
    angura = select(catalogue, names=["Angura Kei"])[0]
    divine = select(catalogue, names=["Divine Machinery"])[0]
    check("Manual Angura assignment keeps Horror", lambda: angura["approvedWorldId"] == "fantasy-x-punk-horror" and angura["source"] == "manual-override")
    check("World lookup excludes superseded Angura prediction", lambda: not select(catalogue, names=["Angura Kei"], worlds=["fantasy-x-punk"]))
    check("World lookup respects exact approved ID", lambda: select(catalogue, names=["Angura Kei"], worlds=["fantasy-x-punk-horror"])[0]["id"] == angura["id"])
    check("Exact-name lookup normalises case and whitespace only", lambda: select(catalogue, names=["  ANGURA   KEI "])[0]["id"] == angura["id"] and not select(catalogue, names=["Angura"]))
    check("Image availability distinguishes filename from remote reference", lambda: result_record(angura)["imageAvailability"]["status"] == "filename_only" and result_record(divine)["imageAvailability"]["status"] == "remote_reference_url")
    check("Lookup never claims a referenced image was inspected", lambda: result_record(divine)["imageAvailability"]["visuallyInspected"] is False)
    def invalid_world():
        try:
            select(catalogue, worlds=["fantasy-punk"])
        except ValueError:
            return True
        return False
    check("Unknown world ID is rejected instead of guessed", invalid_world)

    report = {"total": len(results), "passed": sum(r["status"] == "passed" for r in results), "results": results,
              "limit": "Checks cover deterministic structure and lookup. They do not certify a film's aesthetic quality."}
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    sys.stdout.write(payload)
    return 0 if report["total"] == report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
