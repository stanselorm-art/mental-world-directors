# Mental World Directors

Two complementary agent skills for directing brand motion films and designing static flyers through archetypes, mental worlds, customer journeys and meaningful visual layers. The Documentary Grade upgrade adds a local compositor, material and typography finishing, narration timing, sound design and evidence-based review. No generation account or connector is required.

| Skill | Purpose | Entry point |
|---|---|---|
| Mental World Motion Director | Complete motion-graphics films with distinct shots, authored transitions, narration, music, sound design and editable sources | [direct-mental-world-motion](skills/direct-mental-world-motion/SKILL.md) |
| Mental World Flyer Director | Static flyers, posters and campaign artwork with exact typography and a complete visual thought | [design-mental-world-flyers](skills/design-mental-world-flyers/SKILL.md) |

## Use the skills

Keep each skill's `SKILL.md`, `references/`, `scripts/`, `assets/` and any `agents/` or `tests/` directories together when loading it into a compatible skills-enabled assistant. Follow that host's skill installation or import procedure. Basic flyer work remains standalone; its optional shared finisher also needs an existing motion companion, supplied by the sibling layout here or an explicit `--motion-skill` path. Neither workflow depends on a particular host's storage, image-generation or plugin interface.

### Motion film

> Use $direct-mental-world-motion for Spearix. Follow the approved Theatre of Value quality standard, generate new elements, give every counted shot a distinct composition and meaningful action, and deliver the complete film, editable source and narration/music/SFX stems. Here is my script: …

Provide the script, brand assets, audience and delivery format. The workflow generates or accepts actual narration, measures it, applies the approved duration-and-BPM rule, plans the shots and transitions, constructs independent visual layers, and reviews the actual exported movie.

### Static flyer

> Use $design-mental-world-flyers for Spearix. Create a square flyer using fresh artwork and this exact headline: Make room for the next idea. Deliver the finished image and editable source.

Provide exact copy and any event, offer, contact or layout requirements. The flyer workflow composes one meaningful moment and checks the saved artwork at full and intended viewing sizes. Static-only work has no narration, BPM, shot-count or transition requirement.

## Directing principles

- **Background:** the mental world establishes the environment, governing conditions, material and light.
- **Midground:** a meaningful mechanism or relationship explains how the message happens.
- **Foreground:** in default `mental_world` mode, an inanimate object, word, number or symbol carries the explicit message. Explicit `documentary` mode also permits authentic, rights-cleared people photographs/cutouts, with truthful context and clear labels for illustrative reconstructions. The three-layer method remains unchanged.
- **Distinct shots:** a new camera angle, crop, number or caption alone does not create another counted shot.
- **Causal movement:** approach, visible contact, consequence and settlement must agree with the rendered geometry.
- **Authored handoffs:** each adjacent pair has a specific transition, continuity anchor and reading interval.
- **Fresh elements:** an explicit fresh-art brief excludes earlier generated artwork and generated-image inputs while retaining original supplied identity assets.
- **Evidence:** style frames, representative motion, every counted shot and every transition require actual inspection. Schema checks and frame extraction do not make aesthetic pass decisions.

The consciousness-layer mapping is an artistic directing model, not a claim of scientifically established subconscious influence.

## Approved motion timing rule

Let `T` be the measured narration-master duration in seconds and `B` the positive project tempo in BPM. The default tempo is **140 BPM**.

```text
a = 4.38497557809117
k = 0.0010261209765289
c = 0.000567125093082194
U = min(T, 1 / k)
target_average_seconds = max(1.2, U / exp(a + k * U + c * B))
N_raw = T / target_average_seconds
N_shots = max(1, floor(N_raw))    # when T > 0
N_shots = 0                     # when T = 0
```

Use the [timing helper and its guide](skills/direct-mental-world-motion/references/timing-cli.md) for production calculations, rounding and frame allocation. This is a creative production rule. It governs the total and average, while script meaning determines individual shot durations.

## Tools and dependencies

