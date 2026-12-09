# Brand look system: one craft standard, a different identity for each brand

A Documentary Grade film has two layers. **The craft contract is fixed. The brand look is project data.** `direction/look_profile.json` is the shared identity input for the compositor, optional local plates, sound design, thumbnail and flyer. Changing its brand changes the colour, typography, material response, motion and sound without changing the truth of a chart, the approved script, the shot-count formula or the meaning of a transition.

Read [documentary-grade.md](documentary-grade.md) for the production standard. A valid profile establishes a usable, licensed look; it does not certify that a film has enough depth, that a speaker is intelligible or that a boundary is well directed. Those findings need evidence from the delivered film.

## 1. The fixed craft contract

The profile embeds a literal `craft` object. Its JSON Schema uses a complete constant, and the loader rejects a changed or incomplete object. The brand cannot disable these requirements.

| Craft requirement | Fixed contract and evidence |
|---|---|
| Depth | At least three independently controlled depth groups, plus atmosphere. Inspect differential motion; names on flattened layers are insufficient. |
| Parallax | Background 0.3–0.6, midground 1.0, foreground 1.6–2.5 for camera-induced translational displacement. Record any separate object-motion explanation. |
| Camera and blur | Eased camera movement. Tier B uses 3–5 temporal subframes and a 0.5-frame shutter. Cues remain on the master timeline. |
| Rhythm | Meaningful visual-state changes every 2–4 seconds, with documented dramatic holds. Cuts follow stressed words; a timed highlight is within ±2 frames of its aligned cue. Cosmetic grain changes do not count. |
| Reading time | A settled, continuously readable interval of at least 0.25 seconds + 0.3 seconds per word. Longer project minima remain authoritative. |
| Initial safe guides | Left/top/right/bottom: landscape 5/5/5/5%; portrait 7.5/12/7.5/18%; 4:5 flyer 6/8/6/8%. Check actual platform overlays and motion extremes. These guides do not claim universal platform compatibility. |
| Contrast | At least 4.5:1 for the profile's text/background pairs, including the generated grade. Larger type may exceed this; the profile never lowers its common minimum. |
| Identity under grade | Every original approved brand colour and every resolved palette role stays within CIELAB D65 ΔE76 ≤6. Measure the real numeric and LUT routes. |
| Finish order | Motion blur → grade → bloom/halation → vignette → animated grain → optional world effects → delivery sharpening/denoise. |
| Sound coverage | A motivated event for each declared camera move, transition, type pop and graphic action; genuinely shared actions may share a documented event. The sound is hierarchical, not continuously loud. |
| Delivery sound | −14 LUFS integrated, ±1 LU acceptance tolerance, true peak ≤−1 dBTP. Check the PCM mix and encoded delivery separately. |
| Reviews | Brand board, script, style frames, representative sequence, all shots and boundaries, then picture/sound/delivery review. Every rubric category needs 4/5 or an explicit unresolved limitation; unavailable inspection is unverified. |
| Existing system | Preserve approved shot-count arithmetic, project BPM, six transition meanings, uniqueness, continuity, provenance and honesty gates. `mental_world` remains the default mode. |

A profile cannot prove these temporal and perceptual requirements by declaring them. The scene, cue map, final-file measurements and review record provide the remaining evidence. “Valid look profile” and “Documentary Grade accepted” are separate decisions.

## 2. Resolve the source before choosing a look

The builder uses this order:

