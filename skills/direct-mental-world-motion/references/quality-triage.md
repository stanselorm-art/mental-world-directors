# Automated quality triage and actual-film review

Use `scripts/quality_triage.py` to locate suspicious regions in the **actual encoded movie**. It is an inspection aid, not an aesthetic judge. Its numerical findings cannot certify meaningful layers, beautiful materials, unique shots, smooth storytelling, truthful imagery, a good performance or a good mix. Preserve all timing, uniqueness, continuity, source-integrity and brand gates, the native-frame review in `production-qa.md`, and the nine-category rubric in `documentary-grade.md`.

The scan decodes every movie frame in presentation order at the movie's native dimensions. It measures the delivered, quantized RGB picture rather than the renderer's floating-point source or a quarter-size proof. Several metrics intentionally use a smoothed or reduced representation after this decode; their report names that method. Native-frame inspection is still necessary for edges, grain, blur, missing geometry and information the metrics do not understand.

## Run against the current export

Run these commands from `skills/direct-mental-world-motion/` with the project paths substituted:

```bash
python scripts/quality_triage.py output/film.mp4 direction/Shot_Design.json \
  --annotations direction/Quality_Annotations.json \
  --output verification/quality-triage.json

python scripts/extract_review_evidence.py output/film.mp4 direction/Shot_Design.json \
  --out verification/final-review --full-resolution
```

Use a new report path and a new evidence directory. Preserve the report with the exact movie and manifest it names. Explicit native executables can be supplied with `--ffmpeg "/absolute/path/to/ffmpeg"` and `--ffprobe "/absolute/path/to/ffprobe"`; native Windows `.exe` paths with spaces use the same quoted arguments. Do not substitute a `.bat`/`.cmd` shim or a network media URL. Defaults are `--timeout 600` seconds for the decode/analysis session and `--max-pixels 16777216` per native frame. Preflight, initial/final hashes and report publication add work outside that session timeout. The helper also bounds a scan to 2,000,000 frames, each input JSON to 64 MiB and each annotation category to 100,000 records. It streams numerical audits rather than retaining every decoded image. Exceeding a bound fails instead of silently analyzing a scaled or partial substitute. Resource and media-format failures need correction or an honest unverified result, not a fabricated clean finding.

Omitting `--annotations` permits picture measurements but leaves annotation-dependent categories unverified. Supply only annotations that describe the current movie. A clean report cannot be obtained legitimately by calling every dark region a fade, omitting visible labels from the inventory, or declaring unmotivated resets intentional. Record a real reason and inspect the resulting frames. Changing the movie, plan, annotations or masks requires fresh hashes and another scan.

### Bind authored collage layouts to the actual film

Pass the exact compositor scene and its completed native render receipt to inspect source geometry and copy automatically:

```bash
python scripts/quality_triage.py output/film.mp4 direction/Shot_Design.json \
  --scene direction/scene.json \
  --render-manifest render/checkpoint.json \
  --encode-report finish/encode.json \
  --output verification/collage-triage.json
```

The pipeline supplies these inputs itself in its `review` stage. For a standalone `compositor render --encode` output whose render receipt already contains its own complete `encode` record, omit `--encode-report`. A pipeline finish report is required when encoding was a separate stage. Its `picture_checkpoint_sha256` must match the exact checkpoint file supplied here. Both `--scene` and `--render-manifest` are required if any source-layout option is used.

This binding verifies the scene's complete value against the receipt's immutable input payload, its fingerprint, the recorded scene path, complete native master frame inventory, exact dimensions/FPS/count/shot intervals, every retained local asset hash, and the encode record's actual movie path and SHA-256. An identical copy at a different recorded path is not silently treated as the same job. Source files are checked again before report publication. This is an auditable renderer/encoder provenance chain; it does not independently reproduce all cached frames or prove that every source element remained visible in the encoded film.

Source-layout inspection uses the normal brand binding and physical-motion resolver. It counts actual authored text fields and examines rectangle, rounded-rectangle and vertical-stripe geometry; it does not ask authors to mark their own work as a banned card. Projected placement uses the renderer's camera and real corner/pivot projection at up to 64 recorded samples per shot: start, quarter, middle, tail start, last frame, and authored keyframe/physical event neighborhoods. All source text is counted even when a plane is invisible at those samples, with that visibility uncertainty recorded. Baked-image text and UI remain unrecognized. Missing source inputs leave `scene_evidence` and `annotated_checks.collage_layout` **unverified**, while the decoded pixel checks still run.

The following six collage warnings are candidates for inspection, never artistic pass/fail decisions:

