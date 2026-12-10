"""Check the actual 30 fps Aster Relay export using local FFmpeg only."""
from __future__ import annotations

from fractions import Fraction
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SCRIPTS = Path(__file__).resolve().parents[2] / "skills/direct-mental-world-motion/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from asset_manifest import file_sha256
from audit_motion import _decode_log, _geometry
from extract_review_evidence import validate_decode
from media_tools import parse_ffmpeg_info, resolve_tool, tool_command

AUDIO_BLOCK = re.compile(
    r"\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s+.*?\bchannels:\s*(\d+).*?"
    r"\brate:\s*(\d+)\s+nb_samples:\s*(\d+)\b")
SIZE, FPS, RATE = (1920, 1080), 30, 48000


def _audio_clock(log, count):
    """Check the pre-meter PCM clock, including the final AAC block padding."""
    samples = blocks = 0
    for line in log.splitlines():
        if "ashowinfo@source" not in line or "nb_samples:" not in line:
            continue
        match = AUDIO_BLOCK.search(line)
        if not match:
            raise ValueError("Cannot measure decoded audio blocks")
        index, pts, channels, rate, length = map(int, match.groups())
        if (channels, rate) != (2, RATE):
            raise ValueError("Expected 48 kHz stereo AAC")
        if index != blocks or pts != samples or length <= 0:
            raise ValueError("Discontinuous audio clock or nonzero audio start")
        samples += length
        blocks += 1
    if not blocks or abs(samples - count * RATE // FPS) > RATE // FPS:
        raise ValueError("Decoded sound and picture differ by over a frame")
    return samples


def _levels(log):
    # Report the input measured on the actual mux. The filter output goes to
    # the null sink and its normalized readings never count toward acceptance.
    reports = re.findall(r'\{\s*"input_i"\s*:[^{}]*\}', log)
    if len(reports) != 1:
        raise ValueError("Expected one loudness measurement")
    raw = json.loads(reports[0])
    values = dict(integrated_lufs=float(raw["input_i"]), true_peak_dbtp=float(raw["input_tp"]),
                  range_lu=float(raw["input_lra"]), threshold_lufs=float(raw["input_thresh"]))
    if (not all(math.isfinite(value) for value in values.values())
            or abs(values["integrated_lufs"] + 14) > .5 or values["true_peak_dbtp"] > -1):
        raise ValueError(f"Check muxed loudness and true peak {values}")
    return values


def movie_report(movie, count, *, ffmpeg=None):
    """Decode and verify native geometry, frame times, audio extent and loudness."""
    movie = Path(movie).resolve(strict=True)
    if type(count) is not int or count <= 0:
        raise ValueError("Expected a positive whole frame count")
    original = file_sha256(movie)
    common = tool_command(resolve_tool("ffmpeg", ffmpeg, required=True), [
        "-hide_banner", "-nostdin", "-nostats", "-loglevel", "info", "-xerror", "-err_detect", "explode",
        "-threads", "1", "-filter_threads", "1", "-copyts", "-noautorotate",
        "-protocol_whitelist", "file,pipe", "-i", movie])

    def decode(path, args):
        command = [*common, *args, "-f", "null", "-"]
        with path.open("wb") as stream:
            status = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=stream, timeout=300)
        output = path.read_text(encoding="utf-8", errors="replace")
        if status.returncode:
            raise ValueError("Cannot decode the movie's picture and sound. " + output[-800:])
        return output

    # Separate decodes keep the video and audio filters from interleaving
    # their partial log lines, even when FFmpeg uses one thread per filter.
    with tempfile.TemporaryDirectory(prefix="collage-meter-") as directory:
        log_path = Path(directory) / "video.log"
        log = decode(log_path, ["-map", "0:v:0", "-vf", "showinfo@decoded=checksum=0",
                                "-fps_mode", "passthrough"])
        streams = parse_ffmpeg_info(log)["streams"]
        video = [s for s in streams if s["codec_type"] == "video"]
        sound = [s for s in streams if s["codec_type"] == "audio"]
        if _geometry({"streams": video}) != SIZE:
            raise ValueError("Unexpected native video geometry")
        if len(sound) != 1 or sound[0]["codec_name"] != "aac" or sound[0]["sample_rate"] != RATE:
            raise ValueError("Expected one 48 kHz stereo AAC stream")
        frames, time_base, rate = _decode_log(log_path, SIZE)
        validate_decode(frames, [], [], count, Fraction(FPS), time_base, rate)
        audio_log = decode(Path(directory) / "audio.log", [
            "-map", "0:a:0", "-af", "ashowinfo@source,loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json"])
    if frames[0]["pts"] != 0:
        raise ValueError("Picture must start at the timeline origin")
    samples = _audio_clock(audio_log, count)
    levels = _levels(audio_log)
    if file_sha256(movie) != original:
        raise ValueError("Movie changed during measurement")
    return {"sha256": original, "bytes": movie.stat().st_size, "frames": len(frames),
            "fps": FPS, "video_codec": video[0]["codec_name"], "resolution": list(SIZE),
            "audio": "AAC stereo 48 kHz", "encoded_audio": levels, "listening_review": "pending",
            "verification": {"method": "FFmpeg sequential decode and loudnorm input measurements",
                             "video_time_base": str(time_base), "decoded_samples_per_channel": samples,
                             "audio_tail_samples": samples - count * RATE // FPS}}
