# Brand framework extraction for motion and flyer skills

## Contents

- [Scope and evidence](#scope-and-evidence)
- [The controlling brand model](#1-the-controlling-brand-model)
- [Exact palette construction](#2-exact-palette-construction)
- [Typography selection](#3-typography-selection-without-invented-matches)
- [Aesthetic selection](#4-aesthetic-selection-and-the-limits-of-its-evidence)
- [Original shot schema](#5-original-image-shot-schema-and-adaptation)
- [Spearix mappings and exceptions](#6-spearix-verified-mappings-and-important-exceptions)
- [Bundled implementation](#7-bundled-implementation)

## Scope and evidence

This analysis reads both attached files directly. The uploaded HTML is **Brand Colour Studio v4.7**, an offline brand palette calculator and brand-guidelines prompt builder. It embeds **1,464 ordered hue presets**, **1,951 font-family classifications**, and **300 aesthetic-world assignments**. The Markdown is a **blank 11-section image/shot specification**, not a worked image prompt. Neither upload contains a Spearix brand entry, a subworld taxonomy, the three consciousness-layer doctrine, or named painting-master layouts. Those new directing requirements come from the current user message. Preserve that distinction when writing the skills.

Source references below use original file line numbers. The HTML contains several very long single-line JSON arrays, so keys/record names are also specified where useful.

## 1. The controlling brand model

The HTML's concise model is **archetype → hue; world → brightness; mental movie → saturation** (HTML 62, 229–344). These inputs also shape written identity, fonts and aesthetics. The source insists on synthesis: begin with what the real brand does, what it stands for and who it helps; blend the archetypes in their given order; turn the selected movie into the customer's journey; combine worlds into one atmosphere; then apply that foundation consistently (HTML 983–988).

The **customer is the hero**. The brand supplies a tool, useful support, environment or guidance. Do not turn the journey into a celebration of the brand as savior (HTML 126, 818–827, 889, 984).

The primary archetype leads motivation/personality, the secondary shapes delivery, and the tertiary adds nuance. The original source gives no fixed percentages for this combination. Repeated archetypes reinforce character; they do not count as distinct matching traits. Its creative archetype and world lenses are explicitly authored interpretations, not psychological findings or extra CSV data (HTML 795, 953–958).

### Archetypes

| Archetype | Anchor hue | Legacy wheel range | Neutral-source group | Authored creative lens |
|---|---:|---|---|---|
| Outlaw | 0° | 346–359° / 0–15° | White | Autonomy; constructive challenge to stale conventions |
| Hero | 30° | 16–45° | White | Courage, effort, progress, capable action |
| Innocent | 60° | 46–75° | White | Hope, sincerity, simplicity, reassurance |
| Jester | 90° | 76–105° | Black | Play, wit, lightness without trivializing a problem |
| Sage | 120° | 106–135° | Black | Inquiry, understanding, useful clarity |
| Explorer | 150° | 136–165° | Black | Curiosity, self-direction, discovery |
| Caregiver | 180° | 166–195° | Black | Care, steadiness, support, dignity and agency |
| Everyman / Regular Person | 210° | 196–225° | Black | Belonging, familiarity, accessibility |
| Creator | 240° | 226–255° | Black | Imagination, craft, original expression |
| Ruler | 270° | 256–285° | White | Responsibility, standards, composed leadership |
| Magician | 300° | 286–315° | White | Possibility, wonder, meaningful transformation |
| Lover | 330° | 316–345° | White | Connection, appreciation, sensory warmth |

**These anchor hues are not the final three brand hues.** Exact ordered CSV presets supersede the earlier wheel-sector assumptions, including any repeated or out-of-range values (HTML 223–280). Source aliases in the font engine are: warrior → Hero, seeker → Explorer, destroyer → Outlaw, orphan → Everyman, fool → Jester (HTML 518).

### Worlds and tonal settings

| World | Allowed HSB brightness | Rounded default B | Black HSL lightness | White HSL lightness | Creative atmosphere |
|---|---:|---:|---:|---:|---|
| Horror | 6–23% | 15% | 1% | 95% | Uncertainty, tension, relief; not automatically gore |
| X-Punk | 24–40% | 32% | 2% | 96% | Unconventional expression and questioning defaults |
| Sci-Fi | 41–57% | 49% | 3% | 97% | Invention, systems, future possibility, precision |
| Fantasy | 58–74% | 66% | 4% | 98% | Wonder, story, possibility, textured imagination |
| Neutral | 75–92% | 84% | 5% | 99% | Familiarity, clarity, the real offering |

Sources: HTML 283–288 and 810–815. "Science Fiction" normalizes to "Sci-Fi" in matching engines.

Select **one to three distinct worlds**. For a blend, brightness spans the lowest selected lower bound to the highest selected upper bound; default brightness is the midpoint of that outer interval, rounded half up. It is not the average of each world's rounded midpoint. The combined mood should remain one coherent creative world (HTML 322–339).

### Mental movies and customer journeys

| Mental movie | HSB saturation range | Rounded default S | Customer-hero arc in source |
|---|---:|---:|---|
| Monster in the House | 13–20% | 17% | Recognize constraining problem → gain support → act → regain control |
| Whydunit | 21–27% | 24% | Confusion → inquiry → clarity → informed choice |
| Institutionalized | 28–34% | 31% | Group expectations → examine values → choose participation/change/exit → better fit |
| SuperHero | 35–41% | 38% | Feel distinctive → develop strength → accept responsibility → contribute as oneself |
| Golden Fleece | 42–49% | 46% | Pursue goal → obstacles/learning → support → meaningful transformation |
| Dude with a Problem | 50–56% | 53% | Ordinary life disrupted → adapt → capable decisions → regain footing |
| Rites of Passage | 57–63% | 60% | Life change → resistance/uncertainty → acceptance and capability → a new stage |
| Out Of a Bottle | 64–70% | 67% | Imagine possibility/shortcut → experience change → learn limits → grounded choice |
| Buddy Love | 71–77% | 74% | Missing connection → complementary relationship/community → friction → mutual belonging |
| The Fool Triumphant | 78–85% | 82% | Underestimated → resourceful authenticity → challenge expectations → earn a place |

Sources: HTML 290–300, 341–344, 817–827. The literal names and capitalization above are source keys. These are chosen narrative lenses, not one universal factual model of every customer. Specific brand journey notes refine the lens.

## 2. Exact palette construction

1. Normalize the three archetype names, preserve their order and look up the exact tuple in `PRESET_ROWS` / `PRESET_INDEX`. `Archetype Values - All.csv` supplies three hues as one ordered set. The catalogue has 12 pure, 132 dual and 1,320 triad rows (HTML 246–280).
2. If the order is absent, the preset is unavailable. For a two-archetype blend, a suggested listed order places the repeated archetype first and second. The user may explicitly select manual hue mode. Do not silently fix, reorder or substitute hues.
3. Take one common HSB brightness from the selected world's allowed interval and one common HSB saturation from the selected movie's interval. Defaults use `floor(x + 0.5)` (round half up), with in-range integer adjustments supported.
4. Produce primary, secondary and tertiary colors with their exact three hues and shared S and B. Maintain float precision until RGB channel rounding. **HSB S and HSL S are different.**
5. Select the black source from black-group selected archetypes by greatest numerical hue. If none are selected, take the greatest hue across all three. Select the white source from white-group selected archetypes by smallest numerical hue, falling back to the smallest across all three. Equal hues keep primary-before-secondary-before-tertiary order (HTML 416–423).
6. For each neutral, convert the chosen source HSB color to HSL. Keep its hue and HSL saturation; replace only HSL lightness with the world's black or white target. Convert back to RGB (HTML 435–440).
7. For mixed worlds, neutrals may use one selected world's targets or the half-up midpoint of the outer target values. The HTML expressly labels the blend midpoint an **implemented assumption**, not an original supplied rule (HTML 85, 322–339, 893–896).
8. HEX and RGB share the same rounded eight-bit sRGB channels. Unprofiled CMYK and loaded-reference Pantone matches are approximate metadata; neither is an exact print specification or feedback input to palette generation (HTML 397–405, 897–903).

The ready-to-run `scripts/brand_engine.cjs` preserves the original brand, font, aesthetic engines before the DOM code. It can be required with Node and supplies `lookupPreset`, `palette`, `FontEngine.recommend`, `AestheticEngine.recommend` (without the interactive UI). All source catalogue records remain embedded in that module; the compact JSON reference and approved-aesthetic index support source inspection without running the calculator. Actual font binaries are not included in the HTML.

## 3. Typography selection without invented matches

The catalogue combines two **separate** evidence sources: the assigned ordered archetype set and evaluated primary/secondary/shadow traits. Select the stronger matching source; never union them to fabricate full coverage (HTML 529–558).

Rank by these tiers:

1. Exact ordered assigned blend.
2. Coverage of all distinct selected archetypes.
3. Two-archetype fallback.
4. Explicit one-archetype fallback.

Within a tier, a primary-plus-secondary pair outranks primary-plus-tertiary, which outranks secondary-plus-tertiary. Evaluated role alignment, world fit, confidence, clarity and practical font-role suitability are tie-breaks. The internal `[3,2,1]` ranking weights are **not** instructed brand-expression percentages (HTML 546–571).

Primary shortlist candidates may come from any eligible nonspecial-purpose family. Secondary candidates are initially restricted to `text_sans`, `text_serif` or `monospace`, excluding low-clarity entries and certain handwriting-focused families. Icons, barcode, math, music, symbol, guide and placeholder faces are excluded. These classifications do not establish actual readability, font availability, supported languages, weights or licensing; those need checking when rendering (HTML 533–543, 637, 1006).

Retain confirmed fonts. Otherwise propose one primary face for display/headlines and one normally distinct secondary face for supporting/body copy. Use catalogue letterform descriptions rather than merely repeating archetype labels. Graphology-inspired form associations remain creative direction, not diagnosis (HTML 1003–1006).

## 4. Aesthetic selection and the limits of its evidence

An aesthetic is eligible only when **all its approved worlds are inside the selected world set**. Full-set coverage is an exact match; a two-world or single-world component must name the selected worlds it does not cover. A user-selected compatible direction takes priority (HTML 694–707, 717–749).

Manual approved assignments supersede older predictions. Commentary is accepted only when a `gpt-approved` record's prediction matches its currently approved world assignment. If a manual override has no current approved description, only its classification is usable; the engine suppresses the stale predicted description (HTML 679–691).

The displayed shortlists are representative spreads, not judgments of aesthetic quality. Choose the suitable leading direction using the brand brief, ordered archetypes and customer journey. Apply it concretely to composition, light, textures, rhythm and atmosphere. Keep approved numerical palette and actual artwork intact. Catalogue descriptions and URLs are not inspected image evidence; cultural metadata does not identify the brand's origins or customers (HTML 993–997).

**Subworlds:** there is no separate subworld list. The motion skill should define a script-specific location, system or mechanism *inside* the selected mental world as an authored production choice. It should not invent a source taxonomy and attribute it to this HTML.

## 5. Original image-shot schema and adaptation

The Markdown has the following source sections:

| Section | Lines | Essential fields / use in new system |
|---|---|---|
| Subject | 3–25 | Type, count, identity, attributes, surface/clothing, pose, action, expression, gaze, scale, relationships |
| Setting | 27–53 | Location, interior/exterior, period/time/season/weather, architecture/landscape/props, target-to-material map |
| Composition | 55–101 | Principle, position, hierarchy, negative space, symmetry/balance, leading direction, three depth layers, meanings, cropping |
| Camera | 103–129 | Size, framing, angle/height/distance, viewport/projection, focal length/function, prime/zoom, aperture/DOF/focus |
| Palette | 131–149 | Color name/hex/role/percentage, harmony, saturation/contrast/temperature |
| Lighting | 151–171 | Source/quality/direction/intensity, contrast, color temperature/color, diffusion, practicals, shadows |
| Style | 173–191 | Medium/render method/art movement, visual language/references, realism/detail/line/shape |
| Emotional direction | 193–199 | Subject emotion, viewer mood, intensity |
| Intent | 201–209 | Purpose, core message, target audience, intended use |
| Archetype | 211–217 | Name, weight, appeals to |
| Text | 219–239 | Include boolean; exact text, placement, hierarchy, font, alignment, legibility priority |

For the user's original object-led system, now the default `style_mode: mental_world`, preserve the useful fields while translating human-only ones. Clothing becomes surface/material treatment; pose becomes orientation/stance; expression becomes conveyed state through shape, light and deformation; gaze becomes the object's directional axis and the viewer's eye path. Do not populate literal faces or eyes by habit. An inanimate object or a word remains the foreground subject in this mode.

The later upgrade adds an explicitly selected `style_mode: documentary`; see [style-modes.md](style-modes.md). This production setting additionally permits authentic rights-cleared photographs/cutouts of people as foreground subjects. Preserve each image's original source/context, confirm rights for every person image, never fabricate a photograph or unsupported action of a real person, and visibly label illustrative reconstructions. Describe only source-supported pose, clothing, expression and gaze. This mode is a new directing rule, not a field or classification recovered from the HTML, and it does not alter any source catalogue, brand calculation, approved Spearix identity or existing creative override.

Keep each layer's visible content, placement and symbolism as separate fields, then add the new user's mappings:

- **Background:** collective-unconscious / mental-world / worldbuilding role.
- **Midground:** subconscious / subworld / movement-and-transformation role.
- **Foreground:** conscious / message / object-or-word role in the original/default mode; the authorized documentary subject can perform the same message role without changing the three-layer mapping.

These are the user's artistic model. Phrase them as intended meaning, not a guarantee of subconscious influence. The initial Markdown has no specific named painting-master layouts; selecting a historical composition reference requires a new reasoned choice and, where factual, research.

For motion, append timestamps, audio phrase, beat position, layer entry order, key poses, transition and transition reason, camera motion, music/SFX events, holding time and readable text. For a flyer, select the most meaningful frozen event in the journey, preserve implied movement and hierarchy, and give the viewer a clear read path. Do not force an audio-based shot count or motion transition system into a still-only job.

## 6. Spearix: verified mappings and important exceptions

Spearix itself does not occur in the uploaded HTML. The brand-specific facts in this task come from prior user context supplied to the parent agent; the catalogue can verify their compatibility.

### Ordered archetype preset

`{Magician, Ruler, Outlaw}` is **CSV row 1258**, cluster `Triad-Outlaw__Magician__Ruler`, with exact hues **315°, 285°, 346°**. These are not the 300°, 270°, 0° wheel anchors. The original engine verifies the tuple with no warning.

### Confirmed typefaces

**Metamorphous** is assigned to row 1258 / `{Magician, Ruler, Outlaw}` and therefore is an **exact ordered** match. It is a display serif with theatrical impression, decorative terminals and dramatic capitals, high stroke contrast, moderate ornament, medium clarity, and Fantasy/Horror/Neutral font-world classification. Evaluated roles are Magician primary, Ruler secondary, Outlaw shadow.

**Orbitron** is assigned to row 1255 / `{Outlaw, Magician, Ruler}` and therefore offers **full three-archetype coverage**, not the same ordered match. It is classified as text sans with angular geometric futuristic styling, high clarity, low stroke contrast and Sci-Fi world classification. Evaluated roles are Outlaw primary, Magician secondary, Ruler shadow. Preserve it as the user-confirmed supporting face; test actual small text instead of trusting the catalogue alone.

Both font records reside on HTML line 523 under `font_name`.

### Established palette compatibility

The known five colors are reproduced exactly by hue row 1258, HSB saturation 60%, brightness 49%, black HSL L 3% and white HSL L 97%:

| Role | Color |
|---|---|
| Primary | `#7D326A` |
| Secondary | `#6A327D` |
| Tertiary | `#7D3243` |
| Near-black | `#0B0406` |
| Near-white | `#F9F4FB` |

The settings are compatible with **Sci-Fi + Rites of Passage**, but this is not proof of an actual earlier selection and not a unique reconstruction. For example, X-Punk + Fantasy or Horror + Neutral can give the same brightness and neutral midpoints. Preserve the known palette. If the sample adopts Rites of Passage, label it as the chosen sample narrative arc unless retrieved brand evidence confirms that journey.

### Angura Kei × Divine Machinery conflict

The approved **Angura Kei** record (`id` 8705de80-e510-4c24-a92b-ffbb755bea6f) is **Fantasy + X-Punk + Horror** by manual override. Its older prediction of Fantasy + X-Punk and associated visual description are superseded; the engine intentionally offers no current description.

The approved **Divine Machinery** record (`id` eb1a871e-989b-485e-8f00-db8adc4bc16c) is **Fantasy + Sci-Fi + X-Punk**. Accepted catalogue commentary describes a mixture of religious/supernatural, technology and countercultural cues. This is source commentary, not direct inspection of reference imagery or instruction to copy literal religious motifs into Spearix.

Together they span **four worlds**, exceeding the HTML's maximum of three. Retain the already established aesthetic combination as an **explicit creative override**, preserve the approved palette, and state the distinction inside the working specification. Do not silently drop Horror or Sci-Fi, present a four-world state as engine-valid, or regenerate Spearix colors to solve this mismatch. A coherent production interpretation can use theatrical material tension plus carefully ordered mechanical transformation, but such design language must be identified as current art direction or inherited brand direction rather than as the suppressed Angura reference description.

## 7. Bundled implementation

Use `scripts/brand_engine_cli.cjs` with a local JSON brief for deterministic lookup. See `references/brand-cli-guide.md`. The original source algorithms and every preset/font/aesthetic record are embedded in `scripts/brand_engine.cjs`; the interactive HTML UI is not needed. The original Markdown schema is retained in `references/brand-image-prompt-framework.md`. Source hashes, tables, exact matching policy and Spearix evidence are in `references/brand-source-extraction.json`.

The HTML’s original 18 tagged brand-guideline blocks are an application-specific output template, not a required shape for motion or flyer deliverables. Keep its brand logic and evidence rules while using the production skill’s own output contract.
