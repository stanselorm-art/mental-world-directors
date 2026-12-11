# Aster Relay collage revision review

See the [later four-film verification](../verification-2955d8a/README.md)
for a fresh encode of each edition, including the revised Voltcrate mixed film.
The historical observations below describe the earlier working copies.

**10 December 2026 · Technical observations from the working builds · Creative review open**

The [original four masters](../../../examples/documentary-demo/collage-results.json)
have their own media hashes. The numbers here describe later working builds.
The revised movie and evidence transfer was interrupted. No links or checksums
from an older master have been reassigned to the revision.

## Image coverage

Each of the four runs completed its 101-item plan. That is one continuous
paper surface, a subject for each of 50 shots and 50 supporting planes.
The two mixed builds used 24 new generated originals in total. Each brand
used its own texture and eleven 3 × 3 cutout sheets. Each sheet yielded nine
distinct images, with a separate plan row and derived file for each cell.
The 100 generated records per brand therefore came from 12 original files.
The remaining record, S44 hero, used the
[coin photograph by Роман Рябенко](https://commons.wikimedia.org/wiki/File:A_pile_of_Ukrainian_currency_coins.jpg)
under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
It illustrates a refund in a fictional story. Each procedural run used
101 local image records with no external image provider.

The renderers keep the shot formula, design checks and six transition
meanings. Changes in this pass include an independently moving split
market in S08, bounds for the clock and dispatcher, a paper keyline on
the two stamp appearances, and visibility restricted to each headline's
declared reading window. A sheet crop uses the nearby neutral gap to
separate adjacent objects. The gutter correction kept all 198 real crop
boxes unchanged and also resolved the off-centre synthetic test.
The [Voltcrate corrections](../../../examples/documentary-demo/voltcrate-masks.json)
describe 21 polygons across eleven cells in seven originals. No polygon
is selected without its original SHA-256 and cell number.

## Render coverage before the interruption

| Brand and sources | Completed images | Last confirmed picture check | Integrated loudness | True peak |
| --- | ---: | --- | ---: | ---: |
| Northvale mixed | 101 | 1,804 frames, 23 reduced review sheets passed | −14.00 LUFS | −2.72 dBTP |
| Northvale procedural | 101 | 1,804 frames, 23 reduced review sheets passed | −14.00 LUFS | −2.72 dBTP |
| Voltcrate procedural | 101 | 1,804 frames, 23 reduced review sheets passed | −14.01 LUFS | −2.78 dBTP |
| Voltcrate mixed with revised masks and stamp | 101 | Six checkerboard sheets and the preflight passed. Encode observed through frame 1,000 | Unverified | Unverified |

The first three builds reached 1920 × 1080 at 30 fps. Their motion checks
found zero dead shots and zero phase violations. Exact held frames remained
inconclusive after lossy compression. The last row cannot inherit the
verdict, loudness or motion report of an earlier export. No revised run
has a verified continuous viewing and listening decision or a complete
native inspection. The nine-category rubric remains open.

## Refusal through export

A local test callback returned drawings for the first 50 rows and declined
the remaining 51, starting at S25 context. All remaining IDs, through S50
context, completed with recorded procedural substitutions. This was a
deliberate offline simulation. The native exercise produced 95,545,406
bytes, 50 shots and 1,804 decoded frames, with an integrated measurement
of −14.00 LUFS and a true peak of −2.72 dBTP. It found no dead shot or
phase violation. It did not enter a viewing decision. This native exercise
preceded the S03 and S25 framing refinements. The following identifiers
come from the retained test output. They apply only to that exercise.

| Evidence | Recorded value |
| --- | --- |
| MP4 SHA-256 | `5c7c55d2c4220aa21579d040e5d3e5130dde142e49910c26277571bc6a50099f` |
| Motion JSON SHA-256 | `a5445f04d6c9b37838cced669e3df56e73d9142c769145fc667bfad76aee18bf` |
| Decoded streams | H.264 1920 × 1080 at 30 fps, AAC stereo 48 kHz |
| Review material | 101 assets, 24 preflight frames, 50 shot groups, 10 transition selections |
| Timeline, shot design and choreography | Valid |
| Measured loudness range | 1.3 LU |
| Posterized holds | Inconclusive due to small decoded changes |
| Native refusal test | 1 passed in 699.799 seconds |

The normal regression renders the entire edit at 320 × 180. For a fresh
native run, use an empty destination and the second command below. The
native run writes the plan, original images, credits, export, movie,
three sets of review material and `refusal-export.json` beneath
`northvale/simulated-refusal`. Its substitutions include the affected
asset IDs and actual test reasons.

```sh
python -B skills/direct-mental-world-motion/tests/test_collage_refusal_export.py
python -B skills/direct-mental-world-motion/tests/test_collage_refusal_export.py --native-output outputs/refusal
```

## Verification limits

The working copies passed the refusal preview, sheet, depth and provider
checks. The readability group passed all ten tests on an isolated rerun
after its earlier process was interrupted. The development environment
went offline during transfer. Source recovery used saved edits and GitHub
content. The readings above are historical observations, not test results
for the recovered commit. Recovery of partially saved handoffs and the
cross-source rejection checks need execution against the committed tree.
No final review bundle was verified after transfer.

Use the [build guide](../../../examples/documentary-demo/COLLAGE.md)
for clean four-way renders, individual checks and the review protocol.
Before approval, verify the exact final tree in a fresh Python environment,
retain all four full evidence sets, complete every native review and
record a normal-speed viewing and listening assessment for each master.

```sh
python -B -m unittest discover -s tests -p 'test_collage_integration.py'
python -B -m unittest discover -s skills/direct-mental-world-motion/tests -p 'test_image_provider.py'
python -B -m unittest discover -s skills/direct-mental-world-motion/tests -p 'test_sheet_handoff.py'
python -B -m unittest discover -s skills/direct-mental-world-motion/tests -p 'test_collage_depth.py'
```
