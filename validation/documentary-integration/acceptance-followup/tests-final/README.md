# Completion regression matrix

Frozen source commit: `4cc25f7403ac6aecc3c409d32125167e3f87f1e7`. Overall result: **PASS**.

684 unittest cases and 143 custom checks reported; 0 skipped, plus 2 metadata validations.

| Group | Result | Reported cases/checks | Skipped | Seconds |
| --- | --- | ---: | ---: | ---: |
| motion-unittest | PASS | 604 | 0 | 1502.552 |
| flyer-unittest | PASS | 32 | 0 | 113.011 |
| motion-brand-engine | PASS | 10 | 0 | 0.541 |
| flyer-brand-engine | PASS | 10 | 0 | 0.369 |
| motion-timing | PASS | 68 | 0 | 0.316 |
| motion-choreography | PASS | 55 | 0 | 0.066 |
| repository-unittest | PASS | 44 | 0 | 167.244 |
| offline-harness | PASS | 4 | 0 | 1.026 |
| motion-metadata | PASS | metadata | 0 | 0.066 |
| flyer-metadata | PASS | metadata | 0 | 0.066 |

The before/after SHA256 inventories cover 171 tracked source files. All git-tracked Python/Node files, plus files with schema in the filename or in a schemas directory; no generated file exclusion. Changed sources: 0. HEAD unchanged: True. Tracked worktree changed: False.

Raw stdout/stderr and per-group result JSON are retained. Counts come from actual process output; test-case counts and custom assertion groups are labeled separately. Two processes at most ran concurrently. Metadata checks are not included in the test/check total. This matrix verifies implementation behavior; it does not substitute for final film, listening, or design review.
