# Eight native collage scene recipes

A scene recipe expands to **separate editable planes**. The camera projects
each child; alpha, texture, focus, timing and z-order still belong to the
individual source. Use these recipes inside the
[documentary component system](documentary-components.md), alongside the
[eight single-plane graphics](collage-graphics.md). They are not extra
transition meanings, additional counted shots or independent brand themes.

## Authoring and source identity

An ordinary shot's `layers` may include this entry:

```json
{
  "kind": "collage_scene",
  "id": "archive",
  "recipe": "text_behind_subject",
  "parameters": {
    "background": "split/background.png",
    "subject": "split/foreground.png",
    "text": "ORIGIN",
    "font_size": 112,
    "text_y": 0.43,
    "color_role": "ink"
  },
  "rig": {
    "keyframes": [
      {"frame": 48, "dx": -8, "scale": 1, "rotation": -1},
      {"frame": 87, "dx": 8, "scale": 1.04, "rotation": 0}
    ]
  }
}
```

The ID must be unique inside the shot and cannot contain `::`. The compiler
expands this example to `archive::background`, `archive::title` and
`archive::subject` in that order. **Address real children** in transitions,
protected copy and evidence. Referencing the unrendered parent as a transfer
anchor is an error. Include the other required storytelling layers, including
atmosphere, in an actual film scene. An isolated plate's invisible schema
helpers do not satisfy a film's staging requirements.

All timing is on the original global frame grid. Use a validated local
`look_profile.json`. Enable `collage_typography` when building profiles for
recipes that print words. The [brand guide](brand-look-system.md) describes
font selection and substitution. Use palette roles, never a brand-name branch,
font filename or hex value in a recipe. A source with no words can still
carry text or people inside the photograph: check its actual rights and
factual identity before using it.

The optional **rig** accepts only `dx`, `dy` in master pixels, `rotation` in
degrees, a positive uniform `scale`, and `keyframes` with strictly increasing
global `frame` values. It rotates and scales around the master centre, then
translates the result. Each child retains the camera's depth projection,
individual pivot and any page tilt. Parent shear, X/Y tilt and parent opacity
are rejected. Applying a shared opacity independently to every child would
darken overlaps incorrectly. If a composited group must dissolve, apply
opacity once to its finished isolated **alpha group** over the intended
background, or author a real transition around the complete composition.

An image parameter is either a local path or a source object with exactly one
of `path` and `image_sequence`. Accepted optional fields are `fit`
(`contain`, `cover`, `stretch`), `mask`, `cutout_ready`, `preset_material`,
`pregrade_policy` and `pregrade_reason`. A carried treatment requires
`preserve_existing` and a nonempty reason. Do not strip embedded PNG grade
receipts. Audited silhouette and window inputs must already have their own
alpha, not a substitute mask. Normal scene paths are relative to the scene;
native plate sources are relative to the **profile directory**. See
[cutout preparation](collage-cutout-studio.md) and
[tactile props and moving sequences](tactile-props-and-sequences.md).

Example moving subject pair, with both manifests from the same extraction:

```json
{
  "kind": "collage_scene",
  "id": "witness",
  "recipe": "text_behind_subject",
  "parameters": {
    "background": {
      "image_sequence": {"manifest":"roto/background.sequence.json","start_frame":48,"outside":"error"},
      "fit": "contain"
    },
    "subject": {
      "image_sequence": {"manifest":"roto/foreground.sequence.json","start_frame":48,"outside":"error"},
      "fit": "contain"
    },
    "text": "SIGNAL",
    "text_y": 0.42
  }
}
```

The compiler checks original identity, foreground/background track pairing,
time base, trim, frame count, dimensions, alignment, profile and chapter.
Every member is checked, including later frames. The selected source changes
only on an actual source tick. The camera and shutter still use fractional
master times. Choose `outside:"hold"` only when a held endpoint is intended.

## Parameters and physical checks

The fields below are the complete per-recipe parameter sets. Unknown keys
are rejected. Names following `::` are the actual child suffixes.

### Four-plane diorama — `four_plane_diorama`

Provide `background`, `midground`, `hero` and `occluder`. The last three
are real cutouts. Optional `crossing_seconds` is 1.2–1.5, default 1.3;
leave room for the entire crossing. Child suffixes are the four field names.

The authoring action weights are 1, 1.35, 1.8 and 3.5. The corresponding
camera-depth factors are 0.45, 1, 1.8 and 2.3. The near silhouette obtains
its remaining speed from local offscreen travel and carries a lens blur
of 18 pixels at a 720-pixel short edge, scaled to the master. The independent
movement does not break the shared foreground-to-midground camera limit.
Check the full sweep for accidental subject duplication and exposed edges.

### Type behind the subject — `text_behind_subject`

