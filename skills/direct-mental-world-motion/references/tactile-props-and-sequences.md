# Tactile props and exact raster sequences

Use `tactile_props.py` to make the physical materials a shot needs, and use the native compositor to move them. Colours, licensed fonts, material strength and the selected source grade come from the verified `look_profile.json`. A prop generator produces assets and measured geometry; it does not approve their appearance or decide the film's shot count.

The paper, Polaroid and alternating broadsheet/ledger layout concepts adapt Paul Dantas's MIT-licensed `scripts/tactile_studio.py` in `99phx/documentary-collage-motion`, commit `c2c32f4f26680fad736008cfea066403c24473c7`. References `04-cutout-and-rotoscoping.md`, `06-assets-and-prompts.md` and `09-physical-animation-and-tactile-assets.md` inform the interchange and source handling. The retained notice is `third_party/documentary-collage-motion/LICENSE`. Museum mouldings, curved ribbons, occluder windows, crumple geometry and diagram conversions are original implementations of this project's brief; those functions are not present in the upstream tactile script. The manifest, validation and rational source clock are also original local code.

For extracting people or objects, preparing masks, splitting a photo and producing moving foreground/background sequences, read [the cutout studio guide](collage-cutout-studio.md). For acquisition, rights, image plans and procedural image factories, read [image sourcing and adapters](image-sourcing-adapters.md). These routes use local Pillow, NumPy and the existing media tools. They do not require a generation account, new credentials or a downloaded model.

## Generate a complete prop batch

The Python entry point is:

```python
build_props(look_profile, output_dir, jobs, *, chapter=None, seed=42)
```

`look_profile` is a local profile filename or a verified profile loaded by `load_profile()`. The generator rereads the actual profile and checks its identity. For `era_split`, select the actual authored chapter with `chapter`; a chapter determines the preparation of these source assets. Do not switch a carried prop's treatment merely because the camera has crossed a chapter boundary.

`jobs` is a nonempty JSON-compatible list. Declare every asset the story requires: there is no total-image quota. Every job needs a unique portable `id` and a supported `kind`. The optional `size` is `[width, height]`, with integer dimensions of at least 32 pixels and at most 16,777,216 pixels in one asset. Defaults are 520×624 for a Polaroid, 960×540 for sheets and ribbons, and 512×512 for the other families. Set dimensions explicitly when the shot needs a specific source coordinate system.

The seed is an integer from zero to `2**63 - 1`. Each job receives a deterministic seed derived from the batch seed and its list position. Keep the order fixed when regenerating a batch. Unknown job fields, unsupported enum values, invalid source rights and misspelled options fail instead of becoming ignored metadata.

The output directory must not exist, including as an empty directory. Generation uses a staging directory, rechecks profile and input hashes, reserves the destination exclusively and publishes `props.json` last. Earlier output is preserved. The tactile command rejects symlink paths in its input/output route.

The CLI is:

```sh
python -B skills/direct-mental-world-motion/scripts/tactile_props.py \
  --profile outputs/tactile-workshop/look_profile.json \
  --spec outputs/tactile-workshop/procedural-jobs.json \
  --out outputs/tactile-workshop/procedural-props-cli \
  --seed 42
```

For an era profile, add `--chapter` followed by a real chapter ID. A relative `source.manifest` in a CLI specification resolves relative to that specification file. The Python API receives ordinary local paths; absolute source-manifest paths make a reusable job list unambiguous.

## Supported families and strict options

The following fields are in addition to `id`, `kind` and optional `size`. Other per-job fields are rejected. Output filenames use `<id>-<role>.png`; read the manifest's role records instead of guessing which PNG is a colour plate or a mask.

