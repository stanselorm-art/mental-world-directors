# The six transition meanings

The user's list contains two items named dissolve. Preserve both operations while giving the foreground-specific one the implementation identifier `foreground_match_cut`. This avoids treating unlike operations as the same effect.

| ID | Implementation | Meaning and test |
|---|---|---|
| fade | Animate the outgoing whole composition toward a shared field; introduce the next composition from that field. Objects may keep moving during disappearance. | A break, close or reset. Check that the interval feels intentional and does not create an accidental blank frame. |
| dissolve | Crossfade the complete animated compositions with designed overlap of form/light/texture. | Continuity or transformation. Check double exposure, type collisions and whether an anchor survives the overlap. |
| foreground_match_cut | Match and cut/transfer a foreground object or word into the next foreground. Match silhouette, placement, direction, scale, material or semantic role intentionally; coordinate background/midground changes. | Analogy, identity or consequence. Check the before/after foregrounds and explain what carries meaning across the boundary. |
| wipe | Replace the whole shot behind a moving boundary, possibly motivated by a scene surface. | Directional progression, contrast or comparison. Check complete replacement and coherent edge motion. |
| iris | Close/open an aperture around a selected focal point; it may resemble camera blades or another world-compatible aperture. | Focus, concealment, entry or revelation. Check anchor placement and the object revealed after reopening. |
| passing | Animate objects belonging to the incoming scene across the outgoing scene; those objects occlude/reveal and assemble the next scene. | Entering a new system or following an object. The incoming elements must remain recognizable as parts of the new scene, not an unrelated decorative mask. |

## Boundary record

For every one of the N−1 adjacent boundaries record: from/to shot; transition ID; exact cut frame and transition start/end frames; semantic cause; continuity anchor; outgoing and incoming position, scale, rotation, axis and velocity; owner of each moving element/occluder/aperture; motion direction and easing; overlap; narration/music relationship; protected copy interval; final revealed state. Use the machine-readable contract in `shot-uniqueness-and-continuity.md` and link it to the actual timeline.

Design the pair together. Carry an outgoing silhouette, moving edge, object or eye position into a genuinely different incoming arrangement. An object may become a support, aperture, foreground symbol or mechanism part when the script motivates the change. Preserve motion direction and speed or author an intentional acceleration, settle, reversal, concealment or cut. An unexplained jump in position, size, camera axis or velocity is a defect even when a transition component runs without error. A match cut may be immediate; a longer dissolve is not automatically smoother.

The total timeline remains fixed. If two clips overlap, count overlap once. A fade-in within a shot does not create another shot. A sustained word over several genuinely different compositions is allowed; each shot still needs a real editorial boundary and a distinct visual proposition, arrangement and meaningful action or relationship. Do not count camera keyframes, crop variants, text/number swaps or layer appearances as new shots.

Use a different duration for a major scene transition than for a matched insert when the message needs it. Choose effect and speed from narrative logic. Avoid a universal transition duration, mandatory beat cutting, alternating effects for variety alone or making all six appear merely as a demo checklist.

At dense formula counts, use stable eye position, shared material/color and protected foreground text to preserve comprehension. Maintain genuinely different designs, not merely distinguishable shot IDs. Redistribute distinct visual ideas through the script and redesign repetitions without changing the approved formula or narration timing. Raise a count conflict only if a concrete infeasibility remains after that work.

Protected global headlines do not protect labels embedded in the scene. A mask can combine fragments of two correct labels into a false word or phrase. Inspect every frame of a risky label handoff; replace a whole baseline together, change reveal direction or protect the relevant text group. Choose the remedy for the actual composition, not a universal wipe direction. Ordinary intentional clipping is not automatically a defect. Keep numerical reveals synchronized to spoken cues, including incoming pre-roll. See `causal-contact-and-copy.md`.

## Keep the operation visible after trimming

For `passing`, record the incoming element's actual global motion interval and visible interval. Their intersection with the final boundary window must contain visible movement; a move completed entirely in render handles does not execute the transition the viewer sees. Intervals that only touch have no overlap. Keep the incoming element visible as part of the new composition after the handoff. Check the final encoded window, not only an untrimmed source clip or a keyframe graph.

