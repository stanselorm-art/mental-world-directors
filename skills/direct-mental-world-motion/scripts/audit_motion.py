#!/usr/bin/env python3
# Adapted from 99phx/documentary-collage-motion at c2c32f4 (MIT, Paul Dantas)
# skills/documentary-collage-motion/references/07-production-playbook-and-gotchas.md
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md
"""Measure the actual encoded picture without deciding artistic acceptance.

Cut/difference/scanline/progression concepts adapt scripts/audit_motion.py from
99phx/documentary-collage-motion, c2c32f4f26680fad736008cfea066403c24473c7.
Copyright (c) 2026 Paul Dantas; MIT notice retained at
third_party/documentary-collage-motion/LICENSE. This implementation uses
sequential local FFmpeg decode, NumPy and Pillow, never OpenCV or a service.
It replaces upstream fixed-modulo phase assumptions and shot sampling limits
with the actual Fraction cadence and complete shot coverage. Comparisons need
an explicit permission record and are never described as replication targets.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageFilter

import extract_review_evidence as native
from collage_gate3 import local_file, new_directory, overview_frames, progression_frames, make_sheet
from media_tools import probe_video_metadata, resolve_tool, tool_command

SCHEMA="documentary-motion-audit/1"
PERMISSION_SCHEMA="documentary-motion-comparison-permission/1"
DEFAULT_REGION=(.25,.10,.75,.35)
THRESHOLDS={"held_native_mean_abs_codevalues":.10,"held_native_fraction_over_two_codevalues":.001,
            "material_native_mean_abs_codevalues":1.0,
            "coherent_mean_abs_codevalues":.25,"coherent_fraction_over_three_codevalues":.005,
            "coherent_to_unfiltered_ratio":.28,"cut_mean_abs_codevalues":24.0}


def digest(path):return native.digest(Path(path))


def read_json(path):
    value=json.loads(Path(path).read_text(encoding="utf-8"))
    json.dumps(value,allow_nan=False)
    return value


def _source(role,path):
    path=local_file(path)
    return {"role":role,"path":str(path),"sha256":digest(path)}


def _geometry(probe):
    streams=probe.get("streams",[])
    if len(streams)!=1:raise ValueError("Could not identify exactly the selected v:0 video stream")
    stream=streams[0]
    width,height=int(stream["width"]),int(stream["height"])
    if width<=0 or height<=0 or width*height>64_000_000:raise ValueError("Invalid decoded image dimensions")
    if stream.get("sample_aspect_ratio","1:1") not in {"1:1","0:1","N/A"}:
        raise ValueError("Normalize non-square display pixels before auditing")
    rotations=[row.get("rotation",0) for row in stream.get("side_data_list",[])]
    if "rotate" in stream.get("tags",{}):rotations.append(stream["tags"]["rotate"])
    if any(float(value)%360 for value in rotations):raise ValueError("Normalize display rotation before auditing")
    return width,height


def scanline_region(value):
    if not isinstance(value,(list,tuple)) or len(value)!=4 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in value):
        raise ValueError("Scanline region must be four finite normalized coordinates")
    x0,y0,x1,y1=map(float,value)
    if not (0<=x0<x1<=1 and 0<=y0<y1<=1):raise ValueError("Scanline region must lie inside the image")
    return x0,y0,x1,y1


def scanline_measure(rgb,region=DEFAULT_REGION):
    """Diagnostic row signal only; content/lighting can also make stripes."""
    region=scanline_region(region);height,width=rgb.shape[:2]
    x0,y0,x1,y1=(round(region[0]*width),round(region[1]*height),round(region[2]*width),round(region[3]*height))
    x1,y1=max(x0+1,x1),max(y0+1,y1)
    values=np.asarray(rgb[y0:y1,x0:x1],dtype=np.float64)
    luminance=values@np.array([.2126,.7152,.0722])
    profile=luminance.mean(axis=1)
    mean=float(profile.mean())
    result={"region_normalized":list(region),"region_pixels":[x0,y0,x1,y1],"mean_luma_codevalues":mean,
            "period_band_pixels":[3.,12.],"scope":"Native decoded luminance row profile; scene edges, text, lighting and codec artefacts can mimic scanlines. This is not a finishing-grade pass or a direct estimate of the authored depth parameter."}
    if len(profile)<24 or values.shape[1]<8 or mean<8:
        return {**result,"status":"insufficient_region_or_exposure","period_px":None,"peak_to_peak_percent":None}
    radius=min(15,(len(profile)-1)//2)
    trend=np.convolve(np.pad(profile,(radius,radius),mode="reflect"),np.ones(2*radius+1)/(2*radius+1),mode="valid")
    signal=profile-trend
    spectrum=np.abs(np.fft.rfft(signal*np.hanning(len(signal))))
    frequencies=np.fft.rfftfreq(len(signal))
    band=(frequencies>=1/12)&(frequencies<=1/3)
    if not band.any():return {**result,"status":"insufficient_frequency_bins","period_px":None,"peak_to_peak_percent":None}
    indices=np.flatnonzero(band);peak=int(indices[np.argmax(spectrum[band])])
    depth=float(np.percentile(signal,98)-np.percentile(signal,2))/mean*100
    return {**result,"status":"measured","period_px":float(1/frequencies[peak]),
            "peak_to_peak_percent":depth,"band_peak_fraction":float(spectrum[peak]/max(float(spectrum[1:].sum()),1e-12))}


def _analysis(rgb):
    image=Image.fromarray(rgb,"RGB")
    size=native.fit_size(image.size,256)
    small=image.resize(size,Image.Resampling.BOX)
    return np.asarray(small,dtype=np.float32),np.asarray(small.filter(ImageFilter.GaussianBlur(2.0)),dtype=np.float32)


def _differences(rgb,previous,small,blurred,old_small,old_blurred):
    if previous is None:
        return {"native_mean_abs":0.,"native_fraction_over_two":0.,"analysis_mean_abs":0.,
                "coherent_mean_abs":0.,"coherent_fraction_over_three":0.,"coherence_ratio":0.,
                "strict_pixel_change":False,"visible_pixel_change":False,"coherent_image_change":False,
                "material_image_change":False,"ambiguous_small_pixel_change":False}
    delta=np.abs(rgb.astype(np.int16)-previous.astype(np.int16))
    native_mean=float(delta.mean())
    native_fraction=float(np.mean(delta.max(axis=2)>2))
    raw=float(np.abs(small-old_small).mean())
    low=np.abs(blurred-old_blurred)
    mean=float(low.mean());fraction=float(np.mean(low.max(axis=2)>3))
    ratio=mean/max(raw,1e-9)
    coherent=(mean>=THRESHOLDS["coherent_mean_abs_codevalues"] and fraction>=THRESHOLDS["coherent_fraction_over_three_codevalues"]
              and ratio>=THRESHOLDS["coherent_to_unfiltered_ratio"])
    visible=(native_mean>THRESHOLDS["held_native_mean_abs_codevalues"] or native_fraction>THRESHOLDS["held_native_fraction_over_two_codevalues"])
    strict=bool(np.any(delta))
    material=bool(coherent or native_mean>THRESHOLDS["material_native_mean_abs_codevalues"])
    return {"native_mean_abs":native_mean,"native_fraction_over_two":native_fraction,"analysis_mean_abs":raw,
            "coherent_mean_abs":mean,"coherent_fraction_over_three":fraction,"coherence_ratio":ratio,
            "strict_pixel_change":strict,"visible_pixel_change":bool(visible),"coherent_image_change":bool(coherent),
            "material_image_change":material,"ambiguous_small_pixel_change":strict and not material}


def _read_frame(stream,count):
    data=bytearray()
    while len(data)<count:
        block=stream.read(count-len(data))
        if not block:break
        data.extend(block)
    if not data:return None
    if len(data)!=count:raise ValueError("FFmpeg emitted a partial raw frame")
    return bytes(data)


def _decode_log(path,size):
    records=[];time_base=fps=None
    for line in Path(path).read_text(encoding="utf-8",errors="replace").splitlines():
        if "showinfo@decoded" not in line:continue
        config=native.CONFIG_RE.search(line)
        if config:
            pair=Fraction(config.group(1)),Fraction(config.group(2))
            if time_base is not None and pair!=(time_base,fps):raise ValueError("Video changed its decoded clock")
            time_base,fps=pair
        match=native.FRAME_RE.search(line)
        if not match:continue
        observed=native.SIZE_RE.search(line);sar=native.SAR_RE.search(line)
        if observed is None or tuple(map(int,observed.groups()))!=size:raise ValueError("Decoded frame geometry changed")
        if sar is None or sar.groups() not in {("1","1"),("0","1")}:raise ValueError("Decoded display pixels are not square")
        records.append({"n":int(match.group(1)),"pts":int(match.group(2)),"pts_time_reported":match.group(3)})
    if time_base is None or fps is None or fps<=0 or time_base<=0:raise ValueError("Exact decoded clock is missing")
    return records,time_base,fps


def stream_metrics(movie,out,ffmpeg,ffprobe,*,expected_fps=None,expected_count=None,scanlines=False,region=DEFAULT_REGION):
    probe,probe_command=probe_video_metadata(movie,ffmpeg=ffmpeg,ffprobe=ffprobe)
    width,height=_geometry(probe)
    out.mkdir(parents=True,exist_ok=False)
    command=tool_command(ffmpeg,["-hide_banner","-nostdin","-nostats","-loglevel","info","-xerror","-err_detect","explode",
          "-threads","1","-filter_threads","1","-copyts","-noautorotate","-protocol_whitelist","file,pipe",
          "-i",str(movie),"-map","0:v:0","-an","-sn","-dn",
          "-vf","format=rgb24,showinfo@decoded=checksum=0","-fps_mode","passthrough","-pix_fmt","rgb24",
          "-threads","1","-f","rawvideo","pipe:1"])
    log_path=out/"decode.log"
    frames=[];previous=old_small=old_blurred=None
    with log_path.open("wb") as log:
        process=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=log)
        try:
            while True:
                raw=_read_frame(process.stdout,width*height*3)
                if raw is None:break
                rgb=np.frombuffer(raw,dtype=np.uint8).reshape(height,width,3)
                small,blurred=_analysis(rgb)
                row={"frame":len(frames),"decoded_rgb_sha256":hashlib.sha256(raw).hexdigest(),
                     **_differences(rgb,previous,small,blurred,old_small,old_blurred)}
                if scanlines:row["scanlines"]=scanline_measure(rgb,region)
                frames.append(row)
                previous,old_small,old_blurred=rgb,small,blurred
            code=process.wait()
            if code:raise RuntimeError(f"FFmpeg failed with status {code}; see {log_path}")
        except BaseException:
            process.kill();process.wait();raise
        finally:process.stdout.close()
    decoded,time_base,fps=_decode_log(log_path,(width,height))
    if not frames or len(frames)!=len(decoded):raise ValueError("Raw RGB frame count differs from actual decode log")
    total=len(frames) if expected_count is None else expected_count
    actual_fps=fps if expected_fps is None else Fraction(str(expected_fps))
    native.validate_decode(decoded,[],[],total,actual_fps,time_base,fps)
    for row,timing in zip(frames,decoded):
        row["pts"]=timing["pts"]
        row["seconds"]=str(Fraction(row["frame"])/fps)
    native.write_json(out/"probe.json",probe)
    native.write_json(out/"commands.json",{"probe":probe_command,"decode":command})
    native.write_json(out/"decode_audit.json",{"fps":str(fps),"time_base":str(time_base),"decoded":decoded})
    return {"fps":fps,"total_frames":len(frames),"size":(width,height),"frames":frames,
            "decoded":decoded,"time_base":time_base,"probe":probe,"command":command}


def cut_candidates(frames,fps):
    gap=max(1,round(float(fps)*.18))
    candidates=[]
    for row in frames[1:]:
        if row["coherent_mean_abs"]>=THRESHOLDS["cut_mean_abs_codevalues"]:
            if candidates and row["frame"]-candidates[-1]["frame"]<gap:
                if row["coherent_mean_abs"]>candidates[-1]["score"]:
                    candidates[-1]={"frame":row["frame"],"score":row["coherent_mean_abs"]}
            else:candidates.append({"frame":row["frame"],"score":row["coherent_mean_abs"]})
    return candidates


def _shots(plan,scene,candidates,total):
    if plan is not None:source=plan["shots"];basis="authored_shot_plan"
    elif scene is not None:source=scene["shots"];basis="authored_scene"
    else:
        anchors=sorted({0,*[row["frame"] for row in candidates],total})
        source=[{"id":f"detected_{i+1:04d}","start_frame":start,"end_frame":end} for i,(start,end) in enumerate(zip(anchors,anchors[1:]))]
        basis="automatic_cut_candidates_not_editorial_ground_truth"
    return [{"id":row["id"],"start_frame":row["start_frame"],"end_frame":row["end_frame"],
             "frames":progression_frames(row["start_frame"],row["end_frame"]),"basis":basis} for row in source]


def shot_measurements(shots,metrics,fps):
    result=[]
    for shot in shots:
        start,end=shot["start_frame"],shot["end_frame"]
        rows=metrics[start+1:end]
        meaningful=[row["frame"] for row in rows if row["coherent_image_change"]]
        visible=[row["frame"] for row in rows if row["visible_pixel_change"]]
        longest=run=0;longest_end=start
        for row in rows:
            run=0 if row["coherent_image_change"] else run+1
            if run>longest:longest,longest_end=run,row["frame"]
        duration=Fraction(end-start)/fps
        quiet=Fraction(longest)/fps
        dead=end-start>=3 and not meaningful
        warnings=[]
        if dead:warnings.append("dead_shot_candidate" if not visible else "only_unstructured_or_small_pixel_changes")
        elif duration>=1 and quiet>=max(Fraction(3,4),duration/2):warnings.append("long_quiet_interval_candidate")
        result.append({**shot,"coherent_change_frames":meaningful,"visible_change_frames":visible,
                       "dead_shot_candidate":dead,"longest_quiet_frames":longest,
                       "longest_quiet_interval":[max(start,longest_end-longest+1),longest_end] if longest else None,
                       "longest_quiet_seconds":str(quiet),"warnings":warnings,
                       "scope":"Noise-suppressed coherent pixel change, not proof of meaningful physical action. Grain-only changes do not satisfy this measure. Reading holds and subtle motion need the native reviewer."})
    return result


def cadence_measurements(cadence,metrics,fps):
    intervals=max(0,len(metrics)-1)
    duration=Fraction(intervals)/fps
    changed=[row["frame"] for row in metrics[1:] if row["strict_pixel_change"]]
    material=[row["frame"] for row in metrics[1:] if row["material_image_change"]]
    coherent=[row["frame"] for row in metrics[1:] if row["coherent_image_change"]]
    measured={"observed_changed_image_fps":float(Fraction(len(changed))/duration) if duration else 0.,
              "observed_coherent_change_fps":float(Fraction(len(coherent))/duration) if duration else 0.,
              "observed_material_change_fps":float(Fraction(len(material))/duration) if duration else 0.,
              "measurement_interval_seconds":str(duration),"actual_changed_frames":changed,
              "actual_coherent_change_frames":coherent,
              "actual_material_change_frames":material,
              "definition":"Strict changed-image FPS counts every nonidentical decoded RGB frame, including tiny differences of uncertain cause. Material/coherent rates are reported separately. All use the exact first-to-last frame interval and are distinct from container FPS."}
    if cadence is None:return {**measured,"status":"unverified_no_scene","expected":None,"phase_violations":[],
                              "scope":"Observed changes only; an exact source scene is required to verify its phase and structural exceptions"}
    expected=[cadence.frame_record(frame) for frame in range(len(metrics))]
    violations=[row["frame"] for row in metrics[1:] if not expected[row["frame"]]["updating_frame"] and row["material_image_change"]]
    ambiguous=[row["frame"] for row in metrics[1:] if not expected[row["frame"]]["updating_frame"] and row["ambiguous_small_pixel_change"]]
    absent=[row["output_frame"] for row in expected[1:] if row["updating_frame"] and not metrics[row["output_frame"]]["strict_pixel_change"]]
    absent_material=[row["output_frame"] for row in expected[1:] if row["updating_frame"] and not metrics[row["output_frame"]]["material_image_change"]]
    ticks=cadence.update_frames()
    status=("inconsistent" if violations else "inconclusive_small_decoded_changes" if ambiguous else
            "inconclusive_no_visible_change" if not changed and intervals else
            "inconclusive_insufficient_frames" if not intervals else "consistent_observed_holds")
    return {**measured,"status":status,"expected":cadence.describe(),"frames":expected,
            "expected_update_frames":ticks,"expected_schedule_image_fps":float(Fraction(max(0,len(ticks)-1))/duration) if duration else 0.,
            "phase_violations":violations,"ambiguous_hold_frames":ambiguous,
            "expected_updates_without_visible_change":absent,"expected_updates_without_material_change":absent_material,
            "scope":"The shared Fraction evaluator predicts allowed whole-finished-frame updates, including cut resets and finite structural events. Off-grid material changes are violations. Smaller nonzero differences remain explicitly ambiguous: they can be codec reconstruction, subpixel glyph/motion changes or another cause, and are never silently certified as holds. Unchanged content cannot prove a scheduled tick executed; no renderer or aesthetic pass is inferred."}


def _expected(scene_path,plan,sources):
    if scene_path is None:return None,None,None
    scene_path=local_file(scene_path);sources.append(_source("scene",scene_path))
    scene=read_json(scene_path)
    if "look_profile" in scene and not isinstance(scene["look_profile"],str):
        raise ValueError("Audit scene must refer to an actual local profile file, not an injected runtime profile")
    from compositor.renderer import Renderer, fingerprint, scene_assets
    renderer=Renderer(scene,scene_path.parent)
    picture_fingerprint,_=fingerprint(scene,scene_path.parent,1,renderer.subframes)
    for path in scene_assets(scene,scene_path.parent):sources.append(_source("scene_asset",path))
    scripts=Path(__file__).parent
    for path in sorted((scripts/"compositor").glob("*.py"))+sorted((scripts/"compositor").glob("*.json")):
        sources.append(_source("cadence_runtime",path))
    for path in [scripts/"look_profile.py",scripts/"make_brand_grade.py",scripts.parent/"schemas/documentary-look-profile.schema.json"]:
        sources.append(_source("cadence_runtime",path))
    if plan is not None:
        if Fraction(str(plan["fps"]))!=renderer.fps or plan["total_frames"]!=renderer.scene["total_frames"]:
            raise ValueError("Scene and plan clocks/counts differ")
        a=[(row["id"],row["start_frame"],row["end_frame"]) for row in plan["shots"]]
        b=[(row["id"],row["start_frame"],row["end_frame"]) for row in renderer.scene["shots"]]
        if a!=b:raise ValueError("Scene and plan shot bounds differ")
        actual={(row["from"],row["to"]):row for row in renderer.scene.get("transitions",[])}
        for boundary in plan["boundaries"]:
            row=actual.get((boundary["from"],boundary["to"]))
            if row is None or row["cut_frame"]!=boundary["cut_frame"] or row.get("execution",{}).get("name")!=boundary.get("execution",{}).get("name"):
                raise ValueError("Scene and plan actual transition/cut identities differ")
    return renderer.scene,renderer.cadence,picture_fingerprint


def _samples(movie,out,frames,metadata,ffmpeg):
    out.mkdir(parents=True,exist_ok=False)
    size=native.fit_size(metadata["size"],320)
    filter_path=out/"selection.ffscript"
    filter_path.write_text(f"showinfo@decoded=checksum=0,select='{native.select_expression(frames)}',showinfo@selected=checksum=0,scale={size[0]}:{size[1]}:flags=lanczos,setsar=1\n")
    command=tool_command(ffmpeg,["-hide_banner","-nostdin","-nostats","-loglevel","info","-xerror","-err_detect","explode",
          "-threads","1","-filter_threads","1","-copyts","-noautorotate","-protocol_whitelist","file,pipe",
          "-i",str(movie),"-map","0:v:0","-an","-sn","-dn","-filter_script:v",str(filter_path),
          "-fps_mode","passthrough","-c:v","png","-pix_fmt","rgb24","-threads","1","-start_number","0",str(out/"selected_%08d.png")])
    decoded,selected,base,fps=native.decode_and_extract(command,out/"decode.log",metadata["total_frames"],metadata["size"])
    native.validate_decode(decoded,selected,frames,metadata["total_frames"],metadata["fps"],base,fps)
    if decoded!=metadata["decoded"]:raise ValueError("Progression extraction changed decoded frame timing")
    records={}
    for index,frame in enumerate(frames):
        old=out/f"selected_{index:08d}.png";path=out/f"frame_{frame:08d}.png";old.rename(path)
        with Image.open(path) as image:
            image.load()
            if image.size!=size or image.format!="PNG":raise ValueError("Progression extraction returned incorrect images")
        records[frame]={"id":f"audit_f{frame:08d}","file":str(path),"sha256":digest(path),"width":size[0],"height":size[1],
                        "frame":frame,"source_decoded_rgb_sha256":metadata["frames"][frame]["decoded_rgb_sha256"],
                        "scope":"Reduced decoded sample; no crop, no native-size or visual-review claim"}
    native.write_json(out/"commands.json",{"decode":command})
    native.write_json(out/"decode_audit.json",{"fps":str(fps),"time_base":str(base),"decoded":decoded,"selected":selected})
    return records


def comparison_permission(path,against):
    if path is None:raise ValueError("Comparison requires an explicit user-own/approved-benchmark permission record")
    path=local_file(path);value=read_json(path)
    fields={"schema","kind","video_sha256","authorized_by","statement"}
    if not isinstance(value,dict) or set(value)!=fields or value.get("schema")!=PERMISSION_SCHEMA:
        raise ValueError("Invalid comparison permission schema/fields")
    if value["kind"] not in {"user_own_earlier_film","approved_benchmark"}:
        raise ValueError("Comparison must be the user's earlier film or an explicitly approved benchmark")
    if any(not isinstance(value[key],str) or not value[key].strip() for key in ("authorized_by","statement")):
        raise ValueError("Comparison permission needs an actor and explicit statement")
    if value["video_sha256"]!=digest(against):raise ValueError("Comparison permission does not bind this exact movie")
    return path,value


def _comparison_sheets(out,current,reference,pairs):
    from PIL import ImageDraw
    result=[]
    for offset in range(0,len(pairs),6):
        group=pairs[offset:offset+6]
        canvas=Image.new("RGB",(680,52+len(group)*218),"#f3f1ed");draw=ImageDraw.Draw(canvas)
        font=native.face(14)
        draw.text((10,12),"CURRENT FILM",font=font,fill="#242126")
        draw.text((350,12),"AUTHORIZED COMPARISON",font=font,fill="#242126")
        cells=[]
        for row,pair in enumerate(group):
            for column,(records,key) in enumerate(((current,"current_frame"),(reference,"comparison_frame"))):
                record=records[pair[key]]
                with Image.open(record["file"]) as image:
                    size=native.fit_size(image.size,320)
                    if size[1]>176:
                        size=(max(1,round(size[0]*176/size[1])),176)
                    tile=image.convert("RGB").resize(size,Image.Resampling.LANCZOS)
                x=column*340+(340-size[0])//2;y=52+row*218
                draw.text((column*340+10,y),f"f{pair[key]} | t={pair['seconds']}s",font=font,fill="#242126")
                canvas.paste(tile,(x,y+28))
                cells.append({"side":"current" if column==0 else "comparison","frame":pair[key],"image_sha256":record["sha256"],"box":[x,y+28,x+size[0],y+28+size[1]]})
        path=out/f"comparison_{offset//6:04d}.jpg";canvas.save(path,"JPEG",quality=94,subsampling=0)
        result.append({"file":str(path),"sha256":digest(path),"cells":cells,
                       "scope":"Same elapsed decoded time, aspect preserved; no semantic synchronization or replication instruction"})
    return result


def audit_motion(video,output,*,plan=None,scene=None,scanlines=False,region=DEFAULT_REGION,
                 against=None,permission=None,ffmpeg=None,ffprobe=None):
    video=local_file(video);region=scanline_region(region)
    if type(scanlines) is not bool:raise ValueError("scanlines must be an explicit boolean")
    if (against is None)!=(permission is None):raise ValueError("Comparison movie and explicit permission must be supplied together")
    sources=[_source("movie",video),_source("audit_code",__file__),
             _source("extractor_code",native.__file__),_source("sheet_code",Path(__file__).with_name("collage_gate3.py")),
             _source("media_tools_code",Path(__file__).with_name("media_tools.py"))]
    if plan is not None:
        plan_path=local_file(plan);plan,_,_=native.load_plan(plan_path);sources.append(_source("plan",plan_path))
    actual_scene,cadence,picture_fingerprint=_expected(scene,plan,sources)
    expected_fps=Fraction(str(plan["fps"])) if plan is not None else cadence.fps if cadence else None
    expected_count=plan["total_frames"] if plan is not None else cadence.total_frames if cadence else None
    if against is not None:
        against=local_file(against);permission_path,authorization=comparison_permission(permission,against)
        sources.extend([_source("comparison_movie",against),_source("comparison_permission",permission_path)])
    ffmpeg=resolve_tool("ffmpeg",ffmpeg,required=True);ffprobe=resolve_tool("ffprobe",ffprobe)
    sources.append(_source("ffmpeg",ffmpeg))
    if ffprobe:sources.append(_source("ffprobe",ffprobe))
    label_path=getattr(native.face(14),"path",None)
    if label_path and Path(label_path).is_file():sources.append(_source("diagnostic_label_font",label_path))
    out=new_directory(output);marker=out/"_INCOMPLETE.json"
    with marker.open("x",encoding="utf-8") as stream:json.dump({"schema":SCHEMA,"status":"incomplete"},stream)
    try:
        measured=stream_metrics(video,out/"decode",ffmpeg,ffprobe,expected_fps=expected_fps,expected_count=expected_count,scanlines=scanlines,region=region)
        if actual_scene is not None and measured["size"]!=(actual_scene["width"],actual_scene["height"]):
            raise ValueError("Movie native dimensions differ from the exact source scene")
        fps=measured["fps"];total=measured["total_frames"]
        candidates=cut_candidates(measured["frames"],fps)
        shot_rows=shot_measurements(_shots(plan,actual_scene,candidates,total),measured["frames"],fps)
        timing=cadence_measurements(cadence,measured["frames"],fps)
        samples=sorted(set(overview_frames(total))|{frame for row in shot_rows for frame in row["frames"]})
        sample_rows=_samples(video,out/"samples",samples,measured,ffmpeg)
        local_rows={frame:{**row,"file":Path(row["file"]).relative_to(out).as_posix()} for frame,row in sample_rows.items()}
        sheets=[]
        for ordinal,shot in enumerate(shot_rows):
            ident=f"motion_shot_{ordinal:05d}"
            items=[{"frame":frame,"label":shot["id"]+" "+("all short-shot frames" if len(shot["frames"])<3 else ["START","MIDDLE","END"][i])} for i,frame in enumerate(shot["frames"])]
            sheet=make_sheet(out,f"sheets/{ident}.jpg",ident,"motion_progression",shot["id"]+" | measured progression, review required",[items],local_rows)
            sheet["scope"]="Reduced decoded progression; does not substitute for native review"
            sheets.append(sheet);shot["progression_sheet"]=sheet["file"]
        comparison=None
        if against is not None:
            reference=stream_metrics(against,out/"comparison_decode",ffmpeg,ffprobe)
            end=min(Fraction(total)/fps,Fraction(reference["total_frames"])/reference["fps"])
            valid=[frame for frame in overview_frames(total) if Fraction(frame)/fps<end]
            if not valid:raise ValueError("Comparison has no overlapping decoded interval")
            pairs=[{"current_frame":frame,"comparison_frame":int(Fraction(frame)*reference["fps"]/fps),"seconds":str(Fraction(frame)/fps)} for frame in valid]
            ref_rows=_samples(against,out/"comparison_samples",sorted({row["comparison_frame"] for row in pairs}),reference,ffmpeg)
            comparison={"permission":authorization,"permission_scope":"Explicit local declaration for this exact movie, not independent authentication of rights",
                        "fps":str(reference["fps"]),"total_frames":reference["total_frames"],"mapping":pairs,
                        "sheets":_comparison_sheets(out,sample_rows,ref_rows,pairs),
                        "scope":"User's own earlier film or approved benchmark, compared at common elapsed times; no downloaded or creator-replication reference"}
        warnings=[]
        for row in shot_rows:
            warnings.extend({"kind":warning,"shot_id":row["id"],"start_frame":row["start_frame"],"end_frame_exclusive":row["end_frame"],
                             "fix":"Inspect the native progression and actual playback; restore the intended action or document a justified reading hold."} for warning in row["warnings"])
        if timing["phase_violations"]:
            warnings.append({"kind":"cadence_hold_changes","frames":timing["phase_violations"],
                             "fix":"Compare the actual retained source map and encoded holds; finish and grain must be held together after motion evaluation."})
        if timing.get("ambiguous_hold_frames"):
            warnings.append({"kind":"ambiguous_small_decoded_hold_changes","frames":timing["ambiguous_hold_frames"],
                             "fix":"Inspect native pixels and compare the retained source PNGs/encode. Small differences may be reconstruction or real subpixel changes; do not count them as verified identical holds."})
        if timing["status"]=="inconclusive_no_visible_change":
            warnings.append({"kind":"unobservable_cadence_in_static_picture","frames":[0,total-1],
                             "fix":"Provide actual visible authored progression; declared update ticks cannot verify an unchanged film."})
        scanline_report=None
        if scanlines:
            selected=[{"frame":frame,**measured["frames"][frame]["scanlines"]} for frame in overview_frames(total)]
            scanline_report={"sample_frames":overview_frames(total),"measurements":selected,
                             "scope":"Measurements from the native RGB decode at the recorded region; reduced contact sheets are not used for frequency analysis. Content confounds and low exposure remain explicit."}
        for row in sources:
            if digest(local_file(row["path"]))!=row["sha256"]:raise ValueError("Source, code, tool or profile asset changed during audit")
        artifacts={str(path.relative_to(out)):digest(path) for path in sorted(out.rglob("*")) if path.is_file() and path!=marker}
        report={"schema":SCHEMA,"status":"measured_review_required","technical_status":"attention_required" if warnings else "no_detected_numeric_issue",
                "created_utc":datetime.now(timezone.utc).isoformat(),"sources":sources,"source_files_unchanged":True,
                "source_scene_fingerprint":picture_fingerprint,
                "video":{"fps":str(fps),"total_frames":total,"size":list(measured["size"]),"duration_seconds":str(Fraction(total)/fps)},
                "method":"Every actual frame decoded sequentially to native RGB with exact PTS/count/FPS audit; no seeking, fps resampling, OpenCV or hosted analysis",
                "thresholds":THRESHOLDS,"cadence":timing,"automatic_cut_candidates":candidates,
                "cut_scope":"Pixel-discontinuity candidates with temporal suppression; matched cuts and gradual transitions may not exceed the threshold. Authored cuts remain authoritative for scheduled phase.",
                "shots":shot_rows,"frame_metrics":measured["frames"],"progression_sheets":sheets,"samples":list(local_rows.values()),
                "scanlines":scanline_report,"comparison":comparison,"warnings":warnings,"artifacts":artifacts,
                "scope":"Technical picture measurements and review candidates only. No aesthetic verdict, normal-speed viewing, semantic action validation, audio listening or acceptance score. A still film cannot earn motion approval from its expected tick metadata.",
                "audio_review":"not_performed"}
        native.write_json(out/"_audit_pending.json",report);marker.unlink();(out/"_audit_pending.json").rename(out/"audit.json")
        return report
    except BaseException as exc:
        (out/"audit.json").unlink(missing_ok=True)
        native.write_json(out/"FAILED.json",{"schema":SCHEMA,"status":"failed","error":str(exc)})
        raise


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path);parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--plan",type=Path);parser.add_argument("--scene",type=Path)
    parser.add_argument("--scanlines",action="store_true")
    parser.add_argument("--scanline-region",default=".25,.10,.75,.35",help="Normalized x0,y0,x1,y1 of a representative region")
    parser.add_argument("--against",type=Path);parser.add_argument("--comparison-permission",type=Path)
    parser.add_argument("--ffmpeg");parser.add_argument("--ffprobe")
    args=parser.parse_args(argv)
    try:
        region=tuple(float(part) for part in args.scanline_region.split(","))
        report=audit_motion(args.video,args.out,plan=args.plan,scene=args.scene,scanlines=args.scanlines,region=region,
                            against=args.against,permission=args.comparison_permission,ffmpeg=args.ffmpeg,ffprobe=args.ffprobe)
    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
        parser.exit(2,f"Motion audit failed: {exc}\n")
    print(json.dumps({"status":report["status"],"technical_status":report["technical_status"],"warnings":len(report["warnings"]),
                      "cadence_status":report["cadence"]["status"],"audit":str(args.out.resolve()/"audit.json")},indent=2))
    return 1 if report["technical_status"]=="attention_required" else 0


if __name__=="__main__":raise SystemExit(main())
