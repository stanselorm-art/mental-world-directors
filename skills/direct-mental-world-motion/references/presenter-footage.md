# Presenter footage

Choose `presenter` for footage supplied for the project. Keep the original recording read-only. A performance, a cut and a graphic track are separate assets. A test signal can validate timing, routing and the edit system. Only the speaker or editor can approve an actual reading.

## Prepare the source

Use an aligned constant-frame-rate recording with its audio beginning on picture frame zero. Confirm sync and the usable dialogue channel before selecting a take. Keep the room tone. If the recording has a drifting clock, return it for an aligned master at real speed. The Python modules in `scripts/presenter/` use FFmpeg. An optional ffprobe executable reads stream metadata. Without it, FFmpeg decodes and checks every picture timestamp. Add the motion skill's scripts directory to your Python import path. The [executable example](../../../examples/presenter-demo/run.py) uses these functions directly.

1. Supply `words` as an ordered list of dictionaries containing `word`, `start` and `end` in source seconds. Use the aligned recording and review quiet consonants. Supply `clips` as candidate sentence windows with unique `id`, source `start` and `end`, `sentence`, and `role` of hook, body or close. Mark `mic_test`, `complete` and a common `group` for alternate readings as necessary.
2. Call `media.index_clip(source, bin_path, words, note)`. It records a SHA-256 directory, a nine-frame contact sheet, stream length and frame rate, integrated loudness and room floor before processing. An exact match reuses its measurements. Similar reduced images at comparable duration raise an alternate-export warning. Inspect both takes before discarding anything.
3. Call `edit.select_takes(clips)`. It proposes the last finished reading per group and flags alternatives, fragments and microphone checks. Check whether the last reading actually delivers the intended emphasis. Save the accepted ID-to-role mapping and reasons.
4. Inspect `edit.scan(media.audio(source), words, review_folder)`. Each possible repeated word, hesitation or unexplained sound has its own excerpt with up to 400 ms either side. Use a decision dictionary keyed by excerpt filename. Give each entry an `action` of keep or remove and a `reason`. Keep uncertain sounds. Pass the result through `edit.approve_removals(flags, decisions, words, fps)`. Save those source-frame spans. Rounding into any other protected word stops the cut.

## Find air by ear and energy

Use the cached `levels.npy` with `edit.plan(curve, words, clips, fps, preset, selection=roles, removals=approved)`. Each value measures 48 samples at 48 kHz. We estimate room tone from the 75th percentile outside the word windows. We open at 8 dB above that floor and follow quieter edges back toward the room to preserve consonants. The neighbouring source windows limit the search even when a take was dropped. A word belongs to the window with the largest overlap. Clip boundaries are whole frames. Recheck any suspicious time or missing word by listening before approval.

| Pace | Lead, ms | Tail, ms | Cut pauses over, ms | Breath, ms |
| --- | ---: | ---: | ---: | ---: |
| Tight | 12 | 40 | 120 | 60 |
| Natural | 24 | 65 | 230 | 110 |
| Relaxed | 36 | 115 | 420 | 175 |
| Documentary | 72 | 245 | 950 | 420 |

Render four short comparisons with `edit.render(source, timeline, destination)` for each new speaker. Let the speaker choose once. These choices only alter pauses. The retained source and edit spans must have equal frame counts. Do not speed up, ramp or pitch-shift dialogue. Three-millisecond tapers protect the joins. Two-pass loudness processing and a 192 kHz limiting stage precede the final 48 kHz encode.

Use the approved shot equation on the measured edit for the visual plan. A performance trim alone does not decide a new shot or change transition semantics. Preserve the three layers as the photographed environment, the changing action and the explanatory foreground.

## Measure the cut and inspect the eyes

Use `verify.measure(master, out, palette=palette, font=font_path)` to try a local face mesh or local cascade resources. If unavailable or uncertain, extract a still with `media.frames(master, [i])[i]` and pass `frame=i, points=[head,eyes,mouth,chin]`, each point an (x, y) pixel pair on that still. Check the drawn grid, feature lines, eye crop, title and caption bands. A change of master invalidates the geometry hash. Recheck extremes of movement before approving a fixed baseline.

