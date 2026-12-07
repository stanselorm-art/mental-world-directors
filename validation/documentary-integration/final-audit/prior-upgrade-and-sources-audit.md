# Earlier upgrade and source inventory audit

**Audit date:** 2026-12-07. **Reviewed checkout:** `stanselorm-art/mental-world-directors`, local commit `f05e9ec84ec1437aad3bfc766d569527e9af4fbb`, published with an independently verified identical Git tree as `59c6db157b954a807daf07f281ef916bb8488734` on `documentary-integration`.

**Finding: all 15 numbered upgrade sections have individual implementation commits and retained repository evidence.** No missing section-level implementation was found in this audit. This is a finding about implementation and its recorded technical verification. It does not convert the earlier films' disclosed artistic limitations into passing scores, assert that the feature work is merged into `main`, or claim that installed skills have been republished.

The original `Mental_World_Directors_Upgrade_Brief.md` was recovered and read in full: 25,428 bytes, SHA-256 `a001015c2d245fe901030ede6b5857213d5edd4bde1845e821359a52fcf7f2b7`. The [machine-readable audit](prior-upgrade-and-sources-audit.json) records all 15 full commit IDs and changed-file lists, source-note and notice hashes, asset verification and historical test-log verification. All work for this audit was read-only against the repository and existing productions.

## 1. Original Sections 1–15: completion evidence

In this table, **M** means `skills/direct-mental-world-motion/`, **F** means `skills/design-mental-world-flyers/`, and **A** means `examples/documentary-grade-demo/acceptance/`. Paths refer to the reviewed checkout. The numbered commits run consecutively from the published base `0c5132503e14d6236927a82a00e51cb7671c0372` through `35060c992456646e8eb31d3f0470ceb6cac05841`; all remain ancestors of the audited integration head.

