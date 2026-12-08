# Final completion regression matrix

Frozen source commit: `6c2555640142c5df46ec0be8c3a8cd26a9cd7d7f`. Overall result: **PASS**.

660 unittest cases and 143 custom checks; 0 skipped, plus 2 metadata validations.

| Group | Result | Actual cases/checks | Skipped | Seconds |
| --- | --- | ---: | ---: | ---: |
| motion-unittest | PASS | 580 | 0 | 469.503 |
| flyer-unittest | PASS | 32 | 0 | 89.913 |
| motion-brand-engine | PASS | 10 | 0 | 0.315 |
| flyer-brand-engine | PASS | 10 | 0 | 0.316 |
| motion-timing | PASS | 68 | 0 | 0.165 |
| motion-choreography | PASS | 55 | 0 | 0.065 |
| repository-unittest | PASS | 44 | 0 | 107.720 |
| offline-harness | PASS | 4 | 0 | 0.567 |
| motion-metadata | PASS | metadata | 0 | 0.064 |
| flyer-metadata | PASS | metadata | 0 | 0.065 |

The initial process was interrupted after nine groups completed. Their original successful logs and result records were retained and independently rehashed/recounted. The incomplete motion group was rerun in full; its interrupted logs are preserved outside the repository with exact hashes in resume-record.json. No result or count was invented from partial output.

Before/resume/after inventories verify the same 167 tracked Python/Node/schema files. Changed sources: 0. HEAD unchanged: True. Tracked worktree changed: False. At most two test suites ran concurrently; the resumed motion suite ran alone.

Raw stdout/stderr and result JSON are retained. Counts come from actual process summaries. Metadata validations are separate from the test/check total. Runtime implementation checks do not establish visual, listening or overall Documentary Grade acceptance.
