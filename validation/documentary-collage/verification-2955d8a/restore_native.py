"""Recover an Aster Relay review selection from one exact local MP4.

The movie and index must match the same entry in identities.json. The export
is atomic and never changes the original evidence. A match concerns bytes,
frame order and timestamps only. It supplies no viewing or listening verdict.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE / "scripts"
if not SCRIPTS.is_dir():
    SCRIPTS = HERE.parents[2] / "skills" / "direct-mental-world-motion" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import extract_review_evidence as evidence
from media_tools import resolve_tool, tool_command


def match(movie, index_file, catalogue):
    identity = evidence.digest(movie)
    matches = [entry for entry in catalogue if entry["movie_sha256"] == identity]
    if len(matches) != 1:
        raise ValueError("Select the exact delivered MP4")
    entry = matches[0]
    if evidence.digest(index_file) != entry["index_sha256"]:
        raise ValueError("This frame index does not belong to the selected movie")
    data = json.loads(index_file.read_text(encoding="utf-8"))
    source, export = data["source"], data["extraction"]
    if (source["video_sha256"] != identity or export["render_sha256"] != identity
            or not export["full_resolution"] or source["total_frames"] != 1804
            or Fraction(source["fps"]) != 30 or (source["width"], source["height"]) != (1920, 1080)
            or len(data["shots"]) != 50 or len(data["boundaries"]) != 49):
        raise ValueError("Unexpected movie, timing or selection")
    numbers = [row["frame"] for row in data["frames"]]
    if (any(type(n) is not int or not 0 <= n < 1804 for n in numbers)
            or numbers != sorted(set(numbers)) or len(numbers) != entry["frame_count"]):
        raise ValueError("Invalid frame sequence")
    required = {state["frame"] for shot in data["shots"] for state in shot["states"]}
    for boundary in data["boundaries"]:
        first, last = boundary["extracted_inclusive_range"]
        required.update(range(first, last + 1))
    required.update(export.get("extra_frames", []))
    if required != set(numbers):
        raise ValueError("Mismatched shot state, transition or extra frame")
    return entry, data["frames"]


def select(rows, frames):
    if frames is None:
        return rows
    numbers = set(frames)
    if not numbers or len(numbers) != len(frames):
        raise ValueError("Request distinct zero-based frames")
    chosen = [row for row in rows if row["frame"] in numbers]
    if len(chosen) != len(numbers):
        raise ValueError("Requested a frame outside the recorded native selection")
    return chosen


def recover(movie, index_file, output, frames=None):
    movie, index_file = movie.resolve(strict=True), index_file.resolve(strict=True)
    catalogue = json.loads((HERE / "identities.json").read_text(encoding="utf-8"))
    entry, all_rows = match(movie, index_file, catalogue)
    rows = select(all_rows, frames)
    numbers = [row["frame"] for row in rows]
    if output.is_symlink() or output.exists():
        raise FileExistsError("Choose a new folder for the recovered frames")
    output = output.absolute()
    output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = resolve_tool("ffmpeg", required=True)
    version = subprocess.run(tool_command(ffmpeg, ["-version"]), check=True,
                             capture_output=True, text=True).stdout.splitlines()[0]
    with TemporaryDirectory(dir=output.parent) as temporary:
        work = Path(temporary)
        # Never execute the paths, commands or filter text stored in a production index.
        filters = ("showinfo@decoded=checksum=0,select='" + evidence.select_expression(numbers)
                   + "',showinfo@selected=checksum=0,scale=1920:1080:flags=lanczos,setsar=1")
        command = tool_command(ffmpeg, [
            "-nostdin", "-hide_banner", "-nostats", "-loglevel", "info", "-xerror",
            "-err_detect", "explode", "-threads", "1", "-filter_threads", "1",
            "-copyts", "-noautorotate", "-protocol_whitelist", "file,pipe",
            "-i", movie, "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", filters,
            "-fps_mode", "passthrough", "-c:v", "png", "-pix_fmt", "rgb24",
            "-threads", "1", "-start_number", "0", "-f", "image2",
            str(work).replace("%", "%%") + "/selected_%08d.png"])
        log = work / "decode.log"
        try:
            decoded, selected, base, fps = evidence.decode_and_extract(command, log, 1804, (1920, 1080))
        except RuntimeError as error:
            # The temporary directory is removed on failure. Keep the diagnostic usable.
            tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-6:] if log.is_file() else []
            message = str(error).split("; see ", 1)[0]
            raise ValueError("\n".join([message, *tail])) from error
        evidence.validate_decode(decoded, selected, numbers, 1804, Fraction(30), base, fps)
        if len(list(work.glob("selected_*.png"))) != len(rows):
            raise ValueError("Incorrect number of pictures")
        result = work / "result"
        (result / "frames").mkdir(parents=True)
        for position, row in enumerate(rows):
            n = row["frame"]
            file = work / f"selected_{position:08d}.png"
            if (row["pts"] != decoded[n]["pts"] or row["bytes"] != file.stat().st_size
                    or evidence.digest(file) != row["sha256"]):
                raise ValueError(f"Frame {n} differs. Check the original FFmpeg build and MP4.")
            with Image.open(file) as image:
                image.load()
                if image.format != "PNG" or image.mode != "RGB" or image.size != (1920, 1080):
                    raise ValueError(f"Frame {n} has unexpected dimensions or format")
            file.rename(result / "frames" / f"frame_{n:06d}.png")
        if (evidence.digest(movie) != entry["movie_sha256"]
                or evidence.digest(index_file) != entry["index_sha256"]):
            raise ValueError("A source changed during recovery")
        report = {**entry, "decoder": version, "decoded_frames": len(decoded),
                  "matched_frames": numbers, "complete_selection": len(rows) == len(all_rows),
                  "visual_approval": None, "listening_approval": None}
        (result / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if output.is_symlink() or output.exists():
            raise FileExistsError(output)
        result.rename(output)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie", type=Path)
    parser.add_argument("index", type=Path, help="gate3-native/native/index.json in the evidence pack")
    parser.add_argument("output", type=Path, help="A new directory")
    parser.add_argument("--frames", type=int, nargs="+", help="Optional subset of native frame numbers")
    options = parser.parse_args()
    try:
        report = recover(options.movie, options.index, options.output, options.frames)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(f'Matched {len(report["matched_frames"])} of {report["frame_count"]} indexed PNGs')
