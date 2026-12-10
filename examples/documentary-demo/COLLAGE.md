# Aster Relay • 30 fps collage edition

Use this edition for the same fictional story with two different image
workflows. The original 24 fps project and its earlier acceptance history
stay available through [the original runner](README.md). Each edition
uses the measured, bundled 60.13-second, 171-word synthetic narration.
Its timings are synthetic. Script truth and spoken performance still
require separate review.

| Creator | Profile treatment | Approved tempo | Motion sampling |
| --- | --- | --- | --- |
| Northvale | Parchment scrapbook | 100 BPM | 12 fps plus cut and event anchors |
| Voltcrate | War room telemetry | 140 BPM | 10 fps plus cut and event anchors |

The profile generator reads the actual creator kits. The project clock is
30 fps for 1,804 frames, 1920 × 1080. Both formula results are 50 shots.
The animation uses eight linked speed seams, the tear after shot 25, a
38-degree rotating sweep after shot 40 and text behind selected subjects.
The edit keeps the original foreground message and support planes. An
illustrated person provides context while the foreground title carries
the idea. The camera never changes the duration of the spoken track.

## Current image plan

Both brands use **101 individual image records**. With mixed inputs, the host
receives the texture and 99 fictional props. Shot 44 uses a separately
cleared photograph. The optional sheet layout groups the props in eleven
sets of nine. Each cutout keeps its own request, crop, derived file,
provenance and review status. A batch is a way to make nine different
objects at once. It never reduces the 50-shot edit.

With no inputs the same 101 identities use their registered local recipes.
Shot 8 separates three bicycles and a reconstructed market background
from a common miniature with the local `split25d` process. Its foreground
and background move independently. Check wheel openings, exposed fill,
edges and the measured ride against the shot 8 timing before approval.

See the [revision and verification record](../../validation/documentary-collage/closeout/README.md)
for the actual coverage and outstanding checks on these changes.

## Earlier four-film run

This is the historical production record from before generation was
enabled for all fictional plates. Its hashes and scores apply only to
those earlier masters.

The [four-film results](collage-results.json) identify the masters, image
plans, credits and native frame inventories by SHA-256. The reviewer opened
all 23 reduced sheets per master. All four screenings passed within that
scope. There were five minor findings across the four edits, including
the stamp contrast, small procedural figures and a partly transparent strap.
The independent checker found no dead shot or off-grid material change.
Lossy reconstruction makes exact posterized holds inconclusive.

| Master | Image plan | Loudness | True peak | Native frames extracted |
| --- | --- | --- | --- | --- |
| Northvale mixed | 4 generated, 1 licensed, 96 procedural | −14.00 LUFS | −2.72 dBTP | 593 |
| Northvale procedural | 101 procedural | −14.00 LUFS | −2.72 dBTP | 593 |
| Voltcrate mixed | 4 generated, 1 licensed, 96 procedural | −14.01 LUFS | −2.78 dBTP | 592 |
| Voltcrate procedural | 101 procedural | −14.01 LUFS | −2.78 dBTP | 592 |

These measurements do not certify final craft acceptance. Individual
inspection of every native still, continuous playback and listening remain
open. The provisional rubric retains scores below four and unverified
sound and voice ratings. The MP4s, image plans, credits, checkerboards
and review sheets accompany the delivery outside the source tree.

## Run the local version

Start at repository root with Python, Pillow, NumPy and FFmpeg, including
the H.264 encoder and loudness filter. Use a fresh destination. Keep the
same directory for all stages of one build. The commands below use
Northvale. Run them again with `voltcrate` as the brand for the second film.

```bash
python examples/documentary-demo/run_collage.py plan outputs/collage northvale
python examples/documentary-demo/run_collage.py images outputs/collage northvale
python examples/documentary-demo/run_collage.py gate1 outputs/collage northvale
```

The first command prints the complete list before acquiring anything.
There is a backdrop and two registered graphic planes for every shot.
Their number follows the actual ledger. Each local drawing is produced
from a checked recipe with an independent identity and declared source
files. The disabled run uses no image handoff or web source. Its complete
plan, originals, derived PNGs, credits and provenance live under
`outputs/collage/northvale/procedural`. Check every light and dark matte,
including fine strokes and transparent areas. Correct rejected art in a
new build and retain the previous notes. Then run the following stage.

```bash
python examples/documentary-demo/run_collage.py gate2 outputs/collage northvale
```

Inspect 24 preflight frames, including legibility and the two main seam
windows. Only after checking that evidence should the master be encoded.

```bash
python examples/documentary-demo/run_collage.py film outputs/collage northvale
python examples/documentary-demo/run_collage.py gate3 outputs/collage northvale
```

The renderer keeps native picture dimensions. For these demo profiles it
caches a trilinearly sampled 33³ grade, uses quarter-resolution optical
diffusion and prints to 8-bit RGB. It can differ from the reference
floating-point finishing path. The exact held RGB bytes are reused on
the master clock before encoding. Small H.264 reconstruction differences
may prevent bitwise verification of holds in the delivered film.
`export.json` is tied to the final movie. The meter checks decoded timestamps,
channel count, sample rate, loudness and true peak. It cannot judge a voice.

## Run with artwork and a cleared photograph

