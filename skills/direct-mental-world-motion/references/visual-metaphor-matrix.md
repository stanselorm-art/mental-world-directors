# Turning a sentence into physical evidence

Start with the thought the audience should be able to repeat after the shot.
Choose a relationship that can change in front of them. The background sets
the world's physical rule, the midground shows a force acting, and the
foreground makes the consequence legible. A fourth optical plane does not
invent a fourth semantic layer. Keep the causal order in
[directing-core.md](directing-core.md) and the actual script timings.

This is an original English adaptation of the idea-generation and variation
method in `references/08-creative-remix-engine.md` and the staging mechanisms
in `references/05-typography-and-modules.md` and
`references/09-v2-physical-craft-and-seams.md` from
`99phx/documentary-collage-motion`, commit
`c2c32f4f26680fad736008cfea066403c24473c7`. Copyright (c) 2026 Paul Dantas.
The MIT notice is retained at `third_party/documentary-collage-motion/LICENSE`.

## Matrix

Select an action because it explains the line. In a factual film, distinguish
the original source from any illustrative construction. Keep source details
in the evidence ledger and credits. Exact text and chart data stay editable.

| Idea in the narration | Shortcut to avoid | A constructed image and its revealing action | What to check in the frame |
|---|---|---|---|
| Nobody noticed the exception | A floating question mark | A sorting comb skims a row of identical punched tickets. One off-centre hole lets a mark in the brand accent slip through. In documentary mode, an authorized crowd cutout may instead reveal one overlooked detail as the other planes recede. | The exceptional mark is small but still visible before the reveal. The change of emphasis does not invent a person's conduct. |
| The proposal was rejected | A generic cross over the screen | A drawing folds along its own construction lines, gathers into paper and passes between the bin's rear wall and front lip. Alternatively, an impression appears only where a descending stamp touches a proof. | The paper disappears through the opening, or stamp face and impression coincide. No detached debris or premature verdict. |
| Several years elapsed | A time caption over an empty field | A ledger stays registered to the same two binding holes while worn pages turn. A narrow window catches only the supplied years on a vertical wheel. | No invented intermediate dates. The final year settles in the window long enough to read. |
| A local system became a network | A decorative rotating globe | A thread leaves one puncture in a route sheet. Each new junction catches it, pulling a second sheet into register with the first. | Every line ends at its intended pin, and a geographic claim uses verified coordinates or a clearly labelled schematic. |
| A flaw remained hidden | A blinking secrecy label | Lift the top layer of a mechanism: two independent channels converge on one undersized opening. Or let a registered tracing travel across an authorized photograph until a missing connection becomes apparent. | Original and tracing share a reference point. The bottleneck explains the narrated failure without implying unverified causality. |
| An ordinary object became famous | A slow push into a still | Match the object at full scale, then withdraw until the surrounding museum frame and a small word-timed plaque become visible. A second version reveals repeated references in different, authorized publications. | The object is unchanged at the match. The plaque is readable and an invented gallery is not described as a real exhibition. |
| A metric missed the cost | A glowing dashboard panel | A stamp advances a tally wheel while rejected slips fall into a second tray. Move the camera just far enough to reveal the tray growing heavier. | The viewer sees why the count and the outcome differ. Decorative ticks are not fabricated measurements. |
| Trust depended on a handoff | A stock handshake | A seal crosses the seam between receipt and parcel. The two halves separate, travel on independent planes and meet again only at delivery. | The seal is the same size and orientation at transfer; the receiver has a real contact surface. |
| Growth made the system less resilient | An arrow climbing a chart | Add distinct paths one by one until they all pass through a single narrow bridge. Close the bridge; the waiting mass accumulates on the correct side. | New lanes do not imply independent crossings. A later alternative actually bypasses the blocked span. |
| The evidence changed the answer | An unexplained colour flash | Keep a translucent calculation aligned to its original total. Slide a previously omitted sheet under it so the missing column and corrected result occupy the same physical grid. | Preserve the two source periods, units and correction note. The result is supplied and verified, never guessed by the animation. |

## Choose a physical setting in the asset plan