Required: `subject` and exact `text`. Optional: `background`, positive
integer `font_size`, `color_role` (default `ink`), and `text_y` as a fraction
of master height, 0.10–0.90, default 0.44. The `::title` plane uses
`condensed_impact_caps` for `subject_behind`. The foreground and background
use the same fit. Keep a still split in its original coordinates; a separately
trimmed subject needs preparation before use. A missing background means the
title and cutout are a transparent foreground assembly, not an opaque film.

Review the actual mask against every important letter. A technically valid
alpha edge says nothing about the recognizability of the hidden word.

### Wrapped text — `wrapped_text_ribbon`

Supply a real `subject` cutout and exact single-line `text`. Optional:
`font_size`, `band_y` (0.24–0.76 of master height; default 0.60) and
`travel_fraction` (0.05–0.75 of strip width; default 0.24). The physical order
is `::back`, `::subject`, `::front`, `::lettering`. The darker rear and
lighter front faces use profile paper with opposed cylindrical curves.
The headline-sans ink slides inside the front band's per-column mask. Excess
vertical ink fails; recompose rather than clip the text. Check both side
joins, the occluded rear arc and the final readable hold.

### Hinged pages — `page_book_flip`

Supply a nonempty ordered `pages` image list and a final `cover` image.
`page_frames` is 3 or 4 (default 4); `cover_frames` is at least 3, default
approximately 0.38 seconds. Reserve at least one frame after settlement.
Each `::page-0`, `::page-1` and later leaf, then `::cover`, turns about
its own left-centre hinge from 0 to −175 degrees. The perspective transform,
reversed backside orientation and moving crease shade are evaluated inside
the shutter. A precisely edge-on zero-area leaf paints nothing. Page-turn
and cover-contact event records are authored sync targets, not mixed audio.

### Investigation board — `evidence_pinboard`

Supply exactly three `clippings`. This composition has three pin positions;
it imposes no limit on how many source images a project may acquire.
Optional `background` adds `::board`; optional `pin_role` defaults to
`primary_accent`. Select a contrasting brand accent or warning role when a
red investigative thread suits the actual brand. Preserve at least seven
frames. `::clipping-0` through `::clipping-2` have independent rotations.
Two `::string-N` strokes draw from pin to pin; `::pin-N` heads cover their
joins. Focus racks from the first clues to the final card. Check legibility
on the focused card rather than expecting defocused clippings to carry copy.

### Gallery reveal — `museum_polaroid_reveal`

Required: `picture`, literal `caption`, and `words` matching every visible
token with exact global half-open intervals. Optional: `variant` is
`museum` (default) or `polaroid`; `font_size` and `zoom_end_frame` may be
authored. The default zoom settles about 0.58 seconds after the shot begins.
Words must start at or after settlement and finish within the shot.

`::picture` and `::frame` share one withdrawal from the full picture into
a real transparent aperture. The instant-print variant has a deeper lower
mat. `::plaque` and `::caption` appear after withdrawal; the latter reveals
the actual words in editorial italic. This is an in-shot zoom. A match
across two counted shots additionally requires the registered transition
and cut review described in [transition grammar](transition-grammar.md).

```json
{
  "kind":"collage_scene", "id":"gallery",
  "recipe":"museum_polaroid_reveal",
  "parameters":{
    "picture":"print.png", "variant":"museum",
    "zoom_end_frame":18, "font_size":22, "caption":"First impression",
    "words":[
      {"text":"First","start_frame":20,"end_frame":29},
      {"text":"impression","start_frame":29,"end_frame":42}
    ]
  }
}
```

### Fold, throw and catch — `crumple_toss`

Supply `states` as four or five separate alpha sprite images, `back` and
`front` as matching master-size stills, and actual `opening_box` and
`landing_box` as integer master `[x,y,width,height]`. Use the measurements
from the tactile producer. The back must be solid under the opening, the
front transparent throughout the opening and opaque over the lower landing.
The intermediate `::state-N` planes switch discretely between `::back`
and `::front`. Their final projected support fits behind the lip.

Optional `fold_frames` is one increasing integer frame per state beginning
at the shot start, default roughly every 0.10 seconds. `land_frame` defaults
to 0.8 seconds after the last fold and must leave at least four flight frames.
`arc_height_px` is positive and defaults to 28% of master height. The
descending trajectory must intersect the opening. Inspect the flight and lip
on the **delivered** cadence; a tiny visible interval can otherwise fall
between retained source frames.

### Anchor-locked montage — `anchor_locked_montage`

Supply a still alpha `hero`, distinct still `backgrounds` and `cadence`.
Use `fixed_six_frames` for four or more six-frame intervals. Use
`accelerating` for six or more intervals: 0.38, 0.32, 0.28, 0.24, 0.22
seconds, then repeat 0.22 as needed. The cumulative rational times round
to the nearest master frame, ties upward. Every complete interval must fit.
These are different rhythms, not two descriptions of a six-frame clock.