| Kind | Accepted options | Actual output roles |
| --- | --- | --- |
| `polaroid` | Required `source` and nonempty `caption`; optional `tag`; `fit` is `contain` by default or explicit `cover` | `polaroid` |
| `stopmotion_sheets` | Optional `topic`, default `ILLUSTRATIVE RECORD` | `sheet_01` through `sheet_04` |
| `museum_frame` | `border_fraction` .025–.22, default .11; `mount_fraction` .015–.18, default .07; `fillet_fraction` .002–.035, default .012; `frame_role`, default `primary_accent`, must be an actual profile palette role | `frame` and `aperture_mask` |
| `sculptural_ribbon` | Optional list `shells`, with at least two strictly specified shells | `background`, `shell_01` onward and matching `ao_01` onward |
| `occluder_window` | `variant`: `mailbox`, `safe`, `bin`, `folder` or `silo`; default `bin` | `prop_back`, `opening_mask`, `prop_front` |
| `crumple_sprites` | `states` is exactly 4 or 5, default 5; optional authorized `source` | `state_01` onward and matching `crease_01` onward |
| `texture` | `texture`: `matte_paper`, `chalk_dust` or `halftone`; default `matte_paper`. `opacity` is supported only for halftone, .20–.24, default .22 | The selected texture name |
| `diagram_variants` | Required authorized `source` | `ink_on_parchment`, `chalk_on_board`, `faint_ink_overlay` |

A custom ribbon shell has exactly `center_y`, `amplitude`, `phase`, `tilt` and `half_width`. Their finite numeric ranges are respectively −.5…1.5, 0….4, −100…100, −.5….5 and .03….45. These parameters describe normalized source geometry. Palette colours and lighting material remain profile driven.

### Paper, captions and sheets

A Polaroid combines prepared brand paper, brand-font captions and a separately prepared authorized image. `contain` retains the whole image with its aspect ratio. `cover` is a deliberate crop and is recorded as such. Caption fitting preserves the entire supplied text or fails; it does not silently truncate the caption. The tag uses the numerals font role and the caption uses the display role.

The four sheet backgrounds alternate broadsheet and ledger structures. Their mastheads are visibly invented: `FICTIONAL FIELD NOTES A`, `ILLUSTRATIVE LEDGER B`, `FICTIONAL FIELD NOTES C` and `ILLUSTRATIVE LEDGER D`. Ledger marks are illustrative. No generated sheet claims to be a real newspaper or historical account.

Each rotated sheet is rendered on a larger canvas before cropping, so its delivered source rectangle stays opaque. Metadata named `text_before_rotation` describes layout before that rotation; it is not a final screen-space glyph box. Inspect the actual rotated output for readability. To animate the four plates, author the existing `stopmotion_bg_swap` physical recipe with its four sheet paths, approximately .4-second swap intervals and the required final settle/residual motion. Four files alone do not constitute an animated shot.

### Frames, shells and real openings

The museum frame has a genuinely transparent centre. Its moulding uses directional edge lighting, four mitred corners, a mount and a fillet. `aperture_mask` is a single-channel `L` mask, not a coloured picture. The measured aperture `[x, y, width, height]` is in source pixels.

Ribbon outputs include a finished opaque background, separate RGBA shells with fine light rims and single-channel ambient-occlusion maps. Choose either the ready background or an intentionally layered construction. Placing the same shells over the precomposed background again can double their visual weight. Independent shell motion still needs a documented composition and camera relationship.

An occluder is a real three-layer construction: `prop_back`, then the moving object, then `prop_front`. The back and front share a full source canvas and origin. Keep their transforms aligned. The opening is genuinely alpha zero; solid front material is alpha 255. `opening_box` and `landing_box` are source-pixel rectangles. Transform them into master coordinates before passing them to a transition that expects master-pixel geometry. Cropping one layer independently breaks the opening even if its filename remains correct.

### Discrete crumples, textures and diagrams

Crumple output contains four or five actual compacting silhouettes. State files have one-based filenames and a zero-based `state_index`. They are discrete states; choose authored ticks rather than crossfading them. Voronoi crease fields are confined to this crumple generator. The returned state list is not itself a `documentary-raster-sequence/1` manifest or a completed toss animation.

Matte paper uses multiscale noise, and chalk dust uses actual transparency. Halftone is a five-source-pixel dot period with the recorded .20–.24 coverage and `multiply` blend intent. Scaling the plate changes its delivery-pixel period. Preserve the declared blend and opacity when authoring its layer; repeated opacity multiplication makes the result fainter than the source specification.

Diagram variants use the actual source ink structure and preserve the source aspect ratio. The input must contain measurable dark ink on a light or transparent ground. The three variants are a paper version, an inverted board version and a faint ink overlay. They do not invent patent markings or establish that an illustration is a genuine patent. This route accepts a user/owned/original-procedural diagram or a declared public-domain source. An unrelated commercially licensed archive image is not silently treated as a permitted diagram input.

## Sources, rights and one preparation pass

