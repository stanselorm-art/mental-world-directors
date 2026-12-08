# Documentary Grade: the Northline demo

This example produces an original 14.54-second motion film from the files in this repository, using the existing local Python, Pillow, NumPy and FFmpeg installation. It needs no user assets, model download, network request, Node runtime or Blender renderer for Tier B. Northline is an explicitly fictional workshop, and its paper-workshop identity is authored for this example. It does not claim to be Spearix or to be a brand-engine recommendation.

The source chain is complete: [brief.json](brief.json) → [script.txt](script.txt) → [shot-ledger.json](shot-ledger.json) → [scene.json](scene.json) → `run_demo.py` → [expected-outputs.json](expected-outputs.json). The committed scene and ledger describe the authored plan. The command regenerates their original assets, validates the plan and writes fresh copies inside the chosen project output directory. Generated source images are separate background, midground, foreground and atmospheric plates, rather than a repeated flattened tableau.

## Run the full Tier B film

From the repository root, using the local environment described in the main README:

```bash
python examples/documentary-grade-demo/run_demo.py --out outputs/documentary-grade-demo --tier B
```

The command performs the whole pipeline, including actual audio preparation, three native style frames, all 349 final frames, encoding, native final-movie evidence extraction and warning-only quality triage. The output folder must be new. No script installs tools or acquires remote assets. The environment detector may inspect the versions of optional tools already present, including Blender and Node; Tier B production does not render with them or depend on them.

To inspect the generated art and sound before rendering every movie frame:

```bash
python examples/documentary-grade-demo/run_demo.py --out outputs/northline-review --tier B --prepare-only
python examples/documentary-grade-demo/run_demo.py --out outputs/northline-review --tier B --resume --preview
python examples/documentary-grade-demo/run_demo.py --out outputs/northline-review --tier B --resume
```

`--prepare-only` produces all source art, the measured narration, score, sound cues, four processed stems, mastered audio and three **1920×1080** style frames. `--preview` renders a separate **480×270** movie at `preview/film.mp4`; that file is never substituted for the native master or used as final detail evidence. The final command completes `film.mp4` at **1920×1080, 24 fps**, with three temporal samples, H.264 High profile, BT.709 limited-range video, AAC stereo at a requested 320 kb/s and MP4 faststart.

## Timing is measured, then directed

The bundled narration is the exact 40-word script. Its source is an openly licensed Flite SLT synthesis, retained as FLAC with its synthesis word relation and full notices. Runtime only decodes that bundled source. It does not run TTS or fetch a voice model.

The unpadded narration has **232,240 samples at 16 kHz**, or exactly **14.515 seconds**. The prepared 48 kHz narration has **696,720 samples**. The existing, unchanged shot-count helper evaluates this measured duration at **140 BPM**, producing **12 shots**. Picture coverage is the required ceiling of `14.515 × 24`: **349 frames**, or `349/24` seconds. Delivery stems have **698,000 samples** so the last partial picture frame is covered. This small delivery tail is not added to the narration duration used by the formula.

Word cues retain actual Flite synthesis timestamps as `synthetic_timing`. They are not speech recognition, forced alignment or a claim of perceptual alignment to a human performance. Global frames use exact half-up quantization. The authored editorial cuts can precede a word onset so a sparse keyword has a readable hold before its timed underline. They are not presented as recognized word boundaries.

| Shot | Global half-open frames | Narrative action | Visible copy |
|---|---:|---|---|
| S01 | 0–27 | A cropped clock makes delay a physical constraint | delay |
| S02 | 27–49 | Separated mechanical parts expose the hidden system | system |
| S03 | 49–87 | A paper workshop receives an order | Northline |
| S04 | 87–115 | Seven desk islands show the handoff burden | seven desks |
| S05 | 115–149 | A packet reaches its workshop destination | workshop |
| S06 | 149–171 | An empty note slot breaks information continuity | missing |
| S07 | 171–197 | A parcel meets a fixed stop gate and holds | line |
| S08 | 197–234 | Disconnected handoffs converge toward one record | replaced |
| S09 | 234–275 | The stable record becomes a shared mechanism | shared record |
| S10 | 275–298 | A direct route replaces the longer route | Fewer |
| S11 | 298–322 | A stamp contacts the paper before the imprint appears | ownership |
| S12 | 322–349 | The parcel moves into an open workshop portal | moving |