1. **Supplied brand kit.** Its palette, fonts, original vector logo and explicitly supplied style settings win. Missing values receive a recorded engine-derived choice or neutral default. A second descriptor never silently overrides a supplied kit. Keep the original source snapshot and every original hex even when a readable text-role tint is needed.
2. **Confirmed description.** Agree on the few decisions that materially change the look: normally ordered archetypes, world and journey. Set `confirmed: true` only after that confirmation. The builder runs `scripts/brand_engine.py`, a Python standard-library evaluator of the unchanged `brand_engine_cli.cjs` JSON contract. It reads the original embedded JSON tables from `brand_engine.cjs` and preserves its ordered preset semantics, hue/world/journey arithmetic, font classifications, ranking and aesthetic evidence. An unavailable exact preset stops the build; it does not manufacture a nearby hue.
3. **Real company without supplied brand files.** A name is not a kit. Obtain public-facing facts from the user or confirm them, and request official marks with rights. The builder refuses an unconfirmed descriptor. It does not recreate a real logo, choose a remembered font or present guessed brand values as official.
4. **No brand requested.** Build the explicitly labelled **Documentary Grade default**. Its neutral palette and locally licensed OFL fonts are defaults, not facts about a company.

A documentary *about* a company normally carries the **creator or channel's** identity. A subject's official mark is a rights-cleared source asset, not automatic permission to take over the film's look. A kit may record `brand_role: "creator"` and a separate `subject` description. Use `brand_role: "subject_explicitly_selected"` only when the user actually chose that relationship. A descriptor with `subject_company` must provide a confirmed `creator_brand` object unless `subject_controls_look: true` is explicit.

The two included fictional demonstration kits identify Northvale and Voltcrate as creators of the same fictional subject story. Their original procedural marks are exact supplied vectors. They do not stand in for any real company's trademark.

## 3. Inputs and commands

Run from the repository root. Profile/grade/board production needs the existing Python, Pillow and NumPy environment. Brand calculation itself uses only the Python standard library; confirmed descriptors and a supplied kit's missing palette/font roles work without Node. The original JavaScript CLI remains available for reference and parity checks when Node is already installed. No step installs software or fetches fonts or assets.

The Python evaluator verifies SHA-256 hashes of the original JavaScript engine and CLI, creative lenses, aesthetic index and `brand_engine_collation.json` before calculation. The latter records the fixed catalogue's actual English locale sort orders from the reference Node engine; Python does not approximate ICU ordering. A changed or missing source stops evaluation until the port, ordering record and parity tests are deliberately updated. Integer RGB/HEX values and all selected records/orders are compared exactly; binary64 colour metadata is compared at an absolute tolerance of `1e-10`, not as serialized floating-point bytes.

Every engine-dependent profile retains the reference `engine_sha256` and `engine_core_sha256`, adds `engine_implementation` with the actual Python implementation/source hashes, and bundles the same record in a hashed `brand-engine-runtime` snapshot. This distinguishes the runtime used from the unchanged source reference. A complete supplied palette and complete supplied fonts still need no engine query; the neutral route remains explicitly labelled.

For a standalone JSON query without Node:

```bash
python skills/direct-mental-world-motion/scripts/brand_engine.py --input confirmed-brand.json
```

`tests/test_brand_engine_python.py` checks the real installed Node engine across all 1,728 ordered selections (1,464 exact presets and 264 unavailable orders), 360 custom hue rotations, all 1,951 font confirmations, all 25 supported world subsets and 300 aesthetic focus records, plus complete CLI descriptors and invalid inputs. Its independent Node-free tests remove Node from `PATH`, build real profiles/grade/assets, render a brand board, and preserve the unavailable-preset failure. The Python API covers the JSON CLI contract; browser-only Pantone, nearest-colour and compact-prompt helpers remain in JavaScript.

```bash
python skills/direct-mental-world-motion/scripts/build_look_profile.py \
  --kit examples/documentary-demo/brands/northvale/brand_kit.json \
  --bpm 100 \
  --output work/northvale/direction/look_profile.json

python skills/direct-mental-world-motion/scripts/validate_look_profile.py \
  work/northvale/direction/look_profile.json \
  --report work/northvale/direction/look_validation.json

python skills/direct-mental-world-motion/scripts/render_brand_board.py \
  work/northvale/direction/look_profile.json \
  --out work/northvale/direction/brand_board.png
```

