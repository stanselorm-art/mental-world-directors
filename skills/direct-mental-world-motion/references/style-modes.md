# Style modes and declared subject evidence

`style_mode` makes the subject policy explicit. An omitted field means **`mental_world`**, preserving the existing inanimate-subject workflow. **`documentary`** is an explicit opt-in that permits appropriate people, photographs, cutouts, archival treatments, maps and documents within the same directing system. Selecting the Documentary Grade quality bar alone does not select documentary subjects.

Both modes retain the brand engine, background/midground/foreground meanings, measured duration/BPM formula, distinct-shot accounting, uniqueness and continuity gates, and the six transition meanings. Neither mode permits ordinary B-roll in place of authored layered motion. A person photograph can become a layer in a designed shot; a mode label does not turn an ordinary footage montage into the requested motion film. A flyer remains a still design with its own layout and readability checks; it does not acquire narration, music, BPM or shot-count requirements.

## 1. Select the mode using existing authorization

| Mode | Permitted subject direction | Required decision |
| --- | --- | --- |
| `mental_world` | Inanimate objects, words and graphic constructions carry the message. Keep human subjects out of the declared image/subject inventory. | Default when the brief omits `style_mode`; an explicit selection is also valid. |
| `documentary` | Appropriate people or other subjects may become foreground heroes. Use authentic supplied photographs/cutouts for photographic evidence. Truthful, clearly labeled nonphotographic illustrations are also possible. | Record the existing user instruction or explicit documentary-mode selection. Do not invent authorization or ask for it again when already supplied. |

Preserve the approved subject choice. If documentary mode has not been selected, continue the default object/word direction. Do not silently introduce a human hero because a reference film happens to use one. When an already authorized documentary direction needs its evidence assembled, complete that work from available project files; a bookkeeping field is not a reason for another permission question.

## 2. Real people: rights and truthful context

For **every use of an image containing real people**, retain the source asset, its hash, applicable rights/attribution, an explicit rights confirmation for the intended use, and evidence for the person's identity and the represented action/context. A rights declaration is separate from an assertion that the image proves a particular event. A photograph of someone standing beside equipment does not establish that they invented, owned, endorsed or operated it.

Do not fabricate photographs of real people or present a generated/altered identity as authentic photographic evidence. Do not depict a real person performing an unsupported action, even when a reconstruction label is present. Cropping, compositing and archival treatment must preserve the supported identity and contextual meaning. Keep the original photograph when preparing a photographic cutout, and retain the source/derivative relationship and both assets' rights records.

**Nonphotographic illustration is a separate route.** A truthful drawing or other clearly illustrative reconstruction of a real person is permitted in documentary mode when identity, action/context and rights are supported and the work is visibly identified as an **“Illustrative reconstruction.”** This route does not require inventing a camera original for a drawing. It requires the actual illustration asset and appropriate source/context evidence. The label does not authorize an invented event, a fabricated photo or an unsupported accusation.

Keep reconstruction labels legible whenever their absence would imply original evidence. Do not hide them in metadata, end credits or a tiny unreadable corner. Review their actual placement, duration and visibility in the final video or flyer. A validator can require a declared label; it cannot establish that the rendered viewer can read it.

Fictional human illustrations are permitted only in the explicitly selected documentary mode, with a nonphotographic illustrative treatment and a clear reconstruction label. Identify them as fictional in their description and presentation. Do not assign a real person's likeness to a fictional identity or use fiction labels to evade the real-person rules.

## 3. What the companion validator checks

`scripts/validate_style_mode.py` reads a separate **`mental-world-style-brief/1`** JSON record. It checks a complete declared inventory, local asset/rights hashes, source relationships, confirmations and context-evidence bindings. It verifies that declared photo/cutout files are readable still raster images. It does not perform facial recognition, detect image manipulation, establish historical truth, authenticate a licence or decide legal ownership.

A successful result is **`declarations_valid_review_required`**, with `actual_visual_review: "not_performed"`. It is not a finished-film quality pass, an identity certificate or a substitute for checking what the actual images depict. An honest inventory is required; calling a human an object or omitting an image from the record cannot make its use compliant. The tool rejects conflicting supplied records, but cannot discover an image that the caller has concealed from every input. Compare the inventory with the actual scene/layout source and final render during review.

Existing choreography, timeline and flyer-layout validators remain independent. They do not silently run this companion. Keep the same `style_mode` in the creative brief and relevant production record, run this gate when supplying its complete JSON inventory, and retain its report alongside the actual image review. Do not retrofit an incomplete header fragment into a claimed full validation.

