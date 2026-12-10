# Documentary recipe: topic, brand, picture, sound and delivery

Use this path when the project explicitly selects `style_mode: documentary`. The default outside this path remains `mental_world`; a documentary writing structure alone does not authorize people imagery or change subject rules. The existing shot-count equation, three semantic depth groups plus atmosphere, six transition meanings, uniqueness checks and continuity checks still apply.

The production has two independent layers. [Documentary Grade](documentary-grade.md) supplies the fixed craft requirements. [The brand look system](brand-look-system.md) resolves colours, fonts, materials, grade, motion, component styling, sound and packaging from the creator's brand into one `look_profile.json`. Changing brands changes that profile; it does not reduce the depth, reading time, finishing, sound, evidence or review requirements. A company that is the film's subject does not automatically replace the channel/creator's identity.

Production rendering runs locally after the separate still-image authoring and sourcing stage in [image-sourcing-adapters.md](image-sourcing-adapters.md). Python, Pillow, NumPy and an existing native FFmpeg provide the Tier B path; the renderer does not download software, models, footage or fonts. Optional installed local HTML or three.js plate tools may supplement it under [production tiers](production-tiers.md), [HTML plates](html-plates.md) and [three.js plates](threejs-plates.md). Keep their equivalent native compositor components. Follow the repository's source notices and rights policy; a source URL is a reference, never a licence or permission to extract footage. The example channel establishes a craft bar, not reusable scripts, voices, music, footage, identity designs or thumbnails.

## 1. Brief and factual scope

Recover the exact topic, angle, audience, platform, creator brand, aspect, spoken words already approved and required delivery. A first substantial film can target 8–12 minutes; use 30–60 seconds for an initial production test. The supplied two-brand demonstration is 60–90 seconds. These are authoring targets, not measured narration durations.

State whether the story is factual. In a factual film the user must supply or approve the sources. Preserve every unresolved claim as unresolved; never invent numbers, quotations, events or attribution to fill a graphic. If there is no research access, request the actual sources or label the writing as a draft needing fact-checking. Fictional demonstrations must identify themselves as fiction in their script, research record and visible context.

An executable brief is a local JSON document. This complete example requests a fictional teaching film and deliberately uses the neutral look until a kit is supplied:

```json
{
  "topic": "A fictional parcel handoff",
  "angle": "Show how a missing owner delays an otherwise completed delivery",
  "audience": "Teams learning to document operational handoffs",
  "factual": false,
  "style_mode": "documentary",
  "target_seconds": 60,
  "aspect": "16:9",
  "fps": 24,
  "bpm": 140
}
```

`target_seconds` defaults to 600, `aspect` to `16:9`, `fps` to 24 and `bpm` to 140. `factual`, the three descriptive fields and the explicit documentary selection are required. The resulting brief labels duration as an authoring target. Measurement happens only after an actual recording exists.

## 2. Resolve and approve the brand look

Use the input precedence in [brand-look-system.md](brand-look-system.md): supplied kit first, then a confirmed description evaluated by the unchanged brand engine, then an explicitly disclosed neutral profile. Ask only the few questions that materially change the look. Do not reconstruct a real logo or undocumented company identity from memory. A logo is an original supplied vector with rights, never text pretending to be the mark.

`build_look_profile.py` bundles fonts and their notices, retains original approved colours, records every substitution and override, constrains finishing to the craft ranges, repairs text tints where contrast requires it and generates a real grade LUT with measured colour-survival evidence. `render_brand_board.py` shows before/after swatches, type, materials, all supported information components and a thumbnail mock. The board is made from the same component and finishing code used in production.

Approve the actual board and its exact profile/assets before style frames. A request for a change such as darker paper or a different accent is a recorded brand-layer override. It cannot switch off the craft layer. Rebuilding the profile invalidates later styled work and its approvals. A byte hash binds the approval to what was reviewed; an old approval cannot silently apply to a new board.

The pipeline's `brand_look` handler produces a self-contained `direction/look_profile.json` inside its stage revision, accompanied by the board, grade evidence, fonts, notices and source snapshots. `project_state.json` records the actual location. Consumers obtain that path through `ctx.artifact("brand_look", "look_profile")`; they do not guess a cached profile from another brand.

## 3. Make the research pack

Keep a claim ledger and a readable `research/sources.md`. For every factual claim record its source, confidence, scope and the user's supplied-source or approval record. A public reference's locator is not proof that the content was accessed. Retain local evidence bytes and hashes where provided. Make interpretations and creative choices distinguishable from sourced statements.

