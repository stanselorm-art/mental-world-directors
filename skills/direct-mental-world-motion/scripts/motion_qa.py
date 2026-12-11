"""Strict production checks on a plan, dry speech, motion tracks and encoded picture."""
import argparse
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
from PIL import Image
from align_words import audio_energy, file_hash, normalize_word
from see_measure import draw, guides
from word_clock import WordClock, interval, rate


LIMITS = {"shorts":1.2, "documentary":4., "brand":2.5, "brand_film":2.5, "mental_world":2.5}
PACE = {"shorts":(3,3.6),"documentary":(2.3,3.)}
STILL_DELTA = .24
JUMP_LIMIT = .18


def detect_speech(dry_voice):
    """Return voiced intervals measured from a dry track, without bridging quiet words."""
    data = audio_energy(dry_voice)
    values = data["rms"]
    if not len(values) or max(values) < 1e-6:
        raise ValueError("No measurable speech on dry channel")
    gate = max(1e-5,min(max(values)*.2,max(max(values)*.06,float(np.quantile(values,.2))*2)))
    indices = np.flatnonzero(values>=gate)
    step = data["window_samples"]/data["sample_rate"]
    return [[int(segment[0])*step,min((int(segment[-1])+1)*step,data["duration_seconds"])]
            for segment in np.split(indices, np.flatnonzero(np.diff(indices)>1)+1) if segment.size]


def coverage(words, speech):
    if not speech:
        raise ValueError("Cannot establish speech coverage")
    spans = [tuple(map(float, interval(w))) for w in words]
    covered = total = previous = 0.
    cursor = 0
    for a,b in speech:
        if not 0 <= previous <= a < b or not math.isfinite(b):
            raise ValueError("Invalid detected speech boundaries")
        previous = b
        total += b-a
        while cursor<len(spans) and spans[cursor][1]<=a:
            cursor += 1
        i = cursor
        while i<len(spans) and spans[i][0]<b:
            covered += max(0,min(b,spans[i][1])-max(a,spans[i][0]))
            i += 1
    return covered/total


def minimums(width, height):
    portrait = height>width
    scale = min(width/1080,height/1920) if portrait else min(width/1920,height/1080)
    return {k:math.ceil(v*scale) for k,v in
            {"body":32 if portrait else 28,"key":40,"caption":64 if portrait else 44,"texture":0}.items()}


def preflight(plan):
    errors, warnings = [], []
    words, mode = plan["words"], plan["mode"]
    clock = WordClock(words, plan["fps"])
    duration = float(plan.get("duration", clock.rows[-1][1]-clock.rows[0][0]))
    if not 0 < duration < math.inf:
        raise ValueError("Invalid duration")
    pacing = PACE[mode] if mode in PACE else plan["look_profile"]["speech_wps"]
    wps = len(words)/duration
    if not pacing[0] <= wps <= pacing[1]:
        errors.append(f"Speech pace {wps:.3f} wps outside {pacing}")
    speech = plan["speech"] if "speech" in plan else detect_speech(plan["dry_voice"])
    covered = coverage(words,speech)
    if covered < .97 - 1e-10:
        errors.append(f"Transcript covers {covered:.2%} of active speech")
    for i, row in enumerate(words):
        text = row.get("text",row.get("word"))
        if ((i and clock.rows[i][0]-clock.rows[i-1][0]<Fraction(3,100))
                or normalize_word(row.get("heard",text))!=normalize_word(text)):
            if not str(row.get("resolution","")).strip():
                errors.append(f"Review alignment at word {i} ({text})")
    cuts = plan["boundaries"]
    for row in cuts:
        f = row["frame"]
        if type(f) is not int or f<=0:
            raise ValueError("Use positive integer boundary frames")
        if not any(a<=f<=b for a,b in clock.pauses) and not str(row.get("reason","")).strip():
            errors.append(f"Frame {f} lacks a pause or an editorial reason")
    if [r["frame"] for r in cuts] != sorted(set(r["frame"] for r in cuts)):
        errors.append("Cuts out of order or repeated")
    if "shot_count" in plan and plan["shot_count"]!=len(cuts)+1:
        errors.append("Incomplete boundary inventory")
    count = 0
    for i,block in enumerate(plan["captions"]):
        text = block["text"]
        keys = block.get("keys") or re.findall(r"\*([^*]+)\*",text) or ([block["key"]] if block.get("key") else [])
        n = len(text.replace("/"," ").split())
        if not 1<=n<=8 or max(len(text.replace("/","\n").splitlines()),block.get("rendered_lines",0))>2 or len(keys)>1:
            errors.append(f"Caption {i} exceeds word, line or emphasis limit")
        count = 0 if keys else count+1
        if count==3:
            warnings.append(f"Three consecutive blocks without a key word at {i}")
    sizes = minimums(plan["width"],plan["height"])
    if not plan["type"] and not plan.get("no_type_reason"):
        errors.append("Missing type inventory")
    for row in plan["type"]:
        if not sizes[row["role"]] <= row["px"] < math.inf:
            errors.append(f"{row['role']} at {row['px']} px below {sizes[row['role']]} px")
    return {"passed":not errors,"errors":errors,"warnings":warnings,"speech_wps":wps,"coverage":covered,
            "minimum_px":sizes,"cut_count":len(cuts),"timing_basis":sorted({w.get("timing_basis","supplied") for w in words})}


