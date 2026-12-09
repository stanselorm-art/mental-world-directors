# Tier B compositor: local production contract

## Contents

1. Run the bundled scene and choose a delivery route.
2. Scene structure and master time.
3. Depth, camera and transforms.
4. Assets, materials and alpha.
5. Exact typography and information graphics.
6. The six transition operations.
7. Motion blur, finishing and brand measurement.
8. Chunking, resume, encoding and evidence.
9. Boundaries of the implementation.

## 1. Run the bundled scene

The compositor uses **Python, Pillow and NumPy** to render frames and a local **FFmpeg** to encode them. FFprobe is optional. It performs no network retrieval, model download or account-based generation. Use supplied/licensed images or authored procedural geometry; artwork provenance and the existing brand, timing, uniqueness and continuity gates remain required.

The following commands run from the repository root. Use the actual system Python executable on your machine; Windows installations commonly use `py -3` in place of `python3`.

```bash
python3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-preview --preview --chunk-frames 30 --encode
python3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-master --chunk-frames 30 --encode
```

The first command produces a **480 × 270 preview**; the second uses the scene's **1920 × 1080 master**. Both cover 540 frames at 30 fps. Keep them in separate output folders. The supplied example is silent; its word cues are authored animation demonstrations, not measured narration alignment. Its fifteen distinct constructions demonstrate materials and transitions, without certifying a finished brand film. Read the [example README](../scripts/compositor/examples/README.md).

Use the highest usable tier from [production-tiers.md](production-tiers.md). Tier A may load locally rendered Blender plates into this compositor for type and finishing. Prepare textures with system Python before launching Blender; the Blender script should load image files rather than assuming its Python contains Pillow. A Tier C plan is explicitly not a rendered film.

## 2. Scene structure and master time

Use schema **`mental-world-compositor/1`**. All asset paths resolve from the scene JSON's directory; absolute local paths are also accepted. Remote URLs are rejected. Use portable relative paths for a transferable project.

| Top-level field | Contract |
|---|---|
| `schema` | Exact schema identifier. |
| `look_profile` | Local `documentary-look-profile/1` JSON path, relative to the scene. Required for Documentary Grade brand work; see the binding rule below. |
| `width`, `height` | Positive integer master dimensions; H.264 4:2:0 export requires even dimensions. |
| `fps` | Positive integer, decimal or exact rational string, such as `"30000/1001"`. |
| `total_frames` | Positive integer count; the final output frame is `total_frames - 1`. |
| `seed` | Integer used to address deterministic procedural material and finishing. |
| `background` | Color behind all planes; default `#111820`. Use an opaque film field. |
| `brand_colors` | Approved opaque color list or role-to-color object; enables the ΔE76 grade guard. Supply it for brand work. |
| `motion_blur` | `subframes` and `shutter`, described below. |
| `finishing` | Explicit overrides of the recorded finishing defaults. |
| `shots` | Nonempty ordered list, covering `[0, total_frames)` exactly once. |
| `transitions` | Exactly `len(shots) - 1` adjacent handoff records. |

When `look_profile` is present, its validated palette, exact fonts, materials,
motion/easing, component skin, sound metadata and finishing override scene
styling. All content, quantitative values, cue frames, camera geometry and the
six transition meanings remain authored. `fill_role`, `stroke_role` and
`color_role` may select an existing palette role; `font_role` selects display,
text or numerals. Every supplied font/notice, original logo, LUT, chart, profile
and schema is bound into the resume fingerprint. Brand progress curves change
velocity inside approved intervals; their endpoints and stressed-word cuts do
not move. Overshoot is spatial only; opacity and factual data stay bounded.
Profile mode retains 3–5 temporal samples and a half-frame maximum shutter; the
visible-geometry exposure guard described below may shorten a fast exposure. The numeric
defaults described elsewhere in this reference remain the legacy no-profile
behavior; they do not define a branded film's look.

Each shot needs a unique `id`, integer `start_frame`, exclusive `end_frame`, a `camera` object and `layers`. Every shot must contain the roles **`background`**, **`midground`**, **`foreground`** and **`atmosphere`**. Several layers may share a role, but layer IDs must be unique within the shot. Store authored meanings and hero identity beside these fields; the renderer cannot infer whether a background expresses the world or a midground actually explains the message.

Shot ranges are contiguous. Transition overlap is composited inside the fixed master range, so it adds no frames. Incoming and outgoing animation continues in its handles. Use one master clock for camera keys, layer keys, component animation and word highlights. The renderer can sample fractional frames for motion blur, but saved frame indices are integers.

The existing choreography ledger has **shot-local** event/copy/word-cue times. Convert explicitly:

```text
scene_global_frame = ledger_shot.start_frame + ledger_local_frame
```

Do not feed local frames directly into the scene, reset animation at a render chunk, add silence to reach a convenient cut or replace the approved duration/BPM formula with component counts. `scene.json` is a picture specification, not a substitute for a measured timing plan or the shot-design manifest.

