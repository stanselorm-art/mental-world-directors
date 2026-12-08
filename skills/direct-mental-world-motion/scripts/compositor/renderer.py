"""Global-frame perspective planes, premultiplied composition and six transitions.

Transforms use Pillow's associated-alpha RGBa bicubic sampler. Source/warp
channels are 8-bit associated alpha, composition/temporal averaging float32.
This avoids RGBA's hidden unpremultiply/re-premultiply and four slow float
warps. One-channel quantization is bounded by 1/255; analytical tests retain
that explicit tolerance rather than claiming a floating-point image sampler.
"""
from __future__ import annotations
from collections import OrderedDict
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
from .typography import render_type, word_cue_clock
from .components import render_component
from .finishing import finish_frame, brand_drift
from .profile_skin import (bind_scene, legacy_color, profile_assets,
                           profile_keyframes, material_plane, motion_progress, apply_card_edge)

SCHEMA = "mental-world-compositor/1"
TRANSITIONS = frozenset({"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"})
ROLES = frozenset({"background", "midground", "foreground", "atmosphere"})
ANIMATED_COMPONENTS = frozenset({"counter", "map_route", "timeline_bar", "data_chart", "chapter_card", "title_sting", "end_card"})
LAYER_DEFAULTS = {"x": 0, "y": 0, "scale": 1, "scale_x": 1, "scale_y": 1, "rotation": 0, "opacity": 1}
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
    focal = float(camera.get("focal_length", 1200))
    denominator = focal+float(layer.get("z", 0))-view["z"]
    if focal <= 0 or denominator <= 0 or view["zoom"] <= 0:
        raise ValueError("Camera focal length, projected depth and zoom must be positive")
    depth, angle = focal/denominator, math.radians(-view["rotation"])
    dx, dy = transform["x"]-width/2-view["x"], transform["y"]-height/2-view["y"]
    return {**transform, "x": width/2+(dx*math.cos(angle)-dy*math.sin(angle))*depth*view["zoom"],
            "y": height/2+(dx*math.sin(angle)+dy*math.cos(angle))*depth*view["zoom"],
            "scale": transform["scale"]*depth*view["zoom"], "rotation": transform["rotation"]-view["rotation"],
            "depth_factor": depth, "focus_blur": abs(float(layer.get("z", 0))-view["focus_z"])/focal*view["focus_blur"]}


def warp_plane(source, transform, size, delivery_scale=1):
    """Warp associated channels once into a clipped ROI with subpixel centers."""
    image = source if isinstance(source, Image.Image) and source.mode == "RGBa" else associated_image(source)
    w, h = image.size
    sx, sy = transform["scale"]*transform["scale_x"]*delivery_scale, transform["scale"]*transform["scale_y"]*delivery_scale
    if abs(sx) < 1e-8 or abs(sy) < 1e-8 or transform["opacity"] <= 0:
        return None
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
            if any(focal+z-d <= 0 for d in depths): raise ValueError("Layer crosses camera projection plane")
            if layer.get("kind", "shape") not in {"shape", "image", "texture", "text", "component"}: raise ValueError("Unknown layer kind")
            if layer.get("blend_mode", "normal") not in {"normal", "multiply", "screen", "add"}: raise ValueError("Unsupported blend mode")
            if "size" in layer and (not isinstance(layer["size"], (list, tuple)) or len(layer["size"]) != 2 or any(type(v) is not int or v <= 0 for v in layer["size"]) or math.prod(layer["size"]) > 64_000_000): raise ValueError("Layer size must be two positive integers below 64 million pixels")
            if type(layer.get("seed", 0)) is not int: raise ValueError("Layer seed must be an integer")
            if layer.get("kind") == "image" and not isinstance(layer.get("path"), str): raise ValueError("Image layer needs a local path")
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
    return fps


def source_clock(layer, frame, fps):
    """Classify raster animation separately from continuously sampled geometry.

    Exact word/highlight intervals and animated data remain live. Static copy,
    static cards and held data endpoints can reuse a raster while their plane
    and camera still move independently at every temporal sample.
    """
    kind = layer.get("kind", "shape")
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
        start = layer.get("start_frame", 0); end = layer.get("end_frame", start + max(1, round(float(fps)*2))) if type(start) is int else None
        if type(start) is not int or type(end) is not int or end <= start: dynamic = True
        elif frame < start: phases.append("data_before")
        elif frame >= end-1: phases.append("data_after")
        else: dynamic = True
    return dynamic, "/".join(phases) or "static"