A source object has the required fields `manifest` and `asset_id`. Its only optional fields are `pregrade_policy` and `pregrade_reason`. The manifest must be a valid local `mental-world-assets/1` record with real input hashes and derivative/commercial permissions appropriate to the project. Photo, cutout and texture stills are supported here; a video belongs in the cutout studio.

The generator retains exact original input bytes and any supplied rights-evidence files under `sources/`. It checks the declared rights and file integrity; it cannot authenticate ownership merely from an author's declaration. Rights credits, derivative notices and the retained upstream licence travel with the output. A custom procedural image factory is still a procedural source: preserve its recorded factory/source copies and do not describe it as a user's photograph.

Input orientation is resolved before geometry. Embedded colour profiles are converted to sRGB while preserving alpha. A source already carrying a pixel-bound pregrade marker cannot undergo an undisclosed RGB-changing colour conversion; use the retained unprepared original when that conversion is needed.

Source pregrade happens at most once for the selected treatment. An intact matching marker is verified and retained. A different existing grade or chapter fails by default. To carry that already-prepared image intentionally, use `pregrade_policy: "preserve_existing"` plus a meaningful `pregrade_reason`. This preserves its treatment; it does not recolour it to the current chapter. Composition receipts separately identify prepared paper/type and any authorized image treatment.

The tactile generator applies no master bloom, grain, scanlines, chromatic finish or temporal cadence. The final compositor performs the shared master finishing once. Geometry-derived PNGs retain a receipt that describes their actual derived pixels; a valid receipt is neither visual approval nor permission to apply the numeric source grade again.

## Example 1: a complete procedural batch

Run this Python block from the repository root in a new `outputs/tactile-workshop` location. It uses the supplied fictional Northvale kit only as an example input. Changing the kit path changes the brand; all generated pigment, fonts and material parameters still resolve through the profile.

```python
from pathlib import Path
import json
import sys

repo = Path.cwd().resolve()
sys.path.insert(0, str(repo / "skills/direct-mental-world-motion/scripts"))
from build_look_profile import build_profile
from tactile_props import build_props

work = repo / "outputs/tactile-workshop"
work.mkdir(parents=True, exist_ok=False)
kit = repo / "examples/documentary-demo/brands/northvale/brand_kit.json"
kit_data = json.loads(kit.read_text(encoding="utf-8"))
profile_path = work / "look_profile.json"
build_profile(kit=kit, output=profile_path,
              project_bpm=kit_data["sound"]["bpm"],
              look_preset="parchment_scrapbook")
jobs = [
    {"id": "sheets", "kind": "stopmotion_sheets", "size": [480, 640],
     "topic": "Invented delivery notes"},
    {"id": "museum", "kind": "museum_frame", "size": [400, 320]},
    {"id": "ribbons", "kind": "sculptural_ribbon", "size": [640, 360]},
    {"id": "bin", "kind": "occluder_window", "variant": "bin",
     "size": [320, 400]},
    {"id": "crumple", "kind": "crumple_sprites", "states": 5,
     "size": [320, 320]},
    {"id": "matte", "kind": "texture", "texture": "matte_paper",
     "size": [320, 320]},
    {"id": "dust", "kind": "texture", "texture": "chalk_dust",
     "size": [320, 320]},
    {"id": "dots", "kind": "texture", "texture": "halftone",
     "opacity": 0.22, "size": [320, 320]},
]
(work / "procedural-jobs.json").write_text(
    json.dumps(jobs, indent=2) + "\n", encoding="utf-8")
report = build_props(profile_path, work / "procedural-props", jobs, seed=42)
assert report["status"] == "generated_review_required"
assert report["quality_pass"] is None
print(work / "procedural-props/props.json")
```

The CLI shown earlier consumes the saved specification and writes a different new directory. Neither command changes `quality_pass` to true. A reviewer must open the actual assets on light and dark checkerboards before animation.

## Example 2: an original diagram with retained source rights

Run this after Example 1. It draws an original geometric mechanism illustration locally, hashes its exact bytes and writes a truthful source declaration for that drawing. There are no external images, logos, document facsimiles or factual historical claims. Do not copy this ownership declaration onto someone else's source.