| Warning code | Automatic evidence | Scope and limitation |
|---|---|---|
| `boxed_ui_side_border` | Opaque rectangular panel with a contrasting narrow vertical rectangle/line along a side; the actual paper-panel implementation of `document_callout`, `quote_card` and `lower_third` is also identified. | Bound source geometry/component code convention. Unrecognized baked-image panels need native review. |
| `pill_or_kicker_badge` | Rounded rectangle with radius ≥45% of its height and width ≥1.5× height; or a short, small label immediately above a horizontally overlapping headline at least 1.8× its font size; explicit pill/badge/kicker roles are retained too. | Source-layout heuristic, not OCR. A geometric resemblance needs contextual review. |
| `multi_sentence_text_wall` | Two or more punctuation-separated fragments of at least three words, or at least 40 words in one actual source text field. | Reading-burden heuristic. Short fragments, abbreviations and layout across several fields require judgment. |
| `source_footer_strip` | Actual source/citation/footnote field or role, or source-labelled/URL text whose sampled plane begins in the bottom 22% of the native frame. | Flags source text embedded as a strip; it does not assess whether a citation is true or detect rasterized footnotes. |
| `flat_untextured_background` | More than 20% mean near-flat native image area in the shot, using the existing texture metric. | A pixel texture proxy; it cannot identify a background semantically. Intentional negative space may trigger it. Fine noise is not proof of convincing material. |
| `static_hold_over_four_seconds` | A decoded structural hold longer than four seconds, using the grain-resistant pair/anchor measure. | A narrative hold can be justified after review; its measured warning and exact bounds remain visible even with a reason. |

When bound source inputs are present, the sidecar also retains `collage_scene_evidence.json` and `collage_layout_findings.json`. The latter records inspected layers, exact source copy/counts, projected sample bounds, uninspected raster/invisible cases and per-layer source-motion diagnostics. These reports contain the scene's supplied copy; handle them with the same care as the project itself.

### Last 40% motion and deliberate holds

For each half-open shot `[start, end)`, the measured tail begins at `start + floor(3 × (end − start) / 5)` and continues through `end − 1`. Every decoded tail frame contributes to `shots[].tail_motion` and the streamed frame journal. `last_40_percent_static` warns when every tail pair stays at or below the structural threshold **and** every comparison with the first tail frame stays at or below that threshold. Keeping a fixed tail anchor prevents slowly accumulating motion from disappearing merely because each individual step is small. Tail signatures use the same BOX reduction to at most 96×54 and 1 px blur as the existing motion metric. Changing fine grain does not satisfy residual motion. Exact identical-pixel counts remain separate from structural stillness; a one-frame tail is unverified because it has no pair to compare.

Where source evidence is available, the report also evaluates real projected corners and opacity, including camera movement, physical entrances/residuals, articulated pivots and perspective. It records every tail frame when the explicit budget permits, otherwise a labelled spread of samples: at most 2,048 poses per layer and 100,000 poses for the report. These are source diagnostics, not pixel tracking. They do not measure interior component animation, occlusion or visible narrative change, and **never suppress a decoded stillness warning**. Declared source motion alongside an encoded static tail is a useful discrepancy to inspect.

A deliberate whole-shot hold may be recorded in the film/plan-bound annotation file:

```json
{
  "id": "hold-after-disclosure",
  "shot_id": "S01",
  "start_frame": 144,
  "end_frame": 240,
  "reason": "Let the disclosed total remain still while the narrator finishes its consequence."
}
```

Place this record in `dramatic_holds` alongside the annotation file's real movie/plan hashes, FPS and total frame count. Bounds must be integer half-open frames inside that exact shot, and the reason must be nonblank and specific. A record covering the complete tail suppresses **only** `last_40_percent_static`; the measured tail, reason and `authored_exception_requires_review` status remain in the report. Partial overlap cannot waive the full-tail finding. Existing frozen-run, four-second hold, information-gap, design, continuity and final-review requirements remain active.

A layer's `physical_motion.residual.kind: "dramatic_hold"` and `residual.reason` are retained separately as layer-only source evidence. Their inclusive source end is reported as a half-open end plus one. A hero's hold never excuses another layer or a motionless whole shot automatically. Inspect the actual movie before deciding whether the pause is earned. Neither this declaration nor a changing grain field counts as a creative review.

### Optional native review in the same run

Add `--review-evidence` to run the existing full-resolution extractor on the same final movie and shot-design ledger after the warning scan. From the motion-skill directory:

```bash
python scripts/quality_triage.py output/film.mp4 direction/Shot_Design.json \
  --annotations direction/Quality_Annotations.json \
  --output verification/quality-triage.json --review-evidence
```

This invocation creates three linked outputs:

| Output | Contents and path basis |
| --- | --- |
| `verification/quality-triage.json` | The unchanged warning report plus `review_evidence`, which records the index path/hash, exact movie/manifest/plan hashes, native-frame count, boundary count and sheet count. Its `index` path is relative to the report directory. |
| `verification/quality-triage.triage/` | The ordinary native-RGB analysis logs, metrics, source snapshots and probe/command records. |
| `verification/quality-triage.review/index.json` | The source-bound extraction index. Its frame, sheet and auxiliary file paths are relative to this `.review` directory; each frame's `manifest_artifact.path` is relative to the original shot-design manifest directory. |