Pass the **approved project BPM**. If a kit specifies BPM and it disagrees with `--bpm`, the builder stops. A styling change cannot silently alter the timing formula. The demonstration kits deliberately state their own approved 100 and 140 BPM values; each run must use its matching project value and timing record.

A minimal explicit kit can use the bundled neutral OFL fonts while supplying approved colours:

```json
{
  "schema": "documentary-brand-kit/1",
  "name": "Example creator",
  "fictional": true,
  "brand_role": "creator",
  "subject": "An original fictional demonstration",
  "palette": {
    "base": "#171A1D",
    "ink": "#F3F4F2",
    "primary_accent": "#B7C9C8",
    "secondary_accent": "#8B999E",
    "warning": "#C59E97",
    "paper": "#EEEDE8",
    "paper_ink": "#24282A",
    "accent_ink": "#171A1D"
  },
  "fonts": {
    "display": "lato-bold",
    "text": "lato-regular",
    "numerals": "lato-bold"
  }
}
```

This example is deliberately the disclosed neutral look. Replace values only with supplied or confirmed brand decisions. A kit may also provide `archetypes`, `worlds`, `journey`, `textures`, partial `finishing`, `motion`, `transition_preferences`, `component_skin`, `sound`, `thumbnail`, `grade_options` and `logo`. Unknown top-level or styling keys fail instead of being silently ignored. Omitted archetypes/worlds/journey stay `[]`, `[]`, `null`; explicit styling does not depend on invented classifications.

A descriptor input is distinct from a kit:

```json
{
  "name": "Confirmed fictional creator",
  "fictional": true,
  "confirmed": true,
  "archetypes": ["Magician", "Ruler", "Outlaw"],
  "worlds": ["Sci-Fi"],
  "journey": "Rites of Passage"
}
```

Use `--descriptor local-description.json`. The confirmation flag records an actual decision; do not set it merely to make a command pass. A kit with a partial palette may use its supplied canonical ordered descriptor to fill missing roles. A complete palette stays supplied kit data. If any font role is omitted or null and the kit supplies three ordered archetypes, a world and a journey, the builder uses that descriptor for font matching independently of palette generation. A complete palette with all font roles supplied needs no engine call. Without enough descriptor information, missing fonts retain the disclosed neutral OFL defaults; a separate descriptor never fills gaps in a winning kit.

Without either source, the builder emits the explicit default:

```bash
python skills/direct-mental-world-motion/scripts/build_look_profile.py \
  --output work/neutral/direction/look_profile.json
```

## 4. Profile fields and consumers

The schema identifier is `documentary-look-profile/1`. The full machine contract is [documentary-look-profile.schema.json](../schemas/documentary-look-profile.schema.json).

| Profile field | Meaning and binding |
|---|---|
| `brand` | Name, fictional status, supplied archetypes/worlds/journey, identity source and optional exact logo record. |
| `palette` | Eight required roles: `base`, `ink`, `primary_accent`, `secondary_accent`, `warning`, `paper`, `paper_ink`, `accent_ink`. All are opaque six-digit sRGB hexes. |
| `brand_colors` | Exact original approved colours, including case as supplied, plus explicitly requested override colours. Contrast repair never deletes them. |
| `fonts` | `display`, `text`, `numerals`, each with a local path, file hash, family, licence, licence path/hash and source. |
| `textures` | `paper_kind`, `surface`, `edge`, `grain_character`, normalized `strength`. |
| `grade` | Generated numeric parameters, actual `.cube`, before/after chart, report, hashes, requested/applied strength, adaptation history and measured colour drift. |
| `finishing` | Complete explicit stack amounts. `finishing.grade` must exactly equal `grade.parameters`; this is one grade with two representations. |
| `motion` | Easing, overshoot, speed, highlight style and transition duration preference. Timing gates remain fixed. |
| `transition_preferences` | A unique ordered subset of `fade`, `dissolve`, `foreground_match_cut`, `wipe`, `iris`, `passing`. Preferences do not change their ownership or continuity meanings. |
| `component_skin` | Corner radius, line width, padding, tracking, line spacing, icon style and shadow opacity. |
| `sound` | Genre, instruments, timbre, space, approved BPM, four stem gains and explicit synthesis parameters. Descriptive identity and numerical controls are both retained. |
| `thumbnail` | Palette-role selectors, hero treatment, maximum 2–4 words and heavy display treatment. The matching flyer uses the same palette, font, material and finishing data. |
| `craft` | Literal fixed production contract. |
| `provenance` | A record for every leaf in every semantic field, using absolute JSON pointers. Each record has `kind`, `reference`, `reason`. |
| `overrides` / `adjustments` | User intent before/after, reason, actual constrained result, contrast tints and grade/range adaptations. |
| `source_resolution` | Resolution order, exact original palette, creator/subject relationship, hashed input snapshots, engine evidence and font-substitution evidence. |

