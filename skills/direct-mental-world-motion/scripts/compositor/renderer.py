"""Global-frame perspective planes, premultiplied composition and six transitions.

Transforms use Pillow's associated-alpha RGBa bicubic sampler. Source/warp
channels are 8-bit associated alpha, composition/temporal averaging float32.
This avoids RGBA's hidden unpremultiply/re-premultiply and four slow float
warps. One-channel quantization is bounded by 1/255; analytical tests retain
that explicit tolerance rather than claiming a floating-point image sampler.
"""
# Physical-motion integration adapts recipes from 99phx/documentary-collage-motion
# c2c32f4f26680fad736008cfea066403c24473c7, files
# skills/documentary-collage-motion/references/01-motion-and-easing.md and
# skills/documentary-collage-motion/references/02-colors-and-looks.md and
# skills/documentary-collage-motion/references/03-transitions-catalog.md and
# skills/documentary-collage-motion/references/04-cutout-and-rotoscoping.md and
# skills/documentary-collage-motion/references/05-typography-and-modules.md and
# skills/documentary-collage-motion/references/08-creative-remix-engine.md and
# skills/documentary-collage-motion/references/07-production-playbook-and-gotchas.md and
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md.
# Cadence/finish sequencing also adapts scripts/style_grade.py; the Fraction
# clock and original native raster evaluation do not use its video IO.
# Copyright (c) 2026 Paul Dantas. MIT; retained notice:
# third_party/documentary-collage-motion/LICENSE. Projection/sampling code is
# implemented locally with NumPy/Pillow; no upstream hosted runtime is used.
from __future__ import annotations
from collections import OrderedDict
from copy import deepcopy
from fractions import Fraction
from functools import lru_cache
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageOps

from .easing import ease, keyframes
from .textures import texture, torn_paper_mask, apply_layer_effects
from .typography import render_type, word_cue_clock, _padding
from .components import render_component, COLLAGE_COMPONENTS
from . import collage_scenes
from .transfers import (RegisteredMorph, transfer_geometry, sweep_plane, ownership_mask,
                        reading_surface_geometry, plane_points)
from .finishing import finish_frame, brand_drift
from .cadence import Cadence
from .image_sequence import SequenceRegistry, validate_image_spec
from .profile_skin import (bind_scene, legacy_color, profile_assets,
                           profile_keyframes, material_plane, motion_progress, apply_card_edge)
from .physical_motion import (prepare_scene as prepare_motion_scene, evaluate_motion,
                              shake_offset, raster_phase, source_image_spec,
                              apply_raster_motion, motion_assets, prepare_layer, verify_sheet_sources,
                              raster_motion_points)
from .collage_transitions import (prepare_scene as prepare_collage_scene,
                                  render_execution, finish_execution,
                                  exposure_controls as collage_exposure_controls,
                                  seam_state, _cover_scale, _record as record_collage)

SCHEMA = "mental-world-compositor/1"
TRANSITIONS = frozenset({"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"})
ROLES = frozenset({"background", "midground", "foreground", "atmosphere"})
ANIMATED_COMPONENTS = frozenset({"counter", "map_route", "timeline_bar", "data_chart", "chapter_card", "title_sting", "end_card"}) | COLLAGE_COMPONENTS
LAYER_DEFAULTS = {"x": 0, "y": 0, "scale": 1, "scale_x": 1, "scale_y": 1, "rotation": 0, "opacity": 1,
                  "rotation_x": 0, "rotation_y": 0}
# A shared native-pixel craft limit, independent of brand identity. The
# configured shutter remains the upper bound; slow exposures stay unchanged.
REGISTERED_EXPOSURE_LIMIT_PX = 4.
CAMERA_DEFAULTS = {"x": 0, "y": 0, "z": 0, "zoom": 1, "rotation": 0, "focus_z": 0, "focus_blur": 0}


def finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


def rgba(value):
    if isinstance(value, str):
        return ImageColor.getcolor(value, "RGBA")
    if isinstance(value, (list, tuple)) and len(value) in (3, 4) and all(type(v) is int and 0 <= v <= 255 for v in value):
        return tuple(value)+(255,) if len(value) == 3 else tuple(value)
    raise ValueError("A color needs a Pillow color string or 3/4 integer channels")


def premultiply(image):
    array = np.asarray(image.convert("RGBA"), dtype=np.float32)/255
    array[..., :3] *= array[..., 3:4]
    return array


def unpremultiply(array):
    a = np.clip(np.asarray(array, dtype=np.float32), 0, 1)
    rgb = np.divide(a[..., :3], a[..., 3:4], out=np.zeros_like(a[..., :3]), where=a[..., 3:4] > 1e-8)
    return Image.fromarray(np.uint8(np.rint(np.clip(np.concatenate((rgb, a[..., 3:4]), axis=2), 0, 1)*255)), "RGBA")


def associated_image(array):
    a = np.clip(array, 0, 1).copy()
    a[..., :3] = np.minimum(a[..., :3], a[..., 3:4])
    packed = np.uint8(np.rint(a*255))
    return Image.frombytes("RGBa", (packed.shape[1], packed.shape[0]), packed.tobytes())


def composite(destination, source, mode="normal"):
    """Alpha-aware Porter-Duff source-over, including separable blend modes."""
    da, sa = destination[..., 3:4], source[..., 3:4]
    if mode == "normal":
        rgb = source[..., :3]+destination[..., :3]*(1-sa)
    else:
        cs = np.divide(source[..., :3], sa, out=np.zeros_like(source[..., :3]), where=sa > 1e-8)
        cd = np.divide(destination[..., :3], da, out=np.zeros_like(destination[..., :3]), where=da > 1e-8)
        if mode == "multiply": mixed = cs*cd
        elif mode == "screen": mixed = 1-(1-cs)*(1-cd)
        elif mode == "add": mixed = np.minimum(1, cs+cd)
        else: raise ValueError(f"Unsupported blend mode: {mode}")
        rgb = (1-sa)*destination[..., :3]+(1-da)*source[..., :3]+sa*da*mixed
    return np.concatenate((rgb, sa+da*(1-sa)), axis=2)


def project(layer, camera, frame, width, height):
    transform, view = profile_keyframes(layer, frame, LAYER_DEFAULTS), profile_keyframes(camera, frame, CAMERA_DEFAULTS)
    if any(key in layer for key in ("_physical_motion", "idle_motion", "puppet", "pivot")):
        physical = evaluate_motion(layer, frame, width, height)
        for name in ("x", "y", "rotation", "rotation_x", "rotation_y"):
            transform[name] += physical[name]
        transform["scale"] *= physical["scale"]
        transform["opacity"] *= physical["opacity"]
        for name in ("pivot", "perspective"):
            if name in physical: transform[name] = physical[name]
    if "perspective" in layer: transform["perspective"] = float(layer["perspective"])
    if camera.get("_physical_shakes"):
        shake_x, shake_y = shake_offset(camera, frame)
        view["x"] -= shake_x; view["y"] -= shake_y
    focal = float(camera.get("focal_length", 1200))
    denominator = focal+float(layer.get("z", 0))-view["z"]
    if focal <= 0 or denominator <= 0 or view["zoom"] <= 0:
        raise ValueError("Camera focal length, projected depth and zoom must be positive")
    depth, angle = focal/denominator, math.radians(-view["rotation"])
    dx, dy = transform["x"]-width/2-view["x"], transform["y"]-height/2-view["y"]
    pose = {**transform, "x": width/2+(dx*math.cos(angle)-dy*math.sin(angle))*depth*view["zoom"],
            "y": height/2+(dx*math.sin(angle)+dy*math.cos(angle))*depth*view["zoom"],
            "scale": transform["scale"]*depth*view["zoom"], "rotation": transform["rotation"]-view["rotation"],
            "depth_factor": depth, "focus_blur": abs(float(layer.get("z", 0))-view["focus_z"])/focal*view["focus_blur"]}
    return collage_scenes.apply_pose(layer, frame, width, height, pose) if "_recipe" in layer else pose


def plane_matrix(transform, source_size, delivery_scale=1):
    """Forward source-pixel homography, including the actual articulated pivot.

    X/Y/Z rotations are composed in that order. Positive local Z approaches
    the lens. The same matrix supplies raster inverse sampling and native-pixel
    exposure probes; an edge cannot cross the lens or a singular plane.
    """
    w, h = source_size
    if "_plane_matrix" in transform:
        matrix = np.asarray(transform["_plane_matrix"], np.float64).copy()
        if matrix.shape != (3, 3) or not np.all(np.isfinite(matrix)) or abs(np.linalg.det(matrix)) < 1e-10:
            raise ValueError("Explicit material homography must be finite and invertible")
        support = matrix@np.array([[0., w, w, 0.], [0., 0., h, h], [1., 1., 1., 1.]])
        if np.any(support[2] <= 1e-9): raise ValueError("Explicit material plane crosses the lens")
        matrix[:2] *= delivery_scale
        return matrix/matrix[2, 2]
    pivot = transform.get("pivot", [.5, .5])
    sx, sy = transform["scale"]*transform["scale_x"], transform["scale"]*transform["scale_y"]
    ax, ay, az = (math.radians(transform.get(name, 0)) for name in ("rotation_x", "rotation_y", "rotation"))
    cx, cy, cz, snx, sny, snz = math.cos(ax), math.cos(ay), math.cos(az), math.sin(ax), math.sin(ay), math.sin(az)
    rx = np.array([[1.,0,0],[0,cx,-snx],[0,snx,cx]])
    ry = np.array([[cy,0,sny],[0,1.,0],[-sny,0,cy]])
    rz = np.array([[cz,-snz,0],[snz,cz,0],[0,0,1.]])
    rotation = rz@ry@rx@np.diag([sx,sy,1.])
    focal = float(transform.get("perspective", 1050.))
    if not math.isfinite(focal) or focal <= 0: raise ValueError("Plane perspective must be positive")
    x,y = transform["x"],transform["y"]
    matrix = np.array([[focal*rotation[0,0]-x*rotation[2,0],focal*rotation[0,1]-x*rotation[2,1],x*focal],
                       [focal*rotation[1,0]-y*rotation[2,0],focal*rotation[1,1]-y*rotation[2,1],y*focal],
                       [-rotation[2,0],-rotation[2,1],focal]],np.float64)
    matrix = matrix@np.array([[1.,0.,-w*pivot[0]],[0.,1.,-h*pivot[1]],[0.,0.,1.]])
    support = matrix@np.array([[0.,w,w,0.],[0.,0.,h,h],[1.,1.,1.,1.]])
    if not np.all(np.isfinite(support)) or np.min(support[2]) <= 1e-6 or abs(np.linalg.det(matrix)) < 1e-8:
        raise ValueError("Projective plane crosses the lens or is singular")
    matrix[:2] *= delivery_scale
    return matrix/matrix[2,2]


def projected_points(points, transform, source_size, delivery_scale=1):
    """Actual projected controls; ordinary old affine planes keep old math."""
    if not transform.get("rotation_x",0) and not transform.get("rotation_y",0) and "pivot" not in transform and "_plane_matrix" not in transform:
        return plane_points(points,transform,source_size)*delivery_scale
    points=np.asarray(points,np.float64)
    projected=plane_matrix(transform,source_size,delivery_scale)@np.column_stack((points,np.ones(len(points)))).T
    if np.any(projected[2]<=0):raise ValueError("Projected point crosses the lens")
    return (projected[:2]/projected[2]).T