```python
from pathlib import Path
import hashlib
import json
import sys
from PIL import Image, ImageDraw

repo = Path.cwd().resolve()
sys.path.insert(0, str(repo / "skills/direct-mental-world-motion/scripts"))
from tactile_props import build_props

work = repo / "outputs/tactile-workshop"
inputs = work / "original-diagram"
inputs.mkdir(parents=True, exist_ok=False)
image = Image.new("RGB", (480, 320), (255, 255, 255))
draw = ImageDraw.Draw(image)
draw.rectangle((45, 55, 150, 250), outline=(0, 0, 0), width=5)
draw.ellipse((265, 90, 405, 230), outline=(0, 0, 0), width=5)
draw.line((150, 150, 265, 150), fill=(0, 0, 0), width=5)
draw.polygon(((245, 140), (265, 150), (245, 160)), fill=(0, 0, 0))
source = inputs / "original-mechanism.png"
image.save(source)
evidence = inputs / "rights.txt"
evidence.write_text(
    "This original geometric illustration was created entirely by this "
    "local example using Pillow. No third-party imagery is included. "
    "Its author authorizes derivative and commercial use of this example.\n",
    encoding="utf-8")
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
manifest = {
    "schema": "mental-world-assets/1", "project_use": "commercial",
    "assets": [{
        "id": "mechanism", "kind": "photo", "path": source.name,
        "sha256": digest(source),
        "source": {"kind": "original_procedural",
                   "creator": "Local tactile guide example",
                   "locator": "Original Pillow geometry in this example"},
        "rights": {"status": "owned",
                   "license": "LicenseRef-Original-Local-Illustration",
                   "attribution": "Original illustrative mechanism, local example",
                   "allows_derivatives": True, "allows_commercial": True,
                   "evidence_path": evidence.name,
                   "evidence_sha256": digest(evidence),
                   "owned_declaration":
                       "Created entirely by this local example; no third-party image."}
    }]
}
manifest_path = inputs / "assets.json"
manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
source_spec = {"manifest": str(manifest_path), "asset_id": "mechanism"}
jobs = [
    {"id": "study-card", "kind": "polaroid", "size": [400, 480],
     "source": source_spec, "caption": "An original mechanism study",
     "tag": "ILLUSTRATIVE MATERIAL", "fit": "contain"},
    {"id": "diagram", "kind": "diagram_variants", "size": [400, 320],
     "source": source_spec},
    {"id": "discarded-study", "kind": "crumple_sprites",
     "size": [320, 320], "states": 4, "source": source_spec},
]
(work / "source-jobs.json").write_text(
    json.dumps(jobs, indent=2) + "\n", encoding="utf-8")
report = build_props(work / "look_profile.json", work / "source-props", jobs)
assert report["manual_review"] == "not_performed"
print(work / "source-props/props.json")
```

Black and white in this example describe the neutral raw ink source. The output paper, board and ink use the selected brand profile. Keeping those original input bytes allows a different brand version to be prepared independently.

## What `props.json` proves

The `documentary-tactile-props/1` manifest records the real profile path/hash/chapter, code identity, selected jobs, deterministic seeds, source rights, original copies and generated outputs. Every PNG row includes its actual file digest, byte size, pixel dimensions and mode. RGBA outputs record measured alpha; prepared outputs carry their pixel-bound receipt. `geometry_and_provenance` contains family-specific measurements such as openings, fitted image boxes, state compaction and shell geometry.

The generator also writes `SOURCE_NOTES.md` and `UPSTREAM_LICENSE.txt`. Keep both with the assets. Preserve masks and source files as well as the visible colour PNGs. A rendering fixture or valid hash proves only the recorded technical property. The initial status remains `generated_review_required`, every job's Gate 1 remains `unreviewed`, and manual review remains `not_performed` until actual review is recorded elsewhere.

## Consume a moving cutout without drifting clocks

The cutout studio's `roto_video` output supplies two immutable `documentary-raster-sequence/1` manifests: a foreground sequence of straight RGBA PNGs and a background sequence of RGB PNGs. The native consumer uses these verified PNGs. The separate all-intra foreground/background video exports are useful interchange assets, but their existence alone does not replace verification of the PNG sources consumed here.

An image layer has exactly one source: `path` for a still or `image_sequence` for a sequence. The sequence object has `manifest`, required integer `start_frame` and optional `outside`. The manifest path is explicitly local and may point to a sibling directory. Paths for PNG members inside the manifest must stay within that manifest's directory. URLs, escaping member paths, missing files and unknown fields fail.

