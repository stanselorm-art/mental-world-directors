#!/usr/bin/env python3
"""Prepare licensed local cutouts, separate shadows and reproducible evidence.

The legacy route retains explicit custom U2Net weights. The opt-in collage
studio also accepts existing BiRefNet and human U2Net weights. No factory,
hosted backend, automatic retrieval or installation is used.
"""
# Local-only model selection and studio dispatch adapt Paul Dantas (2026), MIT,
# 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/scripts/roto_studio.py and references/
# 04-cutout-and-rotoscoping.md, 09-v2-physical-craft-and-seams.md.
# Notice: third_party/documentary-collage-motion/LICENSE and SOURCE_NOTES.md.
from __future__ import annotations
import argparse
from copy import deepcopy
from contextlib import contextmanager
import hashlib
from io import BytesIO
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import PIL
from PIL import Image, ImageColor, ImageFilter, ImageOps

from asset_manifest import load_manifest, require_asset

SCHEMA = "mental-world-cutout/1"
METHODS = ("auto", "alpha", "mask", "colorkey", "rembg")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def _number(value, label, minimum=0, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    if value < minimum or maximum is not None and value > maximum:
        raise ValueError(f"{label} is outside its supported range")
    return float(value)


def _verified_bytes(path, expected):
    data = Path(path).read_bytes()
    if sha256(data) != expected:
        raise ValueError(f"Asset changed since manifest validation: {path}")
    return data


def _image(data, *, color=True):
    """Orient first, retain alpha, and honor supplied ICC instead of discarding it."""
    with Image.open(BytesIO(data)) as raw:
        if raw.width*raw.height > 64_000_000:
            raise ValueError("Cutout source exceeds 64 million pixels; supply a prepared plate")
        info = {"original_size": list(raw.size), "format": raw.format,
                "exif_orientation": raw.getexif().get(274, 1)}
        icc = raw.info.get("icc_profile")
        image = ImageOps.exif_transpose(raw).copy()
    info["display_size"] = list(image.size)
    alpha = image.convert("RGBA").getchannel("A")
    if color and icc:
        try:
            from PIL import ImageCms
            source_profile = ImageCms.ImageCmsProfile(BytesIO(icc))
            destination_profile = ImageCms.createProfile("sRGB")
            # CMYK/LAB input must retain its channel model for the ICC transform.
            source = image if image.mode in {"RGB", "CMYK", "LAB", "L"} else image.convert("RGB")
            image = ImageCms.profileToProfile(source, source_profile, destination_profile, outputMode="RGB")
            info["color_handling"] = "ICC converted to sRGB with Pillow ImageCms"
            info["source_icc_sha256"] = sha256(icc)
        except Exception as exc:
            raise ValueError("Supplied ICC profile could not be converted to sRGB; prepare a correctly tagged sRGB image") from exc
    elif color:
        info["color_handling"] = "Assumed sRGB: source has no ICC profile"
        image = image.convert("RGB")
    else:
        info["color_handling"] = "Mask coverage, not color-managed picture data"
    image = image.convert("RGBA"); image.putalpha(alpha)
    return image, info


def color_key(rgb, key, tolerance=.1, softness=.05):
    tolerance = _number(tolerance, "key_tolerance", 0, 1)
    softness = _number(softness, "key_softness", 0, 1)
    if not isinstance(key, str) or not key:
        raise ValueError("Color-key fallback needs an explicit color such as #00ff00")
    selected = np.asarray(ImageColor.getcolor(key, "RGB"), np.float32)
    distance = np.sqrt(np.mean((np.asarray(rgb.convert("RGB"), np.float32)-selected)**2, axis=2))/255
    mask = np.clip((distance-tolerance)/softness, 0, 1) if softness else (distance > tolerance).astype(np.float32)
    return Image.fromarray(np.uint8(np.rint(mask*255)), "L")


def clean_mask(mask, *, erode_px=0, choke_px=1, feather_px=.5):
    if type(erode_px) is not int or not 0 <= erode_px <= 32:
        raise ValueError("erode_px must be an integer in 0..32")
    if type(choke_px) is not int or choke_px not in (1, 2):
        raise ValueError("Matte choke must be 1 or 2 pixels")
    feather_px = _number(feather_px, "feather_px", 0, 16)
    original = mask.convert("L")
    eroded = original.filter(ImageFilter.MinFilter(2*(erode_px+choke_px)+1))
    feathered = eroded.filter(ImageFilter.GaussianBlur(feather_px)) if feather_px else eroded
    # Feathering must never restore pixels the source matte excludes.
    return Image.fromarray(np.minimum(np.asarray(original), np.asarray(feathered)), "L")


def _network_guard():
    def deny(event, args):
        if event.startswith("socket.") or event == "urllib.Request":
            raise RuntimeError("Network access is disabled for local cutout inference")
    sys.addaudithook(deny)


def _local_worker(source_path, model_path, output_path, model_kind="u2net_custom"):
    """Private isolated entry point, never called with an inferred model name."""
    _network_guard()
    import onnxruntime as ort
    if hasattr(ort, "disable_telemetry_events"):
        ort.disable_telemetry_events()
    settings = ort.SessionOptions()
    settings.intra_op_num_threads = 1
    settings.inter_op_num_threads = 1
    settings.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    if model_kind == "u2net_custom":
        from rembg.sessions.u2net_custom import U2netCustomSession
        session = U2netCustomSession("u2net_custom", settings, model_path=str(Path(model_path).resolve()),
                                    providers=["CPUExecutionProvider"])
        engine = "rembg.U2netCustomSession"
    else:
        if model_kind not in {"birefnet-general", "u2net_human_seg"}:
            raise ValueError("Unsupported explicit local matting architecture")
        import rembg.sessions as installed_sessions
        candidates = [cls for cls in getattr(installed_sessions, "sessions_class", [])
                      if isinstance(cls, type) and callable(getattr(cls, "name", None)) and cls.name() == model_kind]
        if len(candidates) != 1:
            raise ValueError("Installed rembg does not expose exactly one compatible local session")
        base, local_path = candidates[0], str(Path(model_path).resolve())
        class LocalWeightsSession(base):
            @classmethod
            def download_models(cls, *args, **kwargs):
                return local_path
        session = LocalWeightsSession(model_kind, settings, providers=["CPUExecutionProvider"])
        engine = "rembg."+base.__name__+" with explicit local weights override"
    with Image.open(source_path) as opened:
        source = opened.convert("RGB")
    masks = session.predict(source)
    if not isinstance(masks, list) or len(masks) != 1 or not isinstance(masks[0], Image.Image) or masks[0].size != source.size:
        raise ValueError("The local U2Net session returned an unsupported mask")
    masks[0].convert("L").save(output_path, format="PNG")
    return {"engine": engine, "model_kind": model_kind, "onnxruntime": getattr(ort, "__version__", "unknown"),
            "providers": session.inner_session.get_providers(), "network": "Python network audit events denied; no retrieval API is invoked"}


def _model_configuration(model_path, model_license, confirm_model_license):
    if not model_path:
        raise ValueError("Local rembg requires an explicit existing U2Net-compatible ONNX model")
    if confirm_model_license is not True or not model_license:
        raise ValueError("Local model use requires its license evidence and --confirm-model-license")
    model, license_path = Path(model_path).expanduser().resolve(), Path(model_license).expanduser().resolve()
    if not model.is_file() or model.suffix.lower() != ".onnx":
        raise ValueError("Model must be an existing local .onnx file; no model is downloaded")
    if not license_path.is_file() or not license_path.read_bytes().strip():
        raise ValueError("Model license evidence must be an existing nonempty local file")
    return {"path": str(model), "sha256": sha256(model.read_bytes()), "architecture": "U2Net-compatible ONNX",
            "license_path": str(license_path), "license_sha256": sha256(license_path.read_bytes()),
            "license_confirmed_for_project": True}


def _model_available():
    return importlib.util.find_spec("rembg") is not None and importlib.util.find_spec("onnxruntime") is not None


@contextmanager
def local_model_lock():
    """Serialize actual local inference processes across studio callers."""
    path = Path(tempfile.gettempdir()) / ("documentary-cutout-model-"+str(getattr(os,"getuid",lambda:0)())+".lock")
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            handle.seek(0); handle.write(b"0"); handle.flush(); handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try: yield
            finally: handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try: yield
            finally: fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _model_mask(image, model):
    if not _model_available():
        raise ValueError("Optional local rembg/onnxruntime is unavailable; supply alpha, a mask or an explicit color key")
    with tempfile.TemporaryDirectory(prefix="mental-world-cutout-") as directory:
        root = Path(directory); source, output = root/"source.png", root/"mask.png"
        image.save(source, format="PNG")
        env = dict(os.environ, REMBG_HOME=str(Path(model["path"]).parent), U2NET_HOME=str(Path(model["path"]).parent),
                   OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NO_ALBUMENTATIONS_UPDATE="1")
        command = [sys.executable, str(Path(__file__).resolve()), "--_local-model-worker", str(source), model["path"], str(output)]
        if model.get("model_kind", "u2net_custom") != "u2net_custom": command.append(model["model_kind"])
        try:
            with local_model_lock():
                result = subprocess.run(command, env=env, shell=False, stdin=subprocess.DEVNULL,
                                        capture_output=True, text=True, timeout=60, check=False)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Local cutout inference exceeded its 60-second worker budget; use a supplied mask") from exc
        if result.returncode:
            raise ValueError("Local cutout worker failed without fallback: "+(result.stderr.strip() or result.stdout.strip())[-1800:])
        if not output.is_file():
            raise ValueError("Local cutout worker returned no mask")
        try:
            metadata = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise ValueError("Local worker did not return valid provenance") from exc
        with Image.open(output) as opened:
            if opened.size != image.size:
                raise ValueError("Local model mask dimensions differ from the source")
            mask = opened.convert("L")
        return mask, metadata


def _alpha_statistics(mask):
    a = np.asarray(mask.convert("L"))
    return {"minimum": int(a.min()), "maximum": int(a.max()), "nonzero_pixels": int(np.count_nonzero(a)),
            "opaque_pixels": int(np.count_nonzero(a == 255)), "partial_pixels": int(np.count_nonzero((a > 0)&(a < 255))),
            "support_box": list(mask.getbbox()) if mask.getbbox() else None}


def prepare_cutout(manifest_path, asset_id, out, *, method="auto", mask_asset=None, key=None,
                   key_tolerance=.10, key_softness=.05, erode_px=0, choke_px=1, feather_px=.5,
                   shadow_blur_px=8, shadow_offset=(6, 8), shadow_opacity=.25,
                   model_path=None, model_license=None, confirm_model_license=False,
                   mode=None, look_profile=None, look_chapter=None, collage_options=None):
    if mode is not None or look_profile is not None:
        if look_profile is None: raise ValueError("Collage studio modes require the actual look profile")
        if not isinstance(collage_options, (dict, type(None))): raise ValueError("collage_options must be an object")
        from collage_cutouts import process_cutout
        options = dict(collage_options or {})
        if set(options) & {"source","output_dir","look_profile","mode","look_chapter"}:
            raise ValueError("Select source, output, profile, mode and chapter through explicit arguments")
        model = None if model_path is None else {"path":str(model_path), "license_path":str(model_license) if model_license else None,
                                                "license_confirmed":confirm_model_license}
        defaults = {"method":method,"mask":mask_asset,"key":key or "#808080","key_tolerance":key_tolerance,
                    "key_softness":key_softness,"model":model,"feather_px":feather_px}
        if "erode_px" not in options:
            if type(erode_px) is not int or type(choke_px) is not int or min(erode_px,choke_px)<0:
                raise ValueError("Legacy erosion/choke must be nonnegative integers")
            defaults["erode_px"] = erode_px+choke_px
        for name,value in defaults.items(): options.setdefault(name,value)
        return process_cutout({"manifest":str(manifest_path),"asset_id":asset_id},out,look_profile,
                              mode=mode or "clean",look_chapter=look_chapter,**options)
    if method not in METHODS:
        raise ValueError("Unknown cutout method")
    out = Path(out).expanduser().absolute()
    if out.is_symlink() or out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("Use a new or empty output directory; existing results are preserved")
    shadow_blur_px = _number(shadow_blur_px, "shadow_blur_px", 0, 128)
    shadow_opacity = _number(shadow_opacity, "shadow_opacity", 0, 1)
    key_tolerance = _number(key_tolerance, "key_tolerance", 0, 1)
    key_softness = _number(key_softness, "key_softness", 0, 1)
    if not isinstance(shadow_offset, (tuple, list)) or len(shadow_offset) != 2:
        raise ValueError("shadow_offset needs two pixel distances")
    offset = [_number(v, "shadow offset", -512, 512) for v in shadow_offset]
    # Validate cleanup even if an earlier automatic route would otherwise hide a bad parameter.
    clean_mask(Image.new("L", (3, 3), 255), erode_px=erode_px, choke_px=choke_px, feather_px=feather_px)
    loaded = load_manifest(manifest_path)
    record, source_path = require_asset(loaded, asset_id)
    if record["kind"] not in {"photo", "cutout", "texture", "logo"}:
        raise ValueError("Cutout source must be a photo, cutout, texture or logo asset")
    image, image_info = _image(_verified_bytes(source_path, record["sha256"]))
    original_alpha = image.getchannel("A"); stats = _alpha_statistics(original_alpha)
    if stats["maximum"] == 0:
        raise ValueError("Source is completely transparent")
    usable_alpha = stats["minimum"] < 255
    selected, decisions, model, model_metadata, mask_record = method, [], None, None, None
    if method == "auto":
        if usable_alpha:
            selected = "alpha"; decisions.append("Used the source's existing transparency")
        elif mask_asset is not None:
            selected = "mask"
            decisions.append("Optional inference packages are absent; supplied mask has priority" if model_path is not None and not _model_available()
                             else "Supplied mask has priority over optional local inference")
        elif model_path is not None:
            model = _model_configuration(model_path, model_license, confirm_model_license)
            if _model_available():
                selected = "rembg"
            else:
                decisions.append("Configured model was not used because optional local inference packages are absent")
                selected = "mask" if mask_asset is not None else "colorkey" if key is not None else "auto"
        else:
            selected = "mask" if mask_asset is not None else "colorkey" if key is not None else "auto"
    if selected == "auto":
        raise ValueError("No usable alpha/local model/mask/color key; supply a licensed mask or an explicit --key")
    if selected == "alpha":
        if not usable_alpha:
            raise ValueError("The source is fully opaque; an alpha channel alone does not establish a cutout")
        mask = original_alpha.copy()
    elif selected == "mask":
        if not mask_asset:
            raise ValueError("Mask method requires --mask-asset referencing a licensed manifest mask")
        mask_record, mask_path = require_asset(loaded, mask_asset, kind="mask")
        mask_image, mask_info = _image(_verified_bytes(mask_path, mask_record["sha256"]), color=False)
        if mask_image.size != image.size:
            raise ValueError("Supplied mask must match the source's EXIF-oriented dimensions; it is never silently stretched")
        coverage = np.asarray(mask_image.convert("L"), np.float32)*np.asarray(mask_image.getchannel("A"), np.float32)/255
        mask = Image.fromarray(np.uint8(np.rint(coverage)), "L")
        mask_record = {"record": mask_record, "image": mask_info}
    elif selected == "colorkey":
        mask = color_key(image, key, key_tolerance, key_softness)
        decisions.append("Color key is an explicit fallback; inspect spill and transparent edges on the supplied preview")
    else:
        model = model or _model_configuration(model_path, model_license, confirm_model_license)
        mask, model_metadata = _model_mask(image, model)
    if selected != "alpha":
        coverage = np.asarray(mask, np.float32)*np.asarray(original_alpha, np.float32)/255
        mask = Image.fromarray(np.uint8(np.rint(coverage)), "L")
    source_mask_stats = _alpha_statistics(mask)
    mask = clean_mask(mask, erode_px=erode_px, choke_px=choke_px, feather_px=feather_px)
    cleaned = _alpha_statistics(mask)
    if not cleaned["nonzero_pixels"]:
        raise ValueError("Edge cleanup leaves an empty subject; supply a better matte or revise source resolution")
    padding = math.ceil(shadow_blur_px*3+max(abs(v) for v in offset)+feather_px+erode_px+choke_px+3)
    size = image.width+2*padding, image.height+2*padding
    matte = Image.new("L", size); matte.paste(mask, (padding, padding))
    cutout = Image.new("RGBA", size); image.putalpha(mask); cutout.alpha_composite(image, (padding, padding))
    shifted = matte.filter(ImageFilter.GaussianBlur(shadow_blur_px)).transform(size, Image.Transform.AFFINE,
              (1, 0, -offset[0], 0, 1, -offset[1]), Image.Resampling.BICUBIC, fillcolor=0)
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    shadow.putalpha(Image.fromarray(np.uint8(np.rint(np.asarray(shifted, np.float32)*shadow_opacity)), "L"))
    scale = min(1, 700/size[0], 700/size[1]); tile_size = max(1, round(size[0]*scale)), max(1, round(size[1]*scale))
    preview = Image.new("RGB", (tile_size[0]*2, tile_size[1]))
    for index, color in enumerate(("#eeeeee", "#171717")):
        tile = Image.new("RGBA", size, color); tile.alpha_composite(shadow); tile.alpha_composite(cutout)
        preview.paste(tile.convert("RGB").resize(tile_size, Image.Resampling.LANCZOS), (tile_size[0]*index, 0))
    parameters = {"method_requested": method, "method_used": selected, "key": key,
                  "key_tolerance": key_tolerance, "key_softness": key_softness, "erode_px": erode_px,
                  "choke_px": choke_px, "feather_px": feather_px, "shadow_blur_px": shadow_blur_px,
                  "shadow_offset": offset, "shadow_opacity": shadow_opacity}
    report = {"schema": SCHEMA, "asset_id": asset_id, "manifest_sha256": loaded["sha256"],
              "source": deepcopy(record), "source_image": image_info, "mask_source": mask_record,
              "model": model if selected == "rembg" else None, "model_execution": model_metadata,
              "parameters": parameters, "selection_notes": decisions,
              "geometry": {"source_origin": [padding, padding], "padding_px": padding,
                           "source_size": list(image.size), "output_size": list(size)},
              "alpha": {"source": stats, "before_cleanup": source_mask_stats, "after_cleanup": cleaned},
              "preview": {"backgrounds": ["#eeeeee", "#171717"], "scale": scale, "size": list(preview.size)},
              "tools": {"python": sys.version.split()[0], "pillow": PIL.__version__, "numpy": np.__version__},
              "rights_scope": "Checks documented declarations and hashes; does not independently establish ownership or visual originality.",
              "outputs": {}}
    # Revalidate inputs before publishing the complete output directory.
    require_asset(loaded, asset_id)
    if selected == "mask": require_asset(loaded, mask_asset, kind="mask")
    if selected == "rembg":
        _verified_bytes(Path(model["path"]), model["sha256"])
        _verified_bytes(Path(model["license_path"]), model["license_sha256"])
    out.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".cutout-stage-", dir=out.parent))
    try:
        for name, artifact in (("cutout.png", cutout), ("mask.png", matte), ("shadow.png", shadow), ("preview.png", preview)):
            artifact.save(stage/name, format="PNG", compress_level=6)
            report["outputs"][name] = {"sha256": sha256((stage/name).read_bytes()), "size_bytes": (stage/name).stat().st_size,
                                       "dimensions": list(artifact.size), "mode": artifact.mode}
        (stage/"provenance.json").write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+"\n", encoding="utf-8")
        if out.is_symlink() or out.exists() and (not out.is_dir() or any(out.iterdir())):
            raise ValueError("Output directory changed during processing; existing files are preserved")
        if out.exists(): out.rmdir()  # Only the checked empty directory is replaced.
        os.replace(stage, out)
    finally:
        if stage.exists(): shutil.rmtree(stage)
    return report


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--_local-model-worker":
        if len(argv) not in (4,5): raise ValueError("Internal worker needs source/model/output paths and optional local architecture")
        print(json.dumps(_local_worker(*argv[1:])))
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True); parser.add_argument("--asset", required=True); parser.add_argument("--out", required=True)
    parser.add_argument("--method", choices=METHODS, default="auto"); parser.add_argument("--mask-asset"); parser.add_argument("--key")
    parser.add_argument("--key-tolerance", type=float, default=.1); parser.add_argument("--key-softness", type=float, default=.05)
    parser.add_argument("--erode-px", type=int, default=0); parser.add_argument("--choke-px", type=int, default=1); parser.add_argument("--feather-px", type=float, default=.5)
    parser.add_argument("--shadow-blur-px", type=float, default=8); parser.add_argument("--shadow-offset", type=float, nargs=2, default=(6, 8))
    parser.add_argument("--shadow-opacity", type=float, default=.25); parser.add_argument("--model", dest="model_path"); parser.add_argument("--model-license"); parser.add_argument("--confirm-model-license", action="store_true")
    parser.add_argument("--mode",choices=("clean","torn_paper","selective_color","split25d","roto_video","puppet_parts"))
    parser.add_argument("--look-profile"); parser.add_argument("--look-chapter")
    parser.add_argument("--collage-options",help="Local JSON object containing explicit studio options")
    args = vars(parser.parse_args(argv)); manifest, asset, out = args.pop("manifest"), args.pop("asset"), args.pop("out")
    if args.get("collage_options"):
        args["collage_options"] = json.loads(Path(args["collage_options"]).read_text(encoding="utf-8"))
    report = prepare_cutout(manifest, asset, out, **args)
    print(json.dumps({"status": "prepared", "method": report["parameters"].get("method_used",report["parameters"].get("method_requested")), "output": str(Path(out).absolute()),
                      "provenance": str(Path(out).absolute()/"provenance.json")}, indent=2))
    return 0


if __name__ == "__main__":
    try: raise SystemExit(main())
    except (ValueError, OSError, ImportError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}), file=sys.stderr)
        raise SystemExit(2)