## 3. Depth, camera and transforms

Every layer has a fixed `z` depth and a transform centered on its source plane. Larger z is farther from the camera. The renderer paints farther planes first. Position `x,y` is in master-world pixels; it denotes the center of the source plane, not its upper-left corner. Rotation is in degrees. Camera `x,y` offsets the view from the frame center.

| Object | Supported animated values | Defaults |
|---|---|---|
| Layer | `x`, `y`, `scale`, `scale_x`, `scale_y`, `rotation`, `opacity` | `0, 0, 1, 1, 1, 0, 1` |
| Camera | `x`, `y`, `z`, `zoom`, `rotation`, `focus_z`, `focus_blur` | `0, 0, 0, 1, 0, 0, 0` |

Layer `z` and camera `focal_length` are fixed properties. With focal length `f`, camera depth `cz` and layer depth `z`, perspective multiplier `p = f / (f + z - cz)`. Projected displacement from the optical center and apparent scale are multiplied by `p × camera.zoom`. The denominator, zoom and layer scales must remain positive. A projection-plane crossing fails instead of generating an inverted plane.

At `f = 1200` and `cz = 0`, use `z = 1800, 0, -600` for background/midground/foreground camera-translation ratios **0.4 : 1 : 2**. These satisfy the Documentary Grade starting ranges. Object animation adds its own displacement, so measure camera-only movement separately when checking parallax.

Compensate the initial position and size when laying out a source at a chosen screen position:

```text
world_x = width/2 + (desired_screen_x - width/2) / p
world_y = height/2 + (desired_screen_y - height/2) / p
layer_scale = desired_screen_scale / p
```

Those equations assume a centered, unrotated camera at zoom 1. The example's `at_screen(...)` helper implements that starting layout; later camera movement still produces differential parallax.

Declare `keyframes` as a strictly increasing list of global `frame` values. A property holds at its first/last keyed value outside that property's interval. A row that omits a property does not reset it. The destination key's easing controls the segment; otherwise use the object's easing, defaulting to `ease_in_out_cubic`.

Supported easing names: `linear`, `cubic`/`ease_in_out_cubic`, `quintic`/`ease_in_out_quint`, `ease_out_cubic`, `hold`. A four-number `[x1,y1,x2,y2]` value specifies a cubic Bézier; x controls must lie in `[0,1]`. Use long-tail cubic/quintic curves for moves and linear only for an intentional continuous drift. Custom overshoot must not create invalid scale or camera depth during fractional sampling.

```json
{
  "focal_length": 1200,
  "easing": "ease_in_out_quint",
  "keyframes": [
    {"frame": 0, "x": -16, "y": -4, "zoom": 1},
    {"frame": 74, "x": 16, "y": 4, "zoom": 1.04}
  ]
}
```

`focus_blur` produces a depth-distance-dependent source blur relative to `focus_z`. Protect essential copy when using rack focus. This engine projects flat planes; a simulated orbit, flip or push does not produce unseen volumetric geometry or a new photograph.

## 4. Assets, materials and alpha

Common layer properties are `id`, `role`, `kind`, `z`, transform values, `keyframes`, `easing`, `opacity`, `blend_mode`, `mask`, `surface_texture`, `effects` and `shadow`. Supported blend modes are `normal`, `multiply`, `screen` and `add`, with alpha-aware source-over composition.

| `kind` | Source fields |
|---|---|
| `image` | Local `path`, or `asset_role:"brand_logo"` to bind the exact profile vector; optional `size:[w,h]` and `fit:"contain"`, `"cover"` or `"stretch"`. EXIF orientation is applied. Preserve the intended aspect ratio. |
| `shape` | `size` plus one shape or a `primitives` array. Supported shapes: rectangle/rect, rounded_rectangle, circle/ellipse, line, polygon, arc. Use `box`, `points`, `fill`, `stroke`, `stroke_width`, `radius`, `start`, `end` as appropriate. |
| `texture` | `texture` family, `size`, integer `seed`, `options`, and `animated:true` for frame-varying atmosphere. |
| `text` | Exact-font fields in the next section. |
| `component` | `component` name and its explicit data fields. |

Shape `box` coordinates are local `[left,top,right,bottom]`; polygon `points` are local `[x,y]` pairs. Lines accept the Pillow line coordinate form. An opaque fill is the default, so specify an alpha-zero fill for a ring with only a stroke. Images are converted to RGBA; this operation is not an ICC color-management workflow. Prepare photographs in the project's intended sRGB working space before compositing.

A brand-logo image layer may omit `path`: the profile supplies its exact licensed
SVG. Standalone SVGs are rasterized with the already available local FFmpeg
`librsvg` decoder. The validator rejects external resources, active content and
live SVG font text. The renderer preserves source bytes and records their hash;
it never reconstructs or recolors a mark. Native rasterization is cached by
source hash and requested size. The FFmpeg binary hash is also included in
picture fingerprints when SVG assets are present.

