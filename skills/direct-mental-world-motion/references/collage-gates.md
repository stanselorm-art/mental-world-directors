# Cutout sheets and pre-render snapshots

These tools produce evidence for the additional collage gates. They do not replace the existing three inspected style frames, representative moving sequence, full shot/boundary review, Documentary Grade rubric or final encoded-film checks. A generated package is always `generated_review_required`; the producer records no visual pass.

The checkerboard-sheet concept and review protocol are adapted from Paul Dantas's MIT-licensed `99phx/documentary-collage-motion` at commit `c2c32f4f26680fad736008cfea066403c24473c7`: `skills/documentary-collage-motion/scripts/tactile_studio.py` and `agents/collage-qa-reviewer.md`. Complete inventories, two native composites per asset, source verification, pagination and native renderer sampling are original integration code. The retained upstream notice is `third_party/documentary-collage-motion/LICENSE` at the repository root; see `SOURCE_NOTES.md` for attribution.

## Gate 1: every prepared asset and state

Use `scripts/gate1_sheet.py` before animating the production. Its input is an explicit, hashed plan of all cutout and prop packages. Every listed entry must already be completed. Each package is expanded automatically; there is no image-count cap or output-selection argument that can omit inconvenient states.

The plan uses `documentary-gate1-plan/1` with exactly three top-level fields:

| Field | Required content |
|---|---|
| `schema` | `documentary-gate1-plan/1` |
| `look_profile` | `{path, sha256}` for the actual validated profile |
| `assets` | Nonempty array of all planned cutout/prop entries |

Every asset entry has a unique portable `id`, `kind: "cutout"` or `"prop"`, and `status: "completed"`. An optional `label` changes its visible sheet caption. Supply exactly one of the following source routes:

- **Producer package:** `receipt: {path, sha256}`. Cutouts use the actual `provenance.json` from `collage_cutouts.py`; props use the actual `props.json` from `tactile_props.py`. All prepared PNGs, including separate shadows, crumple states, puppet parts and every foreground/background sequence frame, enter the review inventory. PNG omissions from a producer receipt are rejected.
- **Standalone prepared image, including an optional Blender plate:** `source: {manifest, asset_id}`, plus `profile_sha256` and an actual `chapter_id` when using an era profile. The existing rights manifest validates source bytes and permissions. The explicit profile association is an authored declaration, not proof that its visible colour or identity is correct.

Plan-level paths resolve relative to the plan file. Producer output member paths must remain inside their package and cannot use symlinks. Each source and profile file is verified again after preparation. The tool never searches an unknown project and claims to have discovered every asset: completeness is specifically bound to the supplied plan and its expanded inventory. Keep that plan complete in the production pipeline.

Raw extracted input frames, alpha masks, pre-existing checker diagnostics and non-raster delivery files are verified and listed as auxiliary exclusions; they are not mislabeled as additional prepared subjects. Tactile source originals retained under `sources/` remain provenance rather than generated prop states. There is no silent truncation of the prepared image inventory.

### What the images mean

Each prepared image receives **two separate lossless native-size PNGs**: one on a light checkerboard and one on a dark checkerboard. Neither image is cropped, resized, eroded or regraded. Original alpha is composited once, preserving partially transparent coverage. A separate source inventory records the unchanged original file, dimensions, alpha digest and any verified pregrade receipt.

Checker tones use fixed diagnostic luminance targets tinted from the actual profile's paper and ink roles. Sheet fonts and labels also come from the profile. These inspection grounds do not replace the brand's production palette or master finish.

Every native image is also placed on a paginated navigation sheet. The sheet may reduce it to fit; the manifest records both sizes and links the cell to its exact native image ID and hash. Open the native files to judge fine edges. Opening a reduced sheet does not count as opening its native images.

The tool measures empty alpha, fully opaque rasters and rectangular alpha support. It emits **warnings only**. A deliberately opaque document or background may be correct, while an unwanted grey source rectangle may be a defect; pixels alone do not establish that intent. Inspect the actual images for halos, lost hair/fingers, misaligned parts, generated lettering, rotation corners and related failures. No warning count creates approval.

## A working local example

First run the complete local example in [collage-cutout-studio.md](collage-cutout-studio.md). It creates the original schematic `cutout-example`, its rights manifest, real profile and clean cutout. Then run this from `skills/direct-mental-world-motion`:

