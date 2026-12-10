# Documentary components: content, timing, sound and brand skin

Use the twelve original local graphics and the sixteen [collage components](#16-physical-collage-components) as **separable planes inside a directed shot**. A rendered card is not a complete shot and does not provide three meaningful depth groups or atmosphere by itself. The examples use original fictional content so they can be exercised without external assets or unsupported real-world claims.

All colours, exact fonts, materials, edge treatments, motion personality and sound identity come from `look_profile.json`. The examples intentionally contain content and layout values only. Read [brand-look-system.md](brand-look-system.md), [compositor.md](compositor.md), [documentary-grade.md](documentary-grade.md) and the main [documentary recipe](documentary-recipe.md).

## Contents

1. Shared scene and timing contract
2. Native rendering and the local Tier A interchange route
3. Document callout
4. Newspaper headline
5. Quote card
6. Map route
7. Counter
8. Timeline bar
9. Comparison split
10. Lower third
11. Data chart
12. Chapter card
13. Title sting
14. End card
15. Component review and evidence
16. Physical collage components

## 1. Shared scene and timing contract

A scene uses schema `mental-world-compositor/1` and sets a local `look_profile` path relative to the scene file. The `scripts/render_scene.py` route loads and validates the profile before rendering. Put an example below into a shot's `layers` array and add its scene identity/placement fields:

```json
{
  "id": "evidence-sheet",
  "kind": "component",
  "role": "foreground",
  "component": "document_callout",
  "size": [960, 540],
  "font_size": 46,
  "label_size": 22,
  "title": "Fictional operating memo",
  "text": "The pilot needs a public ledger.",
  "source": "Original demonstration text",
  "start_frame": 96,
  "end_frame": 120,
  "x": 960,
  "y": 540,
  "z": -600,
  "scale": 0.8,
  "keyframes": [
    {"frame": 96, "x": 1120, "opacity": 1},
    {"frame": 108, "x": 960, "opacity": 1},
    {"frame": 228, "x": 960, "opacity": 1}
  ]
}
```

This is a layer, not a standalone scene. At 24 fps its entrance settles at frame 108 and the example holds through frame 228; design the surrounding background, causal midground, atmosphere, shot range and outgoing transition explicitly. Keep the complete visible copy readable for its real word count. Source-plane `size` and font size express the authored hierarchy; the profile supplies the actual licensed font and brand skin. Check transformed screen bounds at the largest camera scale.

| Field | Contract |
|---|---|
| `component` | One of the original twelve or an opt-in collage graphic. Use the distinct scene recipe contract for groups with multiple planes. |
| `size` | Positive integer source-plane `[width,height]`. Reserve room for labels and the profile's padding/edge treatment. |
| `font_size` | Positive integer source-pixel size for the main copy. A component does not silently shrink, crop or rewrite overflowing text. |
| `label_size` | Optional positive integer source-pixel label size. If omitted, the native component uses `max(12, round(font_size × 0.55))`. |
| `start_frame`, `end_frame` | Integer **global** frames, start inclusive and end exclusive. A progressive value reaches its final state at `end_frame - 1`. Defaults are start 0 and a two-second interval rounded to frames. |
| Scene placement | `id`, `kind:"component"`, `role`, `x`, `y`, `z`, scale/rotation/opacity and global keyframes follow the compositor contract. Component progress is separate from a plane's entrance/exit. |
| Source evidence | Keep the real claim/data/quotation/asset records in the research and provenance ledger. A drawn `source` label is visible copy, not an automated fact check. |

**Animation windows do not automatically hide a component.** A finished counter stays at its final number; a route stays complete. Static callouts, headlines, quotes, comparisons and lower thirds need authored layer keys when they should enter or exit. Chapter cards animate their accent rule; title/end cards animate the rule and the supplied logo's slide/fade. Their main copy is present unless explicit word-reveal cues are supplied. They still need authored shot/layer lifetime and complete reading holds.

Profile mode binds `display` to headlines, comparisons and chapter/title/end headings; `text` to callouts, quotes, routes, timelines, lower thirds and small labels; `numerals` to counters, chart values and chapter numbers. Content fields never supply a replacement brand font or colour. Brand easing remaps progress within the authored interval. Numerical values, route completion and alpha remain bounded; spatial overshoot never invents a chart value.

Use the fixed reading minimum of **0.25 seconds + 0.3 seconds per visible word**, or a longer approved minimum. Include essential attribution, source/date and labels in the reading plan. The hold begins after motion/occlusion has settled, and it must survive the outgoing boundary. When one read spans several genuinely distinct shots, record and verify an uninterrupted read group; repeated copies of the same card are not new shots.

### Sound contract

Components describe picture. They do not secretly create or mix audio. Map each visible graphic action to an explicit cue with `visual_id`, its `graphic.<component>` type, a global cue frame, category, gain and source/seed. `sfx_kit.py`, the score and `mix_audio.py` load the same validated look profile. The category suggestions below remain material-appropriate while timbre, brightness, pitch, reverb and gains change with the brand.

For an impact or click, place the measured sound peak on the visible event. Give anticipatory risers an explicit start/release and preserve their tails. A spoken consonant takes precedence over an ornamental tick. If two graphics share one physical action, document the shared cue instead of duplicating full-volume effects.

## 2. Native rendering and the local Tier A interchange route

The ordinary Python route is complete and requires no browser. For a component-only sample:

```python
from pathlib import Path
from compositor.components import render_component
from look_profile import load_profile

profile = load_profile("work/project/direction/look_profile.json")
spec = {
    "component": "counter",
    "size": [960, 540],
    "font_size": 76,
    "label_size": 24,
    "from": 0,
    "to": 120000,
    "prefix": "$",
    "label": "Fictional demonstration total",
    "start_frame": 96,
    "end_frame": 144
}
plane = render_component(
    spec, frame=143, fps=24, seed=17,
    asset_root=Path("work/project"), look_profile=profile
)
plane.save("work/project/counter-settled.png")
```

Run that code with `skills/direct-mental-world-motion/scripts` on Python's import path. The result is the component plane before the film's shared finishing pass. The scene renderer adds depth, camera, temporal blur and the complete finish in the proper order.

### Exact native RGBA plates for local HTML/3D composition

`scripts/export_native_plate.py` exports these same native component pixels as an RGBA PNG sequence with source/profile hashes and a seekable local HTML viewer. Use it when an already installed Tier A compositor or local HTML scene needs the graphic. This is a working parity route: it reuses the native result rather than maintaining a second independently styled implementation.

Save this complete interchange specification as `work/project/plates/route.json`:

```json
{
  "schema": "documentary-native-plate/1",
  "look_profile": "../direction/look_profile.json",
  "kind": "component",
  "spec": {
    "component": "map_route",
    "size": [960, 540],
    "font_size": 36,
    "label_size": 24,
    "title": "Illustrative fictional route",
    "points": [[0, 80], [30, 25], [65, 50], [100, 10]],
    "start_frame": 96,
    "end_frame": 144
  },
  "fps": 24,
  "start_frame": 96,
  "end_frame": 168,
  "seed": 17
}
```

```bash
python skills/direct-mental-world-motion/scripts/export_native_plate.py \
  work/project/plates/route.json \
  --out work/project/plates/route
```

The plate's outer interval exports global frames 96–167, including the final route hold; its inner component reaches the endpoint at frame 143. The generated viewer exposes `renderFrame(globalFrame)` as a completion Promise. Await it before capturing a requested frame. Repeated and reverse-order seeks must show the same source pixels. For a text plane, use `kind: "text"` with the native exact-text specification instead.

Keep transparent margins, partly transparent edges and original logo pixels. Inspect plates over contrasting fields. An isolated component, text or group plate does **not** bake the film's grade, grain, vignette or other shared finishing: apply that stack once after composition. A browser screenshot that has already received the full grade cannot be graded again while claiming the same identity.

The film's native scene path continues to render internal component animation directly. Do not assume its ordinary `kind:"image"` layer imports an animated sequence merely because an exporter produced one; use native components in Tier B and the actual supported sequence/texture mechanism in the verified Tier A renderer. A single settled PNG is a static handoff, not an internally animated chart.

A separately authored local HTML/CSS or three.js graphic must accept the same content, exact local fonts, profile roles, master clock and seed. Match the native start, middle and settled states, all numeric endpoints and full handoffs. Browser text rasterization may differ; do not claim byte identity for a separately rendered implementation. Reusing the exported PNG at the same frame supplies exact native source-plane pixels before any subsequent Tier A transforms. Read [html-plates.md](html-plates.md) and [threejs-plates.md](threejs-plates.md) for local capabilities, alpha and source limits.

---

## 3. `document_callout`

**Purpose.** Isolate an exact document statement, its context and source while an adjacent mechanism explains its consequence. It is native text on a material plane; it does not fabricate an authentic scanned page.

**Content/schema.** `text` is the exact excerpt. Optional `title` and `source` are visible labels. `words`, `highlight` and `reveal_words` use native text's full token-alignment contract; every supplied word interval must match its visible token in order, including repeated words and punctuation. The profile replaces the highlight style/colour with its own chosen treatment.

```json
{
  "component": "document_callout",
  "size": [960, 540],
  "font_size": 46,
  "label_size": 22,
  "title": "Fictional operating memo",
  "text": "The pilot needs a public ledger.",
  "source": "Original demonstration text",
  "start_frame": 96,
  "end_frame": 120
}
```

**Timing/easing.** A readable starting entrance is a 0.35–0.8 s document slide, with the profile's easing and an attached contact shadow. The native callout text itself is static unless word cues are supplied. After settlement, hold all essential copy for its full reading budget. Apply an emphasis within ±2 frames of the verified word start, preserving its actual alignment method.

**Sound.** `graphic.document_callout` pairs with `paper_rustle`; a restrained `mechanical_click` may support a separate exact-word emphasis. Organic and digital brands still read their own timbre and gain from the profile.

**Do / don't.** Keep the full source and qualification in the ledger; show enough context to avoid reversing meaning. Keep a scanned supplied original as a separate licensed image when authenticity matters. Do not pass typeset reconstruction off as a photograph, clip quoted wording, or highlight a different claim from the narration.

**Tier A parity.** Export the native callout at the same global word frames. A local HTML version must preserve the excerpt, source, exact text font, line breaks and highlight intervals. Its fitting policy may not shorten the quotation to mimic a native frame.

---

## 4. `newspaper_headline`

**Purpose.** Present a real supplied headline with verified provenance, or an unmistakably fictional publication device for an illustrative story. A masthead/date is evidence-bearing copy.

**Content/schema.** `text` is the main headline. `masthead`, `date` and `deck` are optional strings; the implementation's omitted masthead is `FICTIONAL NEWS`. Always provide the intended identity explicitly in production. No newspaper photograph or licensed publication logo is implied by the typesetting.

```json
{
  "component": "newspaper_headline",
  "size": [960, 540],
  "font_size": 58,
  "label_size": 22,
  "masthead": "FICTIONAL DISPATCH",
  "text": "The missing ledger",
  "deck": "An original demonstration story",
  "date": "Fictional issue 01",
  "start_frame": 96,
  "end_frame": 120
}
```

**Timing/easing.** The component is a static page layout. Author a 0.35–0.8 s page/print entrance and a readable settlement using the profile's motion. A camera push may continue slowly without making the headline blur or leave safe bounds. Plan the deck/date hold as part of the copy budget.

**Sound.** `graphic.newspaper_headline` uses `page_turn`; use `camera_shutter` only for an explicitly staged photo-print action. Sound follows the page contact or flip, not the existence of a newspaper-looking rectangle.

**Do / don't.** Mark fictional headlines plainly and retain exact real wording/date when supplied with rights. Do not invent a real front page, add a sensational unsupported headline, or imply that a decorative date proves when an event happened.

**Tier A parity.** Native RGBA export preserves the display font, paper texture, masthead hierarchy and edge treatment exactly. Separate HTML must reproduce the same information hierarchy and line breaks while keeping the exact supplied copy.

---

## 5. `quote_card`

**Purpose.** Let an exact, sourced statement land with its attribution and sufficient reading time. The card should support the argument, not replace context with a dramatic fragment.

**Content/schema.** `text` is the exact quotation or explicitly labelled fictional wording; `attribution` is the visible speaker/source string. There is no automatic quotation lookup, authorship verification or quote-mark insertion.

```json
{
  "component": "quote_card",
  "size": [960, 540],
  "font_size": 44,
  "label_size": 24,
  "text": "Trust needs a record.",
  "attribution": "Original fictional demonstration line",
  "start_frame": 96,
  "end_frame": 120
}
```

**Timing/easing.** Use a quiet 0.35–0.6 s entrance or an already settled reveal. The static quote remains visible until the scene/layer changes. Give the text and attribution their complete read; a deliberate silence may strengthen the moment without reducing other craft requirements.

**Sound.** `graphic.quote_card` uses a soft `paper_rustle`. A separate restrained type cue is optional when a verified word is emphasized. Do not place a loud hit over the quote's most important syllable.

**Do / don't.** Preserve material qualifications, ellipsis meaning and speaker context. Inspect the last readable frame of both quotation and attribution. Do not manufacture a statement by a real person or let an outgoing wipe splice it into unrelated text.

**Tier A parity.** Use the same text font, exact line wrapping, attribution and hold. Native plates give identical source-plane pixels; separate browser layout must fail rather than silently choose a fallback family.

---

## 6. `map_route`

**Purpose.** Reveal a supplied or clearly fictional route by distance along its actual line. A route may connect evidence, places or a diagrammed mechanism without claiming a full geographic map.

**Content/schema.** Provide **exactly one** of `path` (SVG path string), `points` (coordinate array), or inline `geojson`. Optional `view_box:[x,y,width,height]` fixes bounds; `flip_y` controls orientation; `title` is visible copy. The profile supplies route line weight and accent. SVG supports M/L/H/V/C/Q/Z, including relative forms; GeoJSON supports LineString, MultiLineString and a Feature wrapping one of those. Unsupported commands and geometry fail explicitly.

```json
{
  "component": "map_route",
  "size": [960, 540],
  "font_size": 36,
  "label_size": 24,
  "title": "Illustrative fictional route",
  "path": "M 0 80 C 25 0 60 0 100 80",
  "view_box": [0, 0, 100, 100],
  "flip_y": false,
  "start_frame": 96,
  "end_frame": 144
}
```

**Timing/easing.** Start with a 1–2 s line reveal followed by a readable destination hold, adapting to narration. The profile controls bounded progress. The route reaches its exact endpoint at frame 143 in this example. Curves are sampled and revealed by arc length; disconnected subpaths stay disconnected. Default GeoJSON y orientation is flipped, while plain SVG/points are not.

**Sound.** `graphic.map_route` maps to a low-level `ratchet`; use a restrained arrival `mechanical_click` at the declared destination if that is a separate action. A slow route can use one quiet designed event spanning its motion rather than a tick on every pixel.

**Do / don't.** Record coordinates, projection and geographic source when factual. This renderer fits coordinates; it is not a projection engine. Label schematic or fictional geometry. Never draw a false connector across subpaths or let dramatic speed imply an unsupported travel time.

**Tier A parity.** Reuse the same sampled geometry, view box, orientation, arc-length fraction and end frame. Native plates provide exact line pixels; separate browser/SVG geometry needs an endpoint and disconnected-subpath comparison.

---

## 7. `counter`

**Purpose.** Reveal a final, supported amount while making units and interpretation explicit. The changing number is presentation, not a fabricated time series.

**Content/schema.** Use numeric `from` and `to`; compatibility aliases are `start_value`/`end_value`, then `start`/`end`. Prefer the unambiguous `from`/`to` names. Strings `prefix`, `suffix`, and optional `label` control copy. `decimals` is an integer 0–8, and `grouping` is boolean. Numeric formatting uses decimal half-up rounding.

```json
{
  "component": "counter",
  "size": [960, 540],
  "font_size": 76,
  "label_size": 24,
  "from": 0,
  "to": 120000,
  "prefix": "$",
  "suffix": "",
  "decimals": 0,
  "grouping": true,
  "label": "Fictional demonstration total",
  "start_frame": 96,
  "end_frame": 144
}
```

**Timing/easing.** Use a 0.8–2 s count window suited to the spoken figure; here the exact `$120,000` appears at frame 143 and remains. Ease from the profile, clamp progress and hold the final number through its spoken emphasis and reading budget. Reverse counts are valid when their meaning is explicit; an overshoot beyond the supported figure is not.

In profile mode, the displayed numeral is selected at the output-frame centre for every shutter sample of that exposure. The card and camera retain fractional motion samples; two different digit strings are never averaged into one blurred numeral. Raster-cache phases use the same centre clock, including a one-frame count. The original global interval and exact `end_frame - 1` endpoint remain unchanged. Diagnostics record both the physical progress clock and `numeral_frame`/`numeral_progress`.

**Sound.** `graphic.counter` uses a quiet `typewriter` family. A selected endpoint tick/impact may replace continuous chatter when the number is consequential. Record the endpoint cue rather than assuming the synthesis duration establishes synchronization.

**Do / don't.** State currency, scale, period and whether a figure is an estimate. Keep those facts in the ledger. Do not imply intermediate displayed values are observed data, crop a digit, confuse thousands with millions or change precision between narration and the final state.

**Tier A parity.** Match numeric endpoints, easing, rounding mode, separators, sign, unit copy and last animation frame. JavaScript's ordinary rounding may differ from decimal half-up; reuse the native sequence or implement and test the exact formatter.

---

## 8. `timeline_bar`

**Purpose.** Put events into an honest temporal relationship and reveal progress without altering their spacing.

**Content/schema.** `events` is a nonempty list of objects with string `label` and either `value` or normalized `position`. For values, provide finite `min` and `max` with `max > min`; for positions, every value must be 0–1. An explicit `position` takes precedence over an event value. A title is a separate text layer, not an undocumented timeline field.

```json
{
  "component": "timeline_bar",
  "size": [960, 420],
  "font_size": 42,
  "label_size": 24,
  "min": 2000,
  "max": 2025,
  "events": [
    {"label": "2000 Pilot", "value": 2000},
    {"label": "2010 Launch", "value": 2010},
    {"label": "2025 Review", "value": 2025}
  ],
  "start_frame": 96,
  "end_frame": 144
}
```

**Timing/easing.** The baseline and labels remain available while the accent progress reveals them. Begin with 1–2 seconds across the line, then hold the relevant final event. The example positions are 0, 0.4 and 1, not evenly spaced. Use profile easing without shifting the dates themselves.

**Sound.** `graphic.timeline_bar` maps to `mechanical_click`. Cue purposeful event milestones by their actual crossing frame, or use one quiet motion sound when dense labels would become distracting.

**Do / don't.** Label a compressed or schematic chronology as such and retain exact dates/intervals in the research pack. Increase plane size or reduce label count when labels collide. Do not even-space quantitative dates while suggesting an accurate scale or introduce invented intermediate milestones.

**Tier A parity.** Match the normalized event positions, label text, baseline, progress and final state. The native sequence avoids independent browser layout changing event relationships. Check the labels at both ends for safe-area clipping.

---

## 9. `comparison_split`

**Purpose.** Place two genuinely comparable states or claims side by side with equal treatment and explicit units.

**Content/schema.** `left` and `right` are objects with string `label` and either `text` or numeric `value`. An explicit `text` takes precedence. Numeric sides share the optional `units`, `decimals`, `grouping` formatter. The component does not normalize or fact-check disparate source periods.

```json
{
  "component": "comparison_split",
  "size": [960, 540],
  "font_size": 62,
  "label_size": 24,
  "left": {"label": "Prototype, fictional", "value": 8},
  "right": {"label": "Revision, fictional", "value": 3},
  "units": " hours",
  "decimals": 0,
  "grouping": true,
  "start_frame": 96,
  "end_frame": 120
}
```

**Timing/easing.** The native split is static. Reveal the two sides coherently, usually with a 0.35–0.6 s plane entrance, then hold both until the comparison is understood. A motivated wipe is an editorial operation with its original transition meaning, not an excuse to reveal incompatible half-words.

**Sound.** `graphic.comparison_split` uses a restrained `impact` at the actual comparison/revelation frame. If each side has its own physical entrance, map that motion separately and keep the central insight dominant.

**Do / don't.** Compare the same units, population, time basis and method, or state the difference. Keep both labels readable. Do not inflate one side's typography or scale to manufacture a data conclusion, selectively omit a qualification or compare gross and net figures without saying so.

**Tier A parity.** Match values, unit strings, labels, side order and content hierarchy. A native plane embedded in a local scene preserves these pixels; a separate HTML layout must keep equal comparison conditions and the same read hold.

---

## 10. `lower_third`

**Purpose.** Identify a person, organization, location or evidence topic without stealing attention from the main hero. A real person's identity still needs truthful source/context evidence.

**Content/schema.** `text` is the primary name/topic, with optional `subtitle`. Screen placement belongs to the layer's transform; the component's name does not automatically put it in a safe lower-screen position.

```json
{
  "component": "lower_third",
  "size": [960, 220],
  "font_size": 46,
  "label_size": 23,
  "text": "Aster Relay",
  "subtitle": "Fictional demonstration company",
  "start_frame": 96,
  "end_frame": 108
}
```

**Timing/easing.** Start with a 0.3–0.5 s entrance and an unobtrusive exit after the complete read. The internal card is static. Use the profile's easing and inspect its transformed bottom, left and right edges at camera extremes and under actual caption/platform guides.

**Sound.** `graphic.lower_third` uses low-level `paper_rustle`; an organic brand can make the attachment feel tactile, while a digital brand changes timbre through the profile. Avoid a conspicuous whoosh under every identification.

**Do / don't.** Use the exact authorized name, title and context; reserve space for captions. Do not imply an invented role, endorsement, interview or location. A compact lower third still needs a full reading hold.

**Tier A parity.** Match the primary/text fonts, line spacing, exact name/subtitle and final screen anchor. Review the integrated scene at the actual output ratio; an isolated plate cannot establish safe placement.

---

## 11. `data_chart`

**Purpose.** Explain an approved quantitative comparison with a supported nonnegative, zero-baseline bar chart. This component deliberately has a narrow, honest data model.

**Content/schema.** `data` is a nonempty list of `{label:string,value:number}` with finite nonnegative values. Optional `max` must be positive and at least the largest value; otherwise the component uses the maximum supplied value or 1 when all are zero. Optional `title`, `units`, `decimals` and `grouping` control exact copy and numeric formatting.

```json
{
  "component": "data_chart",
  "size": [960, 540],
  "font_size": 44,
  "label_size": 24,
  "title": "Fictional queue waits",
  "data": [
    {"label": "Pilot", "value": 12},
    {"label": "Launch", "value": 18},
    {"label": "Review", "value": 9}
  ],
  "max": 20,
  "units": " min",
  "decimals": 0,
  "start_frame": 96,
  "end_frame": 144
}
```

**Timing/easing.** A 1–2 s reveal grows each bar from the true baseline to its final value using bounded profile progress. **The numeric labels show the final supplied values throughout**; the intermediate bar height is an entry animation, not an observed intermediate measurement. Hold the final chart long enough to read labels, units and the stated conclusion.

**Sound.** `graphic.data_chart` pairs with `mechanical_click`; use one completion tick or a few meaningful category cues, not a continuous sound on every animation frame. Music and effect gains come from the profile.

**Do / don't.** Preserve the zero baseline, common maximum, same units and full supplied values. Use another explicitly implemented representation for negatives, stacked series or uncertainty intervals. Do not silently discard unsupported values, crop the maximum or label a simple bar reveal as a more capable statistical graphic.

**Tier A parity.** Use the same baseline, maximum, band widths, data order, labels and final geometry. Native export guarantees the same chart plane. A separate browser library's automatic scaling must be disabled or checked against these exact values.

---

## 12. `chapter_card`

**Purpose.** Orient the viewer at a narrative turn: chronology, causal phase or a changed question. A chapter card marks structure; it is not an automatic counted shot if the composition and argument simply repeat.

**Content/schema.** `chapter_number` is an explicit nonempty string or positive integer; `text` is the exact chapter title, and `subtitle` is optional. Optional `chapter_label` defaults to `CHAPTER`; supply the exact approved label when another wording or language is required. The number uses the profile's numeral role, the heading its display role, and supporting copy its text role. Shared size/font/global-frame fields apply.

```json
{
  "component": "chapter_card",
  "size": [1280, 720],
  "font_size": 76,
  "label_size": 28,
  "chapter_number": "02",
  "text": "The missing record",
  "subtitle": "A fictional turning point",
  "start_frame": 96,
  "end_frame": 144
}
```

**Timing/easing.** The native accent-rule reveal uses profile motion and reaches its settled state at `end_frame - 1`; its default window is two seconds. Heading and number are present while the rule grows; use layer transforms for a complete card entrance. Tune a 0.6–1.5 s entrance when the narration needs it, then supply the full heading/subtitle hold outside that movement. Let the score breathe into the turn without padding the narration clock.

**Sound.** Pair `graphic.chapter_card` with `page_turn`, in the profile's material character. A chapter-aware score swell/drop belongs to the same global cue map and approved BPM.

**Do / don't.** Connect the chapter title to a real new stage in the script, and preserve numbering/title spelling. Do not substitute ornamental chapter cards for researched transitions, reuse them as fake distinct shots or shorten a necessary read to fit a beat.

**Tier A parity.** Native RGBA plates preserve the separate numeral/display/text roles and exact reveal at each global frame. A separate local title system must use the same roles, phase and settled frame, not a template's unrelated font or spring.

---

## 13. `title_sting`

**Purpose.** Establish the film's original identity after the cold open, with the approved creator brand's exact supplied logo when one exists. It must not imitate a reference channel's introduction.

**Content/schema.** `text` is the exact film title, `subtitle` is optional, and `require_logo` is an optional boolean defaulting to false. The component binds the profile's exact local SVG automatically. Without a logo, it makes an explicitly typography-only sting; `require_logo:true` rejects that missing input. There is no field that recreates a logo from a company name.

```json
{
  "component": "title_sting",
  "size": [1280, 720],
  "font_size": 78,
  "label_size": 28,
  "text": "The Missing Ledger",
  "subtitle": "An original fictional documentary",
  "require_logo": false,
  "start_frame": 96,
  "end_frame": 144
}
```

**Timing/easing.** Start with a 1–2 s deliberate reveal, then hold the final title and creator identity long enough to read. The native profile-driven accent rule and logo slide/fade settle at `end_frame - 1`; they do not create an automatic exit or automatically reveal the main title text. Supplied logo geometry/colours remain exact, backed by the profile's base material tile when needed. Scale and move the vector as an object; do not morph its approved shapes into a different trademark.

**Sound.** An original combination of `riser`, a restrained `impact`, and the profile's short sting-note pattern can establish identity. These are explicit separate cue-map/score events. Place anticipation before the reveal and the measured impact peak on its actual settlement; keep the master BPM and safe peak target.

**Do / don't.** Use an original sting composition and licensed supplied logo, preserving clear space and readable title hierarchy. Disclose a typography-only identity when no mark is supplied. Do not reconstruct a real company's mark, retype it in a similar font, recolour its source vector, copy a channel's sonic logo or claim a procedural sting is a recorded branded instrument performance.

**Tier A parity.** Reuse the native plate or the same exact SVG bytes, font files and profile-driven reveal. Native source-plane parity does not authorize a local 3D renderer to distort the mark or apply a second brand grade.

---

## 14. `end_card`

**Purpose.** Resolve the central question and offer the actual approved next action, with enough time for the closing thought to land. The end card belongs to the creator's identity and the film's argument.

**Content/schema.** `text` is the exact closing line. Optional `subtitle` and `cta` are supporting text; optional `require_logo` has the same missing-logo behaviour as `title_sting`. It uses the profile's display/text fonts, palette, texture, skin and original supplied mark.

```json
{
  "component": "end_card",
  "size": [1280, 720],
  "font_size": 72,
  "label_size": 28,
  "text": "Trust needs a record.",
  "subtitle": "An original fictional demonstration",
  "cta": "Review the evidence",
  "require_logo": false,
  "start_frame": 96,
  "end_frame": 132
}
```

**Timing/easing.** Here the accent-rule and optional logo reveal settle at frame 131; the main closing copy is already present unless word reveal is explicitly authored. The scene must retain the fully readable ending beyond that frame for the complete line/subtitle/CTA budget. A final fade is optional and must happen only after the read. The last delivered frame is a directed decision; inspect it rather than assuming the encode ends on the intended state.

**Sound.** Use the profile's original sting pattern and a restrained `sub_hit` or appropriate release at the closing action, retaining ambience and reverb tails. An ending may intentionally become quiet. A title-like cue must not obscure the last spoken line.

**Do / don't.** Deliver the promised answer, exact CTA and real contact/link copy if approved. Keep the film's subject distinct from creator endorsement. Do not add an unsupported sales claim, invent a contact destination, cut off the last word or count an extra black tail as new content.

**Tier A parity.** Match the final title/CTA, exact logo, reveal, hold and last frame. In an optional renderer, preserve the same audio duration and intentional tails; importing an alpha plate must not extend the formula's measured narration time.

## 15. Component review and evidence

For each used component, retain its source JSON, look-profile hash, local font/licence hashes, factual/fictional status, global animation/read intervals and mapped sound event IDs. Native diagnostics expose text boxes, actual font identity, numeric endpoints, route geometry or chart scale where relevant. Those are source-plane diagnostics; they do not independently prove screen-space legibility after camera movement.

Inspect start, largest motion/scale, settled state and outgoing handoff at native resolution and intended small viewing size. Check at least the following:

- Exact text, attribution, units, currency, dates, comparison conditions and final numerical values.
- Contrast and profile skin, including an ink outline where a preserved accent needs separation from paper.
- Full token highlights and the complete read through transitions, with no false word splices.
- Actual plane bounds, torn/die-cut margins, logo clear space, transparent shadows and alpha edges.
- Deterministic repeated/reverse seeking, unchanged source hashes and exact global endpoints.
- Purposeful sound-event coverage and intelligibility, with listening status recorded honestly.

Compare both brand versions with identical content where testing brand separation. The fonts, material, motion and sound should differ because of the profile, while the claim, numeric truth, required craft and exact cue endpoints remain stable. Finish and review the integrated film once; a technically correct standalone graphic cannot approve the complete sequence.

## 16. Physical collage components

The following recipes adapt concepts from Paul Dantas's MIT-licensed
`99phx/documentary-collage-motion` at
`c2c32f4f26680fad736008cfea066403c24473c7`, specifically
`references/05-typography-and-modules.md`,
`references/07-production-playbook-and-gotchas.md` and
`references/09-v2-physical-craft-and-seams.md`. Notice:
`third_party/documentary-collage-motion/LICENSE`. The raster algorithms,
compiled planes and profile-dependent interchange are local implementations.

**Choose one visual argument first.** A stack of disconnected examples is
not a directed film. Use [the metaphor matrix](visual-metaphor-matrix.md)
to select the script relationship, source it through the full image plan
and stage its physical consequence. Keep factual artwork and data registered
to their real sources. Type is authored separately; a generated document
texture supplies no factual content. For a collage treatment, the earlier
twelve components remain available where useful, but a presentation panel,
side rule, generic pill or footer cannot stand in for the physical construction.

Enable `collage_typography` when building the profile. The four additional
font roles and their source-pixel guidance are documented in
[brand-look-system.md](brand-look-system.md). Author only copy, factual data,
timing, geometric relationships and palette/font **roles**. Set the actual
master size for the type resolver. A small graphic's extent does not lower
the master reading requirement. The active look supplies the exact fonts,
stock, surface, edges, ink, line weights, easing, motion speed, overshoot
and sound character. A preset does not choose a company colour. A conventional
red pin, for example, becomes the appropriate brand accent or warning role.

### One-plane graphics

See [the graphic contracts and examples](collage-graphics.md) for complete source specifications and timing fields. For transparent graphics declare the intended carrier with `ground_role` (`base` or `paper`). Check contrast against the actual composite. Preserve the complete punched text unless a deliberate context crop was authorized; selected words and handles must always remain inside the plane.

Use `kind: "component"` with the indicated `component` ID and the ordinary
native plane placement. The eight new IDs form `COLLAGE_COMPONENTS`;
`ALL_COMPONENTS` adds them to the original twelve. Motion inside each
plane is evaluated separately from its camera and layer placement.
A shot still needs all its semantic roles and atmosphere.

| ID | Actual content and motion | Evidence to inspect and sound to map |
|---|---|---|
| `flash_word` | Supply one exact word and its one matching global word interval. A climax reserves three blank master frames before the spoken arrival; the paper remains and scale goes from 0.84 to 1 over 0.15 seconds. Only the validated one-word hard beat may use the dry exception. | Open all three blank frames, the arrival, the largest excursion and the final read. Keep the spoken consonant clear; a short physical impact belongs on the accent. |
| `typewriter_selection` | Provide an increasing typing frame per grapheme, including spaces. Keep token positions fixed as the cursor advances. Supply contiguous zero-based word indices, increasing selection steps and a 2.2–2.6× punch with its actual interval. Grow the accent field with two handles. | Inspect the first and last selected words and both handles at maximum zoom. Distinct text states must not blend in one exposure. Click on visible typing and selection updates. |
| `hand_drawn_callout` | Provide a path, points or an ellipse. Reveal by travelled stroke length in 0.32–0.42 seconds, with an optional head following the actual tangent. Keep the arrow tip or ellipse registered to the changing subject. | Check the leading tip, closure, contact and stroke contrast; run the scratch only during the visible drawing. |
| `vertical_odometer` | Use an explicit list of values and one global update frame per row. A vertical mask attenuates the neighbouring rows; displayed states jump on ticks. The camera can still move smoothly. | Inspect alignment, the complete endpoint and its hold. Never fabricate missing data between two known dates. Click once on each shown step. |
| `radar_tags` | Author ring geometry and individually timed tags with positions, sizes and copy. Rings propagate while staggered physical tags arrive; use a punched or engraved object with a visible attachment, never a generic app badge. | Check tag separation from each other and the relevant return. A sonar cue describes a return; a pop describes attachment. Separate them when they are separate actions. |
| `speech_stamp_pop` | Choose `speech` with an anchored tail, or `stamp` with a definite approach, face and contact frame. Use the correct message and an actual receiving surface. | Confirm complete lettering and enough contrast through the grade. Place the speech pop on appearance or the stamp slam on actual contact. Do not invent a quotation. |
| `ink_bleed` | Displace the real letter alpha with seeded noise, then let blur and displacement resolve into the exact dry lettering. This material reveal is not a default entrance fade. | Check the dry state against the clean mask and allow the full reading interval after it resolves. A restrained scratch should follow the visible ink travel. |
| `graphic_metaphor` | Give every node and connection a meaning. Author shapes, actual positions, timing, labels and any movements. Draw linked paths to the live endpoints as the relationship changes. | Check that the final arrangement explains the line without invented arithmetic. Map drawing, meeting and release to their own cues; a node label alone is not an action. |

### Layered scenes

See [the scene recipe guide](collage-scene-recipes.md) for source requirements, individual parameters and native group export examples.

Use a layer entry with `kind: "collage_scene"`, a unique `id`, the `recipe`
ID and a `parameters` object. An optional `rig` supplies translation, rotation
and uniform scale over global time. The compiler expands each recipe into
independently drawable planes with IDs such as `crossing::subject`. Inspect
the expanded IDs and projected corners with
`compositor.collage_scenes.plane_inventory(renderer, shot_id, frame)`.
Bind choreography, contact and ownership to the real child, not the group
name. Local image inputs can preserve the underlying path or raster-sequence
manifest, mask, fitting and pregrade declaration. Do not smuggle pregraded
pixels through an unmarked intermediate.

| Recipe | Plan and stage | Physical check |
|---|---|---|
| `four_plane_diorama` | Supply background, intermediate, hero and near occluder. The independent depth response is 0.45, 1, 1.8 and 2.3, plus the local foreground crossing. Give the crossing its complete 1.2–1.5 seconds. | The nearest blurred object exits the lens; depth movement does not expose empty edges. Map a soft whoosh to the speed peak. |
| `text_behind_subject` | Supply the cutout subject, exact headline and optionally its registered background from the same split or sequence pair. Keep both sources at the same fit and place the title between them. | The subject has a real silhouette, the background does not duplicate it and the masked headline remains intelligible. Retain the time base of a moving pair. |
| `wrapped_text_ribbon` | Use one cutout with rear arc, subject, front arc and sliding lettering. Set the band height on the subject through `band_y`; keep the visible text travel inside the curved band. | Inspect both crossings of the silhouette and both edges of the moving type. The rear arc must disappear behind the subject. A quiet paper slide may follow the band. |
| `page_book_flip` | Supply ordered page images and a separate cover. Each leaf rotates in perspective about the binding; 3–4 frames per leaf are a visual flurry, not a reading interval. Give the cover its own settlement. | Inspect the binding at edge-on rotation, the correct facing side and final cover. Cue every flip and the cover contact. Hold a required date independently. |
| `evidence_pinboard` | Supply three actual clippings, optional backing and a pin colour role. Rotate the pieces independently, draw thread between actual pin positions and rack focus to the decisive evidence. | Each line ends at its puncture. Inspect the readable state after focus settles; run the drawing scratch during each line. Do not infer a factual relationship from a decorative thread. |
| `museum_polaroid_reveal` | Choose museum or instant-print framing. Supply a picture, caption and its real timed words. Match the picture at full extent, withdraw into its aperture, then reveal the caption on the plaque word by word. | The first picture matches the source; the opening is real; the plaque and the caption remain registered. Verify the withdrawal cue and readable final caption. |
| `crumple_toss` | Supply four or five distinct sheet states and full-canvas back/front container images. Define the actual opening and landing boxes. The folded ball follows a descending arc through the opening into the hidden landing. | Inspect every fold and the instant the ball crosses the rim. The front lip masks it at landing. Crinkle on the shown states and land the impact on contact. |
| `anchor_locked_montage` | Supply a fixed alpha hero and distinct background images with an accelerating cadence. Keep the camera and hero locked while backgrounds jolt and settle. No repeated image is a new independent source. | Track the same anchor through every background change; inspect the reticle and edge coverage. Use one shutter on each visible switch. Sub-beats do not raise the formula shot count. |

### Tier A and Tier B parity

The native renderer evaluates the same component code and compiled scene planes
used to export Tier A. Use `documentary-native-plate/1` with `kind: "component"`
for a component plane. Use `kind: "group"` for ungraded, transparent, multilayer
output. A standalone group takes its master `size`, `layers` and optional camera,
sample count and total frames. To isolate an actual shot, supply its `scene`,
`shot_id` and an ordered contiguous `layer_ids` selection. A selection through a
transition that depends on both whole scenes cannot be exported as an
independent transparent group. Use `kind: "scene"` for those finished opaque
pixels. Do not apply the shared grade, blur or held-frame clock twice.

Review the source at its global start, contact, largest displacement, settlement
and the relevant cut. A depth group containing an intentionally opaque
background may cover every output pixel; transparent output is available
only where actual coverage permits it. Compare native stored RGBA, not
browser colour management or a resized screenshot. Use the existing film
finish and the [three additional evidence gates](collage-gates.md) after
composition. Component tests do not confer a film verdict.