Call `verify.verify(source, master, timeline, geometry, last_source_word_end, out)`. The six checks cover dropped-only audio at each edge below −32 dBFS, median lead below 60 ms and maximum below 400 ms (135 and 650 ms for documentary), each join step below half the recording's 99.9th percentile, −14 LUFS ±1 with true peak under −1 dBTP and no clipping, eye contact, and at least 150 ms after the last word. The eye sheet starts with hook frame zero and continues with each clip's last three frames. Check for a blink and a departing gaze. Supply `eyes_review` with the exact `master_sha256`, `hook_open`, `lens` and an inspection `note`. Missing review leaves this gate open. Fixed synthetic eyes alone can be compared to their known open drawing. Move a boundary and repeat all checks, or call `verify.gaze_hold(master, destination, last_good_frame, through_frame)` for a brief picture-only hold, then remeasure.

## Author the graphics

Use `presenter.lint_overlays.write_plan` to produce editable `visual-plan.md`. Each idea gets a JSON record and a separate `approved:` line identifying the actual decision. Keep that line empty until reviewed. The approval lock covers the entire file. For every row record the following.

- Supply zero-based `first`, `beat_word` and `last` indices into the edited words. Include `first_word`, `last_word`, `first_frame` and `last_frame` for review. Use integer edited frames throughout, with exclusive ends. `start`, `beat` and `end` are the graphic events.
- Record the `object`, `mechanism`, `sound`, `label`, argument `turn` and `job`. A job can be naming, proof, teaching, structure, humour or the final cta. Use the `beats` clock for discrete changes, `run` for rate and `still` for reading.
- Match the `claim`, `media` and `evidence`. Use an actual artifact crop or a licensed photo for real material, with the rights entry for a physical item. A measured value needs the sourced table and chart. A drawing can explain a mechanism. For invented data, set `illustrative_values` and display its `honesty_tag`. Log an unsuccessful search. On a reprise, name the earlier object in `reprise` and change its state.
- Enter no earlier than the trigger and within 300 ms. Leave on the last word, with 600 ms after the final beat. A stale card beyond 1.2 seconds is flagged separately. Reserve the closing interval for the speaker and call to action, including a brief tail. Every label word must occur in the transcript. Shorts use a six-second maximum gap. For documentary use the agreed gap from the look profile.

A wide master supports `presenter`, `side` (two-thirds artwork), `lower` and `visual`. A vertical reframe supports `presenter`, `split` above the speaker and `visual`. Frame the speaker for the intended uncovered area first. Change layouts when the argument turns. `graphics.compose` validates every row before allocating the transparent track. It uses the brand motion profile for a single moving boundary, checks full coverage on every visual-only frame and logs each panel extent. The optional `masks` directory must contain frame-indexed eight-digit grayscale PNGs from an available segmentation pass, white for the person. Without it use the rectangular panel. Graphics come from a supplied drawing function on an RGBA layer. FFmpeg composites this layer over the cut and copies sound. `graphics.untouched` compares uncovered luma pixels in every decoded frame against the measured master, requiring at least 40 dB aggregate and per frame.

For a changed edit, use `edit.retime(events, old, new, fields)` to map approved integer anchors through their exact source frames. Name all timed fields, including caption events. If an anchor was cut, resolve that conflict explicitly. Keep the approved copy and design.

## Review the hook

Keep one locked `hook.json` through `graphics.lock_hook`. Put the whole payoff on frame zero in at most two measured lines, with its digit where applicable. Show the first object within half a second. Clear the title between 2 and 2.5 seconds and isolate the punch. `graphics.package_hook` extracts a four-second preview and the opening, final title and punch stills beside the text. Review the actual encoded file and the whole cut before release. Keep observations about listening separate from technical checks.
