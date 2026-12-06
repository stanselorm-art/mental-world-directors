# Complete shot and flyer specification

Use this as a production record, not a checklist to fill with irrelevant invention. Mark fields not applicable and explain omissions that affect the image. Preserve the original eleven sections. Adapt human-only terms to inanimate direction in the default `mental_world` mode; use source-supported subject descriptions when `documentary` mode has been explicitly selected under [style-modes.md](style-modes.md).

## Brief header and mode

- Project/brief identifier and approved revision; exact script and brand-card references.
- `style_mode`: `mental_world` by default, or explicitly opted-in `documentary`. An omitted legacy field retains `mental_world`; it never implies documentary permission.
- In documentary mode, `documentary_opt_in` records the existing authorizing instruction or explicit project choice. Complete the `subjects` and `used_images` inventories and the `inventory_complete` declaration under the `mental-world-style-brief/1` schema in [style-modes.md](style-modes.md); do not claim a complete inventory without checking the actual composition.
- Selected production tier, exact FPS/output dimensions and the current shot ledger.
- Existing restrictions, fresh-remake requirements and unresolved evidence. Neither style mode changes the approved brand identity or authorizes ordinary B-roll.

Add this default mode field to the existing project brief. This is the header field, not a complete subject-validation manifest:

```json
{"style_mode": "mental_world"}
```

Change it to `documentary` only for the explicit project choice, and complete the opt-in, subject inventory and source/rights records in the canonical [style-modes.md](style-modes.md) template. Use an already explicit project choice without asking again. Do not infer documentary opt-in solely from the craft-standard name, a production tier, a photo filename or the presence of a portrait in a reference.

## 1. Subject

- Type in `mental_world`: object, word, symbol, number or object/type ensemble; retain the inanimate-subject rule.
- Additional type in explicitly selected `documentary`: an authentic rights-cleared photograph/cutout of a person or other documented subject. Record each image's asset ID/hash, rights support, original source/context and the exact claim it supports.
- Count; identity; exact relationship to the message; physical attributes and silhouette.
- Surface design instead of clothing: target → material → finish/roughness → texture scale → narrative meaning.
- Orientation/stance instead of pose; action or frozen transformation state.
- Conveyed state instead of facial expression: dormant, constrained, ordered, unfolding, resolved, etc.
- Directional axis and viewer eye path instead of gaze.
- Scale; relationships among subjects; intentional primary/secondary importance.

The surface/stance/state/axis substitutions above govern inanimate subjects. For an authentic person image, describe only the clothing, pose, visible expression and gaze actually present in the source. Do not invent inner feelings from an expression or animate a new gesture, interaction, endorsement or event. Preserve the original and all derivative provenance. No fabricated photographs of real people are permitted; clearly label illustrative reconstructions without passing them off as archival evidence.

## 2. Setting

- Mental world, source/proposed status, subworld and its operating rule.
- Location, interior/exterior, time/period/season/weather where meaningful.
- Architecture, landscape, props and environmental scale.
- Surface/material map for each visible setting element.

## 3. Composition

- Chosen principle and purpose; optional researched painting reference and transferable mechanism.
- Subject position and focal anchor (normalized x/y); visual hierarchy; negative space.
- Symmetry/asymmetry, balance, counterweight, leading direction and cropping.
- Background: visible elements, placement/depth, collective-unconscious/worldbuilding meaning.
- Midground: visible elements, placement/depth, subworld mechanism, subconscious meaning.
- Foreground: visible elements, placement/depth, explicit conscious message.
- Reading path and contrast hierarchy; protected copy/logo zones.

## 4. Camera

- Shot size, framing, angle, height, distance, viewport and aspect ratio.
- Perspective/orthographic projection, focal length in mm, lens function, prime/zoom.
- Aperture/depth of field/focal target where physically used; mark conceptual lens notes as direction if no literal camera exists.
- For motion: start/end camera pose, path, speed/easing, focus changes and anchor continuity.

## 5. Color palette

- Each dominant color's name, exact hex, functional role and intended visual proportion.
- Harmony, saturation, contrast, temperature, dark/light anchors.
- State whether proportions are art direction or measured coverage; do not invent measurements.
- Preserve approved palette and record any authorized deviation; distinguish HSB from HSL.

## 6. Lighting

- Source, quality, direction, intensity, contrast, color temperature and light color.
- Diffusion, practical lights, shadow character, reflections and atmosphere.
- Explain how light selects the message and separates the layers.

## 7. Style

- Medium and actual render method: generated art, vector, 2.5D composite, procedural 3D, etc.
- Art movement/reference, visual language, approved aesthetic blend and status.
- Realism, detail density, line quality and shape language.
- Provenance of reference assets; planned versus actually implemented properties.

## 8. Emotional direction

- Inanimate object's conveyed state, or an authentic documentary image's source-supported visible state; intended viewer mood; intensity and its change.
- Link the feeling to a visible formal choice; do not claim an inevitable audience response.

## 9. Intent

- Purpose, one core message, audience, intended use and desired action/understanding.
- Exact source script fragment, supporting facts and what must remain unchanged.

## 10. Archetypes

- Ordered names, roles, what each contributes and whom the expression addresses.
- Weights only when supplied/explicitly proposed; source ranking weights are not brand percentages.

## 11. Text elements

- Include text boolean; list every exact string, including punctuation and case.
- Placement, hierarchy, family/font file/weight, size, tracking, leading and alignment.
- Legibility priority, background treatment, minimum useful viewing size and logo clear space.
- If hero type is textured or dimensional, preserve an exact readable silhouette.

## Motion extension

- Shot ID; scene/chapter ID; semantic unit; actual audio phrase/start/end.
- In/out frames and seconds; FPS; hold duration; beat/bar position where useful.
- Actual shot boundary versus internal layer/event distinction.
- Entry order and reason; continuity elements carried from previous shot.
- Layer keyframes: property, start/end values, time, easing, anticipation, settlement and semantic trigger.
- Transition ID, owning scene/layer, anchor, direction, overlap and reason.
- Narration emphasis, music energy, SFX event/material and exact cue time.
- Asset paths, implementation method and checks still pending.
- In documentary mode, bind every person image to the brief's mode/rights/source record, preserve required reconstruction labels through entrances and exits, and verify that the animation changes presentation without inventing conduct.

### Distinct design and handoff record

Apply `shot-uniqueness-and-continuity.md` to every counted motion shot. Record the visual proposition, stable composition identity, hero role, meaningful action, changed relationship, arrangement of the three layers and decisive pose. Compare the design with every prior shot and identify its nearest visual relative. State the noncosmetic differences in idea, arrangement and action; camera angle, crop, zoom, wording, price and color changes alone do not establish uniqueness. Reuse brand materials and object identities only within genuinely different designed relationships.

For both incoming and outgoing boundaries, record exact global frames, operation, scene/layer ownership, semantic cause, continuity anchor, poses and velocities, eye path, text protection and overlap accounting. A continuing reading hold can span different shots without becoming another shot. Attach actual decisive-frame evidence for uniqueness and before/during/after motion-window evidence for continuity; declare the real review method and unresolved defects. The shot-design validator supplements the timing and choreography validators; successful records do not replace visual inspection.

## Flyer extension

- Canvas pixels/aspect or physical print size; output color space and print requirements if applicable.
- Selected journey moment; implied movement; headline-to-action read path.
- Exact required logistical fields, source and unresolved placeholders.
- Final PNG and editable source; full-size and small-size visual inspection record.
