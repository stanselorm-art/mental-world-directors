#!/usr/bin/env python3
"""Plan, re-encode and verify a frame-exact local edit without changing its source.

Original implementation informed by kajisho5/ffmpeg-skill's MIT workflow;
see SOURCE_NOTES.md. Supports CFR, square-pixel, unrotated masters. Captions
are supplied ASS artwork on the edited output clock, with explicit font files.
No download, shell evaluation, stream-copy cut or implicit font is used.
"""
from __future__ import annotations

import argparse
import base64
from fractions import Fraction
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from PIL import ImageFont

from extract_review_evidence import CONFIG_RE, FRAME_RE, SAR_RE, SIZE_RE, digest, validate_decode
from media_tools import parse_ffmpeg_info, resolve_tool, run_probe, tool_command
from mix_audio import AudioMixError, parse_ebur128

SCHEMA = "documentary-edit-contract/1"
ENCODE = {"video_codec": "libx264", "profile": "high", "pixel_format": "yuv420p",
          "crf": 16, "audio_codec": "aac", "audio_bitrate": "320k", "color": "bt709"}


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def local_file(path):
    path = Path(path).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("Expected an existing local file")
    return path


def identity(path):
    path = local_file(path)
    return {"path": str(path), "sha256": digest(path), "bytes": path.stat().st_size}


def verify_identity(item):
    path = local_file(item["path"])
    if digest(path) != item["sha256"] or path.stat().st_size != item["bytes"]:
        raise ValueError(f"Source changed after planning: {path.name}")
    return path


def require_caption_fonts(ass, fonts):
    if not fonts:
        raise ValueError("Caption font directory contains no TTF/OTF files")
    families = {ImageFont.truetype(str(path), 24).getname()[0].casefold() for path in fonts}
    text = ass.read_text(encoding="utf-8-sig")
    if re.search(r"^\[(?:Fonts|Graphics)\]", text, re.MULTILINE | re.IGNORECASE):
        raise ValueError("Embedded ASS attachments are unsupported; supply explicit font files")
    styles, fields, in_styles = [], None, False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("["):
            in_styles = line.casefold() in {"[v4+ styles]", "[v4 styles]"}
            fields = None
        elif in_styles and line.casefold().startswith("format:"):
            fields = [value.strip().casefold() for value in line.split(":", 1)[1].split(",")]
        elif in_styles and line.casefold().startswith("style:"):
            values = [value.strip() for value in line.split(":", 1)[1].split(",")]
            if fields is None or "fontname" not in fields or len(values) != len(fields):
                raise ValueError("ASS styles need an explicit valid Format with Fontname")
            styles.append(values[fields.index("fontname")].casefold())
    inline = {value.strip().casefold() for value in re.findall(r"\\fn([^\\}]+)", text)}
    if not styles or not set(styles).union(inline) <= families:
        raise ValueError("Every ASS font family, including inline overrides, needs an explicit matching font file")


def caption_assets(ass, font_dir):
    if ass is None:
        if font_dir is not None:
            raise ValueError("A font directory without captions is not an edit")
        return None
    ass = local_file(ass)
    if ass.suffix.lower() != ".ass" or font_dir is None:
        raise ValueError("Burned captions require an ASS file and an explicit local font directory")
    fonts = sorted(p for p in Path(font_dir).resolve(strict=True).iterdir()
                   if p.is_file() and p.suffix.lower() in {".ttf", ".otf"})
    require_caption_fonts(ass, fonts)
    return {"ass": identity(ass), "fonts": [identity(path) for path in fonts],
            "clock": "output_zero", "style_source": "supplied_ASS; no implicit restyling",
            "glyph_and_safe_area_review": "required_on_decoded_output"}


