# Mental World Directors

Two complementary agent skills for directing brand motion films and designing static flyers through archetypes, mental worlds, customer journeys and meaningful visual layers.

| Skill | Purpose | Entry point |
|---|---|---|
| Mental World Motion Director | Complete motion-graphics films with distinct shots, authored transitions, narration, music, sound design and editable sources | [direct-mental-world-motion](skills/direct-mental-world-motion/SKILL.md) |
| Mental World Flyer Director | Static flyers, posters and campaign artwork with exact typography and a complete visual thought | [design-mental-world-flyers](skills/design-mental-world-flyers/SKILL.md) |

## Use the skills

Each directory under `skills/` is a self-contained skill package. Keep its `SKILL.md`, `references/`, `scripts/`, `assets/` and any `agents/` or `tests/` directories together when loading it into a compatible skills-enabled assistant. Follow that host's skill installation or import procedure.

### Motion film

> Use $direct-mental-world-motion for Spearix. Follow the approved Theatre of Value quality standard, generate new elements, give every counted shot a distinct composition and meaningful action, and deliver the complete film, editable source and narration/music/SFX stems. Here is my script: …

Provide the script, brand assets, audience and delivery format. The workflow generates or accepts actual narration, measures it, applies the approved duration-and-BPM rule, plans the shots and transitions, constructs independent visual layers, and reviews the actual exported movie.

### Static flyer

> Use $design-mental-world-flyers for Spearix. Create a square flyer using fresh artwork and this exact headline: Make room for the next idea. Deliver the finished image and editable source.

Provide exact copy and any event, offer, contact or layout requirements. The flyer workflow composes one meaningful moment and checks the saved artwork at full and intended viewing sizes. Static-only work has no narration, BPM, shot-count or transition requirement.

## Directing principles

- **Background:** the mental world establishes the environment, governing conditions, material and light.
- **Midground:** a meaningful mechanism or relationship explains how the message happens.
- **Foreground:** in default `mental_world` mode, an inanimate object, word, number or symbol carries the explicit message. Explicit `documentary` mode also permits authentic, rights-cleared people photographs/cutouts, with truthful context and clear labels for illustrative reconstructions. The three-layer method remains unchanged.
- **Distinct shots:** a new camera angle, crop, number or caption alone does not create another counted shot.
- **Causal movement:** approach, visible contact, consequence and settlement must agree with the rendered geometry.
- **Authored handoffs:** each adjacent pair has a specific transition, continuity anchor and reading interval.
- **Fresh elements:** an explicit fresh-art brief excludes earlier generated artwork and generated-image inputs while retaining original supplied identity assets.
- **Evidence:** style frames, representative motion, every counted shot and every transition require actual inspection. Schema checks and frame extraction do not make aesthetic pass decisions.

The consciousness-layer mapping is an artistic directing model, not a claim of scientifically established subconscious influence.

## Approved motion timing rule

Let `T` be the measured narration-master duration in seconds and `B` the positive project tempo in BPM. The default tempo is **140 BPM**.

```text
a = 4.38497557809117
k = 0.0010261209765289
c = 0.000567125093082194
U = min(T, 1 / k)
target_average_seconds = max(1.2, U / exp(a + k * U + c * B))
N_raw = T / target_average_seconds
N_shots = max(1, floor(N_raw))    # when T > 0
N_shots = 0                     # when T = 0
```

Use the [timing helper and its guide](skills/direct-mental-world-motion/references/timing-cli.md) for production calculations, rounding and frame allocation. This is a creative production rule. It governs the total and average, while script meaning determines individual shot durations.

## Tools and dependencies

The repository includes brand lookup, timing, choreography, shot-design, flyer-layout and review-evidence tools, plus a local Tier B compositor, asset preparation, alignment and audio utilities. Use the available local production tier with supplied/licensed assets; an existing host-native image capability is optional. Narration follows the user-recording and local-voice routes, and rendering, inspection and any remaining capability limits are verified in the actual environment.

- **Node.js:** bundled brand-engine commands and tests.
- **Python 3:** timing, layout, choreography and shot-design checks.
- **FFmpeg and Pillow:** video inspection and the portable review-evidence extractor. **FFprobe is optional**: PCM WAV narration has an exact Python sample-count fallback, and other media can use labeled FFmpeg metadata plus decoded-frame checks where required. Explicit executable paths are supported; see [production tiers](skills/direct-mental-world-motion/references/production-tiers.md). Install Pillow with `python3 -m pip install Pillow` when it is not already available.
- **Production renderer:** choose Remotion or another appropriate available tool using the [routing guide](skills/direct-mental-world-motion/references/tool-routing.md). External tools and paid services are not bundled or automatically provisioned.

The previous public-export verification used Python 3.12, Node.js 24, FFmpeg 7.1 and Pillow 13. Use each command's `--help` and reference document for its inputs.

## Run the checks

From the repository root:

```bash
node skills/direct-mental-world-motion/scripts/brand_engine_test.cjs
node skills/design-mental-world-flyers/scripts/brand_engine_test.cjs
python3 -B skills/direct-mental-world-motion/scripts/timing_test.py
python3 -B skills/direct-mental-world-motion/scripts/choreography_test.py
python3 -B -m unittest discover -s skills/direct-mental-world-motion/tests -p 'test_*.py' -v
python3 skills/design-mental-world-flyers/scripts/check_flyer.py --help
```

The optional original-HTML and sample-audio parity inputs described by certain tests are not required for the normal commands above.

To extract review evidence from a real film and its matching shot-design manifest:

```bash
python3 skills/direct-mental-world-motion/scripts/extract_review_evidence.py \
  film.mp4 direction/Shot_Design.json \
  --out verification/new-review --max-edge 960
```

The extractor records exact decoded-frame mappings, image hashes, shot samples and every boundary window. Its output status is `extracted_only`; visual findings still need to be recorded by a reviewer. See [final-export evidence](skills/direct-mental-world-motion/references/final-export-evidence.md).

## Spearix reference and sources

The [Spearix reference](skills/direct-mental-world-motion/references/spearix-example.md) records the confirmed identity and the approved **The Theatre of Value** production standard. New scripts receive their own assets and compositions. The finished reference film, private editable production project and audio stems are not included in this repository.

See [SOURCE_NOTES.md](SOURCE_NOTES.md) for source provenance and the scope of this public export. No repository-wide license has been selected.
