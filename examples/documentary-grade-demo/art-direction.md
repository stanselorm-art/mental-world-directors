# Northline: original paper-workshop direction

This demo is a fictional, authored Northline case study. Its statements about seven desks, a missing note and a shared record are part of that teaching scenario, not claims about an actual business. The identity below is supplied by the demo author. No result from the brand engine, source catalogue or client approval is fabricated.

## Identity and physical world

| Role | Authored choice |
| --- | --- |
| Ink | `#192c35` — dark workshop/archive space and legible internal marks. |
| Paper | `#ece2d0` — the explicit message, records and lit structural surfaces. |
| Brass | `#d6a15f` — direction, emphasis, useful connections and mechanical contact. |
| Slate | `#78969c` — support structures, workstations and intermediate information. |
| Display type | Exact bundled **MW Demo Serif Bold**, with no substitution. |
| Supporting type | Exact bundled **MW Demo Sans**, available for supporting material. |
| Material world | A sculptural paper workshop/archive: layered card, folded records, brass guide paths, warm grazing light and drifting paper dust. |

The font files retain the repository's historical DejaVu filenames. Their internal family names are MW Demo Sans/Serif, and they are documented Latin subsets. The builder copies the existing binaries and their DejaVu licence notice; it does not download fonts or pretend these demonstration fonts are an absent client's brand fonts.

Every frame preserves the three-layer method. The background gives organizational pressure or clarity a physical paper space. The midground exposes the information mechanism: restraint, routes, handoffs, a blocked line or shared connections. The foreground has one explicit object relationship and sparse exact narration words. Dust and animated luminance-weighted grain provide atmosphere rather than a second message. The consciousness terms are an artistic interpretation, not a claim that these images reliably alter a viewer's subconscious.

## Twelve authored propositions

The shot count comes from the separately measured narration and approved formula at 140 BPM. The actual bundled performance is 14.515 seconds; the 24 FPS picture covers it with 349 frames and twelve authored shots. `demo_art.py` rejects a different count/grid rather than silently generating more scenes or changing the formula. Reauthor the art/timing together for a changed performance.

| Shot | Picture and relationship | Copy and distinction |
| --- | --- | --- |
| S01 | A giant cropped clock meets a diagonal restraint. The open left field establishes the initial delay. | `delay`; macro scale and an offscreen circle, not a small centred icon. |
| S02 | An exploded assembly spreads along a diagonal shaft; a large lower-left gear separates from the smaller receding parts. | `system`; the hidden cause becomes visible as a materially different spatial arrangement. |
| S03 | A low, wide isometric intake workshop receives orders from an oblique loading strip. | `Northline`; broad architecture below the brand name, with cards moving toward its opening. |
| S04 | Seven countable desk islands form a zigzag; the independent paper packet travels above them. | `seven desks`; two words and a large-scale packet contrast with the small repeated desks. The count is authored fictional scenario data. |
| S05 | The route reaches a tall workshop destination at the right; the arriving packet enters the receiving opening. | `workshop`; a tall endpoint and diagonally advancing route replace S03's wide intake view. |
| S06 | A large folder moves away from its stack and reveals a real transparent note-shaped aperture. | `missing`; the absence is visible in the object construction. |
| S07 | A parcel physically meets the fixed stop gate. The broad conveyor and object hold in their blocked state. | `line`; the stop is shown by contact and the narration, without inventing a late highlight for the earlier word “stopped.” |
| S08 | Several handoff cards converge toward a stable portrait-format record. | `replaced`; one record remains fixed while the old process is compressed. |
| S09 | The same record now serves separate stations through outward connections, opening the composition. | `shared record`; the record is matched across the cut, while its system, topology, copy placement and purpose change. |
| S10 | A broad short folded arrow crosses the old tall zigzag route. | `Fewer`; one low direct route replaces the many bends. |
| S11 | A large stamp presses a paper record; the visible imprint follows contact and the stamp lifts into a settled state. | `ownership`; pressure has a visible consequence. |
| S12 | A working route carries a packet into an open paper portal, leaving a clear destination through the final hold. | `moving`; the final state develops the reopened mechanism rather than repeating the initial clock or workshop tableau. |

S08–S09 intentionally reuse the record **as a continuity object**. They do not claim that a new filename, camera angle or text swap creates a new shot. Their distinct proposition is many handoffs converging into one source versus that source serving a shared system. Review both full compositions and the complete film, including nonadjacent shots; the written distinction alone cannot certify visual uniqueness.

The manifest groups actual relatives together: S01/S02 are `mechanical-system`; S03/S05 are `workshop-architecture`; S04/S06/S08/S09 are `paper-information`; S07/S10/S12 are `transport-path`; S11 is `marking-mechanism`. These shared families make the gate compare related prior compositions, especially S05 against S03 and S09 against S08. Unique filenames and the more specific hero motif names do not remove that comparison.

## Actual local construction and editability

`demo_art.py` constructs fresh paper surfaces, masks, shadows, folded forms, relief edges, mechanisms and separate moving props with Pillow/NumPy. Asset drawing uses two-times spatial sampling, then associated-alpha reduction for clean transparent edges. Each image plane remains a local PNG; the generator is the editable geometry/material source. It does not claim to recover editable 3D meshes from the PNGs.

