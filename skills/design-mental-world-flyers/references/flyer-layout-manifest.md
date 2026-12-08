# Flyer layout manifest and objective checks

Use the manifest to preserve exact copy, canvas dimensions, three layer meanings and the assets needed to reproduce the flyer. The checker uses Python's standard library, performs no network calls, and never executes or renders the SVG.

Record `style_mode` in the production brief and mirror it in new layout manifests: `mental_world` by default, or `documentary` when explicitly selected. Follow `style-modes.md` independently of this checker. It currently does not validate that field, authenticate people or establish photo rights; its objective pass must not be reported as a subject-policy pass. The same three layer records remain required in both modes, with no narration/BPM/timing fields added for a still.

## Run the checker

```bash
python3 scripts/check_flyer.py --manifest flyer.json --image flyer.png --source flyer.svg --output inspection.json
```

The manifest path may also be positional. Supply exactly one of the positional path and `--manifest`. `--image` and `--source` are required. Exit status 0 means the objective checks passed; 1 means a failed check. Invalid CLI arguments produce status 2. Inspect `errors`, `warnings` and `unverified` in the report.

## Recommended manifest

```json
{
  "name": "Campaign name",
  "style_mode": "mental_world",
  "canvas": {"width": 1080, "height": 1350, "aspect_ratio": "4:5", "color_space": "sRGB"},
  "copy": {
    "headline": {"text": "Exact headline.", "svg_id": "headline"},
    "support": "Exact supporting words.",
    "cta": "Exact action."
  },
  "layers": {
    "background": {"visible": "The chosen environment", "meaning": "The mental world"},
    "midground": {"visible": "A mechanism frozen during change", "meaning": "How the idea happens"},
    "foreground": {"visible": "The hero and exact message", "meaning": "What must be understood"}
  },
  "fonts": [
    {"role": "headline", "family": "Metamorphous", "file": "Fonts/Metamorphous-Regular.ttf", "license": "Fonts/Metamorphous-OFL.txt", "embedded": true},
    {"role": "support", "family": "Orbitron", "file": "Fonts/Orbitron-Regular.ttf", "license": "Fonts/Orbitron-OFL.txt", "embedded": true}
  ],
  "assets": [
    {"file": "art.png", "sha256": "REPLACE_WITH_THE_ACTUAL_64_CHARACTER_SHA256"}
  ],
  "alt_text": "A useful description of the actual finished image."
}
```

The example names are illustrative; use the brand's actual fonts, wording and assets. Do not copy placeholder hashes or invent missing claims. Relative asset/font/license paths resolve from the manifest directory. Relative references inside the SVG resolve from the SVG's own directory.

## Supported existing Spearix manifest

The original sample uses `copy` values as strings, `layers` values as descriptive strings and a `fonts` mapping with role-to-filename entries plus `embedded`/`text_editable` booleans. The checker supports this form. Bare font filenames are checked in the manifest directory and then `Fonts/`. It reads actual TrueType/OpenType family names, not a guessed family from the filename. An adjacent `<Family>-OFL.txt`, `OFL.txt` or `LICENSE.txt` can be discovered when a legacy record omits the explicit license link; the report labels that discovery accurately. Prefer explicit file/license records for new projects.

An `art` object is treated as another asset record. When a source image has been embedded in the SVG and its external original is not packaged, its declared SHA-256 must match the embedded bytes. This supports a self-contained editable SVG without pretending an absent external file is present.

## What is checked

- PNG signature, header values, chunk bounds/CRCs, image-data presence, dimensions and optional declared aspect ratio. This is container inspection, not a full pixel decode.
- Intended color-space declaration and presence of sRGB/ICC PNG chunks. Profile conversion and print readiness are not established.
- Finite SVG viewBox matching the declared canvas.
- Exact copy against editable SVG text blocks. Whitespace and ordinary line wraps are normalized; case and punctuation are preserved. Whole blocks are compared, not permissive substrings. An optional `svg_id` constrains the comparison to that text element.
- Nonempty background, midground and foreground records. Structured records require visible content and meaning; the checker does not prove that viewers perceive those meanings.
- Font-file existence, family names where readable in TrueType/OpenType metadata, declared CSS font faces, embedding claims and matching bytes. License-file presence is checked; permission to use the font is not a legal conclusion from the checker.
- Embedded/local image references and declared asset hashes. External image/font URLs fail because offline availability cannot be verified.

## What still requires inspection

Open the actual PNG at full size and at its intended phone/print viewing size. Inspect hierarchy, legibility, contrast, overlaps, clipping, exact visible text, actual font selection, authentic logo geometry and clear space, all three layers, materials and the intended message. Source text presence is not OCR proof that it is visible in the PNG. Check factual claims and contacts against their sources. Use the PDF skill for a requested print PDF and establish the printer's actual profile requirements.

The checker supports editable SVG text, not outlined-only typography, arbitrary CSS layout engines or native PSD/AI internals. It recognizes typical line wraps using explicitly vertically displaced SVG spans; unusual per-glyph baseline effects may need separate text records and manual review. It cannot establish beauty, audience response, ownership, trademark accuracy, legal licensing rights or press certification.

Keep the report with the production manifest and record the separate visual inspection. A passing report is one objective gate, not a substitute for that review.
