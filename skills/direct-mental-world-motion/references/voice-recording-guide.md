# Voice recording and preparation

The narration performance sets the film's pacing and meaning. Record and approve the voice before committing the shot schedule. Use the finished, **unpadded** `assets/voice/Voiceover_Master.wav` for duration measurement and word alignment. A processing preset can make levels consistent; it cannot certify an engaging performance or an intelligible final film.

## 1. Choose the voice and preserve its provenance

Respect the voice choice already authorized in the conversation. When that choice has not been made, follow this order: the user's recording; another voice recording the user supplies and may use; an already installed local open-source synthesizer with an already local, licensed voice/model; an available operating-system voice. Do not repeatedly request a recording after the user has selected an available fallback. Do not download models implicitly, add a hosted speech service, or represent synthetic speech as the user's recorded performance.

For a supplied recording, record its speaker/source and permission in the asset manifest described in [asset-sourcing.md](asset-sourcing.md). For local synthesis, retain the exact script, engine/version, model and licence hashes, voice name, pronunciation decisions and generation settings. For an OS voice, retain the OS/voice identifier and its actual use permissions. If no authorized recording or local synthesizer exists, report that missing input while continuing authorized visual work. Musical tones and silence are not substitute narration.

## 2. Set up an inexpensive recording space

A USB dynamic microphone is an acceptable starting point. Use an existing microphone before buying equipment; first improve the room and placement. A quiet clothes closet or a small space with hanging blankets and soft furnishings can make a useful temporary recording position. Keep hard reflective surfaces away from the microphone and speaker. Do not enclose ventilation or put cloth over hot equipment. Turn off avoidable noise sources, place the computer farther from the microphone, and record a short test before a long take.

Start about a fist's distance from the microphone with a pop filter between the mouth and capsule. Speak slightly across the capsule when plosives are strong; keep the mouth-to-microphone distance consistent. Rest the stand on a stable surface, avoid touching it while speaking, and use headphones so playback does not enter the recording. Set gain with the loudest planned sentence, leaving headroom: peaks around −12 to −6 dBFS are a useful **recording starting range**, not a final delivery target. Lower the input gain and rerecord if it clips.

Record **48 kHz, 24-bit PCM WAV**, normally one mono microphone channel. Disable automatic gain control, heavy noise suppression, normalization and reverberation while recording when the recorder permits. Capture 10–20 seconds of separate room tone and retain it as its own file; do not append it to the narration master to change the film's duration. A stereo or differently sampled source can be prepared explicitly, but merely exporting a low-resolution source as 24-bit does not recover missing detail.

## 3. Direct the performance in phrases

Read the complete script for meaning first. Mark phrase breaks, the single most important word in each contrast, pronunciations and the intention of each passage on a **separate performance copy**. Keep the exact spoken script in plain UTF-8 text; bracketed stage directions are not spoken words and should not enter the alignment script.

Use a conversational documentary delivery: explain the surprising idea to one person, let the key comparison land, and vary pace with the argument. A slight smile can warm an inviting hook; a serious consequence needs the appropriate change of tone. Do not sustain the same excited pitch throughout, punch every word, or force speech onto each 140 BPM beat. Numbers, names and unfamiliar concepts need enough space to be understood. The final music tempo does not determine speaking speed.

Record one or two complete passes, then pickups. When a word is wrong, pause, return to the beginning of the phrase, and repeat the whole phrase with the same position, gain and intention. Include a little clean sound on either side. Note the preferred take and pickup location. This gives the editor a usable join without constructing a sentence out of differently performed syllables.

Review the actual recording for correct words, pronunciation, sustained energy, distracting room reflections, clipped peaks, plosives, audible clicks and awkward pauses. Record the reviewer and observations. Do not mark this review complete from a waveform, loudness number or successful command alone.

## 4. Edit, then lock the narration clock

Preserve raw takes. Assemble approved phrases and pickups into `Voiceover_Edit.wav` without processing. Reduce distracting gasps and very loud inhalations, but retain natural breaths that support rhythm. Avoid removing every gap or turning each phrase join into an abrupt silence. Use short fades at edits and compatible room tone where necessary; keep the intended pause length.

Repair isolated mouth clicks in the local editor, or replace the affected phrase with a pickup. Avoid broad denoising or indiscriminate click removal that eats consonants. Keep an edit log identifying changed phrases and any timing changes. The guide's FFmpeg preset is a starting treatment, not a mouth-click detector or a substitute for the edit.