Provenance kinds are `kit`, `brand_engine`, `user_answer`, `default`, `substitution`, `derived`, and `craft`. Empty containers and null values count as leaves. Provenance describes the semantic fields; it does not recursively require provenance for its own explanatory strings. Input snapshots and the source-resolution history are separately hashed evidence.

### Palette and contrast

The three primary reading pairs are `ink/base`, `paper_ink/paper` and `accent_ink/primary_accent`. Thumbnail-selected text and background roles must also pass. Components use readable ink for small labels when a decorative accent would be too weak on paper.

Repair changes **HSL lightness only**, preserving float hue and saturation before quantization. It searches the full lightness interval and selects the nearest passing tint. The adjustment records original and derived hex, background, contrast before/after, hue, saturation, lightness delta and the actual hue error introduced by 8-bit rounding. A saturated approved swatch is not relabelled as the repaired tint: the original remains in `brand_colors` and the original-kit snapshot.

The builder aims at 4.7:1 before grading, then verifies 4.5:1 after the numeric and actual LUT routes. A mid-luminance background can make 4.7:1 physically unattainable even with black or white ink; that case uses the actual 4.5:1 craft minimum and records the limited headroom. It reduces grade strength if necessary. This protects flat role pairs; final spatial effects, images, local lighting and text at motion extremes still require real-frame inspection.

### Typography and rights

Catalog IDs resolve through `assets/fonts/catalog.json`, or a caller can pass a local `--font-catalog`. Its font records contain exact original bytes, SHA-256, licence, unchanged local notice and source. A kit may instead provide a role object with `path`, `family`, `license`, `license_path` and `source`; optional hashes are checked when supplied. Relative kit resources resolve against that kit's directory. In-memory Python kits resolve against the current working directory.

Explicit licensed brand fonts win, including a supplied Apache-2.0 font. **Automatic substitutions use OFL-1.1 only.** For confirmed descriptors and sufficiently described supplied kits, the builder queries the unchanged engine's catalogue evidence for available families, respects its shortlist, coverage tiers and ordered-archetype priorities, and uses local role/default preferences only as tie-breaks. Only missing font roles are substituted. The record names the selection method and the engine evidence. It never pretends that restricting a catalogue to locally available fonts reproduces a global font search. If no local family covers any selected archetype, the fallback is explicitly labelled unclassified and needs brand-board review.

A font-only engine query is retained as a hashed `brand-engine-font-result` snapshot with its input and engine source hashes. Its calculated colours are unused: they never enter the supplied palette or the grade's protected `brand_colors`. Palette-derived queries retain the existing `brand-engine-result` snapshot and colour-protection checks. A required engine query that fails stops the build; it does not silently publish neutral fonts instead.

Fonts, notices and logo bytes are copied unchanged into the profile's owned asset directory and hashed again. No system-font substitution or remote font lookup occurs at render time. Licence records do not replace checking the actual grant and the user's right to use the supplied asset. Preserve any reserved names and original copyright notices. Font support for the final script and languages still needs specimen inspection.