### Top-level fields

| Field | Required value or meaning |
| --- | --- |
| `schema` | Exactly `mental-world-style-brief/1`. This is a companion record, not a replacement timeline/layout schema. |
| `style_mode` | Optional; exactly `mental_world` or `documentary`. Omission means `mental_world`; unknown values fail. |
| `documentary_opt_in` | Required nonempty string only in documentary mode. Record the existing authorizing instruction or explicit selection; it must be accurate. |
| `inventory_complete` | Explicit boolean `true`, asserting that all used subjects/images have been declared. This is a caller declaration, not automatic render inspection. |
| `subjects` | Nonempty array of subject records. |
| `used_images` | Explicit array of used image records. May be empty when objects/words are constructed without imported image assets. A declared person must have a corresponding image record. |

Other top-level project notes may remain, but this tool does not validate their brand, timing, layers or layout. Subject, image and context records reject unknown fields so misspelled evidence fields do not silently disappear.

### Subject records

Each subject has a unique, nonempty `id`, `kind` (`object`, `word` or `person`), and a nonempty `description`. A person also requires `identity: "real"` or `identity: "fictional"`. Objects/words must not carry a person `identity` field. Merely displaying a person's written name as typography is different from depicting that person; describe the actual visible subject honestly.

### Used image records

Create a separate record for each contextual image use when its caption, action claim or reconstruction treatment differs. The same source asset may therefore appear in more than one use record. Every image binds an existing asset manifest entry; a filename alone is insufficient.

| Field | Meaning |
| --- | --- |
| `id` | Unique use ID, such as `workshop-portrait-opening`. |
| `asset_id` | ID in the supplied `mental-world-assets/1` manifest. Used image kinds are `photo`, `cutout`, `texture` or `logo`; real-person image uses require a readable `photo`/`cutout` raster asset. In the existing asset vocabulary, an authored raster illustration can use `photo` as its image container kind; its actual nonphotographic nature is declared through `origin` and `depiction`. |
| `subject_ids` | Unique referenced subject IDs. May be empty for non-person background material. Every depicted real person must be represented in this inventory. |
| `contains_real_people` | Explicit boolean, consistent with the referenced person identities. |
| `origin` | `camera_original`, `photographic_cutout` or `authored_illustration`. This describes the image's actual origin; it does not replace the asset manifest's acquisition `source.kind`. |
| `depiction` | `photographic` or `nonphotographic`, describing how the image is presented. A real-person authored illustration must be nonphotographic. |
| `treatment` | `source_image` or `illustrative_reconstruction`. A real-person authored illustration and a fictional-person illustration require the latter. |
| `label` | Required for `illustrative_reconstruction`; its visible wording must explicitly contain **“Illustrative reconstruction.”** Additional explanation can follow. Do not attach this field to `source_image` as a substitute for choosing the correct treatment. |
| `original_asset_id` | Required for a real-person `photographic_cutout`. Binds a distinct rights-checked original `photo` asset. An illustration instead binds its context to the actual illustration asset. |
| `rights_confirmed` | Required `true` for every real-person image use. Records confirmation for this intended use in addition to the manifest's rights evidence. |
| `identity_confirmed` | Required `true` for every real-person image use; retain who/what the context evidence actually establishes. Do not confirm an unknown identity by guessing. |
| `actions_confirmed` | Required `true` for every real-person image use. All depicted or asserted conduct must be supported; a label cannot rescue a false confirmation. |
| `context` | Required for every real-person image use; structure below. |

The last four real-person fields do not belong on an image declared to contain no real people. For a non-person image an optional `original_asset_id` still resolves to an actual rights-checked photo. Fonts and audio remain governed by their existing asset records and other checks; they are not used-image entries in this companion.

An authentic photograph may have an accurate acquisition description such as `user_supplied`, `licensed_stock` or `archive_scan` in `source.kind`. Preserve that description. The validator rejects explicitly contradictory generated/procedural/synthetic/illustration/render provenance when the same record is asserted to be an authentic real-person photograph. This is a contradiction check on declarations, not image forensics. Do not change a truthful generated-origin record to `user_supplied` merely to bypass it.

### Context evidence

The `context` object contains exactly:

