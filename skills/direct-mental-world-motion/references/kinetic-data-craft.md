# Kinetic type, data animation and deterministic review

Apply these craft techniques inside the existing Documentary Grade pipeline. The approved narration timing, shot-count formula, meaningful depth layers, six transition meanings, uniqueness and continuity gates remain authoritative. This reference supplies direction and verification practices; it installs no animation framework and replaces no renderer.

## Contents

1. Resolve one visual system.
2. Design the settled typography.
3. Choose a reveal that serves the words.
4. Animate evidence without changing it.
5. Protect moving safe areas.
6. Construct intentional loops.
7. Use one deterministic time source.
8. Inspect, encode and verify.
9. Sources and retained notices.

## 1. Resolve one visual system

Load the validated project `direction/look_profile.json` before generating a component, plate or review image. Obtain all palette roles, licensed fonts, texture/material choices, line weights, corner treatment, easing, overshoot policy, motion speed, highlight style and sound character from that profile. Component data determines the message; component code does not introduce its own brand.

Use the profile's motion personality to choose among compatible reveals. A restrained brand may use a line mask with a precise settlement; an energetic brand may use a faster word reveal with permitted overshoot. Both retain the same legibility, alignment, contrast, finishing and evidence requirements. Do not turn an upstream example's font, palette, spring or timing constant into a universal component default.

Keep the exact profile revision/hash with scene and plate records. A brand change must invalidate dependent previews and outputs. A separate aspect ratio can change layout and safe-area geometry; it must not create another untracked palette or font system.

## 2. Design the settled typography

Inspect the complete final text arrangement before animation. Set the exact licensed font file and supported weight, preserve the approved spelling and punctuation, then resolve line breaks, tracking, line spacing and focal hierarchy. Verify that the actual font contains every required glyph. A fallback face that happens to render is a documented substitution requiring the applicable brand approval.

Render critical words, units, source notes and attribution together at native size and at the intended phone-size preview. Check ascenders, descenders, accents, punctuation, numerals and actual bounding boxes. A text box can fit while the glyphs are clipped. Keep a complete exact string in the project record even if the visual treatment uses separate word or character layers.

For an optional interactive HTML plate/review, keep one accessible full-text equivalent and hide duplicate animated fragments from assistive technology. Wait for local font loading before measuring or splitting lines. A reduced-motion preview can show the settled state; that alternate preview does not certify or replace the required motion in the delivered film.

## 3. Choose a reveal that serves the words

| Reveal unit or mechanism | Useful purpose | Main risk to inspect |
| --- | --- | --- |
| Whole line | Introduce a complete thought with a stable reading order. | A mask clips a descender, or the final line has insufficient reading time. |
| Word | Emphasize the phrase's meaningful stresses or successive ideas. | An intermediate fragment changes the meaning, or timing follows a generic stagger instead of speech. |
| Character | Give a short authored title a deliberate construction gesture. | Long strings become laborious; spacing, combining marks or writing-system shaping breaks. |
| Directional mask | Reveal a label without moving its final anchor. | The boundary splices unrelated labels into a misleading word. |
| Brief focus/opacity change | Bring an already-positioned message into the hierarchy. | Blur obscures the required reading interval or leaves visible fringe. |

Use line or word grouping when the writing system cannot safely be divided into independent characters. Do not assume a programming-language character split understands grapheme clusters, ligatures or right-to-left shaping. When the local text engine cannot preserve the script, use a correctly rendered whole-text asset with exact copy and provenance.

Derive starts, durations and easing from the narration and look profile. For a purely decorative group reveal, account for the full interval: the last element finishes after the first start plus all stagger offsets plus its own duration. Inspect that endpoint before allocating the full-copy hold. A reveal is not a reading hold while essential text remains masked, blurred, moving too quickly or absent.

Keep stressed-word emphasis within the existing ±2-frame tolerance of the verified aligned start. Preserve approximate evidence labels where applicable. Protect the standard full-copy hold of at least 0.25 seconds plus 0.3 seconds per visible word, or a longer project minimum. If a reveal consumes that budget, shorten or simplify the reveal, or redistribute the shot's frames under the unchanged count. Do not accelerate the narration to rescue an overcomplicated entrance.

