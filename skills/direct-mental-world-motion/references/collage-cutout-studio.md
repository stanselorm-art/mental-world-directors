# Collage cutout studio

Prepare a verified local source into separable, brand-treated assets before animating it. `scripts/collage_cutouts.py` supplies six working modes with Python, Pillow and NumPy; video extraction and export use local FFmpeg and FFprobe. Existing OpenCV and licensed local matting weights can accelerate specific operations. The studio never installs software, downloads a model, adds a service or changes the production's subject policy.

The output is a prepared asset package. Its `provenance.json` always retains `gate1: "unreviewed"`. Inspect the actual assets on light and dark backgrounds, at the size used in the film. A successful command, nonempty alpha or matching checksum does not establish clean hair, complete fingers, truthful context or permission to depict a person. Follow [style-modes.md](style-modes.md), [asset-sourcing.md](asset-sourcing.md) and the existing production gates.

## 1. Source and adaptation record

The integrated source is **Paul Dantas, `99phx/documentary-collage-motion`, commit `c2c32f4f26680fad736008cfea066403c24473c7`, MIT, copyright 2026**. The exact upstream files are:

- `skills/documentary-collage-motion/scripts/roto_studio.py`;
- `skills/documentary-collage-motion/references/04-cutout-and-rotoscoping.md`;
- `skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md`.

The retained notice is at the repository root under `third_party/documentary-collage-motion/LICENSE`; `SOURCE_NOTES.md` and its source manifest record the integration. Keep that notice with redistributed adapted code. The upstream MIT grant does not establish the licence of a photograph, video, font or model weight file.

| Material carried into this implementation | Treatment here |
|---|---|
| Erosion, Gaussian feather and the alpha remap; three-octave deckle; selective colour; Telea reconstruction; adaptive temporal weights; all-intra exports | Adapted craft algorithms, with brand roles and local-only execution replacing fixed colours and downloader factories. |
| Physical contact/drop shadows and paper-puppetry joint guidance | Implemented with explicit geometry and profile-derived style; no anatomical recognition is claimed. |
| Source manifests, input rechecks, PNG pregrade receipts, markerless-provider replay, atomic publication and sequence manifests | Original integration code using this project's existing validators. |
| NumPy connected components/hole filling, bounded distance calculation, multiscale diffusion, editable parent-aware puppet evaluator and encoded-alpha checks | Original local implementations that make the required fallback and verification paths work without the heavier libraries. |

This guide is an English operational description of the implemented contracts. Upstream example palettes, platform-specific font paths, blanket quality claims and automatic model acquisition are not production instructions for this repository.

## 2. Inputs, permissions and the actual look

The public source argument is an object, not a loose image path:

```python
source = {
    "manifest": "project/assets.json",
    "asset_id": "subject",
}
```

`assets.json` uses the existing `mental-world-assets/1` schema. Every selected asset has its actual SHA-256, source kind/creator/locator and explicit derivative/commercial-use permissions. Licensed or public-domain assets require local evidence and its hash. An owned asset requires a truthful ownership declaration or evidence. The loader checks all manifest entries; selection checks the actual record and bytes again.

Still modes accept `photo`, `cutout` or `texture`. `roto_video` requires the additive `video` kind. Supplied masks use `mask`. Official logos retain their separate identity/vector route; this studio does not automatically key or distort them.

Pass the real validated `look_profile.json`, either as a local path or an object returned by `load_profile()`. The selected profile supplies paper, ink, shadow colours and opacity, material strength and puppet motion defaults. Exact information text remains a compositor responsibility, using the licensed profile fonts. The neutral `#808080` background is a matting convention for a source plate, not a replacement brand palette.

For `era_split`, select the asset's actual chapter with `look_chapter` or `--look-chapter`. Its grade and materials remain attached to the prepared source. A source intentionally carried across eras retains its original treatment under the explicit preservation policy below.

