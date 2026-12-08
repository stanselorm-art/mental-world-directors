#!/usr/bin/env python3
"""Post-render audio measurements and confined documentary review annotations.

The original pipeline project is read-only. This helper independently meters
the final encoded movie, counts/hashes all four actual stems, replays the saved
mastering graph, verifies selected CC0/procedural cue provenance, and copies the
three cue buses into a separate annotation directory. It performs supplementary
quality_triage(review_evidence=False): existing native extraction is preserved,
not repeated. Missing text/logo observations remain unverified.

This is measurement and authored-event evidence, never a listening assessment.
No rubric score, performance approval, semantic detection or rights guarantee is
created. All sounds, source licences and executables are already local.

    python examples/documentary-demo/verify_audio.py --project outputs/northvale --out outputs/northvale-audio-review

Public prepare_audio_review(project, output_dir, *, ffmpeg=None, triage=True)
accepts a VerifiedProject or a path, requires completed review, and returns a
report including every generated evidence file. The returned annotations_path
is directly compatible with the existing quality_triage API.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from fractions import Fraction
import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "skills/direct-mental-world-motion/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

# Load this exact sibling without adding its whole directory to the process's
# search path. The older documentary-grade-demo has different demo_art and
# demo_plan modules; importing this review helper must not redirect their later
# imports. Keep the conventional export_demo identity for VerifiedProject
# instances supplied by callers, and refuse an unrelated module under that name.
_export_path = HERE / "export_demo.py"
if "export_demo" in sys.modules:
    if Path(sys.modules["export_demo"].__file__).resolve() != _export_path:
        raise ValueError("A different export_demo module is already loaded")
else:
    _export_spec = importlib.util.spec_from_file_location("export_demo", _export_path)
    _export_module = importlib.util.module_from_spec(_export_spec)
    sys.modules[_export_spec.name] = _export_module
    try:
        _export_spec.loader.exec_module(_export_module)
    except BaseException:
        sys.modules.pop(_export_spec.name, None)
        raise

from export_demo import (VerifiedProject, read_project, read_json, write_json,
                         sha256, local_path, _fresh_directory, _media, _verified_copy)
from cc0_sfx import load_inventory, require_asset
from look_profile import load_profile
from media_tools import resolve_tool, tool_command
from mix_audio import (STEMS, SUM_GRAPH, _Runner, _master_filter, _reconstruct,
                       parse_ebur128, wav_stats)
from validate_shot_design import plan_digest


def record(path):
    path = local_path(path)
    return {"path": str(path), "sha256": sha256(path), "size_bytes": path.stat().st_size}


def _measured_record(path, expected, samples):
    measured = wav_stats(path, expected_samples=samples)
    for field in ("sha256", "pcm_sha256", "sample_count", "sample_rate", "channels", "bits_per_sample", "format_tag"):
        if measured.get(field) != expected.get(field):
            raise ValueError("Actual audio differs from its recorded " + field + ": " + str(path))
    return measured


def _safe_master_graph(report, samples):
    """Rebuild only the known numeric master graph; never execute arbitrary text."""
    mastering = report.get("mastering", {})
    selected = mastering.get("selected_attempt")
    attempts = mastering.get("attempts", [])
    matches = [item for item in attempts if item.get("attempt") == selected]
    if type(selected) is not int or len(matches) != 1:
        raise ValueError("Mix report lacks a unique selected mastering pass")
    chosen = matches[0]
    first = chosen.get("first_pass", {})
    for key in ("input_i", "input_lra", "input_tp", "input_thresh", "target_offset"):
        value = first.get(key)
        if (not isinstance(value, (int, float, str)) or isinstance(value, bool) or
                not re.fullmatch(r"-?\d+(?:\.\d+)?", str(value)) or not math.isfinite(float(value)) or not -200 <= float(value) <= 200):
            raise ValueError("Mastering measurements must be finite numeric literals")
    ceiling = chosen.get("requested_true_peak_dbtp")
    if type(ceiling) not in (int, float) or not -6 <= ceiling <= -1:
        raise ValueError("Mastering ceiling is outside the recorded local algorithm")
    chain = _master_filter(first, ceiling, samples)
    reconstruction = report.get("reconstruction", {})
    if (mastering.get("master_filter") != chain or reconstruction.get("master_filter") != chain or
            reconstruction.get("sum_filter") != SUM_GRAPH or chosen.get("master_filter") != chain):
        raise ValueError("Saved graph differs from the allowed numeric reconstruction")
    return chain


class _SourceRunner(_Runner):
    """Reuse the real mixer replay with read-only absolute original stem inputs."""
    def __init__(self, executable, root, duration, stems):
        super().__init__(executable, root, duration)
        self.stem_paths = {name + ".wav": str(path) for name, path in stems.items()}

    def run(self, arguments, name):
        rewritten = [self.stem_paths.get(str(value), value) if index and arguments[index - 1] == "-i" else value
                     for index, value in enumerate(arguments)]
        return super().run(rewritten, name)


def replay_mix(report_path, output_dir, *, expected_samples, profile_sha256, ffmpeg=None):
    """Count/hash actual stems and reproduce both saved PCM payloads exactly.

    Only temporary reconstructed premaster/master WAVs are written. The existing
    mixer removes those after successful byte comparison; original stems and
    masters remain untouched. Logs and replay hashes are retained.
    """
    report_path = local_path(report_path)
    report = read_json(report_path)
    if report.get("schema") != "mental-world-audio-mix/1" or report.get("sample_count") != expected_samples or report.get("look_profile", {}).get("sha256") != profile_sha256:
        raise ValueError("Mix report differs from the current profile or exact picture clock")
    originals = {str(report_path): record(report_path)}
    stems, measured = {}, {}
    for name in STEMS:
        item = report.get("stems", {}).get(name, {})
        path = local_path(item.get("path"), report_path.parent, confined=True)
        measured[name] = _measured_record(path, item, expected_samples)
        if measured[name]["bits_per_sample"] != 24 or measured[name]["format_tag"] != 1 or item.get("timeline_origin_sample") != 0:
            raise ValueError("All four processed stems must be zero-origin stereo PCM24")
        stems[name] = path; originals[str(path)] = record(path)
    premaster_path = local_path(report["outputs"]["premaster"], report_path.parent, confined=True)
    master_path = local_path(report["outputs"]["master"], report_path.parent, confined=True)
    premaster = _measured_record(premaster_path, report["premaster"], expected_samples)
    master = _measured_record(master_path, report["mastering"]["pcm"], expected_samples)
    originals.update({str(path): record(path) for path in (premaster_path, master_path)})
    graph = _safe_master_graph(report, expected_samples)
    output = _fresh_directory(output_dir)
    runner = _SourceRunner(resolve_tool("ffmpeg", ffmpeg, required=True), output, expected_samples / 48000, stems)
    reconstructed = _reconstruct(runner, expected_samples, graph, premaster, master)
    for path, expected in originals.items():
        if sha256(path) != expected["sha256"]:
            raise ValueError("An original audio input changed during reconstruction")
    result = {"schema": "documentary-demo-audio-replay/1", "status": "actual_pcm_reconstruction_passed",
              "sample_count": expected_samples, "sample_rate": 48000, "stems": measured,
              "premaster": premaster, "master": master, "reconstruction": reconstructed,
              "sources": list(originals.values()), "commands": runner.commands,
              "listening_review": "not_performed", "scope": reconstructed["meaning"]}
    write_json(output / "replay.json", result)
    return result


def verify_cue_provenance(cue_path, profile_path, *, frames, fps, repository=None):
    """Verify actual local source/notice bytes and every cue's profile binding."""
    cue_path, profile_path = local_path(cue_path), local_path(profile_path)
    profile = load_profile(profile_path)
    cues = read_json(cue_path)
    clock = Fraction(str(fps)); count = Fraction(frames * 48000, 1) / clock
    if count.denominator != 1:
        raise ValueError("Cue review requires an exact integer 48 kHz endpoint")
    if (cues.get("schema") != "mental-world-sfx-cues/1" or cues.get("total_frames") != frames or
            Fraction(str(cues.get("fps"))) != clock or cues.get("sample_count") != int(count) or cues.get("sample_rate") != 48000 or
            cues.get("look_profile", {}).get("sha256") != profile["_runtime"]["sha256"]):
        raise ValueError("Cue evidence differs from the actual movie/profile clock")
    repository = local_path(repository or HERE.parents[1], directory=True)
    sources = {str(path): record(path) for path in (cue_path, profile_path)}
    buses = {}
    for name in ("sfx", "sub", "ambience"):
        item = cues.get("files", {}).get(name, {})
        path = local_path(item.get("path"), cue_path.parent, confined=True)
        if sha256(path) != item.get("sha256"):
            raise ValueError("Cue bus bytes changed: " + name)
        stats = wav_stats(path, expected_samples=int(count))
        if stats["bits_per_sample"] != 24 or stats["format_tag"] != 1:
            raise ValueError("Cue buses must be actual stereo PCM24")
        buses[name] = {**record(path), "sample_count": stats["sample_count"]}
        sources[str(path)] = record(path)
    loaded, selected, kinds, ids = {}, {}, set(), set()
    for event in cues.get("events", []):
        identifier = event.get("id")
        if not isinstance(identifier, str) or identifier in ids:
            raise ValueError("Cue events need unique explicit IDs")
        ids.add(identifier)
        start, end = event.get("start_sample"), event.get("end_sample_exclusive")
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= count:
            raise ValueError("Cue is outside the actual movie sample clock")
        provenance = event.get("provenance", {})
        brand = provenance.get("brand_sound", {})
        transform = brand.get("transform", {})
        sound = profile["sound"]
        if (brand.get("profile_sha256") != profile["_runtime"]["sha256"] or
                transform.get("pitch_ratio") != sound["sfx_pitch"] or transform.get("brightness") != sound["sfx_brightness"] or
                transform.get("reverb_delay_samples") != round(sound["reverb_delay_ms"] * 48) or transform.get("reverb_decay") != sound["reverb_decay"]):
            raise ValueError("A cue lacks the current profile's recorded timbre/room transform")
        kind = provenance.get("source"); kinds.add(kind)
        if kind == "procedural_local":
            generator = SCRIPTS / "sfx_kit.py"
            if provenance.get("generator_sha256") != sha256(generator) or type(provenance.get("seed")) is not int:
                raise ValueError("Procedural cue generator or seed evidence changed")
            sources[str(generator)] = record(generator)
        elif kind == "vendored_cc0_asset":
            inventory = local_path(provenance.get("inventory_path"))
            if not inventory.is_relative_to(repository):
                raise ValueError("Vendored inventory must belong to the selected local checkout")
            if inventory not in loaded:
                loaded[inventory] = load_inventory(inventory)
            current = loaded[inventory]
            if provenance.get("inventory_sha256") != current["sha256"]:
                raise ValueError("CC0 inventory changed from the rendered cue")
            key = (inventory, provenance.get("asset_id"))
            if key not in selected:
                asset, path = require_asset(current, key[1])
                selected[key] = (asset, path)
            asset, path = selected[key]
            if (local_path(provenance.get("path")) != path or provenance.get("sha256") != asset["sha256"] or
                    provenance.get("git_blob_sha") != asset["git_blob_sha"] or provenance.get("rights") != asset["rights"] or
                    provenance.get("source_declaration") != asset["source"]):
                raise ValueError("CC0 cue source/rights differ from verified local evidence")
            notice = local_path(asset["rights"]["evidence_path"], inventory.parent, confined=True)
            for source in (inventory, path, notice): sources[str(source)] = record(source)
        else:
            raise ValueError("Demo cue is neither a verified CC0 asset nor original local synthesis")
    if not {"vendored_cc0_asset", "procedural_local"} <= kinds:
        raise ValueError("Demonstration needs actual CC0 and procedural sound sources")
    result = {"schema": "documentary-demo-cue-provenance-review/1", "status": "local_source_bytes_verified",
              "cue_file": record(cue_path), "profile": record(profile_path), "events": len(ids), "source_kinds": sorted(kinds),
              "buses": buses, "selected_cc0_assets": [{"id": asset["id"], "path": str(path), "sha256": asset["sha256"], "rights": asset["rights"]} for asset, path in selected.values()],
              "source_files": list(sources.values()), "listening_review": "not_performed",
              "scope": "Verified source bytes, licence declarations, profile transforms and sample bounds; no acoustic event detection, perceptual suitability or authentication of a rights grant."}
    return cues, result