The caller supplies `build_art(out, plan, words, motion_skill=...)` with the measured normalized plan and the actual word timing records. The result has `scene`, `shot_records`, `boundary_records`, `assets` and `style_frame_indices`; the builder also writes `art-provenance.json`. The orchestrator owns complete shot-design/choreography manifests and checks. Art code does not relabel a failed gate or manufacture a review pass.

Every shot's main hero is an actual **1920×1080 RGBA image plane**, with stable layer ID `hero_S01` through `hero_S12`. `art-provenance.json` records the source path, motif, source size, primary outline bounds, alpha bounds and anchor. Bounds use `[left, top, right, bottom]` in the source canvas. `bbox` describes the authored primary outline before relief depth and cast shadows; a deliberate cropped clock can extend outside the image. `alpha_bbox` is measured from the actual saved PNG and includes relief, antialiasing and shadows. Do not confuse either the transparent image rectangle or a soft shadow with the visible material contact surface.

Optional Tier A substitutes locally rendered original 3D hero plates into these same source canvases and transformations. The background, explanatory mechanisms, type, atmosphere, timing and audio remain independently controlled. S08/S09 require identical record outline, placement and lighting at the match cut. The source metadata must identify what was actually rendered; a 3D plate substitution is not proof of a full volumetric camera move, nor proof that Blender was executed when it was unavailable.

## Depth, action and contact

Camera focal length is 1200. Background, midground and foreground depths are 1800, 0 and −600, yielding projection factors **0.4 : 1 : 2** for camera translation. Initial layer scale/position compensates those factors so the authored source geometry lands at its intended screen position. Each shot records its actual camera and layer keys. Quiet parallax can continue during reading; it is not counted as a new narrative event or used to disguise a frozen mechanism.

Major local actions use eased curves and settle before the outgoing transition. The packet in S07 reaches the fixed gate's real left edge before it stops. The S11 stamp reaches the paper before the imprint appears. The S05 arrival and S12 final packet move independently of their architecture. Contact/settlement declarations include actual global frame positions and must be checked in the rendered sequence, including motion-blur subframes.

The scene uses **three temporal samples** per output frame at a half-frame shutter before finishing. The final stack applies the neutral numeric brand grade, subtle linear-light bloom/halation, a 12% vignette, seeded animated luminance-weighted grain and mild delivery sharpening. Numeric-grade ΔE76 is guarded at 6 for the four supplied colours. A neutral grade has zero numeric-patch drift; spatial shading, texture, vignette and the final encode still need inspection. All chosen settings appear in the scene and renderer evidence rather than being inferred from an attractive thumbnail.

## Narration words and readable time

The exact script's synthetic word times come from the actual bundled local speech performance. They are labelled `synthetic_timing`, not ASR confidence, human narration or inferred listening. The displayed keyword is often present before its spoken stress, then receives its underline within **±2 frames** of the actual word start. Source token/index, normalization and frame difference are retained. Editorial case/punctuation changes do not change which spoken word supplied the cue.

Read holds use at least `ceil((0.25 + 0.3 × word_count) × 24)` full frames. The first partly averaged entrance frame is excluded. The short S04 two-word hold has 21 full frames; short S06 and S07 use one word. Late “handoffs” is not flashed for a few frames: S08 uses the earlier aligned “replaced.” S08's read hold ends before the match-cut evidence window; S09's read hold begins after it, although the actual image visibility is retained separately. The generator fails if an authored cue or hold cannot fit; it never pads the measured narration or weakens the formula.

## Six handoff operations and evidence

The authored sequence includes all six existing transition meanings: iris, dissolve, wipe, passing, fade and a foreground match cut. Each record retains semantic cause, actual movement and a handoff state. The matched record's position/scale/rotation/velocity is calculated with the selected companion's real projection code and checked for equality at the cut. The passing edge belongs to the incoming workshop jamb, which crosses the frame and settles at the right edge by frame 118, then remains visible through the shot. Its 130-pixel width completes the reveal while its layer centre holds at x=1865; it never disappears offscreen and re-enters. It is not an unrelated generic wipe plate with a passing label.

For fade/dissolve/iris/wipe, handoff states describe the actual concealing field, closed aperture or reveal edge, not a fictional matched object. Coordinates are viewport-normalized and velocities are per second. The iris closure uses a full-frame matte reference with zero visible aperture coverage; the positive scale reference is not a claim of a nonzero open radius at closure. The instantaneous record match remains instantaneous in the renderer; its ledger review window exists to inspect before/at/after frames and does not add duration.

The initial full-resolution style samples are global frames 18, 135 and 260, rendered through the same final stack. They test macro crop/material quality, destination composition and shared-record hierarchy before the full film render. Inspect them and record observations; the generator's initial status is unreviewed. Review every final shot and every complete transition window from the actual encoded movie before making uniqueness, continuity, pacing or final-quality claims. Audio needs its own listening report. The complete self-score belongs in the final review, with any unverified craft or tool route stated honestly.
