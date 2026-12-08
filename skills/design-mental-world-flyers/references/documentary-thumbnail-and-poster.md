# Documentary thumbnails and matching posters

Use this route for the promotional stills of an explicitly selected documentary, or for a standalone documentary-style still whose creator brand has already been resolved. It produces three different thumbnail propositions, a recommended 1280×720 thumbnail, the actual 168×94 previews, and a matching 1080×1350 flyer with editable source. The fixed craft requirements stay the same when the creator brand changes.

The production entry point is `scripts/make_thumbnail.py`. It uses the locally installed motion companion's actual `look_profile`, `compositor.profile_skin`, `compositor.typography`, `compositor.finishing` and quality measurement modules. It does not copy a second implementation of the brand engine or grade. No source asset, font, model or dependency is acquired while it runs.

For a still without a film, build `direction/look_profile.json` first using the motion companion's [brand-look system](../../direct-mental-world-motion/references/brand-look-system.md). Use the supplied kit, a confirmed creator description or the explicitly disclosed neutral default. A documentary's subject company is not automatically the creator brand. A real company name without confirmed identity is insufficient to invent its colours or fonts.

## What the package preserves

| Requirement | Production behaviour |
| --- | --- |
| Brand colours | Background, type and one graphic accent resolve from `thumbnail.background_role`, `thumbnail.text_role` and `thumbnail.accent_role` into the profile palette. The package never replaces these with a channel template's colours. Natural colours in an authorized photograph remain source-image content. |
| Exact type | Every thumbnail uses the profile's actual display font file. The flyer uses its display and text roles. Original font bytes, name metadata, hashes and full notices are retained and embedded in the SVG. There is no silent fallback. |
| Material and finish | Paper/surface/grain settings, edge character, numeric grade, bloom, halation, vignette, grain and sharpening come from the same validated profile as the film. The shared finishing chain runs once after the still is composed. |
| Motion and sound identity | The profile's motion personality informs the frozen directional geometry and contact treatment. Complete motion and sound settings remain in provenance. A static package does not generate music, narration, an edit schedule or a shot count. |
| One hero | One exact local source is retained with its hash, provenance and rights declaration. A lossless render derivative records orientation, colour handling and transparent-border removal. Scaling preserves proportions; the portrait image is recomposed. |
| Exact logo | The flyer uses the profile's original SVG and notice. Its vector bytes remain unchanged, with local rasterization for the PNG. The logo is omitted from thumbnails so an incidental wordmark cannot silently exceed the complete word budget. |
| Readable copy | Each thumbnail has 2–4 visible words, or the stricter maximum in the profile. The saved full image, generated glyph masks and the actual small image are independently checked. Human reading remains a separate gate. |
| Editable deliverable | SVG text remains live text; the relationship shapes remain vector geometry. The original hero, exact mark, fonts, notices, material planes, brief and look profile are packaged separately. The SVG is explicitly the editable **pre-finish** composition. |

A light creator palette may need a dark role for documentary packaging. Record that choice as a profile override before rendering. The builder refuses a selected background whose linear sRGB luminance exceeds 0.18; it does not secretly turn the brand black. Likewise, it does not reduce a too-long headline or replace a font just to make the layout pass.

## Author three propositions before rendering

A proposition says what the viewer will discover. It is more specific than “interesting,” “dramatic” or “high contrast.” Each concept needs its own proposition, a spatial relationship that expresses it, and exact short copy. Changing a colour, crop or headline alone does not create a new concept.

The supplied local builder implements three original, nonnumeric relationship studies:

| Composition | Relationship | Appropriate documentary question |
| --- | --- | --- |
| `hero_right` | A receipt-shaped mechanism emerges from beneath the hero. A large left text mass names the concealed consequence. | What is the hidden cost behind the promise? |
| `hero_left` | A visibly broken tether connects neither side completely. The hero and opposite text mass emphasize a failed connection. | What happens when one promise breaks? |
| `hero_center` | A central hero hides the lower part of a rising symbolic structure. Text occupies a separate upper field. | What does the appearance of success conceal? |