def copy_cue_evidence(cue_path, output_dir, verified):
    """Retain exact source report/buses and separately relocate only bus paths."""
    cue_path = local_path(cue_path)
    output = local_path(output_dir, directory=True)
    if not output.is_dir():
        raise ValueError("Cue annotation directory must already exist")
    cues = read_json(cue_path)
    source_record = verified["cue_file"]
    if sha256(cue_path) != source_record["sha256"]:
        raise ValueError("Cue report changed before copying")
    _verified_copy(cue_path, output / "sfx-cues.original.json", source_record)
    relocated = deepcopy(cues); mapping = []
    for name in ("sfx", "sub", "ambience"):
        item = verified["buses"][name]
        target = output / "audio-buses" / (name + ".wav")
        _verified_copy(local_path(item["path"]), target, item)
        relative = target.relative_to(output).as_posix()
        relocated["files"][name]["path"] = relative
        mapping.append({"bus": name, "original": item["path"], "relative": relative, "sha256": item["sha256"]})
    relocated["review_provenance"] = {"source_cue": {**source_record, "byte_identical_copy": "sfx-cues.original.json"},
                                    "relocated_buses": mapping, "scope": "Only inventory paths change; these are the exact original rendered buses, not a listening assessment."}
    path = output / "sfx-cues.json"; write_json(path, relocated)
    return {"path": path.name, "sha256": sha256(path)}


