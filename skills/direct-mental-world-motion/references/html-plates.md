# Optional local seekable HTML plates

## Contents

1. Select the optional route.
2. Bind the brand and content once.
3. Make every frame independently seekable.
4. Export and verify alpha.
5. Composite supported plates.
6. Match the native Tier B graphics.
7. Record evidence and limitations.
8. Sources and licence.

## 1. Select the optional route

Use HTML/CSS/SVG for a graphic when an **already installed local** renderer and browser provide a concrete benefit: a chart with exact layout, a quote card, a route, a counter or measured captions. Author the same meaning and styling for the Python path. The optional framework never becomes a runtime dependency of the ordinary Tier B film.

This guide adapts the deterministic-rendering and catalogue concepts of the Apache-2.0 HyperFrames framework. Use only its existing local CLI. No browser editor, hosted render, account setup, chat integration or remote runtime service is part of the workflow. The user need not acquire another tool to finish the film.

Confirm the installed CLI version, local browser, FFmpeg, package files and font coverage before selecting it. A repository URL or a command in upstream documentation is not an installed capability. Consult the installed command's help and retained version; source verification below does not claim that this host executed that version.

Keep composition HTML, scripts, styles, fonts, data and images local. Do not reuse an upstream demo containing a remote script or stylesheet. In particular, the audited data-chart example loads a script from a CDN; only its conceptual separation of chart data, timed reveal and numeric labels is adopted here.

## 2. Bind the brand and content once

Use `direction/look_profile.json` with schema `documentary-look-profile/1` as the only source of brand styling. The builder, validator, native renderer and working plate exporter implement this binding. A native scene selects it with `look_profile`; an interchange specification uses the same local path and the exporter validates all profile assets before drawing.

Resolve palette roles, licensed font paths, texture/material choices, component skin, easing/move speed, transition preferences, finishing amounts and sound character from the same validated profile used by the film. A project preparation step may embed those resolved values into local CSS variables or a local JSON object, but it must retain the profile path/hash and be regenerated when the profile changes. Do not maintain an independent theme file with manually copied brand values.

Keep content separate from appearance: exact text, citations, dataset values, units, map coordinates and word times come from the approved script/research and timing records. The profile controls their presentation, not their factual value. Use the same component identifier and content data for HTML and Python versions.

Load actual local font files and await their readiness. Inspect the chosen glyphs and dimensions; browser font fallback must fail review rather than silently change the identity. Keep logo vectors separate from typeset copy. Do not reconstruct a supplied logo as text.

Place the graphic inside explicit local bounds with documented transparent padding, safe-area margins and its intended final screen anchor. Use the profile's text/background combinations and contrast corrections. Rounded corners, line widths, texture density and highlighted words are profile decisions, not properties of a borrowed template.

## 3. Make every frame independently seekable

Evaluate each requested frame from exact time: frame `f` at rational FPS `P/Q` means `t = f * Q / P`. Use the original master clock for all scene/transition handles. Record any conversion between master time and a component-local interval.

Derive every visible state from `t` and the seed. Counters compute their current value from their declared endpoints. A route reveals a fraction of its total arc length. A caption selects its word by interval and position in the transcript, not by looking up the repeated word's spelling. A timeline's reveal must not change the underlying event spacing or invent intermediate evidence.

The audited framework supports paused timelines with absolute positions, finite browser animations and an `hf-seek` event for custom canvas or 3D drawing. Use the appropriate documented mechanism for the installed version. Await asynchronous work through its completion barrier before capture. Do not advance an animation from real elapsed time or rely on a previous frame having executed.

Register a timeline only after local fonts, media and required scene construction are ready. Measure layout before animation, not repeatedly during an update callback. Avoid two timelines writing the same property. Keep randomness seeded and independent of request order. Do not use unbounded loops, timer-driven motion or a capture barrier that waits for a future animation tick controlled by the renderer.

Match word emphasis to the actual aligned starts within the existing two-frame tolerance. Maintain the minimum read hold through entrances, exits and any overlapping transition. HTML layout does not exempt a graphic from the fixed craft rules. Apply sound cues at the same ledger events; plate generation must not create its own soundtrack or independently move a cue.

For a browser-rendered transition, keep the six existing semantic meanings and explicit boundary ownership. An attractive full-screen effect from a catalogue is not an additional transition meaning or evidence of shot uniqueness.

## 4. Export and verify alpha

### Working native-pixel handoff