The built-in research handler accepts `documentary-research/1` JSON. This is a complete fictional example, not evidence about an actual company:

```json
{
  "schema": "documentary-research/1",
  "claims": [
    {
      "id": "F01",
      "claim": "In this fictional scenario, a completed parcel waits because no next owner is recorded.",
      "source": "The authored fictional scenario in brief.json and the spoken script",
      "confidence": "fictional"
    }
  ]
}
```

Factual confidence values are `high`, `medium`, `low` or `unverified`. Factual rows also need `provided_by_user: true` or a nonempty `user_approval` containing the actual approval statement. Optional `evidence_path` and `evidence_sha256` bind a real local source file relative to the claims file. The handler records these declarations; it does not independently authenticate them or research the web. Low-confidence and unverified rows produce an explicit draft-needs-fact-checking finding. An explicitly fictional brief can omit a claims file; the generated source list then records the fiction boundary without inventing claims.

## 4. Write and approve the exact script

Follow [documentary-writing.md](documentary-writing.md): a supported cold-open question, title sting, causal chapters, complications, turning point, consequences and a reflective close. Establish the promise early. Keep open loops few and pay them off. Plan meaningful revelations roughly every 20–40 seconds, then reassess their actual spacing against the recorded performance. Write concrete sentences for the ear; do not distort a fact or force an unfinished reading hold to fit a generic retention rule.

Keep three separate documents: the exact spoken script, performance notes, and the claim/source ledger. An approval of exact spoken words does not automatically approve replacing their meaning. The pipeline copies `inputs.script` byte for byte, records its word count and carries unresolved claims forward. Optional `inputs.performance` remains a separate artifact. It stops at the script gate before voice production; later script edits invalidate voice, timing, picture, sound and delivery.

## 5. Prepare, measure and align the voice

Follow [voice-recording-guide.md](voice-recording-guide.md). Prefer the user's recording, then an authorized supplied performance, then an already installed local synthesizer with a licensed local voice. Respect a fallback the user already selected. Preserve exact words, raw takes, pickups and performance notes. Identify synthetic narration honestly; generation timestamps do not prove perceptual word alignment or convincing delivery.

The built-in `voice` handler accepts an existing local file and measures its unpadded duration through `plan_timing.py`. It does not synthesize speech or imply that a recording has been heard. `kind` is `user_recording`, `supplied_recording` or `local_synthetic`; the synthetic route also requires `inputs.voice_notice` describing its local source and rights. A project-specific trusted Python handler may prepare an already authorized local voice and publish equivalent artifacts.

The `timing` handler uses the actual voice and exact approved script. It imports a supplied `align_words.py` artifact only after validation, otherwise uses that module's explicitly labelled `approximate_alignment` route. No model is downloaded. If an existing licensed local aligner is used separately, preserve its evidence and pass its validated output as `inputs.alignment`.

Run the unchanged measured-duration/BPM formula in [timing-cli.md](timing-cli.md). Default BPM remains 140. Preserve its chosen shot count, exact frame budget, narration hash and rational clock. Phrase and word annotations do not become extra shots. Approximate energy timing does not hear words or infer stress; review important cuts, highlights and SFX against the actual performance before claiming stressed-word timing. A project's actual local synthesis records require their own honest adapter and validation; do not relabel them as recognition evidence.

## 6. Author the shot-by-shot asset plan

For every counted shot, identify its procedural construction and the rights-cleared user assets needed. Produce `assets/REQUEST.md` with concrete descriptions and suggested searches for licensed/public-domain sources. Those search terms are leads only; no file is fetched automatically. Use [asset-sourcing.md](asset-sourcing.md), `asset_manifest.py` and `prepare_cutouts.py` for original source, mask, edges, shadow and permission evidence.

The built-in plan format is `documentary-asset-plan/1` with a `shots` array exactly matching the chosen shot count. Each row has a unique `shot_id`, a `procedural` array of concrete descriptions and a `user_assets` array. A requested user asset has `description`, `search_terms` and, once supplied, `asset_id` pointing to a validated asset manifest. Procedural-only rows may have an empty user-assets array. A user-assets-only row still needs an actual description and a supported rights entry.

The handler writes a reviewable request document before pausing for absent user assets. It never treats a missing file, a web locator or a licence name without evidence as a usable asset. Supply the actual files and rights evidence, then add `inputs.asset_manifest` to the stage configuration. The changed configuration invalidates the waiting asset checkpoint and resumes from a new revision. Existing output is preserved.