def authored_annotations(movie_hash, ledger, scene, art_records, cue_reference):
    """Map real authored meanings/windows, without inventing visible inspection."""
    shots = {item["id"]: item for item in ledger["shots"]}
    scene_shots = {item["id"]: item for item in scene["shots"]}
    art = {item["id"]: item for item in art_records}
    if len(shots) != len(ledger["shots"]) or set(scene_shots) != set(shots) or set(art) != set(shots) or len(art) != len(art_records):
        raise ValueError("Authored event records must cover every real scene/ledger shot")
    if Fraction(str(scene["fps"])) != Fraction(str(ledger["fps"])) or scene["total_frames"] != ledger["total_frames"]:
        raise ValueError("Authored scene and ledger clocks differ")
    events = []
    for identifier, shot in shots.items():
        rendered = scene_shots[identifier]
        if any(rendered[key] != shot[key] for key in ("start_frame", "end_frame")):
            raise ValueError("Authored shot bounds differ from actual scene")
        item = art[identifier]; frame, meaning = item.get("action_end_frame"), item.get("meaning")
        if type(frame) is not int or not shot["start_frame"] <= frame < shot["end_frame"] or not isinstance(meaning, str) or not meaning.strip():
            raise ValueError("Meaningful-event declarations need actual in-shot timing and literal authored meaning")
        events.append({"id": "authored-" + identifier, "shot_id": identifier, "frame": frame, "new_information": meaning})
    transitions = {(item["from"], item["to"]): item for item in scene.get("transitions", [])}
    fades, motivations = [], []
    for boundary in ledger["boundaries"]:
        transition = transitions.get((boundary["from"], boundary["to"]))
        if transition is None or any(transition[key] != boundary[key] for key in ("start_frame", "cut_frame", "end_frame")) or transition["type"] != boundary["operation"]:
            raise ValueError("Annotation boundary differs from actual scene transition")
        reason = boundary.get("semantic_cause")
        if isinstance(reason, str) and reason.strip():
            motivations.append({"boundary_id": boundary["id"], "reason": reason})
        if transition["type"] == "fade":
            if not reason: raise ValueError("Authored fade lacks its literal motivation")
            fades.append({"id": boundary["id"], "start_frame": transition["start_frame"], "end_frame": transition["end_frame"], "reason": reason})
    return {"schema": "mental-world-quality-annotations/1", "video_sha256": movie_hash, "plan_sha256": plan_digest(ledger),
            "fps": str(Fraction(str(ledger["fps"]))), "total_frames": ledger["total_frames"], "intentional_fades": fades,
            "motivated_cuts": motivations, "meaningful_visual_events": events, "sfx_cues": cue_reference}