Textures are `paper`, `card`, `halftone`, `grain`, `dust`, `scratches`, and `light_leak`. Common options include `color`/`base_color`, `opacity` and `strength`. Halftone has `spacing`, `radius`, `angle`, `dot_color`; particles have `count`, `velocity`, `radius`/`width`, `blur`; light leaks use normalized `center`/`radius` and pixel `drift_px_per_frame`. Paper/card surfaces stay stable; grain evolves per global frame, and particles retain seeded identity while drifting.

Use `surface_texture:{"kind":"paper","seed":17,"options":{"strength":0.035}}` to modulate an existing shape or image without replacing its color or alpha. Paper/card/halftone are supported here. Modulation is neutral and bounded to 0.92–1.08 of the source RGB; inspect the complete brand result separately from the grade-only chart.

`mask` may be a local grayscale filename, `{"path":"assets/cutouts/mask.png"}`, or `{"kind":"torn_paper","options":{"margin":3,"roughness":2,"feather":0.6}}`. The mask multiplies existing alpha. A supplied mask is resized to the source dimensions; use a correctly prepared matching mask instead of relying on distortion. The procedural torn matte uses the layer seed.

`effects` accepts `blur`, `shadow`, `outer_glow` (alias `glow`), `inner_glow`, `rim_light`, and `torn_paper`. `blur` can be a radius or `{"radius":2}`. Shadow/glow/rim objects use `color`, `opacity`/`strength`, `radius`/`blur`; shadow and rim can use `offset:[dx,dy]`. A top-level layer `shadow` is shorthand for the shadow effect.

```json
{
  "shadow": {"color":"#000000", "offset":[8,13], "radius":10, "opacity":0.45},
  "inner_glow": {"color":"#fff2dc", "radius":3, "opacity":0.08},
  "rim_light": {"color":"#ece2d0", "offset":[2,2], "opacity":0.15}
}
```

Effects preserve source dimensions. Reserve transparent padding for shadows and glows, and preserve the resulting source origin in contact/anchor calculations. Hidden RGB must not contaminate edges: source/warp samples use associated-alpha **RGBa** bicubic sampling; composition and temporal accumulation use float32. Sampling is 8-bit associated alpha with an explicit approximately 1/255 channel-quantization tolerance, not an unlimited-precision sampler. Final translucent picture is composited over black. Film delivery is RGB; use separate cutout PNGs when transparency is required.

## 5. Exact typography and information graphics

Text planes require `size`, a real local `font`, integer `font_size` and exact `text`. Other fields are `font_index`, `tracking`, `color`, `padding`, `align:left|center|right`, `vertical_align:top|middle|bottom`, `line_spacing` and `wrap`. Padding may be a scalar, `[vertical,horizontal]` or `[top,right,bottom,left]`. Line spacing below 1 is rejected to prevent overlapping text. No font substitution, silent shrinking, clipping or copy abbreviation occurs; overflow raises an error and requires recomposition.

Use actual licensed fonts for brand projects. The bundled demo files have historical DejaVu filenames but their internal names are **MW Demo Sans** and **MW Demo Serif**: documented Latin subsets prepared for the example. They are not full-language DejaVu distributions or a fallback for an absent brand font. Keep their notice and provide a font covering the real copy's glyphs. Nonzero tracking separates grapheme-like clusters; it is not a complete language shaping/bidirectional layout system. Review scripts requiring contextual shaping with the exact chosen font and a suitable local renderer.

The following text plane highlights the exact word `record` at global frame 108. Word intervals are half-open, nonoverlapping, and must match every whitespace-delimited visible token, including punctuation. `reveal_words:true` hides words until their cue; without it, all text is present and only emphasis changes.

```json
{
  "id":"headline", "role":"foreground", "kind":"text",
  "size":[1000,160], "font":"assets/DejaVuSans.ttf", "font_size":72,
  "text":"Shared record", "color":"#ece2d0", "padding":18,
  "align":"center", "vertical_align":"middle", "tracking":0,
  "x":960, "y":370, "z":-600, "scale":0.5,
  "words":[
    {"text":"Shared", "start_frame":96, "end_frame":108},
    {"text":"record", "start_frame":108, "end_frame":125}
  ],
  "highlight":{"style":"underline", "color":"#d6a15f", "width":5}
}
```

Highlight styles are `underline`, `block`, `scale` and `glow`. Underline `width` is thickness in source pixels (`thickness` is also accepted). Blocks can use `padding` and `text_color`. Scale emphasis uses `amount` in `[0,0.25]` and decays through the word window; reserve enough plane padding for its largest state. Glow uses a bounded local blur of the actual glyph alpha. Profile styles `swipe`, `box`, `scale_pop` and `glow` map to these actual implementations with profile colors. Cues are animation inputs, not evidence of audio alignment. Keep the original alignment method, audio hash and scheduled ±2-frame comparison in the project. The typography diagnostics report word boxes, visible/highlighted state, loaded font identity and minimum read-hold seconds.