```bash
python - <<'PY'
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, "scripts")
from tactile_props import build_props

root = Path("cutout-example").resolve()
profile = root / "direction/look_profile.json"
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")
def package(identity, kind, path):
    return {"id": identity, "kind": kind, "status": "completed",
            "receipt": {"path": str(path), "sha256": sha(path)}}

# These are new original procedural props, using the same actual brand profile.
build_props(profile, root / "gate-props", [
    {"id": "frame", "kind": "museum_frame", "size": [160, 120]},
    {"id": "fold", "kind": "crumple_sprites", "size": [128, 128], "states": 4},
])
save(root / "gate1-plan.json", {
    "schema": "documentary-gate1-plan/1",
    "look_profile": {"path": str(profile), "sha256": sha(profile)},
    "assets": [package("hero", "cutout", root / "clean/provenance.json"),
               package("objects", "prop", root / "gate-props/props.json")],
})

# A small native mechanical example, not an approved production composition.
layers = [
    {"id": "world", "kind": "shape", "role": "background",
     "shape": "rectangle", "size": [640, 360], "box": [0, 0, 639, 359],
     "x": 320, "y": 180, "z": 0},
    {"id": "moving-prop", "kind": "image", "role": "midground",
     "path": "clean/cutout.png", "size": [370, 338], "scale": 0.7,
     "x": 200, "y": 200, "z": -20,
     "keyframes": [{"frame": 0, "x": 200}, {"frame": 89, "x": 440}]},
    {"id": "message", "kind": "text", "role": "foreground",
     "text": "CHECK EDGES", "font_role": "display", "font_size": 36,
     "size": [320, 140], "x": 320, "y": 150, "z": -40},
    {"id": "air", "kind": "shape", "role": "atmosphere",
     "shape": "rectangle", "size": [6, 6], "opacity": 0, "z": -60},
]
scene = {"schema": "mental-world-compositor/1", "width": 640, "height": 360,
         "fps": 30, "total_frames": 90, "seed": 17,
         "look_profile": str(profile),
         "motion_blur": {"subframes": 3, "shutter": 0.5},
         "shots": [{"id": "S1", "start_frame": 0, "end_frame": 90,
                    "layers": layers}], "transitions": []}
save(root / "scene.json", scene)
save(root / "risk-frames.json", {
    "schema": "documentary-gate2-landmarks/1",
    "scene_sha256": sha(root / "scene.json"),
    "timestamps": [{"frame": 45, "shot_id": "S1",
                    "reason": "Inspect the moving cutout against the native words at the centre crossing"}],
})
PY

python scripts/gate1_sheet.py cutout-example/gate1-plan.json \
  --out cutout-example/review/gate1

python scripts/collage_gate2.py cutout-example/scene.json \
  --landmarks cutout-example/risk-frames.json \
  --out cutout-example/review/gate2
```

These commands preserve prior output directories. Keep earlier evidence and choose new output names when repeating a changed production. The schematic artwork and short scene exercise the tools; they are not an artistic approval or a replacement for the film's source/truth ledger.

## Gate 2: exactly 24 actual output timestamps

`scripts/collage_gate2.py` consumes the actual local `mental-world-compositor/1` scene, including its validated `look_profile`. It calls the existing native `Renderer` at scale 1 with the scene's temporal sampling and master finish. It does not encode a movie or supply a substitute profile. Older legacy render and styleframe entry points remain available unchanged.

The result contains exactly **24 distinct integer output-frame timestamps**, or every frame if the scene contains fewer than 24. With no landmarks, integer-spaced samples include the opening and final frames. With authored risks, all requested frames are retained first; remaining slots are filled from a deterministic timeline grid. The finished count stays exact. An author cannot supply more risk timestamps than fit this gate; preserve additional contact or complete action checks separately under the existing review workflow.

The optional `documentary-gate2-landmarks/1` file is bound to the actual scene SHA-256. Its `timestamps` array contains `{frame, reason}` and optional `shot_id`. Reasons must be concrete and nonblank; a named shot must actually contain the requested frame. Duplicate, out-of-range, stale or excessive timestamps fail before publication. The manifest records those statements as authored inspection requests, not verified physical contacts or readable text.