For documentary collage, complete the separate image plan and retain every source and derivative before scene animation. Prepare the cutout and tactile packages described in [collage-cutout-studio.md](collage-cutout-studio.md) and [tactile-props-and-sequences.md](tactile-props-and-sequences.md). Generate and inspect the complete Gate 1 checkerboards through `gate1_sheet.py`. Keep the plan, source packages, evidence envelope and actual review together. A local adapter must bind these as tracked inputs/artifacts; a successful asset command does not supply the review.

## 7. Build the ledger and scene

Follow [shot-specification.md](shot-specification.md), [shot uniqueness and continuity](shot-uniqueness-and-continuity.md) and [documentary-components.md](documentary-components.md). Every counted shot needs a distinct proposition, arrangement and causal action or relationship. Changing a number, caption, colour, crop or camera on the same tableau does not create another shot.

Use parallax photo stacks, procedural layered objects, newspaper headlines, document callouts, quotes, routes, counters, timelines, data charts, chapter cards and the title system where each helps explain the argument. Every shot retains meaningful background, midground and foreground roles plus atmosphere. Keep the six transition meanings and author all adjacent handoffs before expanding the render. Camera, type and graphic cues share the measured global clock.

The native scene points to the current `look_profile.json`. Its components read profile roles for colours, fonts, materials, easing and graphic skin. A title sting or end card uses that same profile and the supplied vector when one exists; without a logo, it remains an original title treatment, not an invented mark. Optional local plates must read the same profile, remain seekable and provide exact frame/alpha/source evidence. Their native alternatives must retain the same authored data and meaning.

The built-in ledger handler validates an existing scene and the existing `mental-world-shot-design` ledger through their normal validators. It requires the measured frame count and shot count, current profile, coherent clocks and valid local assets. It records declaration/evidence checks, not an automatic judgment of beauty or uniqueness. Complete the authored plan before calling it; the pipeline does not manufacture a 50-shot ledger from a few repeated cards.

## 8. Approve style frames and test a representative sequence

Render native-size opening, hardest-comparison and different-energy frames. Inspect the dominant object, source edges, hierarchy, safe areas, actual font treatment, material consistency, readable copy, grade and meaningful depth. Fix the design before mass rendering. `styleframes.options.frames` supplies explicit global frame numbers; absent that list the handler chooses the opening, midpoint and last frame and clearly labels that automatic selection. Those defaults do not establish that the hardest comparison has been reviewed.

The pipeline stops at the style-frame gate. After approval, render a representative 10–15-second sequence covering an entrance, transformation, readable settlement and boundary. Choose its `start_frame` and `duration_seconds`; the entire interval must fit the master timeline. The built-in sequence renderer retains global frame indices, resumes saved PNGs and verifies a local H.264 preview. It is a picture-only production check; it makes no final-sound or listening claim. Review the complete sequence before committing substantial render time, using existing user authorization for reversible corrections.

A collage project additionally runs `collage_gate2.py` to inspect 24 distinct native pre-render timestamps, including authored risk landmarks where needed. Preserve the opening/hardest-comparison/different-energy style frames and representative sequence above. Fix actual clipping, obscured type, misregistered numbers and missed physical contact before the full render. Store the evidence and reviewer observations beside the ordinary style-frame record; execution authorization is still distinct from visual acceptance.

## 9. Render the complete picture with resume

The built-in `render` handler calls the same compositor used by `render_scene.py`, with native dimensions, temporal supersampling and the profile finishing stack. It produces individually hashed PNG frames, the renderer checkpoint, the render manifest and finishing evidence. Picture completion is separate from adding the soundtrack and encoding the final movie.

Each pass uses at most the configured wall-clock budget, default 45 seconds and capped at 60 seconds in this adapter. `chunk_frames` defaults to 12. Optional `frames_per_pass` adds an exact global-frame bound for predictable small passes. An incomplete render returns `complete: false`, saves progress and does not advance to sound. Run the same command again to continue. Do not infer continued background execution from a saved checkpoint; work resumes when an actual process runs it.

Changed source, profile, helper-code or artifact bytes invalidate the affected stage and every later checkpoint and approval. Old directories remain available; a new revision receives new outputs. A harmless filename change still requires verification because provenance has changed. Do not manually set a status to complete or reuse a stale approval digest to repair a failed run.

## 10. Build and mix the four-stem soundtrack