The studio retains input records, image orientation/ICC handling, source and output hashes, code hashes and Python/Pillow/NumPy versions. Before publishing it rechecks all selected assets and masks, provider originals/evidence, any actually used model and licence files, the profile's assets and the processor source files. A changed input stops publication. Outputs are staged locally and moved into a **new or empty** directory only after the complete operation succeeds. Existing results are preserved.

## 3. A complete local example

Run the following commands from `skills/direct-mental-world-motion`. This creates original schematic verification art and a real manifest with calculated hashes. It uses an illustrative default profile; a commissioned production must pass its approved creator-brand profile instead.

```bash
python - <<'PY'
import hashlib
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, "scripts")
from build_look_profile import build_profile
from look_profile import load_profile

root = Path("cutout-example")
root.mkdir()  # Preserve any earlier example instead of replacing it.
profile_path = root / "direction/look_profile.json"
build_profile(output=profile_path, look_preset="parchment_scrapbook")
profile = load_profile(profile_path)

image = Image.new("RGB", (128, 96), "#808080")
draw = ImageDraw.Draw(image)
draw.rectangle((43, 27, 84, 80), fill=profile["palette"]["primary_accent"])
draw.ellipse((51, 7, 76, 34), fill=profile["palette"]["paper_ink"])
source = root / "subject.png"
image.save(source)

mask = Image.new("L", image.size)
mask_draw = ImageDraw.Draw(mask)
mask_draw.rectangle((43, 27, 84, 80), fill=255)
mask_draw.ellipse((51, 7, 76, 34), fill=255)
mask_path = root / "subject-mask.png"
mask.save(mask_path)

def entry(path, identity, kind):
    return {
        "id": identity, "path": path.name, "kind": kind,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source": {"kind": "procedural", "creator": "Example project",
                   "locator": "Original schematic artwork drawn in this guide"},
        "rights": {"status": "owned", "license": "Original example artwork",
                   "allows_derivatives": True, "allows_commercial": True,
                   "attribution": "",
                   "owned_declaration": "This project authored these geometric source images."}
    }

manifest = {"schema": "mental-world-assets/1", "project_use": "commercial",
            "assets": [entry(source, "subject", "photo"),
                       entry(mask_path, "subject-mask", "mask")]}
(root / "assets.json").write_text(json.dumps(manifest, indent=2) + "\n")
(root / "mask-options.json").write_text(json.dumps({"mask": "subject-mask"}) + "\n")
PY

python scripts/collage_cutouts.py \
  --manifest cutout-example/assets.json --asset subject \
  --look-profile cutout-example/direction/look_profile.json \
  --mode clean --options cutout-example/mask-options.json \
  --out cutout-example/clean

python scripts/collage_cutouts.py \
  --manifest cutout-example/assets.json --asset subject \
  --look-profile cutout-example/direction/look_profile.json \
  --mode split25d --options cutout-example/mask-options.json \
  --out cutout-example/diorama
```

The explicit example mask prevents the identity's own colours from affecting extraction. In real work, register the user's actual source and permission evidence, then inspect the matte against that source. Do not reuse the example's ownership declaration for somebody else's material.

## 4. API and command-line contract

```python
process_cutout(
    source, output_dir, look_profile, mode="clean", mask=None, *,
    look_chapter=None,
    method="auto", model=None,
    key="#808080", key_tolerance=0.1, key_softness=0.05,
    erode_px=1, feather_px=0.8, border_px=16,
    placement="ground", seed=0,
    inpaint="auto", temporal="auto",
    start=0, duration=None, fps=None, width=None,
    parts=None, animation=None,
    source_alpha_role="auto",
    pregrade_policy="error", pregrade_reason=None,
) -> dict
```

