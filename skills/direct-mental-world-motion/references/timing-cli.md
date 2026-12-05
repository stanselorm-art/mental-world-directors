# Narration measurement and the approved bounded timing formula

## Contents

1. Measure real narration.
2. Evaluate the approved formula and adjustable BPM.
3. Separate audio alignment from authored shot windows.
4. Allocate frames and actual shots.
5. Use the music grid.
6. Direct and validate.
7. Run regression checks.

The timing helpers use Python's standard library. FFprobe is preferred but optional: supported PCM WAV narration can be measured exactly without it, and FFmpeg supplies a labeled metadata fallback for other formats. See `production-tiers.md` for environment detection and tool resolution. These helpers do not synthesize speech, recognize words, infer mood, choose transitions, generate imagery or render video. They produce inspectable timing scaffolds containing actual **shot records**, not animation events renamed as shots.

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

Allowed bases are `audio_alignment`, `authored_visual_window` and `supplied_unspecified` (default). `audio_alignment` is caller-supplied evidence, not alignment performed by this helper. For a film, retain actual voice spans separately from authored chapter boundaries. A chapter can begin before its spoken phrase and include its visual hold without pretending those boundaries were measured word timings.

Sections must be chronological, nonoverlapping, positive-duration and within the narration master. Exact source fractions are retained and frame boundaries are half-up rounded. Gaps become labelled `unassigned_gap` windows; no words or visual meaning are inferred. Subframe gaps are recorded separately. A script section too short to occupy a frame is reported as infeasible.

Use authored continuous chapter windows when individual speech pauses should not create separate shot windows. Do not fabricate audio alignment to remove gaps. Without supplied sections, the helper creates one `UNALIGNED` scaffold, explicitly requiring semantic alignment.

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

## 7. Regression checks

```bash
python3 scripts/timing_test.py
python3 scripts/timing_test.py --audio /absolute/path/Voiceover_Master_24s.wav --output timing_checks.json
```

The optional audio argument is specifically a real 24-second measurement fixture. The initial updated suite passed 66 checks, including every approved table case, alternate BPMs, exact decimal floors, subminimum/zero cases, invalid numbers, large-duration behavior, explicit overrides, source provenance, rational FPS, frame gaps, missing/duplicate shots, invalid transitions, altered equation/grid metadata, audio hash mismatch and a complete measured CLI round trip. All-six-transition coverage in a test fixture is test data, not a creative recommendation or evidence of a rendered film.