Use [sound-design.md](sound-design.md) and the profile's sound identity: project BPM, instrumentation, SFX timbre, space, voice/music/SFX/ambience gains and sonic-sting character. Prefer supplied licensed SFX, then the vendored CC0 library with retained notices, then seeded procedural effects. Attach actual cues to camera moves, transitions, words and graphic events. Record the placement map, source choices, intended peaks and tails. A score is chapter-aware; density, harmony and register change with the story while the underlying project BPM remains the one used for shot timing.

The built-in `sound` handler accepts the existing voice plus actual music, SFX and ambience files and optional sub lane. It calls `mix_audio.py` with the validated look profile, uses the picture clock, retains four processed stems, verifies reconstruction and measures the real PCM and AAC test encode. It does not infer a source track's BPM or timbre from its filename. A procedural-score/SFX adapter must write its beat clock, cue map and profile binding alongside the audio. Mixing alone is not score composition or perceptual listening.

The targets remain −14 LUFS integrated ±1 LU and true peak at or below −1 dBTP. Preserve prepared/raw voice declarations, the unpadded narration source and sample-zero alignment. Deliberate performance pauses stay part of the recording; unrelated padding cannot change the formula's measured clock.

## 11. Finish, encode and inspect actual final media

The native renderer already applies the ordered profile stack after temporal supersampling. Do not apply the grade and grain a second time when muxing sound. The built-in `finish` handler verifies the existing finished-picture checkpoint, encodes with the actual sound master and records their separate hashes. It does not pretend that an earlier picture-only fingerprint included the later soundtrack.

Verify native frame count, rational FPS, timestamp grid, dimensions, square pixels, codec, range/colour metadata, faststart layout and decoded audio. Measure the actual final encoded file's loudness separately from the earlier mix and retain the meter log. A failed final loudness/peak check stops delivery and preserves diagnostics for correction.

Run `quality_triage.py`, native-resolution frame extraction and every complete boundary window. The built-in `review` handler extracts this evidence from the actual final movie. Follow [final-export-evidence.md](final-export-evidence.md), [quality-triage.md](quality-triage.md) and [production-qa.md](production-qa.md). Inspect every shot and boundary, including nonadjacent motif relatives, and listen when the host has an audio-capable interface. Automated nonblank-frame, loudness and integrity checks do not prove clarity, smoothness, factuality or convincing performance.

For collage, also run `collage_gate3.py` and `audit_motion.py` against that final encoded movie. Retain its 24-frame overview, four-frame strips for every showpiece and start/middle/end strips for every shot, plus the existing complete native boundary evidence. Use `agents/collage-qa-reviewer.md` with the authoritative image inventory and validate the actual inspection report through `collage_review.py`. Keep the independent verdict, motion measurements, original final gate and self-score separate. See [production-qa.md](production-qa.md) for the exact coverage and severity rules.

Use the nine existing rubric categories exactly: Layering/depth, Camera, Finishing, Typography, Editing rhythm, Sound design, Voice, Writing and Brand fit. Record score, actual movie hash, local evidence, literal observation, limitation and corrective action. Scores below 4 require correction or a plainly disclosed limitation; they do not pass through averaging. An uninspected category has `score: null` and `review_status: unverified`. The built-in handler writes those honest unverified entries when no reviewed rubric is supplied. It never invents 4/5 scores.

A supplied `documentary-self-score/1` document identifies `movie_sha256` and has one `categories` row per category. Each row repeats that movie hash. Numeric scores are integers 0–5, with `review_status: reviewed`, a nonempty `observation` and local `evidence` entries containing `path` and `sha256`. Voice and Sound design require `inspection_scope: listening` or `playback_with_audio`. Below-target rows need a concrete `limitation` and `corrective_action`. Unscored rows remain unverified. This validates a recorded review's links; it does not perform that human review.

## 12. Deliver the master, matching packaging and editable evidence

Deliver the 16:9 master, four stems, score/cue sources, scene and ledger, brand profile and board, rights/provenance manifest, research list, exact script, frame/boundary evidence and the self-score with all limitations. Add 9:16 derivatives only when requested, following [shorts-cutdowns.md](shorts-cutdowns.md); each short must resolve its own bounded promise.

Follow the flyer skill's documentary packaging reference for the 1280×720 thumbnail and 1080×1350 4:5 flyer. Build both from the same profile and hero treatment, with exact copy and supplied vector marks. Show three thumbnail propositions, recommend one, inspect its 168×94 preview and run the packaging checks. The flyer is recomposed for its ratio, not cut out of the widescreen thumbnail.

