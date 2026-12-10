# Production tiers and portable preflight

## Contents

1. Detect and select a tier.
2. Resolve local tools without downloads.
3. Measure media without requiring FFprobe.
4. Prepare Blender inputs in system Python.
5. Render bounded passes and resume safely.
6. Report actual production status.

## 1. Detect and select a tier

Run the detector from the motion skill directory before allocating production work:

```bash
python3 scripts/detect_environment.py --project-dir /absolute/path/to/project > environment.json
```

On Windows, use the installed system Python executable or `py -3` in place of `python3`. Keep `environment.json` with the project; `--output environment.json` is also supported. The `mental-world-environment/1` report includes `recommended_tier`, `tier_name`, `reasons`, `python`, `modules`, `tools`, `remotion`, `resources`, `render_defaults`, `capabilities` and `warnings`. It identifies Python, Pillow and NumPy, resolved FFmpeg/FFprobe paths, Blender and its version, Node, a locally installed Remotion and its available browser, plus memory and runtime limits when they are actually observable. Unknown limits remain unknown; they are not unlimited resources.

Select the highest **usable** tier in the report. A tool name in a tutorial, an untested package directory or Node without Remotion is not an available rendering pipeline. Record a concrete failure if a detected tool cannot run the project, then use the next working tier. Keep the same brand, timing and review gates at every tier.

For still-image sourcing, pass `--image-capabilities /absolute/project/image-capabilities.json` with the session observations described in `image-sourcing-adapters.md`. The report's `image_providers` never assumes a connection exists; without a manifest it reports only the local procedural route. `optional_accelerators` discovers installed rembg, ONNX Runtime, OpenCV, SciPy and scikit-image modules without importing a model or downloading anything. An installed module is not a verified model or successful render. All collage features retain the Python/Pillow/NumPy/FFmpeg path.

| Tier | Required local capabilities | Picture route | Delivery status |
|---|---|---|---|
| **A: Studio** | FFmpeg and Blender **4.2+**, or FFmpeg plus Node, an existing compatible Remotion installation and a usable local browser; GPU optional | Blender EEVEE/Cycles plates, then Remotion or the Python compositor for depth planes, exact type and finishing; a Remotion-only route can author the complete composition | Full Documentary Grade is the target, subject to actual render, audio and review evidence. |
| **B: Sandbox** | Python, Pillow, NumPy and FFmpeg; no Blender, Node, GPU or network required | Pure-Python 2.5D layers, type and finishing, encoded locally with FFmpeg | Documentary Grade 2.5D is the target: independent parallax, readable information and complete sound. |
| **C: Plan-only** | A runnable video route is unavailable | Shot ledger, layer and asset plan, three style-board PNGs when local image drawing is available, and a ready-to-run render package for a capable environment | Explicitly **not a finished film**. State which files are real and which execution steps remain unavailable. |

Tier selection describes environment capability, not an automatic quality award. The local Tier B engine is `scripts/render_scene.py`; see `compositor.md` and its bundled offline example. Run the actual renderer before claiming a rendered film.

For Tier C, provide the complete script-to-shot ledger, the approved formula calculation or explicitly provisional estimate, the story's selected transitions from the existing six meanings, the layered asset list with provenance, exact copy/fonts, frame budget, render commands and expected outputs. Supply three authored PNG style boards using Pillow or another already available local image tool. If even PNG creation is unavailable, record that specific missing deliverable and give the ready-to-run drawing code; never substitute a prose description while claiming PNG files exist. A missing runtime does not permit invented measurement, rendered evidence or approvals.

**Brand calculation is a separate capability.** `scripts/brand_engine.py` implements the unchanged brand-engine CLI contract with Python's standard library and the original hash-verified local tables. Tier B can compute confirmed descriptors and missing kit palette/font roles without Node. The JavaScript CLI remains a parity reference when Node is installed. Keep the Python/runtime and source hashes in profile evidence; a missing exact preset or changed source fails explicitly. Do not guess hues, infer an unconfirmed identity or call an uncomputed palette engine-verified. A complete supplied identity or a verified prior record remains valid with its own provenance.