The `.review` directory includes lossless native-size RGB PNGs for the shot's declared action landmarks, supplemented with distinct temporal samples where needed; shots without landmarks use nominal first/middle/last samples. It also includes **every frame from each boundary's `start_frame - 1` through `end_frame`, inclusive**. Contact-sheet JPGs are comparison previews; they can show only selected boundary frames while the complete windows remain individually available as PNGs. The final-file probe, exact manifest snapshot, commands, FFmpeg version, decode log and full decoded/selected PTS audit accompany the images.

The integration verifies that the index belongs to this exact movie and ledger, covers the requested shot and boundary frames, and refers to confined files with matching hashes and native PNG dimensions. It checks the manifest-relative artifact paths after extraction. Preserve the report and both companion directories in place: moving the `.review` directory independently invalidates its recorded relative paths. The directory is created at its final location, so report publication never silently leaves paths referring to a deleted staging directory.

Use a **new** report name for every run. The report, `.triage` sidecar and optional `.review` directory must all be absent, including empty review directories and symlinks. A source/hash/path/decode failure before publication prevents a successful report and retains diagnostics. When extraction has started, inspect `.review/TRIAGE_FAILED.json` and any extractor failure record; an already-written index is retained as `index.failed.json` rather than offered as a completed integrated result. A failure to remove the duplicate temporary report name **after** successful publication emits `triage_cleanup_warning` on stderr and retains the valid report/index. It does not invalidate evidence that has already been published.

This option adds a second full sequential decode and disk output for the selected native frames. The existing `--timeout` applies to the RGB analysis session; it does **not** impose a wall-clock timeout on the optional extractor, which retains its own PTS journal in memory. Existing source frame/pixel bounds still apply, and the integration bounds the index JSON read to 64 MiB. Budget time, memory and storage for the chosen movie and boundary windows. Use the standalone extractor shown above when an additional `--full-shots` or `--extra-frames` request is needed; those options are not flags on `quality_triage.py`.

Open the full-resolution frames, inspect the complete boundary windows and play the actual movie when a playback interface is available. Listen separately when a listening interface is available, and record any unavailable inspection honestly. Compare each brand's actual font metrics, profile-derived motion and finished picture using [kinetic-data-craft.md](kinetic-data-craft.md). Bind literal observations and corrections to the output hash, then regenerate evidence after a revised export. `review_evidence.status: "extracted_only"` proves extraction/mapping integrity only. The overall report stays `triage_only`, `quality_pass` remains `null`, visual/listening review stays `not_performed`, and every existing final gate and self-score requirement remains in force. A warning-free scan or successfully extracted contact sheet grants no artistic approval.

## What a measurement means

Picture brightness and text readability use different computations. Picture luma is the gamma-domain approximation `Y' = 0.2126 R' + 0.7152 G' + 0.0722 B'`, with decoded channel values normalized to 0–1. A cut delta of 0.25 means a quarter of that full range; it is not a relative 25% change from the preceding shot, exposure stops or physical luminance.

For local text contrast, the helper separately assumes sRGB, linearizes each channel with the standard sRGB transfer function, and computes relative luminance and `(lighter + 0.05) / (darker + 0.05)`. Compare the unrounded result against **4.5:1 for body type** or **3:1 for declared large type**. The `large` category is an author's classification to verify at actual display size, not a size inferred by the detector. Thin strokes, anti-aliasing, moving backgrounds, short holds and small-device scaling can still defeat reading. The helper does not certify WCAG conformance or infer every piece of text from pixels. See the primary [W3C contrast guidance](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) and [relative-luminance definition](https://www.w3.org/TR/WCAG22/#dfn-relative-luminance).

Read the report's `color_assumption` alongside those numbers. It records observed probe/decoded transfer tags; untagged footage is explicitly `untagged_assumed_srgb`. Known HDR or unsupported transfer tags produce an `unsupported_color_transfer` warning and leave text checks **unverified with `ratio: null`**. Other encoded-sample statistics remain available with their interpretation limits. No silent tone mapping occurs, and neither supported SDR tags nor untagged input establish a calibrated display measurement.

Near-flat estimates use local texture statistics, not material recognition. Low-amplitude random grain must not be treated as proof of convincing paper, metal or depth. The metrics retain raw and smoothed texture measurements for this reason. Review substantial quiet areas against their declared negative-space purpose; do not add arbitrary noise simply to defeat a warning.

Motion differences and editorial changes are also separate. Equal decoded frames prove no pixel change over that interval; a small smoothed difference is only a low-motion heuristic. Neither identifies whether a change teaches something. Grain can animate a static tableau, and a meaningful small pointer can move without dominating the frame average. An authored list of meaningful information events helps locate long editorial gaps but remains a declaration that must be compared with the actual sequence.