The built-in delivery handler accepts the actual `thumbnail`, `flyer` and `packaging_report` files. The report must bind `profile_sha256`, `thumbnail_sha256` and `flyer_sha256` to their actual bytes. It verifies the required dimensions and writes a complete delivery inventory with the exact prior artifacts, approvals, review findings and packaging. A project-specific delivery handler may generate those files through the local packaging API before returning its artifact map. A completed inventory is useful even with disclosed review limitations; `status: complete` means the recipe executed, not that unverified craft categories passed.

## 13. Single entry point and project configuration

From the repository root, run the existing project configuration:

```bash
python3 skills/direct-mental-world-motion/scripts/documentary_pipeline.py --project project run
python3 skills/direct-mental-world-motion/scripts/documentary_pipeline.py --project project status
```

`project/pipeline.json` selects inputs and options. Paths are relative to the project unless an explicit existing local absolute input is supplied. Generated artifacts stay inside the project. Portable projects should keep their source bundle there too. The registry contains only local Python callables; a JSON command, shell fragment, unregistered handler name, import path or URL cannot become an execution request.

The following configuration lists the built-in contracts for an authored project. It expects the named source documents and stems to be prepared as described above; missing inputs stop at their stage with an actionable message.

```json
{
  "schema": "documentary-pipeline/1",
  "name": "The missed handoff",
  "purpose": "production",
  "stages": {
    "brief": {"inputs": {"brief": "brief.json"}},
    "brand_look": {"inputs": {"kit": "branding/brand-kit.json"}},
    "research": {"inputs": {"claims": "research/claims.json"}},
    "script": {"inputs": {"script": "spoken-script.txt", "performance": "performance.md"}},
    "voice": {"inputs": {"voice": "audio/narration.wav"}, "options": {"kind": "user_recording"}},
    "timing": {},
    "assets": {"inputs": {"asset_plan": "asset-plan.json", "asset_manifest": "assets/manifest.json"}},
    "ledger": {"inputs": {"scene": "scene.json", "ledger": "shot-ledger.json"}},
    "styleframes": {"options": {"frames": [0, 120, 240]}},
    "sequence": {"options": {"start_frame": 0, "duration_seconds": 12}},
    "render": {"options": {"time_limit_seconds": 45, "chunk_frames": 12}},
    "sound": {"inputs": {"music": "audio/music.wav", "sfx": "audio/sfx.wav", "ambience": "audio/ambience.wav"}},
    "finish": {},
    "review": {},
    "deliver": {"inputs": {"thumbnail": "packaging/thumbnail.png", "flyer": "packaging/flyer-4x5.png", "packaging_report": "packaging/binding.json"}}
  }
}
```

For a neutral project omit `brand_look.inputs.kit`; this records the neutral choice and font substitutions. For a procedural-only asset plan omit `inputs.asset_manifest`. Choose representative style-frame numbers from the actual scene rather than adopting the example numbers without inspection. Add supplied alignment, review annotations or a completed reviewed rubric only when those artifacts exist. Changing a stage's input/configuration deliberately invalidates that stage and later work.

Useful bounded execution:

```bash
python3 skills/direct-mental-world-motion/scripts/documentary_pipeline.py --project project run --until timing
python3 skills/direct-mental-world-motion/scripts/documentary_pipeline.py --project project run --max-stages 1
```

The normal exit codes are 0 for completed/explicitly bounded work, 3 for a pending approval, missing input or incomplete pass, and 2 for an error. Every normal stop writes `project_state.json`. A new chat can read that state, inspect its gate/artifact paths and continue the same configuration. The `status` command rehashes files and records invalidation; it does not grant approval.

### Stage output roles

| Stage | Primary artifacts |
| --- | --- |
| `brief` | `brief` |
| `brand_look` | `look_profile`, `brand_board`, `board_evidence`, bundled profile assets |
| `research` | `sources`, `claims` |
| `script` | `script`, optional `performance` |
| `voice` | `voice`, `measurement`, optional `voice_notice` |
| `timing` | `timing`, `alignment` |
| `assets` | `request`, `asset_plan`, optional `asset_manifest` |
| `ledger` | `scene`, `ledger`, `validation` |
| `styleframes` | `manifest`, individually hashed frames |
| `sequence` | `sequence`, `checkpoint`, `verification`, individually hashed sequence frames |
| `render` | `checkpoint`, `render_manifest`, `finishing`, individually hashed master frames |
| `sound` | `master`, `mix_report`, `voice`, `music`, `sfx`, `ambience`, measurement/reconstruction evidence |
| `finish` | `film`, `encode_report`, `loudness`, `loudness_log` |
| `review` | `triage`, `rubric`, native frame/boundary/contact-sheet evidence |
| `deliver` | `manifest`, `thumbnail`, `flyer` |