These are relationship choices, not three interchangeable arrangements for any story. Select them only when their stated meanings fit the authored brief. If the story needs another proposition, author its geometry deliberately in the builder and preserve the same profile and checker contracts. The rising structure has no axes, values or labels: it makes no quantitative claim about a real company. Do not present it as a measured chart.

The build requires three unique ids, three distinct propositions and one use of each relationship. Its recommendation comes from the brief; the report explains the chosen proposition and visual mechanism. It does not invent click-through predictions or claim that an automated ranking has been tested with viewers.

## Complete input contract

The Python API is:

```python
build_package(brief, look_profile, output_dir, *, motion_skill=None)
```

`brief` is a dictionary or a local JSON path. `look_profile` names the actual validated profile. `output_dir` must not exist; even an empty existing folder is preserved. `motion_skill` may select an already available companion directory. Otherwise the sibling skill layout, or `MOTION_SKILL_DIR`, is used. Missing tools or source files produce an error; nothing is downloaded.

The brief uses `documentary-packaging-brief/1` when a `schema` is supplied. Its required fields are `concepts`, `recommended_concept`, `hero` and `flyer`. `recommendation_reason` and `style_mode` are optional. Calling this explicitly documentary packaging route defaults its mode to `documentary`; the general flyer skill's omitted mode remains `mental_world`.

Each concept has exactly `id`, `headline`, `proposition` and `composition`. Ids use lowercase letters, digits and hyphens. Headline case, punctuation and spelling are preserved; the renderer may introduce line breaks. Each flyer has exact `title`, `subtitle` and `footer` strings. It never invents a date, contact, offer, statistic or sponsor.

The hero record requires `path`, `sha256`, `source` and `rights`. Optional fields are `id`, `kind`, `description`, `visible_text` and the documentary-person evidence fields below. `kind` is `object`, `product`, `document` or `person`; the default is `object`. Prefer an explicit `visible_text: []` for a source with no embedded lettering. If that inventory is omitted, the report discloses the empty-inventory assumption for actual-image review. Embedded words are refused by this particular layout route, because its exact headline already supplies the complete word inventory. Choose another authorized source or author a combined-copy layout instead of deleting a necessary label.

Rights declarations are not legal or identity authentication. A person additionally requires `style_brief`, `asset_manifest`, `subject_id` and `image_id` that bind the actual file to the existing documentary style validator. Its declared rights, original-image and truthful-context checks still apply. A reconstruction needing a visible label cannot use this route while omitting that label. The offline demonstration uses one original geometric object and no user assets.

## Runnable standalone example

Run this from the repository root. It builds a fresh Northvale profile and one original parcel, writes the complete brief, then renders the package. The 100 BPM value is retained from the existing fictional brand kit as identity metadata; no audio is produced. Choose another fresh output directory for a later run.

```bash
python - <<'PY'
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

repo = Path.cwd()
motion = repo / "skills/direct-mental-world-motion"
sys.path.insert(0, str(motion / "scripts"))
from build_look_profile import build_profile
from look_profile import load_profile

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

art = module("standalone_documentary_art", repo / "examples/documentary-demo/demo_art.py")
maker = module("standalone_documentary_packaging", repo / "skills/design-mental-world-flyers/scripts/make_thumbnail.py")
project = repo / "outputs/static-northvale"
kit = repo / "examples/documentary-demo/brands/northvale/brand_kit.json"
kit_data = json.loads(kit.read_text())
profile_path = project / "direction/look_profile.json"
build_profile(kit, output=profile_path, project_bpm=kit_data["sound"]["bpm"])
profile = load_profile(profile_path)
hero = project / "parcel.png"
art.prop("parcel", profile, cutout=True).save(hero)
brief = {
    "schema": "documentary-packaging-brief/1",
    "style_mode": "documentary",
    "concepts": [
        {"id": "hidden-cost", "headline": "THE HIDDEN COST", "proposition": "The hidden cost behind a simple delivery promise", "composition": "hero_right"},
        {"id": "broken-promise", "headline": "ONE BROKEN PROMISE", "proposition": "One missed promise can undermine the whole company", "composition": "hero_left"},
        {"id": "success-hides", "headline": "WHAT SUCCESS HIDES", "proposition": "A successful-looking metric conceals customer harm", "composition": "hero_center"}
    ],
    "recommended_concept": "hidden-cost",
    "hero": {"path": str(hero), "sha256": hashlib.sha256(hero.read_bytes()).hexdigest(), "kind": "object", "source": "original_procedural", "rights": "Original project artwork", "visible_text": []},
    "flyer": {"title": "The Promise of Tomorrow", "subtitle": "A fictional documentary about the price of a promise.", "footer": "ASTER RELAY / FICTIONAL STORY"}
}
(project / "packaging-brief.json").write_text(json.dumps(brief, indent=2) + "\n")
result = maker.build_package(brief, profile_path, project / "package", motion_skill=motion)
print(json.dumps({"status": result["status"], "outputs": result["outputs"]}, indent=2))
PY
```