Render films and matching stills offline after the separate, recorded still-image sourcing stage in `image-sourcing-adapters.md`. Built-in illustrative image generation and explicitly licensed web images may enrich the asset plan; procedural-only production remains complete. An existing paid image connection requires first-call approval and the expected image count. Never add services, accounts, credentials or servers. Video, voice and music generation services remain excluded. Detection must not install packages, acquire accounts, download models or invoke an implicit installer. Report optional image capabilities only from explicit host observations, never from an executable name or an assumed connection.

## 2. Resolve local tools without downloads

Pass actual native executable paths when a tool is bundled with another application or is absent from `PATH`:

```bash
python3 scripts/detect_environment.py --project-dir ./project --ffmpeg /opt/tools/ffmpeg --ffprobe /opt/tools/ffprobe --blender /opt/blender/blender --node /opt/node/bin/node > environment.json
python3 scripts/plan_timing.py --audio assets/voice/Voiceover_Master.wav --ffmpeg /opt/tools/ffmpeg --output timeline.json
python3 scripts/validate_timeline.py timeline.json --verify-audio --ffmpeg /opt/tools/ffmpeg
```

Resolve FFmpeg and FFprobe in this order: explicit `--ffmpeg`/`--ffprobe`; `FFMPEG_PATH`/`FFPROBE_PATH`; `FFMPEG`/`FFPROBE`; then `PATH`. A supplied path is an executable path, not a command string containing switches. Report an invalid explicitly selected path rather than silently selecting a different tool. Record the path and measurement method actually used.

Native Windows paths may contain spaces:

```powershell
py -3 scripts/detect_environment.py --project-dir . --ffmpeg "C:\Tools\FFmpeg\bin\ffmpeg.exe" --blender "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"
py -3 scripts/plan_timing.py --audio "assets\voice\Voiceover_Master.wav" --ffmpeg "C:\Tools\FFmpeg\bin\ffmpeg.exe" --output timeline.json
```

The detector also searches common Blender application locations, including `C:\Program Files\Blender Foundation\*\blender.exe`; an explicit `--blender` path selects a nonstandard installation. Use `--node` for a nonstandard native Node executable and `--browser` for an existing local browser used by Remotion. `.bat` and `.cmd` shims are rejected with guidance to the actual `.exe`; do not use `shell=True` to make a shim appear portable. Invoke subprocesses with an argument list so spaces remain part of the executable or asset path.

## 3. Measure media without requiring FFprobe

`plan_timing.py`, `validate_timeline.py` and `extract_review_evidence.py` share the same explicit tool selection and record the measurement route. Prefer FFprobe's stream metadata when available. If it is absent:

1. For supported uncompressed PCM WAV narration, use Python's `wave` reader and calculate the exact duration as **sample frames / sample rate**. A stereo sample frame contains both channels; do not divide its count by the channel count. Preserve the exact fraction, sample rate, path and SHA-256.
2. For other supported formats, inspect local `ffmpeg -i` metadata. Label its duration as a **rounded metadata estimate**, with the method recorded. Do not present the printed centisecond value as sample-exact duration.
3. If the rounded duration could change the formula's floor-rounded count or the last frame, resolve the ambiguity with a user-supplied PCM narration master or a locally decoded PCM measurement whose provenance is retained. Do not invent missing precision, add an epsilon to the equation or pad the narration.

A missing FFprobe does not change the equation, frame rounding, source-hash verification or the distinction between narration and a music tail. A missing FFmpeg does not prevent a PCM-WAV timing calculation, but it prevents the ordinary video encoding/extraction route.

Review evidence still requires exact decoded frame count and presentation-time checks, supported constant-rate square-pixel media and no unhandled display rotation. FFmpeg's sequential decode supplies frame evidence when FFprobe is absent; a rounded container duration is not a substitute for that evidence. If the available tools cannot establish an existing integrity requirement, report it as unverified or unsupported instead of weakening the check. See `final-export-evidence.md`.

## 4. Prepare Blender inputs in system Python

Do not assume Blender's bundled Python has Pillow or NumPy. Generate textures, cutouts, masks and other image assets in the tested **system Python** environment before launching Blender. Save ordinary PNG/EXR or other supported image files with dimensions and provenance in the project. Blender scripts only load those prepared files and construct/render their scene; they must not import Pillow to synthesize a texture inside Blender.

