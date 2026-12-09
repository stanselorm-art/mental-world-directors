# Physical entrances and sustained movement

## Contents

1. Author a physical action.
2. Choose an entrance.
3. Name the easing curve.
4. Keep life after settlement.
5. Build depth and paper joints.
6. Export and verify the actual motion.

Motion principles are adapted in original English from Paul Dantas's
`99phx/documentary-collage-motion`, commit
`c2c32f4f26680fad736008cfea066403c24473c7`, especially
`references/01-motion-and-easing.md`,
`references/09-v2-physical-craft-and-seams.md`, the skill and directing rules.
The original MIT notice is retained in
`third_party/documentary-collage-motion/LICENSE`. The implementation belongs to
this repository's exact frame clock, brand profile and scene contracts.

## 1. Author a physical action

Choose the action because it explains the shot. A parcel can fall onto its
receipt, a hand can draw the only usable route, and a stamp can expose a flawed
definition of completion. The preset must make the relationship clearer. Do not
apply a succession of bounces to otherwise identical cards.

Read the active `look_profile.json` before selecting motion. Its archetypes,
speed, spatial overshoot, material and sound settings control the personality.
The preset supplies a physical mechanism and initial timing; it supplies no
company palette, font or soundtrack. Keep the existing background, midground,
foreground and atmosphere. A camera push on one flattened image is insufficient.

Use global master frames for the start, contact, settlement and end. Keep
entrance motion separate from the reading interval and any outgoing handoff.
Reserve the full existing reading budget after required copy settles. A brand
speed preference cannot shift an approved word cue, cut or sound contact.

The native scene's optional `physical_motion` record belongs to the layer that
performs the action. Its `preset`, `start_frame`, `settle_frame` and explicit
parameters resolve to a reproducible frame evaluator. Use `contact_frame` when
the action has a distinct contact event. Residual motion carries its own kind
and end frame. Keep a deliberate hold's reason in the source record before the
render; do not write a justification merely to clear a warning afterwards.

Evaluate each pose directly from global frame, frame rate, geometry, profile
and seed. Do not accumulate position from the previously rendered frame, use a
wall-clock timer, or advance a mutable texture counter. Direct late-frame
seeking, backward seeking, chunked rendering and parallel rendering must agree.

## 2. Choose an entrance

These are physical design references at the source's 720 × 1280 canvas, not
fixed delivery coordinates. Scale distance, perspective and blur to the actual
frame and object. Recompose for the 16:9 master; do not inherit a vertical crop.
Record the resolved delivery-pixel values and all event frames.

The start, contact and settle fields are inclusive instants; the shot's
`end_frame` is exclusive. The resolved `_physical_motion` record keeps the
actual polynomial or Bézier curve, profile speed warp, rebound allowance,
residual extent and any sheet hashes. For a hand path, provide exactly one
polyline in `parameters.points` or connected SVG path in `parameters.path`,
the normalized `parameters.nib: [u, v]`, and an integer `hand_size: [w, h]`.
The shared arc-length approximation uses 64 segments per curved SVG segment.
Split disconnected pen lifts into separate timed strokes.

| Preset | Physical action and initial reference | Sound relationship |
| --- | --- | --- |
| `rise_snap` | Rise from approximately 480 px below the target while rotation changes from 10° to −2° and scale from 1.12 to 1.0; start near 0.30 seconds with a steep ease-out. | A restrained whoosh begins two frames before peak speed. Author enough pre-roll; a film-start clamp must be recorded explicitly. |
| `heavy_drop` | Fall from approximately 760 px above the target over 0.28 seconds with acceleration; rebound about 22 px, rise for roughly 0.08 seconds and settle over roughly 0.12 seconds. | Put the layered impact on actual contact. The camera shake begins there and lasts exactly three frames. |
| `perspective_toss` | Use actual X/Y plane rotation: Y about 56–65°, X about 24°, Z −18° toward −4°, scale 1.44 toward 1.0 and perspective near 1050 px over roughly 0.36 seconds. | A paper swoosh follows the plane's approach and stops before the reading hold. |
| `mask_reveal` | Reveal a physical surface horizontally or vertically with a moving mask over roughly 0.34 seconds. An optional brush edge must advance with the reveal. | A brush or marker sound spans the active reveal. |
| `hand_follow_path` | Derive both the visible stroke length and the pen nib position from the same path progress. Put any wrist wobble around the nib or joint, never between the nib and stroke. | Pen scratch runs for the actual stroke interval. |
| `stopmotion_bg_swap` | Switch among four distinct registered sheets every roughly 0.36–0.44 seconds while foreground motion continues smoothly. | Put a restrained paper rustle at each actual sheet-change frame. |
| `stamp_pop` | Become visible immediately, then settle from scale near 1.7 to 1.0 over roughly 0.24–0.42 seconds. Bound the rebound by the profile's overshoot allowance. | The stamp slam coincides with the first actual contact/impression. |

The heavy-drop shake uses delivery-scaled offsets derived from the source's
8–14 px range. It is a brief camera response, not a second permanent movement
or a reason to shake protected typography. Include it in visible-geometry and
safe-area checks. Settled objects remain attached to the surface they strike.

Perspective toss must change actual projected corners and the visible plane,
including its pivot. Scaling an upright rectangle does not implement X/Y
rotation. Keep associated alpha through resampling so transparent borders do
not produce dark or bright fringes. A plane approaching edge-on may legitimately
become thin; numerical instability or a large opaque rectangle is a defect.

For a drawn route, use one canonical path, one length/progress calculation and
one nib anchor. Render the stroke only up to that anchor. A hand can rotate
around its nib while its wrist moves, but the line must not run ahead of the
point. Test the beginning, curved middle and last visible point. Exact words
remain native type; handwriting treatment must not invent documentary text.

