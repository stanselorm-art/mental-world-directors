# Section 3A verification

All 632 tests/checks and both skill metadata validations passed. The matrix contains 461 motion unit tests, 21 flyer unit tests, 3 repository inventory tests, 4 offline-harness tests, 20 brand-engine checks, 68 timing checks and 55 choreography checks. Exact commands, exit codes, durations, logs and SHA-256 source snapshots are retained beside this file. No tracked source changed during testing.

The tested local commit and its published equivalent are recorded in `summary.json`; publication verified exact Git tree equality. The feature branch is `documentary-integration`; main was not modified.

Profile coverage includes all nine existing graphics, native SVG rasterization, font and notice hashes, original-colour preservation through numeric grade and actual LUT interpolation, per-value provenance, contrast repairs, bounded finishing, recorded overrides, real SFX sample propagation, source-bound resume and preserved no-profile behavior. A native FFmpeg LUT comparison is included.

These are technical checks. They do not claim that a brand board has human approval, that narration has been listened to, or that a film reaches a perceptual quality score. The complete two-brand demonstration and its final review belong to the following sections.

The unchanged timing test prints an extra final blank line. Its stdout log is retained byte for byte; the whitespace check excludes only that captured log, without changing code or the global whitespace rule.