### Logo and title identity

A logo is optional. Supply an exact standalone SVG with a local rights notice. For an original fictional mark, a descriptive `LicenseRef-Original-Project` record with its actual ownership notice is appropriate; do not invent a third-party licence or grant broader rights by changing the label.

The safe local vector route accepts original vector geometry and internal references. It rejects executable SVG content, remote references, raster images, live font-dependent text and document entities. Ask for a supplied outlined vector when an official logo depends on missing text fonts. The renderer can reference an image layer with `asset_role: "brand_logo"`; the profile resolves the exact supplied vector, which is rasterized locally. The profile does not authorize redrawing, retyping or inventing a mark.

## 5. World and personality mapping

This table is an **art-direction interpretation**, not a change to the existing colour or font engine and not a scientific personality claim. A supplied kit or approved override wins. Where several worlds are selected, the first non-Neutral world sets the initial material interpretation; the full ordered source remains recorded. It does not add an unselected world.

| World | Paper / surface / edge | Initial grain/material character |
|---|---|---|
| Neutral | Parchment / paper / clean | Fine grain, restrained tactile strength 0.025. |
| Fantasy | Parchment / velvet / die-cut | Fine, softer material relief, strength 0.04. |
| Sci-Fi | Glossy / glass / clean | Fine and crisp, strength 0.018. |
| X-Punk | Newsprint / metal / torn | Coarse industrial texture, strength 0.065. |
| Horror | Kraft / concrete / torn | Coarse worn surface, strength 0.06. |

The initial material does not prescribe a hue. Base, ink, paper and highlights still come from the resolved palette. Paper families change fibre/print structure; surface families change the procedural response; edges change the card mask. These are generated materials, not downloaded textures.

| Primary archetype | Motion and highlight | Finish and sound starting interpretation |
|---|---|---|
| Ruler, Sage, Lover | Quintic ease, speed 0.75, no overshoot, swipe highlight; 0.8 s transition preference. | Fine grain 0.006, soft halation 0.025, vignette 0.14; chamber instrumentation, organic effects and a longer room tail. |
| Outlaw, Hero | Ease-out cubic, speed 1.4, spatial overshoot 0.08, box highlight; 0.3 s transition preference. | Grain 0.018, stronger vignette, restrained edge aberration; percussive electronic score, metallic/digital effects and a tight room. |
| Jester | Ease-out cubic, speed 1.3, spatial overshoot 0.12, scale-pop highlight; 0.35 s preference. | Bright wooden/mallet character and a more active score, with readable settlement still required. |
| Magician | Quintic ease, speed 0.9, overshoot 0.02, glow highlight; 0.7 s preference, iris/passing/dissolve choices. | Resonant glass/piano textures, longer chamber space and sparse anticipation. |
| Other or absent | Cubic ease, speed 1, no overshoot, swipe; neutral transition preferences. | Explicit default material/sound amounts until the user supplies a more specific direction. |

These choices only initialize missing brand-layer values. Numeric counters, chart values, route completion and opacity are bounded and do not inherit spatial overshoot. The camera and graphic movement vary within existing cue intervals; a brand's speed value cannot shorten the required reading hold or move the approved cut.

### Collage entrance preferences

The physical-motion resolver reads the **primary archetype from this profile**
and starts all seven entrance weights at 1. The following entries replace those
initial weights. They are selection preferences, not brand percentages or
additional facts supplied by the original colour engine.

