# Voltcrate: native held-copy defects

The early native review fails output craft acceptance at two declared reading holds. These are observations from the final encoded movie, not inferred from renderer configuration. The full assigned early review covers 194 native frames, 25 shots and 24 complete boundary windows. Continuous playback and listening remain unverified.

Movie SHA-256: `394f0bb1768dba80a644bb4401a7a61466e8d36476c8b7fb3f8b36c25c80454a`.

## S04: highlight contrast at the first held frame

Frame 103 is inside the declared `S04:information` hold `[103,124)`. Both THE and PROMISE are present, but their gray glyphs blend into the simultaneously averaged olive/acid highlight blocks. Two manually selected 5×5 native-pixel median measurements give H-to-block **2.8224:1** and P-to-block **2.6592:1**. These spot samples corroborate the visible weakness; they do not claim exhaustive text recognition or full-glyph measurement. Frame 105 is a clean settled comparison.

![Actual frame103 headline pixels](native-crop-000103.png)

![Actual settled105 comparison pixels](native-crop-000105.png)

Corrective action: preserve glyph contrast during the highlight handoff, including the shutter samples that form the first held frame. Complete the transition before the read hold or use a transition whose actual composited text maintains contrast. Test finished held-copy pixels and inspect adjacent native frames before accepting a rerender.

## S22: moving value label inside the chart hold

The protected `coverage-chart` hold is `[630,687)`. At frame 630 the value 12 appears in three distinguishable vertical positions above the growing 2021 bar. Frame 631 still contains overlapping positions. Frame 633 is clean. Frame 632 was not assigned or inspected here; its state is not inferred. B21 fails because its last inspected frame630 is already inside this hold.

![Actual frame630 chart pixels](native-crop-000630.png)

![Actual frame631 chart pixels](native-crop-000631.png)

![Actual settled633 comparison pixels](native-crop-000633.png)

Corrective action: finish the bar and value-label motion before the read hold, including shutter sampling, or keep the value label fixed while the bar grows. Verify the actual first-held frame and its neighbors, and rerender/review the affected sequence before claiming acceptance.

## Protected carry that passed

Every B22 native frame from 656 through 663 was actually inspected. The settled chart's labels 1, 2018, 12 and 2021 remain singular and readable while the art at right changes. The fictional-story disclosure remains readable throughout the assigned early windows. These passing observations do not erase the earlier hold-start failures.

## Integrity and scope

`evidence.json` records source PNG SHA-256 values, unchanged copies of all five native frames, exact crop coordinates, crop-file hashes and raw RGB pixel hashes. Every crop is an unscaled, unenhanced rectangle of the native decoded RGB image. Original source files and the checkpointed project were not changed. The proposed fixes are recommendations only; no rerender was performed during this review. S04/S22 and their B03/B21 windows remain explicitly failed in the early notes.