For each counted shot record one primary archetype, a concrete visible action,
the required clean background, moving mechanism, foreground object/copy,
occlusion and atmosphere, plus all original and derivative image IDs. Add all
required sources to `image_plan.json` before acquiring them. Do not count a
texture swap, a different camera angle or a repeated hero alone as a new
archetype. Distinct settings still inherit the same company profile.

| Asset-plan key | Physical staging | Separate pieces to plan |
|---|---|---|
| `street_diorama` | Street or architectural cross-section | Skyline and facade, intervening street activity, sharply isolated subject, near-lens crossing and its contact shadow. |
| `desk_flat_lay` | Top-down work surface | Ground, registered sheets, moving tool, its impression or line, corner occlusion and directional shadow. |
| `investigation_wall` | Investigation board or map wall | Backing, individually sourced clippings, anchors, drawn thread segments and the item that receives the final focus. |
| `gallery_wall` | Gallery reveal | Real opening, image with sufficient zoom resolution, mat and frame, shadow, wall and independently timed plaque. |
| `mechanism_cutaway` | A system viewed inside its casing | Cover, interior channel, obstruction, moving unit, receiving plane and a clear consequence. |
| `living_archive` | Bound records, patents or documents under magnification | Verified or clearly invented pages, binding, enlarged registered crop, lens rim and separate glare. |
| `sculptural_radar` | Sculptural field or signal ground | Brand base, physical relief, calibrated marks or expanding rings, connected tags and a foreground object that responds. |

A street may be drawn as architecture alone. In default `mental_world`, use
inanimate objects, typography and symbolic action throughout. Only an explicitly
selected documentary project can use the additional permitted subjects under
[style-modes.md](style-modes.md). A showpiece never grants new subject rights.

## Between-project variety

Compare the next film against **the user's actual immediately preceding film**
when its production records are available. Choose a different finish preset or
a genuinely different hybrid, at least **two distinct new scene archetypes**,
and at least **two distinct new showpiece executions**. A repeated rip counts
once. A different company palette, brand, tempo, crop or date on the same
recipe is not a new finish. With an era split, keep the ordered changes of
material; consecutive identical finishes collapse to one. An altered cut date
alone earns nothing. Check that the changed combination has a script reason.

Use only the project records you already have permission to inspect. Keep
`film_id` stable across a film's brand proofs, delivery ratios and alternative
asset-source runs. Those are editions of one direction, not a series of
separate commissions. If the previous project is unavailable, record the
comparison as unverified. Never choose an unrelated creator's film or manufacture
a reference to produce a passing result.

### Reproducible planning check

Keep a sidecar with schema `documentary-collage-staging/1` alongside each
actual scene. Its other fields are a nonblank `film_id`, `scene` (local path),
`scene_sha256` (digest of the exact authored JSON bytes), and `shots`. Each
ordered entry in `shots` has exactly `shot_id`, `archetype` from the table and
`action`, the specific relationship the viewer should see. For example:

```json
{"shot_id":"S08","archetype":"street_diorama","action":"Three rider units leave the market stalls and separate into distinct lanes."}
```

Do not invent a spare row to reach a target. Record every actual shot once,
in order, and rerun after any scene edit. The following command expects these
real sidecars, both complete scene trees, and the corresponding validated look
profiles. Run it from the motion skill directory:

```bash
python scripts/collage_variety.py work/current/staging.json \
  --previous work/previous/staging.json --out work/current/variety.json
```

The checker compiles the actual scenes, reads the profile finish sequences,
collects the four showpiece mechanisms from real transition records, and
reports the differences with source identities and actual cut frames. It
rejects stale scene bytes and mismatched shot lists. It returns 0 only for
`meets_planning_rule`, 1 for absent history, same-film editions or insufficient
variation, and 2 for invalid input. Omit `--previous` when no prior records
exist. Choose a new output path to preserve a previous check.

The labels remain directorial declarations. Inspect whether the pictures
really change on screen. A passing comparison cannot override the shot-count
formula, one distinct proposition per counted shot, six transition meanings,
continuous ownership, reading holds or any review gate.
