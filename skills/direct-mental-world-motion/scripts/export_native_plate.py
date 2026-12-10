#!/usr/bin/env python3
"""Export exact profile-driven native RGBA graphics for local Tier A scenes.

PNG sources are rendered with the actual compositor component/type functions.
Opt-in kind=group evaluates separate planes on a transparent shared shutter;
master finishing and cadence stay deferred until the complete composition.
Opt-in kind=scene exports the finished opaque full composition through that
same native renderer; its manifest forbids applying another master finish.
The generated local HTML viewer seeks the supplied global frame through a
completion Promise; it contains no remote dependencies, timers or second theme.
Shared full-film finishing is deliberately applied after composition, once.
"""
# Physical motion uses the same native implementation adapted from
# 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/references/01-motion-and-easing.md and
# skills/documentary-collage-motion/references/02-colors-and-looks.md and
# skills/documentary-collage-motion/references/03-transitions-catalog.md and
# skills/documentary-collage-motion/references/04-cutout-and-rotoscoping.md and
# skills/documentary-collage-motion/references/05-typography-and-modules.md and
# skills/documentary-collage-motion/references/08-creative-remix-engine.md and
# skills/documentary-collage-motion/references/07-production-playbook-and-gotchas.md and
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md.
# Final whole-raster hold sequencing also adapts scripts/style_grade.py;
# original exact-frame native export avoids a second finish or cadence pass.
# Copyright (c) 2026 Paul Dantas. MIT; retained notice:
# third_party/documentary-collage-motion/LICENSE. No GSAP/hosted dependency.
from __future__ import annotations

import argparse
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import PIL
from PIL import Image

from compositor.cli import atomic_frame,atomic_json,digest,frame_name
from compositor.components import render_component, COLLAGE_COMPONENTS
from compositor.profile_skin import profile_evidence,profile_from,skin_component,skin_type
from compositor.typography import plane_size,render_type
from compositor.physical_motion import MOTION_FIELDS
from compositor.image_sequence import validate_image_spec
from look_profile import read_json

SCHEMA="documentary-native-plate/1"


