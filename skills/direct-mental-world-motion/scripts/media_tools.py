"""Local executable discovery and honest, portable media measurement.

No downloads, shell commands, or optional Python packages are used. FFprobe is
preferred; an absent FFprobe permits exact PCM-WAV measurement or explicitly
rounded FFmpeg metadata. Video metadata never substitutes for decoded-frame QA.
"""
from __future__ import annotations

from fractions import Fraction
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any, Mapping, Sequence
import wave


class MediaProbeError(ValueError):
    def __init__(self, code: str, message: str, **context: Any):
        super().__init__(message)
        self.code, self.context = code, context


def resolve_tool(name: str, explicit: str | os.PathLike | None = None, *,
                 required: bool = False, environ: Mapping[str, str] | None = None) -> str | None:
    """Resolve an explicit path, NAME_PATH, NAME, then PATH; never use a shell.

    A configured but invalid executable is an error, not permission to silently
    select a different binary. Batch shims require shell parsing and are rejected:
    supply the native executable behind the shim, including its full path.
    """
    env = os.environ if environ is None else environ
    configured = explicit if explicit is not None else env.get(name.upper() + "_PATH") or env.get(name.upper())
    candidate = str(configured) if configured is not None else name
    if not candidate.strip() or "\0" in candidate:
        raise MediaProbeError("invalid_tool_path", f"{name}: executable path must be nonempty and contain no NUL.")
    candidate = os.path.expanduser(candidate)
    if candidate.lower().endswith((".bat", ".cmd")):
        raise MediaProbeError("batch_shim_unsupported", f"{name}: .bat/.cmd shims are not executed. Supply the native .exe path with --{name} or {name.upper()}_PATH.")
    found = shutil.which(candidate, path=env.get("PATH", os.defpath))
    if found and found.lower().endswith((".bat", ".cmd")):
        raise MediaProbeError("batch_shim_unsupported", f"{name}: PATH resolves to a batch shim. Supply the native .exe path with --{name} or {name.upper()}_PATH.")
    if found:
        return str(found)
    if configured is not None or required:
        raise MediaProbeError("tool_not_found", f"{name}: executable not found or not executable: {candidate}")
    return None


def tool_command(executable: str | os.PathLike, args: Sequence[Any]) -> list[str]:
    """Keep paths with spaces in one argv element; reject shell-only launchers."""
    executable = str(executable)
    if not executable or "\0" in executable:
        raise MediaProbeError("invalid_tool_path", "An executable path is required.")
    if executable.lower().endswith((".bat", ".cmd")):
        raise MediaProbeError("batch_shim_unsupported", "Use the native .exe behind the .bat/.cmd shim; shell execution is intentionally disabled.")
    return [executable, *map(str, args)]


def run_probe(command: list[str], timeout: float = 30) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, check=False, shell=False)
    except FileNotFoundError as exc:
        raise MediaProbeError("tool_not_found", f"Media executable disappeared: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaProbeError("measurement_timeout", f"Media probe did not finish within {timeout:g} seconds.") from exc
    except OSError as exc:
        raise MediaProbeError("measurement_failed", f"Could not run media executable: {exc}") from exc


def _duration_from_ffprobe(metadata: dict, stream: dict) -> tuple[Fraction, str, str]:
    if stream.get("duration_ts") is not None and stream.get("time_base"):
        try:
            result = Fraction(str(stream["duration_ts"])) * Fraction(str(stream["time_base"]))
            if result > 0:
                return result, "audio_stream.duration_ts * audio_stream.time_base", "stream_time_base"
        except (ValueError, TypeError, ZeroDivisionError):
            pass
    for candidate, label in ((stream.get("duration"), "audio_stream.duration"),
                             (metadata.get("format", {}).get("duration"), "container.duration_fallback")):
        try:
            result = Fraction(str(candidate))
            if result > 0:
                return result, label, "reported_decimal"
        except (ValueError, TypeError, ZeroDivisionError):
            continue
    raise MediaProbeError("no_audio_duration", "FFprobe returned no usable positive duration.")


def _pcm_wave(path: Path) -> tuple[Fraction, dict] | None:
    """Measure supported WAVs and verify their actual PCM payload, not just header."""
    with path.open("rb") as handle:
        header = handle.read(12)
    if len(header) < 12 or header[:4] not in {b"RIFF", b"RF64", b"RIFX"} or header[8:12] != b"WAVE":
        return None
    try:
        with wave.open(str(path), "rb") as audio:
            rate, declared = audio.getframerate(), audio.getnframes()
            channels, width = audio.getnchannels(), audio.getsampwidth()
            if rate <= 0 or declared <= 0 or channels <= 0 or width <= 0:
                raise MediaProbeError("invalid_wav", "PCM WAV must contain a positive sample rate and nonempty audio frames.")
            # Python 3.15 also accepts IEEE float WAV. Do not mislabel it as PCM.
            fmt = audio.getformat() if hasattr(audio, "getformat") else 1
            if fmt not in (1, 65534):
                return None
            frame_bytes, count = channels * width, 0
            while True:
                block = audio.readframes(65536)
                if not block:
                    break
                if len(block) % frame_bytes:
                    raise MediaProbeError("invalid_wav", "PCM WAV ends inside an audio sample frame.")
                count += len(block) // frame_bytes
            if count != declared:
                raise MediaProbeError("invalid_wav", f"PCM WAV header declares {declared} frames but only {count} were readable.")
    except (EOFError, RuntimeError) as exc:
        raise MediaProbeError("invalid_wav", "Malformed or truncated WAV header or PCM payload.") from exc
    except wave.Error as exc:
        # Compressed WAV/RF64/older-Python extensible headers need FFmpeg. These
        # are unsupported formats here, not permission to call them sample-exact.
        if "unknown format" in str(exc) or "file does not start with RIFF" in str(exc):
            return None
        raise MediaProbeError("invalid_wav", f"Unreadable WAV: {exc}") from exc
    return Fraction(count, rate), {
        "tool": "python.wave", "duration_source": "pcm_sample_count / sample_rate",
        "precision": "sample_exact", "sample_count": count, "sample_rate": rate,
        "channels": channels, "sample_width_bytes": width,
        "codec_name": "pcm_u8" if width == 1 else f"pcm_s{8 * width}le",
        "payload_verified": True, "fallback_reason": "ffprobe unavailable",
    }


DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)")
STREAM_RE = re.compile(r"^\s*Stream #0:[^\n]*", re.MULTILINE)