The local `export_native_plate.py` adapter uses the actual compositor's
`render_component` and `render_type` functions. It produces real RGBA PNGs,
`plate_checkpoint.json`, `plate_manifest.json` and `index.html`. There is no
second CSS theme or browser-font substitution. Use a complete
`documentary-native-plate/1` specification such as the example in
[documentary-components.md](documentary-components.md#exact-native-rgba-plates-for-local-html3d-composition).

```bash
python3 skills/direct-mental-world-motion/scripts/export_native_plate.py project/plates/route.json --out project/plates/route
python3 skills/direct-mental-world-motion/scripts/export_native_plate.py project/plates/route.json --out project/plates/route --resume
```

The outer `start_frame`/`end_frame` defines an exported global half-open range,
up to sixty seconds of picture. The inner native `spec` retains its own exact
animation and word intervals, so transition handles and held endpoints export
without retiming. Integer/rational FPS and seed are preserved. `kind` is
`component` or `text`; `spec.size` is the exact alpha-plane resolution.

Every frame is actually rendered at its requested global time, saved atomically
as RGBA PNG and recorded with its hash, dimensions and source diagnostics.
Resume verifies those files and repairs missing or corrupt frames. A changed
profile, asset, source specification, native code or vector decoder refuses
reuse. The sequence is **source-space** material/type; the film's common grade,
grain, vignette and other finishing run once after final composition.

The transparent local viewer exposes an explicit completion barrier:

```javascript
await window.__PLATE_READY__;
await window.renderFrame(120);
```

`renderFrame` and its `seekToFrame` alias accept only exported integer global
frames. The function loads that exact PNG, awaits its decode and rejects an
out-of-range or superseded request. It uses no wall clock, animation tick,
remote font, hosted code or soundtrack. A local Tier A renderer can await this
function before capture or consume the PNG sequence through its supported
image/texture-sequence route. Inspect alpha conventions and final color handling
in that actual renderer. The adapter does not claim that a particular optional
HyperFrames/browser/three.js installation was executed.

Tests compare decoded RGBA bytes to direct native source output at start,
mid-action, settled and held global frames, including reverse/repeated requests.
A separate local JavaScript harness executes the viewer's seek contract; it is
identified as a seek test, not a browser screenshot or alpha-capture review.

### Optional installed framework exports

The pinned framework source documents these local export formats:

| Output | Use | Limitation |
|---|---|---|
| RGBA PNG sequence | Lossless frame interchange and alpha inspection | Requires an explicitly supported downstream sequence adapter for moving layers |
| VP9 WebM | Transparent video intermediate | Decoder selection matters when inspecting alpha |
| ProRes 4444 MOV | Transparent editing intermediate | Selecting a 4:2:2 profile discards alpha |
| H.264 MP4 | Opaque review or film delivery | Does not carry the intended transparency |

Leave the HTML/body and unused composition area unpainted when alpha is required. A transparent capture flag cannot remove an opaque page background. Keep shadows inside sufficient transparent padding so they are not clipped.

When a verified local `hyperframes` executable is already on the path, the audited CLI supports these commands from the authored project directory:

```bash
hyperframes lint
hyperframes check
hyperframes render --format png-sequence --output plates/graphic-frames
hyperframes render --format webm --output plates/graphic.webm
hyperframes render --format mov --output plates/graphic.mov
```

Select one required interchange format; these examples are alternatives, not a requirement to render all three. Use an absolute native executable path if the tool is not on the path. Do not substitute an install-on-demand invocation. The source confirms these options at the pinned revision; check an older installed version before using them.

The MOV default described upstream is ProRes 4444. The `hq`, `422`, `lt` and `proxy` ProRes profiles are opaque 4:2:2 formats. Never label one an alpha plate. For VP9 WebM inspection, the upstream documentation gives the alpha-aware local decode:

```bash
ffmpeg -c:v libvpx-vp9 -i plates/graphic.webm -frames:v 1 -pix_fmt rgba plates/graphic-alpha-check.png
```

Inspect the result over contrasting backgrounds and compare with an original PNG-sequence frame. A reported `yuv420p` pixel format alone neither proves nor disproves WebM alpha. Also inspect partly transparent edges, shadow falloff, holes and any unintended full-frame rectangle.

Deliver display-ready sRGB PNG plates and document their alpha convention. Keep the shared brand grade and full-frame finishing in the film pipeline so they run once. If the browser has already applied material shading or a local effect, record it separately and test the final result through the brand chart and full-resolution film review.

## 5. Composite supported plates

An image layer uses exactly one local source. Set `path` for a still.
For moving RGBA artwork use `image_sequence` with the generated local
`manifest` and an integer `start_frame`. Choose an explicit outside policy
for handles. A directory, filename pattern or movie path alone cannot define
the source clock. The native reader verifies every PNG against the manifest
and rechecks the selected bytes on decode. Keep the declared pregrade
state with the source. Do not grade a prepared asset twice.

For a supported static handoff, export the desired settled graphic state to a PNG, retain the exact state/time and import it as a separate plane. Author its entrance, camera parallax, settlement and exit with compositor transforms. Split a title, highlight, document and shadow into independent plates when they must move independently. A screenshot of the entire composition is not a substitute for the required depth layers.

For counters, progressive routes, word highlights and charts that animate internally, prefer the native Python components in Section 6. Do not replace internal animation with a single frozen snapshot while claiming equivalent motion. The sequence adapter reads source pixels on integer master frames while
plane transforms and the camera keep their subframe sampling. Check alpha,
nonzero offsets, handle coverage and the last usable frame in the actual
composite. See [the sequence tests](../tests/test_image_sequence.py).

If a complete local Tier A renderer composes animated plates directly, preserve the same ledger, look-profile hash and all review gates. Report its real capabilities and actual export. The mandatory Python alternative must remain independently runnable without that renderer.

## 6. Match the native Tier B graphics

Reuse the actual components in `scripts/compositor/components.py` and exact-font type in `scripts/compositor/typography.py`. Their scene fields, timing endpoints and limits are documented in [compositor.md](compositor.md).

| HTML graphic purpose | Existing Tier B equivalent | Shared content and timing requirement |
|---|---|---|
| Newspaper headline | `newspaper_headline` | Exact masthead/date/deck; clearly label fictional evidence |
| Marked document | `document_callout` | Exact source text and source label; same word/highlight intervals |
| Quotation | `quote_card` | Exact authorized wording and attribution |
| Route | `map_route` | Same SVG/point/GeoJSON line geometry and endpoint; preserve disconnected subpaths |
| Count-up number | `counter` | Same start/end values, units, precision and final frame |
| Timeline | `timeline_bar` | Same events and quantitative spacing |
| Comparison | `comparison_split` | Comparable units, periods and source values |
| Lower third | `lower_third` | Same identity/caption and safe-area placement |
| Data chart | `data_chart` | Existing nonnegative zero-baseline bars; use this supported form for both versions |
| Chapter card | `chapter_card` | Exact chapter identifier/title, profile numeral/display/text roles and global rule reveal |
| Original title sting | `title_sting` | Exact supplied vector, profile-base backing tile, brand settlement and protected reading hold |
| End card | `end_card` | Exact supplied vector, approved closing copy/CTA and a clean final hold |
| Timed captions | `text` with `words` and `highlight` | Same aligned times, transcript positions, read hold and highlight style |

Route support is limited to the documented SVG path commands and GeoJSON LineString/MultiLineString; do not imply a geographic projection engine. For unsupported data visualization or map geometry, precompute honest local geometry from approved data or choose a supported representation. The renderer must never silently discard unsupported data.

Set appearance explicitly from the validated profile. Do not rely on historic component fallback colours or fonts when producing a branded film. Both paths must use the same palette roles, actual font files, spacing/skin, motion personality and finish. The same fixed requirements for depth, atmosphere, timing, blur, readable type, sound coverage and review apply.

Compare the same start, mid-action and settled frames, plus complete boundaries. Check wording, numeric endpoints, spatial relationships, font identity and emphasis timing. A separately authored browser graphic can rasterize text differently from Pillow; appearance must agree at the intended viewing scale without claiming byte-identical pixels. The native PNG handoff does supply byte-identical decoded source-plane pixels at the same global frame. Subsequent Tier A transforms, alpha interpretation, color handling, temporal sampling and final finishing still require review.

## 7. Record evidence and limitations

Keep the authored HTML/CSS/JS, the local asset and font manifests, the profile hash, renderer/browser versions, exact FPS/frame range, export settings and source/output hashes. Retain local-tool reports and the first concrete error if a route fails.

Check deterministic seeking at repeated and reverse-order times, all graphic endpoints and readability at native and phone preview sizes. Review the integrated exported movie, not only the browser preview. Use [quality-triage.md](quality-triage.md) and [final-export-evidence.md](final-export-evidence.md) with unchanged uniqueness, continuity and contact requirements.

Distinguish source-verified framework support from executed native verification. The native exporter and its RGBA/seek tests are executable local code. No claim that HyperFrames was installed, ran offline or produced a correct plate follows from that native verification. Report unsupported sequence imports, missing local tools, unsettled async work, unreviewed motion and unverified browser alpha rather than replacing them with a nominal pass.

## 8. Sources and licence

Original-wording adaptation of the local framework concepts inspected at [heygen-com/hyperframes commit c328763ae0f2a1eac694273d1e92cd7d3062bbe6](https://github.com/heygen-com/hyperframes/tree/c328763ae0f2a1eac694273d1e92cd7d3062bbe6):

- [CLI package](https://github.com/heygen-com/hyperframes/blob/c328763ae0f2a1eac694273d1e92cd7d3062bbe6/packages/cli/package.json): local executable and package licence.
- [Rendering guide](https://github.com/heygen-com/hyperframes/blob/c328763ae0f2a1eac694273d1e92cd7d3062bbe6/docs/guides/rendering.mdx): export formats, transparency and decoder qualifications.
- [Runtime guide](https://github.com/heygen-com/hyperframes/blob/c328763ae0f2a1eac694273d1e92cd7d3062bbe6/skills/hyperframes/references/runtimes.md): absolute-time seeking and readiness.
- [Seek dispatcher](https://github.com/heygen-com/hyperframes/blob/c328763ae0f2a1eac694273d1e92cd7d3062bbe6/packages/core/src/runtime/adapters/seek-dispatch.ts): asynchronous completion contract.
- [Data-chart concept](https://github.com/heygen-com/hyperframes/blob/c328763ae0f2a1eac694273d1e92cd7d3062bbe6/registry/blocks/data-chart/data-chart.html) and [caption guidance](https://github.com/heygen-com/hyperframes/blob/c328763ae0f2a1eac694273d1e92cd7d3062bbe6/skills/hyperframes/references/captions.md): data/reveal separation and word/group timing.

The upstream framework and local CLI declare Apache-2.0, copyright 2026 HeyGen, Inc. The exact text is retained in [third_party/licenses/HeyGen-hyperframes-LICENSE.txt](../../../third_party/licenses/HeyGen-hyperframes-LICENSE.txt). No upstream executable code, catalogue assets or runtime package is copied by this guide. No root NOTICE file exists at the inspected revision; unrelated test-media notices do not apply because those assets are not used. Adoption scope belongs in [SOURCE_NOTES.md](../../../SOURCE_NOTES.md).

## Deterministic HTML motion and clip seeking

Use the following checks for a local browser plate or a Remotion composition.
The motion recipe stays portable across both paths.

1. Animate transforms, opacity, clipping and filters only. Fix the layout
   once. Never animate top or left. Use translate for travel and transform
   origin for pivots. Test small text at the actual output size.
2. Pre-hide future elements at frame zero before styles, fonts or media
   resolve. Set the intended visible opacity explicitly on the end keyframe
   and on a seek into the settled state. An element hidden by CSS must have
   a visible state of its own.
3. Load repeated imagery from one local source and apply it as CSS
   backgrounds on separate positioned elements. Specify the fit and position
   for each use. Wait for decoded images and fonts before capturing.
4. Compute a clip's local time from the selected master frame minus the
   composition start, then add its source trim. Give nested video about
   0.05 seconds of media beyond the last needed sample. Clamp only the
   media lookup. Keep the approved master duration and shot boundaries.
5. Prepare all seekable video with every frame a keyframe. For example,
   for an opaque local source use the following local intermediate.

   ```bash
   ffmpeg -i source.mov -map 0:v:0 -an -c:v libx264 -crf 12 -g 1 -bf 0 -pix_fmt yuv420p seeking.mp4
   ```

   This example discards alpha. Keep a verified RGBA sequence for a plate
   that needs transparency. Wait for a seek to finish before reading pixels.
6. Enable temporal motion blur at the root. Sample all continuous planes
   and the camera at the same exposure times and clamp at cuts. Do not
   average unrelated frames across the edit or soften held posterized frames.
7. Round a cut down once with `floor(seconds * fps)` using exact time
   values. Use the same integer for all layers. The outgoing range ends
   immediately before that frame and the incoming range starts on it.
   Check cut minus one, cut and cut plus one, then seek backwards and
   compare with the same three sequential renders. Confirm the first
   frame contains no ghost elements and the last local sample is present.
