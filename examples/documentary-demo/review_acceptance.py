#!/usr/bin/env python3
"""Prepare offline playback and validate explicit Documentary Grade decisions.

This is a read-only consumer of a completed documentary project. It copies the
exact final movie and selected evidence into a new portable review directory.
Open review.html directly: no server, installation or network is required. The
reviewer selects the copied film; the page checks its SHA-256 before playback.
All nine scores start unverified. Actual playback coverage and explicit human
declarations accompany the downloaded documentary-self-score/1 document.

Validation checks file identity, whole-movie normal-speed coverage, explicit
listening, nine recorded scores, and the existing final-design/audio evidence.
It cannot authenticate a person, prove attention, hear a soundtrack or judge
beauty. Validating a declaration is never a substitute for doing the review.
The source project, previous rubrics and historical evidence stay unchanged.

    python examples/documentary-demo/review_acceptance.py prepare --project outputs/northvale --out outputs/northvale-playback
    python examples/documentary-demo/review_acceptance.py validate --packet outputs/northvale-playback --decisions review-decisions.json --design-gate final-design-validation.json --audio-review audio-review.json --out acceptance.json
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime
from fractions import Fraction
import html
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
_name = "_documentary_acceptance_export"
if _name not in sys.modules:
    _spec = importlib.util.spec_from_file_location(_name, HERE / "export_demo.py")
    _module = importlib.util.module_from_spec(_spec)
    sys.modules[_name] = _module
    try:
        _spec.loader.exec_module(_module)
    except BaseException:
        sys.modules.pop(_name, None)
        raise
export = sys.modules[_name]
from documentary_pipeline import RUBRIC

PACKET_SCHEMA = "documentary-playback-packet/1"
SESSION_SCHEMA = "documentary-playback-session/1"
NOTICE = ("Hashes, playback records and declared scores do not independently prove "
          "human attention or artistic quality. Only an actual reviewer may record "
          "perceptual observations. Execution permission is not review approval.")
VISUAL = frozenset(RUBRIC) - {"Sound design", "Voice", "Writing"}
AUDIO = frozenset({"Sound design", "Voice"})


def _record(path, *, relative_to=None):
    path = export.local_path(path)
    return {"path": path.relative_to(relative_to).as_posix() if relative_to else str(path),
            "sha256": export.sha256(path), "size_bytes": path.stat().st_size}


def _copy(source, output, name):
    source = export.local_path(source)
    before = _record(source)
    target = output / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as incoming, target.open("xb") as outgoing:
        shutil.copyfileobj(incoming, outgoing, 1024 * 1024)
    copied = _record(target, relative_to=output)
    if any(copied[key] != before[key] for key in ("sha256", "size_bytes")) or _record(source) != before:
        raise ValueError("Source changed during review-packet copy")
    return copied


def decision_template(packet, packet_record):
    """Return an unapproved standard pipeline rubric; never inherit old scores."""
    movie = packet["files"]["movie"]
    return {"schema": "documentary-self-score/1", "movie_sha256": movie["sha256"],
            "status": "unverified", "reviewer": "", "completed_at": None,
            "packet": deepcopy(packet_record),
            "review_scope": {"continuous_normal_speed_playback": False, "listening": False,
                             "script_read": False, "native_review_considered": False},
            "playback_session": {"schema": SESSION_SCHEMA, "movie_sha256": movie["sha256"],
                                 "duration_seconds": packet["media"]["duration_seconds"],
                                 "normal_speed_visual_ranges": [], "audible_ranges": [],
                                 "scope": "Client-side playback telemetry; not proof of human attention."},
            "categories": [{"category": category, "score": None, "review_status": "unverified",
                            "movie_sha256": movie["sha256"], "inspection_scope": "unverified",
                            "evidence": [], "observation": "", "limitation": "Review not performed",
                            "corrective_action": "Inspect the exact final media and record an explicit decision."}
                           for category in RUBRIC], "notice": NOTICE}


def _javascript_data(value):
    # Embedded data must not terminate the script element or insert HTML.
    return json.dumps(value, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def playback_html(packet, template, script):
    rows = "\n".join(
        '<section class="category"><h3>' + html.escape(category) + '</h3>'
        '<label>Score <select data-score="' + str(i) + '"><option value="">Unverified</option>'
        + ''.join('<option value="' + str(n) + '">' + str(n) + '/5</option>' for n in range(6))
        + '</select></label><label>Literal observation<textarea data-observation="' + str(i)
        + '" rows="3"></textarea></label><label>Limitation / required correction<textarea data-limitation="'
        + str(i) + '" rows="2"></textarea></label></section>' for i, category in enumerate(RUBRIC))
    page = r'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Documentary Grade playback review</title>
<style>
:root {color-scheme:light dark;font-family:system-ui,sans-serif} body{margin:2rem auto;padding:0 1rem;max-width:76rem;line-height:1.5}
video{width:100%;max-height:75vh;background:CanvasText} pre{white-space:pre-wrap;overflow-wrap:anywhere} label{display:block;margin:.6rem 0}
textarea{box-sizing:border-box;width:100%;font:inherit} select,input,button{font:inherit} button{padding:.6rem 1rem}
.category{border:1px solid GrayText;padding:1rem;margin:1rem 0} .notice{border-left:.25rem solid;padding:.75rem}
code{overflow-wrap:anywhere} .checks label{padding:.3rem 0}
</style>
<h1>Documentary Grade playback review</h1>
<p class="notice">Every score starts unverified. Review the complete film at normal speed, with sound, and inspect the native-frame record. Playback telemetry records media progression; it does not prove attention, listening or quality. Do not approve a category you have not actually reviewed.</p>
<p>Expected movie SHA-256: <code id="movieHash"></code></p>
<label>Select this packet's <strong>film.mp4</strong> to verify its bytes and enable playback: <input id="movieFile" type="file" accept="video/mp4"></label>
<p id="identity">No movie selected.</p><video id="movie" controls playsinline preload="metadata"></video>
<p id="coverage">Normal-speed visual coverage: 0%. Audible coverage: 0%.</p>
<p><a href="sources/brand_board.png">Brand board</a> · <a href="sources/native-index.json">Native-frame inventory</a> · <a href="sources/loudness.json">Encoded loudness</a> · <a href="sources/research.md">Source and fiction record</a></p>
<p>The native-frame inventory identifies the separately delivered full native review packet. Its original frame paths are provenance, not files copied into this playback directory.</p>
<details><summary>Exact spoken script</summary><pre id="script"></pre></details>
<h2>Reviewer declarations</h2><label>Your name or reviewer identifier <input id="reviewer" autocomplete="name"></label>
<div class="checks">
<label><input type="checkbox" id="watched"> I actually watched the whole exact film at normal speed and judged its movement, pacing and readability.</label>
<label><input type="checkbox" id="listened"> I actually heard the whole exact soundtrack and judged narration, music, effects and their relationship.</label>
<label><input type="checkbox" id="readScript"> I read the exact script and its factual/fictional source record.</label>
<label><input type="checkbox" id="nativeReviewed"> I considered the native-frame findings and inspected any remaining visual issues.</label>
</div><p>Keep scores below 4 when a category misses the standard. Use “Unverified” when you have not reviewed it. A technical test cannot supply these decisions.</p>
__ROWS__
<button id="save">Download review-decisions.json</button><p id="result"></p>
<p class="notice">Keep this downloaded file with the packet. Run the Python validate command with the actual final-design and independent audio reports. Downloading decisions does not approve the production.</p>
<script>
'use strict';
const packet=__PACKET__, initial=__TEMPLATE__, sourceScript=__SCRIPT__;
const movie=document.getElementById('movie');
document.getElementById('movieHash').textContent=packet.files.movie.sha256;
document.getElementById('script').textContent=sourceScript;
let verified=false, objectURL=null, previous=null;
const visual=[], audible=[];
function merge(ranges){const sorted=ranges.map(x=>x.slice()).sort((a,b)=>a[0]-b[0]);const out=[];for(const r of sorted){if(out.length&&r[0]<=out[out.length-1][1]+.000001)out[out.length-1][1]=Math.max(out[out.length-1][1],r[1]);else out.push(r);}return out;}
function duration(ranges){return merge(ranges).reduce((s,r)=>s+r[1]-r[0],0);}
function display(){const d=packet.media.duration_seconds;document.getElementById('coverage').textContent='Normal-speed visual coverage: '+(100*duration(visual)/d).toFixed(1)+'%. Audible coverage: '+(100*duration(audible)/d).toFixed(1)+'%.';}
function record(event){const now=performance.now()/1000,t=movie.currentTime;const closing=event.type==='pause'||event.type==='ended'||movie.ended;const active=verified&&movie.playbackRate===1&&!movie.seeking&&document.visibilityState==='visible'&&(!movie.paused||closing);
 if(previous&&previous.active&&active){const delta=t-previous.t,elapsed=now-previous.now;if(delta>0&&delta<=1.2&&delta<=elapsed*1.25+.10){const range=[Math.max(0,previous.t),Math.min(packet.media.duration_seconds,t)];if(range[1]>range[0]){visual.push(range);if(previous.audible&&!movie.muted&&movie.volume>0)audible.push(range);}}}
 previous={t,now,active:active&&!movie.paused,audible:!movie.muted&&movie.volume>0};display();}
for(const name of ['timeupdate','playing','pause','ended','ratechange','volumechange'])movie.addEventListener(name,record);
movie.addEventListener('seeking',()=>{previous=null;});document.addEventListener('visibilitychange',()=>{previous=null;});
document.getElementById('movieFile').addEventListener('change',async event=>{verified=false;movie.pause();previous=null;visual.length=0;audible.length=0;display();const file=event.target.files[0];if(!file)return;
 const status=document.getElementById('identity');status.textContent='Verifying movie bytes locally…';
 try{if(!globalThis.crypto||!crypto.subtle)throw new Error('This browser does not expose local SHA-256. Use a browser with Web Crypto support; no remote fallback is used.');
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await file.arrayBuffer())),x=>x.toString(16).padStart(2,'0')).join('');
 if(file.size!==packet.files.movie.size_bytes||digest!==packet.files.movie.sha256)throw new Error('Selected movie differs from the packet. Select the exact copied film.mp4.');
 if(objectURL)URL.revokeObjectURL(objectURL);objectURL=URL.createObjectURL(file);movie.src=objectURL;movie.playbackRate=1;movie.load();verified=true;status.textContent='Movie identity verified. Playback is ready. No review decision has been made.';
 }catch(error){status.textContent=error.message;movie.removeAttribute('src');movie.load();}});
document.getElementById('save').addEventListener('click',()=>{const result=document.getElementById('result');try{
 const out=JSON.parse(JSON.stringify(initial));out.reviewer=document.getElementById('reviewer').value.trim();if(!out.reviewer)throw new Error('Enter the reviewer identifier.');
 out.completed_at=new Date().toISOString();out.review_scope={continuous_normal_speed_playback:document.getElementById('watched').checked,listening:document.getElementById('listened').checked,script_read:document.getElementById('readScript').checked,native_review_considered:document.getElementById('nativeReviewed').checked};
 out.playback_session.normal_speed_visual_ranges=merge(visual);out.playback_session.audible_ranges=merge(audible);
 out.playback_session.movie_selected_and_hashed=verified;out.playback_session.browser_media_duration_seconds=Number.isFinite(movie.duration)?movie.duration:null;
 out.categories.forEach((row,i)=>{const score=document.querySelector('[data-score="'+i+'"]').value;row.score=score===''?null:Number(score);row.review_status=row.score===null?'unverified':'reviewed';
 row.observation=document.querySelector('[data-observation="'+i+'"]').value.trim();row.limitation=document.querySelector('[data-limitation="'+i+'"]').value.trim();row.corrective_action=row.score!==null&&row.score>=4?'Retain this inspected treatment.':row.limitation||'Complete review and resolve the documented limitation.';
 if(row.score!==null&&!row.observation)throw new Error(row.category+': enter the actual observation.');
 row.inspection_scope=row.score===null?'unverified':row.category==='Writing'?'script_read':(row.category==='Sound design'||row.category==='Voice')?'playback_with_audio':'playback';
 row.evidence=row.score===null?[]:[packet.files.movie,initial.packet];if(row.category==='Writing'&&row.score!==null)row.evidence.push(packet.files.script,packet.files.research);
 });out.status='reviewer_decisions_pending_validation';
 const blob=new Blob([JSON.stringify(out,null,2)+'\n'],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='review-decisions.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);result.textContent='Decisions downloaded. Run the validator; no acceptance was automatically assigned.';
 }catch(error){result.textContent=error.message;}});
</script></html>'''
    return page.replace("__ROWS__", rows).replace("__PACKET__", _javascript_data(packet)).replace(
        "__TEMPLATE__", _javascript_data(template)).replace("__SCRIPT__", _javascript_data(script))


def prepare_packet(project_dir, output_dir):
    """Verify a finished project and copy a self-contained, unapproved packet."""
    project = export.read_project(project_dir, require="review")
    movie, ledger_path, ledger, fps, size = export._media(project)
    source_paths = {"movie": (movie, "film.mp4"),
                    "script": (project.artifact("script", "script"), "sources/script.txt"),
                    "research": (project.artifact("research", "sources"), "sources/research.md"),
                    "profile": (project.artifact("brand_look", "look_profile"), "sources/look_profile.json"),
                    "brand_board": (project.artifact("brand_look", "brand_board"), "sources/brand_board.png"),
                    "ledger": (ledger_path, "sources/shot-ledger.json"),
                    "encode": (project.artifact("finish", "encode_report"), "sources/encode.json"),
                    "loudness": (project.artifact("finish", "loudness"), "sources/loudness.json")}
    triage = project.artifact("review", "triage")
    native_index = triage.with_suffix(".review") / "index.json"
    if not native_index.is_file():
        raise ValueError("The completed project needs its native review index")
    source_paths["native_index"] = (native_index, "sources/native-index.json")
    output = export._fresh_directory(output_dir, (project.root,))
    export.write_json(output / "_INCOMPLETE.json", {"schema": PACKET_SCHEMA, "notice": NOTICE})
    files = {role: _copy(path, output, name) for role, (path, name) in source_paths.items()}
    packet = {"schema": PACKET_SCHEMA, "source_state_sha256": project.state_sha256,
              "media": {"width": size[0], "height": size[1], "fps": str(fps),
                        "total_frames": ledger["total_frames"], "shot_count": len(ledger["shots"]),
                        "duration_seconds": float(Fraction(ledger["total_frames"], 1) / fps)},
              "files": files, "notice": NOTICE}
    project.assert_unchanged()
    export.write_json(output / "packet.json", packet)
    template = decision_template(packet, _record(output / "packet.json", relative_to=output))
    export.write_json(output / "review-decisions.unverified.json", template)
    page = playback_html(packet, template, source_paths["script"][0].read_text(encoding="utf-8"))
    (output / "review.html").write_text(page, encoding="utf-8")
    (output / "README.txt").write_text(
        "Open review.html directly in a local browser. Select this directory's film.mp4.\n"
        "Watch and listen to the complete film at normal speed. Inspect native-frame findings,\n"
        "the script and sources. Record literal observations and honest scores; unreviewed\n"
        "categories stay unverified. Save review-decisions.json into this directory.\n\n"
        "Then run from the matching repository checkout:\n"
        "python examples/documentary-demo/review_acceptance.py validate --packet PACKET_DIRECTORY "
        "--decisions PACKET_DIRECTORY/review-decisions.json --design-gate FINAL_DESIGN_JSON "
        "--audio-review INDEPENDENT_AUDIO_JSON --out NEW_ACCEPTANCE_JSON\n\n"
        "The final design and audio JSON must come from the existing bound review helpers for\n"
        "this exact movie. The validator keeps omissions, failed scores and missing playback\n"
        "unaccepted. It does not edit a pipeline state, previous rubric or historic report.\n\n"
        + NOTICE + "\n", encoding="utf-8")
    (output / "_INCOMPLETE.json").unlink()
    return {"packet": str(output / "packet.json"), "html": str(output / "review.html"),
            "movie_sha256": files["movie"]["sha256"], "status": "awaiting_actual_review"}


def _coverage(ranges, duration, tolerance):
    if not isinstance(ranges, list):
        raise ValueError("Playback coverage must be an array of time ranges")
    normalized = []
    for row in ranges:
        if (not isinstance(row, list) or len(row) != 2 or any(type(n) not in (int, float) or
                not math.isfinite(n) for n in row) or not 0 <= row[0] < row[1] <= duration + tolerance):
            raise ValueError("Playback time ranges must be finite, increasing and inside the movie")
        normalized.append((row[0], min(row[1], duration)))
    merged = []
    for start, end in sorted(normalized):
        if merged and start <= merged[-1][1] + 1e-6:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end])
    gaps, previous = [], 0.0
    for start, end in merged:
        if start - previous > tolerance:
            gaps.append([previous, start])
        previous = max(previous, end)
    if duration - previous > tolerance:
        gaps.append([previous, duration])
    return {"complete": bool(merged) and not gaps, "covered_seconds": sum(b-a for a, b in merged),
            "missing_ranges": gaps, "tolerance_seconds": tolerance}


def validate_acceptance(packet_dir, decisions_path, design_gate_path, audio_review_path):
    """Fail closed unless the exact film has complete explicit review evidence."""
    root = export.local_path(packet_dir, directory=True)
    if (root / "_INCOMPLETE.json").exists():
        raise ValueError("Review packet preparation did not finish")
    packet_path = root / "packet.json"
    packet = export.read_json(packet_path)
    if packet.get("schema") != PACKET_SCHEMA:
        raise ValueError("Unsupported playback packet")
    required = {"movie", "script", "research", "profile", "brand_board", "ledger", "encode", "loudness", "native_index"}
    files = packet.get("files", {})
    if set(files) != required:
        raise ValueError("Packet requires its exact movie and complete source records")
    for row in files.values():
        export._verify_record(root, row, confined=True)
    media, movie_sha = packet["media"], files["movie"]["sha256"]
    fps = Fraction(str(media["fps"]))
    if fps <= 0 or type(media["total_frames"]) is not int or media["total_frames"] <= 0:
        raise ValueError("Packet needs an actual positive frame clock")
    duration = float(Fraction(media["total_frames"], 1) / fps)
    tolerance = float(2 / fps)
    if abs(duration - media["duration_seconds"]) > 1e-8:
        raise ValueError("Packet duration disagrees with its exact frame clock")
    if (type(media.get("shot_count")) is not int or media["shot_count"] < 1 or
            type(media.get("width")) is not int or type(media.get("height")) is not int or
            media["width"] < 1920 or media["height"] < 1080 or
            Fraction(media["width"], media["height"]) != Fraction(16, 9) or
            not 24 <= fps <= 30 or not 60 <= duration <= 90):
        raise ValueError("The acceptance demo must be 60–90 seconds, at least 1080p 16:9 and 24–30 fps")
    encoded = export.read_json(root / files["encode"]["path"])
    decode = encoded.get("decode", {})
    if (encoded.get("sha256") != movie_sha or encoded.get("status") != "complete" or
            decode.get("decoded_frames") != media["total_frames"] or decode.get("fps") != str(fps) or
            decode.get("size") != [media["width"], media["height"]] or decode.get("pts_verified") is not True):
        raise ValueError("Saved complete decode evidence differs from the movie clock or dimensions")
    decisions_path = export.local_path(decisions_path)
    decisions = export.read_json(decisions_path)
    if decisions.get("schema") != "documentary-self-score/1" or decisions.get("movie_sha256") != movie_sha:
        raise ValueError("Decisions must use the existing rubric schema and exact movie hash")
    if decisions.get("packet") != _record(packet_path, relative_to=root):
        raise ValueError("Decisions bind a different or changed packet")
    session = decisions.get("playback_session", {})
    if session.get("schema") != SESSION_SCHEMA or session.get("movie_sha256") != movie_sha:
        raise ValueError("Playback session does not identify this movie")
    if type(session.get("duration_seconds")) not in (int, float) or abs(session["duration_seconds"] - duration) > tolerance:
        raise ValueError("Playback session duration differs from the film")
    visual = _coverage(session.get("normal_speed_visual_ranges"), duration, tolerance)
    audible = _coverage(session.get("audible_ranges"), duration, tolerance)
    reasons = []
    reviewer = decisions.get("reviewer")
    if not isinstance(reviewer, str) or not reviewer.strip():
        reasons.append("An actual reviewer must identify themself")
    completed = decisions.get("completed_at")
    try:
        stamp = datetime.fromisoformat(completed.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("Timestamp lacks timezone")
    except (ValueError, TypeError, AttributeError):
        reasons.append("Record when the actual review was completed, with timezone")
    scope = decisions.get("review_scope", {})
    if not isinstance(scope, dict):
        raise ValueError("Review scope must be an object")
    if session.get("movie_selected_and_hashed") is not True:
        reasons.append("No locally hashed movie selection was recorded by the playback page")
    browser_duration = session.get("browser_media_duration_seconds")
    if (type(browser_duration) not in (int, float) or not math.isfinite(browser_duration) or
            abs(browser_duration-duration) > tolerance):
        reasons.append("The playback duration was not observed or does not match the exact film")
    if not visual["complete"] or scope.get("continuous_normal_speed_playback") is not True:
        reasons.append("Whole-film normal-speed visual review remains incomplete or unconfirmed")
    if not audible["complete"] or scope.get("listening") is not True:
        reasons.append("Whole-film audible review remains incomplete or unconfirmed")
    if scope.get("script_read") is not True:
        reasons.append("Exact script/source review remains unconfirmed")
    if scope.get("native_review_considered") is not True:
        reasons.append("Native-frame findings remain unconfirmed")
    rows = decisions.get("categories")
    if not isinstance(rows, list) or len(rows) != len(RUBRIC) or {r.get("category") for r in rows if isinstance(r, dict)} != set(RUBRIC):
        raise ValueError("Record all nine existing rubric categories exactly once")
    scores = {}
    for row in rows:
        name, score = row["category"], row.get("score")
        if row.get("movie_sha256") != movie_sha or score is not None and (type(score) is not int or not 0 <= score <= 5):
            raise ValueError("Every score must bind this movie and be an integer from zero to five, or null")
        scores[name] = score
        if score is None:
            if row.get("review_status") != "unverified":
                raise ValueError("A missing score must remain unverified")
            reasons.append(name + ": unverified")
            continue
        if row.get("review_status") != "reviewed" or not isinstance(row.get("observation"), str) or not row["observation"].strip():
            raise ValueError("A numeric score needs an explicit reviewed status and literal observation")
        scopes = {"playback", "playback_with_audio"} if name in VISUAL else {"listening", "playback_with_audio"} if name in AUDIO else {"script_read"}
        if row.get("inspection_scope") not in scopes:
            reasons.append(name + ": its inspection method is insufficient")
        evidence = row.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            raise ValueError("A scored category needs exact local evidence")
        for item in evidence:
            export._verify_record(root, item, confined=True)
        if files["movie"] not in evidence or decisions["packet"] not in evidence:
            raise ValueError("A scored category needs the exact movie and packet evidence")
        if name == "Writing" and (files["script"] not in evidence or files["research"] not in evidence):
            raise ValueError("Writing must bind the exact script and source record")
        if score < 4:
            if not row.get("limitation") or not row.get("corrective_action"):
                raise ValueError("Below-target scores need a limitation and corrective action")
            reasons.append(name + ": below 4/5")
    external = {}
    if design_gate_path is None:
        reasons.append("Final native design gate is missing")
    else:
        gate_path = export.local_path(design_gate_path)
        gate = export.read_json(gate_path)
        external["design_gate"] = _record(gate_path)
        if (gate.get("movie_sha256") != movie_sha or gate.get("status") != "valid" or gate.get("stage") != "final"
                or gate.get("errors") != [] or gate.get("shot_count") != media["shot_count"]
                or gate.get("boundary_count") != media["shot_count"]-1):
            reasons.append("Final native design gate is invalid, incomplete or bound to another movie")
    if audio_review_path is None:
        reasons.append("Independent final-audio review is missing")
    else:
        audio_path = export.local_path(audio_review_path)
        audio = export.read_json(audio_path)
        external["audio_review"] = _record(audio_path)
        loudness, reconstruction = audio.get("loudness", {}), audio.get("reconstruction", {})
        lufs, peak = loudness.get("integrated_lufs"), loudness.get("true_peak_upper_bound_dbtp")
        if (audio.get("schema") != "documentary-demo-audio-review/1" or audio.get("movie", {}).get("sha256") != movie_sha
                or loudness.get("movie_sha256") != movie_sha or loudness.get("passed") is not True
                or type(lufs) not in (int, float) or not math.isfinite(lufs) or abs(lufs+14)>1
                or type(peak) not in (int, float) or not math.isfinite(peak) or peak>-1
                or reconstruction.get("performed") is not True or reconstruction.get("premaster_pcm_bit_exact") is not True
                or reconstruction.get("master_pcm_bit_exact") is not True
                or not {"procedural_local", "vendored_cc0_asset"}.issubset(audio.get("cue_source_kinds", []))):
            reasons.append("Independent final audio lacks valid loudness, stem replay or both sound-source families")
    return {"schema": "documentary-acceptance-decision/1", "status": "accepted" if not reasons else "not_accepted",
            "movie_sha256": movie_sha, "packet": _record(packet_path), "decisions": _record(decisions_path),
            "technical_evidence": external, "reviewer": reviewer, "scores": scores,
            "normal_speed_visual_coverage": visual, "audible_coverage": audible,
            "unresolved": reasons, "scope": "Recorded nine-category review, full playback declarations and bound native/audio gates for this exact film.",
            "notice": NOTICE}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--project", required=True)
    prepare.add_argument("--out", required=True)
    validate = sub.add_parser("validate")
    validate.add_argument("--packet", required=True)
    validate.add_argument("--decisions", required=True)
    validate.add_argument("--design-gate")
    validate.add_argument("--audio-review")
    validate.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            result = prepare_packet(args.project, args.out)
        else:
            result = validate_acceptance(args.packet, args.decisions, args.design_gate, args.audio_review)
            out = export.local_path(args.out)
            if out.exists():
                raise ValueError("Acceptance output already exists; retain earlier decisions")
            export.write_json(out, result)
        print(json.dumps(result, indent=2, allow_nan=False))
        return 1 if result.get("status") == "not_accepted" else 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print("Review validation failed: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