def parse_ffmpeg_info(stderr: str) -> dict:
    """Parse input metadata; leave rounded rates/counts explicitly provisional."""
    start = re.search(r"^Input #0,", stderr, re.MULTILINE)
    if not start:
        raise MediaProbeError("measurement_failed", "FFmpeg did not identify a readable input.", detail=stderr[-800:])
    text = stderr[start.start():]
    next_input = re.search(r"^(?:Input #[1-9]\d*|Output #)", text, re.MULTILINE)
    if next_input:
        text = text[:next_input.start()]
    duration_match = DURATION_RE.search(text)
    duration, resolution = None, None
    if duration_match:
        hours, minutes, seconds = duration_match.groups()
        if int(minutes) >= 60 or Fraction(seconds) >= 60:
            raise MediaProbeError("measurement_failed", "FFmpeg returned invalid container duration fields.")
        duration = 3600 * int(hours) + 60 * int(minutes) + Fraction(seconds)
        places = len(seconds.partition(".")[2])
        resolution = Fraction(1, 10 ** places)
    streams = []
    matches = list(STREAM_RE.finditer(text))
    for index, match in enumerate(matches):
        line = match.group()
        block = text[match.start():matches[index + 1].start() if index + 1 < len(matches) else len(text)]
        if ": Audio:" in line:
            codec = re.search(r"Audio:\s*([^\s,(]+)", line)
            rate = re.search(r"\b(\d+)\s+Hz\b", line)
            streams.append({"codec_type": "audio", "codec_name": codec.group(1) if codec else None,
                            "sample_rate": int(rate.group(1)) if rate else None, "header": line.strip()})
        elif ": Video:" in line:
            codec = re.search(r"Video:\s*([^\s,(]+)", line)
            dimensions = re.search(r"(?<![\w])([1-9]\d*)x([1-9]\d*)(?![\w])", line)
            if not dimensions:
                raise MediaProbeError("no_video_dimensions", "FFmpeg returned no readable dimensions for its video stream.")
            sar = re.search(r"\bSAR\s+(\d+):(\d+)", line)
            fps = re.search(r"(?:,|\s)(\d+(?:\.\d+)?(?:/\d+)?)\s+fps\b", line)
            rotations = re.findall(r"rotation of\s+([+-]?\d+(?:\.\d+)?)\s+degrees", block)
            rotations += re.findall(r"^\s*rotate\s*:\s*([+-]?\d+(?:\.\d+)?)\s*$", block, re.MULTILINE)
            streams.append({"codec_type": "video", "codec_name": codec.group(1) if codec else None,
                            "width": int(dimensions.group(1)), "height": int(dimensions.group(2)),
                            "sample_aspect_ratio": ":".join(sar.groups()) if sar else "N/A",
                            "reported_fps_hint": fps.group(1) if fps else None,
                            "side_data_list": [{"rotation": float(r)} for r in rotations],
                            "header": line.strip()})
    return {"streams": streams, "duration": duration, "duration_resolution": resolution, "stderr": stderr}