| Original section | Implementation commit | Concrete completion evidence |
| --- | --- | --- |
| **1. Tiered pipeline and portable media tools** | `32b804e` | M:`references/production-tiers.md`, `scripts/detect_environment.py` and `media_tools.py`; timing, timeline validation and review extraction accept explicit native tools and measurement fallbacks. `test_environment.py`, `test_media_tools.py` and `test_video_fallback.py` cover the routes. The recorded restricted Tier B acceptance exercised missing FFprobe. |
| **2. Documentary Grade quality bar** | `82e8802` | M:`references/documentary-grade.md` defines depth/atmosphere, parallax, camera grammar, finishing order and bounds, reading/word timing, sound, voice, formats and the nine-category rubric. The skill and production QA link this contract. Later Section 15 amendments retain the contract while adding production lessons. |
| **3. Pure-Python 2.5D compositor** | `a7ca06f` | M:`scripts/compositor/` includes rendering, premultiplied compositing, easing, textures, exact-file typography, components, finishing and chunk/resume encoding. Its procedural example is 540 frames at 30 fps, **18 seconds**, satisfying the separate 15–20-second compositor-fixture requirement. Tests include components, compositor render/I/O and finishing. |
| **4. Licensed assets and cutout preparation** | `bfc2952` | M:`references/asset-sourcing.md`, `scripts/asset_manifest.py` and `prepare_cutouts.py` establish source priority, permission evidence, alpha/mask/colour-key paths and an optional explicitly local model route. `test_asset_manifest.py` and `test_cutouts.py` cover provenance and failure cases. |
| **5. Word-level timing** | `a316ed8` | M:`scripts/align_words.py` and the timing guide provide installed-local recognition adapters and labelled energy/syllable approximation, with script/source binding. `test_alignment.py`, `test_timing_alignment.py` and timing regressions cover integration. Synthetic timing in the bundled demo is separately labelled; it is not presented as recognition or a human recording's forced alignment. |
| **6. Voice-recording guide** | `419b47a` | M:`references/voice-recording-guide.md` covers user recordings first, room/mic setup, phrase performance, editing, exact local FFmpeg processing commands, preserved sample counts and `Voiceover_Master.wav` handoff. `test_voice_guide.py` verifies the supplied preparation example. |
| **7. Procedural sound and four-stem mastering** | `0f1e149` | M:`scripts/sfx_kit.py`, `mix_audio.py` and `references/sound-design.md` implement seeded cue families, placement, licensed-source preference, voice processing, sidechain music ducking, aligned voice/music/SFX/ambience stems and actual loudness measurements. `test_sfx.py` and `test_audio_mix.py` provide executable coverage. |
| **8. Documentary writing** | `fe1bd0a` | M:`references/documentary-writing.md` covers permission-aware revision, hooks/stakes/causal payoff, writing for speech, information cadence and source integrity. Its annotated fictional Northline Workshop example has 203 words, with an explicitly estimated 67.7–87.0-second spoken duration and a claim ledger. This writing example is distinct from the shorter technical acceptance film. |
| **9. Explicit documentary subject mode** | `35fb93e` | M:`scripts/validate_style_mode.py`, both skills' `references/style-modes.md`, skill entry points and QA preserve inanimate `mental_world` as the default while allowing appropriately documented documentary subjects. `test_style_mode.py` covers opt-in and required rights/context/reconstruction evidence. |
| **10. Native-frame review and warning-only triage** | `09813bf` | M:`scripts/quality_triage.py`, `quality_metrics.py` and `extract_review_evidence.py` provide actual decoded-frame analysis and native shot/boundary evidence; QA/export references require inspection beyond contact sheets. Tests cover metrics, triage and review evidence. Unobserved content and rubric categories remain unverified. |
| **11. Host-independent skill entry points** | `8f26432` | Both `SKILL.md` files and `agents/openai.yaml` preserve skill names and implicit invocation, route detailed guidance into references and use the host's normal file-delivery route. M:`references/tool-routing.md` and `remotion-production.md` document local optional tooling. Both metadata checks passed in the retained upgrade regression run. |
| **12. Shared still finishing and thumbnail workflow** | `573fa6c` | F:`scripts/finish_still.py`, `references/still-finishing.md` and `youtube-thumbnail.md` reuse motion finishing/type/material support, retain documentary mode and specify a 1280×720 thumbnail with an exact 168×94 review preview. F:`tests/test_finish_still.py` covers the shared implementation. |
| **13. Examples, regression tests and setup documentation** | `8eb3875` | `examples/documentary-grade-demo/` contains the fictional brief/script, ledger, scene, commands, expected outputs, original assets and provenance. README, CHANGELOG, requirements and SOURCE_NOTES document tiers, platform setup and licensing. Existing brand/timing/choreography/design/review tests were extended; demo, audio and Blender-plate tests were added. |
| **14. Executed technical acceptance** | `20cad79` | A:`SECTION14_ACCEPTANCE.md` records actual Tier B offline/restricted execution and a Tier A run using twelve Blender 4.3.2 plates. Both outputs: 1920×1080, 349 frames at 24 fps; final AAC **−13.9 LUFS / −3.5 dBTP**; four aligned stems. Evidence covers 12 shots and 11 complete boundaries. Recorded total: **519 tests/checks plus two metadata checks**. Restorable original MP4 parts and preservation records remain under `acceptance-packaging/`. |
| **15. Lessons from production** | `35060c9` | M:`scripts/quality_triage.py` and directing/QA/transition references add pixel-bound match-cut displacement and visible passing-motion checks, moved-hero lighting and off-camera-light guidance, and honest synthetic-audio limits. A:`SECTION15_ACCEPTANCE.md` records both actual movies' 349-frame scans, five visible passing frames and subpixel measured match-cut offsets; old warnings remain. Final recorded total: **529 tests/checks plus two metadata checks**, no failures/skips. |

### Acceptance qualifications that must remain in the PR

The prior Tier B run was a fresh output project with capability restrictions inside the existing host, not a newly provisioned operating system. Blender ran as a real local executable inside that same host; Windows, macOS, Claude desktop and a separate user's computer were not exercised. The actual optional local model packages/weights and Remotion were not broadly certified by these runs.

The old 14.54-second acceptance films retain camera, finishing and typography scores of **3/5**. Editing rhythm, sound and voice remain unverified because no continuous playback/listening review was performed. Each movie retains **24 triage warnings**; overall artistic `quality_pass` is `null`. The old brief allowed a below-four category to be disclosed as a limitation. These records therefore support completed implementation and qualified technical acceptance, not a claim of nine artistic scores at or above four.

Original validation-history IDs (`beb97dd…` for Section 14 and `72e88b2…` for Section 15) differ from the public transport-packaging commits above. `acceptance-packaging/validation/section14-preservation.json` and `section15-preservation.json` explain the relationship; do not substitute one kind of commit ID for the other. The nine retained Section 15 suite-log hashes were independently checked in this audit and match their recorded results.

## 2. Integration repository and licence inventory