| Field | Binding |
| --- | --- |
| `statement` | Nonempty description of the supported identity and depicted/asserted action or context, including necessary limits. |
| `source_asset_id` | The actual image asset for a camera original or illustration; the original photograph's ID for a photographic cutout. |
| `subject_ids` | Exactly the real-person IDs depicted in this image use, without duplicates. |
| `evidence_path` | Existing local evidence file, relative to the asset manifest's directory. A caption record, provenance note, supplied account or document may be suitable; its content must actually support the statement. The image bytes themselves cannot double as the separate context record. |
| `evidence_sha256` | SHA-256 of that exact evidence file. Stale, missing, external, traversal and symlink-escape paths fail through the existing confinement helper. |

The validator reads and hashes the file; it does not decide whether its claims are true or sufficient. Review that sufficiency separately. A licence grant by itself does not normally establish identity, chronology or conduct. A single document can support multiple purposes when its actual content does so; retain the precise relevant location in the production evidence record.

## 4. Complete default example

Save the following as `style-default.json`. It uses procedural object/word constructions and imports no image assets, so no asset manifest is required for this particular check. The deliberately omitted `style_mode` demonstrates the preserved default.

```json
{
  "schema": "mental-world-style-brief/1",
  "inventory_complete": true,
  "subjects": [
    {"id": "order-ticket", "kind": "object", "description": "An inanimate order ticket carrying the argument"},
    {"id": "approval-word", "kind": "word", "description": "The foreground word APPROVED"}
  ],
  "used_images": []
}
```

```bash
python scripts/validate_style_mode.py style-default.json --output style-default-report.json
```

The output records `mental_world`, `mode_source: "default"`, and a declarations-only result. The assets and rules of the actual shot still require their existing checks. To make this same object-only brief explicitly documentary, add `"style_mode": "documentary"` and an accurate `documentary_opt_in` string; documentary mode does not require a human subject.

## 5. Complete documentary example with a local fictional illustration

This executable example uses an explicitly fictional, nonphotographic person icon. It creates its own original Pillow artwork and hashes the actual files. It does **not** fabricate a photograph, a real-person identity, a permission grant from someone else, or historical evidence. The example's mode selection is part of the teaching example; it is not authorization to change a user's existing film brief.

Run this Python block from the motion skill directory. It creates a new `style-example` directory and refuses to overwrite an existing one. Its small drawing tests the record contract; it is not a film art-direction sample or an aesthetic quality claim.

<!-- style-documentary-example:start -->
```python
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path("scripts").resolve()))
from asset_manifest import file_sha256
from validate_style_mode import validate_style_mode

root = Path("style-example")
root.mkdir(exist_ok=False)
(root / "images").mkdir()
image_path = root / "images" / "fictional-person.png"
canvas = Image.new("RGB", (640, 480), "#10242c")
draw = ImageDraw.Draw(canvas)
draw.ellipse((266, 80, 374, 188), fill="#f4d3a1")
draw.rounded_rectangle((225, 205, 415, 390), radius=30, fill="#67b5bc")
draw.text((28, 25), "Illustrative reconstruction", fill="white")
draw.text((28, 440), "Fictional person; locally authored example", fill="white")
canvas.save(image_path)

asset = {
    "id": "fictional-person-art",
    "path": "images/fictional-person.png",
    "kind": "photo",
    "sha256": file_sha256(image_path),
    "source": {
        "kind": "original_procedural_illustration",
        "creator": "The author of this local teaching example",
        "locator": "Original Pillow shapes in the style-modes.md example"
    },
    "rights": {
        "status": "owned",
        "license": "Original example artwork",
        "allows_derivatives": True,
        "allows_commercial": True,
        "attribution": "",
        "owned_declaration": "This example's author created the simple original artwork and permits its reuse."
    }
}
manifest = {"schema": "mental-world-assets/1", "project_use": "commercial", "assets": [asset]}
manifest_path = root / "manifest.json"
manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
brief = {
    "schema": "mental-world-style-brief/1",
    "style_mode": "documentary",
    "documentary_opt_in": "This teaching example explicitly selects documentary mode for a fictional illustrated person.",
    "inventory_complete": True,
    "subjects": [{"id": "fictional-worker", "kind": "person", "identity": "fictional",
                  "description": "A fictional schematic person, not a real person's likeness"}],
    "used_images": [{"id": "fictional-worker-use", "asset_id": "fictional-person-art",
                     "subject_ids": ["fictional-worker"], "contains_real_people": False,
                     "origin": "authored_illustration", "depiction": "nonphotographic",
                     "treatment": "illustrative_reconstruction", "label": "Illustrative reconstruction"}]
}
brief_path = root / "brief.json"
brief_path.write_text(json.dumps(brief, indent=2) + "\n", encoding="utf-8")
report = validate_style_mode(brief_path, asset_manifest=manifest_path)
print(json.dumps(report, indent=2))
```
<!-- style-documentary-example:end -->

