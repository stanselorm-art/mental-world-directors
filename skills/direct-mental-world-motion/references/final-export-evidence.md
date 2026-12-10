# Fresh production and evidence from the delivered film

Use this workflow for complete films and fresh remakes. Keep the approved formula, brand system, uniqueness contract and current tool capabilities. The successful Spearix production is a quality reference; its duration, format, voice and specific mechanisms are not defaults for unrelated briefs.

## Fresh-remake asset contract

When the user requests brand-new elements or prohibits previous generated work, start a separate production and preserve the older one. Create fresh hero artwork, world plates and authored scene compositions. Do not substitute old generated images, crops, recolors, traced silhouettes, flattened scene exports or edits seeded with an earlier generated image. Retain the approved original identity inputs—supplied logo, real font files, palette and brand rules. Reusable nonvisual timing/rendering utilities and basic drawing primitives are different from reusing a finished shot design.

Record original brand inputs separately from newly generated production art. For each generated asset record its visible role, prompt or prompt summary, available generation/source identifier, actual file path and SHA-256, dimensions, transparency and any preparation. Inspect the actual asset and its composited result. Retain separable backgrounds, cutouts, masks, exact native type and editable geometry.

When an earlier-art baseline is available, check exact byte reuse as supporting provenance evidence. A different filename or hash does not prove perceptual originality, and new artwork does not make an unchanged arrangement a new shot. Preserve the user's freshness instruction in any delegated asset brief. For a requested matching campaign adaptation, record the specifically authorized reuse instead of imposing a fresh-remake rule on every task.

## Resolve rendering defects with sequential evidence

An isolated still can look correct while an encoded transition loses geometry. Reproduce an observed defect in a short sequential range using the actual scene hierarchy, transition, fonts, assets and relevant render settings. Use exact decoded frames to locate the failure. Avoid concurrent heavy browser renders that could contaminate diagnosis or exhaust resources.

Make the smallest supported repair. In the accepted Spearix remake, a separate composited container around affected SVG paint surfaces removed observed rectangular erasures. That is a case-specific tested remedy, not proof of a universal browser cause or a requirement to wrap every SVG. Preserve coordinates, object actions and intended stacking while testing a paint fix. Verify line gradients at their real orientation and extent; a degenerate object bounding box can require appropriate user-space gradient coordinates.

Inspect the repaired sequence and its joins, finish any related confirmed corrections, then render the integrated film. A clean targeted clip does not approve an older full movie. Preserve rejected exports and findings as historical evidence. Stop optional testing after the concrete issue is resolved and the required gates pass.

## Freeze, render, extract, review, bind

1. Freeze the actual renderer entry points, scene components, fonts, assets, audio, timing/copy/transition ledgers and dependency lockfile by path and hash. Do not hash an evidence-bearing manifest into itself; bind its plan using the existing validator's canonical plan digest.
2. Render the complete movie with final overlays, transitions and sound. Verify actual dimensions, FPS, decoded frame count, audio format and stream endpoints against this project's delivery specification—not the Spearix example's constants.
3. Decode that movie using exact zero-based frame indexing. Save the movie hash, plan snapshot, actual command, frame/PTS mapping, native media properties and image hashes. Keep the evidence for a changed movie in a fresh directory. Use lossless native-resolution image files for final finishing review; a quarter-size proof, upscaled preview or contact sheet is not native evidence.
4. Review at least one native-resolution frame from every shot **in addition to** the whole-film comparison overview. Preserve the existing minimum of three distinct action-state samples per shot, or all frames of a shot shorter than three frames. Inspect every adjacent handoff's complete native-resolution boundary window, from `start_frame - 1` through `end_frame`, inclusive, and state which frames were actually inspected. For corrected contact or intermittent-paint cases, inspect the complete short shot sequence and its affected joins. Contact-sheet thumbnails cannot establish fine texture, blur, grain, alpha edges or the absence of a one-frame defect.
5. Record literal observations and `pass`, `fail` or `unverified` for the actual scope. Separate frame review, continuous playback, transcript alignment, numerical audio checks and listening. Extraction and schema validation never create artistic pass decisions.
6. Recheck revised shots, both adjoining boundaries and affected visual comparisons in the new integrated movie. Preserve old failures. Exact-frame hash matches can help triage unchanged evidence only with manual acknowledgment and unchanged comparison context; never automatically promote old reviews.
7. Verify frozen inputs remained unchanged and bind accepted observations to the exact current movie and indexed images. Run the existing final shot-design gate and automated quality triage, keeping their integrity findings separate from actual artistic judgments. Include all nine evidence-backed self-scores from `documentary-grade.md`, with `null`/`unverified` for uninspected categories and explicit below-target limitations. Package the active evidence with the editable project and clearly label historical records.