def jumps(tracks,width,height):
    """Check every moving element for a velocity discontinuity across each triple."""
    if not tracks:
        raise ValueError("No per-element motion samples")
    bad = []
    for name, points in tracks.items():
        p = np.asarray(points,dtype=float)
        if (p.ndim!=2 or p.shape[1]!=3 or len(p)<3 or not np.isfinite(p).all()
                or p[0,0]<0 or p[0,0]%1 or np.any(np.diff(p[:,0])!=1)):
            raise ValueError(f"Need consecutive native frame and x,y samples for {name}")
        changes = np.linalg.norm(np.diff(p[:,1:],n=2,axis=0),axis=1)/math.hypot(width,height)
        for i in np.flatnonzero(changes>JUMP_LIMIT):
            bad.append({"element":name,"frame":int(p[i+1,0]),"change_diagonals":float(changes[i])})
    return bad


def _ff(video):
    return ["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-xerror","-threads","2",
            "-filter_threads","1","-i",str(Path(video).resolve()),"-map","0:v:0","-an","-sn"]


def read_still(video, frame):
    command = _ff(video)+["-vf",f"select=eq(n\\,{int(frame)})","-frames:v","1","-c:v","png",
                          "-threads","1","-f","image2pipe","-"]
    data = subprocess.check_output(command,timeout=300)
    return Image.open(io.BytesIO(data)).convert("RGB")


