# Unique shots and continuous handoffs

Use this contract before allocating shots and again before delivery. It supplements the existing timing, choreography, brand and artistic checks; it does not replace them. Keep the approved formula, measured narration, FPS and master duration. Redesign weak shots to meet the count rather than counting camera moves, asset entrances or repeated views as additional shots.

## Contents

- What qualifies as another shot
- Continuity belongs to every boundary
- Manifest and units: shot and boundary records
- Optional collage execution and seam records
- Final evidence contract
- Run the gates

## What qualifies as another shot

Every counted shot needs a distinct visible proposition, spatial arrangement and meaningful action or changed relationship. Describe the physical or graphic relationship the viewer understands: a coin fills a vessel; a coin tips a lever; a coin bridges a gulf. These can share the coin, the mental world, typography and brand materials while providing three different compositions and explanations.

The same five gates from another camera angle are still the same tableau. A close-up of the same lens containing the same car is still the same tableau. A new number, sentence, crop, zoom, palette or asset filename does not make either example another shot. Keep useful alternate views as movement inside a shot, or redesign the subsequent shot's visible proposition and arrangement. A recurring object can move between genuinely different compositions; a recurring logo or material is not itself duplication.

Define stable identities before choosing camera poses. `tableau_key` identifies a visual design, not a shot number. `subject_roles` names the recurring subjects by consistent roles; do not rename a coin “gold disc” in order to evade comparison. `spatial_structure` describes the subject relationships and staging before cosmetic camera variations. Do not manufacture uniqueness by paraphrasing this field, renaming keys or splitting one setup into multiple motif groups.

Review each shot against the entire preceding film. Group related designs with `motif_group` and retain every earlier member in `same_motif_prior`. Record concrete comparisons against the closest earlier composition and the immediately preceding shot; add other comparisons when a duplicate risk needs explanation. This keeps the global audit complete without demanding a paragraph for every possible pair. If a same-motif group contains several close variants, inspect those variants explicitly, not only the nearest timestamp.

For each comparison, answer:

- **Composition delta:** What arrangement, focal hierarchy or object relationship is visibly different?
- **Action or relationship delta:** What new behavior, causal mechanism or relationship does the shot reveal?
- **Meaning delta:** What new information, evidence, consequence or perspective does this composition contribute to the script? A continuing thesis is allowed; merely substituting its label is insufficient.

The checker rejects repeated canonical tableau keys and exact normalized subject/spatial signatures against all earlier shots. It ignores camera, copy, color and filename changes as evidence of uniqueness. It does not understand paraphrases or inspect images. Therefore a new declared signature is necessary evidence to review, not proof of a new-looking composition.

## Continuity belongs to every boundary

Write exactly `N−1` ordered boundary records. Each must connect the actual adjacent shot IDs at their shared master-frame boundary and identify the script's reason for the transition. Choose from the existing six operations: `fade`, `dissolve`, `foreground_match_cut`, `wipe`, `iris`, `passing`. Use each operation according to `transition-grammar.md`; no rotating effect schedule or universal duration is required.

Define a concrete handoff anchor: an object for a foreground transfer, an edge for a wipe, an aperture for an iris, or the shared field for a fade. A dissolve can use a field or a tracked object. At the handoff frame, the outgoing and incoming anchor representations must agree in position, scale, rotation, opacity and their first rates of change. If two objects must begin elsewhere, author their approach to a shared handoff state or conceal the reset with a motivated field/edge/aperture. Do not hide a visible snap behind an `intentional` or `approved` flag.

This is a contract for the anchor, not a claim that every object in both scenes must follow the same trajectory. A concealed scene change can have new staging. A foreground match cut can change surroundings instantly while carrying the matched form and motion into a distinct composition.

An **instantaneous match cut still has a nonzero surrounding handoff/review window**. Its `cut_frame` remains instantaneous. The window records the lead-in, handoff and resulting view; it does not add a dissolve, overlap duration or extra runtime. Windows live inside the fixed master timeline and overlap time is counted once. The validator requires a sample frame before and after each window.

For `passing`, the moving occluder must belong to the incoming shot, have an explained role in its composition, and persist after the transition. A decorative mask that immediately disappears is not passing.

Protect copy for its complete reading interval. Put global read intervals in `read_holds`. For every hold intersecting a transition window, specify either a persistent overlay or a genuinely matched transfer with an implementation description. Alternatively end the hold before the transition or begin it after the transition. Do not falsely shorten a declared hold while the narration still requires the text. The choreography/readability check and actual visual review remain responsible for sufficient reading time and settled typography.

## Manifest and units