### Default inspection thresholds

These are warning thresholds, not automatic pass/fail standards for beauty. Preserve the actual values and methods written into each report.

| Check | Default measurement and warning | Limit to record |
|---|---|---|
| Near-black shot | Mean gamma-domain picture luma outside declared fades below **0.02**; overall mean is retained too. | This is about 5/255 average signal level, not linear light. An average can hide a small bright hero or a localized defect. A fade declaration needs actual review. |
| Cut luminance jump | Absolute mean-luma difference between decoded frames immediately before/at each declared cut **greater than 0.25**. | A motivated-cut record explains a change; it does not establish that the transition works. One pair does not describe the entire boundary window. |
| Near-flat area | Estimate the fraction of near-flat tiles; warn above **0.20** of the frame. Default tiles are 32 px, smoothed standard-deviation threshold **0.01** and gradient threshold **0.02**. | Raw/smoothed statistics are texture proxies. Negative space can be purposeful; random noise is not proof of material detail. |
| Frozen/low-motion interval | Exact consecutive-frame equality is recorded separately. Grain-resistant differences use BOX reduction to at most 96 × 54, a 1 px blur, normalized mean absolute difference **≤0.003** and an accumulated anchor check. Flag runs of at least **0.5 s**. | Small, slow or localized movement may be missed; numerical change does not prove meaningful animation. A documented dramatic hold still needs review. |
| Last 40% of every shot | Every tail pair and its fixed first-tail-frame anchor must both remain **≤0.003** to warn `last_40_percent_static`; exact equality is reported separately. | Grain alone cannot satisfy the rule. Small/local motion may remain below this coarse threshold. Only a specific whole-shot hold annotation covering the complete tail suppresses this one warning. |
| Text contrast | Sample decoded local foreground/background; warn below **4.5:1 body** or **3:1 declared large** using the unrounded minimum selected-pixel ratio. | Explicit masks are stronger evidence than a supplied ink color. Missing/unusable annotation is unverified; `ink_rgb` without a foreground mask is a declared-color heuristic, not a recovered glyph color. |
| Logo clear space | Expand the declared logo rectangle by required margins; flag positive-area obstacle intersections or required space outside the frame. | This is geometry from an authored inventory, not logo/obstacle detection. Touching edges with zero intersection area are allowed by this calculation. |
| Discrete SFX density | Report the declared discrete-event count and events/minute. Zero discrete events produces a warning; there is no universal preferred count/minute. | Sustained ambience is excluded unless explicitly declared a discrete, purposeful event. The helper does not identify sounds in the actual waveform or verify the mix. |
| Longest visual-change gap | Report measured low-motion gaps separately from the authored meaningful-event gaps. Both warn **over 4 s**; authored information gaps **over 8 s** receive an additional warning. Include the opening and ending intervals. | A complete event declaration is needed for the editorial measure. Cosmetic drift/grain is not new information. A long earned hold may be justified after actual review. |
| Foreground match-cut position | Compare the annotated anchor on decoded frames `cut_frame - 1` and `cut_frame`; warn when Euclidean displacement is **greater than 0.10 × native frame width**. Both x and y distances use native pixels. | Positions are observations supplied by the reviewer, not automatic hero recognition. Equality at 10% produces no warning, but the unchanged exact handoff gate and complete boundary review still apply below this threshold. |
| Visible passing motion | Intersect the declared motion interval, element visibility interval, actual boundary window and delivered timeline; warn when the half-open intersection is empty. Require two differing annotated positions on final frames inside that intersection to record visible motion. | Motion completed in render handles does not count. An interval alone does not prove movement; absent or stationary observations remain unverified and warn. Sparse positions cannot establish smoothness, occluder ownership or all intermediate visibility. |

## Annotation contract

Use schema `mental-world-quality-annotations/1`. The top level binds `video_sha256` to the actual movie bytes and `plan_sha256` to `validate_shot_design.plan_digest(plan)`, not the hash of a pretty-printed JSON file. Include matching `fps` and `total_frames`. All frame values are zero-based global master frames; intervals are half-open. Rectangles use native-image pixels `[x, y, width, height]`, not normalized coordinates or preview pixels. Text regions require integers; logo geometry/margins may use numeric pixel coordinates.