def validate_spec(value):
    if not isinstance(value,dict) or value.get("schema")!=SCHEMA:
        raise ValueError(f"Plate schema must be {SCHEMA}")
    allowed={"schema","look_profile","kind","spec","fps","start_frame","end_frame","seed","canvas_size"}
    if set(value)-allowed: raise ValueError("Unknown plate fields: "+", ".join(sorted(set(value)-allowed)))
    if value.get("kind") not in {"component","text","image","shape","texture","scene","group"} or not isinstance(value.get("spec"),dict):
        raise ValueError("Plate kind must be component/text/image/shape/texture/group/scene with a native spec object")
    if not isinstance(value.get("look_profile"),str) or not value["look_profile"] or "://" in value["look_profile"]:
        raise ValueError("Plate requires a local look_profile.json path")
    group = value["kind"] == "group"
    if group:
        spec = value["spec"]
        if "canvas_size" in value:
            raise ValueError("A group uses its actual native size, not a resized canvas")
        if "scene" in spec:
            if set(spec) != {"scene", "shot_id", "layer_ids"} or not isinstance(spec["scene"], dict):
                raise ValueError("An in-scene group needs scene, shot_id and explicit layer_ids")
            ids = spec["layer_ids"]
            if (not isinstance(ids, list) or len(ids) < 2 or any(not isinstance(i, str) or not i for i in ids)
                    or len(set(ids)) != len(ids)):
                raise ValueError("Group layer_ids must select at least two distinct expanded planes")
            if not isinstance(spec["shot_id"], str) or not spec["shot_id"]:
                raise ValueError("In-scene groups require an actual shot_id")
            return validate_spec({**value, "kind": "scene", "spec": spec["scene"]})
        if set(spec)-{"size", "layers", "camera", "subframes", "total_frames"} or not isinstance(spec.get("layers"), list):
            raise ValueError("An isolated group needs size, layers and optional camera, subframes and total_frames")
        if not spec["layers"] or any(not isinstance(row, dict) for row in spec["layers"]):
            raise ValueError("Native group layers must be nonempty native layer objects")
        if not isinstance(spec.get("camera", {}), dict):
            raise ValueError("Group camera must be an object")
        if type(spec.get("subframes", 3)) is not int or not 3 <= spec.get("subframes", 3) <= 5:
            raise ValueError("Group subframes must be an integer from 3 to 5")
    scene_group=value["kind"]=="scene"
    if scene_group:
        specification=value["spec"]
        if specification.get("schema")!="mental-world-compositor/1":
            raise ValueError("A scene plate requires a full mental-world-compositor/1 composition")
        if "look_profile" in specification:
            raise ValueError("A scene plate selects its one look_profile at the outer plate level")
        if "canvas_size" in value: raise ValueError("A scene plate uses its actual master dimensions; canvas_size cannot resize it")
        size=(specification.get("width"),specification.get("height"))
        if any(type(v)is not int or v<=0 for v in size) or size[0]*size[1]>64_000_000:
            raise ValueError("A scene plate needs real positive master dimensions")
    else:size=plane_size(value["spec"])
    validate_image_spec({**value["spec"], "kind": value["kind"]})
    if "canvas_size" in value:
        canvas=value["canvas_size"]
        if not isinstance(canvas,(list,tuple)) or len(canvas)!=2 or any(type(v)is not int or v<=0 for v in canvas) or canvas[0]*canvas[1]>64_000_000:
            raise ValueError("Plate canvas_size must be two positive integers below 64 million pixels")
        size=tuple(canvas)
    try: fps=Fraction(str(value.get("fps",30)))
    except (ValueError,ZeroDivisionError) as exc: raise ValueError("FPS must be a positive rational number") from exc
    if fps<=0: raise ValueError("FPS must be positive")
    start,end=value.get("start_frame"),value.get("end_frame")
    if type(start)is not int or type(end)is not int or not 0<=start<end:
        raise ValueError("Export needs a positive global half-open frame range")
    if end-start>60*fps: raise ValueError("Export at most 60 seconds of picture per plate pass")
    if group and (type(value["spec"].get("total_frames", end)) is not int or value["spec"].get("total_frames", end) < end):
        raise ValueError("Group total_frames must include its exported half-open interval")
    if type(value.get("seed",0))is not int: raise ValueError("Plate seed must be an integer")
    if scene_group:
        if Fraction(str(value["spec"].get("fps")))!=fps:
            raise ValueError("Scene and plate FPS must match exactly")
        if type(value["spec"].get("total_frames"))is not int or end>value["spec"]["total_frames"]:
            raise ValueError("Scene plate range must lie inside its real global timeline")
        if "seed" in value and value["seed"]!=value["spec"].get("seed",0):
            raise ValueError("Scene and plate seeds must agree")
    return fps,size


def uses_native_motion(value):
    return value["kind"] not in {"scene", "group"} and ("canvas_size" in value
        or (value["kind"] == "component" and value["spec"].get("component", value["spec"].get("type")) in COLLAGE_COMPONENTS) or value["kind"] not in {"component","text"} or any(key in value["spec"] for key in MOTION_FIELDS))


def native_scene_group(value,profile):
    """A finished opaque composition, not a transparent multi-layer export.

    This Tier A interchange route deliberately uses Renderer.render(), with
    its actual cut clock, exposure, physical execution, delivered snapshot and
    profile finishing. The consumer places the result at native size and does
    not apply a second grade, grain, transition or motion pass.
    """
    validate_spec(value)
    if value["kind"]!="scene":raise ValueError("native_scene_group needs kind scene")
    result=deepcopy(value["spec"]);result["look_profile"]=profile
    return result


def _native_scene_renderer(value,profile):
    from compositor.renderer import Renderer
    return Renderer(native_scene_group(value,profile),profile["_runtime"]["root"])


