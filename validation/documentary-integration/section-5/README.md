# Section 5 — complete regression matrix

Executed on 2026-12-07 against local commit `dfe07ffca8db5b6626751f00eae64bcdb89ea4c3`. Its exact tree is published as `7acb10b3aca911a5450c97e1d873daaa187a6312`; the metadata-only commit mapping is recorded in `publication.json`.

## Result

**761 tests/checks passed, plus two skill metadata validations. No tests were skipped.** The tracked Python, Node and schema source hashes did not change during the run.

| Group | Count | Result |
| --- | ---: | --- |
| Motion Python unit/integration tests | 538 | Pass |
| Flyer Python unit/integration tests | 32 | Pass |
| Repository guards and native-review binding | 44 | Pass |
| Offline harness tests | 4 | Pass |
| Two brand-engine suites | 20 | Pass |
| Timing checks | 68 | Pass |
| Choreography checks | 55 | Pass |
| Skill metadata validations | 2 | Pass, reported separately |

The 618 Python tests include real media decoding, profile-driven components, checkpoint/resume and approval bindings, actual single-accent propagation through twelve components and all packaging, source/notice inventories, the complete publication-policy scan, final-movie frame extraction, bounded ZIP readback, native observation binding, actual four-stem reconstruction and the earlier demo compatibility regression. The remaining 143 checks exercise the unchanged brand engines, timing equation and choreography logic.

`summary.json` records the exact commands, exit codes, durations, source hashes and stdout/stderr hashes. Original logs are retained without text normalization. The original timing command emits a trailing blank line; it is preserved as evidence.

## Failed first run and correction

The first complete matrix is preserved in `../section-5-attempt-1/`. Its motion discovery ran 527 tests and reported three errors because importing the new audio-review helper put its sibling directory ahead of the older demo's directory in the process search path. The older demo then imported the wrong `demo_art` module. Ten preparation-dependent tests could not execute in that failed run. All other first-run groups passed.

Commit `7acb10b` loads the known export helper by its exact file path without changing sibling module resolution. A clean-interpreter regression checks the old demo's actual art/plan module paths, the shared export class identity and its original output protection. All six focused audio-helper tests passed before this complete successful rerun. No production renderer, scene, audio generator or asset changed for that fix.

## Scope

These results establish the invariants each test asserts; they do not assign artistic quality. The actual Northvale and Voltcrate movies have separate offline execution, final-file measurement, sampled-frame review and rubric evidence. No normal-speed playback or listening assessment is inferred from a test pass.

The existing frame decoder emits a non-fatal `ResourceWarning` for an unclosed stderr wrapper in some test processes. All decode/PTS/hash assertions passed. That runtime file was left unchanged during the hash-frozen final production runs; this cleanup warning remains a documented maintenance limitation.