Resolve easing by purpose: decelerate into a readable settlement, accelerate away only after the reading interval, and use a continuous eased path for an on-screen reposition. Overshoot is allowed only by the profile and the meaning of the object. Numerical evidence and factual progress indicators must never overshoot into false values. Camera moves continue to obey [documentary-grade.md](documentary-grade.md), including recorded parallax ratios and fast-move blur.

## 4. Animate evidence without changing it

Validate the data before building graphics. Reject non-finite values, ambiguous units and invalid or unordered dates. Preserve missing observations as missing. An authorized interpolation or aggregation must be explicitly labelled, retain its original inputs and describe the calculation; do not silently forward-fill a missing year or convert an empty cell to zero.

Separate numeric value, display formatting and animation progress. Preserve units, sign, precision, period and source ID. A counter's final formatted value must agree with the source and narration. Reserve enough numeral width or use verified tabular figures from the chosen licensed font to prevent jitter. Do not install a new numeral font simply to avoid measuring the selected one.

Reveal one dominant result or relationship at a time. A connector should identify the specific source and destination it joins; draw its progression so the viewer can follow that relation before the next competing action. Let the final composed graphic settle long enough to read its labels, source and qualification. The complete layout should remain understandable with motion stopped.

Keep axes, reference baselines and mapping functions consistent across compared values. If an axis range changes, show that change explicitly rather than making a stable quantity appear to grow. Space quantitative timelines according to their declared scale; label a deliberately compressed interval. For route graphics, use the supplied or clearly fictional path and preserve the destination's identity.

Intermediate tween values are animation states, not additional measurements. Do not present a smooth line between sparse observations as measured continuous history unless the source supports that claim. A visual reveal can uncover the original data progressively without modifying its geometry. Mark estimates and illustrative scenarios visibly, and keep them distinct from verified observations.

Bind entity styling to the look profile and stable entity IDs. A series keeps its identity through sorting, ranking and transitions; its color must not switch simply because its row index changes. Use profile-approved roles with labels, shapes or patterns when several series need distinction. Reordering or removing a series must not silently change the conclusion or hide adverse data.

## 5. Protect moving safe areas

Use the ratio-specific project safe-area definition in [documentary-grade.md](documentary-grade.md), together with any current supplied platform-overlay template. Upstream margin examples are not guarantees about today's interface. Keep the active overlay or the unverified-overlay limitation in the review record.

Test the actual glyph, logo and required-label bounds at the most extreme motion position, not only at the final keyframe. Include overshoot, rotation, camera movement, mask extent and any essential outline when checking containment. Optional decoration can cross the safe area; information required to understand the claim cannot become unreadable beneath interface controls.

Check local text/background contrast through the entire required reading interval, including moving textures and grading. A contrast pass on a flat background swatch does not establish contrast over the final scene. Adjust the approved profile's recorded treatment through its validator or use its permitted support surface; do not silently change an approved brand hue inside one component.

Recompose comparisons, charts and lower thirds for 9:16 and 4:5. Preserve the message, data scale, reading order, three-layer meanings and logo clear space. A narrower crop alone may remove the very baseline or source needed to understand the evidence.

## 6. Construct intentional loops

Use a loop only when repetition serves the meaning and does not imply a real event recurs. A data reveal that returns to zero can misrepresent a measured result; prefer a final hold when that reset would confuse the claim. Ambient motion must remain below the foreground's attention level.

Define loop phase from the master frame index and a fixed period. Use deterministic periodic paths or an explicitly closed state transition with matching position, orientation, opacity and velocity at the join. Merely wrapping the time variable does not make an arbitrary noise field, particle simulation or color path periodic. Seed randomness and prove the required state repeats.

For a loop of N delivered frames, inspect the actual transition from frame N−1 back to frame 0. Do not append a duplicate first frame as an extra final frame to hide a seam; that can create a pause. Review the neighboring motion, texture evolution, light behavior and sound boundary as well as the two endpoint stills. A first/last screenshot match alone does not demonstrate a smooth loop.