Check all prepared asset paths before starting the Blender process. Use a local CPU render when the scene and available resources permit it; a GPU is optional, not a claimed capability inferred from the operating system. Keep Blender plates and the 2.5D/type composition on the same exact FPS and frame ranges. The existence of a Blender executable does not verify that a project's materials, lighting or render engine work.

For optional collage props, follow the Blender recipe in [collage-cutout-studio.md](collage-cutout-studio.md). Use transparent film, AgX with the available medium-high-contrast look, and three area lights with a warm key and cool rim derived from the brand. Parent every part of a multi-part prop to one empty before rotating it; inspect the actual exported alpha and part alignment. Generate all Pillow/NumPy textures in system Python first.

## 5. Render bounded passes and resume safely

For a sandbox master, default to **1920 × 1080** for 16:9 or **1080 × 1920** for vertical, and use the approved project's FPS. The detector accepts `--orientation landscape|portrait`; its default recommendation is 30 fps, which does not replace an already approved project FPS. Use `--time-limit-seconds` only for a known run budget. It records `max_pass_seconds`, `frames_per_chunk` and `resume_required` under `render_defaults`. These are planning recommendations, not a substitute for measuring the project's frame-render cost. Do not silently reduce the final delivery resolution to make a render succeed. Lower-resolution previews are separate, clearly labeled artifacts.

Limit each sandbox render pass to **at most 60 seconds of picture time**. A long film is assembled from many such passes without changing its master timeline, narration duration or shot count. Wall-clock limits can require much shorter chunks: measure a small representative set of frames, reserve time for encoding and checkpoint writes, and select a positive chunk length `N` that fits both the observed wall-clock budget and the 60-second picture cap. Reduce `N` when memory or runtime is constrained; do not truncate the film.

Use **global half-open frame ranges** `[start, end)` for chunks. Keep all animation, textures, seeds, word cues and audio placement indexed to the original master clock. Render a boundary's required neighboring scene/transition state even when that state falls outside the current output chunk; only write frames belonging to the chunk. A chunk boundary is not a new shot or an editorial transition.

Maintain this checkpoint protocol in the project output folder:

1. Before rendering, save the scene/asset/font/audio hashes, renderer version, seed, dimensions, exact FPS, finishing settings, total frame count and planned chunk ranges.
2. Write each frame or encoded chunk atomically, then record its actual path, hash and global frame range as completed. A partial temporary file never counts as completion.
3. After interruption, validate the checkpoint against the current inputs. Resume missing or invalid ranges only when settings and inputs match. If they changed, invalidate affected frames and their adjoining transitions rather than combining incompatible results.
4. Verify that completed output ranges cover `[0, total_frames)` once, with no gap, duplication or changed FPS. Assemble picture on that master clock and apply continuous sample-zero-aligned audio once; do not restart music, grain seeds or camera curves at each chunk.
5. Review the final integrated movie and every editorial boundary. Separate previews and chunk tests do not approve the assembled film.

The native renderer also supports an explicit `--workers 2` through `--workers 8` for independent real global frames. Measure memory as well as elapsed time before choosing a count; the default stays serial. Every worker preserves the exact profile, resolution, temporal samples, source assets and full finishing. Only the parent writes checkpoints and manifests. Frame hashes and temporal/source diagnostics are collected from the actual PNG render, and serial/parallel/resume regression tests require identical PNG bytes. Changing worker count on resume is allowed because it changes scheduling rather than picture inputs. See [compositor.md](compositor.md#optional-local-frame-workers).

Persist checkpoints after every completed chunk so a second invocation can resume; do not wait until the entire film finishes. Keep manifests and completed output available between runs using the host's normal project-file persistence. Report any persistence limitation rather than promising recovery from files that the host may discard.

## 6. Report actual production status

In the final project report state the detector's recommended tier, the tier **actually used**, resolved renderer/tool versions, dimensions/FPS, measurement method and precision, render chunk ranges, resume/checkpoint result and completed deliverables. Explain a fallback using its observed cause, such as an unavailable renderer or missing local package.

Report actual renders, not just installed tools. Keep technical validity, visible artistic findings, normal-speed playback and listening as separate results. A Tier A or B recommendation does not make a plan a finished film, and a Tier C package must remain explicitly labeled plan-only. Retain all existing formula, three-layer, uniqueness, continuity, branding and honesty requirements.