### Reusable graphics

Each component uses `kind:"component"`, `component`, `size`, `font`, `font_size`, optional `label_size`, `padding`, `color`, `accent`, `paper_color`, `texture_strength` and `paper:true|false`. Animation uses global `start_frame,end_frame`; counters/routes reach their final state at **`end_frame - 1`**. These windows animate content; they do not automatically hide the whole plane outside the interval. Use layer opacity/position keys for entrances/exits.

| Component | Required or useful content fields | Limit that must remain explicit |
|---|---|---|
| `document_callout` | `text`, optional `title`, `source`, `words`, `highlight`, `reveal_words` | The source label is user-authored text, not verified citation retrieval. |
| `newspaper_headline` | `text`, `masthead`, `date`, `deck` | Default masthead is `FICTIONAL NEWS`; never label invented pages as factual evidence. |
| `quote_card` | `text`, `attribution` | Supply the exact authorized quotation and provenance. |
| `map_route` | Exactly one `path` SVG string, `points`, or inline `geojson`; optional `view_box`, `flip_y`, `stroke_width`, `title` | SVG supports M/L/H/V/C/Q/Z with relative forms, and GeoJSON only LineString/MultiLineString. Unsupported commands/geometries fail. |
| `counter` | `from`, `to`, `prefix`, `suffix`, `decimals`, `grouping`, `label` | Intermediate values are animation; use the final measured/sourced value. |
| `timeline_bar` | `events:[{"label":"Start","position":0}]`, or `value` with declared `min,max` | Positions must be in `[0,1]`; quantify spacing honestly. |
| `comparison_split` | `left,right` objects with `label` and `text` or `value`; optional `units`, `decimals` | Use comparable units and source periods. |
| `lower_third` | `text`, `subtitle` | Check its real transformed bounds against format-specific safe areas. |
| `data_chart` | `data:[{"label":"A","value":2}]`, optional `title`, `max`, `units`, `decimals` | This implementation is a nonnegative zero-baseline bar chart; its maximum cannot crop supplied values. |
| `chapter_card` | Required exact `chapter_number` string or positive integer and nonempty `text`; optional `chapter_label` (default `CHAPTER`) and `subtitle` | Native display/text/numeral roles and revealed rule; chronology comes from the approved script. |
| `title_sting` | Required nonempty `text`, optional `subtitle`, boolean `require_logo` | Exact supplied profile SVG settles on a profile-base tile. Without a logo, render typography only or refuse when `require_logo:true`. |
| `end_card` | Required nonempty `text`, optional `subtitle`, `cta`, boolean `require_logo` | Same exact-vector policy, bounded profile motion and a readable final hold. No URL or identity is invented. |

The three title-system components settle at `end_frame - 1`, then hold; these
timing fields do not hide the plane. Use explicit shorter reveal windows inside
short title or end-card shots. See [chapter-and-title-system.md](chapter-and-title-system.md)
for complete examples, original sting construction, exact-logo evidence,
lower-third placement and sound intentions. Every profile component records its
`graphic.*` event and profile sound settings for the shared placement map.

SVG curves are flattened locally, then revealed by arc length. Separate subpaths remain separate; no false connector is drawn between them. GeoJSON latitude direction is flipped by default; generic SVG/point y is not. The renderer is not a geographic projection engine. Use correctly projected supplied coordinates, or clearly identify a fictional diagram.

```json
{
  "id":"route", "role":"midground", "kind":"component", "component":"map_route",
  "size":[1100,480], "font":"assets/DejaVuSans.ttf", "font_size":36,
  "title":"Illustrative route", "path":"M 0 80 C 25 0 60 0 100 80",
  "start_frame":96, "end_frame":126, "stroke_width":9,
  "x":960, "y":650, "z":0, "scale":1
}
```

Component diagnostics include actual text regions, numerical endpoints or route geometry as applicable. The render report's `source_metadata` preserves the last collected source-plane diagnostics for each recorded source. Each saved frame also records its actual temporal sample times and source-plane diagnostics under `frames[frame].evidence`. Neither is screen-space evidence or an artistic review. These diagnostics support inspection but do not independently establish readability, truthful sourcing or a valid read hold.

## 6. The six transition operations

Every adjacent pair has `from`, `to`, `type`, `start_frame`, `cut_frame`, `end_frame`. The cut equals the outgoing shot's exclusive end. Animated windows must fit within the two adjacent shot intervals and straddle the cut; windows cannot overlap one another. Handles may be asymmetric. Progress is centered on the declared cut, so a fade's shared field and an iris's fully closed aperture occur at that cut.