def create_contract(source, *, start_frame, end_frame, fps, captions=None, fonts_dir=None):
    if type(start_frame) is not int or type(end_frame) is not int or not 0 <= start_frame < end_frame:
        raise ValueError("Frame bounds must be integers with 0 <= start < end (end exclusive)")
    try:
        rate = Fraction(str(fps))
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError("FPS must be a finite positive rational") from error
    if not 1 <= rate <= 120 or rate.denominator > 100000:
        raise ValueError("FPS must be a positive rational from 1 to 120")
    return {"schema": SCHEMA, "source": identity(source), "fps": str(rate),
            "cut": {"start_frame": start_frame, "end_frame": end_frame, "end_exclusive": True},
            "captions": caption_assets(captions, fonts_dir), "encode": dict(ENCODE),
            "operations": ["decode_exact_cut", "reset_clock", "burn_supplied_captions_if_present", "encode", "verify"],
            "verification": {"full_decode": True, "frame_count": True, "constant_cadence": True,
                             "endpoint_stills": True, "encoded_loudness": True,
                             "visual_review": "unverified", "listening_review": "unverified"}}


def checked_contract(contract):
    if not isinstance(contract, dict) or contract.get("schema") != SCHEMA:
        raise ValueError("Unsupported edit contract")
    if contract.get("encode") != ENCODE or contract.get("cut", {}).get("end_exclusive") is not True:
        raise ValueError("Unsupported encoding policy or cut convention")
    cut = contract["cut"]
    cap = contract.get("captions")
    if cap:
        if cap.get("clock") != "output_zero":
            raise ValueError("Captions must use the edited output clock")
        ass = verify_identity(cap["ass"])
        fonts = [verify_identity(font) for font in cap["fonts"]]
        require_caption_fonts(ass, fonts)
    verify_identity(contract["source"])
    if type(cut.get("start_frame")) is not int or type(cut.get("end_frame")) is not int:
        raise ValueError("Integer frame bounds required")
    try:
        rate = Fraction(contract["fps"])
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError("FPS must be a finite positive rational") from error
    if not 0 <= cut["start_frame"] < cut["end_frame"] or not 1 <= rate <= 120:
        raise ValueError("Invalid cut or frame rate")
    return rate


def run(binary, args, log, *, cwd=None, timeout=3600):
    command = tool_command(binary, ["-hide_banner", "-nostdin", "-nostats", "-xerror", "-filter_threads", "1", *args])
    with Path(log).open("w", encoding="utf-8") as handle:
        subprocess.run(command, cwd=cwd, stdout=subprocess.DEVNULL, stderr=handle,
                       timeout=timeout, check=True, shell=False)
    return command


def decode(binary, source, log, fps):
    run(binary, ["-copyts", "-noautorotate", "-protocol_whitelist", "file,pipe", "-i", source,
                 "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", "showinfo@decoded=checksum=0",
                 "-fps_mode", "passthrough", "-f", "null", "-"], log)
    frames, time_base, observed_rate, size = [], None, None, None
    for line in Path(log).read_text(encoding="utf-8", errors="replace").splitlines():
        if "showinfo@decoded" not in line:
            continue
        config = CONFIG_RE.search(line)
        if config:
            current = tuple(Fraction(value) for value in config.groups())
            if time_base is not None and current != (time_base, observed_rate):
                raise ValueError("Variable decode clock is unsupported")
            time_base, observed_rate = current
        frame = FRAME_RE.search(line)
        if frame:
            dimensions, sar = SIZE_RE.search(line), SAR_RE.search(line)
            if dimensions is None or sar is None or sar.groups() not in {("1", "1"), ("0", "1")}:
                raise ValueError("Missing dimensions or non-square pixels")
            current_size = tuple(map(int, dimensions.groups()))
            if size is not None and current_size != size:
                raise ValueError("Changing frame dimensions are unsupported")
            size = current_size
            frames.append({"n": int(frame.group(1)), "pts": int(frame.group(2))})
    if not frames or time_base is None or observed_rate is None:
        raise ValueError("Full decode returned no complete frame-clock evidence")
    validate_decode(frames, [], [], len(frames), fps, time_base, observed_rate)
    if abs(frames[0]["pts"] * time_base) > min(time_base, Fraction(1, 2) / fps):
        raise ValueError("Edit input must start at PTS zero; normalize a copy explicitly first")
    return {"frames": len(frames), "fps": str(fps), "width": size[0], "height": size[1],
            "first_pts": frames[0]["pts"], "last_pts": frames[-1]["pts"], "time_base": str(time_base),
            "full_decode": True, "constant_cadence": True}


