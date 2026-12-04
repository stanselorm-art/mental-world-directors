# Exact brand lookup

Read `brand-framework.md` for the method and provenance; this file explains the offline helper. The helper needs Node.js and performs no network calls.

## Minimal call

From the skill directory:

```bash
node scripts/brand_engine_cli.cjs --archetypes Magician,Ruler,Outlaw --worlds Sci-Fi --journey "Rites of Passage" --primary-font Metamorphous --secondary-font Orbitron
```

For repeatable production, use a JSON brief:

```json
{
  "name": "Spearix",
  "archetypes": ["Magician", "Ruler", "Outlaw"],
  "worlds": ["Sci-Fi"],
  "journey": "Rites of Passage",
  "primary_font": "Metamorphous",
  "secondary_font": "Orbitron",
  "aesthetics": ["Angura Kei", "Divine Machinery"],
  "approved_aesthetic_override": true
}
```

```bash
node scripts/brand_engine_cli.cjs --input brief.json
```

This example reconstructs the established Spearix palette, but the uploaded HTML contains no saved Spearix state. Its world/journey input is an explicitly chosen compatible example, not a claim to have recovered the brand's historical settings. The two established aesthetics jointly span four worlds, so they are a creative override outside the palette calculator's one-to-three-world state. Preserve the approved palette.

## Inputs and results

Required: `archetypes` (exactly three, in role order), `worlds` (one to three distinct source worlds), and `journey` (source mental-movie name). Font aliases such as warrior/Hero, seeker/Explorer and orphan/Everyman normalize to source archetype names. `Science Fiction` normalizes to `Sci-Fi`.

Optional: `brightness`, `saturation`, `neutral_world` (`blend` or a selected world), `primary_font`, `secondary_font`, `aesthetics` (catalogue names or IDs), `approved_aesthetic_override` (true only when a brief already establishes an override). An explicit `hue_mode: "custom"` plus `hues` accepts three whole-number 0–359 hues. It remains labelled custom rather than source-preset exact.

The source defines role hierarchy but no creative percentage weights. `creative_expression_weights` is null by default. Supply `expression_weights` and `expression_weight_units` only when the user has specified such weights. The output separately exposes the font algorithm's internal `[3,2,1]` preference weights; never present them as a mandated 50/33/17 or any other brand-expression ratio.

`status` is `ok` or `preset_unavailable`. A missing ordered preset returns no colors and may suggest an existing repeated-archetype ordering; it does not silently apply that suggestion. Invalid inputs raise an error and exit code 2.

The result contains exact palette arithmetic, source metadata, interpreted role/world/journey lenses, both role font shortlists, retained confirmed font evidence, and requested-aesthetic statuses. A requested aesthetic can be `compatible_exact`, `compatible_component`, `outside_selected_worlds`, `approved_creative_override`, or `not_found`. The `combinedRequestedWorlds` union and `exceedsCalculatorWorldLimit` are explicit. Accepted catalogue commentary is distinguished from classification-only manual overrides.

Retain approved brand values. Use computed candidates for unconfirmed decisions or to check compatible source arithmetic; do not replace an approved palette or font merely because the calculator recommends something else. Verify actual font files and artwork pixels before rendering.

## Verification

```bash
node scripts/brand_engine_test.cjs
```

The helper checks fixed source-derived palettes, ordering failures, manual hues, round-half-up defaults, aliases, confirmed-font statuses and the Spearix aesthetic conflict. When the original HTML is available, pass its absolute path to additionally compare the extracted engine bytes and representative outputs with the original source:

```bash
node scripts/brand_engine_test.cjs /absolute/path/to/color-wheel-v4.7.html
```

The bundled module includes all 1,464 ordered presets, 1,951 font records and 300 aesthetic assignments, so it does not require the original HTML for ordinary operation. This is a source-faithful classifier and calculator; classifications and creative lenses are not scientific personality diagnoses.