def prepare_audio_review(project, output_dir, *, ffmpeg=None, triage=True):
    """Measure/replay the final soundtrack and publish supplementary evidence."""
    from quality_triage import quality_triage
    project = project if isinstance(project, VerifiedProject) else read_project(project, require="review")
    if "review" not in project._artifacts:
        raise ValueError("Complete original review is required before supplementary evidence")
    if type(triage) is not bool:
        raise ValueError("triage must be an explicit boolean")
    movie, ledger_path, ledger, fps, _ = _media(project)
    samples = Fraction(ledger["total_frames"] * 48000, 1) / fps
    if samples.denominator != 1:
        raise ValueError("Final picture has no exact integer 48 kHz endpoint")
    profile_path = project.artifact("brand_look", "look_profile")
    cues_path = project.artifact("sound", "sfx_report")
    _, provenance = verify_cue_provenance(cues_path, profile_path, frames=ledger["total_frames"], fps=fps, repository=project.repository)
    output = _fresh_directory(output_dir, (project.root,))
    write_json(output / "_INCOMPLETE.json", {"schema": "documentary-demo-audio-review/1", "state_sha256": project.state_sha256})
    try:
        binary = resolve_tool("ffmpeg", ffmpeg, required=True)
        command = tool_command(binary, ["-hide_banner", "-nostdin", "-protocol_whitelist", "file,pipe", "-i", movie, "-map", "0:a:0",
                "-vn", "-sn", "-dn", "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"])
        measured = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, shell=False, timeout=300)
        (output / "final-movie-loudness.log").write_text(measured.stderr, encoding="utf-8")
        if measured.returncode:
            raise ValueError("Actual final movie loudness decode failed")
        loudness = parse_ebur128(measured.stderr)
        loudness.update(movie_sha256=sha256(movie), command=command,
                        passed=abs(loudness["integrated_lufs"] + 14) <= 1 and loudness["true_peak_upper_bound_dbtp"] <= -1)
        if not loudness["passed"]:
            raise ValueError("Actual final encoded mix misses the loudness/true-peak target")
        write_json(output / "final-movie-loudness.json", loudness)
        replay = replay_mix(project.artifact("sound", "mix_report"), output / "replay", expected_samples=int(samples),
                            profile_sha256=sha256(profile_path), ffmpeg=binary)
        write_json(output / "cue-provenance.json", provenance)
        cue_reference = copy_cue_evidence(cues_path, output, provenance)
        scene_path, art_path = project.artifact("ledger", "scene"), project.artifact("ledger", "art_direction")
        scene, art = read_json(scene_path), read_json(art_path)
        annotations = authored_annotations(sha256(movie), ledger, scene, art, cue_reference)
        annotation_path = output / "annotations.json"; write_json(annotation_path, annotations)
        # Re-derive the exact event map from the frozen authored scene instead of
        # claiming that a soundtrack listener detected any of these effects.
        spec = importlib.util.spec_from_file_location("_documentary_review_audio", HERE / "demo_audio.py")
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        plan = read_json(project.artifact("timing", "plan")); plan["scene"], plan["art_direction"] = scene, art
        expected, coverage = module.make_events(plan, load_profile(profile_path))
        expected_by_id = {event["id"]: event for event in expected["events"]}
        actual_cues = read_json(cues_path)
        if {event["id"] for event in actual_cues["events"]} != set(expected_by_id) or any(event.get("requested") != expected_by_id[event["id"]] for event in actual_cues["events"]):
            raise ValueError("Rendered SFX requests differ from the exact authored visual-event map")
        binding = {"schema": "documentary-demo-audio-review-binding/1", "movie": record(movie), "ledger": record(ledger_path),
                   "scene": record(scene_path), "art_direction": record(art_path), "state_sha256": project.state_sha256,
                   "event_coverage": coverage, "basis": "Authored scene/ledger/art declarations and actual hash-bound cue files; no semantic or acoustic detection",
                   "unverified_observations": ["Text contrast and logo clearance have no supplied observations", "No actual listening or narration-performance review"],
                   "scope": "Supplementary annotations do not replace the original pipeline review or its native frame extraction"}
        write_json(output / "binding.json", binding)
        triage_report = quality_triage(movie, ledger_path, output / "supplementary-triage.json", annotations=annotation_path,
                                       ffmpeg=binary, timeout=600, review_evidence=False) if triage else None
        project.assert_unchanged()
        for source in provenance["source_files"]:
            if sha256(source["path"]) != source["sha256"]:
                raise ValueError("A cue source changed during supplementary review")
        result = {"schema": "documentary-demo-audio-review/1", "status": "measured_verified_listening_unreviewed", "movie": record(movie),
                  "state_sha256": project.state_sha256, "loudness": loudness, "sample_count": int(samples),
                  "reconstruction": replay["reconstruction"], "cue_source_kinds": provenance["source_kinds"],
                  "event_coverage": coverage, "annotations_path": str(annotation_path),
                  "supplementary_triage": None if triage_report is None else {"path": str(output / "supplementary-triage.json"), "warning_count": triage_report["warning_count"],
                      "native_review_reextracted": False, "text_status": triage_report["annotated_checks"]["text_regions"]["status"], "logo_status": triage_report["annotated_checks"]["logo_regions"]["status"]},
                  "sound_score": None, "voice_score": None, "listening_review": "not_performed",
                  "report_path": str(output / "audio-review.json"),
                  "scope": "Actual encoded loudness, full PCM counts/hashes/replay and local source evidence. Authored events remain declarations. No listening, narration or artistic pass is assigned."}
        result["artifacts"] = [record(path) for path in sorted(output.rglob("*")) if path.is_file() and path.name != "_INCOMPLETE.json"]
        write_json(output / "audio-review.json", result)
        (output / "_INCOMPLETE.json").unlink()
        return result
    except BaseException as exc:
        write_json(output / "FAILED.json", {"status": "incomplete", "error": str(exc), "movie_sha256": sha256(movie)})
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", type=Path, required=True); parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ffmpeg"); parser.add_argument("--no-triage", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = prepare_audio_review(args.project, args.out, ffmpeg=args.ffmpeg, triage=not args.no_triage)
        print(json.dumps({key: value for key, value in result.items() if key not in {"artifacts", "event_coverage", "reconstruction"}}, indent=2, allow_nan=False))
        return 0
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
