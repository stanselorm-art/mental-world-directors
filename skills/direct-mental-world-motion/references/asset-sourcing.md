# Local asset sourcing, rights and cutout preparation

## Contents

1. Choose an asset route.
2. Photograph and select useful source material.
3. Organize the project and verify rights.
4. Prepare a cutout without network access.
5. Inspect edges, color and physical attachment.
6. Run a complete procedural example.
7. Register derivatives and preserve provenance.

## 1. Choose an asset route

Before listing sources, choose each shot’s physical staging from the [seven asset-plan archetypes](visual-metaphor-matrix.md#choose-a-physical-setting-in-the-asset-plan). Record the visible action, every independent plane, any opening/foreground lip, all derivative states and the actual shot IDs. Keep the staging sidecar and the full image plan together. Compare the choices with the preceding film when available.

Use this priority order while preserving the approved world, brand, exact copy, subject rules and fresh-artwork instruction. Asset richness comes from meaningful construction and good source material; the number of services used is not a quality measure.

Select the brief's `style_mode` before choosing subjects; follow [style-modes.md](style-modes.md). Default `mental_world` keeps inanimate subject direction. Explicitly opted-in `documentary` additionally permits authentic photographs/cutouts of people with rights confirmed for each image. Neither possession of a portrait, a stock subscription nor the name Documentary Grade selects that mode automatically. The mode does not authorize ordinary B-roll.

| Priority | Route | Required evidence and fallback |
|---|---|---|
| 1 | User-supplied photographs, scans, artwork and footage. | Confirm the intended project use and actual rights. Keep original files, source information, permissions and file hashes. Separate a subject from its background when it needs independent motion. |
| 2 | Built-in image generation for fictional or illustrative subjects; licensed web images for real subjects. | Write the entire image plan first. Use the host tools through the explicit adapter contract, preserve the raw result, record prompts or source pages and verify each image's actual reuse rights. Never invent documentary evidence. |
| 3 | An already-connected image provider, then an already-installed local image model. | Confirm the connection is actually available. Before its first paid call, obtain approval with the expected project image count. Local model files, permission evidence and execution adapter must already exist; never install or fetch anything implicitly. |
| 4 | Original procedural material. | Author geometry, paper, shapes, diagrams and textures with local Python/Pillow/NumPy, or Blender geometry. Record the drawing source, parameters and seeds. This route completes the full plan without generation or web access. |

Use [image-sourcing-adapters.md](image-sourcing-adapters.md) for the still-image exception, full-plan batching, refusal/rate-limit fallback and `CREDITS.md`. Inspect source pages with the host's web browsing, then acquire only explicitly identified licensed files. An archive affiliation or search preview never establishes rights. Do not add services, accounts, credentials or servers; video, voice and music generation services remain excluded. Finish sourcing before the offline render. Never make an optional local model a dependency or fetch model weights/packages. Keep the raw source, licence evidence and every derivative with the project. The user's licensed stock files follow the same per-file checks; subscription or library names alone are insufficient.

Choose a complete fallback before starting a shot. For example, a product photograph can become a supplied alpha cutout, an approved hand-authored mask, or a locally built symbolic object. Do not silently replace a factual product, person or document with invented evidence. A decorative/procedural reconstruction must be identified as such, with its factual claims kept separate.

### Authentic person images in documentary mode

For photographic depictions of real people, retain the original photograph and its asset ID/hash, source identity, creator, context/date when established, acquisition/permission evidence and required attribution. Register every derivative against that source. Confirm that the declared rights cover this project's use and the proposed cutout/composite; rights to one image do not automatically cover a different image of the same person. Do not replace a missing permission with a generated lookalike or a fabricated photo of the real person.

A truthful **nonphotographic** `illustrative_reconstruction` follows the separate illustration evidence route in [style-modes.md](style-modes.md). Retain the illustration's original artwork, asset hash and rights, plus the source/context evidence supporting the real person's identity and depicted conduct; a camera-original photograph is not required for that route. Display the reconstruction label clearly in the actual composition. This permission does not allow fabricated photographs or false actions, and a reconstruction label cannot make either acceptable.

Keep authenticity and permission as separate questions. A permitted image does not establish the identity, date, event or conduct claimed by a caption. Preserve the source context and link the exact on-screen assertion to its evidence. Do not remove or combine visual context to make a real person appear to perform an unsupported action, attend a different event or endorse a product. A generic illustrative portrait must not be presented as the named subject of the story.

Animate the supplied photograph/cutout as a controllable image plane, with exact annotations and independently authored surrounding layers. Do not invent facial expressions, gestures or missing parts of a real event. Clearly display an illustration/reconstruction label for illustrative reconstructions and retain it through the relevant visible interval. Such a label does not make a fabricated real-person photograph acceptable. The style-mode subject record and the asset manifest must both be present; automated declarations and hashes do not independently prove authenticity or a licence grant.

For a fresh remake, retain original supplied identity assets but author new production art and compositions. An old generated image, crop, recolor, traced silhouette or earlier generated image used as a new generation input remains reuse. Different bytes do not establish a new concept. See `final-export-evidence.md` and `shot-uniqueness-and-continuity.md`.

## 2. Photograph and select useful source material

Shoot or select the permitted subject with a clear silhouette, enough separation from the background, and a consistent key-light direction. In `mental_world`, that subject remains an inanimate object/type construction. In opted-in `documentary`, an authentic person photograph follows the additional source and rights rules above. A diffuse side light and a plain contrasting background are useful starting points for a new authorized recording. Keep the camera steady, avoid clipping highlights, and capture both the whole silhouette and adequate space around its edges. Preserve the original high-resolution file instead of a messaging-app thumbnail or screenshot.

At the largest planned screen size, the visible subject should have at least the required number of delivery pixels. Include the camera's largest push-in when calculating that size; a 600-pixel subject does not become a detailed 1,200-pixel hero by sharpening it. Record a resolution limitation or select another asset. Keep focus on the intended plane and avoid accidental motion blur in a still that must withstand a sharp close-up.

Choose separable materials: a hero, a supporting mechanism, a world plate and atmosphere. A single flattened photo with a zoom is not three depth layers. Keep contact surfaces, cast-shadow direction, lens perspective and horizon compatible before compositing. Capture a clean background plate where practical. For reflective, translucent, hairy or perforated subjects, a supplied mask or layered source is usually more controllable than a simple color key; inspect all internal holes and transparent regions.

For documents, preserve the real text and provenance. Use an authentic scan or a clearly labeled fictional layout, then add exact editable callout type. Never present a recreated document or newspaper as a real source. For stock footage, verify whether the task permits that treatment; the existing prohibition on ordinary B-roll is not waived by possession of a licence.

## 3. Organize the project and verify rights

Use a project-local asset tree. Keep an original and its derived cutouts separately:

```text
assets/
  manifest.json
  photos/
  cutouts/
  textures/
  music/
  sfx/
  voice/
  fonts/
  logos/
  licenses/
```

Masks may live beside their cutout family in `assets/cutouts/`. Optional already-local model files can live outside the project; their exact paths, hashes and model-specific licence evidence must still be recorded by preparation. Do not copy large model files into a delivery by default.

The asset manifest uses schema **`mental-world-assets/1`** and these fields:

| Location | Required contract |
|---|---|
| Document | `schema`, `project_use` (`commercial` or `noncommercial`), and `assets` array. |
| Asset | Unique nonempty `id`; `path` relative to the manifest's directory; `kind`; actual file `sha256`. |
| Kind | `photo`, `cutout`, `mask`, `texture`, `music`, `sfx`, `voice`, `font`, `logo` or `license`. |
| `source` | Nonempty `kind`, `creator` and `locator`, describing where this exact file came from. A locator is provenance, not an instruction to retrieve a remote file. |
| `rights` | `status` (`owned`, `licensed` or `public_domain`), nonempty `license`, Boolean `allows_derivatives`, Boolean `allows_commercial`, and `attribution` text, which may be empty when none is required. |
| Rights support | `evidence_path` plus actual `evidence_sha256`; alternatively, an `owned` record can use a nonempty `owned_declaration`. An ownership declaration cannot stand in for a third party's licence. |

All paths resolve inside the manifest's asset directory. Absolute paths, drive paths, URLs, `..` traversal and symlinks that escape that directory are rejected. Input and evidence hashes are recomputed. A renamed, replaced or edited source must receive a new checked record before use. Keep licence notices and useful acquisition evidence locally; do not include account credentials or private payment details in a public deliverable.

Validate the actual manifest before production, from the motion skill directory:

```bash
python3 scripts/asset_manifest.py /absolute/project/assets/manifest.json --output /absolute/project/verification/assets.json
python3 scripts/asset_manifest.py /absolute/project/assets/manifest.json --asset product-original --kind photo
```

On Windows use `py -3` and quote paths containing spaces. `--kind` is a check on the selected `--asset`; it cannot be used without an asset ID. Validation reports the declared licence and its supporting file/hash, not an independent legal determination. A successfully read file, a search result, or the user's possession of a file does not prove permission.

Reject unknown/missing rights, stale source/evidence hashes and permissions incompatible with this project's use. Derivative permission is required for preparation/compositing; commercial permission is also required when `project_use` is `commercial`. Do not change that field to evade a licence restriction. Attribution requirements must survive into the delivered credits or other required placement. Document and honor additional licence restrictions beyond the Boolean summary fields.

## 4. Prepare a cutout without network access

`scripts/prepare_cutouts.py` validates the manifest and the selected source before processing. Use a **new or empty** output directory. An existing preparation is preserved rather than overwritten.

Automatic selection proceeds in this order:

1. Use a meaningful existing alpha channel. A completely opaque RGBA image is not an extracted subject; a completely transparent result is not usable art.
2. Use the supplied, manifest-registered mask.
3. If explicitly configured, attempt an available local U2Net-compatible model with an existing model file and confirmed model-specific licence.
4. Use an explicitly chosen color key.

If no usable route exists, report the missing mask/key/model or source preparation. Do not invent a successful background removal. An explicit `--method alpha|mask|colorkey|rembg` never silently switches to another method. In `auto`, an unavailable optional model may fall through with its reason recorded; that is not a successful model inference.

The following commands use real project IDs that must exist in the chosen manifest:

```bash
python3 scripts/prepare_cutouts.py --manifest /absolute/project/assets/manifest.json --asset product-original --out /absolute/project/assets/cutouts/product-alpha --method alpha
python3 scripts/prepare_cutouts.py --manifest /absolute/project/assets/manifest.json --asset product-original --mask-asset product-mask --out /absolute/project/assets/cutouts/product-masked --method mask --choke-px 1 --feather-px 0.5
python3 scripts/prepare_cutouts.py --manifest /absolute/project/assets/manifest.json --asset product-original --out /absolute/project/assets/cutouts/product-keyed --method colorkey --key '#00ff00' --key-tolerance 0.1 --key-softness 0.05
```

Mask dimensions must match the image **after EXIF orientation**. Do not silently stretch a wrong-sized mask. Preserve the original, orient the source once, and record original/display dimensions. An embedded ICC profile is converted to sRGB with Pillow's color-management support, or processing fails explicitly if it cannot perform that conversion. When no ICC profile is present, the provenance records an sRGB assumption; it does not claim an embedded profile existed.

Edge controls are in source-image pixels:

| Option | Default and use |
|---|---|
| `--erode-px` | `0`; additional matte erosion when a confirmed fringe remains. |
| `--choke-px` | `1`; required integer **1 or 2** to contract the matte slightly. |
| `--feather-px` | `0.5`; soften the contracted edge without reintroducing removed background. |
| `--shadow-blur-px` | `8`; source-pixel softness of the separate shadow pass. |
| `--shadow-offset` | `6 8`; x/y source-pixel displacement, adapted to the scene's actual light. |
| `--shadow-opacity` | `0.25`; strength of the separate shadow. |

The output has identical padding and source-origin coordinates for the subject, matte and shadow, so independent layers can share a transform. Edge cleanup must not erase thin geometry or small legitimate holes. Reduce inappropriate additional erosion or use a better mask; do not disable the required choke merely to conceal a bad source. If one source pixel becomes several delivery pixels after enlargement, inspect the resulting visible edge and rebuild at adequate resolution.

### Optional local-model route

This adapter deliberately supports only an explicitly selected local U2Net-compatible ONNX file. Supply its model-specific licence evidence and confirm that this project's use is permitted:

```bash
python3 scripts/prepare_cutouts.py --manifest /absolute/project/assets/manifest.json --asset product-original --out /absolute/project/assets/cutouts/product-local-model --method rembg --model /absolute/local-models/u2net.onnx --model-license /absolute/local-models/u2net-license.txt --confirm-model-license
```

The command does not obtain those files. A package's code licence is separate from the weights' licence; installing a package does not authorize arbitrary models. The worker uses the explicit custom U2Net session, CPU inference and one thread, confines its model root to the selected local directory, and blocks Python network access before optional imports. It does not invoke the default model factory, hosted adapters or an automatic model download. Unsupported versions or missing compatible files must fail or take the documented non-model fallback.

The pure alpha, user-mask and color-key routes require only Pillow/NumPy. Do not claim a real model integration test from a mocked adapter test. If no local model was run in the current environment, state that inference remains unverified while reporting the routes that actually ran.

## 5. Inspect edges, color and physical attachment

Preparation writes `cutout.png`, `mask.png`, `shadow.png`, a light/dark `preview.png`, and `provenance.json`. Inspect the actual cutout at 100% on both light and dark backgrounds and again at intended delivery size. Check antialiasing, bright/green fringes, dark halos, interior holes, translucent material, clipped highlights and missing fine details. Inspect the final composite too: a technically clean alpha may still have incompatible lighting, scale or perspective.

Use the shadow as its own composited layer when control is needed; do not accidentally apply both the exported shadow and a second identical layer effect. A shadow does not create physical contact. Align the visible material edge, not the padded image rectangle, with its support or receiver. Use the recorded source origin when positioning subject, shadow and mask. Follow `causal-contact-and-copy.md` for contact → consequence → settlement review.

Keep sRGB assumptions, grading, blur and resizing explicit. Never claim that a cutout is naturally lit from another direction because a rim glow was added. Grade approved brand colors through the measured chart gate and inspect the complete finishing stack at the logo's actual location. Technical preparation and licence validation do not approve the artistic composition.

## 6. Run a complete procedural example

The following script creates two original test objects, their rights record and a **valid manifest with computed hashes**. It uses no network, stock or model. Save it as `make_asset_example.py` in a fresh project folder and run it with system Python and Pillow. These are edge-preparation fixtures, not finished campaign artwork. Do not copy their ownership declaration onto a third party's asset.

```python
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw

root = Path("assets")
for name in ("photos", "cutouts", "textures", "music", "sfx", "voice",
             "fonts", "logos", "licenses"):
    (root / name).mkdir(parents=True, exist_ok=True)
notice = root / "licenses" / "procedural-example.txt"
notice.write_text(
    "These example images are original geometric drawings created locally by "
    "make_asset_example.py, with no external media. This declaration authorizes "
    "their use, modification and redistribution in the example project, "
    "including commercial project use. No attribution is required.\n",
    encoding="utf-8",
)
subject = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
draw = ImageDraw.Draw(subject)
draw.rounded_rectangle((230, 180, 794, 844), radius=70, fill="#d6a15f")
draw.ellipse((365, 345, 659, 639), fill="#192c35")
subject.save(root / "photos" / "token-alpha.png")
green = Image.new("RGBA", subject.size, "#00ff00")
green.alpha_composite(subject)
green.convert("RGB").save(root / "photos" / "token-green.png")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

records = []
for asset_id, filename in (("token-alpha", "token-alpha.png"),
                           ("token-green", "token-green.png")):
    path = root / "photos" / filename
    records.append({
        "id": asset_id, "path": "photos/" + filename, "kind": "photo",
        "sha256": sha(path),
        "source": {"kind": "procedural", "creator": "Local example drawing",
                   "locator": "make_asset_example.py: original geometric fixture"},
        "rights": {"status": "owned", "license": "Original example permission",
                   "allows_derivatives": True, "allows_commercial": True,
                   "attribution": "", "evidence_path": "licenses/procedural-example.txt",
                   "evidence_sha256": sha(notice)},
    })
(root / "manifest.json").write_text(json.dumps({
    "schema": "mental-world-assets/1", "project_use": "commercial", "assets": records,
}, indent=2) + "\n", encoding="utf-8")
print(root / "manifest.json")
```

From the project folder, use the installed motion-skill scripts' actual path. `MOTION_SKILL_DIR` below denotes that directory; it is not a download command:

```bash
python3 make_asset_example.py
python3 "$MOTION_SKILL_DIR/scripts/asset_manifest.py" assets/manifest.json
python3 "$MOTION_SKILL_DIR/scripts/prepare_cutouts.py" --manifest assets/manifest.json --asset token-alpha --out assets/cutouts/token-alpha --method auto
python3 "$MOTION_SKILL_DIR/scripts/prepare_cutouts.py" --manifest assets/manifest.json --asset token-green --out assets/cutouts/token-green --method colorkey --key '#00ff00' --choke-px 1 --feather-px 0.5
```

On PowerShell use the actual script path or `$env:MOTION_SKILL_DIR` and `py -3`. Run each preparation once into its new directory. A second preparation with changed settings needs a new directory so prior evidence stays available.

## 7. Register derivatives and preserve provenance

Before using a prepared result in production, add the cutout, matte and shadow to the manifest with actual output hashes, the corresponding kinds and rights inherited from the permitted source transformation. Record the parent asset ID and preparation record in `source.locator`; copying a licence summary must not remove a restriction or attribution. The new manifest entries do not imply a new photograph or independent ownership of the source.

Keep original and derived files, source/mask/model hashes, licence evidence, explicit method and fallback reasons, EXIF/color handling, original/display/output dimensions, padding/source origin, alpha statistics, software versions and exact processing parameters. `provenance.json` binds these records to the output hashes. Keep it with the editable project, and rerun validation after replacing an input or changing a derivative.

The preparation script does not silently rewrite the project's manifest or grant rights to its outputs. Review the actual result, register the authorized derivatives, and then build the independently moving depth layers. Full-resolution finishing, distinct-shot comparison and every-boundary continuity review remain required.

For a documentary person cutout, bind the prepared output to the same authentic source and subject record used by the mode validation. A new alpha hash establishes a derivative, not a new photograph or proof of the depicted action. Recheck framing, reconstruction labels and captions in the final composition as well as checking the matte.