Use `scripts/extract_review_evidence.py` for portable extraction:

```bash
python3 scripts/extract_review_evidence.py VIDEO.mp4 direction/Shot_Design.json \
  --out verification/final-review \
  --full-shots S04,S18 \
  --extra-frames 120,121,122 \
  --full-resolution
```

Replace example IDs and frame numbers with the current manifest's real values. Omit the optional full-shot/extra-frame arguments when not needed. The helper derives frame rate, duration and shape from the current manifest/media, extracts every boundary window from `start_frame - 1` through `end_frame`, and preserves aspect ratio. `--full-resolution` saves selected decoded movie frames at their native dimensions as lossless PNG; contact sheets remain overview JPEGs. It uses declared action landmarks when supplied, otherwise honestly labeled generic samples. It supports short shots and does not impose 100 shots, 4,300 frames, portrait geometry or an end-minus-13 hold.

Without `--full-resolution`, the existing `--max-edge 960` default is a reduced JPEG preview route. It is useful for iteration, not final native-resolution finishing evidence. A boundary contact sheet uses sparse thumbnails for navigation; its companion individual files contain the complete boundary window. Inspect those native files/window, not just the sheet, and do not describe the extraction index as a record of viewing. Native resolution means the actual delivered master dimensions; reviewing a genuine 320 × 180 test clip does not establish 1080p or 4K production quality.

The helper requires FFmpeg and Pillow, a `mental-world-shot-design/1` manifest, and constant-rate square-pixel media without display rotation. FFprobe is optional: when absent, FFmpeg metadata and sequential decoded-frame evidence provide the fallback. Rounded `ffmpeg -i` duration metadata is labeled and cannot substitute for exact decoded frame counts or presentation-time checks. For associated narration-timing checks, supported PCM WAV duration uses Python's exact sample-frame count divided by sample rate when FFprobe is absent; this does not make an audio-only WAV a video-extraction input. The evidence records the actual method and precision; unsupported or unverifiable media stays rejected or unverified rather than weakening an existing gate.

Relative presentation times are checked against the exact frame grid. The permitted timestamp error is the smaller of **one source clock tick plus 1 microsecond** and **half a frame**. The clock-tick allowance accounts for subtraction of quantized timestamps; its half-frame cap prevents a coarse time base from concealing misplaced frames. Frame count and strictly increasing timestamps are checked separately. This tolerance does not resample the movie or authorize off-grid editorial timing.

Use `--ffmpeg /absolute/path/to/ffmpeg` and optional `--ffprobe /absolute/path/to/ffprobe` for explicit native executables. Resolution then falls back to `FFMPEG_PATH`/`FFPROBE_PATH`, `FFMPEG`/`FFPROBE`, and `PATH`. Native Windows `.exe` paths containing spaces are supported; `.bat`/`.cmd` shims are rejected with guidance to the actual binary. See `production-tiers.md` for the portable preflight and examples.

The extractor supports a one-frame opening or single-shot one-frame movie. A terminal one-frame shot in a multi-shot film cannot satisfy the existing manifest's required post-transition frame; resolve that timeline constraint rather than claiming the helper overrides it. Use a new or empty output directory and inspect any reported failure before relying on its evidence.

Its index is extraction evidence, not the final `evidence` object accepted by `validate_shot_design.py`. Add actual shot/comparison/boundary observations and bind file references through the existing evidence contract. Do not invent observations to make a validator pass. Use playback when available; if it is unavailable, report the inspected frames and leave normal-speed pacing/listening claims unverified.