The detector reports actual capabilities; choose the highest available tier compatible with the project, or record why a lower tier is being tested. A tier describes a production path, not an automatic quality certificate. See [production tiers](skills/direct-mental-world-motion/references/production-tiers.md) and the [nine-category quality bar](skills/direct-mental-world-motion/references/documentary-grade.md).

| Tier | Required local picture tools | Delivery |
| --- | --- | --- |
| **A — Studio** | Python preparation, FFmpeg and Blender 4.2+; an existing, eligible local Remotion project is another route | 3D plates plus independently animated depth layers, type and full finishing/audio |
| **B — Sandbox** | Python 3.11+, Pillow, NumPy and native FFmpeg | 1080p 2.5D film, temporal motion blur, word-timed type, four audio stems and review evidence |
| **C — Plan-only** | Whatever local planning/image tools are actually available | Complete direction and ready-to-run source; style PNGs only if image output is possible; explicitly not a finished film |

**New brand calculations work with Python alone.** The Python resolver uses the unchanged brand engine's exact local tables, ordered presets and matching rules, with source-hash checks and real JavaScript parity coverage. Confirmed descriptors, missing palette roles and missing font roles no longer require Node. The original JavaScript CLI and its reference tests remain available when Node is installed. Never approximate a client's identity or substitute an unlicensed font to bypass a missing input.

**FFprobe is optional.** Python measures a supported PCM WAV by its actual sample count; other formats can use explicitly rounded FFmpeg metadata. Decode a compressed narration master to PCM for an exact production duration. Final video inspection still checks actual decoded frames and timestamps. `--ffmpeg`, `--ffprobe`, `FFMPEG_PATH` and `FFPROBE_PATH` accept native executable paths; `.bat`/`.cmd` launchers fail clearly. On Windows, quote a path with spaces and pass the native `.exe`, without embedding extra quotation marks inside the argument.

### Install the local baseline

These are **explicit setup commands**, for a person preparing a machine with internet/package access. Rendering never runs an installer or downloads a model. If the environment already has compatible tools, use them. For a network-free machine, bring the approved installers/wheels and dependencies in advance; `pip --no-index --find-links PATH` can install a prepared wheel directory. Do not treat a package cache as a licence grant.

The pinned Tier B baseline is [requirements-tier-b.txt](requirements-tier-b.txt): Pillow 13.0.0 and NumPy 2.3.5, both requiring Python 3.11+. Development validation used Python 3.12.16 and FFmpeg 7.1.5. Other versions require their own smoke render; package availability differs by OS and architecture. The FFmpeg build needs `libx264`, AAC, PNG and the audio filters used by [sound-design.md](skills/direct-mental-world-motion/references/sound-design.md). GPU and FFprobe are unnecessary for Tier B.

**Windows / PowerShell**, with Python 3.12 and Windows Package Manager already installed:

```powershell
winget install --exact --id Gyan.FFmpeg
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-tier-b.txt
.\.venv\Scripts\python.exe skills/direct-mental-world-motion/scripts/detect_environment.py
```

Optional Studio/brand tools:

```powershell
winget install --exact --id BlenderFoundation.Blender
winget install --exact --id OpenJS.NodeJS.LTS
```

Restart the terminal after an installer changes PATH. The detector checks standard Blender Foundation installation paths as well as explicit paths. Review the selected package/version; do not assume an older Blender meets 4.2+.

