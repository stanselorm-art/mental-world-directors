#!/usr/bin/env python3
"""Add collage review views to the complete native final-movie extraction.

The 24 overview, four-frame showpiece and every-shot progression requirements
adapt the review workflow of 99phx/documentary-collage-motion at
c2c32f4f26680fad736008cfea066403c24473c7, scripts/audit_motion.py and
references/07-production-playbook-and-gotchas.md. Copyright (c) 2026 Paul Dantas;
MIT notice retained at third_party/documentary-collage-motion/LICENSE.
This source-bound envelope and exact selection code are original. Extraction
uses the existing complete sequential decoder unchanged, never a render cache.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw

import extract_review_evidence as native

SCHEMA = "documentary-collage-evidence/1"
SHOWPIECES = frozenset({"torn_paper_rip", "portal_flythrough",
                       "silhouette_lens_wipe", "z_rotation_sweep"})


def local_file(value):
    path = Path(value).expanduser().absolute()
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
        raise ValueError("Review sources must be actual local files, not symlinks")
    if not path.is_file():
        raise ValueError(f"Missing local review source: {path}")
    return path.resolve()


def new_directory(value):
    path = Path(value).expanduser().absolute()
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
        raise ValueError("Review output cannot use symlinks")
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError("Use a new or empty review directory; earlier evidence is preserved")
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def overview_frames(total):
    if type(total) is not int or total < 1:
        raise ValueError("Overview needs a positive integer frame count")
    count = min(24, total)
    return [0] if count == 1 else [(total-1)*index//(count-1) for index in range(count)]


def progression_frames(start, end):
    if any(type(value) is not int for value in (start, end)) or not 0 <= start < end:
        raise ValueError("Progression needs an actual nonempty half-open shot interval")
    return list(range(start, end)) if end-start < 3 else [start, (start+end-1)//2, end-1]


def showpiece_frames(boundary, fps):
    start, cut, end = (boundary.get(key) for key in ("start_frame", "cut_frame", "end_frame"))
    if any(type(value) is not int for value in (start, cut, end)) or not 0 < start < cut < end:
        raise ValueError("A showpiece needs a real lead-in and settlement for four distinct frames")
    rate=native.rational(fps,"Showpiece FPS")
    name=boundary.get("execution",{}).get("name")
    if name=="torn_paper_rip":
        duration=boundary.get("execution",{}).get("parameters",{}).get("duration_seconds",.44)
        if isinstance(duration,bool):raise ValueError("Tear duration must be a positive number")
        seconds=Fraction(str(duration))
        if not Fraction(2,5)<=seconds<=Fraction(12,25):raise ValueError("Tear duration must remain within .40–.48 seconds")
        span=seconds*rate
        if end-cut<span:raise ValueError("Tear review window is shorter than its physical duration")
        # At .40 seconds even the early quarter lies one complete10fps hold
        # after the cut. Mid/late separation is a different retained source
        # under normal10/12fps delivery, including a shortened phased first hold.
        early=cut+max(1,math.ceil(span/4))
        middle=cut+max(early-cut+1,math.ceil(span*Fraction(11,20)))
        frames=[cut-1,early,middle,end]
    elif name=="portal_flythrough":
        middle=min(cut-2,(start+cut)//2)
        frames=[start-1,middle,cut-1,end]
    elif name=="silhouette_lens_wipe":
        frames=[start-1,(start+cut)//2,cut,end]
    elif name=="z_rotation_sweep":
        frames=[start-1,(start+cut)//2,(cut+end)//2,end]
    else:raise ValueError("Unknown collage showpiece")
    if len(set(frames))!=4 or frames!=sorted(frames) or frames[0]<start-1 or frames[-1]>end:
        raise ValueError("Showpiece window cannot provide four distinct advancing review samples")
    return frames


def selections(plan):
    timestamps = overview_frames(plan["total_frames"])
    shots = [{"id":row["id"], "frames":progression_frames(row["start_frame"], row["end_frame"])}
             for row in plan["shots"]]
    showpieces = [{"id":row["id"], "execution":row["execution"]["name"], "frames":showpiece_frames(row,plan["fps"])}
                  for row in plan["boundaries"] if row.get("execution", {}).get("name") in SHOWPIECES]
    extras = sorted(set(timestamps) | {frame for row in shots+showpieces for frame in row["frames"]})
    return timestamps, shots, showpieces, extras


def image_record(root, path, ident, role, scope, frames, cells=None, **extra):
    path = Path(path).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Review image must be confined to the evidence directory")
    with Image.open(path) as image:
        image.load()
        width, height = image.size
    return {"id":ident, "file":path.relative_to(root).as_posix(), "sha256":native.digest(path),
            "width":width, "height":height, "role":role, "scope":scope,
            "frames":sorted(set(frames)), "cells":[] if cells is None else cells, **extra}


def make_sheet(root, filename, ident, role, title, rows, native_rows, *, edge=280):
    """Make a navigation image; each actual thumbnail points to a native row."""
    if not rows or any(not row for row in rows):
        raise ValueError("A contact sheet needs nonempty actual frame rows")
    first = next(iter(native_rows.values()))
    size = (first["width"], first["height"])
    thumb = native.fit_size(size, edge)
    cw, ch = max(180, thumb[0]+16), thumb[1]+48
    canvas = Image.new("RGB", (max(map(len, rows))*cw, 46+len(rows)*ch), "#f3f1ed")
    draw = ImageDraw.Draw(canvas)
    title_font, label_font = native.face(16), native.face(12)
    draw.text((10,12),native.fitted_text(draw,title,title_font,canvas.width-20),font=title_font,fill="#242126")
    cells = []
    for ri, row in enumerate(rows):
        for ci, item in enumerate(row):
            frame, label = item["frame"], item["label"]
            record = native_rows[frame]
            path = root/record["file"]
            if native.digest(path) != record["sha256"]:
                raise ValueError("Native source image changed before sheet construction")
            with Image.open(path) as image:
                if image.size != size:
                    raise ValueError("Native image dimensions changed")
                tile = image.convert("RGB").resize(thumb, Image.Resampling.LANCZOS)
            x, y = ci*cw, 46+ri*ch
            draw.text((x+8,y+3),f"f{frame}",font=label_font,fill="#242126")
            draw.text((x+8,y+19),native.fitted_text(draw,label,label_font,cw-16),font=label_font,fill="#504b55")
            tx, ty = x+(cw-thumb[0])//2, y+40
            canvas.paste(tile,(tx,ty))
            cells.append({"image_id":record["id"], "sha256":record["sha256"], "frame":frame,
                          "box":[tx,ty,tx+thumb[0],ty+thumb[1]], "label":label})
    path = root/filename
    path.parent.mkdir(parents=True,exist_ok=True)
    canvas.save(path,"JPEG",quality=94,subsampling=0)
    return image_record(root,path,ident,role,"reduced_sheet",[cell["frame"] for cell in cells],cells,label=title)


def _original_navigation(root, index, native_rows):
    size = (index["extraction"]["width"], index["extraction"]["height"])
    thumb = native.fit_size(size,200)
    cw, ch = max(180,thumb[0]+16), thumb[1]+64
    rows = []
    for number, sheet in enumerate(index["sheets"]):
        path = root/"native"/sheet["file"]
        if native.digest(path) != sheet["sha256"]:
            raise ValueError("Original native navigation sheet changed")
        cells=[]
        for cell in sheet["cells"]:
            original = native_rows[cell["frame"]]
            x, y = cell["column"]*cw, 48+cell["row"]*ch
            cells.append({"image_id":original["id"],"sha256":original["sha256"],"frame":cell["frame"],
                          "box":[x,y,x+cw,y+ch],"label":cell["label"]})
        rows.append(image_record(root,path,f"native_navigation_{number:05d}","native_navigation","reduced_sheet",
                                 [cell["frame"] for cell in cells],cells,
                                 label="Original native extraction navigation; whole cell bounds include its labels"))
    return rows


def build_gate3(movie, plan_path, output, *, full_shots=None, ffmpeg=None, ffprobe=None):
    movie, plan_path = local_file(movie), local_file(plan_path)
    plan, _, fps = native.load_plan(plan_path)
    timestamps, shots, showpieces, extras = selections(plan)
    full_shots = [] if full_shots is None else full_shots
    if (not isinstance(full_shots,list) or any(not isinstance(value,str) for value in full_shots)
            or len(full_shots)!=len(set(full_shots))):
        raise ValueError("Full-shot requests must be distinct actual shot IDs")
    known={row["id"] for row in plan["shots"]}
    if set(full_shots)-known:
        raise ValueError("Full-shot request names an unknown shot")
    sources=[{"role":"movie","path":str(movie),"sha256":native.digest(movie)},
             {"role":"plan","path":str(plan_path),"sha256":native.digest(plan_path)},
             {"role":"gate3_code","path":str(Path(__file__).resolve()),"sha256":native.digest(Path(__file__))},
             {"role":"native_extractor_code","path":str(Path(native.__file__).resolve()),"sha256":native.digest(Path(native.__file__))},
             {"role":"media_tools_code","path":str(Path(native.__file__).parent/"media_tools.py"),
              "sha256":native.digest(Path(native.__file__).parent/"media_tools.py")}]
    label_path=getattr(native.face(16),"path",None)
    if label_path and Path(label_path).is_file():
        sources.append({"role":"diagnostic_label_font","path":str(Path(label_path).resolve()),"sha256":native.digest(Path(label_path))})
    out = new_directory(output)
    marker=out/"_INCOMPLETE.json"
    with marker.open("x",encoding="utf-8") as stream:
        json.dump({"schema":SCHEMA,"gate":"gate3","status":"incomplete"},stream)
    try:
        index=native.extract(SimpleNamespace(video=movie,manifest=plan_path,out=out/"native",
                   max_edge=960,full_resolution=True,full_shots=",".join(full_shots),
                   extra_frames=",".join(map(str,extras)),ffmpeg=ffmpeg,ffprobe=ffprobe))
        index_path=out/"native/index.json"
        sources.append({"role":"native_index","path":str(index_path),"sha256":native.digest(index_path)})
        original_frames={row["frame"]:row for row in index["frames"]}
        if not set(extras)<=set(original_frames):
            raise ValueError("Original extraction omitted requested collage frames")
        images=[]
        native_rows={}
        for frame,row in sorted(original_frames.items()):
            path=out/"native"/row["file"]
            record=image_record(out,path,f"native_f{frame:08d}","native_frame","native",[frame])
            if record["sha256"]!=row["sha256"]:
                raise ValueError("Original extracted frame changed")
            native_rows[frame]=record
            images.append(record)
        images.extend(_original_navigation(out,index,native_rows))
        overview_items=[{"frame":frame,"label":"Evenly spaced whole-film timestamp"} for frame in timestamps]
        images.append(make_sheet(out,"sheets/collage_overview.jpg","collage_overview","overview_sheet",
                                 "Collage overview | actual encoded frames; no review decision",
                                 [overview_items[i:i+4] for i in range(0,len(overview_items),4)],native_rows))
        coverage_shots=[]
        for number,row in enumerate(shots):
            ident=f"shot_progression_{number:05d}"
            items=[{"frame":frame,"label":row["id"]+" "+("all short-shot frames" if len(row["frames"])<3 else ["START","MIDDLE","END"][i])}
                   for i,frame in enumerate(row["frames"])]
            images.append(make_sheet(out,f"sheets/{ident}.jpg",ident,"shot_progression",
                           row["id"]+" | nominal progression; actual motion requires review",[items],native_rows))
            coverage_shots.append({**row,"image_id":ident})
        coverage_showpieces=[]
        for number,row in enumerate(showpieces):
            ident=f"showpiece_{number:05d}"
            labels={"torn_paper_rip":["LAST DELIVERED SHEET","OPENING / FIBRES","SEPARATING HALVES","WINDOW END"],
                    "portal_flythrough":["BEFORE","GROWING APERTURE","PRE-CUT TAKEOVER","WINDOW END"],
                    "silhouette_lens_wipe":["BEFORE","PASSING SILHOUETTE","COVERED CUT","WINDOW END"],
                    "z_rotation_sweep":["BEFORE","OUTGOING ROTATION","INCOMING ROTATION","WINDOW END"]}[row["execution"]]
            items=[{"frame":frame,"label":label} for frame,label in zip(row["frames"],labels)]
            images.append(make_sheet(out,f"sheets/{ident}.jpg",ident,"showpiece_strip",
                                     row["id"]+" | "+row["execution"],[items],native_rows))
            coverage_showpieces.append({"id":row["id"],"frames":row["frames"],"image_id":ident})
        for row in sources:
            if native.digest(local_file(row["path"]))!=row["sha256"]:
                raise ValueError("Source or code changed during Gate 3 extraction")
        for row in images:
            if native.digest(out/row["file"])!=row["sha256"]:
                raise ValueError("Review image changed before publication")
        evidence={"schema":SCHEMA,"gate":"gate3","status":"generated_review_required",
                  "created_utc":datetime.now(timezone.utc).isoformat(),
                  "scope":"Native images from the actual encoded movie, complete existing native boundary windows, and additive collage views. Extraction integrity only; no viewing, normal-speed playback, listening, aesthetic rubric or acceptance claim.",
                  "sources":sources,"coverage":{"total_frames":plan["total_frames"],"fps":str(fps),
                      "timestamp_frames":timestamps,"native_image_ids":[row["id"] for _,row in sorted(native_rows.items())],
                      "shots":coverage_shots,"showpieces":coverage_showpieces,
                      "native_index_sha256":native.digest(index_path)},"images":images,
                  "metadata":{"source_files_unchanged":True,"frame_basis":native.FRAME_BASIS,
                      "native_boundary_gate":"The original native review/index remains unchanged and its binding/review gate is independent",
                      "original_navigation":"Every original extraction navigation sheet is included as a reduced sheet; none substitutes for a native image",
                      "overview_rule":"min(24,total_frames) distinct integer timestamps spanning first through last decoded frame",
                      "showpiece_rule":"Execution-aware four distinct in-window samples. Tear: cut-1,quarter/55%-duration post-cut samples,window end; portal: growing aperture/pre-cut takeover; silhouette: passing/cut coverage; Z sweep: outgoing/incoming rotation. Exact plan FPS is used; original complete boundary windows remain.",
                      "shot_rule":"start,floor((start+end-1)/2),end-1; every frame when duration is below three"}}
        native.write_json(out/"_evidence_pending.json",evidence)
        marker.unlink()
        (out/"_evidence_pending.json").rename(out/"evidence.json")
        return evidence
    except BaseException as exc:
        (out/"evidence.json").unlink(missing_ok=True)
        native.write_json(out/"FAILED.json",{"schema":SCHEMA,"gate":"gate3","status":"failed","error":str(exc)})
        raise


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path);parser.add_argument("plan",type=Path)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--full-shots",default="",help="Comma-separated extra complete shot intervals; native boundary coverage is always retained")
    parser.add_argument("--ffmpeg");parser.add_argument("--ffprobe")
    args=parser.parse_args(argv)
    try:
        result=build_gate3(args.video,args.plan,args.out,full_shots=native.csv_values(args.full_shots,"--full-shots"),ffmpeg=args.ffmpeg,ffprobe=args.ffprobe)
    except (ValueError,OSError,RuntimeError) as exc:
        parser.exit(2,f"Gate 3 extraction failed: {exc}\n")
    print(json.dumps({"status":result["status"],"native_images":len(result["coverage"]["native_image_ids"]),
                      "overview_timestamps":len(result["coverage"]["timestamp_frames"]),
                      "shot_strips":len(result["coverage"]["shots"]),"showpiece_strips":len(result["coverage"]["showpieces"]),
                      "evidence":str(args.out.resolve()/"evidence.json")},indent=2))
    return 0


if __name__=="__main__":raise SystemExit(main())
