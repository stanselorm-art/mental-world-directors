#!/usr/bin/env python3
"""Build an offline four-stem film mix and verify its actual PCM/AAC outputs.

Inputs start at timeline sample zero. Event placement belongs to sfx_kit.py.
The delivered stems are processed, pre-master 48 kHz stereo PCM24 files. Their
sum is the floating-point premaster, not the nonlinear loudness-normalized
master. Both summation and the recorded mastering graph are actually replayed.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from typing import Any

import numpy as np

from media_tools import probe_audio, resolve_tool, tool_command

SCHEMA = "mental-world-audio-mix/1"
RATE = 48000
CHANNELS = 2
MAX_SAMPLES = (1 << 63) - 1
VOICE_CHAIN = (
    "highpass=f=80:p=2,afftdn=nr=6:nf=-55:tn=0,"
    "deesser=i=0.2:m=0.4:f=0.5:s=o,"
    "acompressor=threshold=0.12589254:ratio=3:attack=10:release=100:makeup=1,"
    "equalizer=f=300:t=q:w=1:g=-1.5,equalizer=f=3000:t=q:w=0.8:g=1"
)
DUCK_CHAIN = (
    "sidechaincompress=threshold=0.03:ratio=8:attack=15:release=250:"
    "makeup=1:knee=2.82843:link=maximum:detection=rms:level_sc=1:mix=1"
)
SUM_GRAPH = "[0:a:0][1:a:0][2:a:0][3:a:0]amix=inputs=4:duration=longest:dropout_transition=0:normalize=0[out]"
STEMS = ("voice", "music", "sfx", "ambience")


class AudioMixError(ValueError):
    """A failed mix is not a delivery; diagnostics name any preserved work."""


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _number(value, name, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return float(value)


def sample_count(samples=None, duration=None):
    """Require an explicit duration on the 48 kHz sample grid; never round it."""
    if (samples is None) == (duration is None):
        raise ValueError("Supply exactly one of samples or duration")
    if samples is not None:
        if isinstance(samples, bool) or not isinstance(samples, int) or not 0 < samples <= MAX_SAMPLES:
            raise ValueError("samples must be a positive signed 64-bit integer")
        return samples
    if isinstance(duration, bool):
        raise ValueError("duration must be positive exact seconds")
    try:
        seconds = Fraction(str(duration))
    except (ValueError, ZeroDivisionError, TypeError) as exc:
        raise ValueError("duration must be positive decimal or rational seconds") from exc
    count = seconds * RATE
    if not 0 < count <= MAX_SAMPLES or count.denominator != 1:
        raise ValueError("duration must land exactly on a 48 kHz sample; supply --samples for an explicitly chosen picture coverage")
    return count.numerator


def _finish_length(samples):
    return f"aresample={RATE},apad=whole_len={samples},atrim=end_sample={samples},asetpts=N/SR/TB"


def _gain(value):
    return f"volume={value:.9g}dB"


class _Runner:
    def __init__(self, executable, root, duration):
        self.executable, self.root = executable, Path(root)
        self.timeout = max(120, 60 + float(duration) * 8)
        self.commands = []
        (self.root / "logs").mkdir()
        (self.root / "work").mkdir()

    def run(self, arguments, name):
        command = tool_command(self.executable, ["-hide_banner", "-nostdin", "-nostats", "-n", "-xerror", *arguments])
        log = f"logs/{len(self.commands):03d}_{name}.log"
        record = {"argv": command, "cwd": "output_directory", "log": log}
        self.commands.append(record)
        try:
            result = subprocess.run(command, cwd=self.root, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", shell=False,
                                    timeout=self.timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            record["error"] = str(exc)
            (self.root / log).write_text(str(exc), encoding="utf-8")
            raise AudioMixError(f"FFmpeg {name} could not finish: {exc}") from exc
        record["returncode"] = result.returncode
        (self.root / log).write_text(result.stderr + result.stdout, encoding="utf-8")
        if result.returncode:
            raise AudioMixError(f"FFmpeg {name} failed; see {log}: {result.stderr[-1600:]}")
        return result.stderr + result.stdout, log


def _raw_stats(path):
    """Inspect stereo float32 PCM in bounded blocks, including nonfinite checks."""
    path = Path(path)
    length = path.stat().st_size
    if not length or length % (4 * CHANNELS):
        raise AudioMixError("Decoded audio is empty or ends inside a stereo sample frame")
    count, squares, peak = 0, 0.0, 0.0
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536 * 8), b""):
            digest.update(block)
            values = np.frombuffer(block, dtype="<f4")
            if not np.isfinite(values).all():
                raise AudioMixError("Decoded audio contains NaN or infinite samples")
            peak = max(peak, float(np.max(np.abs(values))))
            squares += float(np.sum(values.astype(np.float64) ** 2))
            count += values.size
    return {"sample_count": count // CHANNELS, "sample_rate": RATE, "channels": CHANNELS,
            "duration_seconds": count / (CHANNELS * RATE), "peak_linear": peak,
            "rms_linear": math.sqrt(squares / count), "pcm_sha256": digest.hexdigest(),
            "measurement": "full decoded stereo float32 payload"}


def _wav_layout(path):
    """Read RIFF/RF64 PCM or float WAV without loading an hours-long movie."""
    path = Path(path)
    size = path.stat().st_size
    with path.open("rb") as handle:
        header = handle.read(12)
        if len(header) != 12 or header[:4] not in (b"RIFF", b"RF64") or header[8:] != b"WAVE":
            raise AudioMixError("Expected a RIFF/RF64 WAV output")
        ds64, fmt, payload = None, None, None
        while handle.tell() + 8 <= size:
            chunk, length = struct.unpack("<4sI", handle.read(8))
            start = handle.tell()
            if chunk == b"ds64":
                if length < 28:
                    raise AudioMixError("Malformed RF64 ds64 chunk")
                ds64 = struct.unpack("<QQQI", handle.read(28))
            elif chunk == b"fmt ":
                if length < 16 or length > 65536:
                    raise AudioMixError("Malformed WAV format chunk")
                data = handle.read(length)
                tag, channels, rate, byte_rate, block, bits = struct.unpack("<HHIIHH", data[:16])
                if tag == 65534:
                    if length < 40 or struct.unpack("<H", data[16:18])[0] < 22:
                        raise AudioMixError("Malformed extensible WAV format")
                    guid = data[24:40]
                    if guid[4:] != bytes.fromhex("00001000800000aa00389b71"):
                        raise AudioMixError("Unsupported WAV subformat GUID")
                    tag = struct.unpack("<I", guid[:4])[0]
                if tag not in (1, 3) or bits not in ((8, 16, 24, 32) if tag == 1 else (32, 64)):
                    raise AudioMixError("Unsupported output WAV sample representation")
                if channels <= 0 or rate <= 0 or block != channels * (bits // 8) or byte_rate != rate * block:
                    raise AudioMixError("Inconsistent WAV format fields")
                fmt = {"format_tag": tag, "channels": channels, "sample_rate": rate,
                       "bits_per_sample": bits, "block_align": block}
            elif chunk == b"data":
                if length == 0xffffffff:
                    if ds64 is None:
                        raise AudioMixError("RF64 data has no preceding ds64 length")
                    length = ds64[1]
                payload = (start, length)
                break
            if start + length > size:
                raise AudioMixError("Truncated WAV chunk")
            handle.seek(start + length + (length & 1))
    if fmt is None or payload is None or payload[1] <= 0 or payload[0] + payload[1] > size:
        raise AudioMixError("WAV output has missing or truncated audio data")
    if payload[1] % fmt["block_align"]:
        raise AudioMixError("WAV output ends inside a sample frame")
    return {**fmt, "data_offset": payload[0], "data_bytes": payload[1],
            "sample_count": payload[1] // fmt["block_align"]}


def _values(block, layout):
    bits = layout["bits_per_sample"]
    if layout["format_tag"] == 3:
        return np.frombuffer(block, dtype="<f4" if bits == 32 else "<f8").astype(np.float64)
    if bits == 24:
        raw = np.frombuffer(block, np.uint8).reshape(-1, 3).astype(np.int32)
        integer = raw[:, 0] | (raw[:, 1] << 8) | (raw[:, 2] << 16)
        return ((integer ^ (1 << 23)) - (1 << 23)).astype(np.float64) / (1 << 23)
    if bits == 8:
        return (np.frombuffer(block, np.uint8).astype(np.float64) - 128) / 128
    return np.frombuffer(block, dtype=f"<i{bits // 8}").astype(np.float64) / (1 << (bits - 1))


def wav_stats(path, *, expected_samples=None):
    """Hash and measure every actual PCM sample, not a container duration hint."""
    path = Path(path)
    layout = _wav_layout(path)
    if layout["sample_rate"] != RATE or layout["channels"] != CHANNELS:
        raise AudioMixError("Mix outputs must be 48000 Hz stereo")
    if expected_samples is not None and layout["sample_count"] != expected_samples:
        raise AudioMixError(f"Output has {layout['sample_count']} samples; expected {expected_samples}")
    remaining, digest, peak, squares = layout["data_bytes"], hashlib.sha256(), 0.0, 0.0
    with path.open("rb") as handle:
        handle.seek(layout["data_offset"])
        while remaining:
            block = handle.read(min(remaining, 65536 * layout["block_align"]))
            if not block:
                raise AudioMixError("WAV payload changed or became truncated during validation")
            remaining -= len(block)
            digest.update(block)
            values = _values(block, layout)
            if not np.isfinite(values).all():
                raise AudioMixError("WAV contains NaN or infinite samples")
            peak = max(peak, float(np.max(np.abs(values))))
            squares += float(np.sum(values ** 2))
    return {**layout, "duration_seconds": layout["sample_count"] / RATE,
            "peak_linear": peak, "rms_linear": math.sqrt(squares / (layout["sample_count"] * CHANNELS)),
            "pcm_sha256": digest.hexdigest(), "sha256": file_hash(path),
            "payload_verified": True, "measurement": "full RIFF/RF64 sample payload"}


def parse_loudnorm(log):
    """Return the last complete, finite FFmpeg loudnorm JSON measurement."""
    records = re.findall(r'\{\s*"input_i"\s*:.*?\}', log, flags=re.S)
    if not records:
        raise AudioMixError("FFmpeg did not emit loudnorm JSON")
    result = json.loads(records[-1])
    for key in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"):
        try:
            value = float(result[key])
        except (KeyError, ValueError, TypeError) as exc:
            raise AudioMixError(f"Invalid loudnorm {key} measurement") from exc
        if not math.isfinite(value):
            raise AudioMixError("Audio is silent or too short/quiet for a finite integrated loudness measurement")
    return result


def parse_ebur128(log):
    summary = log.rsplit("Summary:", 1)[-1]
    matches = {
        "integrated_lufs": re.search(r"Integrated loudness:\s+I:\s+(-?(?:\d+(?:\.\d+)?|inf))\s+LUFS", summary),
        "loudness_range_lu": re.search(r"Loudness range:\s+LRA:\s+(\d+(?:\.\d+)?)\s+LU", summary),
        "true_peak_dbtp": re.search(r"True peak:\s+Peak:\s+(-?(?:\d+(?:\.\d+)?|inf))\s+dBFS", summary),
    }
    if any(value is None for value in matches.values()):
        raise AudioMixError("FFmpeg did not return a complete independent ebur128 summary")
    result = {key: float(value.group(1)) for key, value in matches.items()}
    if not all(math.isfinite(value) for value in result.values()):
        raise AudioMixError("Independent ebur128 measurement is nonfinite")
    result.update({"meter": "FFmpeg ebur128 peak=true", "report_resolution_db": 0.1,
                   "true_peak_upper_bound_dbtp": result["true_peak_dbtp"] + 0.05})
    return result


def _ebur(runner, source, name):
    log, path = runner.run(["-i", source, "-map", "0:a:0", "-vn", "-sn", "-dn", "-af",
                            "ebur128=peak=true:framelog=verbose", "-f", "null", "-"], name)
    return {**parse_ebur128(log), "log": path}


def _loudness_pass(measurement):
    return (abs(measurement["integrated_lufs"] + 14) <= 1 and
            measurement["true_peak_upper_bound_dbtp"] <= -1)


def _wav_args(output, *, floating=False):
    return ["-ar", str(RATE), "-ac", str(CHANNELS), "-c:a", "pcm_f32le" if floating else "pcm_s24le",
            "-rf64", "auto", output]


def _raw_input(path):
    return ["-f", "f32le", "-ar", str(RATE), "-ac", str(CHANNELS), "-i", path]


def _sum(runner, destination):
    inputs = [item for name in STEMS for item in ("-i", name + ".wav")]
    runner.run([*inputs, "-filter_complex", SUM_GRAPH, "-map", "[out]",
                *_wav_args(destination, floating=True)], "sum_stems")


def _master_filter(first, ceiling, samples):
    return (
        f"loudnorm=I=-14:LRA=11:TP={ceiling:.3f}:"
        f"measured_I={first['input_i']}:measured_LRA={first['input_lra']}:"
        f"measured_TP={first['input_tp']}:measured_thresh={first['input_thresh']}:"
        f"offset={first['target_offset']}:linear=true:dual_mono=false:print_format=json,"
        + _finish_length(samples)
    )


def _master(runner, samples):
    attempts, ceiling = [], -1.0
    for index in range(1, 5):
        target = f"loudnorm=I=-14:LRA=11:TP={ceiling:.3f}:dual_mono=false:print_format=json"
        first_log, first_path = runner.run(["-i", "mix_premaster.wav", "-af", target, "-f", "null", "-"], f"loudnorm_first_{index}")
        first = parse_loudnorm(first_log)
        chain = _master_filter(first, ceiling, samples)
        candidate, encoded = f"work/master_{index}.wav", f"work/aac_{index}.m4a"
        second_log, second_path = runner.run(["-i", "mix_premaster.wav", "-af", chain,
                                             *_wav_args(candidate)], f"loudnorm_second_{index}")
        second = parse_loudnorm(second_log)
        pcm = wav_stats(runner.root / candidate, expected_samples=samples)
        pcm_measurement = _ebur(runner, candidate, f"pcm_ebur128_{index}")
        runner.run(["-i", candidate, "-map", "0:a:0", "-c:a", "aac", "-b:a", "320k",
                    "-ar", str(RATE), "-ac", str(CHANNELS), "-movflags", "+faststart", encoded], f"aac_encode_{index}")
        aac_measurement = _ebur(runner, encoded, f"aac_ebur128_{index}")
        aac_raw = f"work/aac_check_{index}.f32"
        runner.run(["-i", encoded, "-map", "0:a:0", "-ar", str(RATE), "-ac", str(CHANNELS),
                    "-c:a", "pcm_f32le", "-f", "f32le", aac_raw], f"aac_full_decode_{index}")
        aac_samples = _raw_stats(runner.root / aac_raw)
        (runner.root / aac_raw).unlink()
        if aac_samples["sample_count"] < samples:
            raise AudioMixError("AAC test encode decodes shorter than the exact PCM picture coverage")
        aac_samples["extra_decoded_padding_samples"] = aac_samples["sample_count"] - samples
        record = {"attempt": index, "requested_true_peak_dbtp": ceiling, "first_pass": first,
                  "second_pass": second, "first_pass_log": first_path, "second_pass_log": second_path,
                  "normalization_type": second.get("normalization_type", "not_reported"),
                  "master_filter": chain, "pcm_measurement": pcm_measurement,
                  "aac_measurement": aac_measurement, "aac_full_decode": aac_samples,
                  "passed": _loudness_pass(pcm_measurement) and _loudness_pass(aac_measurement)}
        attempts.append(record)
        if record["passed"]:
            (runner.root / candidate).rename(runner.root / "mix_master.wav")
            (runner.root / encoded).rename(runner.root / "mix_aac_320k.m4a")
            return {"target_integrated_lufs": -14, "integrated_tolerance_lu": 1,
                    "maximum_true_peak_dbtp": -1, "lra_setting_lu": 11,
                    "attempts": attempts, "selected_attempt": index,
                    "master_filter": chain, "normalization_type": record["normalization_type"],
                    "pcm_measurement": pcm_measurement, "aac_measurement": aac_measurement,
                    "pcm": pcm, "aac_full_decode": aac_samples,
                    "aac_sha256": file_hash(runner.root / "mix_aac_320k.m4a"),
                    "passed": True}
        # Give the separately encoded AAC headroom, including the meter's 0.1 dB
        # rounding. Re-measure both passes after changing this parameter.
        worst = max(pcm_measurement["true_peak_upper_bound_dbtp"], aac_measurement["true_peak_upper_bound_dbtp"])
        if worst <= -1 and (abs(pcm_measurement["integrated_lufs"] + 14) > 1 or
                            abs(aac_measurement["integrated_lufs"] + 14) > 1):
            break
        ceiling -= max(0.3, worst + 1 + 0.2)
        if ceiling < -6:
            break
    error = AudioMixError("PCM/AAC loudness or true-peak delivery target was missed; failed measurements are preserved")
    error.mastering = {"passed": False, "attempts": attempts}
    raise error


def _reconstruct(runner, samples, chain, premaster, master):
    _sum(runner, "work/reconstructed_premaster.wav")
    repeated = wav_stats(runner.root / "work/reconstructed_premaster.wav", expected_samples=samples)
    sum_equal = repeated["pcm_sha256"] == premaster["pcm_sha256"]
    runner.run(["-i", "work/reconstructed_premaster.wav", "-af", chain,
                *_wav_args("work/reconstructed_master.wav")], "reconstruct_master")
    rendered = wav_stats(runner.root / "work/reconstructed_master.wav", expected_samples=samples)
    master_equal = rendered["pcm_sha256"] == master["pcm_sha256"]
    result = {"performed": True, "premaster_pcm_bit_exact": sum_equal,
              "master_pcm_bit_exact": master_equal, "premaster_pcm_sha256": repeated["pcm_sha256"],
              "master_pcm_sha256": rendered["pcm_sha256"], "sum_filter": SUM_GRAPH,
              "master_filter": chain,
              "meaning": "Four processed stems reproduce the premaster. Applying the recorded two-pass mastering graph reproduces the PCM master. Raw stems do not sum to the normalized master."}
    if not (sum_equal and master_equal):
        raise AudioMixError("Saved stems and mastering graph failed the actual PCM reconstruction check")
    # The retained stems, premaster, graph and hashes permit another replay.
    (runner.root / "work/reconstructed_premaster.wav").unlink()
    (runner.root / "work/reconstructed_master.wav").unlink()
    return result


def _output_guard(out, inputs):
    supplied = Path(out).expanduser()
    if supplied.is_symlink():
        raise ValueError("Output directory must not be a symlink")
    output = supplied.resolve()
    if output.exists():
        raise ValueError("Output destination already exists; use a new directory to preserve existing work")
    for source in inputs.values():
        if source == output or output in source.parents:
            raise ValueError("Output directory must not alias or contain an input source")
    return output


def mix_audio(voice, music, sfx, ambience, out, *, samples=None, duration=None,
              sub=None, voice_prepared=False, ffmpeg=None, ffprobe=None,
              voice_gain_db=None, music_gain_db=None, sfx_gain_db=None, ambience_gain_db=None, look_profile=None):
    """Process supplied local sources, render four stems, measure and replay.

    ``samples`` is an exact 48 kHz integer count; ``duration`` may be decimal or
    rational seconds exactly representable at that rate. Exactly one is needed.
    No looping or time-stretching is implied: shorter inputs get silent padding,
    longer non-voice inputs are trimmed and every change is reported. A picture
    shorter than the decoded narration is rejected. ``voice_prepared``
    skips the complete voice processing chain and records that caller assertion.
    """
    count = sample_count(samples, duration)
    if not isinstance(voice_prepared, bool):
        raise ValueError("voice_prepared must be boolean")
    from sound_profile import load_sound_profile, resolve_mix_gains
    sound, profile_binding = load_sound_profile(look_profile) if look_profile is not None else (None, None)
    supplied_gains = dict(zip(STEMS, (voice_gain_db, music_gain_db, sfx_gain_db, ambience_gain_db)))
    gain_values = {name: _number(value, name + "_gain_db", -96, 24)
                   for name, value in resolve_mix_gains(supplied_gains, sound).items()}
    inputs = {name: Path(value).expanduser().resolve() for name, value in
              zip(STEMS, (voice, music, sfx, ambience))}
    if sub is not None:
        inputs["sub"] = Path(sub).expanduser().resolve()
    for name, path in inputs.items():
        if not path.is_file():
            raise ValueError(f"{name} source is not an existing local file: {path}")
    output = _output_guard(out, inputs)
    binary = resolve_tool("ffmpeg", ffmpeg, required=True)
    probe = resolve_tool("ffprobe", ffprobe)
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{output.name}.processing-", dir=output.parent))
    runner = _Runner(binary, stage, count / RATE)
    report: dict[str, Any] = {"schema": SCHEMA, "status": "processing", "sample_rate": RATE,
        "channels": CHANNELS, "sample_count": count, "duration_seconds": count / RATE,
        "duration_exact": str(Fraction(count, RATE)), "timeline_origin_sample": 0,
        "inputs": {}, "stems": {}, "gain_db": gain_values,
        "voice_processing": {"status": "caller_supplied_prepared" if voice_prepared else "processed_from_raw",
                             "filter": "bypassed_by_voice_prepared" if voice_prepared else VOICE_CHAIN,
                             "prepared_assertion_verified_by_listening": False},
        "routing": {"voice_highpass_hz": "caller_prepared" if voice_prepared else 80,
                    "music_highpass_hz": 35, "sfx_highpass_hz": 60, "ambience_highpass_hz": 60,
                    "sub_highpass_hz": None, "sub_folded_into": "sfx.wav" if sub is not None else None,
                    "ducking_filter": DUCK_CHAIN, "sum_filter": SUM_GRAPH},
        "listening_review": "not_performed_by_this_script", "music_bpm": "not_measured_by_this_script",
        "scope": "Technical audio mix checks only. This AAC test encode is not measurement of a later muxed film; remeasure the actual export.",
        "tools": {"ffmpeg": binary, "ffprobe": probe}, "commands": runner.commands}
    try:
        version, version_log = runner.run(["-version"], "ffmpeg_version")
        report["tools"].update({"ffmpeg_version": version.splitlines()[0], "version_log": version_log})
        raw_files = {}
        for name, source in inputs.items():
            source_hash = file_hash(source)
            source_duration, metadata = probe_audio(source, ffmpeg=binary, ffprobe=probe)
            raw = f"work/source_{name}.f32"
            runner.run(["-protocol_whitelist", "file,pipe", "-i", str(source), "-map", "0:a:0", "-vn", "-sn", "-dn",
                        "-ar", str(RATE), "-ac", str(CHANNELS), "-c:a", "pcm_f32le", "-f", "f32le", raw], f"decode_{name}")
            measured = _raw_stats(stage / raw)
            raw_files[name] = raw
            source_count = measured["sample_count"]
            report["inputs"][name] = {"path": str(source), "sha256": source_hash,
                "reported_duration_exact": str(source_duration), "reported_duration_seconds": float(source_duration),
                "probe": metadata, "decoded_48000_stereo": measured,
                "padded_samples": max(0, count - source_count), "trimmed_samples": max(0, source_count - count),
                "looped": False, "time_stretched": False, "timeline_origin_sample": 0}
        if report["inputs"]["voice"]["decoded_48000_stereo"]["peak_linear"] <= 1e-10:
            raise AudioMixError("Narration source is silent; a successful mix must not certify missing narration")
        if report["inputs"]["voice"]["trimmed_samples"]:
            raise AudioMixError("Picture sample count is shorter than the decoded narration; extend the picture or explicitly prepare and re-align a canonical PCM narration master. Narration is never automatically trimmed.")

        length = _finish_length(count)
        voice_chain = ",".join(filter(None, ("" if voice_prepared else VOICE_CHAIN, _gain(gain_values["voice"]), length)))
        runner.run([*_raw_input(raw_files["voice"]), "-af", voice_chain, *_wav_args("voice.wav")], "voice_stem")
        # Equal-sized sidechain frames avoid premature EOF when the WAV demuxer
        # and raw decoder feed different block sizes into sidechaincompress.
        music_chain = (f"[0:a:0]highpass=f=35:p=2,{_gain(gain_values['music'])},{length},asetnsamples=n=1024:p=1[music];"
                       f"[1:a:0]asetnsamples=n=1024:p=1[sidechain];[music][sidechain]{DUCK_CHAIN},{length}[out]")
        runner.run([*_raw_input(raw_files["music"]), "-i", "voice.wav", "-filter_complex", music_chain,
                    "-map", "[out]", *_wav_args("music.wav")], "music_ducked_stem")
        if sub is None:
            runner.run([*_raw_input(raw_files["sfx"]), "-af", f"highpass=f=60:p=2,{_gain(gain_values['sfx'])},{length}",
                        *_wav_args("sfx.wav")], "sfx_stem")
        else:
            sfx_chain = (f"[0:a:0]highpass=f=60:p=2,{_gain(gain_values['sfx'])},{length}[body];"
                         f"[1:a:0]{_gain(gain_values['sfx'])},{length}[sub];"
                         "[body][sub]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0[out]")
            runner.run([*_raw_input(raw_files["sfx"]), *_raw_input(raw_files["sub"]), "-filter_complex", sfx_chain,
                        "-map", "[out]", *_wav_args("sfx.wav")], "sfx_with_sub_stem")
        runner.run([*_raw_input(raw_files["ambience"]), "-af", f"highpass=f=60:p=2,{_gain(gain_values['ambience'])},{length}",
                    *_wav_args("ambience.wav")], "ambience_stem")
        for name in STEMS:
            measured = wav_stats(stage / f"{name}.wav", expected_samples=count)
            if measured["peak_linear"] >= 1 - 2 ** -23:
                raise AudioMixError(f"{name} processed stem reaches PCM full scale; reduce its gain before mixing")
            report["stems"][name] = {"path": f"{name}.wav", "timeline_origin_sample": 0,
                                     "stage": "processed_pre_master", **measured}
        for raw in raw_files.values():
            (stage / raw).unlink()
        _sum(runner, "mix_premaster.wav")
        report["premaster"] = {"path": "mix_premaster.wav", **wav_stats(stage / "mix_premaster.wav", expected_samples=count)}
        report["mastering"] = _master(runner, count)
        report["reconstruction"] = _reconstruct(runner, count, report["mastering"]["master_filter"],
                                               report["premaster"], report["mastering"]["pcm"])
        for name, source in inputs.items():
            if file_hash(source) != report["inputs"][name]["sha256"]:
                raise AudioMixError(f"{name} input bytes changed during mixing; output provenance is invalid")
        if profile_binding is not None:
            from sound_profile import recheck_sound_profile
            recheck_sound_profile(profile_binding)
            report["look_profile"] = profile_binding
            report["music_bpm"] = {"declared_in_profile": sound["bpm"], "measured": False}
        report["sources_unchanged"] = True
        report["outputs"] = {"master": "mix_master.wav", "aac_test_encode": "mix_aac_320k.m4a",
                             "premaster": "mix_premaster.wav", "report": "mix_report.json"}
        report["status"] = "technical_pass_human_review_required"
        (stage / "mix_report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise AudioMixError("Output destination appeared during rendering; existing work was preserved")
        stage.rename(output)
        return report
    except Exception as exc:
        if stage.exists():
            report["status"] = "failed"
            report["error"] = str(exc)
            if hasattr(exc, "mastering"):
                report["mastering"] = exc.mastering
            (stage / "mix_report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            failed = stage.with_name(output.name + ".failed-" + stage.name.rsplit("-", 1)[-1])
            stage.rename(failed)
            raise AudioMixError(f"{exc}\nNo successful delivery was published. Diagnostics: {failed / 'mix_report.json'}") from exc
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in STEMS:
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--sub", type=Path, help="Unhighpassed sub-hit lane, folded into the final SFX stem")
    parser.add_argument("--out", required=True, type=Path, help="New output directory; existing directories are preserved")
    clock = parser.add_mutually_exclusive_group(required=True)
    clock.add_argument("--samples", type=int, help="Exact target sample count at 48000 Hz")
    clock.add_argument("--duration", help="Exact decimal or rational seconds, representable at 48000 Hz")
    parser.add_argument("--voice-prepared", action="store_true", help="Skip voice chain for an already prepared narration")
    parser.add_argument("--ffmpeg", help="Native FFmpeg executable path")
    parser.add_argument("--ffprobe", help="Optional native FFprobe executable path")
    parser.add_argument("--look-profile", type=Path, help="Validated profile owning all four mix gains")
    for name in STEMS:
        parser.add_argument("--" + name + "-gain-db", type=float, default=None)
    args = vars(parser.parse_args(argv))
    try:
        report = mix_audio(**args)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Audio mix failed: {exc}\n")
    print(json.dumps({"status": report["status"], "report": str(Path(args["out"]) / "mix_report.json"),
                      "pcm": report["mastering"]["pcm_measurement"], "aac": report["mastering"]["aac_measurement"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
