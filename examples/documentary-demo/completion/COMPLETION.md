# Documentary Grade integration — completed implementation and rendered evidence

**The implementation, regression checks and three offline productions are complete. The strict Documentary Grade artistic target remains below target or unverified.** Northvale and Voltcrate each have a finished 1080p film, brand board, seven matching native comparison frames, thumbnail, 4:5 flyer, four audio stems, editable project, full selected native-frame review and an honest nine-category rubric. A separate Northvale Tier A film also completed using the existing local Blender installation.

Both required brand films now have **valid final design records for their stated sampled-frame scope**. That result covers 382 actually inspected native PNGs per brand, all 50 shots and all 49 complete selected boundary windows. It does not certify continuous camera movement, editing rhythm, voice performance, sound design or overall artistic quality. The validator still reports `visual_quality: not_certified`.

This report supersedes the earlier [baseline acceptance report](../acceptance/ACCEPTANCE.md) for the current movies. Historical movies, observations and failures retain their original identities. The current runtime source is [`6c255564`](https://github.com/stanselorm-art/mental-world-directors/commit/6c2555640142c5df46ec0be8c3a8cd26a9cd7d7f); its final test evidence is [`d82e8d3a`](https://github.com/stanselorm-art/mental-world-directors/commit/d82e8d3a8e36a1fa9e9dd1f2eb5ff73f91fcf524). The original integration was merged through [pull request 1](https://github.com/stanselorm-art/mental-world-directors/pull/1). The subsequent evidence-publication retry has its own [file list and verification record](FULL_RESOLUTION_UPLOAD.md).

## Publication format and full evidence

This publication retry contains **55 byte-exact recovered files, totaling 67,464,100 bytes**: thirty native 1920×1080 frame PNGs, both full thumbnails, both 4:5 flyers, the original 1920×4256 comparison JPEG and twenty profile/state/review JSON records. Both exact brand boards and the earlier compact proof records remain available. The [current publication inventory](full-resolution-publication.json) records the recovered files, their original identities and their current repository paths. The [upload report](FULL_RESOLUTION_UPLOAD.md) records publication verification separately from recovery.

**Three aggregate execution reports could not be recovered byte for byte:** `northvale/offline-execution.json`, `voltcrate/offline-execution.json` and `northvale-tier-a/offline-execution.json`. They are not included or recreated from guesses. Their original hashes and sizes remain recorded; individual source execution receipts remain in the delivered review supplements. The original target was the 57 records omitted by the compact packet plus the full comparison, so this retry restores 55 of those 58 records. The three unchanged `production.json` records continue to describe the original evidence packet, including those unavailable aggregate paths.

The unchanged [external-evidence inventory](external-evidence.json), [exact-copy inventory](publication-exact-copies.json), [preview manifest](preview-manifest.json) and compact publication audits describe the earlier packet at commit [`6a6f359`](https://github.com/stanselorm-art/mental-world-directors/commit/6a6f359cb219cb28806d42c20da22cf58bfb7da4). Their counts and paths are historical. In particular, the preview manifest's former canonical comparison entry identifies the exact small JPEG now preserved under [compact-publication](compact-publication/brand_comparison.jpg), with its [original wrapper](compact-publication/brand_comparison.json). The current inventory records this relocation; the remaining per-production JPEG previews retain their original paths and bytes.

The native frames and full-size packaging linked below preserve the original inspected bytes. Restoring them changes no movie, source artwork, observation, measurement or score and establishes no additional review. Full MP4s, the complete selected native-review packets, editable projects, audio stems and supporting archives remain separately delivered. The main review supplements are `northvale-final-review-evidence-corrected.zip` (authoritative version 2, with original and version 1 history), `voltcrate-final-review-evidence.zip` and `northvale-tier-a-final-review-evidence.zip`. Their identities and those of the nineteen production archive parts remain in the [export summary](export-verification.json). These are named external deliverables, not public download URLs embedded in this repository.

## What was finished

The [prior-upgrade audit](../../../validation/documentary-integration/final-audit/prior-upgrade-and-sources-audit.md) confirms the earlier Sections 1–15 implementation. The subsequent integration retains the original timing equation, six transition meanings, distinct-shot accounting, default `mental_world` behavior and source/approval requirements.

| Work item | Completed implementation and evidence |
| --- | --- |
| Repository adoption | Pinned permitted material, retained upstream notices, 109 CC0 sound assets and font licences; excluded unavailable or unlicensed candidates. [SOURCE_NOTES.md](../../../SOURCE_NOTES.md) records the exact source boundaries and licence evidence. |
| Brand look system | Look-profile builder, schema, asset bundling, grade generator, validator and twelve-component board. The brand changes its palette, fonts, textures, material edges, grade, motion and sound through the same profile. |
| Documentary pipeline | Fifteen real checkpointed stages, authored script/voice timing, native components, physical layers, motion blur, finishing, sound, final encoding, review and editable export. |
| Copy corrections | Route cards print their actual propositions; the district chart prints its unit; chart values stay anchored; different outgoing copy and its reading surface clear across complete shutter intervals before incoming copy. |
| Scene construction | Original object families include parcels, shelves, ledger, receipts, riders, district buildings, clock, route, bridge and dispatch context. These are disclosed illustrations. |
| Local Tier A | Three actual CPU Blender environment plates, bounded one-plate checkpoints, interrupted-pass recovery, a full representative sequence and a complete final film. No Blender package, model or renderer was downloaded. |
| Packaging | Three thumbnail propositions per brand, selected 1280×720 image, actual 168×94 preview, separately composed 1080×1350 flyer, editable SVG/type source and profile-bound checks. |
| Verification | 803 passing tests/checks plus two metadata validations; three full final decodes; fresh independent audio measurements/reconstruction; full selected-frame review of both brand films and a separate bounded Tier A spot review. |

No production service, new account, paid plan, hosted generator, credential or server was added. Production used original local procedural artwork, the committed labelled synthetic narration, bundled licensed fonts and retained CC0/procedural audio. The per-production execution records preserve inherited network denial, parent/child EPERM probes, allowed executable identities and actual exit codes. An interrupted or checkpointed exit 75 remains incomplete evidence; it is never relabelled as delivery success.

## Exact completed movies

The three versions share the same original 171-word fictional Aster Relay story and unpadded narration. Every final movie contains **1,444 frames at 24 fps, 1920×1080, lasting 60.1666667 seconds**. The narration is 60.13 seconds; the picture only adds the final fractional-frame coverage. Each version uses the unchanged fifty-shot result of the approved equation.

| Production | Movie SHA-256 | Final state | Review scope |
| --- | --- | --- | --- |
| Northvale, Tier B | `7be7d5fa2d81cab3bc78cde90a152177aa0eceac4aeebd0b46c8d7cbd7afb337` | Complete, revision 81 | 382 native PNGs; 50 shots; 49 complete windows; amended sampled-frame gate valid |
| Voltcrate, Tier B | `8337a84ceb82058a6ec6519e28a68e6ab91ba780b4d064be08115aa6dc09e845` | Complete, revision 90 | 382 native PNGs; 50 shots; 49 complete windows; sampled-frame gate valid |
| Northvale, Tier A | `f4219b77542e3cdfe6ad43e46814ec8d33d407d3ea479e1e62c5a0e4278f782f` | Complete, revision 87 | Twelve native PNGs actually inspected; full review packet generated, not fully manually inspected |

The [Northvale](northvale/production.json), [Voltcrate](voltcrate/production.json) and [Tier A](northvale-tier-a/production.json) production records bind the copied evidence to exact source paths, hashes and state. Their restored original project-state snapshots are available for [Northvale](northvale/project-state.json), [Voltcrate](voltcrate/project-state.json) and [Tier A](northvale-tier-a/project-state.json). These byte-preserved records describe the actual production stages and artifacts. Their absolute paths identify where production occurred; they are not portable download paths or resumable relocated checkpoints. The three missing aggregate execution reports remain explicitly listed in the current inventory.

The producing runtime files were frozen before rendering. Documentation and final evidence additions do not change those runtime inputs. Full MP4s and generated editable/audio/native-review archives are delivered separately rather than embedded as large repository binaries.

## Fixed craft, variable brand

[The produced profile comparison](profile-comparison.json) verifies that both profiles contain identical fixed-craft dictionaries. Depth minima, camera/blur constraints, reading time, finishing order, colour-distance ceiling, loudness/peak limits, review gates and rubric minimum do not vary with the brand.

| Variable setting | Northvale | Voltcrate |
| --- | --- | --- |
| Visible palette | Forest green, cream and restrained gold | Near-black, cream, acid lime and magenta accents |
| Display typography | Bundled Yrsa Bold | Bundled Open Sans Condensed Bold |
| Body typography | Bundled Lato Regular | Bundled Lato Regular |
| Material/edge | Fine parchment, velvet-like ground, clean paper edges | Rougher stock/ground, torn paper edges, more visible texture |
| Motion configuration | Quintic easing, restrained speed, dissolve/match/fade family | More urgent profile settings and wipe-oriented reveals |
| Procedural score configuration | 100 BPM, organic chamber-style instrument models | 140 BPM, electronic pulse/bass/percussion models |
| Maximum measured numeric grade ΔE | 0.838631 | 0.701859 |
| Maximum measured `.cube` grade ΔE | 0.736104 | 0.701859 |

Both grade patch measurements are below the fixed ΔE ceiling of 6. These measurements test grade-only patches; they do not establish every final-film colour or perceptual quality. The actual encoded samples show the visible brand difference. The narration stem bytes are identical, while music, SFX and ambience stem bytes differ. Parameter and byte differences establish implementation; listening remains necessary to judge the resulting sound character.

The regression matrix includes actual single-accent propagation across all twelve components, all three thumbnail concepts and the flyer. It also checks that active component/drawing code contains no literal brand colours or named brand fonts. Brand-specific values belong to the supplied kits and resolved profile.

## Boards, matching frames and packaging

| Deliverable | Northvale | Voltcrate |
| --- | --- | --- |
| Exact brand board | [Board](northvale/brand_board.png) | [Board](voltcrate/brand_board.png) |
| Produced profile snapshot | [Exact profile](northvale/look_profile.json) | [Exact profile](voltcrate/look_profile.json) |
| Selected thumbnail | [Full 1280×720 PNG](northvale/thumbnail.png), [exact 168×94 image](northvale/thumbnail-168x94.png) | [Full 1280×720 PNG](voltcrate/thumbnail.png), [exact 168×94 image](voltcrate/thumbnail-168x94.png) |
| 4:5 flyer | [Full 1080×1350 PNG](northvale/flyer.png) | [Full 1080×1350 PNG](voltcrate/flyer.png) |
| Packaging measurements | [Report](northvale/packaging-report.json) | [Report](voltcrate/packaging-report.json) |
| Native review records | [Current notes](northvale/native-review.json), [index](northvale/native-index.json), [bound ledger](northvale/reviewed-shot-ledger.json), [exact gate](northvale/final-design-validation.json) | [Current notes](voltcrate/native-review.json), [index](voltcrate/native-index.json), [bound ledger](voltcrate/reviewed-shot-ledger.json), [exact gate](voltcrate/final-design-validation.json) |
| Actual self-score | [Exact rubric](northvale/self-score.json) | [Exact rubric](voltcrate/self-score.json) |

Northvale's authoritative full notes and ledger are exact copies of `authoritative/native-review-notes.json` and `authoritative/reviewed-shot-ledger.json` in its corrected review ZIP. Voltcrate's are exact copies of `voltcrate-native-review/native-review-notes.json` and `voltcrate-final-bound-review/reviewed-shot-ledger.json` in its review ZIP. The restored indexes identify all selected original PNGs; only the showcased and disclosure/spot-review frames enumerated in the current publication inventory are copied into this repository. The complete native packets remain in the external archives. Profile snapshots are inspection records; their referenced fonts, logos, LUTs and other runtime assets remain bundled at the recorded locations in the editable exports.

The canonical [brand comparison](../brand_comparison.jpg) is the original **1920×4256 JPEG**. The [comparison sidecar](../brand_comparison.json) and [unaltered full extraction record](comparison-extraction-full.json) identify its source movies and exact frame/PTS mappings. The exporter decoded both entire films and verified their PTS sequence before selecting these seven matching frames. The original extraction record retains `left/` and `right/` export paths; the [current publication inventory](full-resolution-publication.json) maps them to `northvale/frames/` and `voltcrate/frames/` here. The unchanged [comparison history](comparison-history.json) describes the earlier compact publication; its small-preview identity resolves to the archived [512×1135 JPEG](compact-publication/brand_comparison.jpg).

| Encoded shot sample | Northvale native PNG | Voltcrate native PNG |
| --- | --- | --- |
| Opening, frame 20 | [Frame 20](northvale/frames/frame_000020.png) | [Frame 20](voltcrate/frames/frame_000020.png) |
| Title, frame 204 | [Frame 204](northvale/frames/frame_000204.png) | [Frame 204](voltcrate/frames/frame_000204.png) |
| Origin, frame 240 | [Frame 240](northvale/frames/frame_000240.png) | [Frame 240](voltcrate/frames/frame_000240.png) |
| District chart, frame 638 | [Frame 638](northvale/frames/frame_000638.png) | [Frame 638](voltcrate/frames/frame_000638.png) |
| Crisis, frame 810 | [Frame 810](northvale/frames/frame_000810.png) | [Frame 810](voltcrate/frames/frame_000810.png) |
| Districts/crossings, frame 1000 | [Frame 1000](northvale/frames/frame_001000.png) | [Frame 1000](voltcrate/frames/frame_001000.png) |
| End card, frame 1427 | [Frame 1427](northvale/frames/frame_001427.png) | [Frame 1427](voltcrate/frames/frame_001427.png) |

These links open exact 1920×1080 PNGs extracted from the finished encodes. The full comparison uses reduced cells to show the two brands side by side; individual PNGs are the native evidence. The retained 640×360 JPEGs remain navigation previews. Their historical [preview-conversion inspection](preview-checks.json) records only the two navigation images displayed after conversion and adds no craft certification. The original baseline comparison is preserved under [historical-comparison](../acceptance/historical-comparison/), and the historical report continues to link its original bytes.

The recorded packaging inspection displayed both full-size thumbnails, both exact 168×94 images, both full-size flyers and the full current comparison. The three-word thumbnail headline remained readable at the tested small size. The flyer preserved the fictional-story disclosure and each brand mark. [Literal packaging observations](final-packaging-comparison-review.json) retain the simplified geometry and stepped-edge limitations. Restoring the original files and retaining reduced previews does not change those findings or certify additional detail.

## Audio measurements and reconstruction

| Final encoded AAC | Northvale B | Voltcrate B | Northvale A |
| --- | ---: | ---: | ---: |
| Integrated loudness | −14.0 LUFS | −14.0 LUFS | −14.0 LUFS |
| Loudness range | 1.4 LU | 1.4 LU | 1.4 LU |
| Reported true peak | −2.7 dBTP | −2.8 dBTP | −2.7 dBTP |
| Conservative peak upper bound | −2.65 dBTP | −2.75 dBTP | −2.65 dBTP |
| Technical loudness result | Pass | Pass | Pass |

The final AAC was measured again independently with FFmpeg `ebur128` true-peak analysis. Each of the four processed stems is stereo 24-bit PCM at 48 kHz, starts at sample zero and contains 2,888,000 samples. Both the summed premaster and normalized mastered PCM reconstructed bit for bit. The tests also checked source/cue transforms and retained asset notices. Source and project-state hashes were unchanged during verification.

Reports: [Northvale](northvale/audio/audio-review.json), [Voltcrate](voltcrate/audio/audio-review.json), [Tier A](northvale-tier-a/audio/audio-review.json). The repository includes measured loudness, binding, cue provenance and replay summaries. Complete supporting WAV/log/annotation files remain in the separately delivered review-evidence bundles. No reviewer listened to these tracks; no sound-design or voice score is inferred from loudness or matching PCM.

## Honest rubric and remaining acceptance gaps

| Category | Northvale | Voltcrate |
| --- | ---: | ---: |
| Layering/depth | 3/5 | 3/5 |
| Camera | Unverified | Unverified |
| Finishing | 3/5 | 3/5 |
| Typography/information design | 3/5 | 3/5 |
| Editing rhythm | Unverified | Unverified |
| Sound design | Unverified | Unverified |
| Voice | Unverified | Unverified |
| Writing | 4/5 | 4/5 |
| Brand fit | 3/5 | 3/5 |

The held copy is readable in the selected states, and the corrected route/chart content is actually present. Entry reveals still have partial or temporarily low-contrast new copy and translucent world-image overlap. Fine diagonals, clock marks, cables and building edges show stepping. Materials remain simplified procedural illustrations, with repeated card/hero arrangements and limited physical richness. These observations justify the below-target static scores. They do not disappear because the schema, pipeline, byte-integrity and selected-frame gates pass.

The labelled fictional script has a concrete promise, growth, a hidden refunds metric, bridge crisis, corrective action and a close that resolves the premise. Its writing score concerns the actual written text and fictional sourcing, not unperformed listening. Naturalness, intelligibility, phrase emphasis, soundtrack development, camera smoothness and continuous editing rhythm remain unverified.

The strict Section 5 target requires every category at least 4/5 and every applicable gate. **That target is not claimed.** The work also does not establish an independently provisioned local workstation passing the complete Tier A review. It establishes actual Blender execution in this existing sandbox. Optional three.js/HTML/Whisper paths are not claimed to have executed. Long-form and 4K qualification remain untested scale limits, not additional required sixty-second demo deliverables.

### Correction of an erroneous disclosure observation

An initial Northvale review incorrectly reported clipped fictional-story disclosure in boundary B12. Individual reopening of the unchanged native frames and decoded-pixel comparison did not reproduce that claim. The reviewer and root confirmed the complete disclosure. The original observation and invalid gate, together with version 1 amended records, remain preserved in the corrected external review ZIP. Their exact history, including the restored large notes and ledgers, is also present under [review-history](northvale/review-history/); the [current publication inventory](full-resolution-publication.json) records their identities. The authoritative version 2 notes explicitly identify the original claim as erroneous and superseded, and the [current gate](northvale/final-design-validation.json) retains the corrected sampled-frame result. The movie and source pixels were never edited to remove a finding.

The [Northvale production record](northvale/production.json), [observation correction](northvale/b12-observation-correction-001.json), [scope-wording correction](northvale/scope-wording-correction-002.json) and [amended binding](northvale/amendment-binding.json) identify the original and versioned corrected evidence. The unchanged observation binder and unchanged final validator produced the current valid sampled-frame result with all 209 original sources still matching. The original editable export contains pre-amendment review extras; the separately supplied **corrected Northvale review-evidence bundle** is the authoritative later supplement. Tier A's limited spot review also records and retracts an analogous nonreproducible initial observation. No overall craft score was raised by these corrections.

## Actual Tier A result

The existing `/usr/bin/blender` 4.3.2 CPU route rendered original depot, bridge and reconciliation-desk plates, retaining editable `.blend` files, input JSON, manifests and logs. All 1,444 final frames, sound, encode, QA and delivery then completed. The exact [twelve-frame spot review](northvale-tier-a/native-spot-review.json) names the original native files. The representative [depot](northvale-tier-a/frames/frame_000004.png), [desk](northvale-tier-a/frames/frame_000369.png) and [bridge](northvale-tier-a/frames/frame_000831.png) links open restored 1920×1080 PNGs from the actual encoded film. All twelve spot-review images, the [native index](northvale-tier-a/native-index.json), [profile snapshot](northvale-tier-a/look_profile.json) and [project state](northvale-tier-a/project-state.json) are included in this publication retry; their identities are recorded in the [current inventory](full-resolution-publication.json).

The added 3D context is visible, but its translucent superposition over existing world geometry does not achieve unified cinematic staging. Its materials, lighting and fine edges need refinement. The full 382-image packet was generated and exported; only the twelve named frames were manually inspected. This bounded review is neither an all-shot/all-boundary pass nor a 4/5 Tier A certificate.

## Tests, archives and reproducibility

The [final frozen regression matrix](../../../validation/documentary-integration/completion-copy-tests/README.md) records **660 unittest cases and 143 custom checks, totalling 803**, plus **two metadata validations**, with zero failures, errors, skips or expected-failure substitutions. The [summary](../../../validation/documentary-integration/completion-copy-tests/summary.json) and [independent verification](../../../validation/documentary-integration/completion-copy-tests/root-verification.json) retain exact logs, hashes and source inventories for 167 Python/Node/schema files. The interrupted initial matrix is disclosed; only the unfinished suite was rerun, and its real complete result was collected.

Every media export verifies its original movie, input sources and artifact hashes, keeps ordinary ZIP parts below 200 MiB, and reopens every ZIP to check every member. The [export summary](export-verification.json) binds all nineteen archive parts to the three exact original export indexes. The generated editable package includes exact fonts/notices, profile/LUT/logo assets, source artwork, script/research/timing, packaging SVGs, four stems and original reports. The optional native-review parts contain all selected lossless PNGs. The separate portable scene is a documented path-only derivative. Repository code is supplied through Git at the recorded runtime revision.

Completed inactive PNG frame caches and temporary ZIP copies may be released only after those exact archives and movies are saved and verified. Archival receipts preserve the removed paths and hashes and recheck retained files. An archived original state is an audit record, not a resumable checkpoint. Re-render the portable scene into a new directory with its matching source; do not resume a relocated or cache-released original state.

The [compact peer-audit summary](peer-evidence-audit.json) preserves the scope and counts of the full audit: 108 original exact copied/source evidence mappings, all three movies, twelve stems and 167 frozen runtime files. The full 102,317-byte audit has SHA256 `0da2f3cb0b2e7bbc99ecb81a5faf4b0d4ed88ece59f73238fb1a24abeda82f17`. Its 1,224 bounded integrity checks reported zero failures. Those checks concern the complete original evidence packet; the later JPEG previews have their own publication manifest. They are evidence checks, not additional regression-test cases, playback or artistic certification.

The historical [compact packet audit](compact-evidence-audit.json) verified 62 exact copies, 35 preview identities and dimensions, 57 explicitly external full records, the declared comparison-history derivative and all 167 unchanged runtime files, with zero failures. The unchanged [compact publication checks](publication-checks.json) record that packet's content-policy result, local Markdown destinations, exact-copy and preview identities, changed-file manifest comparison and frozen-source verification. Both records describe the publication at commit `6a6f359`; they were not rerun against this restored-file tree and do not certify its current canonical comparison path.

The separate [full-resolution publication checks](full-resolution-publication-checks.json) describe recovered-file integrity, preserved historical evidence and runtime identity for this retry. The [upload report](FULL_RESOLUTION_UPLOAD.md) identifies every changed path, the three missing aggregate reports and the scope of remote verification. Publication checks establish file integrity and availability; they add no rendered-frame, playback, listening or artistic judgment.

The unchanged [CHANGED_FILES.md](CHANGED_FILES.md) is the historical 1,380-file list for the original integration in pull request 1. This evidence-publication retry has its own change list in the upload report. All adopted, reference-only and unused requested repositories and their licence dispositions remain listed in [SOURCE_NOTES.md](../../../SOURCE_NOTES.md) and in pull request 1. No installed skill or plugin is claimed to have been republished by a Git commit.