class Renderer:
    def __init__(self, scene, asset_root, *, scale=1, subframes=None):
        self.root = Path(asset_root).resolve()
        scene, self.profile = bind_scene(scene, self.root)
        self.scene, self.fps = scene, validate_scene(scene)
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
        self._frame_source_keys, self.frame_evidence = None, None
        self.xx = np.arange(self.size[0], dtype=np.float32)[None, :]
        self.yy = np.arange(self.size[1], dtype=np.float32)[:, None]

    def source(self, layer, frame):
        """Return a packed associated-alpha plane, retaining source diagnostics."""
        kind = layer.get("kind", "shape")
        dynamic, source_phase = source_clock(layer, frame, self.fps)
        definition_key = json.dumps(layer, sort_keys=True)
        key = definition_key + "|" + source_phase
        metadata_key = hashlib.sha256(definition_key.encode("utf-8")).hexdigest()
        if self._frame_source_keys is not None: self._frame_source_keys.add(metadata_key)
        if not dynamic and key in self.cache:
            self.cache.move_to_end(key)
            raster, record = self.cache[key]
            self.source_metadata[metadata_key] = record
            return raster
        if kind == "shape": image = shape_plane(layer)
        elif kind == "texture":
            if "_profile_material" in layer:
                image = material_plane(tuple(layer.get("size", [self.width, self.height])),layer["_profile_material"],layer.get("seed",self.scene.get("seed",0)))
            else:
                image = texture(layer.get("texture", "paper"), tuple(layer.get("size", [self.width, self.height])), seed=layer.get("seed", self.scene.get("seed", 0)), frame=frame if dynamic else 0, options=layer.get("options"))
        elif kind == "image":
            image = open_local_image(self.root/layer["path"], layer.get("size"))
            image_metadata = dict(image.info)
            if "size" in layer:
                size, fit = tuple(layer["size"]), layer.get("fit", "contain")
                if fit == "cover": image = ImageOps.fit(image, size, method=Image.Resampling.LANCZOS)
                elif fit == "stretch": image = image.resize(size, Image.Resampling.LANCZOS)
                elif fit == "contain":
                    part = ImageOps.contain(image, size, Image.Resampling.LANCZOS); image = Image.new("RGBA", size)
                    image.alpha_composite(part, ((size[0]-part.width)//2, (size[1]-part.height)//2))
                else: raise ValueError("Image fit must be contain, cover or stretch")
            image.info.update(image_metadata)
        elif kind == "text": image = render_type(layer, frame=frame, fps=float(self.fps), asset_root=self.root)
        else: image = render_component(layer, frame=frame, fps=float(self.fps), seed=layer.get("seed", self.scene.get("seed", 0)), asset_root=self.root)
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

    def shot(self, shot, frame, *, only_layer=None, exclude_layer=None):
        canvas = np.zeros((self.size[1], self.size[0], 4), dtype=np.float32)
        if only_layer is None:
            color = np.array(rgba(self.scene.get("background", legacy_color("background"))), np.float32)/255
            color[:3] *= color[3]; canvas[:] = color
        for layer in sorted(shot["layers"], key=lambda item: -float(item.get("z", 0))):
            if only_layer is not None and layer["id"] != only_layer or layer["id"] == exclude_layer: continue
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

    def instantaneous(self, frame):
        shots = self.scene["shots"]; frame = max(0, min(float(frame), self.scene["total_frames"]-1e-6))
        for index, item in enumerate(self.scene.get("transitions", [])):
            start, cut, end = (item[k] for k in ("start_frame", "cut_frame", "end_frame"))
            if not start <= frame < end: continue
            before, after = shots[index:index+2]; kind = item["type"]
            if kind == "foreground_match_cut": return self.shot(before if frame < cut else after, frame)
            u = .5*(frame-start)/(cut-start) if frame < cut else .5+.5*(frame-cut)/(end-cut)
            if "_profile_motion" in item:
                # Retain the exact field/iris midpoint at the authored cut.
                u = .5*motion_progress(2*u,item["_profile_motion"]) if u < .5 else .5+.5*motion_progress(2*u-1,item["_profile_motion"])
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

    def sample_times(self, frame):
        times = [float(frame)] if self.subframes == 1 or self.shutter == 0 else [frame+((i+.5)/self.subframes-.5)*self.shutter for i in range(self.subframes)]
        for item in self.scene.get("transitions", []):
            if item["type"] == "foreground_match_cut":
                cut = item["cut_frame"]
                times = [max(cut, t) if frame >= cut else min(cut-1e-6, t) for t in times]
        return times

    def render(self, frame, *, finishing=True):
        if type(frame) is not int or not 0 <= frame < self.scene["total_frames"]: raise ValueError("Frame must be a global integer inside the film")
        self._frame_source_keys = set()
        times, accumulator = self.sample_times(frame), None
        for time in times:
            array = self.instantaneous(time)
            if accumulator is None: accumulator = array
            else: accumulator += array
        # RGB of premultiplied result equals composition over black, even when
        # the scene itself is translucent. Dropping straight alpha is incorrect.
        image = Image.fromarray(np.uint8(np.rint(np.clip(accumulator[..., :3]/len(times), 0, 1)*255)), "RGB")
        result = finish_frame(image, {**self.scene.get("finishing", {}), "delivery_scale": self.scale}, frame=frame, seed=self.scene.get("seed", 0)) if finishing else image
        self.frame_evidence = {"frame": frame, "sample_times": times, "source_metadata": {key:self.source_metadata[key] for key in sorted(self._frame_source_keys)}, "scope": "Last source-plane sample per used layer; source diagnostics are not a screen-space readability or artistic review."}
        self._frame_source_keys = None
        return result


def scene_assets(scene, root):
    """Only actual source fields are paths: SVG map geometry is never a file."""
    paths = set(); root = Path(root)
    scene, profile = bind_scene(scene, root)
    if profile is not None: paths.update(profile_assets(profile))
    def add(value):
        if not isinstance(value, str) or not value: raise ValueError("Local asset paths must be nonempty strings")
        if "://" in value: raise ValueError("Remote assets are not supported; supply a local licensed file")
        path = (root/value).resolve()
        if not path.is_file(): raise ValueError(f"Referenced local asset does not exist: {value}")
        paths.add(path)
    for shot in scene.get("shots", []):
        for layer in shot.get("layers", []):
            if layer.get("kind") == "image": add(layer.get("path"))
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