**Lock the edit before alignment.** Breathing and pickup edits may legitimately change the raw take's length; the timing comparison below is between the locked `Voiceover_Edit.wav` and its processed master, not between every raw take and the master. Once the master is approved, remeasure and realign that exact file. A subsequent edit invalidates the old hash/timestamps and requires rebuilding the timing evidence. Do not pad, trim or time-stretch the voice to force a shot count, and do not use `silenceremove` or `atempo` to make this preset fit a duration.

## 5. A conservative FFmpeg processing starting point

The order is **high-pass → light FFT noise reduction → de-essing → compression → corrective EQ → loudness normalization**. These settings are an editable project example, not a universal vocal sound. Compare processed and unprocessed material at comparable listening levels, then reduce or bypass a treatment when it damages the performance.

| Stage | Example settings | Purpose and review decision |
| --- | --- | --- |
| High-pass | `highpass=f=80:p=2` | Start at 80 Hz to reduce low rumble. Check that the voice retains its intended body. |
| Light denoise | `afftdn=nr=6:nf=-55:tn=0` | Request 6 dB reduction around a declared −55 dB floor, with automatic noise tracking disabled. This assumed floor must be reviewed against the actual room; it is not measured by the command. |
| De-ess | `deesser=i=0.2:m=0.4:f=0.5:s=o` | A restrained starting setting. These `i`, `m` and `f` controls are normalized parameters, not a threshold in dB or a frequency in Hz. Keep consonants intelligible. |
| Compress | `acompressor=threshold=0.12589254:ratio=3:attack=10:release=100:makeup=1` | A 3:1 ratio with about −18 dBFS amplitude threshold, 10 ms attack and 100 ms release. The threshold is linear amplitude; makeup `1` means unity gain. |
| EQ | `equalizer=f=300:t=q:w=1:g=-1.5,equalizer=f=3000:t=q:w=0.8:g=1` | Example modest low-mid cut and presence lift. Tune or remove either band for the actual voice. |
| Normalize | `loudnorm=I=-18:LRA=11:TP=-3:dual_mono=false` | An explicit **voice-only preparation** starting target, leaving peak headroom for later mixing. This does not impose a target on music/SFX stems. |

The −18 LUFS/−3 dBTP example is a project preparation choice. The film's existing delivery requirement remains **−14 LUFS integrated ±1 LU and true peak at or below −1 dBTP on the final mixed/exported audio**, measured after narration, music and effects are combined. Never infer a final-film pass from a voice-only pass. One mono channel is metered here with `dual_mono=false`; the eventual stereo panning/routing can change perceived level, so meter the actual stereo mix independently.

Check the available native executable and filters on the machine doing the work:

```bash
ffmpeg -version
ffmpeg -hide_banner -h filter=afftdn
ffmpeg -hide_banner -h filter=deesser
ffmpeg -hide_banner -h filter=acompressor
ffmpeg -hide_banner -h filter=loudnorm
```

The following exact first-pass command processes and measures the locked edit without writing a master. Run it from the project directory containing `assets/voice/Voiceover_Edit.wav`. `-f null -` is FFmpeg's null output and works without a platform-specific `/dev/null` or `NUL` path.

<!-- voice-analysis-command:start -->
```bash
ffmpeg -hide_banner -nostdin -n -i assets/voice/Voiceover_Edit.wav -map 0:a:0 -vn -sn -dn -af "highpass=f=80:p=2,afftdn=nr=6:nf=-55:tn=0,deesser=i=0.2:m=0.4:f=0.5:s=o,acompressor=threshold=0.12589254:ratio=3:attack=10:release=100:makeup=1,equalizer=f=300:t=q:w=1:g=-1.5,equalizer=f=3000:t=q:w=0.8:g=1,loudnorm=I=-18:LRA=11:TP=-3:dual_mono=false:print_format=json" -f null -
```
<!-- voice-analysis-command:end -->

The JSON in stderr contains the measured values for a second pass. Do not paste another recording's numbers into the command. `linear=true` requests linear normalization when its conditions permit; FFmpeg may instead use dynamic normalization. The dynamic path can operate internally at a higher rate, so the rendered WAV must explicitly use `-ar 48000`. Record the actual mode returned by FFmpeg rather than claiming that the requested mode was used.

## 6. Run the two-pass example without shell substitution

Save the following complete example as `prepare_voice.py` in the project directory. It uses Python's standard library and a local FFmpeg executable. It accepts a **mono 48 kHz/24-bit PCM** locked edit, preserves its sample count, parses the first-pass measurements, renders the second pass to a temporary WAV, remeasures that WAV, saves the independent `ebur128` log, and only then publishes a new master and report. Existing files are not overwritten. It is a voice preparation example; the production mixer remains responsible for the actual film mix.

