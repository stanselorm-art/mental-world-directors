# Eight native collage graphics

Use the exact copy, relationships and timing for this story. A look profile
chooses the type, ink, paper, line weight, motion response and sound identity.
The same timing and wording should survive a change of brand. The compositor
draws each item on a real RGBA plane; the same implementation supplies native
Tier B scenes and local Tier A interchange plates.

These mechanisms adapt `99phx/documentary-collage-motion` at
`c2c32f4f26680fad736008cfea066403c24473c7`,
`skills/documentary-collage-motion/references/05-typography-and-modules.md`
and `references/07-production-playbook-and-gotchas.md` in that same skill.
Copyright © 2026 Paul Dantas, MIT. See the [retained licence](../../../third_party/documentary-collage-motion/LICENSE)
and [source ledger](../../../SOURCE_NOTES.md). The Pillow/NumPy drawing,
clock, schema and measurement code is original to this integration. No source
font, actor, example picture, fixed brand palette or hosted renderer is used.

## Run a complete local example

From the repository root, run this in a fresh output directory. It uses the
fictional Northvale kit already in the repository and writes one source raster
for each component, plus exact authored timing and a native transparent plate.
Set `brand = "voltcrate"` to run the other kit. Each run prints its fresh
temporary output folder; move the resulting files into the project if needed.
The BPM is taken from the actual project kit in this example. A production
project's own BPM remains authoritative. Nothing here requests a download.

```bash
python - <<'PY'
from pathlib import Path
import json, sys, tempfile
repo = Path.cwd()
sys.path.insert(0, str(repo / 'skills/direct-mental-world-motion/scripts'))
from build_look_profile import build_profile
from look_profile import load_profile
from compositor.components import render_component
from compositor.profile_skin import skin_component
from compositor.collage_graphics import component_events
from compositor.typography import clusters
from export_native_plate import render_plate_frame

brand = 'northvale'
kit = repo / 'examples/documentary-demo/brands' / brand / 'brand_kit.json'
output = Path(tempfile.mkdtemp(prefix='collage-graphics-example-')) / brand
output.mkdir(parents=True, exist_ok=False)
path = output / 'look_profile.json'
build_profile(kit, output=path, collage_typography=True,
              project_bpm=json.loads(kit.read_text())['sound']['bpm'])
profile = load_profile(path)
copy = 'We kept our map.'
jobs = [
    ('flash_word', 9, dict(text='Again.', font_size=68, climax=True,
        words=[dict(text='Again.', start_frame=6, end_frame=22)])),
    ('typewriter_selection', 35, dict(text=copy, font_size=25,
        typing_frames=list(range(2, 2 + len(clusters(copy)))),
        selection=dict(word_indices=[2,3], step_frames=[26,31],
            punch_start_frame=23, punch_end_frame=34, scale=2.4))),
    ('hand_drawn_callout', 14, dict(path='M1 4 Q16 0 21 8 C26 18 40 10 42 3',
        draw_start_frame=3, draw_end_frame=14)),
    ('vertical_odometer', 17, dict(values=['1990','1997','2002','2008','2012'],
        update_frames=[2,8,17,29,39], font_size=73, row_height=130)),
    ('radar_tags', 28, dict(rings=4, radar_center=[.30,.5], radar_radius=.32,
        font_size=22, tags=[
            dict(id='north', text='NORTH', position=[.54,.25], size=[174,54], start_frame=2, settle_frame=8),
            dict(id='lane', text='RIVER', position=[.62,.5], size=[174,54], start_frame=10, settle_frame=16),
            dict(id='park', text='PARK', position=[.73,.75], size=[174,54], start_frame=18, settle_frame=24)])),
    ('speech_stamp_pop', 10, dict(variant='stamp', text='FILED',
        ground_role='paper', font_size=58, contact_frame=10)),
    ('ink_bleed', 16, dict(text='Still here.', font_size=62, reveal_end_frame=20)),
    ('graphic_metaphor', 30, dict(meaning='Two groups connect across a gap', font_size=22,
        nodes=[dict(id='left', shape='circle', meaning='One group', label='A',
                    position=[.2,.46], size=[.22,.31],
                    keyframes=[dict(frame=0,x=.2),dict(frame=20,x=.29)]),
               dict(id='right', shape='diamond', meaning='The other group', label='B',
                    position=[.78,.54], size=[.23,.32], color_role='paper',
                    role_change=dict(frame=26, color_role='primary_accent', reason='Shared ownership'))],
        links=[{'id':'connection','from':'left','to':'right','meaning':'A bridge between them',
                'start_frame':8,'end_frame':24,'control':[.5,.16]}]))
]
events, specs = {}, {}
for name, frame, fields in jobs:
    spec = dict(kind='component', id='plane-' + name, component=name,
                size=[720,400], master_size=[1280,720], start_frame=0, end_frame=61, **fields)
    specs[name] = spec
    bound = skin_component(spec, profile)
    image = render_component(bound, frame=frame, fps=30, seed=17, asset_root=output)
    image.save(output / f'{name}-{frame:03d}.png')
    events[name] = component_events(bound, 30)
(output / 'authored-events.json').write_text(json.dumps(events, indent=2) + '\n')
plate = dict(schema='documentary-native-plate/1', kind='component',
             look_profile=str(path), canvas_size=[1280,720], fps=30, start_frame=0,
             end_frame=61, seed=17, spec=specs['vertical_odometer'])
(output / 'plate.json').write_text(json.dumps(plate, indent=2) + '\n')
render_plate_frame(plate, profile, 17).save(output / 'odometer-native-plate.png')
print(output)
PY
```