def render_scene_plate_frame(renderer,frame):
    image=renderer.render(frame,finishing=True).convert("RGBA")
    image.info["native_scene"]={"global_frame":frame,"render_evidence":deepcopy(renderer.frame_evidence),
        "alpha_scope":"Opaque full composition stored as RGBA with alpha 255; not a transparent layer group",
        "finishing_scope":"Already finished exactly once through the native compositor; no second grade, grain, motion or blur",
        "clock_scope":"Actual global delivery clock, including the shared delivered-raster snapshot hook"}
    return image


def native_group_scene(value, profile):
    """Use the same editable planes as a real native shot, never a flat layer.

    A scene-backed group references explicit already-expanded plane IDs. The
    standalone form is a neutral, single-shot timeline starting at global 0.
    Original scene handles and era changes require the scene-backed form.
    """
    fps, size = validate_spec(value)
    if value["kind"] != "group":
        raise ValueError("A transparent native group needs kind group")
    spec = value["spec"]
    if "scene" in spec:
        return {**deepcopy(spec["scene"]), "look_profile": profile}
    # Invisible helpers satisfy the existing semantic schema, just as for
    # isolated motion plates. They never join the selected group or paint.
    layers = deepcopy(spec["layers"])
    if any(str(row.get("id", "")).startswith("__group_empty__") for row in layers):
        raise ValueError("Reserved helper ID in group")
    helpers = [{"id": "__group_empty__"+role, "role": role, "kind": "shape",
                "size": [1, 1], "opacity": 0, "fill": [0, 0, 0, 0]}
               for role in ("background", "midground", "foreground", "atmosphere")]
    total = spec.get("total_frames", value["end_frame"])
    return {"schema": "mental-world-compositor/1", "width": size[0], "height": size[1],
            "fps": str(fps), "total_frames": total, "seed": value.get("seed", 0),
            "look_profile": profile, "motion_blur": {"subframes": spec.get("subframes", 3), "shutter": .5},
            "shots": [{"id": "group-shot", "start_frame": 0, "end_frame": total,
                       "camera": deepcopy(spec.get("camera", {})), "layers": [*layers, *helpers]}],
            "transitions": []}


def _native_group_renderer(value, profile):
    from compositor.renderer import Renderer
    renderer = Renderer(native_group_scene(value, profile), profile["_runtime"]["root"])
    spec = value["spec"]
    sid = spec.get("shot_id", "group-shot")
    shot = next((row for row in renderer.scene["shots"] if row["id"] == sid), None)
    if (shot is None or value["start_frame"] < shot["start_frame"] or value["end_frame"] > shot["end_frame"]):
        raise ValueError("The native group interval must lie within its actual source shot")
    if any(t["start_frame"] < value["end_frame"] and t["end_frame"] > value["start_frame"]
           for t in renderer.scene.get("transitions", [])):
        raise ValueError("Group export isolates ordinary shot planes; use kind scene for transition handles")
    actual = sorted(shot["layers"], key=lambda layer: -float(layer.get("z", 0)))
    names = set(spec.get("layer_ids", [row["id"] for row in actual
                                     if not row["id"].startswith("__group_empty__")]))
    selected = [layer for layer in actual if layer["id"] in names]
    if len(selected) < 2 or len(selected) != len(names):
        raise ValueError("Select at least two real expanded planes from the named shot")
    if any(layer.get("blend_mode", "normal") != "normal" for layer in selected):
        raise ValueError("A transparent native group cannot preserve blends against an unknown external background")
    first, last = actual.index(selected[0]), actual.index(selected[-1])
    if any(layer["id"] not in names and (layer.get("opacity", 1) or layer.get("keyframes"))
           for layer in actual[first:last+1]):
        raise ValueError("An isolated group cannot flatten around an intervening visible plane")
    renderer.plate_group = (shot, selected)
    return renderer