| Type | Implemented operation and authoring requirement |
|---|---|
| `fade` | Whole animated outgoing shot fades to `field`, then the incoming shot emerges. |
| `dissolve` | Both moving shots exchange visibility across the window. |
| `foreground_match_cut` | An instantaneous cut preserves the authored foreground relationship, or an explicit `anchor_transfers` record carries the same object continuously through a nonempty window. With no transfer, set `start_frame = cut_frame = end_frame` for a zero-duration cut or retain a review window. Matching identity and geometry remain authored. |
| `wipe` | A boundary reveals the next animated scene; `direction` is right/left/down/up. |
| `iris` | Aperture closes and opens around normalized `anchor:[x,y]`, passing through `field`. |
| `passing` | The named **incoming-owned** `passing_layer` travels horizontally and reveals the incoming scene with its actual alpha edge. `direction` is right or left. |

```json
{
  "from":"S03", "to":"S04", "type":"passing",
  "start_frame":104, "cut_frame":108, "end_frame":112,
  "direction":"right", "passing_layer":"incoming_rule"
}
```

The passing layer must exist in S04, have visible travel through this window, and belong to the next composition. It is composited once, above the revealed image. Do not finish its motion inside hidden handles or use an unrelated generic wipe plate while calling it passing. Inspect the actual outgoing, handoff and incoming settlement frames. A valid ID proves ownership in the data, not useful visible movement.

An ordinary match cut does not automatically align heroes. Its temporal samples do not blend across the intentional identity change. The optional registered transfer below is explicit authored geometry, with its own nonempty motion window; its continuously moving object retains all physical shutter samples. Protect native labels and global type from transition splices; inspect every complete boundary window rather than a center-frame contact sheet alone.

### Registered object transfers and protected copy

`dissolve`, `wipe` and a nonempty `foreground_match_cut` may name actual outgoing/incoming image layers in `anchor_transfers`. This adds no seventh transition meaning: the chosen operation still acts on the remaining world, while the director's physical anchors transfer as single geometries inside the authored depth compositions. A shared foreground can persist while its causal setting changes. A registered dissolve can instead reshape an actual envelope into a parcel, with an authored reason for the transformation.

```json
{
  "from": "S26", "to": "S27", "type": "dissolve",
  "start_frame": 756, "cut_frame": 762, "end_frame": 768,
  "anchor_transfers": [{
    "outgoing_layer": "context", "incoming_layer": "hero",
    "outgoing_object": "ledger", "incoming_object": "ledger",
    "mode": "same_object",
    "meaning": "The overlooked record moves into the foreground as its separate page is revealed."
  }],
  "protected_layers": ["information", "information-backing", "disclosure"],
  "protected_surface_handoff": true
}
```

Each pair must name one unique noncopy image from each adjacent shot, with explicit image `size` and a nonblank semantic relationship. A layer cannot participate in two pairs. Registered anchors currently require normal alpha compositing; unsupported multiply/screen/add anchor blends fail explicitly. `same_object` requires matching declared object identities; reuse its actual geometry/markings across the run. `silhouette_morph` declares a transformation between different authored forms. Identity labels and passing validation do not prove visual equivalence or artistic quality.

The renderer evaluates each paired object once at its current position. For a silhouette morph, Pillow/NumPy derive a conservative outer envelope from all nonzero source alpha and register both sources into one continuously changing envelope. A travelling ownership seam, using the transition direction, selects one source's detail and alpha at each pixel; only its one-pixel antialiased boundary mixes the two. The renderer does not dissolve unrelated internal detail across the whole object. The envelope's convex hull is a coordinate guide and is never painted or used to fill holes. Inside it, the image deforms; outside it, horizontal/vertical distance is transported at 1:1 so faint shadows and translucent materials cannot expand into ribbons. A compiled native-size mesh samples associated alpha. A declared `same_object` keeps its normalized source coordinates instead of deforming its interior to a changed shadow hull. Identical sources bypass resampling, and exact handle endpoints use their original raster and transform.

Position, apparent size and angle interpolate between the actual projected endpoint poses. Profile easing, speed and spatial overshoot control velocity within the authored window, with one uninterrupted curve across the cut. Scale, alpha and image progress remain bounded. The same current geometries are composed in both authored depth orders, preserving untransferred foreground/atmosphere occlusion. When two anchors exchange depth roles, one moving spatial boundary selects the complete old or new alpha-compositing order inside their common support. This applies to registered dissolves as well as wipes and foreground transfers. Away from the one-pixel boundary, opaque surfaces keep one depth owner instead of becoming mutually translucent. Outside the overlap, the authored operation remains intact. The composed orders already contain each source's real alpha, so the handoff does not multiply their coverage product a second time.

The implementation is a **2.5D scanline image morph**: it does not recover unseen volume, infer semantic landmarks or use optical flow. Disconnected parts and holes can change coverage as the registered surface ownership moves. Native frames and actual playback must establish whether an authored pair, its motion speed and its overlap communicate the intended transformation.