def centered_affine_pose(transform, source_size):
    """Represent an articulated affine plane by its centre for registration."""
    if "pivot" not in transform or transform.get("rotation_x", 0) or transform.get("rotation_y", 0):return transform
    centre=projected_points([[source_size[0]/2,source_size[1]/2]],transform,source_size)[0]
    out={**transform,"x":float(centre[0]),"y":float(centre[1])}
    out.pop("pivot",None)
    return out


def warp_plane(source, transform, size, delivery_scale=1):
    """Warp associated channels once into a clipped ROI with subpixel centers."""
    image = source if isinstance(source, Image.Image) and source.mode == "RGBa" else associated_image(source)
    w, h = image.size
    sx, sy = transform["scale"]*transform["scale_x"]*delivery_scale, transform["scale"]*transform["scale_y"]*delivery_scale
    if abs(sx) < 1e-8 or abs(sy) < 1e-8 or transform["opacity"] <= 0:
        return None
    if transform.get("rotation_x",0) or transform.get("rotation_y",0) or "pivot" in transform or "_plane_matrix" in transform:
        matrix=plane_matrix(transform,image.size,delivery_scale)
        support=matrix@np.array([[0.,w,w,0.],[0.,0.,h,h],[1.,1.,1.,1.]])
        corners=support[:2]/support[2]
        left,top=max(0,math.floor(corners[0].min())-2),max(0,math.floor(corners[1].min())-2)
        right,bottom=min(size[0],math.ceil(corners[0].max())+2),min(size[1],math.ceil(corners[1].max())+2)
        if left>=right or top>=bottom:return None
        inverse=np.linalg.inv(matrix)@np.array([[1.,0.,left],[0.,1.,top],[0.,0.,1.]])
        inverse/=inverse[2,2]
        warped=image.transform((right-left,bottom-top),Image.Transform.PERSPECTIVE,tuple(inverse.ravel()[:8]),Image.Resampling.BICUBIC)
        array=np.asarray(warped,dtype=np.float32)/255
        array[...,:3]=np.minimum(array[...,:3],array[...,3:4]);array*=max(0,min(1,transform["opacity"]))
        return array,left,top
    angle = math.radians(transform["rotation"]); c, s = math.cos(angle), math.sin(angle)
    matrix = np.array([[c*sx, -s*sy, transform["x"]*delivery_scale], [s*sx, c*sy, transform["y"]*delivery_scale], [0, 0, 1]], dtype=np.float64)
    matrix[:2, 2] -= matrix[:2, :2]@np.array([w/2, h/2])
    corners = matrix@np.array([[0, w, w, 0], [0, 0, h, h], [1, 1, 1, 1]])
    left, top = max(0, math.floor(corners[0].min())-2), max(0, math.floor(corners[1].min())-2)
    right, bottom = min(size[0], math.ceil(corners[0].max())+2), min(size[1], math.ceil(corners[1].max())+2)
    if left >= right or top >= bottom:
        return None
    inverse = np.linalg.inv(matrix); inverse[:2, 2] += inverse[:2, :2]@np.array([left, top])
    warped = image.transform((right-left, bottom-top), Image.Transform.AFFINE, tuple(inverse[:2].ravel()), Image.Resampling.BICUBIC)
    array = np.asarray(warped, dtype=np.float32)/255
    array[..., :3] = np.minimum(array[..., :3], array[..., 3:4])
    array *= max(0, min(1, transform["opacity"]))
    return array, left, top


def shape_plane(spec):
    size = tuple(spec.get("size", [256, 256])); canvas = Image.new("RGBA", size); draw = ImageDraw.Draw(canvas)
    for item in spec.get("primitives", [spec]):
        kind = item.get("shape", "rectangle"); box = item.get("box", [2, 2, size[0]-3, size[1]-3])
        fill, stroke = rgba(item.get("fill", legacy_color("shape_fill"))), rgba(item["stroke"]) if item.get("stroke") else None
        width = int(item.get("stroke_width", 2))
        if width <= 0: raise ValueError("Shape stroke_width must be positive")
        if kind in {"rect", "rectangle"}: draw.rectangle(box, fill=fill, outline=stroke, width=width)
        elif kind == "rounded_rectangle": draw.rounded_rectangle(box, item.get("radius", 16), fill=fill, outline=stroke, width=width)
        elif kind in {"circle", "ellipse"}: draw.ellipse(box, fill=fill, outline=stroke, width=width)
        elif kind == "line": draw.line(item.get("points", box), fill=fill, width=width, joint="curve")
        elif kind == "polygon": draw.polygon([tuple(p) for p in item["points"]], fill=fill, outline=stroke, width=width)
        elif kind == "arc": draw.arc(box, item.get("start", 0), item.get("end", 270), fill=fill, width=width)
        else: raise ValueError(f"Unknown procedural shape: {kind}")
    return canvas


def open_local_image(path, size=None):
    """Decode an image or rasterize an exact standalone SVG with local librsvg."""
    path = Path(path)
    if path.suffix.lower() != ".svg":
        with Image.open(path) as opened: return ImageOps.exif_transpose(opened).convert("RGBA")
    return _rasterize_svg(str(path.resolve()),tuple(size) if size else None,hashlib.sha256(path.read_bytes()).hexdigest()).copy()


def source_metadata_evidence(value):
    """Copy diagnostics, representing binary image metadata by a measured hash.

    EXIF and ICC payloads are bytes, including in ordinary Blender PNGs. They
    belong to the retained source image, not a JSON checkpoint. Summarize only
    the diagnostic copy: decoding, EXIF orientation, image.info and pixels
    keep their existing behavior. Other values are not silently stringified.
    """
    if isinstance(value, (bytes, bytearray, memoryview)):
        payload = bytes(value)
        return {"representation": "binary_metadata_sha256", "type": type(value).__name__,
                "byte_length": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
    if isinstance(value, dict):
        return {key: source_metadata_evidence(item) for key, item in value.items()}
    if isinstance(value, list):
        return [source_metadata_evidence(item) for item in value]
    if isinstance(value, tuple):
        return tuple(source_metadata_evidence(item) for item in value)
    return value


@lru_cache(maxsize=32)
def _rasterize_svg(filename, size, source_sha256):
    """Cache exact vector pixels, not their subsequently animated placement."""
    path=Path(filename)
    from look_profile import validate_svg
    from media_tools import resolve_tool, tool_command
    validate_svg(path)
    executable = resolve_tool("ffmpeg", required=True)
    args = ["-hide_banner", "-loglevel", "error", "-nostdin", "-protocol_whitelist", "file,pipe"]
    if size: args += ["-width", str(size[0]), "-height", str(size[1]), "-keep_ar", "1"]
    args += ["-c:v", "librsvg", "-i", str(path), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "pipe:1"]
    try:
        result = subprocess.run(tool_command(executable, args), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, shell=False)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Local SVG rasterization exceeded 30 seconds") from exc
    if result.returncode:
        raise ValueError("Local FFmpeg/librsvg cannot rasterize the supplied exact SVG: " + result.stderr.decode(errors="replace")[-1200:])
    with Image.open(BytesIO(result.stdout)) as opened: image = opened.convert("RGBA")
    if hashlib.sha256(path.read_bytes()).hexdigest()!=source_sha256:
        raise ValueError("SVG source changed during local rasterization")
    image.info["vector_source"] = {"path": str(path), "sha256": source_sha256, "renderer": "local FFmpeg/librsvg", "font_text_allowed": False}
    return image


def validate_scene(scene):
    if not isinstance(scene, dict) or scene.get("schema") != SCHEMA: raise ValueError(f"Scene schema must be {SCHEMA}")
    json.dumps(scene, allow_nan=False)
    for key in ("width", "height", "total_frames"):
        if type(scene.get(key)) is not int or scene[key] <= 0: raise ValueError(f"{key} must be a positive integer")
    if scene["width"]*scene["height"] > 64_000_000: raise ValueError("Master exceeds 64 million pixels")
    try: fps = Fraction(str(scene.get("fps", 30)))
    except (ValueError, ZeroDivisionError) as exc: raise ValueError("FPS must be a positive rational number") from exc
    if fps <= 0: raise ValueError("FPS must be positive")
    if type(scene.get("seed", 0)) is not int: raise ValueError("Scene seed must be an integer")
    rgba(scene.get("background", legacy_color("background")))
    def motion(item, defaults, label):
        if not isinstance(item, dict): raise ValueError(f"{label} must be an object")
        rows = item.get("keyframes", [])
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows): raise ValueError("Keyframes must be objects")
        times = [finite(r.get("frame"), "Keyframe frame") for r in rows]
        if times != sorted(set(times)): raise ValueError("Keyframes must have strictly increasing global frame times")
        for row in [item, *rows]:
            ease(row.get("easing", "ease_in_out_cubic"), .4)
            for key in defaults:
                if key in row:
                    value = finite(row[key], label+"."+key)
                    if key in {"scale", "scale_x", "scale_y", "zoom"} and value <= 0: raise ValueError("Scale and zoom must be positive")
                    if key == "opacity" and not 0 <= value <= 1: raise ValueError("Opacity must be in [0,1]")
                    if key == "focus_blur" and value < 0: raise ValueError("Focus blur cannot be negative")
    shots = scene.get("shots")
    if not isinstance(shots, list) or not shots: raise ValueError("A scene needs shots")
    cursor, ids = 0, set()
    for shot in shots:
        if not isinstance(shot, dict): raise ValueError("Shots must be objects")
        sid = shot.get("id")
        if not isinstance(sid, str) or not sid or sid in ids: raise ValueError("Shot IDs must be unique nonempty strings")
        ids.add(sid)
        if type(shot.get("start_frame")) is not int or shot["start_frame"] != cursor or type(shot.get("end_frame")) is not int or shot["end_frame"] <= cursor: raise ValueError("Shot intervals must be contiguous positive global half-open ranges")
        cursor = shot["end_frame"]
        layers = shot.get("layers")
        if not isinstance(layers, list) or any(not isinstance(l, dict) for l in layers): raise ValueError("Layers must be objects")
        if not ROLES <= {layer.get("role") for layer in layers} or any(layer.get("role") not in ROLES for layer in layers): raise ValueError(f"{sid} needs all three semantic depth layers and an atmosphere layer")
        layer_ids = [layer.get("id") for layer in layers]
        if any(not isinstance(i, str) or not i for i in layer_ids) or len(set(layer_ids)) != len(layer_ids): raise ValueError("Layer IDs must be unique nonempty strings inside each shot")
        camera = shot.get("camera", {}); motion(camera, CAMERA_DEFAULTS, "camera")
        focal = finite(camera.get("focal_length", 1200), "focal_length")
        depths = [camera.get("z", 0), *[r["z"] for r in camera.get("keyframes", []) if "z" in r]]
        if focal <= 0: raise ValueError("Focal length must be positive")
        for layer in layers:
            motion(layer, LAYER_DEFAULTS, "layer"); z = finite(layer.get("z", 0), "z")
            if "perspective" in layer and finite(layer["perspective"],"perspective") <= 0:
                raise ValueError("Plane perspective must be positive")
            prepare_layer(layer,fps=fps,width=scene["width"],height=scene["height"],
                          shot_start=shot["start_frame"],shot_end=shot["end_frame"],seed=scene.get("seed",0))
            if any(focal+z-d <= 0 for d in depths): raise ValueError("Layer crosses camera projection plane")
            if layer.get("kind", "shape") not in {"shape", "image", "texture", "text", "component"}: raise ValueError("Unknown layer kind")
            if layer.get("blend_mode", "normal") not in {"normal", "multiply", "screen", "add"}: raise ValueError("Unsupported blend mode")
            if "size" in layer and (not isinstance(layer["size"], (list, tuple)) or len(layer["size"]) != 2 or any(type(v) is not int or v <= 0 for v in layer["size"]) or math.prod(layer["size"]) > 64_000_000): raise ValueError("Layer size must be two positive integers below 64 million pixels")
            if type(layer.get("seed", 0)) is not int: raise ValueError("Layer seed must be an integer")
            validate_image_spec(layer)
    if cursor != scene["total_frames"]: raise ValueError("Shots must cover exactly total_frames")
    transitions = scene.get("transitions", [])
    if not isinstance(transitions, list) or len(transitions) != len(shots)-1: raise ValueError("Require N-1 adjacent transition records")
    last_end = -1
    for index, item in enumerate(transitions):
        if not isinstance(item, dict) or item.get("type") not in TRANSITIONS: raise ValueError("Unknown transition meaning")
        before, after = shots[index:index+2]
        if (item.get("from"), item.get("to")) != (before["id"], after["id"]): raise ValueError("Transitions must join adjacent shots in order")
        start, cut, end = (item.get(k) for k in ("start_frame", "cut_frame", "end_frame"))
        if any(type(v) is not int for v in (start, cut, end)): raise ValueError("Transition frames must be integers")
        instantaneous = item["type"] == "foreground_match_cut" and start == cut == end
        if cut != before["end_frame"] or not (instantaneous or before["start_frame"] <= start < cut < end <= after["end_frame"]): raise ValueError("Transition window must fit adjacent shots and straddle the cut; match cuts may be instantaneous")
        if start < last_end: raise ValueError("Transition windows cannot overlap")
        last_end = end
        rgba(item.get("field", scene.get("background", legacy_color("background"))))
        if item["type"] == "wipe" and item.get("direction", "right") not in {"left", "right", "up", "down"}: raise ValueError("Invalid wipe direction")
        if item["type"] == "passing":
            if item.get("direction", "right") not in {"left", "right"}: raise ValueError("Passing supports horizontal directions")
            if item.get("passing_layer") not in {l["id"] for l in after["layers"]}: raise ValueError("Passing must name an incoming-owned layer")
        if item["type"] == "iris":
            anchor = item.get("anchor", [.5, .5])
            if not isinstance(anchor, (list, tuple)) or len(anchor) != 2 or any(not 0 <= finite(v, "Iris anchor") <= 1 for v in anchor): raise ValueError("Iris anchor must be normalized x/y")
        protected = item.get("protected_layers", [])
        if not isinstance(protected, list) or any(not isinstance(value, str) or not value for value in protected) or len(set(protected)) != len(protected):
            raise ValueError("protected_layers must contain unique layer IDs")
        if any(value not in {layer["id"] for shot in (before, after) for layer in shot["layers"]} for value in protected):
            raise ValueError("A protected layer must belong to an adjacent shot")
        transfers = item.get("anchor_transfers", [])
        if not isinstance(transfers, list): raise ValueError("anchor_transfers must be an array")
        if type(item.get("protected_surface_handoff", False)) is not bool:
            raise ValueError("protected_surface_handoff must be boolean")
        if item.get("protected_surface_handoff") and not protected:
            raise ValueError("A protected surface handoff needs protected reading layers")
        if protected and not transfers:
            raise ValueError("Protected transition overlays require registered anchor transfers")
        if transfers and (instantaneous or item["type"] not in {"dissolve", "foreground_match_cut", "wipe"}):
            raise ValueError("Registered transfers need a nonempty dissolve, foreground transfer or wipe window")
        if transfers and item.get("direction", "right") not in {"left", "right", "up", "down"}:
            raise ValueError("Invalid registered transfer direction")
        used = [set(), set()]
        for transfer in transfers:
            if not isinstance(transfer, dict) or transfer.get("mode") not in {"same_object", "silhouette_morph"}:
                raise ValueError("A transferred anchor needs same_object or silhouette_morph mode")
            if not isinstance(transfer.get("meaning"), str) or not transfer["meaning"].strip():
                raise ValueError("A transferred anchor needs its authored semantic relationship")
            if transfer["mode"] == "same_object" and (not isinstance(transfer.get("outgoing_object"), str)
                    or not transfer["outgoing_object"].strip() or transfer.get("incoming_object") != transfer["outgoing_object"]):
                raise ValueError("same_object transfers must declare one unchanged object identity")
            for side, key, shot in ((0, "outgoing_layer", before), (1, "incoming_layer", after)):
                name = transfer.get(key)
                layer = next((layer for layer in shot["layers"] if layer["id"] == name), None)
                if layer is None or layer.get("kind") != "image" or name in protected or name in used[side]:
                    raise ValueError("Transfer anchors must be unique noncopy image layers owned by the adjacent shots")
                if "size" not in layer:
                    raise ValueError("A transferred image needs its explicit source-plane size")
                if layer.get("blend_mode", "normal") != "normal":
                    raise ValueError("Registered object transfers currently require normal alpha compositing")
                used[side].add(name)
    return fps


