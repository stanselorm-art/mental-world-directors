# Independent production source and test-evidence audit

**Result: verified.** This read-only audit found 0 source, commit or log-integrity discrepancies. It reconstructs **765 passing tests/checks plus 2 metadata validations** from the actual preserved logs. No tests were rerun.

## Exact production identity

The local production commit `f05e9ec84ec1437aad3bfc766d569527e9af4fbb` and published/tested commit `59c6db157b954a807daf07f281ef916bb8488734` resolve to the same actual Git tree, `75e42844e1d3226826d8089ccb18ed697768f3a9`. All **67 frozen production files** retain their recorded bytes and SHA-256 values, and their bytes match the published production commit.

All **160 matrix source records** match both the current files and the actual tested Git blobs. This is the complete tracked set of `.py`, `.js`, `.cjs`, `.mjs` and `.schema.json` files at the tested commit, with no missing or extra records. The later checked HEAD is `4860de7151e24f047bf3de9157c830c56340dcc5`; all committed changes since the tested commit are validation evidence, and the tracked working tree was clean during this audit.

## Preserved execution evidence

All 20 stdout/stderr files match the matrix's SHA-256 records. All ten commands have recorded exit code zero. Literal unittest summaries reconstruct 542 motion tests, 32 flyer tests, 44 repository tests and 4 offline-harness tests: 622 Python tests, with no recorded skips. The two brand-engine logs each report 10 checks; timing reports 68/68 and choreography 55/55. This yields 765 tests/checks. Both separate metadata logs report `Skill is valid!`.

The matrix records no source changes during its historical execution. This independent audit establishes that its current source bytes still equal the recorded hashes and the tested commit; it does not make a new claim to have observed the earlier execution live.

## Production checkpoint bindings

- **northvale**: all 15 stages complete; state checksum valid; 74 distinct stage-bound repository sources, including handler and pipeline code, still match their recorded hashes and the tested commit. State bytes stayed unchanged during this audit.
- **voltcrate**: all 15 stages complete; state checksum valid; 74 distinct stage-bound repository sources, including handler and pipeline code, still match their recorded hashes and the tested commit. State bytes stayed unchanged during this audit.

This narrow source audit does not replace full artifact verification by the exporter and final native review binder. Exact per-file checks, suite counts, source identities, state hashes and any discrepancies are recorded in the adjacent JSON report.

## Acceptance remains separate

These checks establish source consistency and the integrity of the preserved test evidence. They do not establish an overall Documentary Grade pass. The native Voltcrate review explicitly fails held typography at S04 frame103 and S22 frames630–631, with failed B03/B21 windows and unchanged native pixel proofs. Those output findings remain unresolved. Continuous playback, listening quality and independent-workstation reproduction are outside this audit.