`protected_layers` is valid with registered transfers and identifies the complete reading surfaces, glyph planes and persistent disclosures. They are excluded from the world masks and composited once at full authored opacity above the transferred objects. Editorial ownership is selected at the output-frame centre, while their physical camera/plane geometry remains fractionally sampled. Author opacity boundaries between whole shutter intervals and preserve the measured reading budget. A carried chart must retain the exact same raster definition, cue clock and geometry. This separation permits a profile-length world motion without fading or slicing the proposition.

The optional boolean `protected_surface_handoff` gives changing reading groups **one continuous material surface**. A component uses its actual profile material and edge, with its full glyphs and graphics rendered separately using `paper=False`; bare type uses its explicitly protected `<layer-id>-backing`. The renderer measures painted alpha bounds, retaining two source pixels for bicubic reconstruction, and preserves their original projected origin. Transparent canvas padding cannot stand in for the painted reading footprint. The surface grows to enclose the adjacent reading footprints before the editorial handoff, then settles around the incoming footprint.

Blank material changes progressively from the outgoing to the incoming material **before** the copy handoff. The current complete text rows keep their original, exact-position backing in padded rectangular blocks, including spaces and letter counters; graphics keep separately padded actual coverage. This is never a collection of disappearing individual-letter mattes. Those compact semantic regions replace their portion of the shared surface in associated alpha instead of stacking a second translucent sheet. At the cut, the surrounding blank field already has the incoming material; only semantic content and its protection change. Glyph size, position, timing, colour and coverage remain those of the owned group: no crossfaded words, reflow, shortened reading hold or moving text is introduced. Masks, source alpha and authored opacity are retained; associated-alpha reconstruction can differ from a previously flattened card at antialiased edge pixels. Identical carried groups, disclosures and components that have neither paper nor a separately authored backing receive no added surface. This feature still requires review of every native boundary frame and playback: a growing field, residual compact reading blocks or a material turnover can be visually intrusive even when copy invariants pass.

For a paper-bearing component participating in this handoff, the **currently owned component must have opacity 0 or 1 at every sampled time**. A partial component opacity raises an explicit error: separately composing fractional paper and fractional glyphs would not reproduce the original flattened component's opacity. This guard does not reject an inactive group's opacity, or change the existing independent opacity behaviour of bare text or a `paper: false` component with its separately authored backing. Place component ownership keys between complete exposure intervals and retain the declared reading hold.

For profile-bound counters, the displayed number likewise uses the output-frame centre throughout its exposure. Its profile count curve, exact endpoints and original reading/cue frame remain intact; the card and camera still receive motion blur. Numeric glyph state is information, so averaging two different digit strings is not an acceptable substitute for physical blur.

## 7. Motion blur, finishing and brand measurement

Set `motion_blur:{"subframes":3,"shutter":0.5}` for the usual final starting point. Use **3–5 samples** for final work; the engine accepts 1–16 for diagnostics or deliberate projects. Shutter is a fraction of one output frame in `[0,1]`. Samples address the same continuous scene clock and are averaged before the finishing pass. A one-sample preview is explicitly a blur diagnostic and cannot approve final fast-motion edges.

Registered object transfers also integrate local translation within each sample's finite exposure bin. Associated-alpha directional filtering connects fast thin edges instead of displaying three separated sharp copies. The actual scene still uses its declared 3–5 temporal states; changing shape/rotation remains sampled, and the within-bin translation approximation is recorded in frame evidence only when used. Type ownership and counter digits remain discrete information states, while their plane/camera geometry retains ordinary temporal blur. Inspect the moving and settled pictures: a soft traveling object is not evidence of a sharp settled asset or perceptually smooth playback.

Visible scene geometry uses a shared **four-native-pixel exposure-motion guard**. The configured shutter is the maximum, and exposures whose measured motion already fits the limit remain unchanged. The guard includes ordinary visible planes with their actual entry, scale, rotation and camera projection; the synthetic reading surface with the exact painted-footprint union used by rendering; every knot in registered silhouette envelopes; and travelling material/depth seams. Only the selected shots and transition branches contribute. A registered foreground cut with a strict anchor-depth exchange includes both ordered worlds because its overlap mask can expose either one. The renderer probes these controls at the shutter endpoints, eight subintervals, and all actual temporal sample times. It shortens only that frame's exposure until their maximum coordinate-range diagonal fits the limit. The declared 3–5 distinct scene samples, profile velocity curve, shot duration, reading clock and cut times remain intact. A nonfinite measurement or an exposure that collapses to zero/duplicate times fails explicitly; neither can be reported as zero motion.

`frame_evidence.registered_exposure_guard` retains its existing field name and records the requested and effective shutter, native-pixel limit, measurements by geometry kind, limiting control, exact probe times and scope. The actual render sample times and exposure-bin width are recorded separately. Full source-plane corners can make the bound conservative. It measures sampled geometry; it does not infer optical flow, bound changing raster content or prove behaviour between probes. Reading-surface material is decoded once for the measurement and shares its geometry function with rendering; geometry probes do not rasterize a scene at every time.