The WAV reader supports ordinary RIFF PCM and the extensible PCM header used by FFmpeg. RF64, compressed input and conversion from a different sample format are deliberately separate explicit preparation steps. The numerical gate allows ±0.5 LU around this example's voice target and 0.1 dB measurement tolerance above its −3 dBTP peak target; neither tolerance changes the final-film requirements.

<!-- voice-preparation-python:start -->
```python
#!/usr/bin/env python3
"""Prepare one edited mono48k/24-bitPCM take; never certify a final film mix."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

CHAIN = (
    "highpass=f=80:p=2,afftdn=nr=6:nf=-55:tn=0,"
    "deesser=i=0.2:m=0.4:f=0.5:s=o,"
    "acompressor=threshold=0.12589254:ratio=3:attack=10:release=100:makeup=1,"
    "equalizer=f=300:t=q:w=1:g=-1.5,equalizer=f=3000:t=q:w=0.8:g=1"
)

def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def pcm_info(path):
    """Inspect ordinary RIFF PCM, including FFmpeg's extensible24-bit header."""
    size = path.stat().st_size
    with path.open("rb") as stream:
        header = stream.read(12)
        if len(header) != 12 or header[:4] != b"RIFF" or header[8:] != b"WAVE":
            raise ValueError("Expected a RIFF PCM WAV; RF64/compressed inputs need a separate explicit preparation step.")
        limit = struct.unpack("<I", header[4:8])[0] + 8
        if limit > size:
            raise ValueError("Truncated WAV container.")
        fmt, data_bytes = None, None
        while stream.tell() + 8 <= limit:
            chunk, count = struct.unpack("<4sI", stream.read(8))
            start = stream.tell()
            if start + count > limit:
                raise ValueError("Truncated WAV chunk.")
            if chunk == b"fmt ":
                fmt = stream.read(count)
            elif chunk == b"data":
                if data_bytes is not None:
                    raise ValueError("Multiple data chunks are not supported by this example.")
                data_bytes = count
            stream.seek(start + count + (count % 2))
    if fmt is None or len(fmt) < 16 or data_bytes is None:
        raise ValueError("Missing PCM format or data chunk.")
    tag, channels, rate, byte_rate, block, bits = struct.unpack("<HHIIHH", fmt[:16])
    if tag == 65534:
        pcm_guid = bytes.fromhex("0100000000001000800000aa00389b71")
        if len(fmt) < 40 or struct.unpack("<H", fmt[16:18])[0] < 22 or fmt[24:40] != pcm_guid:
            raise ValueError("Extensible WAV must carry a PCM subtype.")
        if struct.unpack("<H", fmt[18:20])[0] != 24:
            raise ValueError("Expected24 valid bits.")
    elif tag != 1:
        raise ValueError("Expected integer PCM, not compressed or float WAV.")
    if (channels, rate, bits, block, byte_rate) != (1, 48000, 24, 3, 144000):
        raise ValueError("This example requires mono48kHz24-bitPCM; convert other sources explicitly first.")
    if data_bytes == 0 or data_bytes % block:
        raise ValueError("PCM payload is empty or ends inside a sample frame.")
    return {"sample_rate": rate, "channels": channels, "bits": bits,
            "sample_count": data_bytes // block, "duration_seconds": data_bytes / byte_rate}

def run(command):
    result = subprocess.run(command, capture_output=True, text=True, check=False,
                            shell=False, stdin=subprocess.DEVNULL, timeout=600)
    if result.returncode:
        raise RuntimeError(result.stderr[-6000:])
    return result.stderr

def loudnorm_json(log):
    decoder = json.JSONDecoder()
    matches = []
    for match in re.finditer(r"\{", log):
        try:
            value, _ = decoder.raw_decode(log[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and {"input_i", "input_tp", "input_lra", "input_thresh", "target_offset"} <= value.keys():
            matches.append(value)
    if not matches:
        raise ValueError("FFmpeg did not return a complete loudnorm measurement.")
    value = matches[-1]
    for key in ["input_i", "input_tp", "input_lra", "input_thresh", "target_offset"]:
        if not math.isfinite(float(value[key])):
            raise ValueError("Silence or nonfinite loudness cannot be normalized as a usable narration.")
    return value

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("output")
    parser.add_argument("--ffmpeg", default=os.environ.get("FFMPEG_PATH", os.environ.get("FFMPEG", "ffmpeg")))
    args = parser.parse_args()
    integrated, true_peak, lra = -18, -3, 11  # Voice-only starting targets.
    executable = shutil.which(args.ffmpeg)
    if executable is None:
        raise ValueError("Use --ffmpeg with an existing native executable path.")
    if Path(executable).suffix.lower() in {".bat", ".cmd"}:
        raise ValueError("Native FFmpeg executable required; .bat/.cmd shell shims are not supported.")
    source, output = Path(args.source).expanduser().resolve(), Path(args.output).expanduser().absolute()
    report_path = output.with_suffix(".voice-report.json")
    if output.suffix.lower() != ".wav" or output.exists() or output.is_symlink() or report_path.exists() or report_path.is_symlink():
        raise ValueError("Use a new .wav output and report name; existing takes are never overwritten.")
    before = pcm_info(source)
    original_hash = sha256(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    common = [executable, "-hide_banner", "-nostdin", "-n", "-i", str(source), "-map", "0:a:0", "-vn", "-sn", "-dn"]
    target = f"loudnorm=I={integrated}:LRA={lra}:TP={true_peak}:dual_mono=false"
    first_log = run(common + ["-af", CHAIN + "," + target + ":print_format=json", "-f", "null", "-"])
    first = loudnorm_json(first_log)
    measured = (
        f":measured_I={first['input_i']}:measured_LRA={first['input_lra']}"
        f":measured_TP={first['input_tp']}:measured_thresh={first['input_thresh']}"
        f":offset={first['target_offset']}:linear=true:print_format=json"
    )
    with tempfile.TemporaryDirectory(prefix="voice-preparation-", dir=output.parent) as directory:
        candidate = Path(directory) / "candidate.wav"
        second_log = run(common + ["-af", CHAIN + "," + target + measured,
                                  "-ar", "48000", "-ac", "1", "-c:a", "pcm_s24le", str(candidate)])
        second = loudnorm_json(second_log)
        after = pcm_info(candidate)
        if before["sample_count"] != after["sample_count"]:
            raise ValueError("Filter output changed sample count. Stop; do not hide the difference with padding or trimming.")
        check_input = [executable, "-hide_banner", "-nostdin", "-i", str(candidate), "-map", "0:a:0", "-vn", "-sn", "-dn"]
        check_log = run(check_input + ["-af", target + ":print_format=json", "-f", "null", "-"])
        actual = loudnorm_json(check_log)
        ebur_log = run(check_input + ["-af", "ebur128=peak=true:framelog=verbose:dualmono=false", "-f", "null", "-"])
        passed = abs(float(actual["input_i"]) - integrated) <= 0.5 and float(actual["input_tp"]) <= true_peak + 0.1
        if not passed:
            raise ValueError("Measured voice-only output misses the requested loudness/peak tolerance; review input and settings.")
        if sha256(source) != original_hash:
            raise ValueError("Source changed during preparation; no master published.")
        report = {
            "schema": "mental-world-voice-preparation/1", "status": "ready_for_human_review",
            "scope": "Voice-only preparation. This does not measure or certify a final mixed film.",
            "source": {"path": str(source), "sha256": original_hash, **before},
            "output": {"path": str(output), "sha256": sha256(candidate), **after},
            "chain": CHAIN, "targets": {"integrated_lufs": integrated, "true_peak_dbtp": true_peak, "lra_lu": lra},
            "mono_meter_convention": "One mono channel; dual_mono=false. Measure the eventual stereo mix independently.",
            "pass1": first, "pass2": second, "output_measurement": actual,
            "same_sample_count": True, "loudness_and_peak_passed": passed,
            "timing_scope": "Sample-count preservation only. Filter phase/transient changes are not zero-latency proof; align the finished master.",
            "ebur128_log": ebur_log,
            "ffmpeg_version": subprocess.run([executable, "-version"], capture_output=True, text=True, check=True, shell=False, stdin=subprocess.DEVNULL, timeout=15).stdout.splitlines()[0],
            "listening_review": "not_performed_by_this_script"
        }
        with output.open("xb") as destination, candidate.open("rb") as stream:
            shutil.copyfileobj(stream, destination)
        with report_path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
    print(json.dumps({"output": str(output), "report": str(report_path), "input_i": actual["input_i"], "input_tp": actual["input_tp"], "sample_count": after["sample_count"], "listening_review": "pending"}))

if __name__ == "__main__":
    main()

```
<!-- voice-preparation-python:end -->