Each `::background-N` jolts from 1.16 to 1 while `::reticle` rotates.
`::hero` stays at one registered pose. Animated cameras, shared rig keys,
camera impact shakes and duplicate backdrop bytes are rejected. These
in-shot switches do not increment the editorial shot count. The authored
shutter targets must be reconciled with actual retained picture updates.

## Tier A transparent groups and finished scenes

A standalone export keeps every source on the same global timeline starting
at zero. Use `spec.total_frames` to retain the full timing when exporting
only a subrange; otherwise the outer `end_frame` is the timeline end.
`spec.camera` is optional and `spec.subframes` is 3–5 (default 3).
The following complete local example creates its own analytical subject,
builds a profile from the bundled fictional kit and exports four real RGBA
frames. Run from the repository root into a new output directory.

```bash
python -B - <<'PY'
from pathlib import Path
import json, sys
from PIL import Image, ImageDraw
sys.path.insert(0, "skills/direct-mental-world-motion/scripts")
from build_look_profile import build_profile
from export_native_plate import export_plate
work = Path("outputs/collage-ribbon-study")
work.mkdir(parents=True)
kit = Path("examples/documentary-demo/brands/northvale/brand_kit.json")
build_profile(kit, output=work/"look_profile.json", project_bpm=100,
              collage_typography=True, look_preset="parchment_scrapbook",
              cadence="posterize_10")
subject = Image.new("RGBA", (320, 180))
ImageDraw.Draw(subject).ellipse((145, 26, 175, 164), fill=(222,134,54,255))
subject.save(work/"subject.png")
recipe = {"kind":"collage_scene", "id":"orbit", "recipe":"wrapped_text_ribbon",
          "parameters":{"subject":"subject.png", "text":"SEEN HERE", "font_size":12}}
plate = {"schema":"documentary-native-plate/1", "kind":"group",
         "look_profile":"look_profile.json", "fps":30, "seed":27,
         "start_frame":0, "end_frame":4,
         "spec":{"size":[320,180], "total_frames":60, "layers":[recipe]}}
(work/"plate.json").write_text(json.dumps(plate, indent=2), encoding="utf-8")
report = export_plate(work/"plate.json", work/"native")
print(report["status"], report["group"]["ordered_layer_ids"],
      report["group"]["measured_alpha_extrema"])
PY
```

The same opt-in export is available as
`python -B skills/direct-mental-world-motion/scripts/export_native_plate.py outputs/collage-ribbon-study/plate.json --out outputs/collage-ribbon-study/native --resume`.
Only matching fingerprints resume. The manifest lists actual authored order,
global frame stamps, guarded sample times, projected poses, source diagnostics,
profile and asset hashes. Its local viewer uses `await window.renderFrame(frame)`.

For a true subset of an existing scene use
`spec = {"scene": full_scene, "shot_id":"S4", "layer_ids":["archive::title","archive::subject"]}`.
Remove the embedded scene's `look_profile` and select that **same** file at
the plate level. Keep the original FPS, dimensions, seed and timeline.
Select at least two actual expanded planes. The export uses the original shot's
camera, full exposure guard and chapter binding. The interval must stay in
one shot away from transition windows. Do not skip an intervening visible
plane, use a blend against an unknown destination, select an all-empty group
or export an opaque full world as a transparent asset. The saved PNG alpha
extrema are measured across the output, including resumed frames.

Both forms preserve independent motion and occlusion **during evaluation**.
The exported result is straight RGBA. The native evaluator samples associated
alpha, averages each shutter exposure and unpremultiplies once. Composite it at
the authored placement. Do not add another motion or optical blur pass.
Pregraded source pixels stay pregraded; master grade, texture finishing, grain
and whole-raster cadence are still deferred. A moving external backdrop may
need joint subframe evaluation to retain the original occlusion during the
shutter. For exact transition, moving-background or already-finished parity,
export the full native `kind:"scene"` instead: its RGBA container is opaque and
the master is **already finished and cadenced**.

## Evidence and review

`compositor.collage_scenes.plane_inventory(renderer, shot_id, frame)`
returns actual child identities, native projected corners, transforms and
local image or sequence-manifest hashes. Use the renderer-resolved transition
record for the corresponding ledger boundary. A sequence manifest binds
its members; the complete asset fingerprint includes every member separately.
A portable export moves the scene's source references only, retaining original
manifest and PNG bytes. Authored event records include the profile's sound
identity. They do not certify visibility, audio alignment or hearing.

Run `python -B -m unittest discover -s skills/direct-mental-world-motion/tests -p test_collage_scenes.py -v`
for the focused mechanical checks. Reproduce the small paired native-plane
comparison with `python -B validation/documentary-collage/section07/scenes-retain-proof.py . outputs/paired-native-studies`.
Its checkerboards and labels are inspection aids, not film art. The comparison
uses the same actual shutter samples from separately constructed evaluators,
before master finish and cadence. Inspect the delivered film, its readable
holds, all selected native frames, and the actual paired sound separately
under [production QA](production-qa.md).