| Optional field | Exact record contents |
|---|---|
| `intentional_fades` | `{id, start_frame, end_frame, reason}` for a genuine bounded fade. |
| `dramatic_holds` | `{id, shot_id, start_frame, end_frame, reason}` for a specific whole-shot pause; bounds must lie inside that actual shot. Only complete tail coverage may suppress the new last-40% warning. |
| `motivated_cuts` | `{boundary_id, reason}` naming an existing boundary and its specific brightness-change motivation. |
| `text_regions` | `{id, frame, region, text_size}` with `text_size: "body"` or `"large"`; optional `foreground_mask: {path, sha256}`, `background_mask: {path, sha256}` or `ink_rgb: "#RRGGBB"`. |
| `logo_regions` | `{id, frame, box, clearspace, obstacles, obstacles_complete: true}`. Clear space is one pixel margin or `[left, top, right, bottom]`; each obstacle is `{id, box}`. |
| `meaningful_visual_events` | `{id, shot_id, frame, new_information}` naming the visible new information at that frame. Include the initial state when it establishes information. |
| `sfx_events` | `{id, frame, category, visual_id, purpose, discrete_event}`; `discrete_event` is Boolean. |
| `sfx_cues` | `{path, sha256}` referencing a current `mental-world-sfx-cues/1` artifact from `sfx_kit.py`, as an alternative to `sfx_events`. |
| `match_cut_anchors` | `{id, boundary_id, anchor_description, outgoing, incoming}` for an actual `foreground_match_cut`; each endpoint uses the final-frame sample contract below. |
| `passing_motion` | `{id, boundary_id, anchor_description, element_id, owner, motion_start_frame, motion_end_frame, visible_start_frame, visible_end_frame, samples}` for an actual `passing` boundary; samples use the same final-frame contract. |

An absent category is **unverified**. A present empty array is an explicit declaration that the category has no entries; it is not evidence that a detector searched the movie and found none. Do not use both SFX forms or omit real objects from an allegedly complete inventory. The scanner retains declared motivations and inventories without converting them into artistic pass decisions.

For `sfx_cues`, keep the cue JSON and its three actual `sfx`, `sub` and `ambience` bus files inside the annotation directory tree. Put the annotation file at their common project-root ancestor when necessary; do not use `..` escapes or edit a cue report merely to hide a missing file. The importer verifies the exact FPS, total frames, 48 kHz sample count, retained event ranges and current cue/bus hashes. Imported `room_tone` events are excluded from the discrete count. The result still does not establish which events are audible in the delivered movie.

Masks may have the exact native-frame dimensions or the exact region dimensions. Preserve numeric coverage; the helper samples the strong core at coverage at least 0.9. Foreground/background selections must not overlap. Foreground-only masks allow a local background ring estimate. The minimum ratio is conservative over all selected colors in the region; a wide or wrong mask may pair unrelated pixels. Each record measures only its named frame, so annotate additional risky frames and inspect the full reading interval. Masks and sidecar artifacts resolve relative to the annotation file's directory, must remain inside that directory, and need actual file hashes. Save masks used for this movie, not a guessed mask from a differently scaled preview. Neither a mask hash nor a source color proves that every actual glyph was annotated.

### Final-frame transition observations

Use a consistent identifiable point on the real hero or passing element, such as the center of a printed disc or its leading material edge. Do not substitute the desired `handoff.out_state` / `in_state` coordinates: those are design declarations, and their existing exact-equality gate remains unchanged. Record the point on native final-film images, after camera projection, trimming, compositing and encoding. A single frame-width threshold uses the native **width for both-axis Euclidean distance**, so vertical and diagonal jumps are not hidden by a horizontal-only calculation.

Every endpoint/sample is `{frame, position: [x, y], image: {path, sha256, render_sha256}}`. Coordinates must be finite native-image pixels inside the frame; frames use the global zero-based movie grid. Use an existing lossless **RGB PNG at the movie's exact dimensions**, such as one from `extract_review_evidence.py --full-resolution`. Bind its actual SHA-256 and the current movie SHA-256. Paths stay inside the annotation directory tree. The scan compares each supplied PNG's complete RGB pixels with its stated frame in the sequential final-movie decode; a file with a valid hash but different pixels fails integrity. This checks the frame evidence, not whether the reviewer selected the correct hero point. Review the annotation itself.

`match_cut_anchors` requires exactly the outgoing frame `cut_frame - 1` and incoming frame `cut_frame`. Use one record per match-cut boundary and name the actual boundary ID. The report retains both points and frame records, native-pixel distance, distance in frame widths and the strict `> 0.10` warning result. A jump under the warning threshold can still be an unacceptable handoff; there is no continuity waiver.

For `passing_motion`, `owner` must be the actual incoming shot ID. Name its real layer/object with `element_id`, and describe the tracked material point in `anchor_description`. Motion bounds are half-open global intervals; negative or beyond-end frame numbers may describe render handles, bounded to at most 2,000,000 extra frames on each side. Visibility bounds stay inside `[0, total_frames]`; equal endpoints explicitly mean the element was never visible. The checker intersects these intervals with the boundary's `[start_frame, end_frame)`. Intervals that only touch have **zero overlap**. A missing intersection produces `passing_motion_outside_visible_boundary`.

