# Production acceptance

Keep artistic acceptance and technical validity as separate findings. A correct shot count, successful render or nonblank-frame scan cannot establish visual quality. Record actual observations and the evidence-backed 0–5 rubric in `documentary-grade.md`; a self-score is a summary of inspected evidence, never a substitute for it. Fix or explicitly disclose each category below 4, keep uninspected categories unverified, and retain separate pass/fail/unverified findings. Scores cannot waive any existing gate or turn a known limitation into a Documentary Grade pass.

## Before full production

- Reference evidence records distinguish footage, stills, author documents, transcript, metadata, blocked and user-skipped sources.
- Three completed style frames cover the opening, hardest comparison and contrasting energy state; their full-size and small-size renders are inspected.
- A canonical visual system and object bible control palette, font files, texture, light, edges, depth and motion behavior across scenes.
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
- Important type survives transitions and has a deliberate readable interval, including when held over several cuts.
- Native scene labels as well as global copy are inspected throughout risky transition windows; unrelated fragments never become a false word or phrase. Number reveals respect spoken cues even during incoming pre-roll.
- Music's project BPM grid (default 140) is constructed or measured and matches the formula input; changing energy does not silently change tempo.
- Narration, music, SFX and ambience/room-tone stems exist; music is sidechain-ducked under speech; actual mix decodes without clipping. Each camera move, transition, type pop and graphic action has a purposeful mapped sound cue; sub impacts retain their separate low-frequency routing.
- Sample rate/channels/loudness/true peak and audio/video durations are checked; final fade/tails are intentional.
- The measured narration master is separate from equal-length, sample-zero-aligned delivery stems. The processed stems reconstruct the pre-master, and the recorded master-bus chain reconstructs the delivery PCM within its stated tolerance; a nonlinear master is not claimed to equal the raw sum. Authored MIDI/score events, semantic SFX cues and relevant licenses are retained. PCM and encoded audio independently meet −14 LUFS integrated ±1 LU and true peak ≤−1 dBTP, with actual measurements recorded.
- Decisive frames from every shot are inspected at contact-sheet and useful detail sizes, including comparisons of nonadjacent similar compositions.
- Every one of the N−1 boundaries has actual before/during/after evidence and a motion-window review. Check outgoing action, anchor handoff and incoming settlement; a contact sheet of shot centers is insufficient.
- Boundary position, scale, rotation, axis, velocity, easing, occluder ownership and copy readability match the designed handoff; unexplained resets, blank flashes and type collisions are fixed.
- Uniqueness and continuity audits identify the actual render hash, inspected frame windows, review method, observations and corrections. Missing evidence or unresolved defects block final acceptance; sampled frames are not described as playback.
- Actual movement is inspected through playback when available and sampled intermediate frames; freeze frames alone do not verify pacing.
- Every critical entrance settles before its declared reading interval; ambient movement and intentional exits are distinguished from entrances.
- Exact text and number holds may span continuity-linked shots, with their global interval recorded and checked.
- Narration start/end coverage, FPS agreement and word-cue bounds are checked by the implementation, not merely claimed by documentation.
- Scene variations follow the script; no repeated title-card layout, persistent decorative HUD or flattened-image drift is substituted for a film.
- Editable scene controls change the rendered output, and standalone scene previews preserve fonts and appearance.
- Audio listening is recorded as performed or unverified; level checks are not called a listening review.
- Final encoding, dimensions, FPS, frame count and playable container are verified from the actual file.
- Frozen render-input hashes, exact decoded-frame mapping and current export hashes bind the evidence to the delivered movie. A fixed still, partial clip or old review cannot approve a new full export. Sequential-only defects are reproduced and rechecked in the final movie; failed history remains identifiable.
- Plan and final stages of `scripts/validate_shot_design.py` pass against the production manifest and available evidence, alongside timing/choreography checks. These tests enforce records and declared invariants, not automatic aesthetic judgment. Revalidate affected shots and both neighboring boundaries after edits.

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