def render_group_plate_frame(renderer, frame):
    """Integrate associated RGBA over the identical guarded master exposure."""
    from compositor.renderer import unpremultiply, project
    shot, selected = renderer.plate_group
    names = [row["id"] for row in selected]
    renderer._render_frame_index = frame
    times = renderer.sample_times(frame)
    renderer._frame_source_keys = set()
    renderer._exposure_bin = renderer._effective_shutter/len(times)
    try:
        total = None
        for stamp in times:
            planes = renderer.shot(shot, stamp, only_layers=names, transparent=True)
            if total is None:
                total = planes
            else:
                total += planes
        result = unpremultiply(total/len(times))
        metadata = {key: renderer.source_metadata[key] for key in sorted(renderer._frame_source_keys)}
    finally:
        renderer._frame_source_keys = None
        renderer._exposure_bin = 0.
    result.info.update(native_group={
        "shot_id": shot["id"], "global_frame": frame, "sample_times": times,
        "exposure_guard": renderer._exposure_guard, "source_metadata": metadata,
        "planes": [{"id": layer["id"], "kind": layer.get("kind", "shape"),
                    "role": layer["role"], "z": layer.get("z", 0),
                    "recipe": layer.get("_recipe", {}).get("name"),
                    "transform": project(layer, shot.get("camera", {}), frame, renderer.width, renderer.height)}
                   for layer in selected],
        "alpha_extrema": list(result.getchannel("A").getextrema()),
        "scope": "Separate native planes in real depth order; geometry and exposure baked once. Master finishing and whole-raster cadence deferred."},
        profile_motion=renderer.profile["motion"], profile_sound=renderer.profile["sound"])
    return result


def native_motion_scene(value,profile):
    """A real transparent native plane, not an independent HTML animator.

    Old component/text specifications retain their exact source-only route.
    Opt-in motion plates include the same finite exposure/geometry as Tier B;
    consumers must not apply that layer's physical motion or blur a second time.
    All local asset paths remain relative to the profile directory, as fonts
    and logo assets are in the existing native-plate contract.
    """
    fps,size=validate_spec(value)
    layer={"id":"plate","role":"midground","x":size[0]/2,"y":size[1]/2,
           **value["spec"],"kind":value["kind"]}
    # Roles preserve the normal schema, but empty helper planes are invisible
    # and excluded when drawing the exported isolated layer.
    inert=[{"id":"empty-"+role,"role":role,"kind":"shape","size":[1,1],"opacity":0,"fill":[0,0,0,0]}
           for role in ("background","midground","foreground","atmosphere") if role!=layer["role"]]
    return {"schema":"mental-world-compositor/1","width":size[0],"height":size[1],"fps":str(fps),
            "total_frames":value["end_frame"],"seed":value.get("seed",0),"look_profile":profile,
            "motion_blur":{"subframes":3,"shutter":.5},
            "shots":[{"id":"plate-shot","start_frame":0,"end_frame":value["end_frame"],
                      "layers":[layer,*inert]}],"transitions":[]}


def _native_motion_renderer(value,profile):
    from compositor.renderer import Renderer
    return Renderer(native_motion_scene(value,profile),profile["_runtime"]["root"])


def render_motion_plate_frame(renderer,frame):
    from compositor.renderer import unpremultiply,project
    shot=renderer.scene["shots"][0];layer=shot["layers"][0]
    # This is an isolated ungraded plane: retain every smooth master frame.
    # The final whole composition applies its own cut-aligned hold after
    # shared finishing. Numeral raster states still stay discrete across the
    # exposure; freezing the entire layer here would apply cadence too early.
    renderer._render_frame_index=frame
    times=renderer.sample_times(frame)
    renderer._frame_source_keys=set()
    renderer._exposure_bin=renderer._effective_shutter/len(times)
    try:
        samples=[renderer.shot(shot,time,only_layer=layer["id"],transparent=True) for time in times]
    finally:
        renderer._exposure_bin=0.
    result=unpremultiply(sum(samples)/len(samples))
    metadata={key:renderer.source_metadata[key] for key in sorted(renderer._frame_source_keys)}
    renderer._frame_source_keys=None
    result.info.update(native_motion={"global_frame":frame,"sample_times":times,
                                      "exposure_guard":renderer._exposure_guard,
                                      "resolved_motion":layer.get("_physical_motion"),
                                      "transform":project(layer,shot.get("camera",{}),frame,renderer.width,renderer.height),
                                      "events":renderer.motion_events,"source_metadata":metadata,
                                      "scope":"Same native geometry/raster and real temporal exposure, ungraded RGBA; do not animate or blur this physical layer twice"},
                       profile_motion=renderer.profile["motion"],profile_sound=renderer.profile["sound"])
    if renderer.cadence.enabled:
        result.info["cadence"]={"mode":renderer.cadence.mode,"phase_frames":renderer.cadence.phase,
                                "application":"Deferred until final whole-composition finishing; this isolated RGBA plane remains smoothly sampled"}
    return result