| Argument | Supported values and meaning |
|---|---|
| `mode` | `clean`, `torn_paper`, `selective_color`, `split25d`, `roto_video`, `puppet_parts`. Use underscores exactly. |
| `method` | `auto`, `alpha`, `mask`, `colorkey`, `rembg`. Explicit selection fails when its required input is unavailable. |
| `mask` | An ID in the source manifest; a separate `{manifest, asset_id}` reference; or a video list containing exactly one such reference per extracted frame. |
| `erode_px` | Integer 0, 1 or 2. Default 1; 2 tightens an edge. Zero is an explicit preservation/diagnostic choice that still needs visual inspection. |
| `feather_px` | Finite 0–4 px; default 0.8. The `(alpha − 10) × 255 / 235` remap retains opaque interiors while smoothing the boundary. |
| `border_px` | Finite 14–18 px; default 16. Relevant to torn-paper outputs. |
| `placement` | `ground`, `desk` or `wall`, used for separate clean/torn shadows. |
| `seed` | Nonnegative integer for reproducible paper texture. |
| `inpaint` | `auto`, `opencv` or `numpy`. Used by `split25d`; explicit unavailable OpenCV fails. |
| `temporal` | `auto`, `flow` or `blend`. Used by video; explicit unavailable flow fails. |
| `start`, `duration` | Nonnegative start seconds and positive duration seconds. Omitted duration processes the available interval through its end. |
| `fps` | Positive integer/decimal, rational string such as `30000/1001`, or `{numerator, denominator}` with positive integers. Video defaults to the actual probed average rate. |
| `width` | Optional integer at least 2 for video extraction. Height preserves aspect and is selected by FFmpeg. |
| `source_alpha_role` | `auto`, `silhouette` or `padding`; see the alpha rules below. |
| `pregrade_policy` | `error` or `preserve_existing`. Preservation requires a nonblank `pregrade_reason`. |

The CLI accepts `--manifest`, `--asset`, `--look-profile`, `--look-chapter`, `--mode`, `--out`, `--options` and `--image-provenance`. `--options` loads a local JSON object with the API's optional controls. Source, output, profile, mode and chapter use their explicit CLI flags; putting those keys in the options object is rejected. Paths in API manifest references resolve as local paths from the caller's working directory. Asset/evidence member paths remain confined to their containing manifest.

The existing `prepare_cutouts.py` route remains available:

```bash
python scripts/prepare_cutouts.py \
  --manifest cutout-example/assets.json --asset subject \
  --mode clean --look-profile cutout-example/direction/look_profile.json \
  --mask-asset subject-mask --feather-px 0.8 \
  --out cutout-example/compatibility-clean
```

Its Python API adds `mode`, `look_profile`, `look_chapter` and `collage_options`. Omitting mode and profile keeps the original cutout implementation and outputs. The opt-in dispatcher carries the caller's existing cleanup controls: `erode_px + choke_px` becomes the studio's single erosion amount, subject to its 0–2 range, and the supplied legacy feather amount is retained. Set `--feather-px 0.8` or provide the explicit studio option when using the collage recipe through this compatibility entry point. `collage_options` can override the mode-specific controls; it cannot replace the explicit source/output/profile/mode/chapter arguments.

## 5. Alpha, supplied masks and local models

Automatic selection follows this order:

1. Genuine existing transparency.
2. A supplied mask.
3. A configured, already-present local model when its inference packages are installed.
4. The NumPy colour key, using `#808080` by default.

A fully opaque RGBA file does not establish an extracted silhouette. Existing partial opacity is preserved rather than multiplied by itself. When another backend supplies coverage, the source alpha is combined once. User masks are never stretched: still masks must match the EXIF-oriented source; video masks must match the **actual extracted frame before codec padding**. A requested video width therefore changes the required mask dimensions. Supply matching prepared masks or omit that rescale.

Video thresholding at 65, morphological close and largest-contour hole filling occur **before** temporal stabilization. The final feather/remap retains continuous temporal coverage; it does not threshold the result back to a binary silhouette. This order is covered by a test that compares final produced PNGs against an otherwise identical no-temporal control.

