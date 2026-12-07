#!/usr/bin/env python3
"""Export exact profile-driven native RGBA graphics for local Tier A scenes.

PNG sources are rendered with the actual compositor component/type functions.
The generated local HTML viewer seeks the supplied global frame through a
completion Promise; it contains no remote dependencies, timers or second theme.
Shared full-film finishing is deliberately applied after composition, once.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import PIL
from PIL import Image

from compositor.cli import atomic_frame,atomic_json,digest,frame_name
from compositor.components import render_component
from compositor.profile_skin import profile_evidence,profile_from,skin_component,skin_type
from compositor.typography import plane_size,render_type
from look_profile import read_json

SCHEMA="documentary-native-plate/1"


def validate_spec(value):
    if not isinstance(value,dict) or value.get("schema")!=SCHEMA:
        raise ValueError(f"Plate schema must be {SCHEMA}")
    allowed={"schema","look_profile","kind","spec","fps","start_frame","end_frame","seed"}
    if set(value)-allowed: raise ValueError("Unknown plate fields: "+", ".join(sorted(set(value)-allowed)))
    if value.get("kind") not in {"component","text"} or not isinstance(value.get("spec"),dict):
        raise ValueError("Plate kind must be component/text with a native spec object")
    if not isinstance(value.get("look_profile"),str) or not value["look_profile"] or "://" in value["look_profile"]:
        raise ValueError("Plate requires a local look_profile.json path")
    size=plane_size(value["spec"])
    try: fps=Fraction(str(value.get("fps",30)))
    except (ValueError,ZeroDivisionError) as exc: raise ValueError("FPS must be a positive rational number") from exc
    if fps<=0: raise ValueError("FPS must be positive")
    start,end=value.get("start_frame"),value.get("end_frame")
    if type(start)is not int or type(end)is not int or not 0<=start<end:
        raise ValueError("Export needs a positive global half-open frame range")
    if end-start>60*fps: raise ValueError("Export at most 60 seconds of picture per plate pass")
    if type(value.get("seed",0))is not int: raise ValueError("Plate seed must be an integer")
    return fps,size


def render_plate_frame(value,profile,frame):
    """Return the same ungraded RGBA source a native scene uses at this frame."""
    fps,_=validate_spec(value)
    if type(frame)is not int or not value["start_frame"]<=frame<value["end_frame"]:
        raise ValueError("Requested plate frame is outside its exported global interval")
    if value["kind"]=="component":
        spec=skin_component(value["spec"],profile)
        return render_component(spec,frame=frame,fps=float(fps),seed=value.get("seed",0),asset_root=profile["_runtime"]["root"])
    return render_type(skin_type(value["spec"],profile),frame=frame,fps=float(fps),asset_root=profile["_runtime"]["root"])


def _inputs(specification_path,value,profile):
    directory=Path(__file__).resolve().parent
    files=sorted((directory/"compositor").glob("*.py"))+sorted((directory/"compositor").glob("*.json"))
    files += [Path(__file__).resolve(),directory/"look_profile.py",directory/"make_brand_grade.py",directory.parent/"schemas/documentary-look-profile.schema.json"]
    inputs={"specification":{"path":str(specification_path),"sha256":digest(specification_path),"value":value},
            "profile":profile_evidence(profile),"pillow":PIL.__version__,"numpy":np.__version__,
            "code":{str(path.relative_to(directory.parent)):digest(path) for path in files}}
    if profile["_runtime"].get("logo_path"):
        from media_tools import resolve_tool
        executable=Path(resolve_tool("ffmpeg",required=True))
        inputs["svg_rasterizer"]={"path":str(executable),"sha256":digest(executable)}
    encoded=json.dumps(inputs,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest(),inputs


def _frame_valid(output,frame,row,size):
    if not isinstance(row,dict) or row.get("file")!=frame_name(frame): return False
    path=output/frame_name(frame)
    try:
        if path.is_symlink() or not path.is_file() or digest(path)!=row.get("sha256"): return False
        with Image.open(path) as image:
            if image.format!="PNG" or image.mode!="RGBA" or image.size!=size: return False
            image.verify()
        return (row.get("width"),row.get("height"))==size
    except (OSError,ValueError,SyntaxError): return False


def viewer_html(manifest):
    """Seekable transparent local HTML, with untrusted copy safely JSON-escaped."""
    data={key:manifest[key] for key in ("schema","fingerprint","size","fps","start_frame","end_frame","alpha","finishing_scope")}
    data["frames"]=[{"frame":row["frame"],"file":row["file"],"sha256":row["sha256"]} for _,row in sorted(manifest["frames"].items(),key=lambda item:int(item[0]))]
    literal=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c").replace("\u2028","\\u2028").replace("\u2029","\\u2029")
    width,height=manifest["size"]
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Local native plate</title>
<style>html,body{{margin:0;padding:0;width:{width}px;height:{height}px;overflow:hidden;background:transparent}}#plate{{display:block;width:{width}px;height:{height}px;object-fit:contain}}</style>
</head><body><img id="plate" alt="Native RGBA graphic"><script>
"use strict";
const plate = {literal};
const frames = new Map(plate.frames.map(row => [row.frame,row]));
let revision = 0;
window.__PLATE_METADATA__ = Object.freeze(plate);
window.renderFrame = async function(frame) {{
  if (!Number.isInteger(frame) || !frames.has(frame)) throw new RangeError("Frame is outside the exported global interval");
  const request = ++revision;
  const row = frames.get(frame);
  const pending = new Image();
  pending.decoding = "sync";
  await new Promise((resolve,reject) => {{
    pending.onload = resolve;
    pending.onerror = () => reject(new Error("Missing local plate frame " + row.file));
    pending.src = row.file;
  }});
  if (request !== revision) throw new Error("Seek was superseded by a newer frame request");
  const displayed = document.getElementById("plate");
  displayed.src = pending.src;
  if (displayed.decode) await displayed.decode();
  if (request !== revision) throw new Error("Seek was superseded by a newer frame request");
  document.documentElement.dataset.frame = String(frame);
  window.__PLATE_FRAME__ = frame;
  return {{frame,sha256:row.sha256}};
}};
window.seekToFrame = window.renderFrame;
window.__PLATE_READY__ = window.renderFrame(plate.start_frame);
</script></body></html>
'''


def export_plate(specification,output,*,resume=False):
    specification=Path(specification).resolve();value=read_json(specification)
    fps,size=validate_spec(value);profile_path=(specification.parent/value["look_profile"]).resolve()
    profile=profile_from(profile_path)
    fingerprint,inputs=_inputs(specification,value,profile)
    output=Path(output).absolute()
    if output.is_symlink() or (output/"frames").is_symlink(): raise ValueError("Plate output/frames cannot be symlinks")
    checkpoint=output/"plate_checkpoint.json";manifest_path=output/"plate_manifest.json";viewer=output/"index.html"
    for path in (checkpoint,manifest_path,viewer):
        if path.is_symlink(): raise ValueError("Plate metadata/viewer cannot follow symlinks")
    sources={Path(path).resolve() for path in inputs["profile"]["assets"]}|{specification}
    if any(path.resolve() in sources for path in (checkpoint,manifest_path,viewer)):
        raise ValueError("Plate output cannot replace an input")
    records={}
    if output.exists() and any(output.iterdir()):
        if not resume or not checkpoint.is_file(): raise ValueError("Use a new plate output directory, or --resume its matching checkpoint")
        previous=read_json(checkpoint)
        if previous.get("schema")!=SCHEMA or previous.get("fingerprint")!=fingerprint:
            raise ValueError("Plate inputs changed; preserve this export and use a new output")
        if not isinstance(previous.get("frames"),dict): raise ValueError("Invalid plate checkpoint frames")
        for key,row in previous["frames"].items():
            if not key.isdigit() or str(int(key))!=key or not value["start_frame"]<=int(key)<value["end_frame"]:
                raise ValueError("Invalid global frame in plate checkpoint")
            if _frame_valid(output,int(key),row,size): records[key]=row
    output.mkdir(parents=True,exist_ok=True)
    report={"schema":SCHEMA,"fingerprint":fingerprint,"inputs":inputs,"profile_sha256":profile["_runtime"]["sha256"],"size":list(size),"fps":str(fps),
            "start_frame":value["start_frame"],"end_frame":value["end_frame"],"kind":value["kind"],"seed":value.get("seed",0),"frames":records,
            "alpha":"straight RGBA PNG; native composition converts to associated alpha before interpolation",
            "finishing_scope":"Native source plane only. Apply the shared profile grade and complete finishing once after final composition.",
            "profile_motion":profile["motion"],"profile_sound":profile["sound"],"status":"incomplete"}
    def checkpoint_now():
        report["completed_frame_count"]=len(records)
        atomic_json(checkpoint,report);atomic_json(manifest_path,report)
    checkpoint_now()
    try:
        for frame in range(value["start_frame"],value["end_frame"]):
            if str(frame) in records: continue
            image=render_plate_frame(value,profile,frame)
            if image.mode!="RGBA" or image.size!=size: raise ValueError("Native plate returned inconsistent RGBA dimensions")
            row=atomic_frame(output/frame_name(frame),image)
            records[str(frame)]={**row,"frame":frame,"file":frame_name(frame),"source_metadata":dict(image.info)}
            checkpoint_now()
        current_value=read_json(specification);current_profile=profile_from((specification.parent/current_value["look_profile"]).resolve())
        if _inputs(specification,current_value,current_profile)[0]!=fingerprint:
            raise ValueError("Plate inputs changed during export; output remains incomplete")
        html=viewer_html(report);temporary=output/"index.html.partial"
        if temporary.is_symlink(): raise ValueError("Plate viewer temporary output cannot be a symlink")
        temporary.write_text(html,encoding="utf-8");temporary.replace(viewer)
        report["viewer"]={"file":"index.html","sha256":digest(viewer),"seek_api":"await window.renderFrame(globalFrame)","network_dependencies":[]}
        report["status"]="complete"
    except BaseException as exc:
        report["error"]=str(exc);checkpoint_now();raise
    finally:
        checkpoint_now()
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("specification",type=Path);parser.add_argument("--out",required=True,type=Path);parser.add_argument("--resume",action="store_true")
    args=parser.parse_args(argv)
    try: report=export_plate(args.specification,args.out,resume=args.resume)
    except (OSError,ValueError) as exc: parser.exit(2,f"Native plate export failed: {exc}\n")
    print(json.dumps({"status":report["status"],"frames":report["completed_frame_count"],"size":report["size"],"fps":report["fps"],"manifest":str(args.out/"plate_manifest.json")},indent=2))
    return 0


if __name__=="__main__": raise SystemExit(main())