Run the saved example with actual local paths:

```bash
python3 prepare_voice.py assets/voice/Voiceover_Edit.wav assets/voice/Voiceover_Master.wav --ffmpeg ffmpeg
```

On Windows, use the installed Python launcher and an explicit native executable path when it is not on `PATH`:

```powershell
py -3 prepare_voice.py "assets\voice\Voiceover_Edit.wav" "assets\voice\Voiceover_Master.wav" --ffmpeg "C:\Tools\FFmpeg\bin\ffmpeg.exe"
```

The subprocess calls pass a list of arguments with `shell=False` and disabled stdin; they reject `.bat`/`.cmd` shell shims and do not interpolate file contents or use command substitution. Each audio pass has an explicit 600-second timeout; exceptionally long material may need a deliberately revised local processing budget. If a filter is unavailable, the input is silent, the sample count changes or the measured result misses the stated preparation target, the example stops without publishing a candidate master. Investigate that cause instead of padding/trimming audio or presenting the requested target as a measured result.

For an existing master, this command independently records EBU R128 integrated loudness and true-peak results. It does not change the WAV:

```bash
ffmpeg -hide_banner -nostdin -i assets/voice/Voiceover_Master.wav -map 0:a:0 -vn -sn -dn -af "ebur128=peak=true:framelog=verbose:dualmono=false" -f null -
```

