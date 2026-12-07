# Completion regression matrix

Frozen source commit: `9c0e68c7f057f0d09a3dc8f5ffc8583a45002afc`. Overall result: **PASS**.

654 unittest cases and 143 custom checks reported; 0 skipped, plus 2 metadata validations.

| Group | Result | Reported cases/checks | Skipped | Seconds |
| --- | --- | ---: | ---: | ---: |
| motion-unittest | PASS | 574 | 0 | 554.253 |
| flyer-unittest | PASS | 32 | 0 | 93.261 |
| motion-brand-engine | PASS | 10 | 0 | 0.521 |
| flyer-brand-engine | PASS | 10 | 0 | 0.269 |
| motion-timing | PASS | 68 | 0 | 0.215 |
| motion-choreography | PASS | 55 | 0 | 0.064 |
| repository-unittest | PASS | 44 | 0 | 139.505 |
| offline-harness | PASS | 4 | 0 | 0.527 |
| motion-metadata | PASS | metadata | 0 | 0.065 |
| flyer-metadata | PASS | metadata | 0 | 0.065 |

The before/after SHA256 inventories cover 167 tracked source files. All git-tracked Python/Node files, plus files with schema in the filename or in a schemas directory; no generated file exclusion. Changed sources: 0. HEAD unchanged: True. Tracked worktree changed: False.

Raw stdout/stderr and per-group result JSON are retained. Counts come from actual process output; test-case counts and custom assertion groups are labeled separately. Two processes at most ran concurrently. Metadata checks are not included in the test/check total. This matrix verifies implementation behavior; it does not substitute for final film, listening, or design review.