Use schema **`mental-world-shot-design/1`**. Prefer one canonical direction JSON containing the timing/choreography fields and the added design fields below, and pass that same file to both validators. This makes shot IDs and frame ranges a single source of truth. Both checks must pass; this checker alone does not recompute the approved formula.

If separate ledgers are necessary, compare their ordered `(id, start_frame, end_frame)` sequences, FPS and `total_frames` for exact agreement before the plan gate. Record the result, paths and hashes in the production audit. Include the separate timing/choreography ledgers among final `evidence.sources`; bind this evidence-bearing design manifest through `plan_sha256` to avoid hashing its own evidence. Do not accept matching counts as proof of matching timelines or invent a second timeline to pass the design gate.

| Field | Contract |
|---|---|
| `schema` | Literal `mental-world-shot-design/1`. Old ledgers fail closed. |
| `fps` | Positive number or rational string, for example `30` or `"30000/1001"`. |
| `total_frames` | Positive integer length of the fixed master timeline. |
| `expected_shots` | Integer copied from the approved measured-duration/BPM calculation. Pass the same count with `--expected-shots`. |
| `shots` | Ordered, contiguous, nonoverlapping shot intervals covering `[0, total_frames)`. Unique `id` values. |
| `read_holds` | Array of unique `{id, text, start_frame, end_frame}` records. Use `[]` when there is no held copy. |
| `boundaries` | Exactly one ordered record per adjacent shot pair. Unique boundary IDs. |
| `evidence` | Required at the final gate; excluded from the canonical plan digest. |

The shot-design fields in this contract use **zero-based global master-frame indices**: shot bounds, `action` landmarks, `read_holds`, boundary windows/handoffs and review evidence. Intervals are **half-open**: `[start_frame, end_frame)`. Global frame `f` starts at `f / fps` seconds. Do not silently substitute rounded timestamps, shot-local values or the next decoded keyframe for these fields.

When the same JSON also contains choreography fields, preserve their distinct units from `choreography-schema.md`: `events`, `copy`, `word_cues` and individual shot `hold` intervals use **shot-local** frames; shot bounds and settlement-group holds remain global. Convert explicitly with `global_frame = shot.start_frame + local_frame`. A shot-design `action.contact_frame` is global even when a corresponding choreography event is local. Both validators must receive the same shot timeline without relabeling one coordinate system as the other.

Anchor `x` and `y` are normalized viewport coordinates in `[0, 1]` at the handoff, with the origin at top left. `vx` and `vy` are viewport widths/heights per **second**, not per frame. `scale` is the anchor's size relative to a fixed reference size, positive and using the same reference on both sides; `scale_rate` is that ratio per second. `rotation` is degrees and `omega` is degrees per second. `opacity` lies in `[0, 1]`. The `1e-9` equality tolerance handles numerical representation only; it is not a universal perceptual threshold or a guarantee of smooth motion.

### Shot record

```json
{
  "id": "S02",
  "start_frame": 30,
  "end_frame": 60,
  "script_unit": "Prices become relative to the resources behind them.",
  "design": {
    "tableau_key": "coin-leverage-beam",
    "motif_group": "levers",
    "subject_roles": ["coin", "balance beam", "counterweight"],
    "spatial_structure": "A small coin and a large counterweight occupy opposite ends of a diagonal beam.",
    "focal_hierarchy": "Coin first, tipping beam second, counterweight third.",
    "dominant_action": "The small coin tips the large counterweight through unequal leverage.",
    "meaning": "A purchase changes significance when the resources behind it change.",
    "layer_roles": {
      "background": "The enduring archive makes wealth feel accumulated and institutional.",
      "midground": "The lever is the local economic mechanism through which value acts.",
      "foreground": "The coin's visible effect embodies the sentence's claim."
    }
  },
  "audit": {
    "scope": "all_prior_shots",
    "compared_through": "S01",
    "closest_prior": "S01",
    "same_motif_prior": [],
    "comparisons": [{
      "prior": "S01",
      "composition_delta": "A vertical stack inside a vessel becomes two opposed masses on a diagonal beam.",
      "action_or_relationship_delta": "Accumulation becomes leverage as the coin displaces the counterweight.",
      "meaning_delta": "The explanation advances from time required to accumulate wealth to wealth's effect on purchasing power."
    }]
  }
}
```

For the first shot, use `compared_through: null`, `closest_prior: null`, `same_motif_prior: []` and `comparisons: []`. Later shots must name a genuine nearest relative among all earlier shots and list all earlier members of their stable motif group. Comparisons may contain extra relevant earlier IDs, but no repeated, future or unknown IDs. The existing shot specification's brand/camera/material fields can remain alongside these design fields.