The first eight PNGs are ungraded component source planes. Transparent ink is
intended for its declared brand carrier. The last PNG is a real three-sample
transparent motion plate, already posed in its master canvas. Do not apply its
motion or shutter a second time. In an ordinary scene use a `kind: component`
layer with its own `id`, `role`, position, size and motion; `bind_scene` supplies
the actual master dimensions. A source call outside a scene must give
`master_size` explicitly. When exporting an isolated motion plate, the outer
`canvas_size` is the actual master, or the local plane size if omitted. A
conflicting `master_size` is rejected. For motion involving the rest of a scene,
use a whole `kind: scene` plate: it already includes the final grade and cadence.

## Profile, copy and clocks

Use `build_profile(..., collage_typography=True)` or the corresponding explicit
kit opt-in. Four measured roles are added alongside `display`, `text` and
`numerals`. Role guidance is scaled by `min(master_width, master_height)/720`.
The profile's exact chosen face and licence hashes travel in
`typography_role_evidence`. An explicit `font_size` is in native plane pixels;
guidance does not rewrite case, translate copy or silently shrink overflow.
No system font fallback exists. An ordinary text layer can use a collage
`font_role` and its matching `typography_usage` as well.

| Component | Default role | Usage |
|---|---|---|
| `flash_word`, `hand_drawn_callout`, `ink_bleed` | `editorial_serif_italic` | `flash_callout` |
| `vertical_odometer` | `editorial_serif_italic` | `date_year` |
| `typewriter_selection` | `typewriter_mono` | `archival` |
| `radar_tags`, `graphic_metaphor` | `headline_sans` | `headline` |
| `speech_stamp_pop` | `condensed_impact_caps` | `stamp` |

`start_frame` is inclusive and `end_frame` exclusive. These are global master
frames. The explicit interval is the graphic's animation schedule. Use normal
layer or shot timing to remove a held result. The default is two seconds from
frame zero when no interval is supplied. All discrete information timings
are nonnegative integers. `data_frame` is the actual retained update tick when
supplied; otherwise information uses `floor(frame + 0.5)` across the centered
shutter. Plane, camera, zoom and pen geometry still use fractional sample times.
Final whole-film posterization can hold a finished frame. It does not blend
different numbers or typed states into the same shutter. A cue authored
between retained ticks has **not** thereby been proven visible or audible.

The flash and typewriter use brand paper by default. Other graphics default to
transparent planes expecting the palette `base`; use `ground_role: paper` when
placing them over the brand paper. `paper: true` constructs the material field
and uses `paper_ink`. A transparent stamp keeps the accent in its perimeter;
if that would be weak on the declared carrier, actual contrasting ink carries
the text and cases the perimeter. Source-level contrast compares exact profile
roles. An unrelated photo, overlaid layer, lighting, blur or final grade can
change actual contrast: check the composited result in the native review gates.

## Authoring the eight mechanisms

**One-word flash.** Author the exact `text` and exactly one matching `words`
record with integer `start_frame` and `end_frame`. The word appears at its
spoken cue and pops from 0.84 to 1.0 during 0.15 seconds. For `climax: true`
(default), provide three real prior master frames. The plane returns only its
brand-paper field before arrival. For a dry boundary, pair it with a real
`hard_beat_cut` on the same word and syllable and the physical blank-world
breath. A plane cannot prove that another visible layer was absent. Do not
substitute a fade or erase unrelated ink through a label-only assertion.

**Typewriter selection.** `typing_frames` has one strictly increasing entry per
`clusters(text)` unit, including spaces and newlines. Combining marks, variation
selectors and joined sequences remain attached; this local splitter does not
claim complete language-specific segmentation. The layout is measured from
the entire text before typing, so words never jump between lines as characters
arrive. The cursor follows the actual drawn prefix. After typing, contiguous
zero-based `word_indices` select whitespace-delimited tokens, punctuation
included. `step_frames` has one later tick per selected word. Two actual handle
bars and circles bracket the growing selection, including across wrapped lines.
`punch_start_frame` and `punch_end_frame` describe the measured zoom. `scale`
must be 2.2–2.6. The chosen face is rasterized at the punched resolution. Full
copy must fit unless `selection.allow_context_crop: true` explicitly authorizes
an intentional close-up crop outside the selection. Selected words and both
handles must always fit. Recompose if they do not.