def inspect_movie(video, plan):
    width,height = plan["width"],plan["height"]
    mode,fps = plan["mode"],float(rate(plan["fps"]))
    if mode not in LIMITS or min(width,height)<1:
        raise ValueError("Unsupported picture plan")
    # Read the native geometry and declared rate before the small-grey pass.
    meta = subprocess.run(["ffmpeg","-nostdin","-hide_banner","-threads","1","-i",str(Path(video).resolve()),
                           "-map","0:v:0","-frames:v","1","-vf","showinfo","-f","null","-"],
                          capture_output=True,text=True,check=True,timeout=90).stderr
    fps_match = re.search(r"frame_rate:\s*(\d+/\d+)",meta)
    if not fps_match or abs(float(rate(fps_match.group(1)))-fps)>1e-4 or f" s:{width}x{height} " not in meta:
        raise ValueError("Movie resolution or frame rate differs from plan")
    w,h = (96,54) if width>=height else (54,96)
    cmd = _ff(video)+["-vf",f"scale={w}:{h}:flags=area,format=gray","-vsync","0","-f","rawvideo","-"]
    cuts = [row["frame"] for row in plan["boundaries"]]
    blank = []
    longest = run = n = 0
    anchor = None
    with tempfile.TemporaryFile() as log, subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=log) as proc:
        try:
            while True:
                data = proc.stdout.read(w*h)
                if not data:
                    break
                frame = np.frombuffer(data,np.uint8).reshape(h,w).astype(np.float32)
                if np.std(frame)<3 or np.ptp(frame)<12:
                    blank.append(n)
                if anchor is None or float(np.abs(frame-anchor).mean())>=STILL_DELTA:
                    anchor = frame
                    run = 1
                else:
                    run += 1
                longest = max(run,longest)
                n += 1
            if proc.wait(timeout=90):
                log.seek(0)
                raise ValueError(log.read(1200).decode(errors="replace"))
        finally:
            if proc.poll() is None:
                proc.kill()
    if n<3 or any(f>=n for f in cuts) or plan.get("frame_count",n)!=n:
        raise ValueError(f"Unexpected length of delivered file, {n} frames")
    if any(trace[-1][0]>=n for trace in plan["tracks"].values()):
        raise ValueError("Motion sample exceeds the delivered frame range")
    if set(plan.get("elements",plan["tracks"]))!=set(plan["tracks"]):
        raise ValueError("Missing or unexpected motion elements")
    bad = jumps(plan["tracks"],width,height)
    bare = {str(f):[k for k in blank if abs(k-f)<=fps*.4] for f in cuts}
    errors = []
    if longest/fps>LIMITS[mode]+1e-9:
        errors.append(f"Still picture for {longest/fps:.3f} s (limit {LIMITS[mode]} s)")
    for f,frames in bare.items():
        if len(frames)>1:
            errors.append(f"Bare frames around cut {f}: {frames}")
    if bad:
        errors.append(f"Jump at {bad[0]['element']} frame {bad[0]['frame']}")
    return {"passed":not errors,"errors":errors,"frames":n,"still_limit_seconds":LIMITS[mode],
            "max_still_seconds":longest/fps,"minimum_gray_delta":STILL_DELTA,"bare_by_cut":bare,
            "jump_limit_diagonals":JUMP_LIMIT,"jumps":bad,"tracks":len(plan["tracks"]),
            "scope":"Video luma plus supplied native element tracks. Visual recognition requires review."}


def audit(video, plan, output_dir):
    out = Path(output_dir)
    out.mkdir(parents=True,exist_ok=True)
    report = {"errors":[],"stills":[],"passed":False}
    try:
        report["sha256"] = file_hash(video)
        report["plan_sha256"] = hashlib.sha256(json.dumps(plan,sort_keys=True,allow_nan=False).encode()).hexdigest()
        for name, operation in (("preflight",lambda:preflight(plan)),("picture",lambda:inspect_movie(video,plan))):
            report[name] = operation()
            report["errors"].extend(report[name]["errors"])
        n = report["picture"]["frames"]
        for f in sorted(set(plan.get("measure_frames",[0,n//2,n-1]))):
            if not 0<=f<n:
                raise ValueError("Out-of-bounds still")
            image = read_still(video,f)
            path = out/f"encoded-{f:06d}.png"
            image.save(path)
            overlay = out/f"guides-{f:06d}.png"
            marks = plan.get("measurements",{}).get(str(f),[])
            draw(image,marks).save(overlay)
            report["stills"].append({"frame":f,"path":path.name,"sha256":file_hash(path),
                                     "overlay":overlay.name,"overlay_sha256":file_hash(overlay)})
        if not report["stills"] or report["sha256"]!=file_hash(video):
            raise ValueError("Check stills missing or movie changed")
        report["guide_zones"] = guides(plan["width"],plan["height"])
        report["measurement_review"] = "Inspect guides at native size before accepting measured positions"
        report["passed"] = not report["errors"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError, ArithmeticError) as exc:
        report["errors"].append(f"Unable to complete check: {exc}")
    (out/"motion_qa.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video")
    parser.add_argument("plan",type=Path)
    parser.add_argument("output")
    args = parser.parse_args()
    result = audit(args.video,json.loads(args.plan.read_text(encoding="utf8")),args.output)
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["passed"] else 1)