def ffmpeg_info(path: Path, ffmpeg: str) -> tuple[dict, list[str]]:
    command = tool_command(ffmpeg, ["-hide_banner", "-nostdin", "-i", path])
    result = run_probe(command)
    # An input-only invocation normally returns 1: 'At least one output file
    # must be specified'. Require parseable input metadata, never exit code alone.
    if result.returncode not in (0, 1):
        raise MediaProbeError("measurement_failed", "FFmpeg metadata probe failed.", detail=result.stderr[-800:])
    return parse_ffmpeg_info(result.stderr), command


def probe_audio(path: Path, *, ffmpeg: str | None = None,
                ffprobe: str | None = None) -> tuple[Fraction, dict]:
    executable = resolve_tool("ffprobe", ffprobe)
    if executable:
        command = tool_command(executable, ["-v", "error", "-select_streams", "a:0", "-show_entries",
                               "stream=duration,duration_ts,time_base,sample_rate,codec_name:format=duration", "-of", "json", path])
        result = run_probe(command)
        if result.returncode:
            raise MediaProbeError("measurement_failed", "FFprobe could not measure the selected audio.", detail=result.stderr.strip()[:500])
        try:
            metadata = json.loads(result.stdout)
            stream = metadata["streams"][0]
            if not isinstance(stream, dict):
                raise TypeError("not an audio stream object")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise MediaProbeError("no_audio_stream", "The selected file has no readable audio stream.") from exc
        duration, source, precision = _duration_from_ffprobe(metadata, stream)
        return duration, {"tool": "ffprobe", "tool_path": executable, "command": command,
                          "duration_source": source, "precision": precision,
                          "sample_rate": stream.get("sample_rate"), "codec_name": stream.get("codec_name")}
    measured = _pcm_wave(path)
    if measured is not None:
        return measured
    executable = resolve_tool("ffmpeg", ffmpeg)
    if not executable:
        raise MediaProbeError("measurement_tools_unavailable", "No FFprobe or FFmpeg is available and this file is not a supported PCM WAV. Supply a PCM WAV or a native FFmpeg executable path.")
    info, command = ffmpeg_info(path, executable)
    streams = [stream for stream in info["streams"] if stream["codec_type"] == "audio"]
    if not streams:
        raise MediaProbeError("no_audio_stream", "FFmpeg found no readable audio stream.")
    if info["duration"] is None or info["duration"] <= 0:
        raise MediaProbeError("no_audio_duration", "FFmpeg returned no usable positive container duration. Decode narration to PCM WAV and measure that master.")
    stream = streams[0]
    return info["duration"], {
        "tool": "ffmpeg", "tool_path": executable, "command": command,
        "duration_source": "container.duration_from_ffmpeg_stderr", "precision": "container_rounded",
        "duration_resolution_seconds": float(info["duration_resolution"]),
        "sample_rate": stream["sample_rate"], "codec_name": stream["codec_name"],
        "fallback_reason": "ffprobe unavailable; Python wave cannot measure this format",
        "notice": "Container duration is rounded and may include codec padding or other streams. It is not sample-exact narration timing. For a final exact frame/shot budget, decode the authored narration to PCM WAV and remeasure.",
    }


def probe_video_metadata(path: Path, *, ffmpeg: str | None = None,
                         ffprobe: str | None = None) -> tuple[dict, list[str]]:
    executable = resolve_tool("ffprobe", ffprobe)
    if executable:
        command = tool_command(executable, ["-v", "error", "-select_streams", "v:0", "-show_streams", "-show_format", "-of", "json", path])
        result = run_probe(command)
        if result.returncode:
            raise MediaProbeError("measurement_failed", "FFprobe could not read video metadata.", detail=result.stderr[-800:])
        try:
            data = json.loads(result.stdout)
        except ValueError as exc:
            raise MediaProbeError("measurement_failed", "FFprobe returned invalid JSON.") from exc
        data["measurement"] = {"tool": "ffprobe", "tool_path": executable, "command": command}
        return data, command
    executable = resolve_tool("ffmpeg", ffmpeg, required=True)
    info, command = ffmpeg_info(path, executable)
    streams = [stream for stream in info["streams"] if stream["codec_type"] == "video"]
    return {"streams": streams[:1],
            "format": {"duration_fraction": str(info["duration"]) if info["duration"] is not None else None},
            "measurement": {"tool": "ffmpeg", "tool_path": executable, "command": command,
                            "method": "ffmpeg_input_metadata", "precision": "header_metadata_only",
                            "fallback_reason": "ffprobe unavailable",
                            "notice": "Rate hints and container duration are rounded. Exact FPS, frame count, dimensions, SAR and PTS correspondence must be checked during full sequential decode."},
            "stderr": info["stderr"]}, command
