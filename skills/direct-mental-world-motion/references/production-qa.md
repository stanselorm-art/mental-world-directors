# Production acceptance

Keep artistic acceptance and technical validity as separate findings. A correct shot count, successful render or nonblank-frame scan cannot establish visual quality. Record actual observations and the evidence-backed 0–5 rubric in `documentary-grade.md`; a self-score is a summary of inspected evidence, never a substitute for it. Fix or explicitly disclose each category below 4, keep uninspected categories unverified, and retain separate pass/fail/unverified findings. Scores cannot waive any existing gate or turn a known limitation into a Documentary Grade pass.

## Before full production

- Reference evidence records distinguish footage, stills, author documents, transcript, metadata, blocked and user-skipped sources.
- Three completed style frames cover the opening, hardest comparison and contrasting energy state; their full-size and small-size renders are inspected.
- A canonical visual system and object bible control palette, font files, texture, light, edges, depth and motion behavior across scenes.
- Key lights follow the moving hero, or every shot has inspected lighting style frames at its relevant moved positions. Check the start, greatest excursion and settlement when a move can leave the original light target; a light aimed at the scene origin is not proof that the hero stays lit.
- Keep light sources outside the camera frustum, including during camera moves; prefer off-camera area lights where a point light in haze/volume would become a distracting glowing blob. Inspect the complete frame for visible emitters, hotspots and volumetric artifacts, not only the hero crop.
- Preserve the actual local-tool fallbacks: PCM narration can be measured without `ffprobe`, and final evidence extraction can use an explicit native `ffmpeg` path. Generate Pillow/NumPy textures in system Python before Blender; Blender scripts load prepared files and never install those packages into Blender during rendering.
- A representative moving sequence includes independent world/mechanism/message layers, an action, readable settlement and a semantic transition.
- Identified defects are corrected in the actual render before repeating the design across the film.
- Every planned shot has a distinct visual proposition, arrangement and meaningful action/relationship. All prior shots are considered, including nonadjacent repetitions; new IDs, camera angles, crops, zooms, copy, numbers or recolors alone do not qualify.
- A shot-design manifest and all N−1 boundary contracts pass the plan-stage validator in `shot-uniqueness-and-continuity.md`. Shared assets/materials are permitted; shared tableaux counted repeatedly are rejected and redesigned before mass rendering.
- Unknown or unavailable inspection is marked unverified, not passed. Internal art checks do not automatically require a user approval pause.
- Explicit requests for brand-new elements exclude prior generated art and generated-image inputs; new art provenance and retained original brand assets are recorded separately. A changed hash alone does not establish a fresh concept.

## Shared meaning and brand checks

- Does the foreground communicate the intended thought without explanation?
- Does the midground show a relevant system/action, and does the background establish the chosen world?
- Is the declared `style_mode` valid and explicit? Omission means `mental_world`, retaining inanimate subjects and no human protagonist. In opt-in `documentary`, does every real-person photo/cutout have confirmed rights, an authentic source and evidence supporting its depicted context, with no fabricated real-person photographs or invented actions? Are illustrative reconstructions clearly labeled in the actual image/film? Both modes retain the three layers and exclude ordinary B-roll; use `style-modes.md` and the declared-subject validator alongside image/context inspection.
- Are established brand colors, font roles, logo geometry and clear space preserved?
- Are invented facts, unsupported claims and superseded source descriptions absent?
- Are facts, interpretations and new creative choices distinguished?
- Are texture, light, scale, material and spatial relationships coherent?
- Does the reading hierarchy survive at thumbnail/phone size and in reduced color/detail?

## Motion checks