For `foreground_match_cut`, annotate a consistent material point on the actual final frames immediately before and at the cut. Run `quality_triage.py` with the evidence-bound observations in `quality-triage.md`; it flags a two-dimensional screen-position jump greater than 10% of the native frame width. This warning threshold is not a tolerance for the existing exact declared handoff state and does not permit smaller unexplained jumps. Preserve the exact position/velocity gate, then inspect the whole visible handoff. The helper cannot identify the hero for the reviewer or turn missing observations into approval.

## Inspect every actual handoff

Create a boundary review record for every adjacent pair. Review a rendered window spanning outgoing action, transition and incoming settlement, through playback when available and frame samples before, within and after the handoff. Include enough intermediate frames to expose speed discontinuities and flashes; three isolated snapshots or a center-frame contact sheet cannot establish fluid motion. Check both sides at normal viewing speed when possible and inspect difficult frames closely. Record the actual evidence file/hash, time/frame window, review method, observations and fixes. If playback was unavailable, identify the sampled-frame coverage and leave pacing/listening claims unverified.

Check transition semantics, anchor continuity, occluder ownership, layer depth, blank flashes, exposure changes, motion direction/speed, eye path and readable copy. Crossfades must not create competing double text. Passing elements must visibly become part of the next shot. After changing a shot, recheck its incoming and outgoing boundaries. Run the final shot-design evidence gate and report its structural result separately from the visual review.

## Physical collage executions

The techniques below are adapted in original English from
`99phx/documentary-collage-motion`, commit
`c2c32f4f26680fad736008cfea066403c24473c7`, especially
`references/03-transitions-catalog.md` and
`references/09-v2-physical-craft-and-seams.md`. The original MIT notice,
copyright 2026 Paul Dantas, is retained in
`third_party/documentary-collage-motion/LICENSE`. The implementations use this
system's existing frame clock, native compositor, source hashes and brand
profile. They do not add another transition meaning or require a hosted app.

Keep the meaning and the execution as separate fields. A `wipe` explains a
directional replacement; `torn_paper_rip` describes how that replacement is
performed. A literal `cut` is accepted only as an authoring alias for the
existing `foreground_match_cut` operation. A visually abrupt cut still needs
the appropriate foreground relationship and existing continuity evidence.

### Speed and blur across a cut

For a non-flash hard cut, accelerate the outgoing view along its declared
screen-space vector using `ANTICIPATE_EXIT_IN`. Over approximately 0.20–0.25
seconds, let intentional blur increase from zero toward a
delivery-scaled 14 px. The incoming view arrives moving in the same direction
and decelerates with `EXPO_OUT_SNAP`; reduce its blur to zero over approximately
0.24–0.26 seconds. The reading hold starts after that settlement.

Record both vectors in the boundary, in one normalized coordinate system.
Reject a zero vector, a non-finite component, a mismatched direction or a
missing half of the seam. Do not infer direction merely because both entries
use the word “whip.” Execution distances, blur and projected geometry use
native pixels. The existing ledger handoff uses normalized viewport `x`/`y`
and widths/heights per second for `vx`/`vy`; `scale_rate` is a ratio per second
and `omega` is degrees per second. Convert per-frame derivatives using the
exact rational frame rate. The existing pose/velocity continuity test remains
independent of this seam declaration.

The dry exception is a one-word flash card cut on its authored spoken cue.
Record the word and actual cue frame; an arbitrary dry cut is not exempt merely
because the sequence contains some typography. Three blank paper frames before
a climax word belong inside the approved shot plan, with an explicit purpose.
They do not create extra counted shots or change narration duration.

Intentional blur is a transition treatment. It does not replace
the renderer's temporal motion blur or establish that exposure geometry was
measured. Record both operations and keep their scopes separate. At a boundary
with a physical foreground transfer, move the actual registered anchor with
the same evaluated geometry used by the image, including its pivot and X/Y
tilt. An affine approximation of a tilted plane can jump even when its centre
matches numerically.

For example, this native transition record fits a 30-fps boundary at frame 90.
The complete scene must supply the named adjacent shots and its usual profile,
layers and source assets. In the separate Shot Design ledger, the same
semantic field is named `operation`, with the usual cause, anchor, handoff and
copy records retained.

```json
{
  "id": "B03",
  "from": "S03",
  "to": "S04",
  "type": "cut",
  "start_frame": 83,
  "cut_frame": 90,
  "end_frame": 98,
  "execution": {
    "name": "z_rotation_sweep",
    "parameters": {"degrees": 38}
  },
  "seam": {
    "kind": "speed_blur",
    "outgoing_vector": [1, 0],
    "incoming_vector": [1, 0],
    "outgoing_seconds": 0.22,
    "incoming_seconds": 0.25
  }
}
```