def render_plate_frame(value,profile,frame):
    """Native RGBA layer, or explicitly already-finished opaque scene plate."""
    fps,_=validate_spec(value)
    if type(frame)is not int or not value["start_frame"]<=frame<value["end_frame"]:
        raise ValueError("Requested plate frame is outside its exported global interval")
    if value["kind"]=="scene":
        return render_scene_plate_frame(_native_scene_renderer(value,profile),frame)
    if value["kind"] == "group":
        return render_group_plate_frame(_native_group_renderer(value, profile), frame)
    if uses_native_motion(value):
        return render_motion_plate_frame(_native_motion_renderer(value,profile),frame)
    if value["kind"]=="component":
        spec=skin_component(value["spec"],profile)
        return render_component(spec,frame=frame,fps=float(fps),seed=value.get("seed",0),asset_root=profile["_runtime"]["root"],
                                data_frame=frame if profile.get("cadence","smooth")!="smooth" else None)
    return render_type(skin_type(value["spec"],profile),frame=frame,fps=float(fps),asset_root=profile["_runtime"]["root"])


def _inputs(specification_path,value,profile):
    directory=Path(__file__).resolve().parent
    files=sorted((directory/"compositor").glob("*.py"))+sorted((directory/"compositor").glob("*.json"))
    files += [Path(__file__).resolve(),directory/"look_profile.py",directory/"make_brand_grade.py",directory.parent/"schemas/documentary-look-profile.schema.json"]
    inputs={"specification":{"path":str(specification_path),"sha256":digest(specification_path),"value":value},
            "profile":profile_evidence(profile),"pillow":PIL.__version__,"numpy":np.__version__,
            "code":{str(path.relative_to(directory.parent)):digest(path) for path in files}}
    if uses_native_motion(value) or value["kind"] in {"scene", "group"}:
        from compositor.renderer import scene_assets
        actual = (native_scene_group(value, profile) if value["kind"] == "scene" else
                  native_group_scene(value, profile) if value["kind"] == "group" else
                  native_motion_scene(value, profile))
        paths=scene_assets(actual,profile["_runtime"]["root"])
        inputs["motion_assets"]={str(path):digest(path) for path in paths}
    if profile["_runtime"].get("logo_path") or any(Path(path).suffix.lower()==".svg" for path in inputs.get("motion_assets",{})):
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
    if "cadence" in manifest:data["cadence"]=manifest["cadence"]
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
    motion_renderer=_native_motion_renderer(value,profile) if uses_native_motion(value) else None
    scene_renderer=_native_scene_renderer(value,profile) if value["kind"]=="scene" else None
    group_renderer = _native_group_renderer(value, profile) if value["kind"] == "group" else None
    fingerprint,inputs=_inputs(specification,value,profile)
    output=Path(output).absolute()
    if output.is_symlink() or (output/"frames").is_symlink(): raise ValueError("Plate output/frames cannot be symlinks")
    checkpoint=output/"plate_checkpoint.json";manifest_path=output/"plate_manifest.json";viewer=output/"index.html"
    for path in (checkpoint,manifest_path,viewer):
        if path.is_symlink(): raise ValueError("Plate metadata/viewer cannot follow symlinks")
    sources={Path(path).resolve() for path in [*inputs["profile"]["assets"],*inputs.get("motion_assets",{})]}|{specification}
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
    if motion_renderer is not None:
        report["motion_scope"]="Native physical geometry and three real temporal samples are already in each RGBA frame. Composite at the authored placement; do not repeat layer motion/blur. Shared master finishing still happens once."
        report["physical_motion_events"]=motion_renderer.motion_events
        if motion_renderer.image_sequences.sequences:
            report["image_sequences"]=motion_renderer.image_sequences.describe()
    if group_renderer is not None:
        shot, selected = group_renderer.plate_group
        names = [row["id"] for row in selected]
        report.update(group={"shot_id": shot["id"], "ordered_layer_ids": names,
                             "source": "actual scene" if "scene" in value["spec"] else "standalone native shot"},
                      seed=group_renderer.scene.get("seed", 0),
                      motion_scope="Real per-plane geometry and shared guarded exposure baked once. Place at native size; do not reanimate or reblur.",
                      finishing_scope="Unfinished transparent group. Source pregrades/materials are retained. Grade, grain, finish and apply cadence once to the entire master after composition.",
                      physical_motion_events=[row for row in group_renderer.motion_events
                                              if row.get("shot_id") == shot["id"] and row.get("target") in names])
        if group_renderer.image_sequences.sequences:
            report["image_sequences"] = group_renderer.image_sequences.describe()
    if scene_renderer is not None:
        report.update(alpha="Opaque full composition stored as straight RGBA PNG, alpha 255; not a transparent multi-layer group",
                      finishing_scope="Already fully graded and finished exactly once. Place at native master size without a second grade, grain, motion, transition or blur pass.",
                      motion_scope="Complete scene uses the identical local native evaluator, delivery clock, temporal exposure and physical transitions as Tier B.",
                      seed=scene_renderer.scene.get("seed",0),
                      physical_motion_events=scene_renderer.motion_events)
        if scene_renderer.cadence.enabled:report["cadence"]=scene_renderer.cadence.describe()
        if scene_renderer.image_sequences.sequences:
            report["image_sequences"]=scene_renderer.image_sequences.describe()
    elif profile.get("cadence","smooth")!="smooth":
        report["cadence"]={"mode":profile["cadence"],"phase_frames":profile.get("cadence_phase",0),
                           "application":"Deferred until final whole-composition finishing; isolated RGBA frames remain smooth and ungraded"}
    def checkpoint_now():
        report["completed_frame_count"]=len(records)
        atomic_json(checkpoint,report);atomic_json(manifest_path,report)
    checkpoint_now()
    try:
        for frame in range(value["start_frame"],value["end_frame"]):
            if str(frame) in records: continue
            image=(render_scene_plate_frame(scene_renderer,frame) if scene_renderer is not None else
                   render_group_plate_frame(group_renderer,frame) if group_renderer is not None else
                   render_motion_plate_frame(motion_renderer,frame) if motion_renderer is not None else render_plate_frame(value,profile,frame))
            if image.mode!="RGBA" or image.size!=size: raise ValueError("Native plate returned inconsistent RGBA dimensions")
            row=atomic_frame(output/frame_name(frame),image)
            records[str(frame)]={**row,"frame":frame,"file":frame_name(frame),"source_metadata":dict(image.info)}
            checkpoint_now()
        if group_renderer is not None:
            # Re-read the exact output, even on resume. An opaque world in
            # RGBA storage is a finished scene, not a transparent layer group.
            limits = []
            for row in records.values():
                with Image.open(output/row["file"]) as stored:
                    limits.append(stored.getchannel("A").getextrema())
            if not any(lo < 255 for lo, _ in limits) or not any(hi > 0 for _, hi in limits):
                raise ValueError("Native group has no measured transparency or no painted support; isolate real foreground planes or use kind scene")
            report["group"]["measured_alpha_extrema"] = [min(v[0] for v in limits), max(v[1] for v in limits)]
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