## 7. Deliver and hand off to timing

Deliver these project files, retaining the actual source and revision hashes:

| File | Role |
| --- | --- |
| `assets/voice/Voiceover_Raw_take-01.wav` and other takes | Untouched recordings and pickups. |
| `assets/voice/Room_Tone.wav` | Separately recorded room sound; excluded from narration duration. |
| `assets/voice/Voiceover_Edit.wav` | Approved phrase edit before the processing chain; the comparison source for sample-count checks. |
| `assets/voice/Voiceover_Master.wav` | Approved unpadded narration at 48 kHz/24-bit PCM, starting at its intended timeline zero. |
| `assets/voice/Voiceover_Master.voice-report.json` | Actual source/output hashes, sample counts, filter settings, two-pass values, output measurement and EBU R128 log. |
| `script.txt` | Exact words actually spoken, UTF-8, including the approved numbers/names. |
| `voice-edit-notes.md` | Take/pickup choices, pronunciation, authorized corrections and the named listening review. |
| Asset manifest and permission evidence | Voice/source identity and permitted use. |

The processed file must have the same sample count as the locked edit. Equal counts prove duration preservation, **not zero phase change, zero filter latency or accurate word recognition**. Always align the finished master. Maintain the original narration length as formula T; the eventual exported picture-length narration stem may contain deliberate trailing silence for the picture frame endpoint, but that separate padded stem must not replace the unpadded master in the formula.

From the motion skill directory, use the existing timing tools with the real project paths:

```bash
python3 scripts/align_words.py --audio /absolute/project/assets/voice/Voiceover_Master.wav --script /absolute/project/script.txt --engine approximate --fps 30 --output /absolute/project/direction/words.json
python3 scripts/plan_timing.py --audio /absolute/project/assets/voice/Voiceover_Master.wav --script /absolute/project/script.txt --alignment /absolute/project/direction/words.json --fps 30 --bpm 140 --output /absolute/project/direction/timeline.json
python3 scripts/validate_timeline.py /absolute/project/direction/timeline.json --verify-audio
```

Those final path examples must be replaced with the actual project directory. Follow [timing-cli.md](timing-cli.md) for local recognition when the compatible licensed model is already present, approximate timing limits, source FPS conversion and phrase-window infeasibility. Successful timing validation does not supply the human performance review.

## 8. Verification scope and references

`tests/test_voice_guide.py` extracts the exact first-pass command and Python block above, creates a deterministic 48 kHz/24-bit tone/noise fixture, executes FFmpeg, checks source/output sample counts, verifies the measured voice-only loudness/true peak and confirms that source files survive unchanged. Its fixture is **not spoken narration**, so that test establishes command and measurement behavior only. It does not establish vocal quality, listening, pronunciation, emotional delivery or final-film mix quality.

Filter syntax was checked against the installed FFmpeg filter help and the primary [FFmpeg audio-filter documentation](https://ffmpeg.org/ffmpeg-filters.html): [highpass](https://ffmpeg.org/ffmpeg-filters.html#highpass), [afftdn](https://ffmpeg.org/ffmpeg-filters.html#afftdn), [deesser](https://ffmpeg.org/ffmpeg-filters.html#deesser), [acompressor](https://ffmpeg.org/ffmpeg-filters.html#acompressor), [equalizer](https://ffmpeg.org/ffmpeg-filters.html#equalizer), [loudnorm](https://ffmpeg.org/ffmpeg-filters.html#loudnorm) and [ebur128](https://ffmpeg.org/ffmpeg-filters.html#ebur128). The preset choices and performance direction are authored recommendations; the measurements in a project must come from that project's actual files.