The authoritative adoption record is [SOURCE_NOTES.md at the audited commit](https://github.com/stanselorm-art/mental-world-directors/blob/59c6db157b954a807daf07f281ef916bb8488734/SOURCE_NOTES.md). Upstream availability/licence observations below are its **recorded 2026-12-06 checks at pinned revisions**. This audit checked local retained bytes; it did not make a new network claim about an upstream repository's current default branch.

### Adopted: ten repositories, including three explicitly authorized relocations

| Repository | Pinned revision | Recorded licence | What was taken; implementation boundary |
| --- | --- | --- | --- |
| `kajisho5/ffmpeg-skill` | `7d7c17b031631308c8a0aaefbd5b3e3211b62930` | MIT | Probe/edit/verify contract, supplied-caption and offline review workflow adapted into original `finish_edit.py` and finishing guidance. No upstream executable or installer copied. |
| `Barty-Bart/motion-graphics` | `3d83d987d658601d8a1269eb691622bdcd427335` | Root MIT; Geist OFL and Lucide ISC notices; selected sounds CC0-1.0 | Motion-craft guidance adapted; **109 bundled CC0 OGG files** vendored with exact notices/inventory. No Geist/Lucide assets, remote-only Mixkit assets or downloader adopted. Missing paper/page families use procedural synthesis. |
| `CloudAI-X/threejs-skills` | `0e181866f095b5f06d005133876e926515390d95` | MIT | Original optional local 3D-plate guidance derived from camera, texture and postprocessing concepts. No code, models, packages or runtime copied; optional browser/three.js execution was not demonstrated. |
| `heygen-com/hyperframes` | `c328763ae0f2a1eac694273d1e92cd7d3062bbe6` | Apache-2.0 | Local deterministic seeking, readiness, captions/data and alpha-export concepts adapted into guidance. No catalogue code/media/CDN, Studio/chat app, account or hosted rendering. Optional CLI execution was not demonstrated. |
| `iart-ai/motion-skills` | `e8ba1f4eb2bcca3d1639d7545b9cd2bcfe4a3c6f` | MIT | Deliver-and-verify sequence adapted through the existing native review extractor and original triage integration. No upstream shell scripts, API/MCP or dependencies copied. |
| `iart-ai/kinetic-typography-skills` | `2b79c81230c6647a344844f9ed53b6fa07f3f1f9` | MIT | Officially linked pack, separately licence-checked after explicit user approval. Typography settlement, reveal timing and readable holds adapted in original prose. |
| `iart-ai/data-animation-skills` | `6570c0c4fbc9daa8d7ac1f1163a890352344206b` | MIT | Officially linked, separately checked/approved pack. Numeric inputs, formatting, progress, identity and final-value holds adapted in original prose. No code, data or automatic gap filling copied. |
| `iart-ai/motion-design-skills` | `b85e50c4cef5ff17aa2187a10d49d2dae9226c74` | MIT | Officially linked, separately checked/approved pack. Purposeful easing, safe areas, background hierarchy and loop inspection adapted in original prose. No assets, presets or animation libraries copied. |
| `openai/whisper` | `86098128c0b4f24f0e2aa2994de830614b474227` | MIT | Local word-timestamp knowledge documented; current installed-local adapters remain authoritative. No Whisper package, model weights, download helper or API added. |
| `vyralcontent/content-skills` | `349e495d97029a3e6303a7510e3f39c73f36d8fe` | MIT | Truthful hooks, retention and short-to-long-form bridges adapted into original writing/cutdown guidance. No scripts, publishing service, analytics or unsupported performance claims copied. |

All ten corresponding files in `third_party/licenses/` are present. The audit checked their bytes and expected MIT/Apache licence text; exact SHA-256 values are in the JSON companion. No missing retained adoption notice was found.

### Reference only: three repositories

| Repository | Pinned revision | Recorded licence/status | Boundary |
| --- | --- | --- | --- |
| `mattypark/Motion-graphics-skill` | `5db5896235cb2894dab70a94e89d004dfc28d444` | No licence/permission file; README all-rights-reserved statement | No code, prose or assets adopted. Different installation account and hosted-voice workflow remain excluded; general approval-gate sequencing needs no import. |
| `zhuyansen/awesome-claude-video-skills` | `f0475845b4e130757510b4140eb835f159206758` | Actual licence dedicates the list's original selection/grouping/text to CC0-1.0; GitHub classifier says `NOASSERTION` | Research index only. This corrects the brief's classifier shorthand without expanding adoption permission or licensing listed projects. |
| `yt-dlp/yt-dlp` | `8a9aca7067428e6f51179854f51da86d2c8dfab9` | Source Unlicense; some release bundles carry additional GPLv3+/ISC/MIT terms | Optional existing local reference-study tool only, for media the user may access. Not a dependency or production footage/audio/subtitle source. No distribution copied. |

### Excluded: six requested repository names and one non-repository item

| Requested name | Observed licence/revision/status | Disposition |
| --- | --- | --- |
| `LPengYang/MotionClone` | `8b3d937f005a90c2950c2ec96332fa5c34190c70`; no licence file observed | Not used: excluded diffusion/model-generation workflow with separately obtained weights. No precise GPU-memory requirement claimed. |
| `Bujiazi/MotionClone` | Exact-name request redirects to the same GitHub repository ID and canonical revision as `LPengYang/MotionClone`; no independent fork observed | Not used; same exclusions. No replacement repository guessed. |
| `ychol-kr/claude-ffmpeg-skill` | Exact-name request returned 404; no revision/licence observed | Unverified, not used. |
| `kurbaltaev/ghost-editor` | Exact-name request returned 404; no revision/licence observed | Unverified, not used. |
| `agncidaniel/claude-shorts` | Exact-name request returned 404; no revision/licence observed | Unverified, not used. |
| `impertio-studio/threejs-claude-skill-package` | Exact-name request returned 404; no revision/licence observed | Unverified, not used. |
| `segment-zero-style` | No public repository URL, revision or licence supplied | Unverified, not used; no DM/reel material acquired. |

A 404 is an observed access result, not proof of deletion, privacy or a spelling mistake. The iArt relocation is the one explicitly authorized adoption-path change. The curated-list classifier, MotionClone redirect and yt-dlp distribution qualifications are recorded factual differences, not silent substitutions.

## 3. Retained assets and other upstream tool references

The independent local-byte check verified all **109 CC0 files, totaling 2,381,752 bytes**: SHA-256, Git blob SHA, file size, CC0 declaration and retained `LICENSES.md` hash all match `assets/sfx/cc0/inventory.json`. This does not claim independent verification of every originating sound page or a new rights grant.

All four current brand-font files and their retained notices match `assets/fonts/catalog.json`: **Yrsa Bold and Lato Regular/Bold are OFL-1.1; Open Sans Condensed Bold is Apache-2.0**. The latter is an explicitly supplied kit font; automatic fallback is restricted to the OFL entries. The earlier compositor fixture separately retains renamed DejaVu/Bitstream Vera subsets and their notice. The two fictional creator marks and Aster Relay artwork are original project material, not copied third-party identities. The repository still declares **no repository-wide blanket licence**.

SOURCE_NOTES also retains these earlier tool/dependency references. They are not extra Section 2 adoptions, bundled render runtimes or automatic installers:

| Tool/project | Recorded licence and use |
| --- | --- |
| Python; Pillow; NumPy | PSF and incorporated notices; MIT-CMU; BSD-3-Clause respectively. Existing local baseline, not vendored runtimes. |
| `seccomp/libseccomp` | LGPL-2.1; optional Linux acceptance restriction harness only. |
| FFmpeg and libx264 | FFmpeg distribution-dependent LGPL/GPL components; tested build includes GPL/libx264. libx264 GPL. No binary bundled. |
| Blender | GPL with component/distribution-version qualifications; optional local plates, no runtime/code copied. |
| `nodejs/node` | MIT plus bundled third-party notices; existing brand engine/optional tooling. |
| Remotion | Its own licence/eligibility terms; optional permitted free local use, not an unrestricted MIT dependency. No account/runtime copied. |
| `SYSTRAN/faster-whisper`; `ggml-org/whisper.cpp` | MIT code; optional existing local model routes. Model and transitive notices remain separate. |
| `danielgatis/rembg` | MIT code; optional installed local ONNX cutout route, separate model evidence required. |
| `OHF-Voice/piper1-gpl` | GPL-3.0; optional local synthesis, separate voice/model terms. No binary/model bundled. |
| `festvox/flite` / CMU SLT | Flite permission/component notices retained with the pre-baked synthetic voice. Output audio is bundled; implementation and trained voice model are not. |
| `fonttools/fonttools` | MIT; authoring-only subset preparation for the earlier fixture, no code copied. |

## 4. Scope of this audit

This audit read the original and integration briefs, implementation history, source notes, acceptance summaries and retained machine evidence. It independently verified ancestry, local adoption notices, all current vendored CC0 and brand-font bytes/notices, and all nine historical Section 15 suite logs. It did not rerun the old regression matrix, restore its films, repeat upstream GitHub requests, listen to either film or certify the new revised productions. Those operations have their own explicit execution/review records.

The corrected Northvale/Voltcrate productions started after the first renders exposed readability defects. Their eventual movie hashes, visual decisions and fresh audio measurements must be used for the final integration acceptance; superseded first-run evidence and this historical audit cannot stand in for that review.