def extract_still(binary, source, frame, destination, log):
    run(binary, ["-noautorotate", "-protocol_whitelist", "file,pipe", "-i", source,
                 "-vf", f"select=eq(n\\,{frame})", "-fps_mode", "passthrough", "-frames:v", "1",
                 "-update", "1", "-threads", "1", destination], log)
    if not destination.is_file():
        raise ValueError("Endpoint extraction produced no image")


def review_html(report, stills, destination):
    images = "".join("<figure><img alt='" + html.escape(label, quote=True) + "' src='data:image/png;base64," +
                     base64.b64encode(path.read_bytes()).decode("ascii") + "'><figcaption>" + html.escape(label) +
                     "</figcaption></figure>" for label, path in stills)
    destination.write_text("<!doctype html><html lang='en'><meta charset='utf-8'><title>Edit review</title>"
        "<style>body{font:16px system-ui;margin:2rem;max-width:90rem}section{display:grid;grid-template-columns:"
        "repeat(2,minmax(0,1fr));gap:1rem}figure{margin:0}img{width:100%}pre{white-space:pre-wrap;overflow-wrap:anywhere}"
        "</style><h1>Encoded edit review</h1><p>Technical checks below do not certify appearance or sound. "
        "Inspect the native endpoints, all caption cues and the full film before acceptance.</p><section>" + images +
        "</section><h2>Measured results</h2><pre>" + html.escape(json.dumps(report, indent=2, ensure_ascii=False)) +
        "</pre></html>\n", encoding="utf-8")


