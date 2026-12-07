#!/usr/bin/env python3
"""Optional asset-authoring utility; ordinary demo production never runs TTS.

Use only an already installed stock Flite SLT library. No voice model, library
or executable is copied. The result is an original reading of the local script
with synthesis timestamps, not recognition or a human performance claim.
"""
from __future__ import annotations

import argparse
import ctypes as C
import ctypes.util
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import wave


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bake(script_path, output, notice_path, ffmpeg=None):
    script_path, output, notice_path = map(lambda p: Path(p).resolve(), (script_path, output, notice_path))
    if output.exists():
        raise ValueError("Use a new voice-fixture directory; existing narration is preserved")
    if not notice_path.is_file() or not notice_path.read_text().strip():
        raise ValueError("The installed synthesis-tool copyright notice is required")
    binary = ffmpeg or shutil.which("ffmpeg")
    if not binary:
        raise ValueError("An existing native FFmpeg is required for lossless packaging")
    script = script_path.read_text(encoding="utf-8")
    tokens = script.split()
    if not 1 <= len(tokens) <= 500:
        raise ValueError("This bounded fixture authoring utility accepts 1–500 words")
    library, stock_voice = C.util.find_library("flite"), C.util.find_library("flite_cmu_us_slt")
    if not library or not stock_voice:
        raise ValueError("Stock local Flite SLT is unavailable; nothing is downloaded")
    flite = C.CDLL(library, mode=C.RTLD_GLOBAL)
    voice_library = C.CDLL(stock_voice, mode=C.RTLD_GLOBAL)
    flite.flite_init.argtypes = []; flite.flite_init.restype = C.c_int
    if flite.flite_init() != 0:
        raise RuntimeError("Local Flite initialization failed")
    voice_library.register_cmu_us_slt.argtypes = [C.c_char_p]
    voice_library.register_cmu_us_slt.restype = C.c_void_p
    voice = voice_library.register_cmu_us_slt(None)
    if not voice:
        raise RuntimeError("Stock voice registration failed")
    functions = {
        "flite_synth_text": ([C.c_char_p, C.c_void_p], C.c_void_p),
        "utt_relation": ([C.c_void_p, C.c_char_p], C.c_void_p),
        "relation_head": ([C.c_void_p], C.c_void_p),
        "item_next": ([C.c_void_p], C.c_void_p),
        "ffeature_string": ([C.c_void_p, C.c_char_p], C.c_char_p),
        "ffeature_float": ([C.c_void_p, C.c_char_p], C.c_float),
        "utt_wave": ([C.c_void_p], C.c_void_p),
        "cst_wave_save_riff": ([C.c_void_p, C.c_char_p], C.c_int),
        "delete_utterance": ([C.c_void_p], None),
    }
    for name, (arguments, result) in functions.items():
        function = getattr(flite, name); function.argtypes = arguments; function.restype = result
    utterance = flite.flite_synth_text(script.encode("utf-8"), voice)
    if not utterance:
        raise RuntimeError("Synthesis produced no utterance")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="voice-authoring-", dir=output.parent) as directory:
        stage = Path(directory)
        try:
            words = []
            item = flite.relation_head(flite.utt_relation(utterance, b"Word"))
            while item:
                words.append({"normalized_text": flite.ffeature_string(item, b"name").decode("utf-8"),
                    "start": float(flite.ffeature_float(item, b"R:SylStructure.daughter1.daughter1.R:Segment.p.end")),
                    "end": float(flite.ffeature_float(item, b"R:SylStructure.daughtern.daughtern.end")),
                    "first_syllable_stress": flite.ffeature_string(item, b"R:SylStructure.daughter1.R:Syllable.stress").decode("utf-8")})
                item = flite.item_next(item)
            if len(words) != len(tokens):
                raise ValueError("Synthesis expanded the script's token inventory; revise the explicit script mapping")
            normal = lambda text: re.sub(r"[^a-z0-9]", "", text.lower())
            for index, (record, token) in enumerate(zip(words, tokens)):
                if normal(token) != normal(record["normalized_text"]):
                    raise ValueError(f"Word {index} differs from the supplied script")
                record.update(index=index, text=token)
            original = stage / "source.wav"
            if flite.cst_wave_save_riff(flite.utt_wave(utterance), str(original).encode()) != 0:
                raise RuntimeError("Local synthesis WAV could not be saved")
        finally:
            flite.delete_utterance(utterance)
        with wave.open(str(original), "rb") as audio:
            rate, channels, width, count = audio.getframerate(), audio.getnchannels(), audio.getsampwidth(), audio.getnframes()
            payload = audio.readframes(count + 1)
        if (rate, channels, width) != (16000, 1, 2):
            raise ValueError("Unexpected stock synthesis dimensions")
        previous = 0
        for word in words:
            if not previous <= word["start"] < word["end"] <= count / rate:
                raise ValueError("Synthesis times are not ordered inside the actual PCM duration")
            previous = word["end"]
        packaged = stage / "narration.flac"
        command = [binary, "-hide_banner", "-nostdin", "-v", "error", "-n", "-i", str(original),
                   "-c:a", "flac", "-compression_level", "8", "-sample_fmt", "s16", "-map_metadata", "-1", str(packaged)]
        subprocess.run(command, check=True, capture_output=True, timeout=120)
        decoded = subprocess.check_output([binary, "-hide_banner", "-v", "error", "-i", str(packaged),
                                           "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"], timeout=60)
        if decoded != payload:
            raise ValueError("Lossless package does not reconstruct the actual synthesized PCM")
        libraries = {}
        for line in Path("/proc/self/maps").read_text().splitlines():
            values = line.split(maxsplit=5)
            if len(values) == 6 and "/libflite" in values[-1] and Path(values[-1]).is_file():
                path = Path(values[-1]).resolve(); libraries[str(path)] = digest(path)
        report = {"schema": "documentary-demo-synthetic-voice/1", "script_sha256": digest(script_path),
                  "script": script, "voice_file": "narration.flac", "voice_sha256": digest(packaged),
                  "engine": "Already installed CMU Flite SLT stock synthetic voice",
                  "engine_libraries": libraries, "timing_basis": "synthetic_timing",
                  "timing_method": "Word → SylStructure → Segment start/end from the same synthesized utterance",
                  "source_pcm": {"sample_rate": rate, "channels": channels, "sample_width": width,
                                 "sample_count": count, "payload_sha256": hashlib.sha256(payload).hexdigest()},
                  "duration_seconds": count / rate, "words": words,
                  "notice_sha256": digest(notice_path), "runtime_synthesis_required": False,
                  "limits": ["Stock compact synthetic narration, not a human recording or imitated narrator.",
                             "Engine timestamps are not independent perceptual forced alignment.",
                             "No human listening or performance score is asserted by this utility."],
                  "source_authoring_command": command, "network_used": False}
        output.mkdir()
        shutil.copyfile(packaged, output / "narration.flac")
        (output / "timing.json").write_text(json.dumps(report, indent=2) + "\n")
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--notice", type=Path, required=True)
    parser.add_argument("--ffmpeg")
    arguments = parser.parse_args()
    result = bake(arguments.script, arguments.out, arguments.notice, arguments.ffmpeg)
    print(json.dumps({"duration_seconds": result["duration_seconds"], "words": len(result["words"]),
                      "voice_sha256": result["voice_sha256"]}, indent=2))