| Primary archetype | Preferred physical entrances and weights |
| --- | --- |
| Ruler, Hero | `heavy_drop: 5`, `mask_reveal: 4`, `stamp_pop: 0.5`, `perspective_toss: 0.5`. |
| Jester, Outlaw | `stamp_pop: 5`, `perspective_toss: 4`, `heavy_drop: 2`. |
| Sage, Caregiver | `hand_follow_path: 6`, `mask_reveal: 3`, `rise_snap: 2`. |
| Magician, Creator | `perspective_toss: 4`, `hand_follow_path: 3`, `mask_reveal: 3`. |
| Explorer, Everyman, Lover, Innocent | `rise_snap: 4`, `mask_reveal: 3`, `stopmotion_bg_swap: 2`. |
| No primary archetype | The disclosed equal initial weights remain. |

Selection uses the recorded seed and layer identity, so it cannot change with
render order. A handwriting path or four-sheet swap requires its actual source
assets and explicit authoring; automatic selection does not invent them.
`motion.overshoot: 0` removes spatial rebound, including the drop rebound and
stamp pop's extra spring. Speed, residual amount and sound treatment remain
profile-derived while authored word, contact, settlement and cut frames stay
fixed. A Ruler profile therefore keeps a weighty precise landing; a Jester
profile can retain its permitted spring without shortening the reading budget.

See [physical-motion-library.md](physical-motion-library.md) for the seven
mechanisms, named curves, parallax conflict resolution, joint pivots and actual
frame checks. Legacy scenes without physical-motion records retain their
existing behaviour. A new motion preset does not create a new counted shot or a
seventh transition meaning.

### Amount ranges

Required effects remain present. Optional world effects remain explicit `null` when unused.

| Setting | Allowed profile range |
|---|---|
| Bloom threshold | 0.8–0.9 normalized luminance. |
| Bloom / halation radius | 3–12 pixels at the 1080-pixel short-edge design reference. |
| Bloom / halation contribution | 0.02–0.10. |
| Vignette strength | 0.10–0.25. |
| Grain amplitude | 0.005–0.02. |
| Grain scale | 0.5–2.5 profile units; luminance weighting 0–1. |
| Chromatic aberration | 0–1.5 delivery pixels at frame edges. |
| Delivery scale in the saved profile | 1; the renderer derives preview scaling without rewriting the identity. |
| Motion speed / spatial overshoot | 0.5–2 / 0–0.25. The more specific camera-move limits and settlement rules still apply. |
| Material strength | 0–0.15; required animated finishing grain is independent and cannot be disabled here. |
| Component skin | Radius 0–64 px; line width 1–12 px; padding 12–64 px; tracking −2–8 px; line spacing 1–1.5; shadow opacity 0.08–0.5. |

Dust, scratches and leaks resolve explicit colour and parameters before publication. Their colours follow the current ink or accent role instead of falling through to a renderer's generic material defaults. Optional effects cannot conceal critical copy or excuse an absent atmosphere layer.

## 6. Sound identity and approved tempo

The profile carries genre, instrument names, timbre and reverb space for planning and review. Working parameters make the offline route respond measurably: `voice_gain_db`, `music_gain_db`, `sfx_gain_db`, `ambience_gain_db`, `sfx_brightness`, `sfx_pitch`, `reverb_delay_ms`, `reverb_decay`, `score_density`, `sting_notes`, `rhythm_division`, plus a per-family `sfx_parameters` object. The sound consumers read these values from the same validated profile.

Do not claim a procedural tone is an authentic acoustic performance simply because an instrument name is listed. Describe what the synthesis actually implements and listen before scoring the result. The brand may choose an organic or digital character, orchestral or electronic planning direction, room size and density; it cannot remove narration intelligibility, the four stems, required event coverage, approved BPM or delivery loudness measurements.

## 7. Overrides and complete repairs

Use local JSON Pointer records for prompt-requested style changes:

```json
[
  {
    "pointer": "/finishing/grain/strength",
    "value": 0,
    "reason": "User asked for a cleaner image with no visible grain"
  },
  {
    "pointer": "/motion/speed",
    "value": 0.8,
    "reason": "User requested a calmer pace within the approved cue intervals"
  }
]
```