Only use supported parameter names. A misspelled setting is rejected rather
than recorded as if it influenced the rendered image. Source layers used by
an execution are ordinary inventoried scene layers, so their actual images,
fonts and profile-derived materials remain part of the render fingerprint.

### Four showpieces

| Execution | Existing operation | What must be visible | Failure to reject |
| --- | --- | --- | --- |
| `torn_paper_rip` | `wipe` | Two jagged halves of the preceding delivered frame separate, exposing the incoming world. | A blank paper substitute, an altered first frame, double grading, missing copy or an empty reveal. |
| `portal_flythrough` | `iris` | The camera enters a real aperture while the world inside counter-scales into the incoming scene. | A scale snap, a filled “hole,” or a mismatched focal anchor. |
| `silhouette_lens_wipe` | `passing` | An incoming-world object crosses the full lens, covers the cut and exits into its own scene. | Transparent cut pixels, a detached decorative mask, or disappearing ownership. |
| `z_rotation_sweep` | `dissolve` or `foreground_match_cut` | Opposed rotations and scale/blur changes carry the eye between compositions. | Uncovered corners, mismatched direction or unexplained anchor drift. |

**Torn paper.** Capture the exact final delivered raster of shot N, including
the finishing already applied to it. At the first incoming output frame, the
unsplit image must match that raster byte for byte. No fibre, shadow, tint or
additional grade may alter that first image. From the next advancing pose,
reveal fibres along complementary deckled edges. Start from a separation near
±560 px and rotation near ±12°, scaled to the delivery geometry, over roughly
0.44 seconds. These are starting parameters, not a universal speed signature.

The incoming world already exists underneath the tear. Begin its first hero
entrance about 0.08 seconds into the reveal, with the exact frame recorded.
Inspect what becomes visible through the first opening. Preserve readable
copy in an explicitly supported persistent plane, or author its genuine
reading interval outside the moving snapshot. Do not silently print the same
headline twice or discard a protected disclosure to make the tear work.

Snapshot evaluation must work when seeking directly to a transition frame.
It must not depend on a previous mutable render call. Keep the snapshot hash,
source output frame and the relevant scene/profile/asset fingerprints. When
posterized cadence is active, the prior delivered frame means its actual held
finished raster, not an unshown smooth source frame. Do not run already
finished snapshot pixels through the master grade again.

**Portal.** Use the actual hollow aperture and its focal position. The source's
camera expansion near 1 → 5.8× is a useful starting action; derive the nested
counter-transform from the incoming world's real target matrix. If the camera
scale is `C` and the nested world scale is `N`, their product must equal the
required effective scale at the handoff. For example, `5.8 × 0.25 = 1.45`,
which cannot claim to land at 1.42. Calculate the required counter-scale rather
than copying inconsistent source numbers. Check projected positions as well
as the scalar product, including rotation, pivot and camera translation.

**Silhouette.** The occluder is a real layer owned by the incoming shot. Its
rendered alpha must cover every viewport pixel at the cut, including the
corners. A large bounding box or an authored `opaque` label is not that proof:
holes and feathered edges can still expose the outgoing scene. The trajectory
must visibly cross the delivered boundary and continue out the opposite side.
Keep the same object recognizable in the incoming composition afterward.

**Z sweep.** Begin from outgoing 0 → −38° and incoming +38° → 0, then resolve
scale and movement through the profile and shot design. The source's extra
160 px around a plate is only a starting allowance. Compute the actual
required coverage from frame aspect ratio, angle, scale, translation and
perspective, and inspect all four rendered corners at the strongest pose.
Enlarging the canvas while leaving the image unchanged does not add coverage.

### Secondary executions and their real inputs