All six transition meanings are exercised. The S08→S09 foreground match cut is instantaneous at frame 234 and preserves its projected record anchor; its surrounding tableau and narrative relationship change. The passing transition uses an incoming-owned jamb whose motion overlaps the visible boundary and which remains part of the incoming world. The authored ledger contains all **66 prior-shot comparisons**, including actual shared motif families. A structural plan pass does not certify their final visual execution.

## What gives the film depth

`demo_art.py` creates original supersampled paper and brass mechanisms, exact-font type and material layers. The mental world is a tactile workshop/archive: its background represents the shared information system, its midground shows a changing process, and its foreground supplies the conscious message through an inanimate mechanism and sparse words. The atmospheric layer provides coherent air without becoming a substitute for meaningful action.

Perspective projection uses actual **0.4 : 1 : 2** background/midground/foreground ratios around a 1200-pixel focal length. Quiet camera travel is separate from each mechanism's causal action. The finishing pass applies fixed-seed grain, vignette, restrained bloom/halation and a neutral brand grade. Three shutter samples provide temporal motion blur. Exact MW Demo Serif Bold and MW Demo Sans font files and their DejaVu notices are copied from the licensed repository demo subset; no system font substitution is allowed.

`demo_plan.py` calls the existing timing, choreography and shot-design validators. It derives motion events from actual camera/layer keys and copies readable intervals from actual text layers. Contact frames and first-consequence frames are retained separately. The scene does not use generic b-roll, people, repeated whole-shot images or narration padding to obtain a desired count.

## Audio and the meaning of the stems

`audio_demo.py` creates an original 140 BPM score on an exact rational beat grid, with mallet, pad, bass and brushed percussion parts. Its envelope falls away for the stopped process and rebuilds as work resumes. Every authored major action, word accent and transition has an explicit cue. Each of the twelve actual camera movements also has its own quiet, directionally placed paper-air cue; the shared room bed is recorded separately.

The real shared mixer processes the raw voice, ducks music under speech, keeps the explicit sub lane separate until it is folded into the SFX stem, and outputs four **48 kHz stereo PCM24** stems from sample zero. All four have exactly 698,000 samples. Two-pass loudness normalization targets **−14 LUFS ±1** with a maximum **−1 dBTP**. Separate EBU R128 measurements cover the PCM master and an actual AAC test encode. If those measurements miss the targets, preparation fails with its evidence instead of reporting a pass.

The stems are **processed pre-master stems**. Their exact sum reconstructs `mix_premaster.wav`; replaying the recorded mastering graph reconstructs the PCM master. The mixer actually reruns both operations and compares PCM hashes. It does not claim the unmastered stem sum equals the normalized final output.

The bundled stock synthetic voice and procedural score/SFX are reproducible demonstration material. Their performance quality still needs listening review. Technical loudness, timing and reconstruction passes do not establish vocal nuance or musical quality.

## Checkpoints and bounded work

The renderer uses global frame indices throughout. It writes atomic checkpoints in chunks and verifies scene/assets/code/finishing fingerprints, audio hashes and retained PNG hashes when resuming. A completed project also rechecks every prepared input and artifact. Changed source code, input bytes, fonts, tier or prepared artifacts require a new output folder; existing work is preserved.

The default render pass budget is 45 wall-clock seconds with a checkpoint every 12 frames. The runner repeats bounded passes until the film is complete. To run a single pass and return control:

```bash
python examples/documentary-grade-demo/run_demo.py --out outputs/northline-bounded --tier B --max-passes 1 --pass-seconds 45 --chunk-frames 12
python examples/documentary-grade-demo/run_demo.py --out outputs/northline-bounded --tier B --resume --max-passes 1 --pass-seconds 45
```

Exit **75** means work was checkpointed but the requested movie is incomplete. Resume the unchanged project. Exit **0** means the requested scope finished: preparation, preview, or master plus an unscored review report. It does not mean aesthetic acceptance. Exit **2** identifies an input or processing error. A pass that makes no frame/encode progress returns instead of looping indefinitely; a larger `--pass-seconds` budget can then be selected for a slow native encoder. Budgets are per pass, not a whole-film duration limit.

Preparation itself is one transaction with a completion manifest: interrupted preparation is preserved for diagnosis, but this runner requires a new output folder to prepare again. Completed preparation supports resumable frame production. It does not claim to resume a half-generated audio mix or partially generated original art set.

