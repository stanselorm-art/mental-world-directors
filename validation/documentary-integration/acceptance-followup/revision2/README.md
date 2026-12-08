# Revision 2 regression results

**849 tests and checks passed, plus two metadata validations**, against commit
`da9fa1dd56b7a5d8d7aad8a70f9c0b176b6eac22`. The run finished on 8 December 2026
at 16:30:14 UTC. There were no failures, errors, skips, expected failures or
unexpected successes. All 175 tracked source identities remained unchanged
through the run, and the worktree stayed clean.

The machine-readable aggregate is [results.json](results.json). Full execution
logs, before/after source inventories, the original failed run and the exact
control measurements remain in the delivered evidence. This repository summary
contains public code references and aggregate results.

## Complete matrix

| Group | Unit tests | Custom checks | Metadata validations | Result |
| --- | ---: | ---: | ---: | --- |
| Motion | 626 | 0 | 0 | Pass |
| Flyers | 32 | 0 | 0 | Pass |
| Motion brand engine | 0 | 10 | 0 | Pass |
| Flyer brand engine | 0 | 10 | 0 | Pass |
| Timing | 0 | 68 | 0 | Pass |
| Choreography | 0 | 55 | 0 | Pass |
| Repository policy and notices | 44 | 0 | 0 | Pass |
| Offline harness | 4 | 0 | 0 | Pass |
| Motion skill metadata | 0 | 0 | 1 | Pass |
| Flyer skill metadata | 0 | 0 | 1 | Pass |
| **Total** | **706** | **143** | **2** | **Pass** |

The matrix took 1,856.871 seconds using Python 3.12.16 and Node v24.22.3. The
existing regression groups cover the profile system, finishing, components,
packaging, pipeline resume, source policy and legacy behavior. New background,
registered-transfer and temporal-type checks are included in the motion group.
Additional private storage-helper checks are separate from these totals.

## Original failure and the test-control repair

The first revision 2 matrix ran against `dc702fb` and executed the same 849 tests
and checks, plus two metadata validations. It recorded one failure and three
errors. Its original output is preserved. Reproduction with the actual prepared
brand scenes showed invalid or insensitive negative controls:

- The wipe test's negative probe occurred after the eased wipe had already
  passed the outgoing card. The exact cut-frame absence assertion remains. The
  sensitivity probe now uses the preceding complete-copy hold, where deleting
  the copy or removing its protection changes 275,894 and 275,893 pixels. The
  original requirement remains more than 1,000 changed pixels.
- The incoming-copy absence fixture removed a reading plane while leaving its
  protection name orphaned at an adjacent boundary. The fixture now removes
  only protection names that no longer belong to either adjacent shot. All four
  documented cases in both brands pass the existing full-resolution controls.
- The wheel contrast control removed hero anchors during an active registered
  transfer. The test now derives the first settled exposure from the authored
  action end and all actual shutter samples, then verifies that its generated
  mask source equals the manifest-bound asset. Northvale uses frame 263 and
  Voltcrate frame 261. These frames are derived before measuring contrast.

| Settled exposed-wheel measurement | Northvale | Voltcrate | Unchanged gate |
| --- | ---: | ---: | --- |
| Solid mask pixels | 2,244 | 2,289 | More than 300 |
| First-percentile contrast | 8.752:1 | 10.087:1 | At least 3:1 |
| Original dark-ink negative control | 1.0278:1 | 1.0003:1 | Below 3:1 |

The repaired methods first passed against the prepared native scenes. The two
applied test files were byte-identical to those passing candidates. An independent
review found no reduced threshold or missing negative control, and the complete
fresh matrix then passed on the committed files. The repair changed no production
runtime code. Moving wheel contrast during a morph remains part of native-frame
review; the settled-object measurement does not establish it.

## Reproduce the repository groups

Run from the repository root with the existing local dependencies:

```bash
python -B -m unittest discover -s skills/direct-mental-world-motion/tests -p 'test_*.py' -v
python -B -m unittest discover -s skills/design-mental-world-flyers/tests -p 'test_*.py' -v
node skills/direct-mental-world-motion/scripts/brand_engine_test.cjs
node skills/design-mental-world-flyers/scripts/brand_engine_test.cjs
python -B skills/direct-mental-world-motion/scripts/timing_test.py
python -B skills/direct-mental-world-motion/scripts/choreography_test.py
python -B -m unittest discover -s tests -p 'test_*.py' -v
python -B -m unittest discover -s tools -p 'test_offline_acceptance.py' -v
```

The two additional metadata validations used the already installed skill
metadata validator on the motion and flyer skill directories. Nothing was
installed for this run.

## Scope

The texture and morph implementation is frozen at `dc702fb`; `da9fa1d` changes
only the two test controls described above. Passing regressions establish the
recorded behavior on this source. Whole-film visual review, listening, the
nine-category self-score and independent-workstation execution require their
own evidence. Unreviewed categories remain unresolved.
