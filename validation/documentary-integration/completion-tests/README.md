# Completion regression matrix

Frozen source commit: `c74bd7a9f095410130f7be59627d7d61912bc29f`. Overall result: **PASS**.

641 unittest cases and 143 custom checks reported; 0 skipped, plus 2 metadata validations.

| Group | Result | Reported cases/checks | Skipped | Seconds |
| --- | --- | ---: | ---: | ---: |
| motion-unittest | PASS | 561 | 0 | 376.315 |
| flyer-unittest | PASS | 32 | 0 | 88.052 |
| motion-brand-engine | PASS | 10 | 0 | 0.318 |
| flyer-brand-engine | PASS | 10 | 0 | 0.265 |
| motion-timing | PASS | 68 | 0 | 0.165 |
| motion-choreography | PASS | 55 | 0 | 0.065 |
| repository-unittest | PASS | 44 | 0 | 102.574 |
| offline-harness | PASS | 4 | 0 | 0.516 |
| motion-metadata | PASS | metadata | 0 | 0.065 |
| flyer-metadata | PASS | metadata | 0 | 0.065 |

The before/after SHA256 inventories cover 166 tracked source files. All git-tracked Python/Node files, plus files with schema in the filename or in a schemas directory; no generated file exclusion. Changed sources: 0. HEAD unchanged: True. Tracked worktree changed: False.

Raw stdout/stderr and per-group result JSON are retained. Counts come from actual process output; test-case counts and custom assertion groups are labeled separately. Two processes at most ran concurrently. Metadata checks are not included in the test/check total. This matrix verifies implementation behavior; it does not substitute for final film, listening, or design review.