The first C candidate exposed an omission in the earlier transfer-only guard: ordinary parcel entry and growing reading surfaces produced widely separated translucent copies despite passing registered-object measurements. That candidate is a failed visual review, not an accepted film. The expanded guard addresses those actual paths without replacing temporal samples with duplicated midpoint images. A fast movement can still require a very short exposure, and a sharp still can have staccato playback. Native encoded/decoded windows and normal-speed viewing remain necessary; a passing geometric bound does not establish artistic acceptance.

`finishing.json` records the resolved defaults plus scene overrides, actual preview scale, motion-blur settings, fingerprint and grade chart report. Every listed key below is present after resolution. Do not claim a JSON record proves application; inspect the full-resolution output and actual encode.

| Stage | Default settings and units |
|---|---|
| Numeric sRGB grade | `lift:[0,0,0]`, `gamma:[1,1,1]`, `gain:[1,1,1]`, `saturation:1`, `shadow_tint:[0,0,0]`, `highlight_tint:[0,0,0]` |
| Highlight bloom | `threshold:0.84` in linear-light luminance, `radius:8` master pixels, `strength:0.07` |
| Halation | `radius:7`, `strength:0.025`, `color:"#ffa06a"`; uses the bloom highlight threshold |
| Vignette | `strength:0.16`, `roundness:1.5`; enabled strength must be 0.10–0.25, with 0 allowed for a diagnostic |
| Animated grain | `strength:0.01` normalized RGB, `size:1` master pixel, `luminance_weight:0.7` |
| Optional optics | `aberration_px:0`, capped at **1.5 master/delivery pixels** before preview scaling |
| Optional atmosphere | `light_leak:null`, `dust:null`, `scratches:null`; enable with texture option objects |
| Delivery | `denoise:0` pixels; `sharpen:{"radius":0.7,"percent":15,"threshold":2}` |
| Preview scaling | `delivery_scale:1` for the master, 0.25 for the CLI preview; spatial radii scale once |

Finish order is numeric grade → linear-light bloom/halation → vignette → animated luminance-weighted grain → optional aberration/atmosphere → denoise/sharpen. Motion blur precedes this stack. Grain and atmosphere use deterministic seed/frame addressing; render order does not advance a shared random generator. Normalized leak radius stays normalized, while particle radii and pixel drift scale with the output.

When `brand_colors` is supplied, `Renderer.brand_grade_report` compares quantized 8-bit RGB grade test patches in **CIELAB D65 ΔE76**. Every swatch must remain at or below **6**; a failure stops rendering. The report includes before/after hexes, per-patch drift, maximum, metric and scope. It measures the numeric grade only. Surface modulation, shadows, vignette, bloom and grain still need full-frame brand inspection; do not advertise the chart as proof that every on-screen mark preserves exact color.

## 8. Chunking, resume, encoding and evidence

Use a new output folder for every changed input set. The checkpoint fingerprints scene contents, local assets/fonts/masks, compositor code, engine version, Pillow/NumPy versions, scale and sampling. A supplied `--audio` file is also hashed. Missing or changed inputs invalidate reuse instead of silently mixing old and new frames.

```bash
python3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-chunks --start 0 --end 90 --chunk-frames 15
python3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-chunks --start 90 --end 540 --chunk-frames 15 --resume --encode
```

`--start` is inclusive and `--end` exclusive. The second command can encode because the combined verified coverage is `[0,540)`. Keep each sandbox picture pass at or below 60 seconds of picture; each `--chunk-frames` interval is also capped at 60 seconds. Choose smaller ranges/chunks after measuring the real frame cost. A checkpoint interval is not a shot boundary.

### Optional local frame workers

`--workers 2` through `--workers 8` render independent global frames in local Python processes; the default is `--workers 1`. Select a count after measuring the scene's time and memory use. A worker initializes the same validated profile/scene and renders all temporal samples, geometry, type, grain and finishing for its assigned frame. No duplicated hold frame, reduced resolution or missing blur sample is substituted. Static source rasters and held data endpoints are cached independently of moving camera/plane geometry.

```bash
python3 skills/direct-mental-world-motion/scripts/render_scene.py project/scene.json --out project/render --workers 6 --chunk-frames 24 --start 0 --end 1440
python3 skills/direct-mental-world-motion/scripts/render_scene.py project/scene.json --out project/render --workers 4 --chunk-frames 24 --start 1440 --resume --encode
```

The parent process is the sole checkpoint/manifest writer. Workers write unique atomic PNGs and return their actual hashes, dimensions and frame diagnostics. The parent records completed global indices, which may arrive out of order, and performs the same final input/frame checks before encoding. Worker count does not change the picture fingerprint; a verified partial render can resume with another count or serial execution. Regressions compare PNG bytes and per-frame evidence across serial, parallel, chunked and repaired runs.

