# Narration measurement and the approved bounded timing formula

## Contents

1. Measure real narration.
2. Evaluate the approved formula and adjustable BPM.
3. Separate audio alignment from authored shot windows.
4. Allocate frames and actual shots.
5. Use the music grid.
6. Direct and validate.
7. Run regression checks.

The measurement/planning helpers use Python's standard library. FFprobe is preferred but optional: supported PCM WAV narration can be measured exactly without it, and FFmpeg supplies a labeled metadata fallback for other formats. See `production-tiers.md` for environment detection and tool resolution. `plan_timing.py` and `validate_timeline.py` do not synthesize speech, recognize words, infer mood, choose transitions, generate imagery or render video. They produce inspectable timing scaffolds containing actual **shot records**, not animation events renamed as shots. The separate local `align_words.py` workflow below supplies honestly labeled word evidence; it does not replace semantic direction.

## 1. Measure real narration

```bash
python3 scripts/plan_timing.py --audio /absolute/path/Voiceover_Master.wav --fps 24 --bpm 140 --output timeline.json
```

Measure the authored narration master after its intended performance and pauses are settled. With FFprobe, the helper selects the first audio stream and prefers exact `duration_ts × time_base`. Without FFprobe, supported uncompressed PCM WAV uses Python's `wave` module and exact sample frames divided by sample rate. For other formats, local `ffmpeg -i` metadata supplies a fallback explicitly marked as rounded; its printed duration is not sample-exact. Record seconds, the reported duration fraction, sample rate, source path, file size, SHA-256, method and precision. An exact fraction preserves the arithmetic of the source value; it does not make a rounded metadata value more precise.

Do not trim silence automatically. Document raw speech, intentional performance pauses and non-narration music tails separately; never pad to manipulate the count. When rounded metadata could alter a floor-rounded shot count or final frame, obtain a PCM narration master or a documented local PCM decode and measure that sample-exact source before finalizing production. Preserve the original and derived-file provenance.

All three media helpers accept native `--ffmpeg` and `--ffprobe` executable paths. Resolution order is the explicit option, `FFMPEG_PATH`/`FFPROBE_PATH`, `FFMPEG`/`FFPROBE`, then `PATH`. Paths containing spaces are supported; `.bat`/`.cmd` shims are rejected in favor of an actual executable. Do not include shell commands or extra arguments in a path value.

```powershell
py -3 scripts/plan_timing.py --audio "assets\voice\Voiceover_Master.wav" --ffmpeg "C:\Tools\FFmpeg\bin\ffmpeg.exe" --fps 30 --bpm 140 --output timeline.json
py -3 scripts/validate_timeline.py timeline.json --verify-audio --ffmpeg "C:\Tools\FFmpeg\bin\ffmpeg.exe"
```

The example needs no FFprobe for a supported PCM WAV. Supply `--ffprobe` when it is installed outside `PATH`. Keep the tool and method metadata with the timeline; a missing optional probe does not authorize changed formula coefficients, alternative rounding or invented measurement.

When audio does not yet exist, use an explicitly labelled estimate:

```bash
python3 scripts/plan_timing.py --duration 15 --fps 30 --bpm 140 --output estimated_timeline.json
```

Estimate mode cannot claim a measured audio hash. Replace it with actual narration before final production. The pure equation defines zero duration as zero shots; the production planner rejects zero-length scaffolds because no actual frame or audible performance exists. Negative, NaN or infinite values are rejected.

## 2. Evaluate the approved formula

The user approved this revision after reviewing the original exponential's short- and long-duration behavior. **Use the revised count for production.** Retain the original only as historical comparison metadata.

```text
a = 4.38497557809117
k = 0.0010261209765289
c = 0.000567125093082194
U = min(Total Length (seconds), 1 / k)
Target Average Shot Duration = max(1.2, U / exp(a + k * U + c * BPM))
Raw Shot Count = Total Length (seconds) / Target Average Shot Duration
Total Scenes = max(1, floor(Raw Shot Count)) for positive duration
Total Scenes = 0 for zero duration
```

The output name “Total Scenes” counts individual shots. The single-expression version is:

```text
Total Scenes = max(1, floor(Total Length (seconds) / max(1.2, min(Total Length (seconds), 974.5439600920542) / exp(4.38497557809117 + (1.0261209765289 * 10^(-3) * min(Total Length (seconds), 974.5439600920542)) + (5.67125093082194 * 10^(-4) * BPM)))))
```

Use a positive finite **adjustable BPM**, default **140**. The same project BPM drives the music grid. Preserve the original coefficients; do not invent an additional tempo scaling factor. The `max(1.2, …)` cap means a tempo change may leave short-piece counts unchanged. At 24 seconds, 120, 140 and 180 BPM each give 20 shots. At 300 seconds those tempos give 116, 118 and 120 respectively.

The helper computes `1/k` and the formula using 60-digit Decimal arithmetic and exact source duration/BPM fractions. It does not round-trip the displayed peak constant or apply an arbitrary epsilon before flooring. This preserves exact short-form boundaries: 24/1.2 is 20, while a truly shorter value can correctly floor to 19. Frame quantization is separate: ceil the final endpoint to cover all narration samples, and use nearest half-up frames for internal cues.

At 140 BPM, the rule is equivalent to:

| Duration | Raw rule |
|---|---|
| Up to 117.610357130659 seconds | `T / 1.2` |
| From that point through 974.543960092054 seconds | Original `exp(a + k*T + c*140)` |
| Beyond 974.543960092054 seconds | `T / 4.127188964982409` |

The 1.2-second floor is an **average**, not an individual-shot minimum. Allocate shot durations according to the script. A positive piece shorter than 1.2 seconds necessarily has one shorter shot. Whole-shot rounding can make the realized average slightly longer than the target. This is an approved production model, not a scientifically validated law of film editing.

### Verified cases at 140 BPM

| Audio seconds | Actual shots |
|---:|---:|
| 6 | 5 |
| 15 | 12 |
| 24 | 20 |
| 30 | 25 |
| 60 | 50 |
| 120 | 98 |
| 180 | 104 |
| 300 | 118 |
| 600 | 160 |
| 1,800 | 436 |
| 5,400 | 1,308 |
| 7,200 | 1,744 |

The earlier 24-second value of approximately 89.032 was the **superseded original exponential**. Do not use it to build the final film or silently substitute its nearest-integer rounding. The manifest's `original_exponential_comparison` is explicitly diagnostic; a historical exponential overflow does not invalidate the bounded result.

An explicit shot-count override still needs a genuine approved reason:

```bash
python3 scripts/plan_timing.py --audio Voiceover_Master.wav --bpm 140 --shots-override 12 --override-reason "The user approved 12 shots for this specific film." --output timeline.json
```

Retain the bounded calculation and historical comparison beside any override. Writing a reason does not create permission to invent approval.

## 3. Separate alignment from authored windows

Optional `--segments` accepts a JSON list of source phrases with supplied timestamps. `timing_basis` distinguishes actual audio alignment from a director's visual windows:

```json
[
  {
    "text": "An idea begins in silence.",
    "start_seconds": 0,
    "end_seconds": "11/3",
    "timing_basis": "authored_visual_window",
    "importance": 1
  }
]
```

Allowed bases are `audio_alignment`, `approximate_alignment`, `authored_visual_window` and `supplied_unspecified` (default). A segment's `audio_alignment` is caller-supplied evidence, not alignment performed by the planning helper. `approximate_alignment` identifies estimated timing and must not be relabeled as measured word evidence. For a film, retain actual voice spans separately from authored chapter boundaries. A chapter can begin before its spoken phrase and include its visual hold without pretending those boundaries were measured word timings.

Sections must be chronological, nonoverlapping, positive-duration and within the narration master. Exact source fractions are retained and frame boundaries are half-up rounded. Gaps become labelled `unassigned_gap` windows; no words or visual meaning are inferred. Subframe gaps are recorded separately. A script section too short to occupy a frame is reported as infeasible.

Use authored continuous chapter windows when individual speech pauses should not create separate shot windows. Do not fabricate audio alignment to remove gaps. Without supplied sections, the helper creates one `UNALIGNED` scaffold, explicitly requiring semantic alignment.