## 14. Approval, authorization and checkpoint contracts

Normal gates are exactly `brand_look`, `script` and `styleframes`. A pending gate contains the actual artifact paths/hashes and a `digest`. Record an actual user's decision through `Pipeline.approve(stage, digest, actor, note)` or the CLI's `approve` command with those four values. Do not manufacture an approval statement. If the user asks for changes, update the source/configuration and rerun; the old files and decision stay in history, and the new artifact gets a new gate.

The user may already have explicitly authorized running a fictional demonstration to completion. That is different evidence from prior visual approval. Such a project may use `purpose: fictional_demo` and an `execution_authorization` object with exactly `scope: fictional_demo_execution`, `actor` and the actual user instruction in `statement`. The CLI reads it from a local file supplied with `--execution-authorization`. The resulting gate record is `execution_authorized_unreviewed`, bound to the produced artifact digest, with `review_status: not_reviewed`. Ordinary production projects cannot use that route. It never supplies a self-score or asserts that the user inspected the film.

Every stage checkpoint binds the registered callable's real source file and stable bytecode, declared input bytes, global/stage options, explicit helper source files, tracked local dependencies and all earlier checkpoint digests. Outputs are actual files with hashes and lengths. The state is written atomically and rejects a stale writer or an edited state checksum. These hashes detect changed local evidence; they are not an authentication system or proof that a person's approval statement is genuine.

Work lives in `pipeline-work/<stage>/<input digest>/attempt-...`. Invalidation preserves old revisions. Incomplete renderer passes reuse their verified work directory and progress. Failed attempts retain diagnostics and retry in a new directory. The pipeline never deletes user inputs or silently overwrites an earlier render to conceal a failure.

## 15. Trusted Python adapters for authored projects

The two-brand demo can supply its own procedural scene, baked local voice, original score and packaging while retaining the same checkpoint engine. The public adapter contract is:

```python
StageResult(
    artifacts={"role": existing_local_path},
    complete=True,
    metadata={},
    progress={}
)
```

An adapter is a real function `handler(ctx)` in a local Python file, registered through the `handlers` argument to `Pipeline`. Project JSON can select its registry key but cannot import or execute a file by name. An interactive function with no inspectable source file is rejected. Put behaviour-changing helper files in global or stage `source_files`, or record their digest in global `options.source_snapshot`. Hashing only the top-level function cannot discover every helper automatically. Built-in handlers bind the repository's local implementation and font/schema sources themselves.

`ctx.project_root`, `ctx.stage`, `ctx.workdir`, `ctx.options` and `ctx.previous` are available. `ctx.previous` is the last incomplete result's progress object. `ctx.input(name, required=True)` verifies a declared local input; `ctx.artifact(stage, role)` verifies an earlier completed artifact; `ctx.track(path)` binds another local dependency before use. `ctx.output(relative_name)` confines a new output path to the attempt directory. `ctx.write_json(relative_name, data)` writes a new JSON artifact, and `ctx.collect(directory, prefix)` returns individual file roles for an output tree.

A complete script-preserving adapter, saved in a real project Python file, can be as small as:

```python
from documentary_pipeline import StageResult

def exact_script(ctx):
    source = ctx.input("script")
    data = source.read_bytes()
    text = data.decode("utf-8")
    if not text.strip():
        raise ValueError("An approved spoken script cannot be empty")
    target = ctx.output("spoken-script.txt")
    with target.open("xb") as stream:
        stream.write(data)
    return StageResult(
        artifacts={"script": target},
        metadata={"exact_copy": True, "word_count": len(text.split())}
    )
```

Register that function under a chosen key and select the same key in `stages.script.handler`; the pipeline still imposes the script approval gate. A render adapter returns `complete: false` until actual required frames exist, includes its real checkpoint/frame artifacts and places serializable progress in `progress`. Never return a fabricated file, completion count, listening observation or score to satisfy the state machine. Adapter registration is a trusted local-code extension point; project JSON is data, not a sandbox escape or a command language.

`Pipeline(project_root, config, handlers=None, execution_authorization=None).run(until=None, max_stages=None)` returns a copy of the saved state. A complete film still needs the original timing, rights, uniqueness, continuity, factuality, brand, visual and listening decisions beside the technical evidence. Keep their unresolved scope visible in both the delivery package and the response to the user.