def _base_source_clock(layer, frame, fps):
    """Classify raster animation separately from continuously sampled geometry.

    Exact word/highlight intervals and animated data remain live. Static copy,
    static cards and held data endpoints can reuse a raster while their plane
    and camera still move independently at every temporal sample.
    """
    kind = layer.get("kind", "shape")
    if collage_scenes.raster_animated(layer):
        return True, "collage_raster"
    if kind == "component" and layer.get("component", layer.get("type")) in COLLAGE_COMPONENTS:
        # These planes may continue to reveal after the last word. Avoid
        # manufacturing a held state from a generic two-second data range.
        return True, "collage_graphic"
    if kind == "image" and "image_sequence" in layer: return True, "image_sequence"
    if kind == "texture": return bool(layer.get("animated", False)), "texture"
    if kind not in {"text", "component"}: return False, "static"
    phases = []; dynamic = False
    words = layer.get("words")
    if words:
        if isinstance(words, list) and isinstance(words[0], dict) and isinstance(words[-1], dict) and type(words[0].get("start_frame")) is int and type(words[-1].get("end_frame")) is int:
            cue_frame = word_cue_clock(layer, frame)
            if cue_frame < words[0]["start_frame"]: phases.append("words_before")
            elif cue_frame >= words[-1]["end_frame"]: phases.append("words_after")
            else: dynamic = True
        else: dynamic = True
    if kind == "component" and layer.get("component", layer.get("type")) in ANIMATED_COMPONENTS:
        data_frame = word_cue_clock(layer, frame) if layer.get("component", layer.get("type")) == "counter" else frame
        start = layer.get("start_frame", 0); end = layer.get("end_frame", start + max(1, round(float(fps)*2))) if type(start) is int else None
        if type(start) is not int or type(end) is not int or end <= start: dynamic = True
        elif data_frame < start: phases.append("data_before")
        elif data_frame >= end-1: phases.append("data_after")
        else: dynamic = True
    return dynamic, "/".join(phases) or "static"


def source_clock(layer, frame, fps):
    dynamic,phase=_base_source_clock(layer,frame,fps)
    physical=raster_phase(layer,frame)
    if physical is None:return dynamic,phase
    return dynamic or physical[0],phase+"/"+physical[1]