For an existing film's profile and an authored brief, the CLI performs the same build:

```bash
python skills/design-mental-world-flyers/scripts/make_thumbnail.py \
  --brief outputs/static-northvale/packaging-brief.json \
  --look-profile outputs/static-northvale/direction/look_profile.json \
  --out outputs/static-northvale/package-second-build \
  --motion-skill skills/direct-mental-world-motion
```

To produce Voltcrate, the same example can use its existing kit and a fresh `outputs/static-voltcrate` folder. The kit supplies its own palette, condensed display font, industrial material, finishing and motion/sound identity. Keep the story and copy identical for the two-brand comparison; generate the original prop through that profile so its material and colours match the film.

## Output files and editing

All paths in `package-report.json`'s `outputs` map are relative to the package folder.

| Output | Purpose |
| --- | --- |
| `thumbnail.png`, `thumbnail-168x94.png`, `thumbnail.svg` | Byte-identical aliases of the recommended concept's finished image, actual small preview and editable pre-finish source. |
| `thumbnail-ID.png`, `thumbnail-ID-168x94.png`, `thumbnail-ID.svg` | Each independently composed proposition at full and intended small size, with live source text and geometry. |
| `thumbnail-ID.json`, `thumbnail-ID-check.json` | Exact source/profile hashes, text specifications, global masks, hero transform, visible-word inventory and actual objective check report. |
| `flyer.png`, `flyer.svg`, `flyer-layout.json`, `flyer-check.json` | The recomposed 4:5 artwork, editable source, exact copy/font/asset manifest and actual source plus native-pixel contrast results. |
| `concepts-contact-sheet.jpg`, `concepts-168x94.png` | All concepts together. The small strip contains the three exact 168×94 images without enlarging them. |
| `direction/look_profile.json` and its referenced assets | The byte-identical profile, original fonts, exact logo, licences, source snapshots and actual LUT evidence. |
| `assets/`, `masks/`, `*-prefinish.png` | Original hero, lossless render derivative, material/contact layers, actual glyph coverage and pre-finish composition for reproducibility. |
| `brief.json`, `sources/brief.original.json`, `SOURCE_NOTES.md` | Portable production brief, exact original brief snapshot, source/rights statements and notice locations. |
| `package-report.json` | Recommendation, all output paths, profile/selected-thumbnail/flyer hashes, shared module hashes, complete brand settings and review status. |

The package is **digital sRGB**. A PNG is a flattened delivery, while the SVG has separately editable text, shape and image elements. It is not a native Photoshop or Illustrator file. The final PNG includes spatial finishing that is intentionally not approximated by a different SVG filter implementation. After changing copy or composition, rerun the builder into a fresh folder to apply the recorded finishing and recreate the masks, previews and reports. Editing only the SVG does not update the PNG or its evidence.

The original parcel fixture is reproducible from the packaged brief, profile and hero after relocation. Person/context validation may still require the original external rights evidence; retain those records with the production archive and follow the paths disclosed in its report. Do not assert a self-contained rights archive merely because the visible pixels are embedded.

The copied fonts use recognized redistribution licences; unknown font embedding terms fail explicitly. Retain every supplied notice and its attribution. The source notes record the actual licences rather than granting new rights to a supplied photograph or creator mark.

## The small-image and source gates

The builder calls both real checkers before publishing a package. A source change during the build aborts publication. Existing outputs, URL inputs, network-share paths, symlink inputs, stale hero hashes, invalid profiles, oversized inputs and copy overflow are refused.