### Run local word timing and import its evidence

Start with the pure local fallback when no compatible model has already been supplied:

```bash
python3 scripts/align_words.py --audio /absolute/project/assets/voice/Voiceover_Master.wav --script /absolute/project/script.txt --fps 30 --engine approximate --output /absolute/project/direction/words.json
python3 scripts/plan_timing.py --audio /absolute/project/assets/voice/Voiceover_Master.wav --script /absolute/project/script.txt --alignment /absolute/project/direction/words.json --fps 30 --bpm 140 --output /absolute/project/direction/timeline.json
python3 scripts/validate_timeline.py /absolute/project/direction/timeline.json --verify-audio
```

`--alignment` and `--segments` are mutually exclusive. `--alignment` requires measured `--audio`, not `--duration`. The optional `--script` argument supplies the exact original script at its current location; without it, the artifact's recorded script path is rechecked. Keep the original words and exact source file, including the content hash, when relocating a project.

The importer uses the artifact's **phrase segments**, not a separate counted shot for every word. These are recognized or estimated timing regions, not automatically authored semantic chapters. They may produce real silence gaps. If the resulting regions/gaps outnumber the formula's available shots, the unchanged allocator reports infeasibility. Do not trim gaps, mislabel authored windows as audio alignment, pad narration or reduce the approved count to make that import succeed. Instead, use explicitly authored visual chapter windows with `--segments`, and retain the word artifact separately for cues and review.

The imported plan retains `alignment.schema` (`mental-world-alignment-import/1`), `alignment.path`, `alignment.sha256`, `alignment.script_path`, the full original `alignment.document` and the declared `verification_scope`. Imported sections identify the source artifact hash and source segment index in `alignment_source`. Validation rechecks the artifact, original audio/script and its applicable recognition/energy provenance even without `--verify-audio`; changing the basis or word/segment data does not create new evidence. Keep an authored chapter record separate from these source timings. Source word-frame fields stay on the artifact's recorded FPS; when the timeline FPS differs, convert the original word seconds again rather than copying those frame numbers.

Available alignment engines are `auto`, `approximate`, `faster-whisper` and `whisper-cpp`. The default `auto` uses the approximate route when no model was explicitly configured. With configured local assets, it attempts the supported local engine and records any allowed fallback reason. Explicit recognition-engine requests fail on incompatible input or a transcript mismatch instead of silently returning estimated timing under the requested name.

```bash
python3 scripts/align_words.py --audio assets/voice/Voiceover_Master.wav --script script.txt --engine faster-whisper --model /absolute/local-models/whisper-ct2 --model-license /absolute/local-models/whisper-license.txt --fps 30 --output direction/words.json
python3 scripts/align_words.py --audio assets/voice/Voiceover_Master.wav --script script.txt --engine whisper-cpp --whisper-cpp /absolute/tools/whisper-cli --model /absolute/local-models/ggml-model.bin --model-license /absolute/local-models/whisper-license.txt --fps 30 --output direction/words.json
```

These paths must already exist; the commands do not acquire models or licences. The faster-whisper route needs a complete local converted model directory, including the tokenizer/configuration it requires. The whisper.cpp route needs a compatible local model file and native CLI executable. Pass `--ffmpeg`/`--ffprobe` when the local decoding/measurement tools are outside `PATH`.

```powershell
py -3 scripts/align_words.py --audio "assets\voice\Voiceover_Master.wav" --script "script.txt" --engine approximate --ffmpeg "C:\Tools\FFmpeg\bin\ffmpeg.exe" --fps 30 --output "direction\words.json"
py -3 scripts/align_words.py --audio "assets\voice\Voiceover_Master.wav" --script "script.txt" --engine whisper-cpp --whisper-cpp "C:\Tools\Whisper\whisper-cli.exe" --model "C:\Local Models\ggml-model.bin" --model-license "C:\Local Models\whisper-license.txt" --fps 30 --output "direction\words.json"
```