Add `--inputs inputs` to every command, including the plan step. This writes
a separate `mixed` project. Prepare a local `inputs` directory containing
the following materials.

- `capabilities.json` records only tools observed in the current session,
  following the [adapter contract](../../skills/direct-mental-world-motion/references/image-sourcing-adapters.md).
  A declared handoff requires the actual host to produce the still.
  Python never buys or requests an image from a remote endpoint.
- `source.json` describes the shot 44 photo. Use the example below only
  after actually checking the page. Set the date to your own retrieval
  date. Save the licence page as `coins.html` and its original image as
  `coins.jpg` before running the images stage. Keep the proof page before
  planning so that the contract can bind its hash. Equivalent independent
  sources need their own query, author, source and verified rights.

```json
{
  "path": "coins.jpg",
  "metadata": {
    "author": "Роман Рябенко",
    "source_page_url": "https://commons.wikimedia.org/wiki/File:A_pile_of_Ukrainian_currency_coins.jpg",
    "direct_file_url": "https://upload.wikimedia.org/wikipedia/commons/a/ac/A_pile_of_Ukrainian_currency_coins.jpg",
    "license_name": "CC0 1.0",
    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    "retrieved_at": "2026-12-10",
    "evidence_file": "coins.html"
  }
}
```

The photo illustrates a refund. It establishes no fact about the fictional
company or its location. Its rights and edits are registered per build.
The host may produce each fictional image separately or supply nine
distinct cutouts on one square neutral-grey sheet. Neither method uses
a generated substitute for a real photograph.

### Individual handoffs

Run `plan` then `images` with the mixed inputs. Read every pending
`handoffs/*.request.json`. Use the **exact** recorded prompt in the host,
preserving the brand hints and neutral background. Save each new source
and accept it before moving on. For example, after producing the first
Northvale illustration with its request prompt, run the following.

```bash
python examples/documentary-demo/run_collage.py accept outputs/collage northvale --inputs inputs --id s01-hero --image inputs/northvale-s01-hero.png
```

Accept each remaining request using its actual ID and local file. If the
host refuses, use `--refusal` with the exact observed reason in place of
`--image`. The same row can then complete through its local recipe. Keep
the substitution log. Never classify old drawings as freshly generated.
Run `images` to verify completion. Continue through the same three gates
with the mixed inputs. The demo does not contact a paid service.

### Batch handoffs

Use a separate directory when switching to batch mode. A saved plan
binds the per-cell recipes, source code and profile.

```bash
python examples/documentary-demo/run_collage.py plan outputs/sheets northvale --inputs inputs --sheets
python examples/documentary-demo/run_collage.py images outputs/sheets northvale --inputs inputs
python examples/documentary-demo/run_collage.py accept outputs/sheets northvale --inputs inputs --id s00-backdrop --image inputs/backdrop.png
python examples/documentary-demo/run_collage.py accept outputs/sheets northvale --inputs inputs --sheet 1 --image inputs/sheet01.png
```

Generate each source with the matching handoff prompt before running
its accept command. For each of sheets 1–11, the nine records share a
prompt. Read the cells from left to right, then top to bottom. Avoid
dividers and visible lettering. Leave clean grey space around each
object. Save each original immediately. A retry skips completed cells
and requires the same original. Inspect each derived edge against both
light and dark at Gate 1. If a generation is refused, record the actual
reason using `--id` and `--refusal` for each affected pending cell.
Run `images` again to review substitutions before animating.

The keyer protects colour detail that has the same brightness as grey.
For neutral metal and paper that still need repair, identify the original
by SHA-256 and the crop by its zero-based cell index. Mark only the
opaque interior of the subject in normalized crop coordinates. Retain
the polygons in the provenance and inspect the resulting alpha. Store
additional masks in `inputs/opacity-masks.json` using the same SHA-256,
cell and polygon structure as [the registered masks](voltcrate-masks.json).
Each polygon consists of at least three pairs of coordinates in the range
zero to one, measured from the top left of the extracted cell. A new
source requires a new review. Never apply the old shapes by shot number.

## Evidence and review

Open every file listed by `screening.json` before entering a judgment.
This compact inventory includes all paired checkerboard sheets, the
24-frame preflight, 24 decoded overview samples, a start/middle/end
sequence for every shot, and four frames for every showpiece. The
motion report measures the entire movie. Record the reviewer, real
opening times, observations and image hashes in `screening-notes.json`.
Use the [review instructions](../../skills/direct-mental-world-motion/agents/collage-qa-reviewer.md)
and run `report` with the same arguments to validate the review.
The report represents the reduced sheets only.

For the separate native review, retain the unmodified Gate 1 and Gate 2
inventories. Produce the complete encoded boundary inventory as follows.

```bash
python examples/documentary-demo/collage_proof.py native outputs/collage/northvale/procedural
```

Use the sibling brand and mode directories for the other three runs.
Open every native image in each inventory and record observations before
claiming full native approval. Assess continuous playback and listening
independently. Apply the [nine-category rubric](../../skills/direct-mental-world-motion/references/documentary-grade.md#9-evidence-backed-scoring-rubric)
to the exact delivered bytes. Mark unavailable assessments unverified.
A successful encode, a meter reading or a reduced screening cannot grant
production acceptance.