The thumbnail manifest is `documentary-thumbnail/1`. Its `text_regions` contain the exact `render_type` specification, font role/hash, native position and a 1280×720 grayscale mask. The checker independently loads the actual profile/font, rerenders the exact glyphs, compares the mask pixels and decodes the saved images. It does not trust a reported font size or “pass” flag.

```bash
python skills/design-mental-world-flyers/scripts/check_thumbnail.py \
  --manifest outputs/static-northvale/package/thumbnail-hidden-cost.json \
  --image outputs/static-northvale/package/thumbnail-hidden-cost.png \
  --preview outputs/static-northvale/package/thumbnail-hidden-cost-168x94.png \
  --look-profile outputs/static-northvale/package/direction/look_profile.json

python skills/design-mental-world-flyers/scripts/check_flyer.py \
  --manifest outputs/static-northvale/package/flyer-layout.json \
  --image outputs/static-northvale/package/flyer.png \
  --source outputs/static-northvale/package/flyer.svg
```

The thumbnail's proportional Lanczos reduction contains 1280×720 in **167×94**, placed at the left of a **168×94** image. The final right column uses the profile's selected background colour. The checker reproduces those exact pixels; it refuses an independently redrawn, stale, stretched or cropped preview.

The objective thumbnail floors are 9 pixels of nominal alphanumeric glyph height at preview scale, 8 pixels of actual reduced word ink, 3 pixels of ink clearance from each content edge, native local contrast of 4.5:1 and preview local contrast of 3:1. These are this production route's conservative layout checks, not universal platform rules or a claim of accessibility certification. Prefer stronger contrast where the actual image supports it. The builder also measures every flyer text block against its actual finished pixels and requires at least 4.5:1 local glyph contrast.

`check_flyer.py` verifies dimensions, exact normalized source copy, actual font metadata/embedding, notice files and asset hashes. Its standalone run does not rasterize the SVG or inspect the final image. The builder separately records the native glyph contrast measurements in `flyer-check.json`. A browser or design editor can render the SVG differently; verify the intended editor before claiming source-to-raster parity there.

## Actual visual review and correction

Open each saved 168×94 file at its actual pixel size, without zooming. Read all words and identify the one hero. Check that the curiosity proposition is still legible as a relationship, rather than relying on the explanatory text in the report. Compare all three at once: a small object position change is not enough to establish a new concept.

Inspect the full thumbnail and the native flyer too. Check text/hero separation, clean material edges, contact shadows, actual logo geometry and clear space, all supporting copy, and meaningful background/midground/foreground relationships. Check for text already present in a photograph or document that was omitted from the declared inventory. If the numerical checks pass but a word, silhouette or relationship is weak, change the actual geometry and rerender; do not merely edit the review status.

For the original demo, the recommended hidden-cost concept leads with the concrete consequence. The broken-connection concept asks a different question about trust. The obscured-growth concept questions the apparent success metric. The same authorized parcel may appear in all three because its relationship and proposition change; the distinct mechanism is visible, not just described in metadata.

Record the file hashes you inspected, observations at native and small size, changes made and remaining limits. The automatic report intentionally returns `status: rendered_review_required`, `quality_pass: null` and `manual_review.status: not_performed`. `check_thumbnail` returning `valid` and the source checker returning `passed` are objective evidence, not an artistic approval. Do not convert them into a visual pass without actually opening the images.

## Other formats and print requests

This implemented route delivers 1280×720 thumbnails and a recomposed 1080×1350 flyer. For a requested 1080×1920 adaptation, author a portrait composition around that reading height and rerun the same profile-driven type/material/finish pipeline; do not claim that the existing 4:5 PNG is a 9:16 export or simply crop its footer. Keep the original concept count separate from its format adaptations.

For A4 or Letter print, first establish the printer's trim size, bleed, safe area, expected resolution and actual colour profile. Recompose at the resulting full-bleed dimensions, retain live text/vector assets, and inspect the produced PDF. The digital package makes no CMYK or press-readiness claim. No print profile, bleed or extra format is invented when none was requested. See [production QA](production-qa.md), [flyer layout manifests](flyer-layout-manifest.md) and [still finishing](still-finishing.md) for those established workflows.