The alignment artifact uses schema **`mental-world-word-alignment/1`**. Keep its exact source audio/script paths and hashes, timing basis, method, word records, phrase segments, `frame_conflicts` and parameters. Recognition methods are `faster_whisper_recognition_matched_script` and `whisper_cpp_recognition_matched_script`; the fallback is `energy_phrase_syllable_distribution`. Recognition's raw timestamp sidecar, model/runtime provenance and its hash are part of the evidence. Keep the local model and licence files available too: later validation rechecks those file hashes. A missing or changed sidecar cannot be replaced by a prose claim that recognition ran.

The CLI returns exit **0** when it writes an artifact and **2** for input, decode or inference errors. Exit 0 does not mean all word cues fit the frame grid: review `frame_conflicts` and the method's stated limitations before scheduling type. Silence cannot supply estimated spoken-word timing.

### Python integration

With this skill's `scripts/` directory on the import path, the supported producer and validator signatures are:

```text
align_words.align_audio(audio_path, script_path, *, output_path=None, fps="30",
    engine="auto", model_path=None, model_license=None, whisper_cpp=None,
    ffmpeg=None, ffprobe=None)
align_words.validate_alignment(data, *, audio_path, script_path=None,
    base_dir=None, ffmpeg=None, ffprobe=None)
plan_timing.build_aligned_plan(narration, alignment_path, *, script_path=None,
    fps_value="30", shots_override=None, override_reason=None, bpm_value=140,
    ffmpeg=None, ffprobe=None)
```

`align_audio` returns the artifact dictionary. `output_path` can be omitted for an in-memory approximate result; recognition requires it so the raw evidence sidecar is retained. `validate_alignment` returns the same artifact after checking its source audio, method-specific evidence and regenerated word/phrase/frame fields. Pass the exact script path to also recheck that file's bytes; without it this lower-level API checks the embedded script text/hash. Pass the artifact's parent as `base_dir` so relative recognition sidecar paths resolve correctly. Validation does not rerun recognition or certify its acoustic accuracy.

For a timing plan, call `plan_timing.measure_audio` on the actual source, then pass its returned narration record and the saved artifact path to `build_aligned_plan`. This importer always resolves and checks the exact script file, through `script_path` or the artifact's recorded path. It returns a plan using the unchanged formula and allocation. Validation or infeasibility errors must be resolved openly, not caught and replaced by invented timestamps.

### Local recognition evidence is not arbitrary-transcript forced alignment

`align_words.py` works from the actual narration file and the exact approved script. Its optional recognizers provide word timestamps from recognized speech; the adapter accepts those timestamps as `audio_alignment` only when the **complete normalized recognized word sequence matches the known script**, in order, with valid chronological timestamps. Keep the recognized output and its provenance. Do not splice estimated words into a partially matching transcript and label the mixture aligned.

This distinction resolves the brief's use of “forced alignment”: the supplied Whisper runtimes expose recognition timestamps, not a guarantee that an arbitrary supplied transcript was force-aligned correctly. Normalization is a comparison rule, not permission to change the approved spoken words. A number, name, omitted word or mismatch must be corrected in the recording/transcript evidence or explicitly use the approximate route. An initial prompt containing the script is not proof that the audio said it.

The optional adapters require an existing local model, its licence evidence and compatible installed code. They must not resolve a remote model name, download a tokenizer/model, call a hosted recognizer or add a connector. A package's presence alone does not supply weights or grant model rights. Keep the non-model fallback available and disclose real-inference limits when only adapter-contract tests ran.