Supply samples in increasing unique frame order inside the element's visible boundary interval. Include at least two distinct frames with differing point positions **inside the motion/visibility intersection**. Without them, declared overlap remains unverified and produces `passing_motion_not_observed`; add actual evidence or correct the animation. Stationary samples cannot prove motion, and a single-frame visibility flash cannot establish a moving passing transition. A measured displacement proves only the annotated sampled change, not a complete trajectory. Preserve the existing incoming ownership/persistence requirements and inspect the entire handoff for actual assembly of the next shot.

The report lists expected and missing boundary IDs separately for each category. Omitting the category, or supplying `[]`, does not excuse observations for matching boundaries already in the plan: they stay **unverified**. A category is `not_applicable` only when the plan has no boundary using that operation. These observations never change the final-review gate or assign an artistic score.

The completed report uses schema `mental-world-quality-triage/1`, `status: "triage_only"` and `quality_pass: null`. Its companion `<report-stem>.triage/` directory contains the decode log, streamed frame measurements, source snapshots and actual commands/probe evidence. Preserve both. Timeline, frame-count, FPS, stale-hash, path or decode failures are integrity failures; the CLI exits 2 rather than presenting a successful scan. Exit 0 means the warning scan completed, including when warnings are present. The existing shot-design plan gate is recorded under `existing_shot_design_plan_gate`; a design defect can be inspected through triage without being relabeled a valid design. Final gates are not run or overridden, self-scores are not assigned, and visual/listening reviews remain not performed by this helper.

The complete decoded PTS journal is checked against the exact FPS grid. Relative-time tolerance is `min(source_clock_tick + 0.000001 seconds, 0.5 / fps)`, retaining a quantization allowance while rejecting coarse-clock timing errors larger than half a frame. Exact frame count and increasing PTS are separate requirements; this does not claim that sampled stills prove normal-speed continuity.

Python callers can import `quality_triage` from `scripts/quality_triage.py` and call `quality_triage(video, manifest, output, annotations=None, ffmpeg=None, ffprobe=None, timeout=600, max_pixels=16777216, review_evidence=False, scene=None, render_manifest=None, encode_report=None)`, supplying the options as keyword arguments. Set `review_evidence=True` to request the integrated native extraction. Set the bound scene/receipt inputs to enable automatic source-layout checks. It returns the same report after publication and raises an error on failed integrity/processing. The defaults preserve standalone picture scanning without requiring compositor sources. This API has the same evidence scope as the CLI.

## Complete offline diagnostic example

This creates a deliberately deficient **12 s, 320 × 180, 10 fps** movie: a dark moving marker, a bright comparison that remains frozen, faint text and a crowded rectangular logo surrogate. It has no audio. It tests decoded measurements, masks, hashes and warning reporting. It is not a production design, voice performance, formula-derived shot plan, style frame or proof of 1080p finishing. The two diagnostic intervals do not replace measured narration and the approved formula in a real film.

Save this complete Python program as `make_triage_fixture.py` in a project output folder. Supply the absolute motion-skill directory and a **new** fixture directory. It uses only Pillow and an existing native FFmpeg executable; it makes no network requests or downloads.