| Manifest field | Required meaning |
| --- | --- |
| `schema` | Exactly `documentary-raster-sequence/1` |
| `fps` | Positive integer `numerator` and `denominator`; the exact source clock |
| `width`, `height`, `frame_count` | Actual positive integer source dimensions and count |
| `mode`, `track` | `RGBA` with `foreground`, or `RGB` with `background` |
| `frames` | Ordered contiguous zero-based records containing only `index`, confined relative `path` and actual lowercase `sha256` |
| `source` | Original asset manifest SHA, asset ID, original asset SHA, nonnegative rational-string `start_seconds` and exact `extracted_frame_count` |
| `look_profile_sha256`, `chapter_id` | The active requested preparation profile and chapter, with null chapter for a non-era profile |

Before a render fingerprint is accepted, the consumer reads every PNG, verifies its byte digest, PNG format, actual mode/dimensions, single-frame structure and decoded alpha. Foreground support across the sequence must include transparent pixels and a solid alpha-255 core. A frame can be empty when the subject leaves or fully covered when it fills the view. These numerical checks cannot identify hair, fingers or a semantically correct silhouette.

Every embedded pregrade marker is checked against its actual decoded pixels and grade identity. A manifest's requested profile is distinct from a preserved original treatment recorded by a PNG. The consumer does not rewrite the latter into a new claimed grade. The bound layer must explicitly justify preservation when the manifest itself requests a different profile/chapter from the current shot.

At each temporal sample `sample_frame`, the integer master stamp is `floor(sample_frame + 1/2)`. The discrete source index is:

```text
floor((master_stamp - start_frame) * source_fps / master_fps)
```

The calculation uses rational numbers. At 30 master fps and 12 source fps, stamps 0, 1 and 2 all select source image 0; stamps 3 and 4 select image 1. A shutter sample within one master frame selects that frame's one discrete source image while the plane, pivot, camera and motion blur continue to evaluate smoothly at the fractional sample time. Source rasters are not interpolated together.

`outside: "error"` is the default. It refuses an index before the source start or after its final image. `hold` deliberately repeats the first/last source; `transparent` deliberately supplies an empty RGBA source. Use these policies only when that behavior is part of the authored shot. Source clocks are independent of the source video's trim origin: `start_seconds` records the extraction, while `start_frame` places extracted image zero on the master timeline.

When the same original source has foreground and background tracks in a shot, their source FPS, count, dimensions, trim origin, extraction count, requested profile/chapter, master start and outside policy must agree exactly. A foreground alone can sit over a separately authored world. A sequence cannot simultaneously use a physical preset that replaces its source image, such as `stopmotion_bg_swap` or `hand_follow_path`; animate its geometry or use separate layers instead.

Posterized delivery still holds the entire finished composition after smooth evaluation. The selected source index follows the retained composition frame. Do not apply a second hold to one foreground track. Neither source sampling nor delivery cadence changes audio duration, encoded frame count or the master cut clock.

## Example 3: native text behind a verified subject

Save this block as `sequence_example.py` in the repository root. Run it with `--profile`, `--foreground` and `--background` pointing to the actual profile and two manifests from `roto_video`, and `--out` naming a new directory. It reads their real hashes and clocks; it invents no manifest identity. Use a source of at most 60 seconds for this single native-plate pass. Longer sources can be exported in authored half-open ranges.

This is a mechanical single-shot composition example, not a film plan or a claim that static type satisfies the complete directing rules. Add the real shot's camera, physical action, readable copy timing and review evidence in production.