Register all four background sheets as source assets, including their hashes.
They must actually differ. Swapping filenames that contain identical pixels is
not stop-motion texture. The sheet index is a function of master frame and the
recorded schedule, so resuming cannot choose a different paper.

Do not use a plain opacity fade as the default entrance. The semantic `fade`
transition remains available for pause, closure and reset; an entrance and a
boundary have different jobs.

## 3. Name the easing curve

Keep the original easing library and add these explicit names. A ledger can
then identify the curve without an ambiguous phrase such as “fast ease.”

| Name | Curve | Typical interval and purpose |
| --- | --- | --- |
| `EXPO_OUT_SNAP` | cubic Bézier `(0.12, 0.88, 0.16, 1.00)` | 0.35–0.75 seconds for a brisk approach with readable settlement. |
| `WHIP_BELL_INOUT` | `(0.76, 0.00, 0.24, 1.00)` | 0.50–0.90 seconds for a motivated pan or seam. |
| `ANTICIPATE_EXIT_IN` | `(0.70, 0.00, 0.90, 0.20)` | 0.20–0.30 seconds accelerating into an outgoing cut. |
| `BACK_OVERSHOOT_POP` | `(0.18, 1.28, 0.32, 1.00)` | 0.24–0.42 seconds for a stamp or keyword, with profile-limited spatial rebound. |
| `SMOOTH_PAN_SINE` | `(0.42, 0.00, 0.18, 1.00)` | 1.1–1.8 seconds for a slow discovery or roll. |
| `NEVER_DEAD_DRIFT` | Linear | The remaining shot interval when velocity should continue into its join. |

A named physical curve must survive profile binding. Ordinary legacy keyframes
retain their existing profile behaviour; a resolved physical preset must not be
silently rewritten to an unrelated generic curve. Keep opacity, numeric values,
path progress and mask coverage bounded even when spatial movement overshoots.

## 4. Keep life after settlement

Give the shot a restrained continuation after its entrance. Choose a slow push
toward scale 1.06, a pull-out, a lateral drift near 16 px, a micro-rotation near
0.6°, or an explanatory expanding ring. Resolve the magnitude through the brand
motion profile and the actual frame dimensions. The continuation should preserve
the focal anchor and leave the information stable enough to read.

The final 40% of a shot must contain meaningful motion unless the source records
a deliberate dramatic hold and its reason. Animated film grain is required
finishing, but it does not count as moving the subject or camera. A silent hold
on an important consequence can be deliberate; a frozen entrance followed by
several seconds of inactivity needs revision.

Treat a residual camera move as ambient choreography. It may continue through
a reading hold, provided the words remain readable. Do not rename an unfinished
reveal or explanatory action “ambient” to evade settlement requirements. The
existing 2–4-second meaningful-state-change rule also remains in force; a tiny
perpetual wobble does not supply new information.

Use `quality_triage.py` on the actual delivery to inspect the last-40% movement
and longer inactive intervals. It distinguishes exact repeated pixels from a
grain-resistant structural-motion proxy. These measurements create warnings,
not an automatic aesthetic verdict. Preserve the source-chain verification and
measurement limits in the report.

## 5. Build depth and paper joints

The source's four-plane speeds are 1.0, 1.35, 1.8 and 3–4. They cannot all be
copied as camera parallax: normalizing its midground to 1.0 makes the background
approximately 0.741, outside this system's fixed 0.3–0.6 range.

Keep compliant camera-induced ratios: background around 0.45, midground 1.0
and hero/foreground within 1.6–2.5. Model a faster foreground object crossing the
lens as a separate authored local move, with an explicit trajectory and roughly
16–20 delivery-scaled pixels of intentional blur where appropriate. Record both
the camera ratio and that local crossing. A local occluder speed does not change
the fixed parallax rule or exempt the transition from incoming ownership.

For a paper puppet, retain independently controllable head, torso, arm and prop
assets with pivots at their visible joints. A rotation around the transparent
image centre usually disconnects the anatomy. Use small 4–8° joint movements or
two explicitly registered pose states, and check all source variants on their
checkerboards. A fictional puppet must remain labelled fictional; do not invent
a real person's unsupported gesture.

Hands and objects may use a gentle idle rotation near ±3° or vertical movement
near ±6 px over 1.2–1.8 seconds. The profile chooses the restraint and cadence.
Never apply idle float to headlines. Keep a held prop attached to the same
joint transform as the hand; a floating label is not a substitute for puppetry.

## 6. Export and verify the actual motion

The native compositor is the shared motion implementation. The local HTML plate
route exports that same native evaluation as frame-indexed RGBA imagery and an
explicit readiness contract. It does not claim an independently authored browser
physics engine. Preserve editable scene/specification, image sources, exact
fonts, profile and their hashes alongside the plate.

The plate specification can provide `canvas_size`; its `spec` contains the
layer's physical fields. Source image paths resolve relative to the profile
directory. These exported motion plates already contain native exposure
sampling: do not apply the entrance or temporal blur a second time in HTML.
The event record retains the profile's sound identity and exact frame cues;
sound synthesis and mixing consume that record separately.

Verify random-access and sequential frames, actual projected bounds, contact
timing, the three-frame shake, the nib/stroke registration and each sheet swap.
Check the largest rotation and scale against safe areas and uncovered corners.
Test transparent edges over both light and dark surfaces. Review the entrance,
settled pose, residual interval and outgoing boundary in the actual film.

A captured still establishes a pose; it does not establish playback timing or
sound quality. Keep those review scopes distinct, preserve the nine-category
rubric and leave unperformed inspection unverified.