Run the warning-oriented scan against the same final movie and plan:

```bash
python3 scripts/quality_triage.py VIDEO.mp4 direction/Shot_Design.json \
  --annotations direction/Quality_Annotations.json \
  --output verification/quality-triage.json
```

Omit `--annotations` only when its unavailable categories can remain explicitly unverified. `quality-triage.md` defines the exact annotations, numeric thresholds, runnable local example and interpretation limits. Preserve the report's movie/plan hashes alongside the extraction index. A successful decode or zero warnings is not a visual-quality certificate. Review warnings at the reported frames/intervals, repair actual defects, then repeat the scan and artistic review on the changed integrated movie. No new user approval pause is required for these ordinary review-and-fix steps.

## Collage review evidence from preparation through delivery

Retain three distinct evidence sets for a collage film. Gate 1 shows the complete prepared asset supply on light and dark checkerboards. Gate 2 contains 24 native pre-render snapshots from the actual scene. Gate 3 comes from the final graded, encoded movie and adds 24 overview frames, four-frame strips across every showpiece transition and start/middle/end strips for every counted shot. A film shorter than a requested unique sample count supplies every available frame, with that scope recorded. These sets supplement the full native boundary windows and the other existing requirements above.

Use `gate1_sheet.py`, `collage_gate2.py` and `collage_gate3.py` from the scripts directory. Their `documentary-collage-evidence/1` envelopes bind the source plan/profile or movie, the real image inventory, dimensions and exact frame basis. Keep reduced sheets separate from native images. A sheet cell links to its actual source image and hash; inspecting a page establishes only what was visible at that page's resolution. Do not silently drop the linked native frames from a review inventory to obtain a pass.

Use the final file for `audit_motion.py`. Record measured changed-image FPS and the observed update frames alongside the expected profile cadence. A correct cut timestamp in JSON does not prove the encoded picture changed on that timestamp. Treat impossible or inconclusive cadence, scanline and motion measurements honestly; a static film, grain-only differences or missing source bindings cannot become a successful motion review merely by declaring a preset. Keep automatically detected cuts separate from the authored counted shots.

The optional benchmark comparison accepts only a retained ownership/approval declaration for that actual comparison file. It is not a downloader or permission to imitate a third-party film. Preserve its identity and the limited comparison question with the report.

Build the reviewer inventory with `collage_review.py`, open every required image, and write actual observations and exact-hash opening acknowledgments. Validate the finished report against the unchanged inventory. The validator checks evidence coverage and the required verdict format; it never authors a visual finding, opens images through a vision tool or assigns rubric scores. Store the review with the image inventory and movie/plan bindings. On a changed film or changed evidence image, produce a new review instead of reusing the old PASS line.

Keep the nine-category self-score, the independent review, technical motion measurements and the existing final acceptance result separately identifiable. A passing review of prepared assets or pre-render snapshots cannot approve a later movie; a final still review cannot establish audio quality or normal-speed pacing. The delivery note must state the actual inspected scope and any unresolved gate.

## Preserve editable sound and measured timing

Keep the authored narration master used for formula T separate from frame-rounded delivery stems and music tails. Align narration, music, SFX and ambience/room-tone delivery stems to sample zero and the same sample count derived from the picture duration. Verify their summed pre-master within the actual PCM rounding tolerance, then reproduce the recorded master-bus processing to verify the delivery PCM. A nonlinear loudness/limiting stage means the raw stem sum alone is not the final master. Preserve the exact processing graph, gains, measurement logs and reconstruction result as described in `sound-design.md`.

For an authored score, preserve MIDI or note/event data, the exact project-BPM clock, synthesis/mix controls and instrument licenses. Keep semantic SFX cue positions and source effects; align causal accents with the visible action and spoken emphasis. Keep private provider receipts and credentials out of the delivery package.

Measure the encoded movie's audio as well as the uncompressed mix. Independent transcription can check script preservation and alignment, while decoding and loudness/true-peak checks verify technical properties. None is a substitute for listening. Choose voice, instrumentation, target levels and delivery format for the current brief.
