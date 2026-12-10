# Final collage evidence and motion audit

Generate review evidence from the actual encoded movie, then inspect that evidence. The helpers described here make the decoded picture, selected frames, timing and source identities explicit. They do not supply an aesthetic verdict, a listening pass or a Documentary Grade score.

The cut, difference, scanline and progression concepts adapt Paul Dantas's MIT-licensed `scripts/audit_motion.py` and the review workflow in `references/07-production-playbook-and-gotchas.md` from `99phx/documentary-collage-motion`, commit `c2c32f4f26680fad736008cfea066403c24473c7`. The notice is retained at `third_party/documentary-collage-motion/LICENSE`. Exact local decoding, rational clocks, the shared review envelope and these host-neutral instructions are original implementations. No external video is downloaded or used as a replication target.

## Gate 3: the final encoded file

Supply the actual final movie and its `mental-world-shot-design/1` ledger. Paths in these commands refer to existing project artifacts, not proxy frames or an earlier render.

```sh
python -B skills/direct-mental-world-motion/scripts/collage_gate3.py \
  outputs/film.mp4 outputs/shot_design.json \
  --out outputs/collage-gate3
```

The Python equivalent is:

```python
from collage_gate3 import build_gate3

evidence = build_gate3(
    "outputs/film.mp4",
    "outputs/shot_design.json",
    "outputs/collage-gate3",
    full_shots=[],
)
```

Use a new or empty output directory. Existing evidence is not overwritten. Optional `--full-shots S03,S19` requests every nominal frame of those additional shots. The native boundary windows are always complete, regardless of that option. `--ffmpeg` and `--ffprobe` select explicit local executables; FFprobe is optional because the full decode still checks the exact clock.

Gate 3 calls the existing `extract_review_evidence.py` sequential decoder with native-resolution PNG output. It does not read compositor frame caches. FFmpeg decodes the entire selected video stream in order, records the exact frame count, frame rate and PTS grid, and identifies selected outputs before any resizing. Non-square display pixels, display rotation, clock mismatches, missing frames and changed input bytes fail. Normalize such media deliberately before final export, then extract from the new actual final file.

### Additive frame requirements

| Evidence | Exact selection |
| --- | --- |
| Whole-film overview | `min(24, total_frames)` distinct integer frames, evenly distributed from decoded frame 0 through `total_frames - 1` |
| Every shot | First frame, integer midpoint and last frame of its nominal half-open interval; all available frames for a one- or two-frame shot |
| Every showpiece | Four distinct frames selected for that execution's actual action, as described below |
| Existing native boundaries | Every frame from `start_frame - 1` through `end_frame`, inclusive, for every boundary |
| Existing causal samples | All original extractor action landmarks and supplements, plus any explicitly requested complete shots |

The overview's integer rule is `floor((total_frames - 1) * i / (count - 1))` for `i = 0…count - 1`; a one-frame movie uses frame 0. Overview timestamps, number of native images and number of contact sheets are different counts. Additional boundary and causal images are retained even when they make the native inventory much larger than 24.

For a shot `[start, end)`, the three usual frames are `start`, `floor((start + end - 1) / 2)` and `end - 1`. These are nominal progression samples, not claims that contact or settlement happens at those moments. The original declared causal-state images remain available separately.

### Showpiece samples must expose the action

`showpiece_frames(boundary, fps)` is the one shared selection function used by the producer and the reviewer. It uses the ledger's exact FPS. A strip does not replace the complete native boundary window.

| Execution | Four selected frames |
| --- | --- |
| `torn_paper_rip` | `cut - 1`; the cut plus one quarter of its actual tear duration, rounded up; the cut plus 55% of that duration, rounded up; window end |
| `portal_flythrough` | Before the window; a growing-aperture midpoint in the lead-in; `cut - 1`; window end |
| `silhouette_lens_wipe` | Before the window; a passing-silhouette midpoint in the lead-in; the covered cut; window end |
| `z_rotation_sweep` | Before the window; a midpoint between start and cut; a midpoint between cut and end; window end |

Tear duration comes from `execution.parameters.duration_seconds`, default .44 seconds, and remains within .40–.48 seconds. It must fit the declared post-cut window. The two advancing tear samples are deliberately after the cut: the cut itself is the intact exact previous delivered sheet. At 30 fps, a cut at 30 with a .44-second tear and window end 46 selects `[29, 34, 38, 46]`. The two interior offsets are far enough into the tear to move beyond ordinary 10/12-fps holds, including a shortened first hold under nonzero phase. This is a selection guarantee, not proof that the footage actually depicts a good tear; the pixels still need inspection.

Portal midpoint selection stays before its pre-cut takeover sample. Invalid windows that cannot yield four distinct action samples fail. The final sample is labelled `WINDOW END`: its actual delivered appearance must establish whether settlement reads. Do not infer settlement merely from that label or from the authored transition duration.

