# Completion regression matrix

Frozen source commit: `ef835317a3e65ee88c55944c544ddb236df2d65c`. Overall result: **FAIL**.

684 unittest cases and 143 custom checks reported; 0 skipped, plus 2 metadata validations.

| Group | Result | Reported cases/checks | Skipped | Seconds |
| --- | --- | ---: | ---: | ---: |
| motion-unittest | FAIL | 604 | 0 | 1423.130 |
| flyer-unittest | PASS | 32 | 0 | 105.160 |
| motion-brand-engine | PASS | 10 | 0 | 0.419 |
| flyer-brand-engine | PASS | 10 | 0 | 0.466 |
| motion-timing | PASS | 68 | 0 | 0.267 |
| motion-choreography | PASS | 55 | 0 | 0.116 |
| repository-unittest | PASS | 44 | 0 | 165.565 |
| offline-harness | PASS | 4 | 0 | 0.978 |
| motion-metadata | PASS | metadata | 0 | 0.118 |
| flyer-metadata | PASS | metadata | 0 | 0.066 |

The before/after SHA256 inventories cover 171 tracked source files. All git-tracked Python/Node files, plus files with schema in the filename or in a schemas directory; no generated file exclusion. Changed sources: 0. HEAD unchanged: True. Tracked worktree changed: False.

Raw stdout/stderr and per-group result JSON are retained. Counts come from actual process output; test-case counts and custom assertion groups are labeled separately. Two processes at most ran concurrently. Metadata checks are not included in the test/check total. This matrix verifies implementation behavior; it does not substitute for final film, listening, or design review.
