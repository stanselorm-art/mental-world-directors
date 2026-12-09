# The Promise of Tomorrow — two creator looks, one fictional story

This is an original 60.13-second fictional documentary about Aster Relay, a small delivery business whose completion metric hides customer harm. Northvale and Voltcrate are fictional **creator brands**, not the film's subject. The same 171-word script, narration and fifty editorial windows are used for both versions. All dates, events, companies and figures are explicitly invented in [research/sources.md](research/sources.md).

The demonstration exercises the production pipeline with actual procedural illustrations, twelve available information components, three chapter cards, an exact-logo title sting and end card, word-timed type, physical depth, temporal blur, profile finishing, a chapter-aware score, vendored CC0 effects and procedural foley. Its pictures are simulated paper/cutout collages of original drawings. They are never represented as archival photographs.

## Latest completed renders

The [current C2 report](acceptance-followup/c2-8f2b674/README.md) covers the fresh Northvale and Voltcrate films from frozen source `8f2b674`, with runtime changes through `2b601fd`. Both are **1920×1080, 24 fps, 1,444 frames, 50 shots and 60.1667 seconds**. It provides real film/project/audio/native downloads, both boards, the [current comparison](https://chatgpt.com/library?file_id=libfile_fde3_f-a183143799748191a28c0b5daf549974_fab16917a1e881918218253bdf7fb8cf&account_id=personal), native gallery frames, thumbnails, flyers and honest rubric status.

The final native design gates are valid for their sampled-frame scope: **689 Northvale and 444 Voltcrate PNGs actually inspected**, all 50 shots and all 49 boundary windows per film. Encoded audio measures **−14.0 LUFS / −2.7 dBTP Northvale** and **−14.0 LUFS / −2.8 dBTP Voltcrate**. The evidence separates 173 retained exact-source test passes, a fresh 88-file identity check and 36 fresh delivery-helper passes.

**Continuous playback, listening and final creative acceptance remain unverified.** Writing has a text-only 4/5; the other eight categories have no invented score. The workspace disconnected during publication, so detailed local review supplements, the playback ZIPs and the final root test run remain unfinished. The report lists what is published and what is blocked; the earlier packets below remain historical.

## Prerequisites and local scope

Use the repository's already installed Tier B baseline: Python 3.11+, Pillow, NumPy and native FFmpeg with PNG, libx264, AAC, librsvg and the documented audio filters. FFprobe is optional. **Tier B is the default** and does not invoke Blender or require a browser. Exact SVG logo rasterization needs that FFmpeg build's existing librsvg support; the tool fails explicitly if unavailable. No package, model, font, recording, browser or artwork is downloaded during execution. The bundled font and SFX notices are recorded in the repository source inventory.

The optional Tier A route additionally requires an already installed **Blender 4.2 or newer**, selected by its explicit executable path. It uses CPU Cycles and Blender's bundled Python modules; it neither adds Python packages to Blender nor downloads a renderer or denoiser. System Python remains responsible for the native compositor, profile validation and image verification.

The narrator is a **stock local synthetic voice**. The runtime only verifies and decodes the committed lossless recording; Flite/Piper or a speech model is not needed. Its word times are the actual synthesis intervals, not independent forced alignment. The voice is unpadded when measuring formula T. Its exact source is 962080 samples at 16 kHz, or 2886240 samples after 48 kHz conversion.

| Property | Both films |
| --- | --- |
| Native picture | 1920 × 1080, 24 fps, 1444 frames |
| Picture duration | 60.1666667 seconds; only the final fractional-frame coverage exceeds narration |
| Narration | Exact same 171 words and 60.13-second source |
| Shot count | 50 from the unchanged approved equation |
| Sound delivery | Four equal-length 48 kHz stereo PCM24 stems; actual final movie loudness measured |
| Creator identity | Northvale kit at 100 BPM; Voltcrate kit at 140 BPM |
| Network/user assets | Neither required |

## Run or resume

From the repository root, choose a new output directory for each brand:

```bash
python examples/documentary-demo/run_demo.py --brand northvale --out outputs/northvale --workers 4 --authorize-fictional-demo
python examples/documentary-demo/run_demo.py --brand voltcrate --out outputs/voltcrate --workers 4 --authorize-fictional-demo
```

The flag records explicit permission to execute this requested fictional fixture. It **does not record human visual approval**. Without the flag the normal pipeline stops for the brand board, script and style frames. Use the documented pipeline approval CLI with the displayed digest to record a real approval after inspection. A changed input invalidates its dependent stages and approvals.

For planning and the initial native frames:

```bash
python examples/documentary-demo/run_demo.py --brand northvale --out outputs/northvale --workers 4 --authorize-fictional-demo --until styleframes
```

For one bounded render pass, add `--one-pass`; exit code 75 means a checkpointed incomplete run or an approval/input gate, not delivery success. Repeating the same command resumes verified output. The default loop continues across bounded 45-second picture passes and prints progress after each checkpoint. Do not change source, assets or profile during a render. A changed source starts new dependent work; it never silently combines old frames with new ones.

Each project lives under its chosen output directory. `project_state.json` records all fifteen stages: brief, brand look, research, script, voice, timing, assets, ledger, style frames, representative sequence, full picture, sound, finishing, review and delivery. The state lists actual relative artifact paths and hashes. Work directories are content-bound attempts under `pipeline-work/`; their names are intentionally not fixed aliases. Keep them with the state for a later resume.

## Optional Tier A with original local Blender plates

Use a separate output directory for the Tier A production. These commands use the existing Linux executable at `/usr/bin/blender`; substitute the actual installed executable on another workstation:

```bash
python examples/documentary-demo/run_demo.py --brand northvale --tier A --blender /usr/bin/blender --out outputs/northvale-tier-a --workers 4 --authorize-fictional-demo
python examples/documentary-demo/run_demo.py --brand voltcrate --tier A --blender /usr/bin/blender --out outputs/voltcrate-tier-a --workers 4 --authorize-fictional-demo
```

Tier A renders three original RGBA dioramas: a dispatch depot, a bridge crossing and a reconciliation desk. Sixteen relevant shots receive these as distant physical context behind the unchanged native art. The same script, narration, fifty editorial windows, information layers, exact fonts/logo, camera curves, reading holds and transition windows continue through the native compositor. Material colours, surface character, light tint and easing come from the active `look_profile.json`; the compositor applies the same profile grade, finish, parallax and temporal motion blur. The 3D plates are static source images, not a claim of independently animated 3D camera footage.

The ledger stage renders **one new plate per checkpoint pass** and verifies previously completed plate bytes before continuing. `--one-pass` lets a caller stop at that boundary. Repeating the same command reuses the unchanged native art and completed plates. A worker failure or 45-second timeout retains the completed prefix and a separate failure log, then exits with code 75 and `retry_required`; inspect that error before repeating the command. This retry path never automatically loops over a failing worker. Changed source, profile, executable or recorded artifacts invalidate the relevant checkpoint.

The ledger's `local_3d_plates` artifact identifies its `plates.json` manifest. The accompanying `art/plates-3d/` directory retains each real PNG, editable `.blend`, input JSON, render report, raw Blender log and hash-bound checkpoint. Generated failures, if any, remain under `tier-a-failures/`. These files are included in the generated editable export. A tool execution record does not approve appearance, camera feel or soundtrack quality; those remain part of final review.

Tier A running in the existing sandbox proves execution of the explicit local Blender route **in that host**. It does not establish an independently provisioned workstation, another operating system or optional HTML/three.js execution. Those environments need their own execution and evidence.

## Prove a network-free execution on Linux

The existing Linux sandbox can enforce inherited network denial with an already installed libseccomp. Each invocation preserves a separate evidence JSON outside the project directory:

```bash
python examples/documentary-demo/run_offline.py --evidence outputs/northvale-offline-01.json -- --brand northvale --out outputs/northvale --workers 4 --authorize-fictional-demo
python examples/documentary-demo/run_offline.py --evidence outputs/voltcrate-offline-01.json -- --brand voltcrate --out outputs/voltcrate --workers 4 --authorize-fictional-demo
```

The harness denies network syscalls in the parent and descendants and proves parent/child socket creation returns EPERM. Its Python process audit permits only the current Python, FFmpeg and optional FFprobe executables for Tier B. Tier A additionally permits only the explicit existing Blender selected in the forwarded arguments:

```bash
python examples/documentary-demo/run_offline.py --evidence outputs/northvale-tier-a-offline-01.json -- --brand northvale --tier A --blender /usr/bin/blender --out outputs/northvale-tier-a --workers 4 --authorize-fictional-demo
python examples/documentary-demo/run_offline.py --evidence outputs/voltcrate-tier-a-offline-01.json -- --brand voltcrate --tier A --blender /usr/bin/blender --out outputs/voltcrate-tier-a --workers 4 --authorize-fictional-demo
```

The kernel network restriction is inherited by Blender as well as the other children. The executable audit describes this Python launcher's calls; it is not a general-purpose native-process sandbox. The harness does not attempt an external connection, change host network settings or install anything. This demonstrates a fresh project in the existing capability-restricted host; it is not a claim that a separate clean operating system or workstation was provisioned. Use a new evidence filename for each resumed invocation so earlier receipts remain available.

## Stages and outputs

The source modules are concrete and editable:

- `demo_plan.py` validates the committed utterance and applies the unchanged timing helper to fifty exact editorial windows. It derives the ledger and reading-time contract from actual component copy, not headline labels.
- `demo_art.py` and `procedural_objects.py` build one hundred original material illustrations and fifty depth tableaux from the active profile, over a globally continuous material background. Foreground camera translation is 1.667 times midground, contextual props use 0.5 times and the deeper background uses 0.25 times; atmosphere is separate. Every adjacent pair has two authored physical object transfers: shared objects retain their original geometry/markings, and different objects use an explicitly described registered silhouette morph. The renderer uses the profile's transition duration/easing and bounded alpha-support geometry, preserving foreground occlusion and a continuous depth handoff. A complete protected reading surface switches at the original stressed-word cut above that motion; the identical two-shot chart and fiction disclosure retain their exact clocks. Counter digits stay sharp within each exposure while physical motion retains blur. These are original 2.5D image transformations, not reconstructed 3D or evidence that a final movie has passed visual review.
- `tier_a.py` verifies the explicit local Blender, checkpoints the three optional environment plates and attaches them behind the existing native art. `blender_scene.py` is the original Blender-only mesh/material/light worker. Its distant plates use a 0.4 camera-translation ratio relative to midground; no native layer is replaced.
- `demo_audio.py` verifies lossless source PCM, builds the chapter-aware score and mapped CC0/procedural effects, processes the profile room and renders the four-stem mix. The score uses the same BPM as the formula.
- `run_demo.py` registers authored demo handlers with the real checkpointed pipeline. It renders seven native style frames, a twelve-second representative picture sequence, full finished frames, sound, a measured H.264/AAC master and native review evidence.
- `run_offline.py` records the actual restricted execution.
- `author_voice_fixture.py` is an optional, separately disclosed fixture-authoring utility for an already installed Flite environment. It is never called by production.

`brand_look` produces `look_profile.json`, self-contained fonts/logo/LUT assets and the twelve-component board. `ledger` produces the scene, actual props, fifty-shot ledger, directed timing, choreography and validation reports. `render` preserves finished PNG frames, temporal/source evidence and resume hashes. `sound` preserves original score/cue reports, four processed stems, premaster/master, normalization graph and reconstruction evidence. `finish` preserves the actual movie, full decoded frame/audio verification and measurements taken from that final movie.

`review` extracts native PNG samples for every shot and complete boundary windows, plus navigation contact sheets and machine triage. Its default self-score leaves uninspected categories unverified. A later real review can be supplied through `--rubric` and `--annotations`; these must bind the exact finished movie and evidence hashes. Changing review input reruns review/delivery without treating an old approval as current.

`deliver` creates three distinct thumbnail propositions and 168 × 94 previews, selects the recommended 1280 × 720 version, recomposes its hero into a 1080 × 1350 flyer, and retains editable vector/type source, profile-bound packaging checks and a delivery inventory. The source companion is `skills/design-mental-world-flyers/scripts/make_thumbnail.py`. No company-specific colour, font, material or sound is embedded in the component/packaging implementations.

## Review honestly

Successful rendering establishes that code executed. Numeric loudness establishes a measured technical property. Neither proves a persuasive film, natural voice or excellent soundtrack. Record actual observations against the final encoded movie and the nine-category rubric. Keep listening, continuous playback, factual adaptation and an independent local-machine Tier A run unverified until they actually occur. Below-target observations must name their limitation and corrective action; do not convert missing inspection into a 4/5 score.

The included profile and native-plate exporter can also be used on a prepared Tier A workstation. The explicit `--tier A --blender` route runs the local 3D worker and then the same native compositor; default Tier B invokes only the native route. Optional HTML/three.js work requires a separate implementation/execution record. Documenting an optional framework does not demonstrate that it ran.

### Bind an actual native-frame review

`bind_review.py` reads a completed, verified project and a separate `documentary-native-review/1` notes document. Its module documentation gives the full notes contract. The reviewer supplies every decision, literal observation, actually inspected frame ID and shot key frame. Inspect every indexed shot state and every frame in each complete boundary window. Default contact sheets are navigation previews and can omit a frame from a long boundary window; the native PNG index is authoritative for coverage.

```bash
python examples/documentary-demo/bind_review.py \
  --project outputs/northvale \
  --notes outputs/northvale-review-notes.json \
  --out outputs/northvale-bound-review
```

The helper verifies exact movie, plan, source, index and PNG hashes, then writes a separate `reviewed-shot-ledger.json` and the unchanged final design validator's result. It never changes the pipeline's original ledger or generates review decisions. Missing observations are rejected; `fail` and `unverified` decisions are retained and cannot pass the final gate. The recorded scope is `sampled_frames`; normal-speed playback, listening and overall artistic acceptance are not inferred. Keep the notes, bound ledger and validation together with the delivered project.

## Compare and export the completed movies

`export_demo.py` is a read-only consumer of the completed pipeline. It verifies state and checkpoint digests, source hashes, actual artifact bytes, approval bindings, final encode/loudness associations and native review evidence. A changed source or media file prevents an export; a completion flag alone is insufficient.

```bash
python examples/documentary-demo/export_demo.py verify --project outputs/northvale
python examples/documentary-demo/export_demo.py verify --project outputs/voltcrate
python examples/documentary-demo/export_demo.py compare \
  --left outputs/northvale --right outputs/voltcrate --out outputs/brand-comparison
python examples/documentary-demo/export_demo.py export \
  --project outputs/northvale --out outputs/northvale-download \
  --include-native-review --source-commit "$(git rev-parse HEAD)"
python examples/documentary-demo/export_demo.py export \
  --project outputs/voltcrate --out outputs/voltcrate-download \
  --include-native-review --source-commit "$(git rev-parse HEAD)"
```

The comparison requires identical script and unpadded narration bytes, matching picture clocks and two distinct profiles. It performs a fresh full sequential decode of both final movies and selects global frames 20, 204, 240, 638, 810, 1000 and 1427. The last selection explicitly covers the late end card. The [current C2 report](acceptance-followup/c2-8f2b674/README.md) links the [current seven-pair comparison](https://chatgpt.com/library?file_id=libfile_fde3_f-a183143799748191a28c0b5daf549974_fab16917a1e881918218253bdf7fb8cf&account_id=personal) and original native gallery downloads. The new comparison is saved separately; its repository binary copy was not published before the workspace disconnected. The historical [brand comparison at the original canonical path](brand_comparison.jpg) remains the original **1920×4256 JPEG** for the earlier movies, displaying all seven matching pairs. Its cells are reduced for comparison; the historical [Northvale](completion/northvale/frames/) and [Voltcrate](completion/voltcrate/frames/) PNGs retain the actual 1920×1080 pixels. The [unaltered historical extraction sidecar](completion/comparison-extraction-full.json) binds those bytes to those movies and exact frame/PTS identities. Its original export-relative `left/` and `right/` paths map to repository frame paths in the [historical publication inventory](completion/full-resolution-publication.json).

The earlier compact packet at commit `6a6f359` used a 512×1135 JPEG at the canonical comparison path. Its exact [small comparison](completion/compact-publication/brand_comparison.jpg) and [wrapper sidecar](completion/compact-publication/brand_comparison.json) are now retained as history. The unchanged [external-evidence inventory](completion/external-evidence.json) and [preview manifest](completion/preview-manifest.json) describe that earlier commit; the latter's canonical comparison entry identifies the archived small image, not the restored full comparison from that historical production. Other reduced previews remain labelled navigation derivatives. Publication of the exact originals does not constitute another render or a new quality review.

Each export keeps `film.mp4` separate and produces ordinary ZIP parts for the audio, generated editable project and optional full native-review packet. Parts stay below the requested size cap, default 200 MiB, and every member is hashed during writing and after reopening the ZIP. Extract all parts into one directory: they share a `project/` root. Include the audio parts to retain the four stems and mastering inputs, and the review parts to retain every supplied native shot/boundary sample. Only verified render/representative-sequence PNG caches are omitted; their hashes remain inventoried and the originals are not deleted.

The editable package contains all generated props, exact fonts/notices, profile/LUT/logo assets, script, research, timing, packaging SVGs and original reports. `scene.portable.json` is a separately labelled path-only derivative; `relocation.json` records its changes. The unchanged original `project_state.json` is retained for audit and cannot resume after relocation. Use the matching repository checkout and local runtime to render the portable scene into a fresh directory. No copy of the Git source repository is included in the media package.

The export's `proofs/look-profile.json` is an exact profile snapshot for inspection. Its referenced assets are preserved at their original relative locations inside the editable-project archive; that isolated proof JSON is not a standalone runtime bundle. `export-index.json` maps every delivered archive and proof to its hash. The supplied source commit is a reference; the helper independently verifies the actual runtime file hashes. To attach later genuine review notes, a bound final ledger, a rubric or supplementary measurements, pass `--evidence /absolute/path/to/file` once for each file. These records supplement the preserved original pipeline evidence without changing its original approval or review status.

## Verify the delivered soundtrack

After the original review stage completes, independently measure the encoded movie and reconstruct its PCM soundtrack:

```bash
python examples/documentary-demo/verify_audio.py \
  --project outputs/northvale --out outputs/northvale-audio-review
python examples/documentary-demo/verify_audio.py \
  --project outputs/voltcrate --out outputs/voltcrate-audio-review
```

The helper decodes the final movie for fresh integrated loudness and true-peak measurements. It counts and hashes the actual four zero-origin stereo PCM24 stems, rebuilds the permitted mastering graph from finite numeric measurements, and checks that both premaster and mastered PCM reconstruct exactly. It also verifies selected CC0 asset and notice bytes, procedural generator hashes and each cue's recorded profile transform. Original project files remain unchanged.

The supplementary annotations retain byte-identical copies of the three rendered cue buses and the original cue report. A separate relocation record changes their paths for review. Meaningful visual events and motivated cuts are explicitly authored declarations derived from the real scene, ledger and art records; they are not observations of acoustic or visual content. Supplementary triage uses the existing native extraction rather than extracting it again. Missing text/logo observations remain unverified, and voice and sound scores stay null until someone actually listens.

Keep `audio-review.json` together with every file in its `artifacts` list. The report cannot include its own hash, so export it as an additional `--evidence` file as well as its supporting files. Measurements and exact reconstruction establish technical integrity; listening is still required to judge narration, music and effect suitability.

## Complete actual playback and acceptance review

`review_acceptance.py` prepares a portable local playback packet from a project whose `review` stage is complete. It first uses the existing export verifier to check source/state/artifact identity, the encoded frame clock and final loudness. It then copies the exact MP4, script, research record, profile snapshot, brand board, native-frame inventory, encode record and loudness record into a new directory. The source project and all earlier reviews remain unchanged.

```bash
python examples/documentary-demo/review_acceptance.py prepare \
  --project outputs/northvale --out outputs/northvale-playback
python examples/documentary-demo/review_acceptance.py prepare \
  --project outputs/voltcrate --out outputs/voltcrate-playback
```

Open each packet's `review.html` directly in a local browser and select that packet's `film.mp4`. No server, installation or network connection is required. The page uses local SHA-256 to verify the selected file before playback; a browser without local Web Crypto support must report that limitation. The player records normal-speed visible playback and unmuted/nonzero-volume intervals. Pausing and replaying are permitted; seeking, hidden-page intervals and accelerated playback do not create qualifying coverage. The selected native-frame PNGs remain in the separate full native-review packet; the copied inventory preserves their exact identities and original paths.

Watch and listen to the complete movie, inspect relevant native-frame findings, and read the exact script/source record. Enter an identified reviewer's literal observations and honest scores. **Every category initially remains unverified.** Playing a movie does not populate a score, approve an image or establish that the soundtrack was actually heard. A real reviewer must explicitly confirm each relevant review scope. Save the downloaded `review-decisions.json` beside `packet.json`, retaining every below-target or unreviewed finding.

Validate those decisions against the exact final native-design and independent audio reports:

```bash
python examples/documentary-demo/review_acceptance.py validate \
  --packet outputs/northvale-playback \
  --decisions outputs/northvale-playback/review-decisions.json \
  --design-gate outputs/northvale-bound-review/final-design-validation.json \
  --audio-review outputs/northvale-audio-review/audio-review.json \
  --out outputs/northvale-acceptance.json
```

Repeat for Voltcrate. The validator uses the pipeline's existing `documentary-self-score/1` schema and nine category names. It rejects changed movie/evidence bytes, incomplete or unconfirmed playback/listening, still-only camera or rhythm ratings, missing source review, absent final gates and scores below 4. Its process returns `0` for complete recorded acceptance, `1` for a valid but unfinished/below-target review, and `2` for malformed or stale evidence. Existing output reports are never overwritten.

The resulting decision validates **the supplied reviewer declarations and their evidence bindings**. It cannot authenticate a person, prove attention, determine that speakers were connected, or independently judge the film. Keep those limits explicit; a filled form or telemetry record is not a substitute for actual perception. Do not raise artistic scores merely to make the validator pass. If the host cannot present continuous picture and sound for real inspection, deliver the packet and keep the affected categories unverified until that review occurs.

## Historical completed productions and review

### Previous renderer publication (7a5a4ff)

See the [previous two-brand render report](acceptance-followup/main-7a5a4ff/README.md) for films made from source `7a5a4ffb29e61f1f4b4cb60330bd17248b05f0ef`, which combines that revision's documentary renderer with automatic font selection for complete brand palettes. It provides the actual MP4 and project downloads, both brand boards, matched final-movie frames, thumbnails, 4:5 flyers, encoded loudness measurements and unchanged self-score rubrics.

The report includes that revision's 63-test regression result, recorded execution/source evidence and explicitly scoped still-image observations. Its `*-preview.jpg` files are labelled display previews; the brand boards and small thumbnail PNGs retain their original bytes. The linked full proof ZIP preserves the showcased native frames, original packaging images and records. Separate native-review archives provide all 689 Northvale and 444 Voltcrate review images. Continuous playback, listening and a full-film artistic pass remain unverified. The earlier completion and acceptance packets below retain their historical movies and findings.

Those scores, counts and findings belong to the earlier movie bytes and do not transfer to C2.

### Earlier completion and acceptance packets

The earlier Northvale and Voltcrate films both completed the offline 60.1666667-second, 1,444-frame 1920×1080 production. A separate Northvale Tier A film completed with actual local Blender plates. That revision's frozen regression matrix records **803 passing tests/checks plus two metadata validations**. These historical test and inspection counts do not apply to the latest render packet linked above.

Both required brand films have valid final design records for their **sampled-frame scope**: all 382 selected native PNGs per film, 50 shots and 49 complete boundary windows were actually inspected. The corrected route/chart copy is present. The initial Northvale disclosure-clipping observation was explicitly retracted after individual reopening and pixel checks; the original review history remains preserved.

**The all-categories 4/5 Documentary Grade target remains below target or unverified.** Procedural materials, fine-edge stepping, repeated arrangements and entry-world overlap remain documented. Camera, Editing rhythm, Sound design and Voice remain null because continuous playback/listening was not performed. The local Blender run occurred in this sandbox and does not certify a separate workstation or a complete Tier A artistic review.

See the [historical completion and evidence report](completion/COMPLETION.md) for that production's exact brand boards, the full seven-pair comparison, native frame PNGs, full thumbnails and flyers, measured loudness, rubrics, Tier A result and exact source/test hashes. The [publication retry](completion/FULL_RESOLUTION_UPLOAD.md) records 55 byte-exact recovered files, totaling 67,464,100 bytes: thirty native frame PNGs, four packaging PNGs, the full comparison JPEG and twenty JSON records. Three aggregate `offline-execution.json` files remain unrecovered; their original identities are retained, and the source execution receipts remain in the delivered review supplements. The [historical publication inventory](completion/full-resolution-publication.json) distinguishes recovered records from these missing aggregates and resolves the historical comparison paths.

The retained JPEG previews remain reduced, lossy navigation images. The recorded inspections used the original native PNGs and full-size packaging; this upload retry changes no film or review score. [Historical acceptance](acceptance/ACCEPTANCE.md) retains the earlier movies and their original findings. Full movies, editable assets, stems and complete native-review archives remain external deliverables. The corrected Northvale review bundle supersedes its pre-amendment export extras without changing the film. Archived original state is an audit snapshot; the portable scene supports rendering into a fresh directory.