### Fitted source padding

An image fitted into a larger transparent canvas can contain an opaque grey rectangle inside the transparent margin. That margin is not a subject matte. With actual ImageSession evidence, the studio checks the output hash, retained original hash, original dimensions and original alpha before classifying the margin as padding.

Attach the reference in the source object:

```python
source = {
    "manifest": "project/assets.json",
    "asset_id": "registered-prepared-image",
    "image_provenance": {
        "path": "image-session/provenance.json",
        "sha256": provider_provenance_sha256,
        "asset_id": "the-exact-image-session-request-id",
    },
}
```

Calculate `provider_provenance_sha256` from the actual file. Here `image_provenance.path` is relative to the selected asset manifest's directory. The request ID can differ from the ID used to register the resulting image in that manifest.

Without this evidence, an opaque rectangle with transparent surroundings is kept as existing alpha and flagged for inspection. A genuine rectangular document must not lose grey ink or clothing by an automatic guess. `source_alpha_role="padding"` explicitly tells the studio that the source's alpha is only padding; a supplied mask or key can then extract the subject. `silhouette` explicitly preserves the source's real alpha interpretation.

### Optional local inference

Only configure a model after its existing local weights and licence have been checked for the project. This object illustrates the actual configuration fields:

```json
{
  "method": "rembg",
  "model": {
    "path": "models/birefnet-general.onnx",
    "license_path": "models/birefnet-general-license.txt",
    "license_confirmed": true,
    "kind": "birefnet-general"
  }
}
```

The files named here must already exist. Optional `sha256` and `license_sha256` fields pin expected bytes in addition to the measured hashes. Permitted kinds are `birefnet-general`, `u2net_human_seg` and `u2net_custom`. Without an explicit kind the new studio selects BiRefNet for stills and human U2Net for video. The legacy custom-weight API remains supported.

The adapter selects an installed session class and overrides its weight-path hook with the verified local file. It never calls the downloader factory. Workers deny Python network audit events, disable supported telemetry and use `CPUExecutionProvider` with one intra/inter-op thread. A process lock serializes inference across callers. Missing packages on an automatic route lead to the disclosed key fallback; an explicit `rembg` request requires its configured local files and usable runtime. A module's presence or an inspected API is not evidence that inference succeeded.

Colour keying does not recognize subject semantics. Neutral-grey subject surfaces can disappear; use a proper mask or an available verified model and inspect the result. Largest-contour filling deliberately solidifies the main subject and removes detached specks. Review thin props, separated fingers, holes that should remain open and multiple disconnected subjects before approving its use.

## 6. Grade once, then retain the source treatment

Raw PNG pregrade receipts are verified against decoded RGBA pixels and transform identity **before** orientation, colour conversion, masking or geometry edits. A marker attached to changed pixels is rejected. EXIF orientation is recorded and the resulting image is restamped. An ICC conversion that would change already-pregraded RGB is rejected; rebuild from the retained unprepared original.

An unprepared source receives the selected chapter's light numeric pregrade. The finished composition still receives its master grade. The source key's neutral grey is protected during preparation so the key remains usable. Derived cutouts, puppet frames and video tracks receive updated pixel-bound receipts; masking or padding does not apply another colour transform. New torn paper is prepared separately and then composited with the prepared subject.

For existing no-preset profiles, the explicit studio uses the same 0.18 numeric preparation blend as ImageSession. Old markerless ImageSession outputs are accepted only when their retained original, whole-image fit and recorded numeric recipe reproduce **every actual output channel**. The studio binds a receipt to those verified existing pixels and applies no additional pregrade. A provenance declaration alone is insufficient.

If a prepared source belongs to another grade/chapter, the default is an actionable failure. To carry that exact treatment intentionally, pass `pregrade_policy="preserve_existing"` with a concrete `pregrade_reason`. The original grade identity remains in the source marker; requested grade/chapter and the reason are recorded separately. The current sequence manifest identifies the requested profile/chapter, while its PNG receipts retain the actual source treatment. Do not relabel preserved pixels as newly regraded.

