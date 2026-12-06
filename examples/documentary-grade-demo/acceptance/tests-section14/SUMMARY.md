# Section 14 validation

All 519 tests/checks passed; zero skipped, zero failed. The original suite result in `results.json` records 515; `extra-validation.json` records the four additional acceptance-harness tests and the combined total.

| Suite | Passed | Execution |
|---|---:|---|
| Motion unittest discovery excluding test_demo_pipeline | 333 | Current run, motion-unittest.log |
| Motion test_demo_pipeline | 18 | Earlier full run in this task, 112.045 seconds; unchanged sources |
| Flyer unittest discovery | 21 | Current run, flyer-unittest.log |
| Motion brand engine | 10 | Current run, motion-brand-engine.log |
| Flyer brand engine | 10 | Current run, flyer-brand-engine.log |
| Timing helper | 68 | Current run, timing.log |
| Choreography helper | 55 | Current run, choreography.log |
| Offline acceptance harness | 4 | Current run, offline-harness.log |

Motion discovery found 351 test cases. It excluded exactly the 18 cases in test_demo_pipeline because that complete suite had already passed against the same frozen production sources. Exact current selected/excluded IDs are in motion-unittest-selection.json. The earlier demo-pipeline completion is recorded in the task tool output; no duplicate local log is represented as a new execution.

source-snapshot.json records 127 source/reference files and aggregate SHA-256 14a3d69ac5a3c23798ef39c85210ae218c8fdb2589d6799884eda344ee79be5d. source-verification.json confirms those bytes remained unchanged during these tests.

These are code/data validation results. Final native film, transition, visual and audio acceptance are separate records.

Both repository skill entry points also passed the skill-creator metadata validator. These two metadata checks are additional to the 519 test/check total.