Cadence is evaluated exactly as in production. Several distinct output timestamps can legitimately share the same finished source raster. Per-frame evidence records the retained source clock, actual shutter samples, active era, transition diagnostics and whether a cached finished raster was reused. Every cut retains the renderer's real update behavior. Counters use their actual discrete data clock; no separate snapshot interpolation invents values. Era changes use the bound scene's actual adjacent cut and chapter materials.

Do not interpret the selected 24 images as coverage of every shot in a longer film. Do not interpret them as final encoded pixels. Gate 3 and the existing native start/action/settlement and complete boundary windows remain required, along with playback and listening where those judgments are made.

## APIs, CLI options and output closure

```text
build_gate1(plan_path, output_dir, *,
            columns=4, rows_per_page=4, tile_width=320, tile_height=220) -> dict

build_gate2(scene_path, output_dir, *, landmarks=None, workers=1,
            columns=4, rows_per_page=3, tile_width=320, tile_height=220) -> dict
```

Import `build_gate1` from `gate1_sheet` and `build_gate2` from `collage_gate2` after adding the local scripts directory to Python's import path. The keyword-only separator above documents each signature; call with actual local path values and ordinary keyword arguments. Both return the same manifest written to `evidence.json`.

| Tool | Required CLI arguments | Optional CLI arguments |
|---|---|---|
| `gate1_sheet.py` | Positional plan path, `--out` | `--columns`, `--rows-per-page`, `--tile-width`, `--tile-height` |
| `collage_gate2.py` | Positional scene path, `--out` | `--landmarks`, `--workers` and the four sheet controls |

Sheet controls affect only navigation layout. They never reduce inventory coverage or native image dimensions. Grid values must be positive; tiles need at least 96 × 64 pixels. An individual navigation page cannot exceed 64 million pixels: reduce its grid, and pagination will retain every image. Gate 2 supports 1–8 explicit local workers; its default is one. Serial and parallel paths use the same renderer and finished source clock.

| Gate | Written files |
|---|---|
| Gate 1 | `asset_inventory.json`, paired `native/asset-*-light.png` and `native/asset-*-dark.png` composites, all `sheets/sheet_*.png` pages and `evidence.json` |
| Gate 2 | `renderer_inputs.json`, exactly the selected `frames/frame_<global-frame>.png` files, all `sheets/gate2-sheet_*.png` pages and `evidence.json` |

Actual native Gate 1 filenames are deterministic numbered IDs such as `native/asset-000001-light.png` and `native/asset-000001-dark.png`; the inventory retains each full original asset/state identity. Gate 2 uses eight-digit global frame numbers. Output files and auxiliary inventories are staged, hashed and published only after the input rechecks succeed. No existing evidence package is overwritten.

## Shared evidence and manual review

Both tools emit `documentary-collage-evidence/1` with:

- the exact gate and `generated_review_required` status;
- source paths and hashes, including profile assets and generator/renderer code;
- exact asset or timestamp coverage;
- every supplied native image **and** every reduced sheet, each with dimensions and SHA-256;
- sheet cells referencing the exact native image ID/hash and real frame number, or `null` for asset stills;
- literal technical scope, warnings and unperformed-inspection status.

Gate 1's hashed `asset_inventory` is authoritative for every declared prepared state. Gate 2's hashed scene and optional landmark source bind the selected timestamps. A native image and its reduced sheet are separate required openings. Image lists never imply that someone has opened them.

To check integrity after generation, import `validate_evidence` from `scripts/collage_review.py` and pass the actual `evidence.json` path. A successful result verifies files and declared coverage; it records no aesthetic judgment. Use the [independent collage reviewer workflow](../agents/collage-qa-reviewer.md) for actual image-opening acknowledgments, frame-bound findings and the required final verdict. Preserve failed observations and inspect new outputs after a correction.

Run the dedicated technical checks from the repository root:

```bash
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_collage_gates.py -v
```

The tests use actual prepared cutouts, tactile/crumple and puppet outputs, source mutations, stale pregrade receipts, paginated native checker images, real native renders, fractional clocks, posterized holds, era boundaries and serial/parallel comparisons. They also run the actual reviewer validator against generated artifacts. These tests demonstrate mechanics and evidence integrity; they do not certify a commissioned cutout, completed film or visual idea.