def execute(contract, out, *, ffmpeg=None):
    fps = checked_contract(contract)
    binary = resolve_tool("ffmpeg", ffmpeg, required=True)
    source = local_file(contract["source"]["path"])
    out = Path(out).expanduser().absolute()
    if out.exists() or out.is_symlink() or source == out.resolve() or out.resolve() in source.parents:
        raise ValueError("Choose a new output directory that does not contain the input")
    out.mkdir(parents=True)
    write_json(out / "edit_contract.json", contract)
    try:
        probe = run_probe(tool_command(binary, ["-hide_banner", "-nostdin", "-protocol_whitelist", "file,pipe", "-i", source]))
        if probe.returncode not in (0, 1):
            raise ValueError("Local input probe failed")
        (out / "source_probe.log").write_text(probe.stderr, encoding="utf-8")
        info = parse_ffmpeg_info(probe.stderr)
        videos = [s for s in info["streams"] if s["codec_type"] == "video"]
        if not videos or any(abs(d.get("rotation", 0)) > .001 for d in videos[0].get("side_data_list", [])):
            raise ValueError("A video with no display rotation is required")
        if any(token in videos[0].get("header", "").casefold() for token in
               ("bt2020", "smpte2084", "arib-std-b67", "smpte170m", "bt470bg", "smpte240m")):
            raise ValueError("Resolve the source colour transform to SDR BT.709 before editing; relabelling is not a conversion")
        before = decode(binary, source, out / "source_decode.log", fps)
        start, end = contract["cut"]["start_frame"], contract["cut"]["end_frame"]
        if end > before["frames"]:
            raise ValueError("The requested cut exceeds the actual decoded source")
        if before["width"] % 2 or before["height"] % 2:
            raise ValueError("H.264 yuv420p requires even dimensions; recompose explicitly")
        cap = contract.get("captions")
        video_filter = f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS"
        if cap:
            shutil.copyfile(verify_identity(cap["ass"]), out / "captions.ass")
            (out / "fonts").mkdir()
            for index, font in enumerate(cap["fonts"]):
                path = verify_identity(font)
                shutil.copyfile(path, out / "fonts" / f"font_{index}{path.suffix}")
            # Only fixed local filenames enter the filter syntax. Caption timing
            # is output-relative; no implicit timing shift or font style is added.
            video_filter += ",ass=filename=captions.ass:fontsdir=fonts"
        audio = any(s["codec_type"] == "audio" for s in info["streams"])
        arguments = ["-noautorotate", "-protocol_whitelist", "file,pipe", "-i", source,
                     "-map", "0:v:0", "-vf", video_filter, "-fps_mode", "cfr", "-r", str(fps),
                     "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-crf", str(ENCODE["crf"]),
                     "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                     "-movflags", "+faststart", "-threads", "2"]
        if audio:
            arguments += ["-map", "0:a:0", "-af", f"atrim=start={float(Fraction(start, 1)/fps):.12f}:"
                          f"end={float(Fraction(end, 1)/fps):.12f},asetpts=PTS-STARTPTS",
                          "-c:a", "aac", "-b:a", ENCODE["audio_bitrate"]]
        else:
            arguments += ["-an"]
        movie = out / "film.mp4"
        command = run(binary, [*arguments, str(movie)], out / "encode.log", cwd=out)
        after = decode(binary, movie, out / "output_decode.log", fps)
        if after["frames"] != end - start or (after["width"], after["height"]) != (before["width"], before["height"]):
            raise ValueError("Encoded output differs from the planned frame count or dimensions")
        loudness, warnings = None, []
        if audio:
            run(binary, ["-protocol_whitelist", "file,pipe", "-i", movie, "-map", "0:a:0", "-vn",
                         "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"], out / "encoded_audio.log")
            try:
                loudness = parse_ebur128((out / "encoded_audio.log").read_text())
                loudness["target_met"] = abs(loudness["integrated_lufs"] + 14) <= 1 and loudness["true_peak_upper_bound_dbtp"] <= -1
                if not loudness["target_met"]:
                    warnings.append("Encoded audio misses the delivery target; remaster aligned stems and verify again")
            except AudioMixError as error:
                warnings.append(str(error))
        stills = []
        for label, path, frame in (("Source first retained frame", source, start), ("Source last retained frame", source, end-1),
                                   ("Encoded first frame", movie, 0), ("Encoded last frame", movie, end-start-1)):
            index = len(stills)
            destination = out / f"endpoint_{index}.png"
            extract_still(binary, path, frame, destination, out / f"endpoint_{index}.log")
            stills.append((label, destination))
        checked_contract(contract)
        report = {"schema": "documentary-edit-verification/1", "status": "technically_verified",
                  "quality_pass": None, "source": contract["source"], "source_decode": before,
                  "output": identity(movie), "output_decode": after, "encoded_loudness": loudness,
                  "command": command, "warnings": warnings, "source_files_unchanged": True,
                  "visual_review": "unverified", "listening_review": "unverified",
                  "captions": {"burned": bool(cap), "glyph_safe_area_and_timing_review": "unverified" if cap else "not_applicable"}}
        write_json(out / "verification.json", report)
        review_html(report, stills, out / "review.html")
        return report
    except BaseException as error:
        write_json(out / "FAILED.json", {"status": "failed", "error": str(error), "quality_pass": None})
        raise


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="action", required=True)
    plan = commands.add_parser("plan", help="Write a source-bound edit contract; do not render")
    plan.add_argument("source", type=Path)
    plan.add_argument("--out", type=Path, required=True)
    plan.add_argument("--start-frame", type=int, required=True)
    plan.add_argument("--end-frame", type=int, required=True)
    plan.add_argument("--fps", required=True)
    plan.add_argument("--captions", type=Path)
    plan.add_argument("--fonts-dir", type=Path)
    apply = commands.add_parser("apply", help="Execute a verified contract into a new output directory")
    apply.add_argument("contract", type=Path)
    apply.add_argument("--out", type=Path, required=True)
    apply.add_argument("--ffmpeg")
    return root


def main(argv=None):
    args = vars(parser().parse_args(argv))
    action, out = args.pop("action"), args.pop("out")
    try:
        if action == "plan":
            if out.exists() or out.is_symlink():
                raise ValueError("Edit contract already exists; choose a new path")
            data = create_contract(**args)
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("x", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            print(json.dumps({"status": "planned", "contract": str(out)}))
        else:
            data = json.loads(args.pop("contract").read_text(encoding="utf-8"))
            result = execute(data, out, **args)
            print(json.dumps({"status": result["status"], "report": str(out / "verification.json"), "warnings": result["warnings"]}))
        return 0
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "error", "error": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
