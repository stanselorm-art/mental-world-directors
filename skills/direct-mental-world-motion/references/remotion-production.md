# Editable Remotion production

Read the currently installed Remotion creation, markup, interactivity and rendering skills before use. Verify the actual package version and its APIs; do not assume a newer tutorial API exists locally. Use primary documentation when a behavior is uncertain: https://www.remotion.dev/docs/.

## Project and source structure

Use a separate new project for a requested remake unless preserving the current source is preferable. Keep the original deliverable recoverable. Record the actual dependency versions, lockfile, runtime requirements and asset licenses. A repository link is not an installed dependency.

When brand-new elements are explicitly requested, exclude earlier generated art, crops, recolors, traces and generated-image reference inputs. Author new scene compositions and separate generated-asset provenance from the original brand assets retained for identity. Reusing generic renderer utilities does not authorize a reused tableau. See `final-export-evidence.md`.

Start Studio as soon as the project runs and inspect the actual preview through the available browser when possible. If preview access fails, record the limitation and use actual rendered frames and clips; do not describe a browser session that did not happen. Preserve user changes detected in the source.

Use a shared `sceneSystem.ts` for the approved palette, fonts, material and motion vocabulary. Put substantial scenes in separate components. Expose exact text, numbers, timing and layout as working editable props. Keep independent scene instances as separate authored JSX nodes and register substantial scenes as connected compositions. Programmatic repetition is appropriate for a single controlled pattern, not for hiding all editorial decisions inside one loop.

One JSX node or `Sequence` per ID does not prove a unique shot. Keep reusable materials, lights and object primitives, but author a distinct visual proposition, arrangement and meaningful action/relationship for every counted shot. Reject a shared tableau instantiated with only `view`, `zoom`, `camera`, `text`, `price` or palette props changed. Such variants belong to one shot unless the resulting design independently passes the noncosmetic uniqueness review. Maintain the shot-design manifest beside the timing ledger and compare every shot with all prior designs before expanding the timeline.

Store actual assets under `public/` and reference them through `staticFile()`. Bundle required fonts with their licenses and wait for font loading. Keep the original brand mark as a vector or supplied raster. Name layer and scene nodes by their visible role.

## Timing and movement

Drive animation from `useCurrentFrame()` and `useVideoConfig()`. Do not use wall-clock time, CSS time-based animation, uncontrolled randomness or autonomous simulation. Record seconds and exact frame intervals; one declared FPS is authoritative.

Use inline editable keyframes where supported. Select easing from the material and intention. Prefer current `Interactive.withSchema` or the installed version's supported control system, and verify that a changed control actually affects a render. A schema declaration alone is not proof that a control is wired.

Do not force every entry through the same spring. Animate causal parts and preserve the final readable pose. For physical simulations, cache deterministic states at fixed steps; a browser physics engine running live is not a dependable frame-seekable source.

For contact-driven mechanisms, align actual visible material edges after alpha bounds, contain-fit padding, pivots and scene transforms. Keep objects attached to the changing support geometry; animate the response only after visible contact. Record contact/response/settlement landmarks. Inspect full short sequences when a contact failure has occurred; see `causal-contact-and-copy.md`.

Account for transition overlap inside the approved film frame budget. Do not let transition components silently shorten or lengthen the narration timeline. Keep continuity of anchors, camera axis and copy deliberate. Maintain at least one held region during complex motion when the message needs reading.

Author each boundary from both sides with explicit global-frame timing and outgoing/incoming anchor poses and velocities. Avoid a blanket ten-frame fade, wipe or camera reset across the film. Share deterministic handoff values or an owned transition object when useful; the rendered anchor must follow the contract. Passing elements belong to the incoming composition. Keep any copy hold on its documented global interval without using that hold to excuse repeated visual designs.

## Proof before full render

1. Render three completed style frames and inspect them against the art-direction record and actual reference evidence.
2. Render a representative motion sequence with entrance, mechanism, hold and transition. Inspect the images and playback when available.
3. Check standalone scene appearance against its parent composition. Verify fonts, inherited styles, bounds, asset resolution and edit controls.
4. Validate timeline/choreography, narration coverage, distinct-shot planning and all boundary contracts. Then expand the remaining genuinely different authored shots.
5. Before final acceptance, inspect every shot for repetition and render/review a window across every adjacent boundary. Run the final shot-design evidence gate. Record actual playback or sampled-frame coverage honestly; representative proofs and shot-center contact sheets do not approve uninspected boundaries.

Use the actual render API/CLI, such as `npx remotion still` and `npx remotion render`, only after confirming current options. Keep proof renders separate from final deliverables. A render success is a technical gate, not an art-direction approval.

An isolated still can pass while a sequential render loses geometry. Reproduce that defect in the actual short sequence and inspect the generated frames before choosing a scoped paint, mask, gradient or compositing repair. Do not assume the approved film's SVG paint-isolation fix is a universal remedy. Confirm the fix again in the new complete export, then bind observations to that file. Follow `final-export-evidence.md`.

## Sound and export

Use the measured narration master, original/licensed score at the formula BPM, and SFX aligned to authored events. Individual generated visual clips may be silent to avoid conflicting audio; the complete film still includes the requested sound. Keep all stems aligned from time zero.

Inspect the encoded film's duration, dimensions, frame rate, audio, critical text and boundaries. Reopen the exported source from its delivered path and run a representative render so the package is not dependent on unbundled scratch assets. Include the source, lockfile, fonts, visual assets, audio stems, timing/shot records, render commands and a concise limitation record. Do not call React source an After Effects project.
