# Aster Relay and Interval Radio · 11 December 2026

The [measurement record](review.json) identifies four review copies by SHA-256. The media and full-resolution review packs are delivered separately. Rebuild with the [documentary and portrait instructions](../../examples/documentary-demo/CRAFT_FILM.md) and [synthetic presenter instructions](../../examples/presenter-demo/README.md). A different encoder or timing source can change the bytes. Review a new version on its own evidence.

| Film | Geometry | Frames at 30 fps | Shots | Transcript coverage | Longest hold | LUFS | True peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Northvale | 1920 × 1080 | 1,804 | 50 | 99.79% | 333 ms | −14.02 | −3.44 dBTP |
| Voltcrate | 1920 × 1080 | 1,804 | 50 | 99.79% | 167 ms | −14.02 | −3.45 dBTP |
| Voltcrate short | 1080 × 1920 | 500 | 13 | 99.78% | 100 ms | −13.99 | −3.00 dBTP |
| Interval Radio | 1280 × 720 | 241 | 6 | Test tones | Cut verification | −14.00 | −6.16 dBTP |

The last row describes the cut master. The radio is an illustrated rig. All six cut checks and the five-idea overlay lint passed. The untouched part of the decoded overlay measured 53.629 dB luma PSNR. Repeating the presenter build without ffprobe yielded the same movie digest.

## What was checked

Both wide cuts use the existing fictional Aster Relay story, 101 procedural image rows per brand and local synthetic narration. Each wide film retains its original brand tempo, 100 BPM for Northvale and 140 for Voltcrate. The short reuses actual Voltcrate props. Its 57 words come from one local take with a single tempo change. Each film has separate dry and designed copies. No new effects have been added to anyone's approved palette.

Each picture-only variant has a unique opening packet sequence followed by the same packets and timestamps from frame 126 in landscape or 89 in portrait. Follow the parcel won both landscape comparisons. In portrait, stamping the late parcel on the word “success” makes the misleading count visible. The delivery check produced a versioned technical review of the short. The release path remains locked.

All three movie hashes match the reports computed from their encoded frames. The original plan and choreography validators passed for both documentaries. An independent image review inspected 24 native preflight images and an overview for each wide cut. Both passed. A separate review of 23 reduced sheets per film also passed. No critical issues were found. The dial can read as a watch. The logo briefly loses contrast over the barrier and Voltcrate’s small marks can disappear against light paper.

## Scope and limits

The first work-in-progress renders ran while the editorial tools were being assembled. The final ledger, dated independent critic records and richer-pass notes were reconciled to those exact shots and alignments. Fresh builds now require that ledger before rendering. The first cut uses a copy-budget sidecar to preserve existing image evidence. The new build binds those settings directly into the look profile.

Native Gate 1 and Gate 3 review, uninterrupted real-time viewing and listening, voice-performance judgments and owner approvals remain open. Codec differences left exact cadence holds inconclusive on 1,039 and 1,144 frames respectively. Neither the automated motion pass nor a reduced screening awards a Documentary Grade score. No finished release marker was issued.

## Validation scope

The 88 pre-existing Python test groups were run in separate interpreters during integration. Their 1,259 tests passed across runs, including fresh isolated reruns of two source-binding tests that detected the renderer changing during the first run. Additional checks cover narration, evidence, alignment, motion, caption sizing, edits, cut verification, sound, locks, publication refusal and provenance. Run each test file in a separate interpreter to avoid collisions between the skills’ similarly named modules.