On a budget stop, pending tasks are cancelled and already running atomic frame writes finish. A PNG not received and recorded by the parent remains untrusted and is rerendered on resume. POSIX hosts use local fork workers; hosts without fork use spawn through the guarded CLI entrypoint. Worker initialization errors, invalid source data and asset changes preserve an incomplete checkpoint and fail visibly.

Use `--time-limit-seconds 45` to budget the run after input validation and initial checkpoint preparation. Python rendering stops between frames, finishing the currently active frame. The remaining budget is also passed to FFmpeg encoding, video/audio verification and FFprobe metadata subprocesses; a timeout interrupts those processes, preserves verified frames, removes the incomplete temporary encode and records an incomplete resumable result. The CLI exits with code 3 for a budget stop. An individual Python frame, initial hashing and checkpoint cleanup are not hard-killed at the deadline. Resume the same immutable project with `--resume`; preserve the same preview/sampling/audio options. Exit 0 means the requested range completed, so also inspect the manifest's total coverage and status before claiming a whole film.

Frames are atomic PNGs under `frames/frame_00000000.png`; checkpoint records contain their actual hashes, dimensions and measured frame diagnostics. Resume checks each recorded PNG and rerenders missing/corrupt entries. It rejects changed fingerprints, invalid frame indices and unsafe output metadata/frames paths. An unrecorded file from an interrupted chunk is rerendered rather than trusted as evidence. Source hashes are checked again after rendering.

The output folder contains `checkpoint.json`, `finishing.json`, and `render_manifest.json` or `preview_manifest.json`. `--encode` adds `film.mp4`; `--encode final.mp4` selects another filename in that folder. An encode destination must end in `.mp4`, cannot replace its audio input or traverse a symlink, and cannot overwrite an existing file unless it is the hash-verified previous export recorded by that checkpoint. Output metadata and logs also reject symlinks. Complete verified frame coverage is required before encoding. Use `--audio assets/voice/mix_master.wav` for the actual aligned delivery mix; a scene's metadata reference alone does not select an audio input.

```powershell
py -3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-windows --ffmpeg "C:\Tools\FFmpeg\bin\ffmpeg.exe" --ffprobe "C:\Tools\FFmpeg\bin\ffprobe.exe" --encode
```

Tool-path resolution follows [production-tiers.md](production-tiers.md): explicit arguments, then `FFMPEG_PATH`/`FFPROBE_PATH`, `FFMPEG`/`FFPROBE`, then PATH. Pass actual native executables, not `.bat`/`.cmd` shims or command strings. Subprocesses use argv, not a shell.

Encoding uses H.264 High, `yuv420p`, CRF **16** by default (`--crf 14` through `18`), square pixels, BT.709 limited-range conversion/tags and `+faststart`. A supplied mix is resampled to 48 kHz stereo, padded to picture coverage if required, and encoded as AAC at requested **320 kb/s**. This is the encoder's target bitrate, not a claim that every AAC stream has an exactly constant observed bitrate. Keep the separate measured narration master for the formula; delivery padding does not alter narration T. A silent example remains silent.

The encoder writes a unique temporary MP4, then sequentially decodes every video frame to verify frame count, a constant-rate presentation grid beginning at zero, dimensions, square pixels, pixel format and each frame's BT.709/range metadata. FFprobe, when present, checks stream/profile metadata; without it, the full decode's FFmpeg input header verifies H.264 High and requested audio presence/codec. Rounded header duration is never substituted for exact frame/PTS evidence. A supplied audio stream must be AAC at 48 kHz and also passes a full sequential audio decode with contiguous sample positions from zero. Its actual decoded sample count is recorded; AAC codec padding can extend that count beyond the authored PCM length.

MP4 atom order is inspected for faststart before the temporary encode replaces the final destination. Input and frame hashes are checked again after encoding, so a visible MP4 file alone is not completion evidence: require the manifest's complete status and matching fingerprint/hash. The report stores the output hash, commands, metadata route and both decode results. Logs are retained as `encode.log`, `decode.log`, and `audio_decode.log` when audio is present.

## 9. Implementation limits and required review

This engine implements 2.5D planes, explicit information graphics and finishing. It does not invent missing artwork, align narration automatically, generate a human performance, measure perceived quality, prove stock ownership or decide which shot is narratively unique. Supply the appropriate measured and reviewed inputs.

Passing and foreground match-cut validity requires visual boundary inspection in addition to schema validation. Technical tests cover numerical composition, determinism and output integrity; they cannot certify good direction. Review one full-resolution frame per shot, every boundary window, decisive contact/settlement sequences and actual small-size copy. Listen separately when possible; successful audio decoding and meter readings are not a listening review. Keep the existing formula, semantic layers, uniqueness, continuity and brand gates intact, and use the Documentary Grade rubric to disclose any craft category below target.