Run the actual CLI on those created files:

```bash
python scripts/validate_style_mode.py style-example/brief.json --assets style-example/manifest.json --output style-example/report.json
```

This is a valid complete documentary record. It deliberately has no real-person confirmations/context because no real person is claimed. Its image container kind uses the existing `photo` asset category, while `origin` and `depiction` explicitly identify the illustration. The final output still requires the separate visual/source review recorded as unperformed.

## 6. Assemble a real-person record from existing evidence

For a real-person image, use the actual existing project asset and evidence. Do not create an example photograph or a fictional context note and claim they establish a real identity. The complete helper below constructs a single-use brief from supplied values, computes the evidence hash, and immediately applies the real validator. It never manufactures a licence or a positive confirmation.

```python
from pathlib import Path
import sys

sys.path.insert(0, str(Path("scripts").resolve()))
from asset_manifest import confined_file, file_sha256, load_manifest, require_asset
from validate_style_mode import validate_style_mode

def real_person_style_brief(manifest_path, *, asset_id, description, opt_in,
                            statement, evidence_relative_path,
                            rights_confirmed, identity_confirmed, actions_confirmed,
                            origin="camera_original", original_asset_id=None):
    loaded = load_manifest(manifest_path)
    asset, _ = require_asset(loaded, asset_id)
    evidence = confined_file(loaded["root"], evidence_relative_path, "context evidence")
    source_id = original_asset_id if origin == "photographic_cutout" else asset["id"]
    illustration = origin == "authored_illustration"
    image = {
        "id": "person-image-use", "asset_id": asset["id"], "subject_ids": ["person"],
        "contains_real_people": True, "origin": origin,
        "depiction": "nonphotographic" if illustration else "photographic",
        "treatment": "illustrative_reconstruction" if illustration else "source_image",
        "rights_confirmed": rights_confirmed, "identity_confirmed": identity_confirmed,
        "actions_confirmed": actions_confirmed,
        "context": {"statement": statement, "source_asset_id": source_id,
                    "subject_ids": ["person"], "evidence_path": evidence_relative_path,
                    "evidence_sha256": file_sha256(evidence)}
    }
    if origin == "photographic_cutout":
        image["original_asset_id"] = original_asset_id
    if illustration:
        image["label"] = "Illustrative reconstruction"
    brief = {
        "schema": "mental-world-style-brief/1", "style_mode": "documentary",
        "documentary_opt_in": opt_in, "inventory_complete": True,
        "subjects": [{"id": "person", "kind": "person", "identity": "real", "description": description}],
        "used_images": [image]
    }
    return brief, validate_style_mode(brief, asset_manifest=manifest_path)
```

Pass the actual prior authorization, source description and supported statement. The three confirmation arguments must be actual boolean confirmations; the helper has no permissive defaults. For a cutout, retain the original photo and pass its asset ID. For an authored nonphotographic illustration, context binds the illustration asset itself and its supporting evidence; it does not require a nonexistent original photograph. Do not call a drawing photographic to avoid a reconstruction label.

After writing the complete returned brief to UTF-8 JSON, use the same CLI shown above. Preserve the old report or choose a new report filename after a revision. Unknown mode values, missing inventories, unknown images, stale hashes, missing confirmations, unbound people, inappropriate generated photographic claims and unlabeled reconstructions fail with exit status 2. Successful CLI execution prints the report and returns 0. `--output` publishes a complete new report and refuses an existing path or symlink, protecting input images, evidence and earlier reports.

## 7. Review the actual use

Compare every source/layout image use with the declared inventory. Inspect the actual pixels and source record: who is shown, what action is visible, what the framing or caption implies, and whether a reconstruction label remains readable. Confirm the evidence supports that use and retain required attribution. Source rights, identity/context truth and visual quality are separate questions; passing one does not establish the others.

For a film, continue the existing final-frame, transition, narration, audio and export review. For a flyer, inspect the final still, hierarchy, phone-size readability and print/screen delivery. Keep unresolved visual/source review or evidence gaps explicitly unresolved. The mode switch changes the permitted subject vocabulary; it does not weaken the rest of the directing system.
