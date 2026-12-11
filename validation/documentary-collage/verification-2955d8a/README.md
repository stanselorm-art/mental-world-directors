# Aster Relay four-film verification

**11 December 2026.** The four 30 fps exports are complete. Each native preflight and compact screening passed. Creative acceptance is open. The 24 fps Grade revision has a separate sample review below.

The films use production code from [2955d8a](https://github.com/stanselorm-art/mental-world-directors/commit/2955d8a753f8b293b85eabd34723375f0a31d1ca). The first follow-up corrected test isolation. The journal recovery change came after image planning and does not change the drawing or rendering code. No verdict or movie identity from the [interrupted transfer](../closeout/README.md) was reused.

## What was delivered

All four H.264 MP4s have 50 shots, 49 joins and 1,804 decoded frames at 1920 × 1080 with stereo AAC at 48 kHz. Each film runs for 60.13 seconds. [Film records](films.json) retain individual hashes, source counts, showpiece frames, measurements, findings and suggested corrections. [SHA256SUMS](SHA256SUMS) identifies the separately delivered files. Verify a local copy by its exact filename and digest.

| Edition | Images | Native selection | Integrated LUFS | True peak dBTP | Reduced review |
| --- | ---: | ---: | ---: | ---: | --- |
| Northvale mixed | 101/101 | 593 | -14.00 | -2.72 | PASS |
| Northvale procedural | 101/101 | 593 | -14.00 | -2.72 | PASS |
| Voltcrate mixed | 101/101 | 592 | -14.01 | -2.78 | PASS |
| Voltcrate procedural | 101/101 | 592 | -14.01 | -2.78 | PASS |

Each mixed edition uses one generated paper surface, 99 cutouts from eleven generated sheets and one licensed web image. The two sets of twelve originals were recovered from the saved production artwork. S44 uses the [coin photograph by Роман Рябенко](https://commons.wikimedia.org/wiki/File:A_pile_of_Ukrainian_currency_coins.jpg) under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The fictional story uses that photograph to illustrate a refund. The two procedural versions each used 101 local images with generation and web sourcing disabled. No production row changed source in these four runs.

Open the standalone comparison HTML to inspect the same story across both brands and sources. Each review ZIP includes its own offline page, completed image plan and credits, checkerboard sheets, preflight, motion measurements, original scorecard, nine native stills, two four-frame strips and a player for the matching MP4. The separate artwork package contains the original sources, rights evidence and masks. The [build guide](../../../examples/documentary-demo/COLLAGE.md) describes how to reproduce the films.

## Scope of the verdicts

For each edition the reviewer inspected all six paired checkerboard sheets, the preflight overview, 24 native preflight images, the 24-sample encoded overview, five shot progression sheets and ten transition strips. The 23-sheet screening and the 25-image native preflight are separately validated. Native spot checks covered four checkerboard images and nine movie stills per edition. The 92 reduced sheets have nine minor findings, seven polish findings and no critical findings. They leave full native Gates 1 and 3 open.

No dead shot or cadence phase violation was detected across 7,216 decoded frames. Compression left small differences on 1,059 possible hold frames per Northvale edition and 1,163 per Voltcrate edition. Exact holds remain inconclusive. Automated testing of the offline file picker covered valid and incorrect movie bytes. The local browser executable was unavailable for an end-to-end page test.

[Technical playback](playback.json) records FFplay with dummy audio and video devices. The first attempt fell behind under concurrent work and stopped on the third film. The four-thread repeat reached the end of all four with 58, 9, 13 and 11 reported frame drops in table order. Those are environment-specific observations. A third pass with dropping disabled reached the final clock position for every movie, with wall times of 60.88, 60.29, 60.69, 60.4 seconds in table order. No one certified continuous viewing, voice performance or listening quality.

## Provisional scores

Each category requires its own 4/5 or better. Open cells require listening. The scorecards in the review ZIPs include the evidence and corrective action for each category.

| Category | Northvale mixed | Northvale procedural | Voltcrate mixed | Voltcrate procedural |
| --- | ---: | ---: | ---: | ---: |
| Layering/depth | 3 | 3 | 4 | 3 |
| Camera | 3 | 3 | 3 | 3 |
| Finishing | 3 | 4 | 3 | 4 |
| Typography/information design | 3 | 3 | 3 | 3 |
| Editing rhythm | 3 | 3 | 3 | 3 |
| Sound design | Open | Open | Open | Open |
| Voice | Open | Open | Open | Open |
| Writing | 4 | 4 | 4 | 4 |
| Brand fit | 4 | 4 | 4 | 4 |

The mixed bridge images suggest a rider can still cross after closure. The red gauge conflicts with the reassuring status. The procedural editions use similar figures for customers and dispatcher. Voltcrate procedural also has a partial overlap between the stamp and the headline. Check those moments and every recorded finding in the next revision. Keep any changed masters, frame indexes and decisions under new hashes.

## Restore the native selections

Both native evidence ZIPs include all 404 native checkerboards for that brand, the reduced navigation sheets and the original frame indexes. Each full set of decoded PNGs takes about 1 to 1.6 GB per edition. To avoid duplicating the movie data in transit, the included utility recreates those PNGs from the matching MP4. It checks the movie and index against [the four recorded identities](identities.json), validates every decoded timestamp and checks the size and digest of each restored PNG. Use a new output folder. Different FFmpeg builds can encode PNG bytes differently. The original version was 7.1.6-0+deb13u1.

From the extracted evidence folder, with the matching MP4 beside the utility, run the command below. For other editions use the corresponding movie name and mode folder. The index page provides each exact command.

```sh
python restore_native.py Northvale-Mixed-2955d8a.mp4 mixed/gate3-native/native/index.json mixed/recovered
```

The initial extractions wrote and verified 2,370 PNGs including every transition window. Every image matched the [RGB pixel digest](pixels.json) recorded for that frame by a separate sequential motion audit. A separate portable rerun from the two archives recovered frames 0, 925, 930, 934, 940, 1415, 1419, 1427, 1431 and 1803 from each film. All 40 matched exactly. To repeat a subset, append `--frames 0 1803` and choose another output location. A complete second reconstruction of all 2,370 frames was not performed.

## Regression checks

All 1,259 tests in 88 tracked Python test files passed in isolated processes on `f30d89467ce3fc3b2e8ece9624f7be4279dc1a36`, with zero skips. [Per-file results](tests.json) include the commands and the deliberate refusal simulation. The original sheet test could reload NumPy and Pillow after restoring the module registry. The corrected test isolates the three colliding demo imports and restores the original search path. Image recovery now reconstructs previous credits from the recorded asset IDs. The publication guard continues to enforce the complete image list.

The 320 × 180 refusal preview retained all 50 shots and 1,804 frames. It simulated a refusal after 50 local drawings, then recorded 51 procedural substitutions. Its movie and credits matched before and after the journal change. This was a local simulation. It did not contact a paid service. Both brand engine suites passed ten checks each. The separate timing, choreography and earlier media restoration programs passed 68, 55 and 11 checks respectively. The new recovery suite added eight passing checks covering identity, range, coverage, overwrite prevention, error reporting and cleanup.

```sh
python -B validation/documentary-collage/verification-2955d8a/check_recovery.py -v
```

## Separate 24 fps proof

The [Grade review](../../documentary-integration/grade-closeout/README.md) remains tied to the earlier C2 movies. For the revised Tier A proof, all 36 reference samples matched their expected RGB hashes. Ten additional native pictures show the crossing, dispatcher wipe and depot spacing. Both portable scenes reproduced their test frames. The six editable Blender models and both complete soundtracks are in the Tier A archive. Each brand measured −14.0 LUFS and −2.7 dBTP in PCM and AAC.

At frame 965 the Northvale dispatcher title briefly obscures the figures. A handlebar meets the depot edge at frame 1309 on both brands. The updated 24 fps films were not rendered in full, tested on an independent workstation or approved. The earlier C2 writing score is 4/5. Eight other C2 categories remain unverified.