```python
import argparse
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import sys

repo = Path.cwd().resolve()
sys.path.insert(0, str(repo / "skills/direct-mental-world-motion/scripts"))
from compositor.cli import render_project
from compositor.image_sequence import RasterSequence
from export_native_plate import export_plate
from look_profile import load_profile

parser = argparse.ArgumentParser()
parser.add_argument("--profile", required=True, type=Path)
parser.add_argument("--foreground", required=True, type=Path)
parser.add_argument("--background", required=True, type=Path)
parser.add_argument("--out", required=True, type=Path)
args = parser.parse_args()
profile_path = args.profile.resolve()
profile = load_profile(profile_path)
foreground = RasterSequence(args.foreground.resolve())
background = RasterSequence(args.background.resolve())
assert foreground.value["track"] == "foreground"
assert background.value["track"] == "background"
master_fps = Fraction(30, 1)
total = math.ceil(Fraction(foreground.count) * master_fps / foreground.fps)
if total > 60 * master_fps:
    raise ValueError("Use an authored shorter range for this single-plate example")
width, height = foreground.size
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)

def sequence_layer(ident, role, manifest):
    return {"id": ident, "kind": "image", "role": role,
            "size": [width, height], "x": width / 2, "y": height / 2, "z": 0,
            "image_sequence": {"manifest": str(manifest),
                               "start_frame": 0, "outside": "error"}}

layers = [
    sequence_layer("background-clip", "background", background.path),
    {"id": "native-type", "kind": "text", "role": "midground",
     "size": [width, height], "x": width / 2, "y": height / 2, "z": 0,
     "text": "TYPE", "font_role": "display", "color_role": "ink",
     "font_size": max(12, round(height * 0.28)), "padding": 4,
     "align": "center", "vertical_align": "middle"},
    sequence_layer("subject", "foreground", foreground.path),
    {"id": "empty-atmosphere", "kind": "shape", "role": "atmosphere",
     "size": [1, 1], "opacity": 0, "fill": [0, 0, 0, 0]},
]
scene = {"schema": "mental-world-compositor/1", "look_profile": str(profile_path),
         "width": width, "height": height, "fps": str(master_fps),
         "total_frames": total, "seed": 42,
         "motion_blur": {"subframes": 3, "shutter": 0.5},
         "shots": [{"id": "S1", "start_frame": 0, "end_frame": total,
                    "layers": layers}], "transitions": []}
scene_path = out / "scene.json"
scene_path.write_text(json.dumps(scene, indent=2) + "\n", encoding="utf-8")
render_project(scene_path, out / "composition", encode_video=True)

# Native image-layer paths resolve from the verified profile directory.
plate = {"schema": "documentary-native-plate/1",
         "look_profile": str(profile_path), "kind": "image",
         "spec": {"size": [width, height],
                  "image_sequence": {
                      "manifest": os.path.relpath(foreground.path, profile_path.parent),
                      "start_frame": 0, "outside": "error"}},
         "fps": str(master_fps), "start_frame": 0, "end_frame": total}
plate_path = out / "subject-plate.json"
plate_path.write_text(json.dumps(plate, indent=2) + "\n", encoding="utf-8")
export_plate(plate_path, out / "subject-plate")
print(out / "composition/render_manifest.json")
print(out / "subject-plate/plate_manifest.json")
```

The registry rejects a mismatched pair before rendering. Every rendered frame records the actual selected source index, source PNG hash, master stamp, clock, alpha measurements and pregrade verification. A lower-rate image reused from the raster cache still records the new master stamp. Selected source bytes are rechecked before use, and a changed manifest invalidates the renderer rather than silently mixing old and new assets.

Text belongs on its own native layer between the background and foreground. Do not rasterize the type into a generated photograph. Inspect the actual composite at delivery size and through motion: a correct alpha ordering does not guarantee that enough letters remain readable.

## Native plates, portable exports and review

An image native plate is a genuinely transparent RGBA plane. Its geometry and finite exposure come from the same native evaluator as Tier B, including the exact sequence source clock. It retains source preparation but defers whole-composition grading, finishing and delivery cadence. Do not apply its physical motion or motion blur again in a host timeline. Keep its declared FPS, global range, native dimensions and alpha interpretation.

A `kind: "scene"` plate instead contains the completed opaque composition stored as RGBA. Its alpha is 255. It has already received the native master finish and delivery cadence, including actual transitions; do not grade or animate that raster a second time. This full-scene route is not a transparent multi-layer group export.

Portable demo export includes a referenced sequence manifest and every PNG member in the completed project's verified asset inventory. It rebases the scene's manifest reference while retaining original manifest bytes and member paths. It also relocates actual physical sheet paths. A missing or changed member is an export error even if that image was not visible in a sampled frame. Keep original source/rights evidence and preparation reports in the project inventory as well; hash verification is not a substitute for those records.

Before full animation, inspect every prop and cutout on both light and dark checkerboards. Examine real alpha edges, hollow centres, layer alignment, rotation corners, caption shapes and required notices. After animation, inspect native snapshots and the final encoded file for crop, occlusion, timing and readability. An all-intra codec report, a valid sequence manifest and passing technical tests do not establish normal-speed playback quality, semantic matte quality or audio acceptance.
