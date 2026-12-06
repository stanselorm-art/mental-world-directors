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