```python
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

skill = Path(sys.argv[1]).resolve(strict=True)
out = Path(sys.argv[2]).resolve()
if out.exists():
    raise SystemExit("Choose a new fixture directory; existing work is preserved.")
ffmpeg = os.environ.get("FFMPEG_PATH") or shutil.which("ffmpeg")
if not ffmpeg or Path(ffmpeg).suffix.lower() in {".bat", ".cmd"}:
    raise SystemExit("Supply an existing native FFmpeg executable in FFMPEG_PATH.")
font_path = skill / "scripts/compositor/examples/assets/DejaVuSans.ttf"
font = ImageFont.truetype(str(font_path), 22)
sys.path.insert(0, str(skill / "scripts"))
from validate_shot_design import plan_digest

out.mkdir(parents=True)
frames = out / "frames"
frames.mkdir()
width, height, fps, count, cut = 320, 180, 10, 120, 20
text_region = [12, 20, 260, 32]
full_mask = Image.new("L", (width, height), 0)
ImageDraw.Draw(full_mask).text((12, 20), "FAINT TYPE", font=font,
                              fill=255, anchor="lt")
mask = full_mask.crop((12, 20, 272, 52))
mask.save(out / "text-foreground.png")
# Exclude every anti-aliased glyph pixel from background sampling.
mask.point(lambda value: 255 if value == 0 else 0).save(
    out / "text-background.png")

for frame in range(count):
    bright = frame >= cut
    image = Image.new("RGB", (width, height), (220, 220, 220) if bright else (2, 2, 2))
    draw = ImageDraw.Draw(image)
    ink = (240, 240, 240) if bright else (18, 18, 18)
    marker_x = 140 if bright else 60 + 5 * min(frame, 16)
    draw.line((182, 68, 182, 142), fill=ink, width=2)
    draw.ellipse((marker_x - 18, 82, marker_x + 18, 118), fill=ink)
    if bright:
        draw.ellipse((212, 82, 248, 118), fill=ink)
    draw.rectangle((256, 128, 285, 157), fill=ink)
    draw.rectangle((286, 132, 295, 151), fill=ink)
    draw.text((12, 20), "FAINT TYPE", font=font,
              fill=(222, 222, 222) if bright else (4, 4, 4), anchor="lt")
    image.save(frames / f"frame_{frame:04d}.png")

movie = out / "diagnostic.mkv"
command = [str(ffmpeg), "-hide_banner", "-v", "error", "-nostdin", "-n",
           "-framerate", str(fps), "-i", str(frames / "frame_%04d.png"),
           "-frames:v", str(count), "-an", "-c:v", "ffv1", "-level", "3",
           "-pix_fmt", "bgr0", "-threads", "1", str(movie)]
subprocess.run(command, check=True, capture_output=True, timeout=60)

descriptions = [
    ("S01", 0, cut, "single-marker-approach", ["marker", "divider"],
     "One marker approaches the left side of a vertical divider.",
     "The marker moves right and settles before the cut."),
    ("S02", cut, count, "paired-markers", ["marker", "divider", "comparison marker"],
     "Two parked markers occupy opposite sides of a vertical divider.",
     "A second marker appears; the comparison then holds deliberately too long."),
]
shots = []
for index, (sid, start, end, key, roles, structure, action) in enumerate(descriptions):
    shots.append({
        "id": sid, "start_frame": start, "end_frame": end,
        "script_unit": "Synthetic diagnostic: " + structure,
        "design": {"tableau_key": key, "motif_group": "diagnostic-markers",
                   "subject_roles": roles, "spatial_structure": structure,
                   "focal_hierarchy": "Marker relationship, then diagnostic label.",
                   "dominant_action": action, "meaning": structure,
                   "layer_roles": {
                       "background": "A diagnostic signal-level field.",
                       "midground": "The divider establishes two possible positions.",
                       "foreground": "The marker arrangement shows occupied positions."}},
        "audit": {"scope": "all_prior_shots", "compared_through": "S01" if index else None,
                  "closest_prior": "S01" if index else None,
                  "same_motif_prior": ["S01"] if index else [],
                  "comparisons": [{
                      "prior": "S01",
                      "composition_delta": "One left-side marker becomes a pair across the divider.",
                      "action_or_relationship_delta": "Approach becomes a settled spatial comparison.",
                      "meaning_delta": "Both positions are now occupied rather than only one."
                  }] if index else []}
    })
state = {"x": 140 / width, "y": 100 / height, "scale": 1,
         "vx": 0, "vy": 0, "scale_rate": 0, "rotation": 0,
         "omega": 0, "opacity": 1}
plan = {
    "schema": "mental-world-shot-design/1", "fps": fps, "total_frames": count,
    "expected_shots": 2, "shots": shots, "read_holds": [],
    "boundaries": [{
        "id": "B01", "from": "S01", "to": "S02", "start_frame": 18,
        "cut_frame": cut, "end_frame": 22, "operation": "foreground_match_cut",
        "semantic_cause": "The settled marker carries into a two-position comparison.",
        "motion_path": "The first circle remains fixed while the second position appears.",
        "handoff": {"frame": cut, "kind": "object", "owner": "shared",
                    "outgoing_anchor": "The first circular marker rim",
                    "incoming_anchor": "The same circular marker rim",
                    "out_state": state, "in_state": dict(state)},
        "protected_copy": []
    }]
}

def write_json(name, data):
    (out / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

write_json("Shot_Design.json", plan)
annotations = {
    "schema": "mental-world-quality-annotations/1",
    "video_sha256": digest(movie), "plan_sha256": plan_digest(plan),
    "fps": fps, "total_frames": count,
    "intentional_fades": [], "motivated_cuts": [],
    "text_regions": [{
        "id": "faint-diagnostic-label", "frame": 30, "region": text_region,
        "text_size": "body",
        "foreground_mask": {"path": "text-foreground.png",
                            "sha256": digest(out / "text-foreground.png")},
        "background_mask": {"path": "text-background.png",
                            "sha256": digest(out / "text-background.png")}
    }],
    "logo_regions": [{
        "id": "rectangular-surrogate", "frame": 30, "box": [256, 128, 30, 30],
        "clearspace": 8, "obstacles_complete": True,
        "obstacles": [{"id": "neighbor", "box": [286, 132, 10, 20]},
                      {"id": "left-marker", "box": [122, 82, 37, 37]},
                      {"id": "right-marker", "box": [212, 82, 37, 37]},
                      {"id": "divider", "box": [182, 68, 2, 75]},
                      {"id": "label", "box": text_region}]
    }],
    "meaningful_visual_events": [
        {"id": "initial", "shot_id": "S01", "frame": 0,
         "new_information": "A marker occupies the left side of a divider."},
        {"id": "comparison", "shot_id": "S02", "frame": cut,
         "new_information": "A second marker now occupies the right side."}
    ],
    "sfx_events": [],
    "match_cut_anchors": [{
        "id": "marker-center", "boundary_id": "B01",
        "anchor_description": "The circular marker center remains at native pixel [140,100].",
        "outgoing": {"frame": cut - 1, "position": [140, 100],
            "image": {"path": "frames/frame_0019.png",
                      "sha256": digest(frames / "frame_0019.png"),
                      "render_sha256": digest(movie)}},
        "incoming": {"frame": cut, "position": [140, 100],
            "image": {"path": "frames/frame_0020.png",
                      "sha256": digest(frames / "frame_0020.png"),
                      "render_sha256": digest(movie)}}
    }]
}
write_json("Quality_Annotations.json", annotations)
write_json("fixture-provenance.json", {
    "scope": "Deliberate defects for numerical integration; no production acceptance.",
    "video_sha256": digest(movie), "plan_sha256": plan_digest(plan),
    "font_sha256": digest(font_path), "encode_command": command,
    "audio": "None; soundtrack, voice and listening are unverified."
})
print(out)
```