### Boundary record

```json
{
  "id": "B01", "from": "S01", "to": "S02",
  "start_frame": 26, "cut_frame": 30, "end_frame": 34,
  "operation": "foreground_match_cut",
  "semantic_cause": "The same unit of value acquires a different role.",
  "motion_path": "The coin continues right through the cut as the vessel gives way to the lever.",
  "handoff": {
    "frame": 30, "kind": "object", "owner": "shared",
    "outgoing_anchor": "The coin's circular rim leaving the vessel",
    "incoming_anchor": "The same rim arriving on the lever",
    "out_state": {"x": 0.5, "y": 0.5, "scale": 0.18, "vx": 0.1, "vy": 0, "scale_rate": 0, "rotation": 0, "omega": 0, "opacity": 1},
    "in_state":  {"x": 0.5, "y": 0.5, "scale": 0.18, "vx": 0.1, "vy": 0, "scale_rate": 0, "rotation": 0, "omega": 0, "opacity": 1}
  },
  "protected_copy": [{
    "id": "rate",
    "strategy": "persistent_overlay",
    "implementation": "Keep the rate on a settled foreground type plane above the changing mechanical layers."
  }]
}
```

`owner` is `from`, `to` or `shared`, using the actual shot ID for the first two. For passing, require `owner` equal to the incoming ID, a concrete `incoming_role`, and `persists_until_frame` strictly after `end_frame` and no later than that shot's end. `protected_copy` must exactly cover the IDs of read holds intersecting this window; use an empty array when there are none.

## Optional collage execution and seam records

The authoring schema is `schemas/mental-world-shot-design.schema.json`. Existing
`mental-world-shot-design/1` ledgers remain valid without collage fields. A
boundary can add `execution: {"name":"z_rotation_sweep","parameters":{"degrees":38}}`; explicitly
supplied execution and seam records are strict. A renderer may resolve defaults
before writing the ledger, but it must record the values it actually used.
The six semantic operations, equal handoff states, copy protection and all-prior
shot comparisons above still apply.

| Execution | Allowed operation |
| --- | --- |
| `torn_paper_rip` | `wipe` |
| `portal_flythrough` | `iris` |
| `silhouette_lens_wipe` | `passing` |
| `z_rotation_sweep` | `dissolve`, `foreground_match_cut` |
| `rack_focus_punch_in` | `foreground_match_cut` |
| `match_zoom_out` | `foreground_match_cut` |
| `exponential_zoom_dive` | `foreground_match_cut` |
| `crumple_toss` | `wipe` |
| `torn_paper_expand` | `wipe` |
| `burnt_edge_reveal` | `wipe` |
| `brush_reveal` | `wipe` |
| `page_flip` | `wipe` |
| `match_position_dissolve` | `dissolve` |
| `anchor_locked_montage` | `foreground_match_cut` |
| `match_object_transfer` | `foreground_match_cut` |
| `halftone_print_in` | `dissolve` |
| `hard_beat_cut` | `foreground_match_cut` |

Literal `operation: "cut"` is accepted only with a named execution whose allowed
operation is `foreground_match_cut`. The validator normalizes it locally; it
does not rewrite the manifest or change its hash. `cut` is not a seventh meaning.
Every collage execution needs a nonempty lead-in and settlement window. New
execution metadata never excuses a position, scale, velocity, angular velocity,
opacity or held-copy discontinuity.

### A shared speed-blur vector

Every non-flash collage cut requires a `speed_blur` seam. Continuous wipe, iris,
passing and dissolve executions use their own physical handoff and do not take
this cut-only seam. Both vectors use delivered-master pixel coordinates, right
for positive x and down for positive y. They must be finite, nonzero and have the
same normalized direction to absolute tolerance `1e-9`; magnitudes may differ.
There is no implicit outgoing-local versus incoming-local coordinate conversion.

```json
{
  "kind": "speed_blur",
  "coordinate_space": "master_pixels",
  "outgoing_vector": [160, 80],
  "incoming_vector": [80, 40],
  "outgoing_seconds": 0.22,
  "incoming_seconds": 0.25,
  "blur_px": 37.333333333333336,
  "distance_px": 307.2,
  "outgoing_easing": "ANTICIPATE_EXIT_IN",
  "incoming_easing": "EXPO_OUT_SNAP"
}
```

This 1920-pixel-wide example scales the reference 14-pixel blur from a 720-pixel
master. Outgoing duration must be 0.20–0.25 seconds and incoming duration
0.24–0.26 seconds. Each must fit its side of the authored transition window at
the ledger FPS. Blur and optional distance are strictly positive. The two easing
names are fixed for this seam; optional resolved `outgoing_unit`/`incoming_unit`
must equal the normalized authored vectors. Numeric declarations establish a
consistent plan, not proof of visible blur or continuity in the encoded film.