## 7. Six output packages

Every mode writes `provenance.json` and an `outputs` inventory with actual file hashes and sizes. Raster entries include dimensions and mode; prepared rasters also carry their pregrade receipt. The provenance file is not included in its own hash inventory.

| Mode | Files and coordinate contract |
|---|---|
| `clean` | `cutout.png`, `mask.png`, `contact_shadow.png`, `drop_shadow.png`, `checkerboard.png`. Shared padded canvas; `geometry.source_origin` gives the exact original-image offset. |
| `torn_paper` | `torn_paper.png`, `mask.png`, `contact_shadow.png`, `drop_shadow.png`, `checkerboard.png`. Same explicit padding convention, with a brand-paper deckle outside the subject. |
| `selective_color` | `selective_color.png`, `mask.png`. Original dimensions; opaque RGB subject/background composition. The background is fully desaturated before the final master. |
| `split25d` | `hero_cutout.png`, `hero_torn.png`, `bg_clean_inpainted.png`, `bg_bw_inpainted.png`, `alpha_mask.png`, `checkerboard.png`. All four picture layers preserve original dimensions and coordinates. The torn version stays on that canvas; review edges near the source boundary. |
| `roto_video` | `frames_in/`, `frames_rgba/`, `frames_background/`, `foreground.sequence.json`, `background.sequence.json`, `fg_alpha.webm`, `bg_source.mp4`, `checkerboard.png`. Matching output tracks share dimensions, frame count, trim and exact FPS. |
| `puppet_parts` | `parts/<id>.png`, `puppet_rig.json`, `puppet_frames/frame_<index>.png`, `puppet.sequence.json`, `checkerboard.png`. Full-size source-coordinate parts, editable pivots/parents and actually evaluated animation. |

The clean/torn contact ellipse is anchored to measured subject support, not inferred anatomy. Ground placement supplies a contact shadow plus a drop; desk/wall placement supplies the directional shadow and an empty contact layer. Inspect the anchor at the actual point of contact. Keep shadows separate in the composition so their depth and relationship remain editable.

`split25d` reconstructs pixels hidden behind the selected subject. OpenCV Telea is used only when present and selected; otherwise multiscale NumPy diffusion plus a soft blur fills the hole. Known surrounding pixels are preserved. The NumPy result is explicitly marked `lower_quality_reconstruction`. Neither method reveals what was really behind a person or object. It may smear architecture, lettering or fine texture; repair or disclose the reconstruction after inspecting parallax at its maximum offset.

## 8. Rotoscoping, exact clocks and text behind a subject

Example options for an already-registered video:

```json
{
  "start": 1.25,
  "duration": 2.5,
  "fps": {"numerator": 30000, "denominator": 1001},
  "width": 1280,
  "temporal": "blend"
}
```

```bash
python scripts/collage_cutouts.py \
  --manifest project/assets.json --asset licensed-clip \
  --look-profile project/direction/look_profile.json \
  --mode roto_video --options project/roto-options.json \
  --out project/prepared/clip-01
```

Register the actual clip as `video` with its source evidence before this command. The stage extracts the requested interval, measures coverage in those decoded dimensions, stabilizes it, prepares colour, then adds any required even-size padding **only to the right and bottom**. Supplied masks retain their original extraction coordinates. Source frames remain available under `frames_in/`.

With OpenCV, backward optical flow maps current pixels to the previous frame's mask. Stable differences use 0.35 previous coverage; larger disocclusions use 0.08. Without OpenCV, the same adaptive blend works without motion compensation and is labelled `numpy_temporal_blend`. Inspect fast edges and newly revealed regions. The provenance records measured changed-coverage counts and the final alpha statistics.