**macOS**, with [Homebrew](https://brew.sh/) already installed:

```bash
brew install python@3.12 ffmpeg
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-tier-b.txt
.venv/bin/python skills/direct-mental-world-motion/scripts/detect_environment.py
```

Optional Studio/brand tools:

```bash
brew install --cask blender
brew install node
```

**Debian/Ubuntu Linux**, using a distribution that provides Python 3.11+:

```bash
sudo apt update
sudo apt install python3 python3-venv ffmpeg
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-tier-b.txt
.venv/bin/python skills/direct-mental-world-motion/scripts/detect_environment.py
```

Optional Studio/brand tools:

```bash
sudo apt install blender nodejs npm
blender --version
node --version
```

A distribution may supply Blender below 4.2 or Node below an optional project's requirement. Use a compatible official local distribution, or remain in Tier B; do not hide the version mismatch. The commands use distribution package managers rather than executing a downloaded shell script. These installation recipes are documented from the [Windows package manifests](https://github.com/microsoft/winget-pkgs), [Homebrew formulae](https://formulae.brew.sh/) and [Debian package catalogue](https://packages.debian.org/); Windows/macOS installers were not executed by this Linux validation.

### Optional local alignment, cutouts and voice

Install optional packages into a **separate** compatible virtual environment when their Python/runtime requirements differ from the tested rendering baseline. With that environment's Python selected, the setup commands are the same on Windows, macOS and Linux:

```bash
python -m pip install faster-whisper
python -m pip install "rembg[cpu]"
python -m pip install piper-tts
```

These install tools, not permission to fetch their default weights. Supply existing local models and their actual licences: a complete faster-whisper model directory, a supported custom rembg ONNX file, or a Piper voice/model configuration. Use [alignment](skills/direct-mental-world-motion/references/timing-cli.md) and [cutout preparation](skills/direct-mental-world-motion/references/asset-sourcing.md) with explicit paths. `whisper.cpp` is an alternative existing native executable plus local model; see its [build instructions](https://github.com/ggml-org/whisper.cpp#quick-start). No GPU/model is needed for the energy-based approximate alignment, supplied mask/alpha/colour-key cutout, or supplied voice routes. Recognition timestamps are accepted as `audio_alignment` only after script agreement; approximate alignment is never promoted to recognition evidence.

Request the user's recording first for real productions. A synthetic local voice is a disclosed fallback and can cap the result's quality. The bundled demo voice is a pre-baked, labelled local synthesis asset; it requires neither Piper nor Flite at render time. Tool code and model/voice licences are separate; see [SOURCE_NOTES.md](SOURCE_NOTES.md).

### Optional local Remotion

Remotion is not needed to run the demo. Use it only when its current licence permits the intended **free local use** and a suitable local browser/renderer is available; otherwise use Python/Blender. It is not universally free for every commercial organisation. This workflow does not provision an account, paid service or hosted renderer. Check the [licence](https://www.remotion.dev/docs/license) and [system requirements](https://www.remotion.dev/docs/) for the chosen release.

For explicit setup in an existing local React project, the upstream [existing-project instructions](https://www.remotion.dev/docs/brownfield) use exact, matching package versions. One documented example at the time of this upgrade is:

```bash
npm install --save-exact remotion@4.0.548 @remotion/cli@4.0.548 @remotion/renderer@4.0.548
```

Use the same version for every `@remotion/*` package and retain the resulting lockfile; verify that version's licence and platform support before setup. The repository does not claim this optional version was rendered here. During production use existing npm scripts and an explicit installed browser, as in [remotion-production.md](skills/direct-mental-world-motion/references/remotion-production.md). Do not let `npx` acquire missing tools or a renderer silently fetch a browser.

### Offline end-to-end demo

The [documentary-grade-demo](examples/documentary-grade-demo/README.md) contains an exact fictional script, brief, measured narration asset, shot ledger, scene description, original procedural art/audio generators and output inventory. With the baseline already installed, run from the repository root:

```bash
python examples/documentary-grade-demo/run_demo.py --out outputs/documentary-grade-demo --tier B
```

Use the interpreter from your virtual environment (`.venv/bin/python` or `.\.venv\Scripts\python.exe`) when it is not active. Start with a new output directory. `--prepare-only` writes the editable project and `--preview` selects quarter-resolution picture review; a preview is not a 1080p acceptance film. After interruption, repeat the command with `--resume`; source-bound frame checkpoints prevent silently combining different versions. The example guide gives exact chunking, Tier A plate and review commands. Keep the project sources and intermediate checkpoints until the verified export is delivered.

In Blender, generate any Pillow/NumPy textures in **system Python first**. The Blender script loads image files; it does not install packages into Blender's bundled Python. Render in bounded picture passes of no more than 60 seconds, and retain source hashes and intermediate files. Longer projects use multiple passes; resource limits are reported rather than bypassed with a lower unannounced resolution.

### Recorded acceptance and production lessons

The [executed acceptance packet](examples/documentary-grade-demo/acceptance/SECTION14_ACCEPTANCE.md) retains both actual 1080p demo movies, four shared stems, native-frame observations, audio measurements and regression results. Tier B ran in a fresh project with network and optional tools denied; Tier A used actual Blender plates in the same execution host. Both final evidence gates are valid in their stated sampled-frame scope. Sparse motion blur, contrast warnings and unverified playback/listening remain disclosed; no overall artistic pass is claimed.

[Section 15](examples/documentary-grade-demo/acceptance/SECTION15_ACCEPTANCE.md) adds final-frame checks for visible passing motion and match-cut position jumps, plus the production lighting and local-tool rules. Its separate evidence packet preserves the Section 14 movies and reports.

### Asset folders and no-connector policy

Keep supplied assets under `assets/photos`, `assets/cutouts`, `assets/textures`, `assets/music`, `assets/sfx`, `assets/voice`, `assets/fonts` and `assets/logos`, with the rights/hash manifest described in [asset-sourcing.md](skills/direct-mental-world-motion/references/asset-sourcing.md). Include the exact script and `assets/voice/Voiceover_Master.wav`. A file path or public URL is not permission to use the material; record source, creator, licence, derivative/commercial permissions and evidence. Keep the original photographs and masks alongside derived cutouts.

**Still-image sourcing is the sole generation exception.** Use the host's built-in image generation for fictional or illustrative images and licensed web images for real subjects, through the explicit [image sourcing adapter](skills/direct-mental-world-motion/references/image-sourcing-adapters.md). Write the entire `image_plan.json` before acquisition, save every result and its source evidence, and complete every planned row. An already-connected image provider requires approval before its first paid call; report the expected project image count. Never add a server, credential, account or service. Video, voice and music generation services remain forbidden. A refusal or limit selects licensed or procedural replacements without dropping shots; record each substitution. Rendering and audio production run offline with the acquired local files, Python, Pillow, NumPy and FFmpeg. Runtime code never acquires a model, browser, font or package implicitly. Real-subject provenance and reuse permissions must be checked per image; a public URL is not a licence.

## Section 2 integration additions

The integration adds local finishing, sound selection and review capabilities, with documented optional routes for richer plates and speech alignment. Existing Tier B production remains complete without the optional tools.

### Complete integration source inventory

This table records every requested source and the three separately approved iArt craft packs. Detailed pinned revisions, inspected paths, asset hashes and retained notices are in [SOURCE_NOTES.md](SOURCE_NOTES.md). An adopted technique is rewritten into this repository's local implementation; it does not make the upstream repository a runtime dependency. Only the explicitly inventoried CC0 sounds are vendored from these integration sources. The upstream licences do not assign a blanket licence to this repository.

| Repository or requested item | Licence evidence | Status and material used |
| --- | --- | --- |
| `kajisho5/ffmpeg-skill` | MIT | Adopted: probe/edit/verify workflow, edit contract, supplied captions and final-file review concepts. No upstream executable copied. |
| `Barty-Bart/motion-graphics` | MIT; Geist fonts OFL; Lucide icons ISC; bundled sounds CC0-1.0 | Adopted: local motion craft and 109 inventoried CC0 sounds with their notice. Font/icon assets and runtime-only Mixkit material are excluded. |
| `CloudAI-X/threejs-skills` | MIT | Adopted: optional local camera, texture and post-processing guidance. No code, model or dependency copied. |
| `heygen-com/hyperframes` | Apache-2.0 | Adopted: local deterministic seeking, readiness, captions/data and alpha-export concepts. Hosted applications, accounts and integrations are excluded. |
| `iart-ai/motion-skills` | MIT | Adopted: final-movie probing, native-frame extraction and contact-sheet verification concepts. No installer or remote service adopted. |
| `iart-ai/kinetic-typography-skills` | MIT | Adopted after the documented relocation approval: settled type, purposeful reveals, reading holds and local-font readiness guidance. |
| `iart-ai/data-animation-skills` | MIT | Adopted after the documented relocation approval: separate data/format/reveal state, truthful counters and stable final-value holds. |
| `iart-ai/motion-design-skills` | MIT | Adopted after the documented relocation approval: purposeful easing, safe areas, secondary backgrounds and deterministic timing guidance. |
| `openai/whisper` | MIT | Adopted knowledge only: optional installed-local word timestamps. No package or model bundled; approximate alignment remains available. |
| `vyralcontent/content-skills` | MIT | Adopted: truthful hooks, causal writing and complete short-form payoffs with an authorized long-form bridge. |
| `mattypark/Motion-graphics-skill` | No permission licence; README states all rights reserved | Reference only. No code, prose or assets copied; the different installation account and hosted voice workflow are excluded. |
| `zhuyansen/awesome-claude-video-skills` | CC0-1.0 for the list's original contribution; GitHub classifier `NOASSERTION` | Reference-only research index. Linked projects retain separate rights; nothing is vendored. |
| `yt-dlp/yt-dlp` | Source Unlicense; some distributions include GPLv3+, ISC and MIT material | Reference only: an existing local tool may study an entitled reference. No reference footage, sound or subtitles enter production. |
| `LPengYang/MotionClone` | No licence file observed | Not used: excluded model-generation workflow and unverified reuse permission. |
| `Bujiazi/MotionClone` | Exact name redirects to the same repository as `LPengYang/MotionClone` | Not used; no independent fork or alternative project was substituted. |
| `ychol-kr/claude-ffmpeg-skill` | Exact-name request returned 404; licence unverified | Unverified, not used. No alternative name guessed. |
| `kurbaltaev/ghost-editor` | Exact-name request returned 404; licence unverified | Unverified, not used. No alternative name guessed. |
| `agncidaniel/claude-shorts` | Exact-name request returned 404; licence unverified | Unverified, not used. No alternative name guessed. |
| `impertio-studio/threejs-claude-skill-package` | Exact-name request returned 404; licence unverified | Unverified, not used. No alternative name guessed. |
| `segment-zero-style` | No public repository or licence supplied | Unverified, not used. No privately distributed media or implementation acquired. |

| Capability | Available behaviour and guide |
| --- | --- |
| Final editing and captions | [finish_edit.py](skills/direct-mental-world-motion/scripts/finish_edit.py) plans and applies contiguous frame-exact cuts to a supported constant-frame-rate master, burns supplied ASS captions with local fonts, fully decodes the result and writes encoded-audio measurements plus an offline endpoint review page. See [finishing and delivery](skills/direct-mental-world-motion/references/finishing-and-delivery.md). |
| Local sound selection | The optional `sfx_kit.py events --cc0-inventory assets/sfx/cc0/inventory.json` route validates the [109 bundled CC0 OGG files](assets/sfx/cc0/inventory.json). Validated user assets take priority, followed by an explicitly mapped CC0 sound, then procedural synthesis for an absent category such as paper. Invalid selected assets fail clearly. [Sound design](skills/direct-mental-world-motion/references/sound-design.md) explains the provenance, cue and tail handling. |
| Review evidence | [quality_triage.py --review-evidence](skills/direct-mental-world-motion/scripts/quality_triage.py) combines measured triage with native shot frames, complete boundary-window extraction and contact sheets. The output records evidence; visual judgement, playback and listening remain separate required reviews. See [quality triage](skills/direct-mental-world-motion/references/quality-triage.md). |
| Type, data and cutdowns | [Kinetic type and data craft](skills/direct-mental-world-motion/references/kinetic-data-craft.md) specifies readable changes, honest numeric animation and safe areas. [Shorts cutdowns](skills/direct-mental-world-motion/references/shorts-cutdowns.md) explains original hooks and authored vertical derivatives. |
| Optional local plates | [three.js plates](skills/direct-mental-world-motion/references/threejs-plates.md) and [seekable HTML plates](skills/direct-mental-world-motion/references/html-plates.md) document existing local rendering routes and their native Tier B counterparts. These are production guides, not bundled renderers or newly implemented CLI adapters. No account, hosted service, browser download or runtime package fetch is added. |
| Optional speech alignment and reference study | [align_words.py](skills/direct-mental-world-motion/scripts/align_words.py) retains the existing local `faster-whisper` and `whisper.cpp` adapters, with explicit local models and licence evidence; approximate alignment remains available. OpenAI Whisper is an upstream reference, not a new required dependency. Existing local `yt-dlp` may be used only for the entitled reference-study workflow in [reference-led direction](skills/direct-mental-world-motion/references/reference-led-direction.md), with no downloaded reference media entering a deliverable. |

## Shared brand looks and the documentary recipe

The fixed Documentary Grade craft layer is shared by every brand. Its depth ratios, motion blur, reading time, finishing order, loudness targets and review gates cannot be lowered by a brand override. The variable layer comes from `direction/look_profile.json`, schema `documentary-look-profile/1`: palette, licensed fonts, materials, grade, motion personality, component skin, exact logo, score instrumentation, sonic signature and packaging rules. See the [brand-look system](skills/direct-mental-world-motion/references/brand-look-system.md).

`build_look_profile.py` resolves a supplied kit or confirmed description, bundles its exact local assets and licences, records each value's source, generates a real `.cube` grade and validates contrast, finishing bounds and original-colour ΔE. `render_brand_board.py` shows the before/after palette, type, all twelve components, texture strip and thumbnail mock. A board is a required approval gate for normal production.

The [documentary recipe](skills/direct-mental-world-motion/references/documentary-recipe.md) is the main route when `style_mode: documentary` is explicitly selected. `documentary_pipeline.py` runs all fifteen stages with `project_state.json`, byte-bound source/output checkpoints and explicit brand-board, script and style-frame gates. A changed input invalidates dependent stages and their approvals. Native rendering can use one to eight local workers with identical frame bytes, bounded passes and repairable checkpoints.

The [component guide](skills/direct-mental-world-motion/references/documentary-components.md) covers all twelve native graphic types, including exact-vector title stings, chapter cards and end cards. `export_native_plate.py` supplies deterministic RGBA frames and a local seekable HTML viewer using the same native pixels. It is a parity route for optional local HTML composition; it does not assert execution of an unavailable third-party browser framework.

The [documentary thumbnail and poster guide](skills/design-mental-world-flyers/references/documentary-thumbnail-and-poster.md) extends that same profile to three different thumbnail propositions and a matching editable 4:5 flyer. `make_thumbnail.py` writes 1280×720 masters, the exact 168×94 previews, original assets/notices, live-type SVGs and reproducible manifests. `check_thumbnail.py` independently regenerates font masks and checks actual full/small pixels; the builder also runs `check_flyer.py` and measures the finished flyer text. These objective checks retain `rendered_review_required` until someone inspects the saved artwork.

### Two-brand sixty-second demonstration

[examples/documentary-demo](examples/documentary-demo/README.md) contains one original fictional Aster Relay story, a bundled labelled synthetic narration, fifty authored tableaux and two deliberately different creator kits. Northvale uses its 100 BPM heritage identity; Voltcrate uses its 140 BPM rebellious identity. The unchanged equation selects fifty shots for the same measured 60.13-second narration in both cases. Each full 1080p/24 fps movie covers 1444 frames, including only the final fractional-frame coverage required by the narration.

```bash
python examples/documentary-demo/run_demo.py --brand northvale --out outputs/northvale --workers 4 --authorize-fictional-demo
python examples/documentary-demo/run_demo.py --brand voltcrate --out outputs/voltcrate --workers 4 --authorize-fictional-demo
```

Repeat the same command to resume. `--until styleframes` stops after the initial native frames; `--one-pass` performs one bounded render pass. The explicit fixture authorization records permission to execute the requested fictional demonstrations without pretending that a person previously approved the board or listened to the soundtrack. Omit it to exercise the normal pipeline approval gates. Production runtime does not synthesize a voice or fetch any asset. The example guide supplies the Linux kernel-network-denial invocation, exact outputs and limitations.

Both creator versions use the same original props, script, voice and editorial windows. The profile changes their visual material, palette, fonts, grade, easing, exact mark and sound. Generated outputs are evidence only when actually rendered and reviewed; code availability and technical checks do not automatically satisfy the nine artistic scores.

See [SOURCE_NOTES.md](SOURCE_NOTES.md) for pinned upstream revisions, retained licence notices, adoption boundaries, reference-only sources and entries explicitly not used.

### Latest two-brand renders

The [current C2 render report and saved downloads](examples/documentary-demo/acceptance-followup/c2-8f2b674/README.md) identify both completed films from frozen source `8f2b674251a1e0c35665c2718a56feaa7f31542c`, with runtime changes through `2b601fd`. Each has **1,444 native 1920×1080 frames at 24 fps, 50 shots and a 60.1667-second picture duration**. The report links the actual MP4s, editable projects, audio/native archives, boards, [current brand comparison](https://chatgpt.com/library?file_id=libfile_fde3_f-a183143799748191a28c0b5daf549974_fab16917a1e881918218253bdf7fb8cf&account_id=personal), native gallery frames, thumbnails and 4:5 flyers.

Both final native design gates are valid within their **sampled-frame scope**: all 50 shots and 49 boundary windows per film, with 689 Northvale and 444 Voltcrate native PNGs actually inspected. The encoded movies measure **−14.0 LUFS / −2.7 dBTP Northvale** and **−14.0 LUFS / −2.8 dBTP Voltcrate**. Validation retains 173 distinct exact-source regressions with all 88 recorded runtime/test files freshly matched, plus 36 fresh delivery-helper passes. The retained 173 were not rerun during this production.

**Final creative acceptance remains open.** Writing is 4/5 from direct script reading; eight categories remain unverified because complete normal-speed playback and listening were not performed. The workspace disconnected during final publication. The report distinguishes 38 saved deliverables and published evidence from detailed local review supplements, playback ZIPs and the last root test run that could not be published or completed. The PR remains draft; no full Documentary Grade pass is claimed.

### Historical acceptance records

The [previous renderer report and downloads](examples/documentary-demo/acceptance-followup/main-7a5a4ff/README.md) contain the Northvale and Voltcrate films produced from source `7a5a4ffb29e61f1f4b4cb60330bd17248b05f0ef`, including the automatic brand-font selection fix and that revision's documentary renderer. Both films have 1,444 native 1920 × 1080 frames at 24 fps. The report links their MP4s, audio/editable/native-review archives, original proof images, brand boards, comparison, thumbnails, 4:5 flyers, encoded loudness and actual self-score rubrics.

That packet's focused regression run records 63 passing tests in five suites, with no failures, errors or skips. The report distinguishes completed technical checks and sampled-still observations from continuous playback, listening and artistic acceptance. Its `*-preview.jpg` files are explicitly labelled navigation previews; brand boards and small thumbnail PNGs retain their original bytes. The linked full proof ZIP retains the showcased native frames, original packaging images and unchanged evidence; the separate native-review archives retain all 689 Northvale and 444 Voltcrate review images.

These earlier films and their 63-test result remain historical; their scores and inspection counts do not transfer to C2.


The [earlier completion report](examples/documentary-demo/completion/COMPLETION.md) records the previous two brand films, an actual local Blender version, 803 passing code checks plus two metadata validations, fresh audio measurements, and the complete selected-frame reviews for that revision. Those brand films pass their stated sampled-frame design checks; below-target material/entry polish and unverified continuous playback/listening prevent an overall Documentary Grade certificate. The report preserves historical findings and explicit review corrections; those scores and inspection counts do not transfer to the latest movies.

The historical [full-resolution publication retry](examples/documentary-demo/completion/FULL_RESOLUTION_UPLOAD.md) adds 55 byte-exact recovered files: thirty native frame PNGs, both full thumbnails, both 4:5 flyers, the full seven-pair comparison and twenty profile/state/review JSON records. Both exact brand boards remain available. The [historical publication inventory](examples/documentary-demo/completion/full-resolution-publication.json) records their identities and the three aggregate execution reports that could not be recovered byte for byte. Original source execution receipts remain in the delivered review supplements. Full movies, complete native-review packets, editable projects and audio archives remain separate deliverables. The unchanged [compact inventory](examples/documentary-demo/completion/external-evidence.json) and its linked manifests describe the earlier packet at commit `6a6f359`; they are historical records, not the latest file-availability list. Restoring exact evidence changes neither those rendered films nor their review scores.

The demo's [comparison and export guide](examples/documentary-demo/README.md#compare-and-export-the-completed-movies) explains exact final-movie frame selection, source/checkpoint verification, independent ZIP parts for stems and generated editable assets, and the separate path-only portable scene. Native review observations can be bound to the unchanged final design gate; missing inspection never creates a passing rubric score.

## Run the checks

From the repository root:

```bash
node skills/direct-mental-world-motion/scripts/brand_engine_test.cjs
node skills/design-mental-world-flyers/scripts/brand_engine_test.cjs
python3 -B skills/direct-mental-world-motion/scripts/timing_test.py
python3 -B skills/direct-mental-world-motion/scripts/choreography_test.py
python3 -B -m unittest discover -s skills/direct-mental-world-motion/tests -p 'test_*.py' -v
python3 -B -m unittest discover -s skills/design-mental-world-flyers/tests -p 'test_*.py' -v
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
python3 skills/design-mental-world-flyers/scripts/check_flyer.py --help
```

The optional original-HTML and sample-audio parity inputs described by certain tests are not required for the normal commands above.

Repository tests also enforce the explicit production policy, retained third-party file/notice associations and the absence of literal brand colours or named fonts in active drawing code. The single-source acceptance test changes one recorded primary-accent override and compares actual pre-finish and finished pixels across all twelve components, all three thumbnail concepts and the flyer. It preserves the same hero bytes, fonts, copy, glyph masks, layout, materials, motion, sound and fixed craft inputs. These tests establish propagation and integrity, while actual media inspection establishes quality.

To extract review evidence from a real film and its matching shot-design manifest:

```bash
python3 skills/direct-mental-world-motion/scripts/extract_review_evidence.py \
  film.mp4 direction/Shot_Design.json \
  --out verification/new-review --full-resolution
```

The extractor records exact decoded-frame mappings, image hashes, native lossless shot samples and every boundary window. Contact sheets remain previews. Its output status is `extracted_only`; visual findings still need to be recorded by a reviewer. The triage tool flags luminance, texture, motion, contrast, clear-space and event-timing issues without certifying appearance. A final report includes the nine-category rubric, with uninspected categories marked unverified. See [final-export evidence](skills/direct-mental-world-motion/references/final-export-evidence.md), [quality triage](skills/direct-mental-world-motion/references/quality-triage.md) and [CHANGELOG.md](CHANGELOG.md).

## Spearix reference and sources

The [Spearix reference](skills/direct-mental-world-motion/references/spearix-example.md) records the confirmed identity and the approved **The Theatre of Value** production standard. New scripts receive their own assets and compositions. The finished reference film, private editable production project and audio stems are not included in this repository.

See [SOURCE_NOTES.md](SOURCE_NOTES.md) for source provenance and the scope of this public export. No repository-wide license has been selected.