| Execution | Existing operation | Required mechanism and evidence |
| --- | --- | --- |
| `rack_focus_punch_in` | `foreground_match_cut` | A focal push, coordinated outgoing/incoming focus and a matched speed seam; inspect the actual focus anchor. |
| `match_zoom_out` | `foreground_match_cut` | The outgoing picture becomes an image plane inside an incoming real frame; preserve its position and image identity. |
| `exponential_zoom_dive` | `foreground_match_cut` | A steep forward camera scale around the chosen anchor, with matched incoming geometry and sufficient image coverage. |
| `crumple_toss` | `wipe` | Discrete paper states follow a physical throw through a real occluder window: back of container, object, then front of container. |
| `torn_paper_expand` | `wipe` | A growing deckled reveal surface; its edge moves continuously and completes the replacement. |
| `burnt_edge_reveal` | `wipe` | An irregular moving reveal with distinct soot/char/clean regions, using profile-derived material colours. |
| `brush_reveal` | `wipe` | A moving brush path expands the actual reveal mask; the path and painted edge agree. |
| `page_flip` | `wipe` | A pivoted projective paper plane turns over the incoming view with a coherent shadow and back face. |
| `match_position_dissolve` | `dissolve` | Register the selected eyes, head or object landmarks within ±2 native pixels; retain the actual landmark coordinates. |
| `anchor_locked_montage` | `foreground_match_cut` | Distinct registered background sources change around one fixed hero; every source and update tick is recorded. |
| `match_object_transfer` | `foreground_match_cut` | The same supported material/object handoff uses the registered projective transform on both sides. |
| `halftone_print_in` | `dissolve` | Three separate dot/ink acquisition phases lead to the clean incoming view, rather than an ordinary opacity fade. |
| `hard_beat_cut` | `foreground_match_cut` | A spoken-word-aligned dry cut with exactly three authored blank paper frames before the climax. |

A framed zoom needs a real frame and its opening. A crumple toss needs the
container's back/front surfaces and opening. A background montage needs
distinct source images. Missing inputs are errors; selecting one of these
names must not silently render an ordinary dissolve.

For anchor-locked montage, support the six-frame fixed cadence and a separately
authored accelerating cadence near 0.38 → 0.22 seconds. These are different
schedules at 30 fps. Record the selected schedule and exact frame ticks rather
than claiming both describe the same timing. Lock the hero's visible pose,
scale and material throughout the sequence; background substitutions should
explain a changing context, not disguise repeated shot design. Put a shutter
click on each actual background update.

### Evidence and delivery

The Shot Design record contains the existing operation, the selected execution
and parameters, actual source IDs, shared seam vector where applicable,
ownership, cut frame and outgoing/incoming states. Structural validation checks
that these records are coherent. Pixel tests and final-film evidence establish
their narrower measured properties; neither automatically grants artistic
acceptance.

Compile the scene with `Renderer`, then use
`compositor.collage_transitions.resolved_execution(compiled_transition)` to
obtain the execution and seam fields for its corresponding ledger boundary.
This records actual resolved defaults, scales, source-layer references and
update ticks; it does not create a review. Include the scene's `width` and
`height` in the ledger, because native-pixel container geometry needs those
dimensions for validation. Link actual asset and final diagnostic hashes
separately. Do not hand-copy guessed resolved values into the ledger.

Extract a four-frame strip across every showpiece from the final encoded film,
including a view immediately before the handoff, its critical cut pose and the
incoming settlement. Retain each shot's start/middle/end strip as well. Inspect
additional native frames when a four-frame strip could conceal a transient
gap, partial word, alpha hole or direction reversal. After any repair, rebuild
the affected output and evidence hashes and inspect both neighbouring seams.

The optional HTML route uses the same native frame evaluation and exports its
editable scene, assets and frame-indexed plates. It does not use a second,
unverified animation implementation. Actual browser execution and continuous
playback remain separately reported checks when that runtime is available.

For a complete physical composition, `export_native_plate.py` accepts
`schema: documentary-native-plate/1`, `kind: scene`, and the complete
`mental-world-compositor/1` scene in `spec`. Put the single local profile path
in the outer `look_profile` field and omit a second profile from `spec`. The
outer `fps` must equal the scene's exact FPS. `start_frame` and `end_frame`
are an actual global half-open interval inside that scene; `canvas_size` cannot
resize a finished-scene export. Use bounded passes of no more than 60 seconds
when exporting longer compositions, retaining the original global frame IDs.

```bash
python scripts/export_native_plate.py scene-plate.json --out plates/scene
python scripts/export_native_plate.py scene-plate.json --out plates/scene --resume
```

The result is an **opaque finished composition stored as RGBA**, with grade,
grain, physical transitions and exposure already applied. Place it at native
size and do not grade, blur or animate it again. This mode does not claim a
transparent multi-layer group. The existing isolated component/layer modes
retain their separate alpha and finishing contracts. The local viewer exposes
`await window.renderFrame(globalFrame)` and has no network dependency. Its
manifest distinguishes exported-frame parity from an actually executed browser
review.