- Actual narration exists; final authored duration is measured in seconds and linked to a file hash.
- Raw speech, performance pauses and any non-narration tail are documented distinctly.
- Approved revised formula/raw result/floor-rounded integer, adjustable project BPM and any explicitly approved override are preserved; superseded uncapped counts are not used.
- Shot IDs are unique; frame intervals are positive, contiguous and cover the film once; actual shot count matches the approved rule.
- A separate visual uniqueness audit covers every counted shot and its closest relatives across the whole film. Decisive frames support distinct idea, spatial arrangement and action/relationship; a reused object must have a materially different role or relation. A timing pass cannot substitute for this audit.
- Semantic sections are aligned to the real voice track, with approximate alignments labelled.
- Each layer has meaningful motion or intentional persistence; a whole-picture zoom is not the only animation.
- Contact-driven actions show approach, actual material contact, consequence and settlement in that order. Objects stay attached to moving or deforming supports; alpha padding, pivot and perspective are accounted for. Failed contact mechanisms receive full short-sequence review after repair.
- Transitions match their declared operation and sentence logic; no overlap changes the master duration.
- Passing-element motion overlaps its visible final boundary window and persists as an incoming-scene part; motion completed in trimmed handles does not count. Final-frame observations and interval checks in `quality-triage.md` expose missing or stationary passing motion.
- Match-cut hero/anchor positions are inspected on actual frames immediately before/at the cut. Record native-frame observations for the >10%-of-width position-jump triage, retaining the stricter unchanged handoff-state gate and inspection of smaller unexplained resets.
- Important type survives transitions and has a deliberate readable interval, including when held over several cuts.
- Native scene labels as well as global copy are inspected throughout risky transition windows; unrelated fragments never become a false word or phrase. Number reveals respect spoken cues even during incoming pre-roll.
- Music's project BPM grid (default 140) is constructed or measured and matches the formula input; changing energy does not silently change tempo.
- Narration, music, SFX and ambience/room-tone stems exist; music is sidechain-ducked under speech; actual mix decodes without clipping. Each camera move, transition, type pop and graphic action has a purposeful mapped sound cue; sub impacts retain their separate low-frequency routing.
- Sample rate/channels/loudness/true peak and audio/video durations are checked; final fade/tails are intentional.
- The measured narration master is separate from equal-length, sample-zero-aligned delivery stems. The processed stems reconstruct the pre-master, and the recorded master-bus chain reconstructs the delivery PCM within its stated tolerance; a nonlinear master is not claimed to equal the raw sum. Authored MIDI/score events, semantic SFX cues and relevant licenses are retained. PCM and encoded audio independently meet −14 LUFS integrated ±1 LU and true peak ≤−1 dBTP, with actual measurements recorded.
- Decisive frames from every shot are inspected in a whole-film contact sheet **and at the actual delivered movie's native resolution**. Inspect at least one full-resolution frame per shot, retain the existing minimum of three distinct action-state samples per shot (or all frames of a shorter shot), and compare nonadjacent similar compositions. A quarter-size render, enlarged preview or contact-sheet tile is not full-resolution evidence.
- Every one of the N−1 boundaries has actual before/during/after evidence and a full-resolution motion-window review. Extract every decoded frame from `start_frame - 1` through `end_frame`, inclusive; inspect the complete window, including the outgoing action, anchor handoff and incoming settlement. A contact sheet of shot centers, or seven boundary thumbnails, is insufficient. Use actual playback when available and retain honest frame-review/playback scope.
- Boundary position, scale, rotation, axis, velocity, easing, occluder ownership and copy readability match the designed handoff; unexplained resets, blank flashes and type collisions are fixed.
- Uniqueness and continuity audits identify the actual render hash, inspected frame windows, review method, observations and corrections. Missing evidence or unresolved defects block final acceptance; sampled frames are not described as playback.
- Actual movement is inspected through playback when available and sampled intermediate frames; freeze frames alone do not verify pacing.
- Every critical entrance settles before its declared reading interval; ambient movement and intentional exits are distinguished from entrances.
- Exact text and number holds may span continuity-linked shots, with their global interval recorded and checked.
- Narration start/end coverage, FPS agreement and word-cue bounds are checked by the implementation, not merely claimed by documentation.
- Scene variations follow the script; no repeated title-card layout, persistent decorative HUD or flattened-image drift is substituted for a film.
- Editable scene controls change the rendered output, and standalone scene previews preserve fonts and appearance.
- Audio listening is recorded as performed or unverified; level checks are not called a listening review.
- Synthetic voice, simple procedural music and procedural SFX are disclosed as the actual sources and scored on the result heard. A runnable offline demo, correct cue counts or passing LUFS measurements cannot establish a convincing performance or rich sound; missing listening remains unverified, and below-target voice/sound is a named limitation with a supplied-human-voice/licensed-audio improvement route.
- Final encoding, dimensions, FPS, frame count and playable container are verified from the actual file.
- Run `scripts/quality_triage.py` against that same movie and shot-design manifest. Record near-black shots, cut luminance changes, flat-area estimates, identical consecutive frames, annotated text contrast and logo clear space, annotated SFX density and meaningful-change gaps as **triage findings**, with the report's exact method and limitations. Missing annotations stay unverified. Warnings trigger inspection and, where the design is weak, redesign; zero warnings cannot establish beauty, uniqueness, truthful content or an acceptable soundtrack.
- Frozen render-input hashes, exact decoded-frame mapping and current export hashes bind the evidence to the delivered movie. A fixed still, partial clip or old review cannot approve a new full export. Sequential-only defects are reproduced and rechecked in the final movie; failed history remains identifiable.
- Plan and final stages of `scripts/validate_shot_design.py` pass against the production manifest and available evidence, alongside timing/choreography checks. These tests enforce records and declared invariants, not automatic aesthetic judgment. Revalidate affected shots and both neighboring boundaries after edits.