class Renderer:
    def __init__(self, scene, asset_root, *, scale=1, subframes=None):
        self.root = Path(asset_root).resolve()
        self._input_scene = deepcopy(scene)
        if "word_alignment" in scene:
            from word_clock import bind_scene as bind_clock
            scene = bind_clock(scene)
        scene, self.profile = bind_scene(collage_scenes.compile_scene(scene, self.root), self.root)
        scene = prepare_motion_scene(scene, self.profile)
        scene = prepare_collage_scene(scene, self.profile)
        self.scene, self.fps = scene, validate_scene(scene)
        collage_scenes.check_geometry(scene)
        self.image_sequences = SequenceRegistry(scene, self.root, self.fps, self.profile)
        collage_scenes.check_sequences(scene, self.image_sequences)
        self.cadence = Cadence.from_scene(scene, self.profile)
        for shot in scene["shots"]:
            for layer in shot["layers"]:verify_sheet_sources(layer,self.root)
        self.motion_events = list(scene.get("_physical_events",[]))
        self.motion_events.extend(collage_scenes.events_for_scene(scene, self.profile))
        for shot in scene["shots"]:
            for layer in shot["layers"]:
                if layer.get("kind") == "component" and layer.get("component", layer.get("type")) in COLLAGE_COMPONENTS:
                    from .collage_graphics import component_events
                    self.motion_events.extend({**row, "shot_id": shot["id"], "id": shot["id"]+":"+row["id"]}
                                              for row in component_events(layer, float(self.fps)))
        self.scale = finite(scale, "Delivery scale")
        if not 0 < self.scale <= 1: raise ValueError("Delivery scale must be in (0,1]")
        self.width, self.height = scene["width"], scene["height"]
        self.size = max(2, round(self.width*self.scale)), max(2, round(self.height*self.scale))
        self.subframes = subframes if subframes is not None else scene.get("motion_blur", {}).get("subframes", 3)
        if type(self.subframes) is not int or not 1 <= self.subframes <= 16: raise ValueError("Use 1–16 temporal samples; final delivery uses 3–5")
        if self.profile is not None and not 3 <= self.subframes <= 5: raise ValueError("Documentary Grade profiles require 3–5 temporal samples")
        self.shutter = finite(scene.get("motion_blur", {}).get("shutter", .5), "Shutter")
        if not 0 <= self.shutter <= 1: raise ValueError("Shutter must be 0–1 frame")
        self.brand_grade_report = None
        if "brand_colors" in scene:
            colors = scene["brand_colors"]
            colors = list(colors.values()) if isinstance(colors, dict) else colors
            if not isinstance(colors, list) or not colors or any(not isinstance(c, str) for c in colors): raise ValueError("brand_colors must be a nonempty color list or role map")
            self.brand_grade_report = brand_drift(colors, scene.get("finishing", {}).get("grade", {}))
            if not self.brand_grade_report["passed"]: raise ValueError("Numeric grade shifts brand colors beyond DeltaE76 6")
        self.cache, self.source_metadata = OrderedDict(), {}
        self.transfer_cache = OrderedDict()
        self._frame_source_keys, self.frame_evidence = None, None
        self._exposure_bin = 0.
        self._effective_shutter = self.shutter
        self._exposure_guard = None
        self._exposure_guard_cache = OrderedDict()
        self._registered_exposure_used = False
        self._protected_surface_used = False
        self._collage_evidence = {}
        self._collage_asset_cache = OrderedDict()
        self._delivered_snapshots = OrderedDict()
        self._finished_frame_cache = OrderedDict()
        self._render_sample_times = []
        self._collage_input_fingerprint = (fingerprint(self._input_scene, self.root, self.scale, self.subframes)[0]
                                          if any("_collage" in row for row in scene.get("transitions", [])) else None)
        self.xx = np.arange(self.size[0], dtype=np.float32)[None, :]
        self.yy = np.arange(self.size[1], dtype=np.float32)[:, None]

    def source(self, layer, frame):
        """Return a packed associated-alpha plane, retaining source diagnostics."""
        kind = layer.get("kind", "shape")
        dynamic, source_phase = source_clock(layer, frame, self.fps)
        selected = (self.image_sequences.selection(layer, frame)
                    if kind == "image" and "image_sequence" in layer else None)
        if selected is not None:
            physical = raster_phase(layer, frame)
            dynamic = bool(physical and physical[0]) or collage_scenes.raster_animated(layer)
            source_phase = "image_sequence:"+selected.cache_key+("/"+physical[1] if physical else "")
        definition_key = json.dumps(layer, sort_keys=True)
        key = definition_key + "|" + source_phase
        metadata_key = hashlib.sha256(definition_key.encode("utf-8")).hexdigest()
        if self._frame_source_keys is not None: self._frame_source_keys.add(metadata_key)
        if not dynamic and key in self.cache:
            self.cache.move_to_end(key)
            raster, record = self.cache[key]
            if selected is not None:
                # Reuse the lower-FPS source pixels, but record the actual
                # current master stamp rather than the first cache user.
                record = deepcopy(record)
                record["metadata"]["image_sequence"] = selected.record
            self.source_metadata[metadata_key] = record
            return raster
        if kind == "shape": image = shape_plane(layer)
        elif kind == "texture":
            if "_component_surface" in layer:
                spec = layer["_component_surface"]
                seed = layer.get("seed", self.scene.get("seed", 0))
                image = (material_plane(tuple(layer["size"]), spec, seed) if spec.get("_profile_bound") else
                         texture("paper", tuple(layer["size"]), seed=seed,
                                 options={"color": spec.get("paper_color", legacy_color("component_paper")),
                                          "strength": spec.get("texture_strength", .035)}))
                if spec.get("_profile_bound"): apply_card_edge(image, spec, seed)
            elif "_profile_material" in layer:
                image = material_plane(tuple(layer.get("size", [self.width, self.height])),layer["_profile_material"],layer.get("seed",self.scene.get("seed",0)))
            else:
                image = texture(layer.get("texture", "paper"), tuple(layer.get("size", [self.width, self.height])), seed=layer.get("seed", self.scene.get("seed", 0)), frame=frame if dynamic else 0, options=layer.get("options"))
        elif kind == "image":
            if selected is not None:
                source_size = layer.get("size")
                image = selected.image()
                image.info["image_sequence"] = selected.record
            else:
                source_path, source_size = source_image_spec(layer,frame)
                image = open_local_image(self.root/source_path, source_size)
            if layer.get("_profile_look") and layer.get("asset_role") != "brand_logo":
                from .collage_looks import pregrade_asset
                image, receipt = pregrade_asset(image, layer["_profile_look"],
                    preserve_neutral_key=bool(layer.get("cutout_ready", False)),
                    existing=layer.get("pregrade_policy", "error"), reason=layer.get("pregrade_reason"))
                image.info["asset_pregrade"] = receipt
            image_metadata = dict(image.info)
            if source_size is not None:
                size, fit = tuple(source_size), layer.get("fit", "contain")
                if fit == "cover": image = ImageOps.fit(image, size, method=Image.Resampling.LANCZOS)
                elif fit == "stretch": image = image.resize(size, Image.Resampling.LANCZOS)
                elif fit == "contain":
                    part = ImageOps.contain(image, size, Image.Resampling.LANCZOS); image = Image.new("RGBA", size)
                    image.alpha_composite(part, ((size[0]-part.width)//2, (size[1]-part.height)//2))
                else: raise ValueError("Image fit must be contain, cover or stretch")
            image.info.update(image_metadata)
        elif kind == "text": image = render_type(layer, frame=frame, fps=float(self.fps), asset_root=self.root)
        else:
            # A counter/odometer's information raster uses one retained tick,
            # while its plane and camera still use every temporal sample.
            # Keep the optional clock separate from the layer definition so
            # source identity does not acquire transient sampling fields.
            data_frame = (getattr(self, "_render_frame_index", None) if self.cadence.enabled else None)
            image = render_component(layer, frame=frame, fps=float(self.fps),
                                     seed=layer.get("seed", self.scene.get("seed", 0)),
                                     asset_root=self.root, data_frame=data_frame)
        if layer.get("_profile_look") and kind in {"image", "shape", "texture"}:
            from .collage_looks import apply_preset_material
            image = apply_preset_material(image, layer["_profile_look"], layer=layer, frame=frame,
                                          seed=layer.get("seed", self.scene.get("seed", 0)))
        if "_recipe" in layer:
            image = collage_scenes.apply_raster(image, layer, frame, self.profile)
        metadata = dict(image.info)
        surface = layer.get("surface_texture")
        if surface:
            if not isinstance(surface, dict) or surface.get("kind", "paper") not in {"paper", "card", "halftone"}: raise ValueError("surface_texture needs a paper, card or halftone object")
            tex = (material_plane(image.size, surface["profile_material"], surface.get("seed",layer.get("seed",0))) if "profile_material" in surface else texture(surface.get("kind", "paper"), image.size, seed=surface.get("seed", layer.get("seed", 0)), options={**surface.get("options", {}), "color": legacy_color("neutral_modulation")}))
            modulation = np.clip(np.asarray(tex.convert("L"), dtype=np.float32)/128, .92, 1.08)
            a = np.asarray(image.convert("RGBA")).copy(); a[..., :3] = np.uint8(np.rint(np.clip(a[..., :3]*modulation[..., None], 0, 255)))
            image = Image.fromarray(a, "RGBA"); metadata["surface_texture"] = surface
        mask = layer.get("mask")
        if mask:
            if isinstance(mask, dict) and mask.get("kind") == "torn_paper": alpha = torn_paper_mask(image.size, layer.get("seed", self.scene.get("seed", 0)), mask.get("options"))
            else:
                path = mask if isinstance(mask, str) else mask.get("path")
                if not path: raise ValueError("Mask needs a local path or torn_paper kind")
                with Image.open(self.root/path) as opened: alpha = opened.convert("L").resize(image.size, Image.Resampling.LANCZOS)
            image.putalpha(Image.fromarray(np.uint8(np.rint(np.asarray(image.getchannel("A"), dtype=np.float32)*np.asarray(alpha)/255)), "L"))
        if "_profile_edge" in layer:
            apply_card_edge(image,layer["_profile_edge"],layer.get("seed",self.scene.get("seed",0)))
        effects = dict(layer.get("effects", {}))
        if layer.get("shadow"): effects["shadow"] = layer["shadow"]
        if effects: image = apply_layer_effects(image, effects)
        image.info.update(metadata)
        image = apply_raster_motion(image,layer,frame)
        metadata.update(image.info)
        # Layer IDs are scoped to a shot. A content key prevents a repeated ID
        # such as "headline" from overwriting another shot's source evidence.
        metadata["raster_phase"] = "animated" if dynamic else source_phase
        if kind == "component" and layer.get("component",layer.get("type")) not in ANIMATED_COMPONENTS:
            # A static quote's unused generic progress value depends on which
            # frame first populated a cache. It is not animation evidence.
            metadata.pop("progress",None)
        self.source_metadata[metadata_key] = {"layer_id": layer["id"], "kind": kind,
                                              "metadata": source_metadata_evidence(metadata)}
        result = associated_image(premultiply(image))
        if not dynamic:
            self.cache[key] = (result, self.source_metadata[metadata_key])
            while len(self.cache) > 24: self.cache.popitem(last=False)
        return result

    def shot(self, shot, frame, *, only_layer=None, exclude_layer=None,
             only_layers=None, exclude_layers=(), transparent=False):
        canvas = np.zeros((self.size[1], self.size[0], 4), dtype=np.float32)
        if only_layer is None and only_layers is None and not transparent:
            color = np.array(rgba(self.scene.get("background", legacy_color("background"))), np.float32)/255
            color[:3] *= color[3]; canvas[:] = color
        for layer in sorted(shot["layers"], key=lambda item: -float(item.get("z", 0))):
            if ((only_layer is not None and layer["id"] != only_layer)
                    or (only_layers is not None and layer["id"] not in only_layers)
                    or layer["id"] == exclude_layer or layer["id"] in exclude_layers): continue
            transform = project(layer, shot.get("camera", {}), frame, self.width, self.height)
            if transform["opacity"] <= 0: continue
            source = self.source(layer, frame)
            if transform["focus_blur"] > 0:
                # Associated-alpha blur applies equally to coverage and color.
                packed = Image.frombytes("RGBA", source.size, source.tobytes()).filter(ImageFilter.GaussianBlur(transform["focus_blur"]))
                source = Image.frombytes("RGBa", source.size, packed.tobytes())
            warped = warp_plane(source, transform, self.size, self.scale)
            if warped:
                plane, x, y = warped; h, w = plane.shape[:2]
                canvas[y:y+h, x:x+w] = composite(canvas[y:y+h, x:x+w], plane, layer.get("blend_mode", "normal"))
        return canvas

    def transfer(self, item, transfer, before, after, frame, *, pixels=True):
        """Evaluate one continuously registered object, never two placed ghosts."""
        left = next(layer for layer in before["layers"] if layer["id"] == transfer["outgoing_layer"])
        right = next(layer for layer in after["layers"] if layer["id"] == transfer["incoming_layer"])
        t = (frame-item["start_frame"])/(item["end_frame"]-item["start_frame"])
        motion = item.get("_profile_motion")
        u = motion_progress(t, motion) if motion else ease(item.get("easing", "ease_in_out_cubic"), t)
        spatial = motion_progress(t, motion, spatial=True) if motion else u
        a, b = project(left, before.get("camera", {}), frame, self.width, self.height), project(right, after.get("camera", {}), frame, self.width, self.height)
        # Image dimensions are authored for a transfer; source() preserves that
        # extent while applying exact fit/material/shadow processing.
        sizes = [tuple(layer["size"]) for layer in (left, right)]
        # A tilted plane must keep its articulated physical pivot. Recentring
        # perspective changes its local depth and is not an equivalent pose.
        if not any(pose.get(key, 0) for pose in (a, b) for key in ("rotation_x", "rotation_y")):
            a,b=centered_affine_pose(a,sizes[0]),centered_affine_pose(b,sizes[1])
        common = max(size[0] for size in sizes), max(size[1] for size in sizes)
        transform = transfer_geometry(a, b, *sizes, common, u, spatial)
        depth = (1-u)*float(left.get("z", 0)) + u*float(right.get("z", 0))
        if not pixels: return transform, common, depth
        sources = [self.source(layer, frame) for layer in (left, right)]
        if t == 0 or t == 1:
            # The exact handle uses its original raster/transform. Avoid an
            # unnecessary enlarge-and-reduce round trip at ownership changes.
            source, transform = (sources[0], a) if t == 0 else (sources[1], b)
        else:
            source = self.registration(item, transfer, left, right, sources).render(u)
        if transform["focus_blur"] > 0:
            packed = Image.frombytes("RGBA", source.size, source.tobytes()).filter(ImageFilter.GaussianBlur(transform["focus_blur"]))
            source = Image.frombytes("RGBa", source.size, packed.tobytes())
        return source, transform, depth

    def registration(self, item, transfer, left, right, sources):
        direction = item.get("direction", "right")
        key = json.dumps([left, right, transfer["mode"], direction], sort_keys=True)
        if any("image_sequence" in layer or collage_scenes.raster_animated(layer) for layer in (left, right)):
            # Each exact roto tick can change coverage. Never reuse a
            # previous source raster's registered morph for new pixels.
            key += "|"+"|".join(hashlib.sha256(source.tobytes()).hexdigest() for source in sources)
        if key not in self.transfer_cache:
            self.transfer_cache[key] = RegisteredMorph(*sources, mode=transfer["mode"], direction=direction)
            while len(self.transfer_cache) > 4: self.transfer_cache.popitem(last=False)
        self.transfer_cache.move_to_end(key)
        return self.transfer_cache[key]

    @staticmethod
    def reading_surface(shot, name, protected):
        """Get only a reading plane's real backing, without any of its copy."""
        if name.endswith("-backing") or "disclosure" in name.lower(): return None
        layer = next((row for row in shot["layers"] if row["id"] == name), None)
        if layer is None: return None
        backing = next((row for row in shot["layers"]
                        if row["id"] == name+"-backing" and row["id"] in protected), None)
        if backing is not None:
            # A declared backing is already a separate authored source. Never
            # obtain a blank surface by erasing pixels from a rendered card.
            return backing
        if layer.get("kind") != "component" or not layer.get("paper", True): return None
        # Render the component's same base material and edge, then retain its
        # real mask/effects through source(). No glyph, chart, logo or word cue
        # is invoked for this internal, static surface source.
        return {**layer, "id": name+"::blank-surface", "kind": "texture", "animated": False,
                "_component_surface": layer}

    @staticmethod
    def painted_surface_box(source):
        """Painted support, including the bicubic reconstruction margin."""
        box = source.split()[-1].getbbox()
        if box is None: raise ValueError("A protected surface needs painted alpha coverage")
        # Keep the two source pixels required by bicubic reconstruction.
        # Cropping at the first opaque pixel would change its edge filter
        # from transparent neighbours to Pillow's source-boundary clamp.
        x0, y0, x1, y1 = max(0, box[0]-2), max(0, box[1]-2), min(source.width, box[2]+2), min(source.height, box[3]+2)
        return x0, y0, x1, y1

    @staticmethod
    def painted_surface_pose(transform, size, box):
        x0, y0, x1, y1 = box
        centre = projected_points([[(x0+x1)/2, (y0+y1)/2]], transform, size)[0]
        out = {**transform, "x": float(centre[0]), "y": float(centre[1])}
        out.pop("pivot",None)
        if transform.get("rotation_x", 0) or transform.get("rotation_y", 0) or "_plane_matrix" in transform:
            # Cropping changes source coordinates, not the physical plane.
            # Compose that exact translation with its real homography.
            matrix = plane_matrix(transform, size)@np.array([[1., 0., x0], [0., 1., y0], [0., 0., 1.]])
            matrix /= matrix[2, 2]
            out["_plane_matrix"] = matrix.tolist()
        return out

    @staticmethod
    def painted_surface(source, transform):
        """Crop transparent source padding without moving any painted pixel."""
        box = Renderer.painted_surface_box(source)
        pose = Renderer.painted_surface_pose(transform, source.size, box)
        return source.crop(box), pose

    def reading_surface_pairs(self, item, before, after):
        """The actual changing reading groups used by render and exposure."""
        protected = item.get("protected_layers", [])
        for name in protected:
            left = next((row for row in before["layers"] if row["id"] == name), None)
            right = next((row for row in after["layers"] if row["id"] == name), None)
            if left is None or right is None or left == right: continue
            surfaces = (self.reading_surface(before, name, protected),
                        self.reading_surface(after, name, protected))
            if all(surface is not None for surface in surfaces):
                yield name, left, right, surfaces

    def reading_surface_inputs(self, surfaces, frame):
        """Decode material once; temporal geometry probes do not rasterize it."""
        sources = [self.source(surface, frame) for surface in surfaces]
        footprints = [(source.size, self.painted_surface_box(source)) for source in sources]
        sizes = [(box[2]-box[0], box[3]-box[1]) for _, box in footprints]
        common = max(size[0] for size in sizes), max(size[1] for size in sizes)
        return sources, footprints, common

    def reading_surface_pose(self, item, before, after, surfaces, footprints, common, frame):
        """Exactly the painted-footprint union rendered at this fractional time."""
        handoff = item["cut_frame"]-.5
        incoming_half = frame < handoff
        first, last = ((item["start_frame"], handoff) if incoming_half
                       else (handoff, item["end_frame"]))
        t = max(0., min(1., (frame-first)/(last-first)))
        motion = item.get("_profile_motion")
        u = motion_progress(t, motion) if motion else ease(item.get("easing", "ease_in_out_cubic"), t)
        spatial = motion_progress(t, motion, spatial=True) if motion else u
        poses = [project(surface, shot.get("camera", {}), frame, self.width, self.height)
                 for surface, shot in zip(surfaces, (before, after))]
        painted = [self.painted_surface_pose(pose, size, box)
                   for pose, (size, box) in zip(poses, footprints)]
        sizes = [(box[2]-box[0], box[3]-box[1]) for _, box in footprints]
        transform = reading_surface_geometry(*painted, *sizes, common, u, spatial, incoming_half,
                                             project_matrix=plane_matrix)
        return u, incoming_half, poses, transform

    @staticmethod
    def reading_content(layer):
        if layer.get("kind") != "component": return layer
        # Surface effects belong to the paper, not to each isolated glyph.
        content = {**layer, "paper": False,
                   "effects": {key: value for key, value in layer.get("effects", {}).items()
                               if key in {"blur", "torn_paper"}}}
        content.pop("shadow", None)
        return content

    def reading_protection(self, content, source):
        """Whole text-row blocks plus padded actual graphic coverage.

        The mask preserves semantic regions; it never creates a separate
        disappearing matte for each letter. Empty card area remains free to
        turn over its material before the editorial copy changes.
        """
        alpha = source.split()[-1]
        occupied = alpha.point(lambda value: 255 if value else 0)
        graphic_pad = min(16, max(2, math.ceil(content.get("line_width", 2))))
        mask = occupied.filter(ImageFilter.MaxFilter(2*graphic_pad+1))
        key = hashlib.sha256(json.dumps(content, sort_keys=True).encode("utf-8")).hexdigest()
        metadata = self.source_metadata.get(key, {}).get("metadata", {})
        regions = metadata.get("text_regions", [{"box": [0, 0, *source.size], "words": metadata.get("words", [])}])
        top, right, bottom, left = [max(2, math.ceil(value)) for value in
                                   _padding(content.get("padding", 24 if content.get("kind") == "component" else 8))]
        draw = ImageDraw.Draw(mask)
        for region in regions:
            ox, oy = region["box"][:2]
            rows = {}
            for word in region.get("words", []):
                if not word.get("visible", True): continue
                x0, y0, x1, y1 = word["box"]
                rows.setdefault((round(y0), round(y1)), []).append((ox+x0, oy+y0, ox+x1, oy+y1))
            for boxes in rows.values():
                draw.rectangle((math.floor(min(b[0] for b in boxes))-left,
                                math.floor(min(b[1] for b in boxes))-top,
                                math.ceil(max(b[2] for b in boxes))+right,
                                math.ceil(max(b[3] for b in boxes))+bottom), fill=255)
        return Image.merge("RGBa", (mask, mask, mask, mask))

    @staticmethod
    def protect_material(warped, original, mask):
        """Replace material under semantic regions without doubling alpha."""
        if original is None or mask is None: return warped
        plane, x, y = original; coverage, mx, my = mask
        x0, y0 = max(x, mx), max(y, my)
        x1, y1 = min(x+plane.shape[1], mx+coverage.shape[1]), min(y+plane.shape[0], my+coverage.shape[0])
        if x1 <= x0 or y1 <= y0: return warped
        owned = plane[y0-y:y1-y, x0-x:x1-x]
        selector = coverage[y0-my:y1-my, x0-mx:x1-mx, 3:4]*(owned[..., 3:4] > 0)
        if warped is None: return owned*selector, x0, y0
        material, sx, sy = warped
        lowx, lowy = min(x0, sx), min(y0, sy)
        highx, highy = max(x1, sx+material.shape[1]), max(y1, sy+material.shape[0])
        combined = np.zeros((highy-lowy, highx-lowx, 4), np.float32)
        combined[sy-lowy:sy-lowy+material.shape[0], sx-lowx:sx-lowx+material.shape[1]] = material
        region = combined[y0-lowy:y1-lowy, x0-lowx:x1-lowx]
        region[:] = region*(1-selector)+owned*selector
        return combined, lowx, lowy

    def protected_surface_handoff(self, item, before, after, frame, world, shot):
        """Turn blank material over while preserving complete reading blocks."""
        if frame <= item["start_frame"]: return world, shot
        protected = item.get("protected_layers", [])
        replacements, omitted = {}, set()
        for name, left, right, surfaces in self.reading_surface_pairs(item, before, after):
            sources, footprints, common = self.reading_surface_inputs(surfaces, frame)
            u, incoming_half, (a, b), transform = self.reading_surface_pose(
                item, before, after, surfaces, footprints, common, frame)
            owned = left if incoming_half else right
            if owned.get("kind") == "component" and owned.get("paper", True):
                opacity = project(owned, shot.get("camera", {}), frame, self.width, self.height)["opacity"]
                if 0 < opacity < 1:
                    raise ValueError("protected_surface_handoff requires the currently owned component opacity to be zero or one at each sampled time")
            painted = [source.crop(box) for source, (_, box) in zip(sources, footprints)]
            materials = [source if source.size == common else source.resize(common, Image.Resampling.BICUBIC)
                         for source in painted]
            # The blank field reaches its incoming material before the copy
            # handoff. Only compact, owned semantic regions need to change at
            # the cut; an entire blank light card never flashes to dark there.
            source = Image.blend(*materials, u) if incoming_half else materials[1]
            if transform["focus_blur"] > 0:
                packed = Image.frombytes("RGBA", source.size, source.tobytes()).filter(ImageFilter.GaussianBlur(transform["focus_blur"]))
                source = Image.frombytes("RGBa", source.size, packed.tobytes())
            warped = warp_plane(source, transform, self.size, self.scale)
            content = self.reading_content(owned)
            glyphs = self.source(content, frame)
            protection = self.reading_protection(content, glyphs)
            glyph_pose = project(content, shot.get("camera", {}), frame, self.width, self.height)
            mask = warp_plane(protection, {**glyph_pose, "opacity": 1}, self.size, self.scale)
            original_source, original_pose = (sources[0], a) if incoming_half else (sources[1], b)
            if original_pose["focus_blur"] > 0:
                packed = Image.frombytes("RGBA", original_source.size, original_source.tobytes()).filter(ImageFilter.GaussianBlur(original_pose["focus_blur"]))
                original_source = Image.frombytes("RGBa", original_source.size, packed.tobytes())
            original = warp_plane(original_source, original_pose, self.size, self.scale)
            warped = self.protect_material(warped, original, mask)
            if warped:
                plane, x, y = warped; h, w = plane.shape[:2]
                world[y:y+h, x:x+w] = composite(world[y:y+h, x:x+w], plane)
            replacements[name] = content
            if name+"-backing" in protected: omitted.add(name+"-backing")
            self._protected_surface_used = True
        return world, {**shot, "layers": [replacements.get(layer["id"], layer)
                                         for layer in shot["layers"] if layer["id"] not in omitted]}

    def protected_transition(self, item, before, after, frame, world):
        """Complete reading planes use one editorial state for every exposure."""
        protected = item.get("protected_layers", [])
        if not protected: return world
        # Only editorial ownership is sampled at the output-frame centre.
        # Physical camera/plane geometry still uses the fractional exposure.
        shot = before if math.floor(frame+.5) < item["cut_frame"] else after
        if item.get("protected_surface_handoff"):
            world, shot = self.protected_surface_handoff(item, before, after, frame, world, shot)
        copy = self.shot(shot, frame, only_layers=protected, transparent=True)
        return composite(world, copy)

    @staticmethod
    def depth_exchange_pairs(transfers, before, after):
        """Strict authored order changes shared by composition and exposure."""
        depths = [{row["id"]: float(row.get("z", 0)) for row in shot["layers"]}
                  for shot in (before, after)]
        exchanges = []
        for i, first in enumerate(transfers):
            for j, second in enumerate(transfers[i+1:], i+1):
                old = depths[0][first["outgoing_layer"]]-depths[0][second["outgoing_layer"]]
                new = depths[1][first["incoming_layer"]]-depths[1][second["incoming_layer"]]
                if old*new < 0: exchanges.append((i, j))
        return exchanges

    def registered_context_pose(self, item, shot, layer, frame, size, transform=None):
        """Seam only the real context around a registered shared object.

        A screen-space homography composes with each original projective
        layer. This preserves its actual depth order, articulated pivot and
        perspective instead of seaming a flattened world over the anchor.
        """
        pose = transform if transform is not None else project(layer, shot.get("camera", {}), frame, self.width, self.height)
        if item.get("_collage", {}).get("name") != "match_object_transfer": return pose, 0.
        side = "outgoing" if shot["id"] == item["from"] else "incoming"
        key = "outgoing_layer" if side == "outgoing" else "incoming_layer"
        if layer["id"] in item.get("protected_layers", []) or layer["id"] in {row[key] for row in item["anchor_transfers"]}:
            return pose, 0.
        state = seam_state(item, frame, side)
        if not any(state.values()): return pose, 0.
        zoom = _cover_scale(self.width, self.height, 0, state["x"], state["y"])
        screen = np.array([[zoom, 0, self.width/2*(1-zoom)+state["x"]],
                           [0, zoom, self.height/2*(1-zoom)+state["y"]], [0, 0, 1.]])
        matrix = screen@plane_matrix(pose, size)
        matrix /= matrix[2, 2]
        current = {**pose, "x": self.width/2+(pose["x"]-self.width/2)*zoom+state["x"],
                   "y": self.height/2+(pose["y"]-self.height/2)*zoom+state["y"],
                   "_plane_matrix": matrix.tolist()}
        # The blur is applied to associated source pixels before the warp;
        # compensate for local screen magnification, retaining the same
        # native-pixel radius in an affine plane. Perspective variation is
        # recorded as local-plane intentional blur, not directional exposure.
        magnification = max(1e-9, pose["scale"]*math.sqrt(pose["scale_x"]*pose["scale_y"])*zoom)
        return current, state["blur_px"]/magnification

    def registered_transition(self, item, before, after, frame, u):
        protected = item.get("protected_layers", [])
        transfers = item["anchor_transfers"]
        # Calculate each current geometry/raster once. Reuse that exact plane
        # in both authored depth orders. Sorting interpolated z values would
        # instantly flip opaque overlapping bodies when their depths cross.
        planes = [self.transfer(item, transfer, before, after, frame) for transfer in transfers]
        warps = [warp_plane(source, transform, self.size, self.scale)
                 for source, transform, depth in planes]
        if self._exposure_bin:
            self._registered_exposure_used = True
            for index, transfer in enumerate(transfers):
                early = self.transfer(item, transfer, before, after, frame-.001, pixels=False)[0]
                late = self.transfer(item, transfer, before, after, frame+.001, pixels=False)[0]
                dx = (late["x"]-early["x"])/.002*self._exposure_bin*self.scale
                dy = (late["y"]-early["y"])/.002*self._exposure_bin*self.scale
                warps[index] = sweep_plane(warps[index], dx, dy, self.size)
        shared = {}
        def ordered(shot, key):
            canvas = np.zeros((self.size[1], self.size[0], 4), dtype=np.float32)
            color = np.array(rgba(self.scene.get("background", legacy_color("background"))), np.float32)/255
            color[:3] *= color[3]; canvas[:] = color
            overrides = {row[key]: warp for row, warp in zip(transfers, warps)}
            for layer in sorted(shot["layers"], key=lambda row: -float(row.get("z", 0))):
                if layer["id"] in protected: continue
                if layer["id"] in overrides:
                    warped = overrides[layer["id"]]
                else:
                    definition = [layer, shot.get("camera", {})]
                    if item.get("_collage", {}).get("name") == "match_object_transfer": definition.append(shot["id"])
                    cache_key = json.dumps(definition, sort_keys=True)
                    if cache_key not in shared:
                        transform = project(layer, shot.get("camera", {}), frame, self.width, self.height)
                        if transform["opacity"] <= 0:
                            shared[cache_key] = None
                        else:
                            source = self.source(layer, frame)
                            transform, seam_blur = self.registered_context_pose(item, shot, layer, frame, source.size, transform)
                            if transform["focus_blur"]+seam_blur > 0:
                                packed = Image.frombytes("RGBA", source.size, source.tobytes()).filter(ImageFilter.GaussianBlur(transform["focus_blur"]+seam_blur))
                                source = Image.frombytes("RGBa", source.size, packed.tobytes())
                            shared[cache_key] = warp_plane(source, transform, self.size, self.scale)
                    warped = shared[cache_key]
                if warped:
                    plane, x, y = warped; h, w = plane.shape[:2]
                    canvas[y:y+h, x:x+w] = composite(canvas[y:y+h, x:x+w], plane, layer.get("blend_mode", "normal"))
            return canvas
        outgoing, incoming = ordered(before, "outgoing_layer"), ordered(after, "incoming_layer")
        if item["type"] == "foreground_match_cut":
            world = outgoing if frame < item["cut_frame"] else incoming
        elif item["type"] == "wipe":
            mask = ownership_mask(self.size, u, item.get("direction", "right"))
            world = incoming*mask + outgoing*(1-mask)
        else:
            world = outgoing*(1-u) + incoming*u
        if len(transfers) > 1:
            overlap = np.zeros((self.size[1], self.size[0], 1), dtype=np.float32)
            for i, j in self.depth_exchange_pairs(transfers, before, after):
                if warps[i] is None or warps[j] is None: continue
                a, ax, ay = warps[i]; b, bx, by = warps[j]
                x0, y0 = max(ax, bx), max(ay, by)
                x1, y1 = min(ax+a.shape[1], bx+b.shape[1]), min(ay+a.shape[0], by+b.shape[0])
                if x1 <= x0 or y1 <= y0: continue
                # The difference between alpha-composited depth orders
                # already contains both coverages. Multiplying by their
                # product again leaves a hard residual on translucent
                # materials and antialiased edges. Select their common
                # support; the two complete orders retain the real alpha.
                coverage = ((a[y0-ay:y1-ay, x0-ax:x1-ax, 3:4] > 0)
                            & (b[y0-by:y1-by, x0-bx:x1-bx, 3:4] > 0))
                overlap[y0:y1, x0:x1] = np.maximum(overlap[y0:y1, x0:x1], coverage)
            # A narrow travelling boundary selects one complete alpha order
            # per pixel. An all-over blend of these two orders would make two
            # opaque intersecting objects appear mutually translucent. Keep
            # the actual dissolve/wipe/cut elsewhere, and do not multiply real
            # alpha coverage a second time at the exchanged overlap.
            mask = ownership_mask(self.size, u, item.get("direction", "right"))
            ordered_world = outgoing*(1-mask)+incoming*mask
            world = world*(1-overlap) + ordered_world*overlap
        if item.get("_collage", {}).get("name") == "match_object_transfer":
            record_collage(self, item, context_seam={"outgoing": seam_state(item, frame, "outgoing"),
                "incoming": seam_state(item, frame, "incoming"),
                "scope": "Real unpaired context planes move and blur in their original depth order; registered anchors and protected copy keep their exact independent geometry",
                "blur_scope": "Associated source-plane Gaussian blur compensates local magnification; not a directional kernel"})
        return self.protected_transition(item, before, after, frame, world)

    def instantaneous(self, frame):
        shots = self.scene["shots"]; frame = max(0, min(float(frame), self.scene["total_frames"]-1e-6))
        for index, item in enumerate(self.scene.get("transitions", [])):
            start, cut, end = (item[k] for k in ("start_frame", "cut_frame", "end_frame"))
            if not start <= frame < end: continue
            before, after = shots[index:index+2]; kind = item["type"]
            if "_collage" in item:
                return render_execution(self, item, before, after, frame)
            if kind == "foreground_match_cut" and not item.get("anchor_transfers"): return self.shot(before if frame < cut else after, frame)
            u = .5*(frame-start)/(cut-start) if frame < cut else .5+.5*(frame-cut)/(end-cut)
            if "_profile_motion" in item:
                # Retain the exact field/iris midpoint at the authored cut.
                u = .5*motion_progress(2*u,item["_profile_motion"]) if u < .5 else .5+.5*motion_progress(2*u-1,item["_profile_motion"])
            if item.get("anchor_transfers"):
                # Registered geometry uses one uninterrupted profile curve.
                # Do not restart the velocity easing at the editorial cut.
                t = (frame-start)/(end-start)
                u = motion_progress(t, item["_profile_motion"]) if "_profile_motion" in item else ease(item.get("easing", "ease_in_out_cubic"), t)
                return self.registered_transition(item, before, after, frame, u)
            outgoing = self.shot(before, frame)
            incoming = self.shot(after, frame, exclude_layer=item.get("passing_layer") if kind == "passing" else None)
            if kind == "dissolve": return outgoing*(1-u)+incoming*u
            color = np.array(rgba(item.get("field", self.scene.get("background", legacy_color("background")))), np.float32)/255; color[:3] *= color[3]
            if kind == "fade": return outgoing*(1-2*u)+color*2*u if u < .5 else color*(2-2*u)+incoming*(2*u-1)
            if kind == "iris":
                anchor = item.get("anchor", [.5, .5]); distance = np.sqrt((self.xx-anchor[0]*self.size[0])**2+(self.yy-anchor[1]*self.size[1])**2)
                radius = (float(distance.max())+1)*abs(2*u-1)
                mask = np.zeros_like(distance)[..., None] if u == .5 else np.clip(radius-distance, 0, 1)[..., None]
                return (outgoing if u < .5 else incoming)*mask+color*(1-mask)
            if kind == "wipe":
                direction = item.get("direction", "right")
                coordinate, dimension = (self.yy, self.size[1]) if direction in {"up", "down"} else (self.xx, self.size[0])
                if direction in {"left", "up"}: coordinate = dimension-1-coordinate
                mask = np.clip(u*(dimension+1)-coordinate, 0, 1)[..., None]
                return incoming*mask+outgoing*(1-mask)
            owner = self.shot(after, frame, only_layer=item["passing_layer"])
            xs = np.where(owner[..., 3] > .01)[1]; direction = item.get("direction", "right")
            if xs.size: edge = float(xs.max()+1) if direction == "right" else float(xs.min())
            else:
                layer = next(l for l in after["layers"] if l["id"] == item["passing_layer"])
                center = project(layer, after.get("camera", {}), frame, self.width, self.height)["x"]*self.scale
                edge = 0 if center < self.size[0]/2 else self.size[0]
            mask = np.clip(edge-self.xx, 0, 1)[..., None] if direction == "right" else np.clip(self.xx-edge, 0, 1)[..., None]
            return composite(incoming*mask+outgoing*(1-mask), owner)
        return self.shot(next(s for s in shots if s["start_frame"] <= frame < s["end_frame"]), frame)

    def exposure_layers(self, frame):
        """Ordinary planes actually used at this time, excluding paired anchors.

        Protected source poses remain relevant under their semantic regions,
        even when a separate synthetic surface replaces the blank card area.
        No unselected shot is rasterized or measured just because it exists.
        """
        frame = max(0., min(float(frame), self.scene["total_frames"]-1e-6))
        shots = self.scene["shots"]
        for index, item in enumerate(self.scene.get("transitions", [])):
            start, cut, end = (item[key] for key in ("start_frame", "cut_frame", "end_frame"))
            if not start <= frame < end: continue
            before, after = shots[index:index+2]
            pairs, protected = item.get("anchor_transfers", []), item.get("protected_layers", [])
            if pairs:
                worlds = [(before, "outgoing_layer"), (after, "incoming_layer")]
                # A depth-order replacement inside anchor overlap can still
                # expose ordinary planes from either ordered world after a cut.
                if (item["type"] == "foreground_match_cut"
                        and not self.depth_exchange_pairs(pairs, before, after)):
                    worlds = [worlds[0] if frame < cut else worlds[1]]
                for shot, side in worlds:
                    excluded = set(protected) | {pair[side] for pair in pairs}
                    for layer in shot["layers"]:
                        if layer["id"] not in excluded: yield layer, shot, frame
                owned = before if math.floor(frame+.5) < cut else after
                for layer in owned["layers"]:
                    if layer["id"] in protected: yield layer, owned, frame
            else:
                if item["type"] in {"foreground_match_cut", "fade", "iris"}:
                    visible = (before if frame < cut else after,)
                else:
                    visible = before, after
                for shot in visible:
                    for layer in shot["layers"]: yield layer, shot, frame
            return
        shot = next(row for row in shots if row["start_frame"] <= frame < row["end_frame"])
        for layer in shot["layers"]: yield layer, shot, frame

    def bounded_exposure(self, frame):
        """Bound sampled visible geometry before choosing real exposure times.

        Ordinary affine planes include their actual layer and camera motion.
        Synthetic reading surfaces use the same painted support and fractional
        union geometry as rendering. Registered envelope/material/depth controls
        remain included. Source pixels are never rendered at geometry probes;
        time-varying raster content and unsampled motion are not optical flow.
        """
        key = float(frame)
        if key in self._exposure_guard_cache:
            self._exposure_guard_cache.move_to_end(key)
            return self._exposure_guard_cache[key]
        info = {"requested_shutter_frames": self.shutter, "effective_shutter_frames": self.shutter,
                "native_motion_limit_px": REGISTERED_EXPOSURE_LIMIT_PX, "applied": False,
                "requested_motion_bound_px": 0., "effective_motion_bound_px": 0.,
                "registered_windows": [], "probe_times": [],
                "method": "Actual projected ordinary-plane corners, internal physical hand/nib controls, painted protected-surface union corners, all registered envelope knots and material/depth seams; maximum coordinate-range diagonal across shutter endpoints, eight subintervals and real sample times",
                "scope": "Sampled geometric controls of selected scene branches in native pixels; conservative full-plane extents. No optical-flow, time-varying raster-content or unsampled-temporal guarantee"}
        models, surfaces = [], []
        for index, item in enumerate(self.scene.get("transitions", [])):
            if (not item.get("anchor_transfers") or item["start_frame"] > frame+self.shutter/2
                    or item["end_frame"] < frame-self.shutter/2): continue
            before, after = self.scene["shots"][index:index+2]
            info["registered_windows"].append({"from": item["from"], "to": item["to"]})
            pairs = item["anchor_transfers"]
            order_seam = bool(self.depth_exchange_pairs(pairs, before, after))
            if item["type"] == "wipe":
                worlds = []
                for shot, side in ((before, "outgoing_layer"), (after, "incoming_layer")):
                    excluded = set(item.get("protected_layers", [])) | {pair[side] for pair in pairs}
                    worlds.append({"camera": shot.get("camera", {}),
                                   "layers": [row for row in shot["layers"] if row["id"] not in excluded]})
                order_seam |= worlds[0] != worlds[1]
            for pair in item["anchor_transfers"]:
                left = next(row for row in before["layers"] if row["id"] == pair["outgoing_layer"])
                right = next(row for row in after["layers"] if row["id"] == pair["incoming_layer"])
                # Geometry probing is distinct from evidence of a raster
                # actually composited into this delivered frame.
                evidence_keys = self._frame_source_keys
                try:
                    self._frame_source_keys = None
                    sources = [self.source(layer, frame) for layer in (left, right)]
                finally:
                    self._frame_source_keys = evidence_keys
                models.append((item, pair, before, after, self.registration(item, pair, left, right, sources), order_seam))
            if item.get("protected_surface_handoff"):
                for name, left, right, pair_surfaces in self.reading_surface_pairs(item, before, after):
                    evidence_keys = self._frame_source_keys
                    try:
                        self._frame_source_keys = None
                        _, footprints, common = self.reading_surface_inputs(pair_surfaces, frame)
                    finally:
                        self._frame_source_keys = evidence_keys
                    surfaces.append((item, name, before, after, pair_surfaces, footprints, common))
        if self.subframes <= 1 or self.shutter == 0:
            return self.shutter, info
        sizes = {}
        def corners(size):
            w, h = size
            return np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float64)
        def measure(width):
            offsets = sorted(set([i/8-.5 for i in range(9)]+
                                 [(i+.5)/self.subframes-.5 for i in range(self.subframes)]))
            times = [frame+offset*width for offset in offsets]
            observations = {}
            def observe(key, points):
                if not np.all(np.isfinite(points)):
                    raise ValueError("Visible exposure motion could not be bounded")
                observations.setdefault(key, []).append(points)
            for time in times:
                for layer, shot, actual_time in self.exposure_layers(time):
                    transform = project(layer, shot.get("camera", {}), actual_time, self.width, self.height)
                    if transform["opacity"] <= 0: continue
                    key = id(layer)
                    if key not in sizes:
                        if "size" in layer:
                            sizes[key] = tuple(layer["size"])
                        else:
                            evidence_keys = self._frame_source_keys
                            try:
                                self._frame_source_keys = None
                                sizes[key] = self.source(layer, frame).size
                            finally:
                                self._frame_source_keys = evidence_keys
                    for item in self.scene.get("transitions", []):
                        if (item.get("_collage", {}).get("name") == "match_object_transfer"
                                and item["start_frame"] <= actual_time < item["end_frame"]):
                            transform, _ = self.registered_context_pose(item, shot, layer, actual_time, sizes[key], transform)
                            break
                    observe(("projected_layer", shot["id"], layer["id"]),
                            projected_points(corners(sizes[key]), transform, sizes[key]))
                    internal=raster_motion_points(layer,actual_time)
                    if internal is not None:
                        observe(("physical_raster",shot["id"],layer["id"]),
                                projected_points(internal,transform,sizes[key]))
                for index, item in enumerate(self.scene.get("transitions", [])):
                    if "_collage" not in item or not item["start_frame"] <= time < item["end_frame"]:
                        continue
                    before, after = self.scene["shots"][index:index+2]
                    for name, controls in collage_exposure_controls(self, item, before, after, time):
                        observe(("collage_execution", item["from"]+"/"+item["to"], name), controls)
            for item, name, before, after, pair_surfaces, footprints, common in surfaces:
                for time in times:
                    # At either exact handle the surface equals the original
                    # painted plane; outside it only ordinary shot planes exist.
                    if not item["start_frame"] <= time <= item["end_frame"]: continue
                    _, _, _, transform = self.reading_surface_pose(
                        item, before, after, pair_surfaces, footprints, common, time)
                    if transform["opacity"] <= 0: continue
                    observe(("protected_surface", item["from"]+"/"+item["to"], name),
                            projected_points(corners(common), transform, common))
            for item, pair, before, after, morph, order_seam in models:
                for time in times:
                    t = (time-item["start_frame"])/(item["end_frame"]-item["start_frame"])
                    u = motion_progress(t, item["_profile_motion"]) if "_profile_motion" in item else ease(item.get("easing", "ease_in_out_cubic"), t)
                    transform, size, _ = self.transfer(item, pair, before, after, time, pixels=False)
                    if transform["opacity"] <= 0: continue
                    identity = (item["from"]+"/"+item["to"], pair["outgoing_layer"]+"/"+pair["incoming_layer"])
                    observe(("registered_transfer", *identity),
                            projected_points(morph.motion_points(u), transform, size))
                    # The authored operation may also change a complete depth
                    # order. Include its delivery-space seam conservatively.
                    if order_seam:
                        dimension = self.height if item.get("direction", "right") in {"up", "down"} else self.width
                        observe(("depth_or_wipe_seam", *identity), np.array([[u*(dimension+1), 0.]]))
            maximum, limiting, by_kind = 0., None, {}
            for key, points in observations.items():
                ranges = np.ptp(np.stack(points), axis=0)
                distance = float(np.linalg.norm(ranges, axis=1).max())
                by_kind[key[0]] = max(by_kind.get(key[0], 0.), distance)
                if distance > maximum:
                    maximum, limiting = distance, {"kind": key[0], "shot_or_window": key[1], "layer": key[2]}
            if not math.isfinite(maximum) or maximum < 0:
                raise ValueError("Visible exposure motion could not be bounded")
            return maximum, times, limiting, by_kind
        width = self.shutter
        measured, probes, limiting, by_kind = measure(width)
        info["requested_motion_bound_px"] = measured
        info["requested_by_kind_px"] = by_kind
        info["requested_limiting_control"] = limiting
        for _ in range(12):
            if measured <= REGISTERED_EXPOSURE_LIMIT_PX: break
            width *= min(.9, .95*REGISTERED_EXPOSURE_LIMIT_PX/measured)
            times = [frame+((i+.5)/self.subframes-.5)*width for i in range(self.subframes)]
            if width <= 0 or len(set(times)) != self.subframes:
                raise ValueError("Motion-bound exposure collapsed to zero or duplicate temporal samples")
            measured, probes, limiting, by_kind = measure(width)
        else:
            raise ValueError("Cannot satisfy visible motion limit with a nonzero exposure")
        info.update(effective_shutter_frames=width, effective_motion_bound_px=measured,
                    applied=width < self.shutter, probe_times=probes,
                    effective_by_kind_px=by_kind, effective_limiting_control=limiting)
        self._exposure_guard_cache[key] = (width, info)
        while len(self._exposure_guard_cache) > 32: self._exposure_guard_cache.popitem(last=False)
        return width, info

    def sample_times(self, frame):
        self._effective_shutter, self._exposure_guard = self.bounded_exposure(frame)
        width = self._effective_shutter
        times = [float(frame)] if self.subframes == 1 or width == 0 else [frame+((i+.5)/self.subframes-.5)*width for i in range(self.subframes)]
        for item in self.scene.get("transitions", []):
            if item["type"] == "foreground_match_cut" and not item.get("anchor_transfers"):
                cut = item["cut_frame"]
                times = [max(cut, t) if frame >= cut else min(cut-1e-6, t) for t in times]
            if item.get("_collage", {}).get("name") == "portal_flythrough" and frame >= item["cut_frame"]:
                # The aperture's exact takeover is the incoming viewport,
                # not an exposure averaging an earlier, smaller aperture.
                times = [max(item["cut_frame"], t) for t in times]
        return times

    def delivery_source_frame(self, output_frame):
        """Retain a finished smooth source frame on the exact delivery clock.

        Posterization may map output frames to an earlier finished source
        frame, resetting at every cut. Both ordinary delivery and snapshot
        capture call this same hook; neither may invent a separate clock.
        """
        return self.cadence.source_frame(output_frame)

    def delivered_snapshot(self, output_frame, *, finishing=True):
        """Exact prior delivered raster, independent of rendering order.

        Use an isolated instance so a recursive snapshot never resets current
        exposure/source evidence. A small cache retains full-frame copies only
        for active tears. Its input is the original uncompiled scene.
        """
        key = (int(output_frame), bool(finishing))
        if key not in self._delivered_snapshots:
            isolated = type(self)(self._input_scene, self.root, scale=self.scale, subframes=self.subframes)
            image = isolated.render(output_frame, finishing=finishing)
            evidence = deepcopy(isolated.frame_evidence)
            self._delivered_snapshots[key] = (image.copy(), evidence)
            while len(self._delivered_snapshots) > 2: self._delivered_snapshots.popitem(last=False)
        self._delivered_snapshots.move_to_end(key)
        image, evidence = self._delivered_snapshots[key]
        return image.copy(), deepcopy(evidence)

    def render(self, frame, *, finishing=True):
        if type(frame) is not int or not 0 <= frame < self.scene["total_frames"]: raise ValueError("Frame must be a global integer inside the film")
        if "word_alignment" in self.scene:
            # Keep a complete, opaque incoming composition ready under the outgoing one.
            # Build on direct seeks too. Do not leak its subject across the editorial cut.
            for incoming in self.scene["shots"][1:]:
                cut = incoming["start_frame"]
                if frame < cut <= frame + 6:
                    if getattr(self, "_ready_for", None) != cut:
                        self._ready_plane = self.shot(incoming, cut)
                        if np.min(self._ready_plane[:, :, 3]) < .999:
                            raise ValueError(f"Transparent handover base for {incoming['id']}")
                        self._ready_for = cut
                    break
        source = self.delivery_source_frame(frame)
        if type(source) is not int or not 0 <= source <= frame: raise ValueError("Delivery source mapping must retain a valid prior integer frame")
        key = (source, bool(finishing))
        reused = self.cadence.enabled and key in self._finished_frame_cache
        if reused:
            self._finished_frame_cache.move_to_end(key)
            retained, evidence = self._finished_frame_cache[key]
            result, self.frame_evidence = retained.copy(), deepcopy(evidence)
            self.source_metadata.update(self.frame_evidence["source_metadata"])
        else:
            result = self._render_smooth_frame(source, finishing=finishing)
            if self.cadence.enabled:
                self._finished_frame_cache[key] = (result.copy(), deepcopy(self.frame_evidence))
                while len(self._finished_frame_cache) > 2:
                    self._finished_frame_cache.popitem(last=False)
        if source != frame or self.cadence.enabled or any("_collage" in item for item in self.scene.get("transitions", [])):
            self.frame_evidence.update(frame=frame, output_frame=frame, source_frame=source)
        if self.cadence.enabled:
            self.frame_evidence["cadence"] = {**self.cadence.frame_record(frame),
                "source_evaluation": "reused_finished_raster" if reused else "evaluated_retained_source",
                "evaluated_source_frame": None if reused else source,
                "finishing_applied": bool(finishing),
                "scope": "Actual retained source sample_times are reported; intervening discarded source frames are not claimed rendered"}
        return result

    def _render_smooth_frame(self, frame, *, finishing=True):
        if type(frame) is not int or not 0 <= frame < self.scene["total_frames"]: raise ValueError("Frame must be a global integer inside the film")
        self._frame_source_keys = set()
        self._render_frame_index = frame
        times, accumulator = self.sample_times(frame), None
        self._render_sample_times = list(times)
        self._collage_evidence = {}
        self._exposure_bin = self._effective_shutter/len(times) if len(times) > 1 else 0.
        self._registered_exposure_used = False
        self._protected_surface_used = False
        try:
            for time in times:
                array = self.instantaneous(time)
                if accumulator is None: accumulator = array
                else: accumulator += array
        finally:
            self._exposure_bin = 0.
        # RGB of premultiplied result equals composition over black, even when
        # the scene itself is translucent. Dropping straight alpha is incorrect.
        image = Image.fromarray(np.uint8(np.rint(np.clip(accumulator[..., :3]/len(times), 0, 1)*255)), "RGB")
        active_profile = None
        if self.profile is not None and self.profile.get("look_preset"):
            from .collage_looks import profile_at_frame
            active_profile = profile_at_frame(self.profile, frame, scene=self.scene)
        if finishing and active_profile is not None:
            result = finish_frame(image, {**active_profile["finishing"], "delivery_scale": self.scale},
                                  frame=frame, seed=self.scene.get("seed", 0), profile=active_profile)
        else:
            result = finish_frame(image, {**self.scene.get("finishing", {}), "delivery_scale": self.scale}, frame=frame, seed=self.scene.get("seed", 0)) if finishing else image
        for item in self.scene.get("transitions", []):
            if "_collage" in item and item["start_frame"] <= frame < item["end_frame"]:
                result = finish_execution(self, item, result, frame, finishing=finishing)
        self.frame_evidence = {"frame": frame, "sample_times": times, "registered_exposure_guard": self._exposure_guard,
                               "protected_surface_handoff": {"applied": self._protected_surface_used, "method": "One painted-bounds surface grows to the reading-footprint union and settles; blank material turns over before the cut, with exact owned material preserved under whole text rows and graphics; glyph pose and editorial state remain unchanged"}, "source_metadata": {key:self.source_metadata[key] for key in sorted(self._frame_source_keys)},
                               "registered_object_exposure": {"applied": self._registered_exposure_used,
                                   "bin_width_frames": self._effective_shutter/len(times) if self._registered_exposure_used else 0,
                                   "method": "Actual scene samples plus associated-alpha local translation integration within each exposure bin"},
                               "scope": "Last source-plane sample per used layer; source diagnostics are not a screen-space readability or artistic review."}
        if active_profile is not None:
            self.frame_evidence["active_look"] = {"look_preset": active_profile["look_preset"],
                "chapter": active_profile.get("_active_chapter"), "source_frame": frame,
                "finishing_applied": bool(finishing),
                "scope": "Frame-active master finish; each layer retains its authored shot/chapter source material"}
        if self.motion_events:
            self.frame_evidence["physical_motion_events"] = [row for row in self.motion_events if row["start_frame"]<=frame<row["end_frame"]]
        if self._collage_evidence:
            self.frame_evidence["collage_executions"] = deepcopy(self._collage_evidence)
            self.frame_evidence["registered_exposure_guard"]["collage_scope"] = (
                "Execution geometry is included in the sampled native control bound; intentional blur and discrete raster changes are not optical-flow guarantees")
        self._frame_source_keys = None
        return result


def scene_assets(scene, root):
    """Only actual source fields are paths: SVG map geometry is never a file."""
    paths = set(); root = Path(root)
    if "word_alignment" in scene:
        from word_clock import bind_scene as bind_clock
        scene = bind_clock(scene)
    compiled = collage_scenes.compile_scene(scene, root)
    scene, profile = bind_scene(compiled, root)
    if compiled is not scene and any(shot.get("_collage_groups") for shot in scene.get("shots", [])):
        # Geometry and source-layer references must be valid before an input
        # identity can be stored for resume or exported as a native group.
        scene = prepare_collage_scene(prepare_motion_scene(scene, profile), profile)
        validate_scene(scene)
        collage_scenes.check_geometry(scene)
    if profile is not None: paths.update(profile_assets(profile))
    sequences = SequenceRegistry(scene, root, Fraction(str(scene.get("fps", 30))), profile)
    paths.update(sequences.assets())
    collage_scenes.check_sequences(scene, sequences)
    def add(value):
        if not isinstance(value, str) or not value: raise ValueError("Local asset paths must be nonempty strings")
        if "://" in value: raise ValueError("Remote assets are not supported; supply a local licensed file")
        path = (root/value).resolve()
        if not path.is_file(): raise ValueError(f"Referenced local asset does not exist: {value}")
        paths.add(path)
    for shot in scene.get("shots", []):
        for layer in shot.get("layers", []):
            if layer.get("kind") == "image" and "image_sequence" not in layer: add(layer.get("path"))
            for value in motion_assets(layer): add(value)
            if "font" in layer: add(layer["font"])
            if "fontpath" in layer: add(layer["fontpath"])
            if "label_font" in layer: add(layer["label_font"])
            if "numeral_font" in layer: add(layer["numeral_font"])
            mask = layer.get("mask")
            if isinstance(mask, str): add(mask)
            elif isinstance(mask, dict) and "path" in mask: add(mask["path"])
    if isinstance(scene.get("audio"), str): add(scene["audio"])
    elif isinstance(scene.get("audio"), dict) and "path" in scene["audio"]: add(scene["audio"]["path"])
    return sorted(paths)


def fingerprint(scene, root, scale, subframes):
    from . import __version__
    import PIL
    code_paths = sorted(Path(__file__).parent.glob("*.py")) + [Path(__file__).with_name("legacy_defaults.json")]
    if "look_profile" in scene:
        code_paths.extend(p for p in (Path(__file__).parents[1]/"look_profile.py",Path(__file__).parents[1]/"make_brand_grade.py") if p.is_file())
        code_paths.append(Path(__file__).parents[2]/"schemas/documentary-look-profile.schema.json")
    assets = scene_assets(scene, root)
    payload = {"scene": scene, "scale": scale, "subframes": subframes, "renderer": __version__, "pillow": PIL.__version__, "numpy": np.__version__,
               "assets": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in assets},
               "code": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in code_paths}}
    if any(path.suffix.lower() == ".svg" for path in assets):
        from media_tools import resolve_tool
        executable = Path(resolve_tool("ffmpeg", required=True))
        payload["svg_rasterizer"] = {"path": str(executable), "sha256": hashlib.sha256(executable.read_bytes()).hexdigest()}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest(), payload