Atmosphere cycles and repeating textures remain events inside the shot. They do not satisfy the meaningful-information-change rule or create new counted shots. A film-level loop retains the same uniqueness and continuity requirements as its other handoffs.

## 7. Use one deterministic time source

Evaluate every animated property from an explicit frame/time input, the same scene data and recorded seeds. Never combine a render-driven clock with an independently running browser animation clock. Seeking to the same time after a different prior seek must produce the same result.

For optional local HTML plates, use one explicit seek/freeze function after local assets and fonts are ready. Freeze CSS and script-driven state together, including shadows, counters, masks and particles. Use only already-local browser/runtime files; a preview that silently downloads a font or animation library is not an offline proof. The Python compositor remains the required fallback.

When simulating particles or other accumulated state, either compute it directly from deterministic time or replay fixed steps from the recorded initial state. Starting from the previous preview frame is not repeatable under out-of-order inspection. Chunk resumes must share the master clock and seeds so they cannot restart a reveal or jump at the chunk boundary.

Keep plate FPS, frame count, dimensions, alpha convention and time origin explicit. Match expected pixel state and final timing before compositing. A browser screenshot of a visually similar but differently timed state is not a verified substitute for a frame-bound plate.

## 8. Inspect, encode and verify

Use an internal render-and-review loop before expanding a scene to all brand variants:

1. Render exact native frames at the initial state, a meaningful intermediate state and the complete held state using the actual shipping scene data and look profile.
2. Add samples at every label/value change, motion extreme, text-mask risk and relevant data event. Inspect each full frame; use a contact sheet only to compare hierarchy and progression.
3. Inspect every complete outgoing/incoming boundary window and any loop seam. Check both the semantic relationship and the visible motion. Fix clipped type, incorrect values, missing fonts, false word combinations and unfinished settlements before full encoding.
4. Encode with the approved timeline and settings. Probe the actual output for dimensions, frame count/rate, duration, codec, audio layout and the required loudness/peak properties. Decode final frames to confirm that the inspected design survived finishing and encoding.
5. Bind review records to the actual source/profile/movie hashes and exact frames. Keep warnings, below-target scores and unverified perception checks visible. A probe or contact sheet cannot independently certify beauty, timing comprehension, listening quality or factual truth.

Recheck each brand's delivered output, including its distinct font metrics and motion personality. A shared implementation may be reusable; one brand's approved frame is not evidence that a second brand's longer title, heavier texture or faster move passes.

## 9. Sources and retained notices

The user authorized the following official skill-pack repositories linked by `iart-ai/motion-skills`. Their current root licences were inspected before these original-wording adaptations:

| Repository and pinned commit | Inspected craft sources | Retained notice |
| --- | --- | --- |
| `iart-ai/kinetic-typography-skills` — `2b79c81230c6647a344844f9ed53b6fa07f3f1f9` | `skills/kinetic-typography/SKILL.md`; `references/reveal-recipes.md` beneath that skill | [MIT notice](../../../third_party/licenses/iart-kinetic-typography-skills-LICENSE.txt) |
| `iart-ai/data-animation-skills` — `6570c0c4fbc9daa8d7ac1f1163a890352344206b` | `skills/chart-animation/references/data-pipeline.md`; `skills/animated-infographic/SKILL.md` | [MIT notice](../../../third_party/licenses/iart-data-animation-skills-LICENSE.txt) |
| `iart-ai/motion-design-skills` — `b85e50c4cef5ff17aa2187a10d49d2dae9226c74` | `skills/animation-principles/references/easing-curves.md`; `skills/shot-composition/references/camera-and-grids.md`; `skills/motion-background/SKILL.md` | [MIT notice](../../../third_party/licenses/iart-motion-design-skills-LICENSE.txt) |

The named umbrella repository's local `tools/verify/` sources additionally inform the frozen-frame/contact-sheet/probe sequence. Its separate adoption record is in `SOURCE_NOTES.md`. No upstream source code, branded presets, example assets, installers or required dependencies are copied here. Existing project rules take priority over illustrative upstream defaults, including automatic gap filling, universal bounce, generic fonts and fixed margin examples.