Optional executable paths can be supplied through `--ffmpeg`, `--ffprobe` and `--motion-skill`. FFprobe is optional: actual PCM measurement and FFmpeg evidence decoding provide the fallback. Paths are passed as native argument arrays without a shell. Output/source aliases and symlinked files or parent directories are rejected before resolution can conceal them.

## Optional Tier A: the same film with original Blender plates

An already installed native Blender 4.2+ executable can render the same authored plan with twelve original 3D hero plates:

```bash
python examples/documentary-grade-demo/run_demo.py --out outputs/northline-tier-a --tier A --blender /absolute/path/to/blender
```

The runner first prepares the Tier B art metadata, then `blender_plates.py` uses the exact hero canvases/bounds to build and render original geometry with `blender_scene.py`. Textures are prepared with system Python before Blender starts; the Blender worker only needs its own `bpy`, not Pillow. It retains each editable `.blend`, native transparent plate, cropped render, source request, log and worker report. These are **static 3D plates animated inside the same 2.5D scene**, not a claim that every mechanism is fully animated 3D geometry.

To use an already rendered compatible bundle in a new project:

```bash
python examples/documentary-grade-demo/run_demo.py --out outputs/northline-existing-plates --tier A --plates /absolute/path/to/previous-project/assets/plates-3d/plates.json
```

The supplied bundle must retain its complete manifest, prepared texture, exact hero geometry and all six canonical artifacts per shot. The importer verifies every hash, native image/crop relationship, Blender source header and render record. Twelve PNGs named as plates are insufficient. External bundle files remain explicit dependencies with recorded paths/hashes; keep the bundle available alongside the project. Lighting, contact geometry and final A-mode continuity still require inspection of the actual rendered movie.

## Review outputs and limits

The full native render automatically creates `review/evidence/` from the encoded final movie. It extracts every declared boundary frame, readable/action samples, and all frames of contact shots S07/S11 at native resolution. Navigation sheets accompany the PNGs but never replace them as detail evidence. Actual projected glyph masks feed final-pixel contrast triage. The report binds the movie, ledger, annotations and sound cue artifacts by hash.

The review package includes verified, byte-identical copies of all three raw sound buses under `review/audio-buses/`. `review/sfx-cues-source.json` preserves the exact original cue report; `review/sfx-cues.json` relocates only its bus paths and records the source hashes. This keeps every sound artifact inside the annotation directory without weakening the triage path checks. Changed source bytes, retained copies or cue inventories are rejected rather than silently replaced.

`review/triage.json` reports warnings about luminance, flat regions, low structural motion, cut jumps, text contrast, authored information gaps and declared sound density. It does not infer whether a shot communicates well or whether a dense soundtrack is appropriate. Missing or unresolved semantic evidence remains explicit. The generator writes `review/self-score.json` with all nine rubric scores **null**, and `review/report.json` with `quality_pass: null` and `rendered_pending_visual_and_listening_review`.

Before claiming a finished, accepted film, inspect the native style/read/contact frames, every complete transition, normal-speed movie and actual audio. Record observations, failures/fixes and rubric scores against the exact movie hash. Existing uniqueness, continuity, reading and brand gates remain in force; high scores cannot waive them. Section 14 acceptance results are recorded separately from this reproducible generator.

## Verify the example code

```bash
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_demo_pipeline.py -v
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_demo_audio.py -v
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_blender_plates.py -v
```

The pipeline tests perform real offline preparation, native style rendering, sample/loudness/reconstruction checks and a bounded real preview/resume. They also check narration/cue identity, the existing plan gates, shared motif comparisons, exact canonical plans, source mutation, protected output paths and incomplete 3D evidence rejection. Full native film inspection and actual Blender acceptance are separate work, never replaced by a mocked test pass.

## Recorded acceptance run

See [Section 14 execution and limits](acceptance/SECTION14_ACCEPTANCE.md) for the two actual 1080p films, retained audio, final native-frame gate results, nine-category rubrics and 519 passing tests/checks. The [evidence packet guide](acceptance/README.md) explains exact-byte provenance and how to re-extract native images from the retained MP4s. The generated reports remain unchanged; later manual reviews are separate files.

[Section 15 production lessons](acceptance/SECTION15_ACCEPTANCE.md) records the integrated transition checks against those same movies and links the complete post-integration test run.