**Hand-drawn callout.** Supply one curved SVG `path` (M/L/H/V/C/Q/Z and relative
forms), `points` list or normalized `ellipse: [left,top,width,height]` inside the
padded drawing area. A path can include a `view_box`; disconnected segments
stay disconnected. The stroke is trimmed by measured arc length. Its optional
`arrowhead` follows the terminal tangent; the default is on for a route, off for
an oval. `draw_start_frame` and `draw_end_frame` are the start and the first
complete endpoint, normally 0.32–0.42 seconds apart, with nearest-frame
rounding. Keep the full endpoint inside the animation interval.

**Vertical odometer.** Supply exact string or integer `values` and one increasing
`update_frames` entry per row. Use strings for leading zeros, dates, separators
and signed copy. The active row jumps into the center; its neighboring rows
remain physically above and below. A vertical alpha ramp is transparent at the
edges and solid from 22% to 78%. `row_height` must fit the font and the active
row must fit entirely inside the solid region. The source is blank before the
first tick. There are no interpolated numerical values.

**Radar tags.** `radar_center` is normalized, and `radar_radius` is a fraction
of the short plane edge. `rings` pulse from the profile's speed and transition
duration. Each tag has a unique `id`, exact `text`, normalized center `position`,
native `size` and a distinct increasing `start_frame`. An optional `settle_frame`
closes its physical entrance. The body is an actual material label with a
notched end, punched hole and ink line, never a generic rounded app control.
Leave space for its entrance travel and any brand overshoot.

**Speech or stamp.** `variant` is `speech` or `stamp`. Give exact `text` and
`contact_frame` after the entrance start. A speech body grows from scale 0.2
with a physical tail (`tail: [x,y]` in normalized coordinates below the body).
A stamp descends in scale from 1.5 to 1.0, with a textured double perimeter
and a separately legible word. The stamp's authored slam is at contact; the
bubble's pop is at appearance. Reserve space for the entire approach.

**Ink bleed.** `text` is drawn once with the exact bound font. Three seeded
noise fields per axis displace its real alpha through a bilinear gather. A
Gaussian blur and coverage fade settle into the original source glyph mask
at `reveal_end_frame`. The starting 45 px displacement and 6 px blur scale
from the 720 px reference short edge. `actual_glyph_alpha_sha256` equals
`final_glyph_alpha_sha256` once settled, before the optional paper and finish.

**Graphic metaphor.** Give the scene `meaning`, at least two `nodes`, and real
`links` between distinct node IDs. Each node's `position` and `size` are
normalized pairs. Author `circle`, `rectangle`, `diamond` or `arrow`, an exact
`meaning`, optional `label`, `color_role`, `appear_frame`, and global keyframes
for normalized `x`, `y` and/or `rotation` in degrees. A motivated `role_change`
has `frame`, actual `color_role` and `reason`. Each relationship names `from`,
`to`, `id`, `meaning`, stroke start and complete endpoint, optional normalized
quadratic `control`, `color_role` and `arrowhead`. Links follow the actual moving
poses and trim at the rotated source silhouettes. The endpoint arrow remains
outside the target, instead of disappearing underneath. An arbitrary diagram
does not establish a claim: preserve source evidence for factual relationships.

## Timing evidence and checks

`component_events(bound_spec, fps)` returns ordered authored intervals, not
audio. Each carries an ID, target, family, half-open start/end, sync frame and
the exact profile sound identity. Typing includes each authored unit; selection
and odometer clicks name their word or row. A punch whoosh starts two frames
before the largest measured one-frame change on its authored zoom curve, with
pre-roll clamp evidence if necessary. Drawing intervals include the final
complete endpoint. The actual renderer attaches the shot ID. Before using a
cue, resolve the delivered source clock, including cut resets, posterization
and structural exceptions. Do not silently claim skipped steps were seen.

`render_component(...).info` also records the selected profile and typography,
discrete information tick and geometry sample. Inspect actual pixels at the
typed steps, the focus region, stroke extrema and contact. A saved PNG does
not automatically preserve arbitrary Python metadata; persist observations
and clock evidence separately. See [collage review gates](collage-gates.md)
and [the full component catalogue](documentary-components.md).

The original board's `COMPONENTS` set still names its twelve established
graphics. `COLLAGE_COMPONENTS` names these eight; `ALL_COMPONENTS` is the union.
The dedicated tests cover real pixels, malformed authoring, the no-fallback
font path, retained cadence and a native plate. Run from the repository root:

```bash
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_collage_graphics.py -v
```