Primary implementation references are the [faster-whisper word-timestamp documentation](https://github.com/SYSTRAN/faster-whisper#word-level-timestamps) and [whisper.cpp's experimental word-timestamp documentation](https://github.com/ggml-org/whisper.cpp#word-level-timestamp-experimental). The upstream examples can include model downloads; those examples do not override this skill's already-local-files policy. The [faster-whisper constructor source](https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/transcribe.py) is the reference for local-files-only loading behavior.

### OpenAI Whisper knowledge and supported offline routes

The upstream [OpenAI Whisper implementation](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/whisper/transcribe.py) exposes word timestamps from cross-attention and dynamic time warping. This is useful recognition evidence, subject to the complete-script comparison and review rules above. It is not a promise that a supplied sentence was spoken. This reference adopts that local timing technique; it adds no required recognition runtime or model.

Use the supported `faster-whisper` or `whisper-cpp` commands above when their installed runtime and compatible local model are already available. They are the optional local alternatives to the original Whisper runtime. Runtime speed and accuracy depend on the particular model, hardware, language and recording; measure them on the actual project before making a performance claim.

| Available local material | Supported production action |
| --- | --- |
| Complete converted faster-whisper model directory, installed package and licence evidence | Select `--engine faster-whisper` with that exact directory and its local licence file. The adapter uses local-files-only loading and records the model files. |
| Compatible whisper.cpp `.bin` model, installed native CLI and licence evidence | Select `--engine whisper-cpp`, passing the exact executable, model and licence paths. Keep its raw word-level output. |
| An original OpenAI Whisper checkpoint or an externally exported transcript only | Preserve it as separate research/review evidence. This CLI has no `--engine whisper` option and no arbitrary recognized-word JSON import. Do not relabel that file as a validated alignment artifact. Use the approximate route until a supported local runtime/model is supplied or a separately reviewed adapter is implemented. |
| No compatible installed recognition runtime/model | Select `--engine approximate`; keep its uncertainty label and perform the required speech review. |

The upstream [model loader](https://github.com/openai/whisper/blob/86098128c0b4f24f0e2aa2994de830614b474227/whisper/__init__.py) accepts either a model name or a checkpoint path. A model name can trigger a weight download. If the original runtime is used separately for an authorized local investigation, require an existing checkpoint path and local dependencies; never substitute a model name, fetch missing files, or treat a cached package as proof that a model exists. An original checkpoint, a converted faster-whisper directory and a whisper.cpp model are different formats. Passing one to another engine does not convert it.

Preserve the original recognition output, model/runtime identity, exact audio hash, script revision and any manual corrections. Keep unverified recognition separate from the hash-bound artifacts produced by `align_words.py`. The normal importer continues to accept only its supported schema and evidence; no documentation example relaxes that contract, changes narration duration or alters the approved shot-count formula.

Source: `openai/whisper`, commit `86098128c0b4f24f0e2aa2994de830614b474227`, MIT. The original notice is retained in [openai-whisper-LICENSE.txt](../../../third_party/licenses/openai-whisper-LICENSE.txt); adoption scope is recorded in the repository's `SOURCE_NOTES.md`. No upstream implementation or model weights are bundled by this addition.

### Approximate energy/phrase/syllable timing

When compatible local recognition is unavailable, the fallback analyzes audio energy to find candidate phrase regions, then distributes the known script words proportionally using a written-word syllable heuristic. It uses 20 ms analysis windows with DC-removed RMS, an energy threshold, 180 ms short-gap merging and 20 ms candidate-region padding clipped to the measured audio endpoints. This padding changes estimated region boundaries, never the narration file or formula duration. Every resulting word and phrase remains **`approximate_alignment`**. Energy establishes activity and rough pauses; it does not recognize words, prove the transcript, identify semantic stress or choose the correct dramatic cut. The written-word weighting is an English-language heuristic; inspect other languages manually instead of implying language-independent syllable recognition.

Review punctuation, breath pauses, names, numbers, acronyms, language and unusually fast/slow words manually. Music, noise, mouth clicks and sustained tones can also create energy regions. Keep the original audio samples and duration unchanged. Do not trim silence, add padding, manufacture source confidence or label a precise-looking decimal timestamp as precise speech evidence.

Use candidate phrase boundaries to find inspection windows; use the actual script logic and verified speech for final cuts. Word highlights and SFX may initially follow rough cues, but final synchronization claims require manual speech checks or stronger actual evidence. Record corrections, the reason and original values; do not overwrite the original alignment artifact without preserving its prior version/hash.

### Convert word seconds to frames without changing evidence

Use the exact project FPS and nearest half-up rounding for internal cues. This small arithmetic example does not claim an actual recorded word occurred at these times:

```python
from fractions import Fraction

def half_up(value):
    if value < 0:
        raise ValueError("Timeline cues must be nonnegative")
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)

fps = Fraction("30")
start = half_up(Fraction("1.025") * fps)  # 31
end = half_up(Fraction("1.300") * fps)    # 39, exclusive
if end <= start:
    raise ValueError("Word has no representable frame interval; resolve explicitly")
```

Compositor type cues use `text`, `start_frame` and `end_frame` on this **global** clock. Choreography `word_cues` use `word` and **shot-local** start/end frames, so subtract the actual shot start once. Preserve the original seconds and hash-bound word record alongside both. The final picture endpoint still uses `ceil(narration seconds × FPS)`; cue rounding does not change formula T or the total count.

Flag zero-frame words, quantized overlaps and words that cross shot boundaries. Do not silently clamp or stretch them, erase a word, reset the incoming shot's clock, or move a spoken number onto a music beat. Resolve the composition/cut schedule explicitly while preserving count and coverage. The same phrase may remain visible through distinct shots only under the existing uninterrupted-read-group contract.

For a selected stressed word, record its source start, scheduled highlight frame and measured error. Show a color block, underline or controlled scale pop within **±2 frames** of the verified start, then inspect the actual output. Matching an approximate timestamp exactly does not establish audible synchronization. Keep the full phrase readable for at least **0.25 s + 0.3 s per visible word**, or a longer project minimum. A brief highlight interval does not replace that complete-copy hold.

Keep sound placement on the audio sample clock: convert source seconds directly to sample positions at the output sample rate. Use a video-frame offset only when the authored sound intentionally leads or follows a visible cut. Phrase/cue metadata supports the SFX map; it does not supply all camera, transition and graphic sounds automatically.

### Offline energy-fixture example

This runnable example deliberately contains **tones, not spoken words**. It proves the local energy/measurement/import path can run without a model or network. Its assigned words remain approximate and must never be cited as recognition, listening or narration-quality evidence. Save the following as `make_energy_fixture.py` in a new project directory:

```python
import math
from pathlib import Path
import struct
import wave

rate = 48000
regions = ((0.0, 1.8), (2.1, 3.9), (4.2, 6.0))
pcm = bytearray()
for n in range(6 * rate):
    t = n / rate
    value = 0.0
    for j, (start, end) in enumerate(regions):
        if start <= t < end:
            envelope = max(0.0, min(1.0, (t - start) / 0.01, (end - t) / 0.01))
            value = 0.2 * envelope * math.sin(2 * math.pi * (180 + 40 * j) * t)
            break
    pcm.extend(struct.pack("<h", round(value * 32767)))
with wave.open("energy-fixture.wav", "wb") as output:
    output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
    output.writeframes(pcm)
Path("fixture-script.txt").write_text("One. Two. Three.\n", encoding="utf-8")
```

Use the actual installed motion-skill path for `MOTION_SKILL_DIR`:

```bash
python3 make_energy_fixture.py
python3 "$MOTION_SKILL_DIR/scripts/align_words.py" --audio energy-fixture.wav --script fixture-script.txt --engine approximate --fps 30 --output approximate-words.json
python3 "$MOTION_SKILL_DIR/scripts/plan_timing.py" --audio energy-fixture.wav --script fixture-script.txt --alignment approximate-words.json --fps 30 --bpm 140 --output fixture-timeline.json
python3 "$MOTION_SKILL_DIR/scripts/validate_timeline.py" fixture-timeline.json --verify-audio
```

The six-second source is a measurement fixture. The approved formula at 140 BPM yields five counted-shot slots; it does not create five meaningful shot designs. Inspect the reported `approximate_alignment` basis and all diagnostics. For a real production, substitute the actual narration and exact approved script, then complete semantic direction, audible cue review and the existing uniqueness/continuity gates.

## 4. Allocate frames and actual shots

Total frames equal `ceil(narration duration × FPS)`, covering the final partial audio frame without padding the narration or changing formula T. This endpoint policy is shared with the choreography validator. FPS may be an integer, decimal or rational such as `30000/1001`; the manifest retains its exact numerator/denominator. Internal cue boundaries use nearest half-up frames. The final section ends at the total frame endpoint.

The default allocator gives at least one shot to each explicit section/gap and distributes the remaining shots by bounded largest remainders using `duration × supplied importance`. Within each window it divides the available frames exactly, with a minimum of one frame per shot. Importance changes shot allocation inside fixed windows; it does not shift or lengthen the narration.

Each shot has a unique ID, `kind: shot`, source section/text, integer start frame, exclusive end frame, positive frame length, derived seconds and pending transition. Zero-based `[0,32)` corresponds to inclusive viewing frames 1–32.

A director may redistribute exact frame boundaries after planning, provided the count, source mapping, section coverage and complete timeline remain consistent. Update each section's shot count and describe that authored allocation. The validator accepts such a reallocation; it does not claim the helper selected the visuals.

Too few frames for the required shots, too many supplied windows for the count or more than 100,000 materialized shots produces an explicit infeasibility result. Those are implementation/production constraints, not a return to the superseded exponential. Very long calculations remain mathematically bounded even when a whole shot list would be impractically large.

## 5. Use the music grid

The exact quarter-note beat interval is `60 / BPM` seconds. The helper uses an explicit **4/4 production default**, so a bar is `240 / BPM` seconds. Meter is not inferred from BPM or narration. At 140 BPM these are `3/7` and `12/7` seconds respectively.

Beat/bar timestamps start at timeline zero; their nearest frame is calculated independently. Quantizing visual frames does not change the audio clock. Speech and cuts need not fall on every beat. For more than 100,000 beat events, the grid remains a checked parametric sequence with its exact count rather than consuming excessive memory. A numerically positive but physically meaningless tempo whose beat interval exceeds finite output range is reported as infeasible.

## 6. Direct and validate

Choose transitions from script meaning, not from a repeated cycle. The accepted IDs are `fade`, `dissolve`, `foreground_match_cut`, `wipe`, `iris` and `passing`. The third preserves the user's foreground-specific transfer separately from a whole-frame dissolve.

```json
{"id":"foreground_match_cut","duration_frames":0,"reason":"The seed transfers into the next frame at the same focal anchor."}
```

If supplied, a transition duration must fit both adjacent shot windows; it never adds extra runtime. A cut can have zero transition frames with motion continuity in its surrounding shots. The final shot has `transition_to_next: null`; a final fade is internal to that shot.

```bash
python3 scripts/validate_timeline.py timeline.json --verify-audio
python3 scripts/validate_timeline.py timeline.json --require-directed --verify-audio --output timing_validation.json
```

For a relocated identical audio file, use `--audio /new/path/Voiceover_Master.wav`. Audio verification remeasures and checks SHA-256 using the same available-tool policy; pass `--ffmpeg`/`--ffprobe` when required. Record the actual verification method and any precision difference rather than treating rounded metadata as an exact-sample match. Structural mode reports pending transitions; directed mode rejects them. Both check the approved formula, BPM/grid agreement, exact frame coverage, positive shot frames, unique IDs, source text/windows and permitted transitions. Neither certifies actual rendered-shot distinctness, beauty, intelligibility, final playback or psychological influence.

For an imported alignment plan, `--alignment` and `--script` select relocated **identical-byte** artifact and script files. They do not authorize changed source timings or a different narration. Keep recognition sidecars with the artifact at the paths its provenance requires:

```bash
python3 scripts/validate_timeline.py timeline.json --audio /new/project/assets/voice/Voiceover_Master.wav --script /new/project/script.txt --alignment /new/project/direction/words.json --verify-audio
```

## 7. Regression checks

```bash
python3 scripts/timing_test.py
python3 scripts/timing_test.py --audio /absolute/path/Voiceover_Master_24s.wav --output timing_checks.json
```

The standalone suite has 66 checks, including every approved table case, alternate BPMs, exact decimal floors, subminimum/zero cases, invalid numbers, large-duration behavior, explicit overrides, source provenance, rational FPS, frame gaps, missing/duplicate shots, invalid transitions, altered equation/grid metadata and the distinction between caller-supplied and approximate timing. The optional audio argument must be an actual 24-second measurement fixture; it adds four checks, including audio hash mismatch and a measured CLI round trip, for 70 total. All-six-transition coverage in a test fixture is test data, not a creative recommendation or evidence of a rendered film.
