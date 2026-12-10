# Editable Remotion production

Use this route only when a compatible Remotion project, Node runtime, renderer binaries and browser executable already exist locally and the project's use is covered without adding a paid service or licence. Run the local capability checks in `production-tiers.md`; otherwise use the local Tier B compositor. External Remotion creation, markup, interactivity or rendering skills are optional aids when already available, not installation requirements. Verify the actual package version and its APIs; do not assume a newer tutorial API exists locally. Use primary documentation when a behavior is uncertain: https://www.remotion.dev/docs/.

For local moving plates, apply the [seek, exposure and media checks](html-plates.md#deterministic-html-motion-and-clip-seeking).
Verify frame zero, nested trim, backwards seeks, integer cuts and the final media handle before export.

## Project and source structure

Use a separate new project folder for a requested remake unless preserving the current source is preferable. Keep the original deliverable recoverable. Record the actual dependency versions, lockfile, runtime requirements and asset licenses. A repository link is not an installed dependency. Use the existing local project/runtime; do not invoke scaffolding, package acquisition, automatic browser downloads, model downloads or a network-backed `npx` command during production. Inspect package scripts and imports for network-dependent setup before executing them. Missing dependencies or unsupported licence terms select another available local tier; they do not authorize an installation or service purchase.

When brand-new elements are explicitly requested, exclude earlier generated art, crops, recolors, traces and generated-image reference inputs. Author new scene compositions and separate generated-asset provenance from the original brand assets retained for identity. Reusing generic renderer utilities does not authorize a reused tableau. See `final-export-evidence.md`.

When the installed Studio and an interactive browser are available, inspect the actual local preview early. If preview access fails, record the limitation and use actual locally rendered frames and clips; a host-specific browser plugin is not required. Do not describe a browser session that did not happen. Preserve user changes detected in the source.

Use a shared `sceneSystem.ts` for the approved palette, fonts, material and motion vocabulary. Put substantial scenes in separate components. Expose exact text, numbers, timing and layout as working editable props. Keep independent scene instances as separate authored JSX nodes and register substantial scenes as connected compositions. Programmatic repetition is appropriate for a single controlled pattern, not for hiding all editorial decisions inside one loop.

One JSX node or `Sequence` per ID does not prove a unique shot. Keep reusable materials, lights and object primitives, but author a distinct visual proposition, arrangement and meaningful action/relationship for every counted shot. Reject a shared tableau instantiated with only `view`, `zoom`, `camera`, `text`, `price` or palette props changed. Such variants belong to one shot unless the resulting design independently passes the noncosmetic uniqueness review. Maintain the shot-design manifest beside the timing ledger and compare every shot with all prior designs before expanding the timeline.

Store actual assets under `public/` and reference them through `staticFile()`. Bundle required local fonts with their licenses and wait for font loading; do not depend on remote fonts, media URLs or an asset fetch during rendering. Keep the original brand mark as a vector or supplied raster. Name layer and scene nodes by their visible role.

## Timing and movement

Drive animation from `useCurrentFrame()` and `useVideoConfig()`. Do not use wall-clock time, CSS time-based animation, uncontrolled randomness or autonomous simulation. Record seconds and exact frame intervals; one declared FPS is authoritative.

Use inline editable keyframes where supported. Select easing from the material and intention. Use editable props or a control/schema API that exists in the pinned local project; an external host's interactivity helper is optional. Verify that a changed control actually affects a render. A schema declaration alone is not proof that a control is wired.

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

Use the verified **installed** render API/CLI after confirming its options. The official [CLI reference](https://www.remotion.dev/docs/cli) supports local npm scripts without an `npx` prefix. For an existing project whose local `@remotion/cli` and matching renderer dependencies have been verified, merge these two entries into its existing `scripts` object without replacing other user scripts:

```json
{
  "mw:still": "remotion still",
  "mw:render": "remotion render"
}
```

Confirm that these commands resolve to the project's installed executable and that no corresponding pre/post script performs a download. From that project directory, substitute its real entry point, composition ID and already installed browser path:

```bash
npm run mw:still -- src/index.ts Film out/proof.png --frame=0 --browser-executable="/absolute/path/to/chromium" --overwrite=false
npm run mw:render -- src/index.ts Film out/film.mp4 --codec=h264 --browser-executable="/absolute/path/to/chromium" --overwrite=false
```

Use the native Windows executable path when applicable and keep paths with spaces quoted. These are command shapes for an existing project, not evidence that Remotion ran in the current environment. [Still](https://www.remotion.dev/docs/cli/still) and [render](https://www.remotion.dev/docs/cli/render) accept the explicit browser path; leaving it to automatic browser acquisition would violate this production route. Keep required renderer binaries local too. If the installed version cannot run with the available local dependencies and permitted licence, use Tier B. Keep proof renders separate from final deliverables. A render success is a technical gate, not an art-direction approval.

An isolated still can pass while a sequential render loses geometry. Reproduce that defect in the actual short sequence and inspect the generated frames before choosing a scoped paint, mask, gradient or compositing repair. Do not assume the approved film's SVG paint-isolation fix is a universal remedy. Confirm the fix again in the new complete export, then bind observations to that file. Follow `final-export-evidence.md`.

## Sound and export

Use the measured narration master, original/licensed score at the formula BPM, and SFX aligned to authored events. Individual generated visual clips may be silent to avoid conflicting audio; the complete film still includes the requested sound. Keep all stems aligned from time zero.

Inspect the encoded film's duration, dimensions, frame rate, audio, critical text and boundaries. Reopen the exported source from its delivered path and run a representative render so the package is not dependent on unbundled scratch assets. Include the source, lockfile, fonts, visual assets, audio stems, timing/shot records, render commands and a concise limitation record. Do not call React source an After Effects project.