### Files and review envelope

`collage-gate3/evidence.json` uses the shared `documentary-collage-evidence/1` schema. Its status is `generated_review_required`. It binds the original movie, ledger, current extractor code, native extraction index and every supplied image by hash. Sources are actual local files. Review images use confined paths relative to the envelope directory.

`native/index.json` remains an ordinary, unchanged `mental-world-review-extraction/1` index. The `native/` directory includes all original native PNGs, decode audit, source snapshot and navigation sheets. Additional sheets are under `sheets/`. Every native frame has its own image row. Every navigation cell identifies that native image, its hash, exact global frame and actual placement box. Original navigation sheets are included too; their recorded cell bounds include the extractor's labels.

The reviewer must open every declared review image and acknowledge its current SHA. Looking at a thumbnail does not acknowledge its native source. The original native boundary binding, the independent reviewer, the nine-part rubric and final playback/listening requirements remain separate. Run the host-neutral [collage reviewer](../agents/collage-qa-reviewer.md) only after the evidence files are complete; do not convert `generated_review_required` into a pass by editing metadata.

An interrupted or failed run keeps `_INCOMPLETE.json`/`FAILED.json` and does not publish a completed `evidence.json`. Correct the input or implementation, then use a new output directory so the failed attempt remains distinguishable.

## Audit motion from the same encoded movie

Use the exact source scene and the matching shot ledger when testing expected delivery cadence:

```sh
python -B skills/direct-mental-world-motion/scripts/audit_motion.py \
  outputs/film.mp4 --scene outputs/scene.json \
  --plan outputs/shot_design.json --out outputs/motion-audit
```

The scene must name an actual local `look_profile.json`. An injected runtime profile dictionary is not accepted as evidence of a verified profile. The audit compiles the same native motion and transition definitions as the renderer and obtains its actual `Cadence` schedule. It records the scene fingerprint and the current code, profile, font, grade and image-source hashes. The compiled scene is used to determine expected timing; its metadata is never treated as proof that the encoded picture moved.

The Python entry point is:

```python
from audit_motion import audit_motion

report = audit_motion(
    "outputs/film.mp4",
    "outputs/motion-audit",
    plan="outputs/shot_design.json",
    scene="outputs/scene.json",
    scanlines=False,
)
```

`plan` and `scene` are optional for an exploratory self-audit. Without a scene, cadence status is `unverified_no_scene`: the program measures visible updates but cannot certify an intended phase. Without a ledger or scene, shot intervals come from automatic cut candidates and are labelled as estimates. Supply the actual production inputs for final evidence.

The implementation imports no OpenCV. It streams every actual native RGB frame through local FFmpeg, compares frames with NumPy, and uses Pillow for aspect-preserving analysis and sheets. It keeps the current and previous rasters rather than loading the whole film into memory. A separate sequential extraction verifies the selected progression images against the same decoded PTS records. It uses neither input seeking nor FPS resampling.

### Expected cadence and observed changes

The audit uses the shared rational `Cadence` evaluator, including:

- the actual master Fraction FPS and user phase;
- a forced update and phase reset at every authored cut;
- the dry-cut three-frame breath start;
- pre-cut portal takeover;
- each halftone print phase and clean release;
- heavy-drop contact, three shake frames and release.

Finite structural events add updates without creating shots or resetting the regular phase. Therefore the measured image rate may exceed the nominal 10 or 12 around these events. A modulo-three test cannot describe 30-to-12 cadence, fractional master rates or cut resets correctly.

`cadence.frames` records the actual expected retained source for every output frame. `actual_changed_frames` counts every nonidentical decoded RGB raster. A frame that should hold but has material image change appears in `phase_violations`. Smaller nonzero differences appear in `ambiguous_hold_frames`; they are not silently certified as identical holds. `expected_updates_without_visible_change` identifies scheduled updates with no observed pixel change, and `expected_updates_without_material_change` records the wider set without a material change. This can occur at a perfectly matched cut or a justified reading hold; it is not evidence that an update ran.

The reported changed-image FPS is the number of strictly different RGB images divided by the exact first-to-last decoded-frame interval, `(frame_count - 1) / master_fps`. It can include tiny differences of uncertain cause. Material-change and coherent-change FPS are reported separately, alongside container FPS and scheduled update FPS. A pixel-identical still film has zero observed change even when its metadata declares many expected ticks.

The raw detector retains native mean absolute RGB change, exact frame hashes and the fraction of pixels whose largest channel change exceeds two 8-bit code values. The earlier low-amplitude diagnostic remains visible at a mean above .10 code values or a fraction above .001. Material classification requires either the separately measured coherent change or a native mean above one code value. This is a declared review threshold, not a claim that smaller changes are harmless. Half-pixel glyph motion can fall into the ambiguous category.