Pass this list with `--overrides overrides.json`. Each result records the exact request, previous value, actual result and reason. The first request resolves to minimum grain 0.005; it never disables the craft requirement. A colour override is added to protected brand colours while the original kit colour remains retained. Grade intent uses `/grade_options/...`; direct changes to `/finishing/grade/...` are rejected because the generator owns the single grade definition.

Supply different licensed fonts or a logo through the kit so paths, grants and exact bytes are validated and bundled. Change the approved project BPM through the project plan and the builder's `--bpm`, not through a style-only override. Unknown pointers, missing reasons, fixed-craft changes, unsafe paths and non-finite numbers are errors.

The validator normally reads only. To repair an existing profile's low-contrast role tints or out-of-range finishing amounts, write a complete new candidate:

```bash
python skills/direct-mental-world-motion/scripts/validate_look_profile.py \
  work/old/direction/look_profile.json \
  --repair --output work/repaired/direction/look_profile.json
```

This preserves the input, bundles verified original local resources, records the previous profile hash, regenerates the LUT/chart/report, and validates the new candidate. It does not repair altered source files, missing rights, unsupported values or changed craft. Review the new board after a repair. A pure Python `validate_profile(..., repair=True)` returns a proposed repaired object with `rebuild_required: true`; it never mislabels stale grade/chart artifacts as a valid published result.

Default writes are exclusive. Explicit `--overwrite` replaces only an intact prior profile and its exact recorded asset directory. Edited, missing or unrecorded user files block replacement. Use a new output path to preserve an invalid or partially edited candidate.

## 8. Runtime integration and approval gate

Python consumers use:

```python
from look_profile import load_profile

profile = load_profile("direction/look_profile.json")
ink = profile["palette"]["ink"]
display_font = profile["_runtime"]["fonts"]["display"]
finishing = profile["finishing"]
sound = profile["sound"]
```

`load_profile()` checks the schema, fixed craft, provenance coverage, asset confinement, actual fonts/notices, source hashes, numeric/LUT agreement, colour drift and text contrast. It adds `_runtime` with absolute `profile_path`, `root`, the profile file `sha256`, resolved `fonts`, `lut_path`, optional `logo_path`, an `assets` list and actual validation measurements. Never save `_runtime` into the JSON. It is execution context, not portable brand data.

`build_profile(kit=None, descriptor=None, *, output, font_catalog=None, overrides=None, project_bpm=140, overwrite=False)` returns the written serializable profile. `validate_profile(profile, root, repair=False, check_files=True)` returns `passed`, `errors`, `warnings`, `measurements`, a candidate `profile`, `assets` and `rebuild_required`. Turning off file checks is a shape-only diagnostic, not a production validation.

A compositor scene sets `"look_profile": "direction/look_profile.json"`, relative to its scene root. In profile mode, brand roles replace inline style settings; authored content, data, scale, narrative claims and cue times remain their own source inputs. Native text and component drawing also accept a validated profile or local profile path. Existing scenes without a profile retain their legacy behaviour.

Optional local HTML or 3D plate authors must import these same resolved roles and exact font files, and bind the profile and source hashes in their plate manifest. A profile does not make a different renderer's defaults equivalent: compare actual plate samples against the native component board. The Python compositor remains the complete fallback when those optional local tools are absent.

Render `brand_board.png` **before style frames**. It includes original/resolved palette swatches before and after grade, display/text/numeral specimens, each graphic component, a texture strip and thumbnail mock. Inspect font legibility, material meaning, accent contrast, logo accuracy, motion/sound notes and the declared creator/subject relationship. Obtain the user's approval or record their changes before full production. Existing explicit approval of a complete demonstration brief can authorize its fictional demo board; do not treat a generated board as automatically approved for unrelated real-client work.

The board is a still-image identity review. Motion, actual narration, designed sound, chapter pacing, all-boundary continuity and delivery quality still need the representative sequence and final-file review. A passed schema, valid LUT or successful render cannot supply those judgments by itself.