### A real dry word cut

Only `hard_beat_cut` can declare a dry seam, for example
`{"kind":"dry","word":"WHY","syllable_frame":120}` at global cut 120.
The incoming shot must contain exactly one visible `copy` entry starting at local
frame 0 with that single word, and exactly one matching `word_cues` entry starting
there. Their local end frames must be positive and within the shot. A missing
copy/cue, a multiword caption, a cue on another frame or an unsupported exception
flag fails. In the scene, `parameters.word_layer` names the actual incoming text
layer. The renderer enforces the three-frame brand-paper breath preceding the
cut; normal choreography/readability gates still govern the word's hold.
These records describe authored speech timing; only actual alignment/listening
evidence establishes whether the recorded syllable really lands there.

### Geometry, sources and observations

Use `compositor.collage_transitions.resolved_execution(compiled_transition)`
to obtain the public execution and seam records after scene preparation. It
returns resolved parameters and no private motion state, observations or review
decisions. Scene inputs may omit supported defaults; ledgers must contain the
required resolved fields in the authoring schema. New parameter keys are checked
against that execution's vocabulary rather than silently ignored.

Portal ledgers record `portal_start_scale`, `portal_end_scale`,
`inner_start_scale`, `inner_end_scale` and `incoming_start_scale`. The incoming
world is already camera-projected. Its viewport takeover scale must be exactly
1, and both outer-times-inner products must equal that target; the portal must
grow. A declared matched-position landmark is within two delivered-master
pixels. Neither calculation is an image-analysis result. The renderer also
measures actual projected geometry and mask/plate coverage; inspect the final
frames for the artistic result.

Secondary executions record `source_layers` as unique `{shot_id, layer_id}`
pairs for the actual named inputs. Rack-focus and zoom-out records include the
matched path and projected scale ratio; zoom-out also records the enclosing
frame and picture bounds. Match-position records include both projected
landmarks and their distance. The validator checks this arithmetic and which
linked shots the references identify. Resolving real image identity, aperture
alpha and projected geometry remains the renderer's responsibility.

A crumple ledger additionally includes the actual root `width` and `height`,
distinct `container_back_layer`/`occluder_layer`, an `opening_box` above the
`landing_box`, all five fold states, the toss endpoint and the descending
`container_entry_frame`. The gate recomputes the declared parabola, verifies that
it enters the opening and fits the window, and checks the ball scale against the
master diagonal. The renderer checks real back/front alpha and occlusion.
Montage records preserve every supplied background ID, cumulative frame ticks
and intervals; there is no maximum image count. The transition window must fit
all supplied states. Halftone records identify its three separate coarse,
registered and fine print phases, followed by the ordinary incoming world.
These additions do not turn source geometry into artistic acceptance.

Optional `execution.sources` lists concrete
`{"shot_id","layer_id","path","sha256"}` records. The shot must be one of
the linked pair, each shot/layer identity unique, and each hash lowercase
SHA-256. At final validation every declared source path/hash must also occur in
the independently verified `evidence.sources` inventory. Layer-name declarations
alone are not proof that a particular source appeared on screen.

A boundary review may add `execution_evidence` with exactly `name`,
`scope: "renderer_diagnostics"` and `record`. The record is a real file artifact
with `path`, `sha256` and the current `render_sha256`; the execution name must
match that boundary. This binds retained renderer measurements to the reviewed
movie. It does not replace before/handoff/after samples, actual observations,
the unchanged review decision, continuous playback or listening. The gate
continues to report `visual_quality: "not_certified"`.

These execution and seam rules adapt the MIT-licensed transition and physical
craft references in `documentary-collage-motion` at
`c2c32f4f26680fad736008cfea066403c24473c7`, Copyright (c) 2026 Paul Dantas.
The full notice is retained in `third_party/documentary-collage-motion/LICENSE`;
the exact source paths and adaptation scope are recorded in `SOURCE_NOTES.md`.

## Final evidence contract

Collect evidence from the **actual final movie**, after narration, transitions, overlays and grading are present. Source-only stills or previews from an earlier export cannot stand in for the final film. Relative artifact paths resolve from the manifest's directory. Every artifact record needs its existing file's lowercase SHA-256 and path; all sample and clip records also need the movie's `render_sha256`.

`evidence` contains:

- `reviewer`: the person/agent and actual inspection method. Do not imply human playback if only programmatic frame sampling was possible.
- `sources`: nonempty `{path, sha256}` records for the actual renderer entry point, scene components, separate timing/design ledgers, assets and audio used in this export. Include enough of the dependency set to invalidate a changed film, not one convenient unchanged file. Duplicate source paths are rejected. **Exclude the evidence-bearing manifest itself**: bind that file's plan through `plan_sha256` only, avoiding a circular hash of its own evidence. Separate ledger files can be source artifacts.
- `render`: `{path, sha256, plan_sha256, sources_sha256}`. Compute `plan_sha256` with `plan_digest(manifest)` and `sources_sha256` with `sources_digest(evidence.sources)` from the validator module. These are canonical JSON digests, not the SHA of a pretty-printed JSON file. Editing the plan or source inventory requires a new evidence binding and a rechecked export.
- `extraction`: `{method, command, render_sha256, frame_basis}`. Record the actual extraction procedure/command and set `frame_basis` to `zero_based_decoded_master_frame`. Log exact frame selection, not only coarse `-ss` timestamps. If using a non-FFmpeg extractor, document its equivalent decoded-frame indexing. These provenance fields are declarations to verify, not automatic proof that an image came from the claimed frame.
- `shot_reviews`: exactly one record per shot, specified below.
- `boundary_reviews`: exactly one record per boundary, specified below.

A shot review has `id`, `scope`, `observation`, `comparison_observation`, `key_frame`, and `samples`. `samples` is an array of `{path, sha256, render_sha256, frame}` objects inside the shot's interval. Include at least three distinct action states, or all frames if the shot has fewer than three frames. Select the representative `key_frame` from those samples. The comparison observation must describe what the actual images show relative to the declared closest/prior designs; inspect a full-film contact sheet as well. Reusing one key-frame evidence file/hash across different shot IDs is rejected, but different file hashes do not prove visual difference.

A boundary review has `id`, `scope`, `observation`, `copy_observation` and `samples`. Samples must include **exactly located phases**: `start_frame - 1`, `handoff.frame`, and `end_frame`. Additional samples inside this inclusive range are allowed and required when a complex transition needs them. State whether the anchor visibly carries through, whether the new composition is distinct, and whether copy remains settled and readable. Inspect the object positions, trajectory, speed/scale changes, occlusion, light/material continuity and accidental empty or double-exposed frames.

Both review types require `decision: "pass"`, `"fail"` or `"unverified"` for the **stated review scope**. The final gate rejects failed, unverified and missing decisions. Never change a failed decision to pass without resolving the visible defect and inspecting the revised render. A pass declaration is not independent proof of its truth.

Both review types use `scope: "sampled_frames"` or `scope: "playback"`. A playback claim additionally needs a `clip` artifact with `path`, `sha256`, `render_sha256`, `start_frame`, `end_frame` covering the entire reviewed interval. A full-film file can be the clip if its recorded range covers the interval. Keep the actual observations and review scope honest: the validator checks the file and declared coverage, not whether a person or agent actually watched it. Sampled before/during/after images cannot exclude a snap between samples; increase sampling or inspect playback and report the remaining limit.

File hashes verify bytes and stale-evidence links. They do **not** prove extraction, rendering provenance, scene uniqueness or beauty. No pixel, perceptual-hash, embedding or image-similarity detector is implemented. If using such tools separately, treat their results as triage to inspect and redesign; no universal similarity threshold establishes artistic acceptance.

## Run the gates

After the existing timing calculation, use its exact approved integer result in every invocation below. The illustrative `99` must be replaced when the measured narration/BPM result differs.

```bash
python3 scripts/validate_shot_design.py direction/Shot_Design.json --stage plan --expected-shots 99
python3 scripts/validate_shot_design.py direction/Shot_Design.json --stage final --expected-shots 99
python3 -B -m unittest discover -s tests -p 'test_shot_design.py' -v
```

The command emits JSON and exits `0` for a structurally valid stage or `1` for invalid data/evidence. Run the existing choreography and timing checks on the same timeline. At `plan`, no images have been certified. At `final`, `scope` remains `declared_design_and_evidence_integrity`, `visual_quality` remains `not_certified`, and `recorded_review_scopes` discloses sampled/playback claims. `declared_all_prior_pairs` is the count of prior pairs addressed by the declared audit and equality checks; it is **not a count of inspected image pairs**.

A plan gate pass permits rendering a motion proof. A final gate pass permits considering the evidence package; delivery still requires actual artistic inspection and the existing production QA. Redesign duplicated tableaux or broken handoffs, rerender affected sequences, and regenerate/review the affected evidence. There is no duplicate-waiver flag. Do not mark an old film corrected merely because its ledger now contains more descriptions.