The foreground is VP9 alpha WebM; the background is H.264 MP4. Both use all-intra encoding and contain no audio. The original clip retains its source audio for the separate sound workflow. Verification inspects every encoded frame's actual keyframe flag and picture type, exact reported rate, count, dimensions and timestamp error. The allowed timestamp tolerance is the larger of 1 ms and 2% of a source-frame interval; the actual maximum is recorded.

Foreground alpha is decoded explicitly through `libvpx-vp9`. A pixel-format tag or `alpha_mode` alone is insufficient because another VP9 decoder may omit alpha. Empty and opaque alpha must remain exact; feather samples may differ by at most one 8-bit code value in the encoded export. The prepared PNG masks remain the exact raster source.

Each `documentary-raster-sequence/1` manifest contains exact rational FPS, dimensions, count, `RGBA` foreground or `RGB` background mode, ordered index/path/hash rows, original asset and manifest identity, rational `start_seconds`, extraction count, requested profile hash and chapter. PNG member paths stay inside the manifest directory.

Use native scene image layers with mutually exclusive static `path` or `image_sequence`:

```json
{
  "kind": "image",
  "image_sequence": {
    "manifest": "prepared/clip-01/foreground.sequence.json",
    "start_frame": 90,
    "outside": "error"
  }
}
```

This is the image-source portion of an authored layer; retain its normal ID, geometry, depth and shot timing. Use the paired background manifest with the same master `start_frame` and outside policy. The consumer validates every source PNG before fingerprinting and chooses a discrete source raster from the nearest integer master stamp using exact rational rate conversion. Camera and plane geometry can still be sampled smoothly through exposure. See [tactile-props-and-sequences.md](tactile-props-and-sequences.md) for complete scene and native-export usage.

For text behind the subject, order the actual composition as **background track → native brand type → foreground track**. The background track is the matching original view, not an inpainted replacement. Keep paired transforms and clocks aligned and inspect the entire word/subject interaction for legibility. Tier A can consume the all-intra media; the native renderer consumes the verified PNG sequences. Both remain subject to the same final-film evidence gates.

## 9. Authored paper puppets

The studio does not detect anatomy or fabricate hidden limbs. Supply at least two real part selections and their exact original-coordinate joint pivots. Parts are painted in list order, from back to front. Each part uses one mask reference or one polygon; roles are `head`, `torso`, `arm` and `prop`. The role describes the authored rig, not recognition performed by the program.

This complete options object fits the 128 × 96 schematic example above:

```json
{
  "mask": "subject-mask",
  "parts": [
    {"id":"body", "part":"torso", "polygon":[[40,27],[88,27],[88,84],[40,84]], "pivot":[64,66]},
    {"id":"head", "part":"head", "polygon":[[48,5],[80,5],[80,38],[48,38]], "pivot":[64,30], "parent":"body"},
    {"id":"held", "part":"prop", "polygon":[[70,38],[89,38],[89,55],[70,55]], "pivot":[76,45], "parent":"head", "amplitude_degrees":0}
  ],
  "animation": {"kind":"two_step", "fps":12, "duration_seconds":0.5}
}
```

Save it as `cutout-example/puppet-options.json`, then run:

```bash
python scripts/collage_cutouts.py \
  --manifest cutout-example/assets.json --asset subject \
  --look-profile cutout-example/direction/look_profile.json \
  --mode puppet_parts --options cutout-example/puppet-options.json \
  --out cutout-example/puppet
```

Parent transforms actually carry child joints and held props. A zero local prop rotation therefore still follows its parent. Missing parents, cycles, out-of-bounds pivots, empty selections and duplicate/unsafe part IDs fail explicitly. Uncovered source pixels are measured in the rig report for review.