## Full-resolution finishing and evidence review

Use the final integrated, quantized movie as the source, after its actual codec, grade, overlays and sound have been applied. Run `extract_review_evidence.py --full-resolution` as shown in `final-export-evidence.md`; this saves native-resolution PNGs and separate overview contact sheets. Inspect the images at 1:1 where the viewing surface permits, using crops or panning for edges and grain rather than silently reducing the picture. Record the movie hash, exact frames, native dimensions, files inspected and viewing method. If the interface only shows a reduced preview, finishing at native resolution remains unverified until an appropriate inspection is possible.

For each shot, inspect the foreground's cutout/alpha edges, masks, local type contrast, fine texture, blur and grain at delivered size. Check that grade and compression preserve the intended materials and exact identity. For every boundary window, inspect the full native-frame sequence for single-frame flashes, disappearing geometry, halo changes, copy collisions and exposed layer edges. Preserve the separate motion/pacing limitation if only frame review is available; every-frame extraction alone does not mean every frame was inspected or the film was played.

The automated report is a queue for specific review. A near-flat area may be deliberate negative space; an exact freeze may be a reading hold; a luminance jump may be earned. Record a concrete explanation tied to the visible result, or correct the composition, motion, typography or mix and re-render. An annotation or an `intentional` label does not waive an existing gate. Inspect risky intervals even if a metric does not warn: grain can conceal a static tableau, average luminance can conceal a small flash, and a numerically strong contrast pair can still produce unreadable text.

## Final self-score and limitations

Include all nine categories from `documentary-grade.md` in the final production report. Use its full scoring anchors; do not replace them with a metric-derived score or an average. For each category, record an integer 0–5 only after reviewing relevant evidence, the actual movie hash, exact frame/time or audio interval, a literal observation, unresolved limitations and the correction/review result. Use `score: null` and `review_status: "unverified"` where the necessary inspection has not happened.

| Required category | Evidence needed before a verified score |
|---|---|
| Layering/depth | Every shot's world, mechanism and message; native edges, occlusion and independent motion. |
| Camera | Recorded moves and ratios, actual action/settlement, all boundary windows and movement review. |
| Finishing | Native frames from every shot, actual delivery compression, ordered finishing stack and brand-chart findings. |
| Typography/information design | Exact text/data/fonts, reading holds and spoken cues, local contrast and actual small-display legibility. |
| Editing rhythm | Actual sequence, phrase-led changes, opening promise/payoff and disclosed playback limitations. |
| Sound design | Actual listening, mapped events, musical development, four stems and independent delivered-audio measurements. |
| Voice | Script accuracy, actual listening to intelligibility, emphasis and performance, plus processing findings. |
| Writing | The approved script, source/fiction ledger, structure, claims and earned payoff. |
| Brand fit | Approved identity inputs, logo clear space, font roles, world/material decisions and journey across the film. |

Correct and re-review every score below 4, or state it plainly as a known below-target limitation with its reason. An unverified or below-target category is not a Documentary Grade pass. A score of 5 requires affirmative evidence beyond the target. All existing rights, truth, timing, uniqueness, continuity and evidence-integrity gates remain independent blockers; high scores elsewhere cannot compensate for them. See `quality-triage.md` for the automated report's scope and `final-export-evidence.md` for the final-movie evidence binding.

## Flyer checks

- One meaningful moment carries the journey; the flyer does not require playback to be understood.
- Exact copy, contacts and event facts match their sources; no placeholder is disguised as final information.
- Headline, details, CTA and logo have purposeful hierarchy and clear space.
- The full image and an intended small-size preview are inspected for clipping, collision, missing glyphs and weak contrast.
- Output dimensions, aspect ratio and color space match intended use.
- Any print claim includes actual size/bleed/profile requirements; digital RGB is not called press-certified.
- Editable source includes real text/layers/assets and the required font licenses.

## Delivery checks

- Deliver requested actual files, not a description of files that could be made.
- Identify native, interchange and reproducible-code formats accurately.
- Keep a concise production manifest with source assets, choices, timing, reference coverage and limitations.
- Persist final deliverables and verify successful saves; install skills/plugins only after their actual save checks pass.
- Reopen the delivered project path and render a representative frame/sequence with its bundled assets and lockfile. Document the environment actually tested.
- List remaining blockers without marking them complete. Do not exaggerate video coverage, human voice quality, audience effects or empirical validity.