Lossy reconstruction can change held images slightly, but metrics alone cannot establish that cause. Any nonzero difference below the material discriminator stays explicit as ambiguous, including changes below the low-amplitude diagnostic threshold. Such a hold produces `inconclusive_small_decoded_changes` and a review warning, not a successful phase certification. Compare the actual retained source rasters and encode and inspect the native pixels before attributing a discrepancy to either intended motion or compression.

### Grain is not physical action

Meaningful motion cannot be inferred merely from a different frame hash. For motion candidates the audit makes an aspect-preserving analysis image, suppresses fine spatial noise, and measures both the size and spatial coherence of changes. It records the raw and smoothed measures and their ratio. Independent noise can raise changed-image FPS while leaving coherent-change FPS at zero.

Per-shot records include coherent-change frames, visible-change frames, the longest quiet interval and the complete start/middle/end progression sheet. No arbitrary shot-count cap is applied. A shot with no coherent progression is flagged as a `dead_shot_candidate` or as having only small/unstructured changes. A long quiet interval after motion can produce an early-freeze warning. An intentional readable hold may explain a warning; it still needs an authored reason and actual review.

This detector cannot recognize a meaningful action, diagnose every subpixel move or distinguish all lighting changes from object motion. It is deliberately a source of review candidates. A uniform colour change is coherent image change but is not proof of a good physical scene. Use the native evidence to judge contacts, direction, readability and causality.

Automatic cuts are large noise-suppressed pixel discontinuities with nearby triggers suppressed. Matched cuts may have little pixel difference; dissolves and wipes may have no large single-frame jump. Their absence from the automatic list does not erase authored cut boundaries or the requirement to inspect them.

### Optional scanline diagnostic

```sh
python -B skills/direct-mental-world-motion/scripts/audit_motion.py \
  outputs/film.mp4 --scene outputs/scene.json \
  --plan outputs/shot_design.json --scanlines \
  --scanline-region .25,.10,.75,.35 --out outputs/motion-audit-scanlines
```

The four normalized coordinates are `x0,y0,x1,y1`. The selected region must have positive area inside the actual native frame. The report retains both normalized coordinates and the resulting pixel box.

This diagnostic uses native decoded luminance rows, removes a slow trend and measures a Fourier peak in the three-to-twelve-pixel period band. It also records a percentile peak-to-peak modulation relative to regional brightness. It evaluates the overview timestamps; the reduced contact sheets are not frequency-analysis inputs. Very small, narrow or dark regions produce an explicit insufficient-data status.

Text, striped objects, horizontal edges, lighting and compression can mimic scanlines. The metric is not a direct recovery of the profile's authored scanline depth, and it does not establish a calibrated finish by itself. Select a representative region and inspect the native frames with the grade report.

## Compare only an authorized local film

An optional comparison must be the user's own earlier film or an explicitly approved benchmark. It is a diagnostic comparison at equal elapsed decoded times, not an instruction to imitate another creator. The tool does not search for or download a reference.

Use both `--against` and `--comparison-permission`:

```sh
python -B skills/direct-mental-world-motion/scripts/audit_motion.py \
  outputs/film.mp4 --scene outputs/scene.json \
  --plan outputs/shot_design.json --against approved/earlier-film.mp4 \
  --comparison-permission approved/comparison-permission.json \
  --out outputs/motion-comparison
```

The permission JSON has exactly `schema`, `kind`, `video_sha256`, `authorized_by` and `statement`. Schema is `documentary-motion-comparison-permission/1`. Kind is `user_own_earlier_film` or `approved_benchmark`. The digest must match the exact local comparison file; actor and statement must come from the actual authorization. Do not manufacture an approval statement to satisfy the parser.

The report preserves that declaration and its hash; it does not independently authenticate ownership. It compares the overlapping duration, maps each current timestamp onto the comparison's exact clock and records both frame IDs. Different aspect ratios are fitted without stretching or cropping. Sheet labels read `CURRENT FILM` and `AUTHORIZED COMPARISON`. The sheets make no claim of semantic synchronization, playback review or permission to reproduce a creator's style.

## Read the outcome correctly

`audit.json` always describes measurement scope. Its status is `measured_review_required`. Technical status is `attention_required` when motion/hold warnings are present, or `no_detected_numeric_issue` when those numerical checks raised none. Neither is a film acceptance verdict. Audio review is explicitly `not_performed`.

The CLI returns 0 for a completed audit without detected numeric warnings, 1 for a completed audit requiring attention, and 2 for a failed/incomplete operation. A no-issue measurement cannot replace viewing every required image, normal-speed film playback, listening, the full rubric or the earlier native boundary gate. In particular, expected tick metadata cannot turn a static or grain-only film into a motion pass.

Retain the report, decode logs, exact sources and progression images with the review packet. The report hashes the artifacts and checks sources again before publication. Changed input bytes, invalid clocks and interrupted work prevent a completed audit from being published. When the final encoded movie changes, generate fresh evidence from that new movie.
