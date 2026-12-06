# Shared finishing for an actual still

`scripts/finish_still.py` applies the motion companion's existing texture, typography and finishing code to one local still. It adds no narration, BPM, timeline or shot-count requirement. Use it when the companion is available and its numerical finishing is useful. Basic flyer planning, local artwork production, subject policy and `scripts/check_flyer.py` remain standalone; the finisher's optional dependency must not become an installation prerequisite for every flyer.

Contents: [dependency and invocation](#dependency-and-invocation), [configuration](#configuration), [finishing parameters](#finishing-order-and-parameters), [subject and thumbnail records](#subject-and-thumbnail-records), [outputs and review](#outputs-and-review).

## Dependency and invocation

The finisher requires local Python, Pillow and NumPy. It loads the actual files from an existing `direct-mental-world-motion` companion in this order:

1. Explicit `--motion-skill PATH` or the Python API's `motion_skill` argument.
2. The `MOTION_SKILL_DIR` environment variable, when set.
3. A sibling `direct-mental-world-motion` folder beside this flyer skill in the repository layout.

Use a trusted compatible local companion; its Python modules execute in the current process. The loader checks the skill name and required files, records their paths/hashes, and does not download or install anything. A missing or incorrectly specified explicit path fails clearly instead of silently selecting a different implementation. No Blender, Node, GPU or FFmpeg is required for this finishing command. If the companion is absent, use `asset-sourcing.md` for standalone local composition and existing flyer checks; do not claim that this particular shared stack ran.

From the repository root, after the complete generator in `youtube-thumbnail.md` has created `thumbnail-demo/`:

```bash
python skills/design-mental-world-flyers/scripts/finish_still.py --image thumbnail-demo/base.png --config thumbnail-demo/still.json --out thumbnail-demo/finished --motion-skill skills/direct-mental-world-motion
```

All paths may be absolute, including paths containing spaces when quoted in a shell. Output must be a **new directory**; existing files, directories and symlinks are preserved. The equivalent Python API is:

```python
from finish_still import finish_still

report = finish_still(
    "thumbnail-demo/base.png",
    "thumbnail-demo/still.json",
    "thumbnail-demo/finished",
    motion_skill="skills/direct-mental-world-motion",
)
```

Import from the flyer skill's `scripts` directory using the project's normal module path. The API returns the same report as the CLI writes. CLI status 0 means the files were rendered and still require review; input/render errors return 2. A successful command is not a finished-art approval.

## Configuration

Use schema **`mental-world-still/1`**. `youtube-thumbnail.md` contains a complete executable fixture and full configuration, including all its finishing settings. This table defines the supported top-level fields; unknown fields, duplicate JSON keys and nonfinite values are rejected.

| Field | Contract |
| --- | --- |
| `schema` | Exactly `mental-world-still/1`. |
| `size` | `[width, height]`, positive integer pixels, at most 16,777,216 pixels. It must match the base image **after** EXIF orientation is applied. There is no implicit crop, stretch or resize. |
| `seed` | Explicit integer seed. Static texture/grain sampling uses this seed at a fixed internal frame zero. This is a reproducible still sample, not animated grain or a motion clock. |
| `style_mode` | `mental_world` when omitted, or an explicitly authorized `documentary` choice. Follow `style-modes.md`. |
| `alpha` | Default `{"mode":"reject"}` requires a fully opaque base. Use `{"mode":"matte","color":"#10292C"}` for deliberate compositing over an explicit opaque colour. Alpha is never silently thrown away. |
| `brand_swatches` | One to 32 actual opaque brand colours. The numeric grade is checked against these original swatches before publication. |
| `layers` | Explicit ordered list, including `[]` when no overlays are needed; at most 128 text/texture layers. Later records are composited over earlier records. |
| `finishing` | Shared finishing settings below; omitted entries resolve to the documented module defaults and are fully recorded in the report. `delivery_scale` must be 1. |
| `style_brief` | Optional local path; required for `documentary`. It is validated by the existing companion subject-policy validator and must agree with `style_mode`. |
| `asset_manifest` | Optional local path to the existing `mental-world-assets/1` rights/hash manifest; supply it whenever the style brief requires source assets, and when using the machine-readable asset checks. |
| `thumbnail` | Optional complete thumbnail declaration below; enables the 1280×720/one-hero/four-word checks and the exact 168×94 preview. |

Font, style-brief and asset-manifest paths resolve relative to the configuration file unless absolute. Base input is one still, not an animated file. Tagged supported images are converted to sRGB through Pillow ImageCms. Untagged RGB is recorded as an **sRGB assumption**; untagged CMYK/LAB or unusable profiles fail rather than being called properly converted. Prepare correctly tagged 8-bit sources when a different colour workflow is required. This digital pipeline does not establish print certification.

### Shared layer structure

Every layer has a unique nonempty `id`, `type`, `size:[width,height]`, optional `position:[x,y]` defaulting to `[0,0]`, and optional `opacity` from 0 to 1. Coordinates are integer native-canvas pixels. Each complete layer plane must lie inside the canvas; the renderer rejects accidental clipping. Reserve room for glyph ink and deliberate padding.

**Text:** set `type:"text"`, exact `text`, explicit local `font`, and positive integer `font_size`. Supported layout fields are `font_index`, `color`, `padding`, `align`, `vertical_align`, `tracking`, `line_spacing` and `wrap`. Padding accepts one value, `[vertical,horizontal]` or `[top,right,bottom,left]`. Alignment is left/centre/right using `"left"`, `"center"`, `"right"`; vertical alignment is `"top"`, `"middle"`, `"bottom"`. Line spacing is a multiplier of font ascent plus descent and cannot be below 1. Font names are read from the selected file; no system fallback or download occurs. Check actual glyph coverage and spelling in the rendered output. The demonstration fonts are explicitly named licensed Latin subsets, not universal language fonts.

The static interface rejects word cues, highlight animation and other motion fields. A still does not need dummy voice timing. Exact line breaks remain authored; overflowing words or glyph ink require recomposition, a changed text plane or a deliberate font-size change. Zero-opacity/invisible text cannot satisfy the visible thumbnail inventory. Retain the separate source text and permitted font files; this script does not grant a licence or automatically redistribute them.

**Texture:** set `type:"texture"`, a supported `kind` and an `options` object. An optional layer `seed` overrides the global seed for that material. Shared families are `paper`, `card`, `halftone`, `grain`, `dust`, `scratches` and `light_leak`. All accept `color`/`base_color`, `strength` and `opacity` as applicable; conflicting colour aliases are rejected. Paper/card provide seeded fine and broad fibre variation; halftone adds `spacing`, `radius`, `angle` and `dot_color`; dust adds `count`, `velocity`, `radius`, `blur`; scratches use `count`, `velocity`, `width`, `blur`; light leaks use `center`, `radius`, `drift_px_per_frame`. Velocity/drift are inherited shared material parameters but the still is sampled only at frame zero. Layer `opacity` multiplies texture opacity. All source-plane distances are pixels except the light-leak centre/radius, which are normalized proportions.

Textures are ordinary RGBA overlays, not automatic surface segmentation or an inferred material blend. A fully opaque paper plane can cover the base; choose placement, opacity and order deliberately. Prepare any photographic masking, perspective or sculptural geometry in the editable base-art pipeline. Preserve its separated layers or generator beside the finishing configuration.

## Finishing order and parameters

After all texture and text overlays, the shared stack applies **numeric grade → bloom/halation → vignette → luminance-weighted grain → optional optical textures/aberration → denoise/sharpen**. A still has no temporal motion-blur pass. Numerical choices belong in the project configuration, and the report records the resolved defaults as well as overrides.

| Group | Fields and defaults | Units and useful constraints |
| --- | --- | --- |
| `grade` | `lift:[0,0,0]`, `gamma:[1,1,1]`, `gain:[1,1,1]`, `saturation:1`, `shadow_tint:[0,0,0]`, `highlight_tint:[0,0,0]` | Normalized sRGB code-value arithmetic; scalar or RGB triples for lift/gamma/gain/tints. Lift/tints −1…1; gamma .01…10; gain 0…10; saturation 0…3. These are controls, not recommended extremes. |
| `bloom` | `threshold:.84`, `radius:8`, `strength:.07` | Highlight threshold and strength 0…1; blur radius in native pixels. Bloom operates on linearized light. |
| `halation` | `radius:7`, `strength:.025`, `color:"#ffa06a"` | Native-pixel radius, 0…1 strength, warm tint by default. Match the approved world and keep it subordinate to the subject/type. |
| `vignette` | `strength:.16`, `roundness:1.5` | Enabled strength 10–25%; 0 is a diagnostic disable. Roundness controls radial falloff. Do not use a dark edge to conceal missing composition. |
| `grain` | `strength:.01`, `size:1`, `luminance_weight:.7` | Normalized strength 0… .25; grain size in native pixels; luminance weighting 0…1. Inspect the delivery-size texture rather than maximizing noise. |
| `aberration_px` | `0` | Optional edge chromatic shift, at most 1.5 pixels. Protect letter edges and brand geometry. |
| `light_leak`, `dust`, `scratches` | `null` | Optional shared texture option objects. Leave unused families disabled; their presence is not itself craft or documentary evidence. |
| `denoise` | `0` | Gaussian radius 0…2 pixels; can remove detail as well as noise. |
| `sharpen` | `radius:.7`, `percent:15`, `threshold:2` | Unsharp-mask native-pixel radius, percent strength and 8-bit threshold. Inspect halos around type/cutouts. |
| `delivery_scale` | `1` | Required to stay 1 for the native still. The mobile preview is derived separately from the completed image. |

The brand guard measures **CIELAB D65 ΔE76 ≤ 6** on quantized 8-bit swatches before/after the **numeric grade only**. It is not ΔE2000 and does not include spatial bloom, vignetting, grain, texture overlays or resizing. A failed grade guard stops publication; reduce or correct the grade. A passing guard still requires comparing the actual image's colours and the original brand. The emitted chart has one row per swatch: original on the left, graded on the right.

## Subject and thumbnail records

An omitted style mode resolves to `mental_world`, preserving inanimate subjects. For documentary artwork, supply the explicit mode and a complete compatible `style_brief`; include the actual asset manifest/source/context evidence required by that brief. The existing validator checks declarations and evidence bindings, not historical truth from pixels. Authentic photo/cutout treatment and clearly labelled truthful nonphotographic reconstruction remain governed by `style-modes.md`. The finisher does not recognize a person secretly left inside a base image; source review and actual-image inspection remain required.

For a YouTube thumbnail, `thumbnail` contains `inventory_complete:true`, a one-entry `heroes` list and `base_visible_text`, an explicit list of every text string embedded in the base, including `[]` when absent. Each hero has `id`, `kind:"object"` or `"person"`, and `description`. A person additionally binds `subject_id` and `image_id` to the validated documentary brief. Every overlay text string is counted automatically alongside the declared base strings; more than four whitespace-delimited tokens fails the recipe. This inventory is authored evidence, not OCR or object detection. See `youtube-thumbnail.md` for complete configuration and actual preview review.

## Outputs and review

| Output | What it contains |
| --- | --- |
| `final.png` | Actual native-size RGB image with an sRGB PNG tag. |
| `editable-spec.json` | Configuration with exact resolved external font/evidence paths. Text overlays and finishing remain editable; the input base is still flattened unless its separate source planes/generator are retained. |
| `finishing.json` | `mental-world-still-report/1`, status `rendered_review_required`, `quality_pass:null`; resolved settings, input/code/runtime hashes, exact fonts/layer metadata, measured text contrast, subject results, actual input-rights coverage, output hashes, warnings and reproduction arguments. |
| `brand-delta-e.png` and `.json` | Quantized numeric-grade test chart and per-swatch measurement, with the limited scope above. |
| `preview-168x94.png` | Thumbnail-only preview: exact 168×94 canvas, proportional 167×94 content and one right-hand padding pixel. The actual content box is recorded. |

The renderer rechecks protected source, code, font and evidence bytes before publishing. It stages completed results, exclusively creates a new output folder and writes `finishing.json` as the last completion record. Do not deliver a partial directory as complete. Resource bounds include the 16,777,216-pixel canvas, 128 layers, 2 MiB JSON and 128 MiB inspected source-file limits. Change the design or asset preparation explicitly when a bound is exceeded; do not silently downscale the final artwork.

Local contrast is measured on the **final pixels** using the generated text cores and a surrounding background ring. All overlays use the conservative body threshold 4.5:1; thumbnail review additionally warns below the 7:1 design target. A ring may include later art/effects, anti-aliasing or background variation, so inspect the actual problem rather than assuming an average palette ratio applies. Embedded base-image copy lacks these generated masks and remains unverified. Measured contrast does not prove that every glyph is visible or correct, and a readable source string is not OCR evidence.

Deliver the input base's actual editable source, permitted asset/font dependencies and review records along with the output folder. The finisher intentionally does not copy licensed fonts automatically. `source_rights.inputs` and its overall status distinguish coverage of the actual base/font bytes from merely supplying a valid but unrelated asset manifest. Uncovered inputs remain unverified and retain the warning. A matched rights manifest validates recorded permissions/hashes; neither its presence nor a hash alone establishes ownership. Record unperformed rights, identity, native-frame or mobile-size review honestly. Preserve existing brand, freshness, distinct-concept and source-integrity rules and run the separate layout checker where its editable-SVG contract applies. A generated report never replaces `production-qa.md`.