Run the fixture and scan from the motion-skill directory. These POSIX examples use quoted absolute paths; on Windows, use the corresponding absolute paths and keep arguments containing spaces quoted. Replace the two directory arguments with your actual locations.

```bash
python /path/to/project-output/make_triage_fixture.py \
  /path/to/mental-world-directors/skills/direct-mental-world-motion \
  /path/to/project-output/triage-fixture

python scripts/quality_triage.py \
  /path/to/project-output/triage-fixture/diagnostic.mkv \
  /path/to/project-output/triage-fixture/Shot_Design.json \
  --annotations /path/to/project-output/triage-fixture/Quality_Annotations.json \
  --output /path/to/project-output/triage-fixture/quality-report.json

python scripts/extract_review_evidence.py \
  /path/to/project-output/triage-fixture/diagnostic.mkv \
  /path/to/project-output/triage-fixture/Shot_Design.json \
  --out /path/to/project-output/triage-fixture/native-review --full-resolution
```

Inspect the actual report, rather than copying expected numbers into it. The fixture should expose its dark first interval, bright cut, mostly flat picture, long hold, faint text, crowded surrogate mark, absent discrete SFX and long declared information gap. Re-run without `--annotations`, using a different report name, to see annotation-dependent categories remain unverified. The measurements and lossless native extraction validate their own narrow pipeline; the fixture intentionally fails important craft expectations and provides no aesthetic or audio-performance approval.

The earlier executed example, before the additional collage warnings, produced 120 decoded frames and 12 warnings: first-shot luma **0.010461**, cut delta **0.856996**, local body-text contrast **1.019286:1**, a **160 px²** clear-space intrusion and a **10 s** information/structural gap. Its SFX inventory reported **0 discrete events/minute**. That historical unannotated run produced seven picture warnings while text, logo, fade intent, meaningful events and SFX remained unverified. Current runs additionally report static-tail, long-hold and flat-area collage warnings; read their real counts from the new report. Even the faint moving marker was classified as low-motion: its small low-contrast movement illustrates a detector limit, not proof that its pixels were frozen. Read the exact-equality pair count separately. These are observed historical fixture values, not values to insert into a future report or evidence of acceptable production quality.

## Act on findings without inventing acceptance

For each warning, record its shot/boundary ID, frames or seconds, metric and threshold, the native images or audio interval inspected, the actual observation and the resulting action. Correct weak composition, staging, text, motion or sound in the source, render the integrated movie again and regenerate affected evidence. Preserve prior failed findings as historical records.

An intentional reading hold can justify a freeze only if the hold really aids comprehension and meets its reading budget. A motivated luminance change must serve the visible argument while preserving copy and continuity. A near-flat region can be deliberate negative space when its role is visible. A clear-space box can be geometrically valid while the real logo or an omitted obstacle differs from the annotation. Neither the annotation nor a warning-free measurement overrides visual review.

SFX counts are event-ledger statistics, not acoustic onset detection, mix measurement or listening. Several small cues may be appropriate to one mechanical sequence; a single strong event may cover several related actions. Review the mapped purpose, layering, intelligibility and musical development with `sound-design.md`; do not chase a numerical effects quota. Loudness and true peak require the separate actual-audio measurements. A silent fixture cannot verify any soundtrack quality.

Keep technical validity, warning disposition and artistic acceptance as separate findings. The final report must retain all nine rubric categories—layering/depth, camera, finishing, typography/information design, editing rhythm, sound design, voice, writing and brand fit—with evidence-backed integer scores or `score: null` / `review_status: "unverified"`. Missing inspection does not become a score of 4. Any existing failed gate still blocks acceptance, regardless of other scores or the automated warning count.
