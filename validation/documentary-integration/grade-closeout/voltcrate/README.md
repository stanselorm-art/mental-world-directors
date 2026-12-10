# Voltcrate C2 supplemental review

**10 December 2026 · Writing 4/5 · Whole-film acceptance open**

I read the delivered script, research ledger and the complete [merged native findings](../../acceptance-followup/c2-recovery-2026-12-09/voltcrate/native-review.new.json). The report covers S01–S50 and B01–B49. The union of its cited frames matches the 444 entries in the packet’s native index. Its shot comparisons address adjacent and named earlier layouts. The ledger’s 1,225 pair declarations exceed the visual comparisons actually reported.

The [fresh decisions](review-decisions.json) acknowledge those findings for this reviewer. The previous reviewer’s declarations remain unchanged. The next whole-film reviewer must consider the findings personally.

## What I saw

I decoded 93 stills from the delivered 1,444-frame, 24 fps movie. I inspected a reduced view of one keyframe per shot and 43 additional frames, then checked 16 text crops at native pixel scale. All 92 stills in the historic selection matched their reference PNG hashes. The additional closing frame 1443 lies outside that selection. [Frame checks](frame-checks.json) records the exact selection, crop rectangles and extraction command.

| Region | Observation on the delivered film |
| --- | --- |
| Opening through the daily inventory | The depot, clock, handoff and shelf make the promise and nightly check concrete. The complete words SPEED, SHARED ROUTE, KNOWN CUSTOMERS, EVENING, BOOK and DAILY CHECK survived the suspect transitions in the native crops at 346, 388, 390, 392, 455–456, 476–477, 500 and 517. |
| Growth and the accounts | Frames 605–607 count from 0 through 11 to 12. At 689, both year labels and both district values are intact. The counter goes from 0 through 93 to 100 at 690–692 and again at 929–931. The source ledger calls 100 an illustrative index. The on-screen label COMPLETED alone could suggest an order count. Consider adding INDEX at the next revision. |
| Closure and discovery | BRIDGE CLOSED at 867, LATE at 927 and COMPLETED at 962 retain all letters. The black stamp handle reads more clearly on the light sheet at 727 than against the dark field at 933. At 967 the central dispatcher holds a paper against the ledger. The next comparison sets twelve districts beside one crossing. |
| Repair and closing promise | The chapter changes to SECOND ROUTE at 1193. The zero is closed at 1272 and the first E in EARLY is intact at 1388. At 1404–1405 the growing paper leaves the outgoing word visible. The final lightning emblem, parcel and complete MAKE PROBLEMS VISIBLE line pair remain visible at 1443. |

The fictional promise sets up a clear question about the business surviving its own success. Comparing a shelf with a book early on prepares the viewer to understand the later discrepancy between deliveries and refunds. The second route and published delays answer that question. A single parcel tracked across both records would make the customer’s cost more concrete. The research ledger discloses the fictional assumptions.

## Validation

The [unchanged validator](../../../../examples/documentary-demo/review_acceptance.py) returned **exit 1** and [`not_accepted`](acceptance.partial.json). It accepted the native and audio evidence bindings and the script and findings declarations. I did not select the movie in the playback page, observe its browser duration, watch the complete film at normal speed or listen to it. Both recorded playback ranges remain empty. Eight categories remain unscored. A file hash and selected images cannot establish performance, rhythm or listening quality.

To repeat this partial check, set `PACKET` to the extracted `voltcrate-review-packet` directory and run from the repository root. Use a fresh output file. The absolute paths in the recorded result identify this run.

```bash
python examples/documentary-demo/review_acceptance.py validate \
  --packet "$PACKET" \
  --decisions validation/documentary-integration/grade-closeout/voltcrate/review-decisions.json \
  --design-gate "$PACKET/evidence/new-native/final-design-validation.json" \
  --audio-review "$PACKET/evidence/audio-review.json" \
  --out voltcrate-acceptance-recheck.json
```