`micro_rotations` defaults to 30 fps and 1.5 seconds, with three associated-alpha temporal samples over a half-frame shutter. Moving-part amplitude defaults to 4–8 degrees from the profile's overshoot; period derives from its speed. Torso and held-prop carriers default to zero local motion. `two_step` defaults to 12 fps, alternates two actual poses at source ticks, and uses no temporal smear. Optional part fields are `amplitude_degrees`, integer `period_frames`, `phase_radians` and a two-angle `pose_degrees` list. Pivots remain original pixels; normalized pivots are also recorded for interchange. Leave enough source-canvas margin for rotations and inspect for clipped parts.

## 10. Optional Blender props — Tier A

Use the verified local Tier A route from [production-tiers.md](production-tiers.md#4-prepare-blender-inputs-in-system-python). Prepare textures, cutouts and masks in **system Python first**. Blender's bundled Python must not be assumed to contain Pillow or NumPy; its script loads the prepared image files.

For a multi-part prop:

1. Enable transparent film and an RGBA output format.
2. Use AgX and its medium-high-contrast look when that exact option is present in the installed, supported Blender version. Verify the actual selected values; do not silently label another transform as AgX.
3. Arrange three area lights: a warm key, restrained fill and cooler rim. Derive the light/material colours from the brand's approved temperature and palette intent, then inspect the rendered plate against the master grade. These are motivated light relationships, not a universal brown/blue palette.
4. Parent **every** sub-mesh, including handles, fasteners and moving decorative pieces, to one Empty before applying the prop's tilt/rotation. Preserve world matrices during parenting. Move or rotate the common rig so coaxial parts remain attached.
5. Render transparent style frames at the actual moved positions. Check edges, contact/shadow geometry and alignment before animation, and keep the plate FPS/frame range bound to the master timeline.

This Blender Python pattern demonstrates the parenting operation on the selected actual prop meshes:

```python
import bpy

scene = bpy.context.scene
parts = [obj for obj in bpy.context.selected_objects if obj.type == "MESH"]
if not parts:
    raise RuntimeError("Select the complete actual prop before creating its rig")
rig = bpy.data.objects.new("DocumentaryPropRig", None)
scene.collection.objects.link(rig)
for obj in parts:
    world = obj.matrix_world.copy()
    obj.parent = rig
    obj.matrix_world = world
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
```

The script intentionally fails if the installed version does not expose the named colour-management option. Record the actual Blender version, lighting, material inputs and selected view settings with rendered evidence. This optional path does not replace the complete native cutout/diorama route, and source advice about another machine's render speed is not a performance measurement here.

## 11. Checks and limits

Run the focused suites from the repository root:

```bash
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_collage_cutouts.py -v
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_cutouts.py -v
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_asset_manifest.py -v
```

The studio tests produce real files and exercise all six modes, separate shadows, exact bounded distance, reconstruction, permissions, source mutation, alpha priority, provider padding, markerless pregrade replay, unchanged prepared pixels, puppet hierarchy and animation, and both entry points. Actual FFmpeg tests inspect paired all-intra exports, decoded alpha, fractional FPS and nonzero trimming. Dedicated regressions prove that an odd-size user mask is accepted before padding and that temporal smoothing changes the **final produced PNG coverage**. A separate producer → consumer → native transparent-plate proof checks paired sampling, source-grade idempotence and exported alpha.

Controlled model-adapter tests and a real cross-process lock test verify construction and serialization. They are not neural inference. When packages or weight files are absent, report that real model performance and fine-detail matting remain unverified. The NumPy path is fully executable; its semantic segmentation and hidden-background limitations remain visible in its provenance.

Inspect every actual prepared cutout and prop at Gate 1. Reject unintended opaque boxes, colour fringes, lost hair/fingers/props, unmotivated holes, clipping, generated lettering and misaligned parts. For photo reconstruction, inspect the largest planned parallax displacement. For video, review moving edges through the full relevant interval, not just its first frame. Keep failures and corrections. Preparation, checksum verification and codec measurements supply technical evidence; artistic and factual acceptance require the existing review process.
