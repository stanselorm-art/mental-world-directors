# Current C2 production evidence

Production source: `8f2b674251a1e0c35665c2718a56feaa7f31542c`; runtime source through `2b601fd7062489da21955ecac2af4722a17fcec7`. See the [full report and saved downloads](../../../../examples/documentary-demo/acceptance-followup/c2-8f2b674/README.md).

## Published records

- [brand-profile-comparison.json](brand-profile-comparison.json): exact profiles, identical fixed craft blocks, distinct palette/font/material/motion/sound parameters and bounded grade-patch drift.
- [test-source-check.json](test-source-check.json): all 88 retained runtime/test files matched; preserves the scope of the existing 173 distinct passing regressions.
- [delivery-tests.json](delivery-tests.json) and [delivery-tests.log](delivery-tests.log): 36 fresh export/acceptance-helper passes, zero failures/errors/skips, source unchanged, inherited network denial verified. These are not production playback/listening decisions.
- [current-upstream-licenses.json](current-upstream-licenses.json): eleven current licence/notice files for ten adopted repositories matched their retained notices on 9 December 2026. Reference-only and unused repository checks retain their prior scope.
- [prepared-record-provenance.json](prepared-record-provenance.json): original prepared-record hashes.
- [Northvale final gate](northvale/final-design-validation.json) and [Voltcrate final gate](voltcrate/final-design-validation.json): original 723-byte records, recovered from observed tool output and matched exactly to their recorded SHA-256 values. Both are valid for sampled native frames and explicitly report artistic quality as not certified.
- [acceptance-status.json](acceptance-status.json): a newly authored publication summary of actual completed operations, measured results, scored/unverified categories and the observed rejection reasons. It is not a replacement for original validator inputs or the full detailed review records.

The workspace outage described in the original records has been resolved through verified archive recovery and new actual native inspection. [The completed recovery publication](../c2-recovery-2026-12-09/README.md) supplies all three final review/evidence ZIPs, new merged observations and gates, exact original audio JSONs, new diagnostic trails, current partial results and the 44 passing root checks. Original evidence JSONs and logs in this directory remain unchanged; this navigation README points to the new records. The new recovery report does not rewrite historical timestamps or hashes. Lost detailed originals are disclosed there, with new reviews separately named.

## Acceptance boundary

Both actual partial acceptance runs returned exit 1 / `not_accepted`. Writing received 4/5 after direct script/source reading. Eight categories, complete normal-speed viewing and actual listening remain unverified. A renderer exit, a test pass, a valid sampled-frame gate or loudness conformance does not supply those missing decisions. No pipeline state or original approval/checkpoint was rewritten.

The previously blocked root test command has now passed 44/44 after the documented wording repair; see the [exact new receipt](../c2-recovery-2026-12-09/root-tests/results.json). Recovery introduces no renderer or test implementation. It does not claim a new Tier A/current-source workstation run, optional renderer execution, or repair of the separate no-Node descriptor route.
