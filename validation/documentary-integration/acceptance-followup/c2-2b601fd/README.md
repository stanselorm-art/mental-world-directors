# C2 regression verification — source `2b601fd`

**All 173 selected regression tests passed, with zero failures, errors or skips, against [source commit `2b601fd7062489da21955ecac2af4722a17fcec7`](https://github.com/stanselorm-art/mental-world-directors/commit/2b601fd7062489da21955ecac2af4722a17fcec7).** Every completed run retained identical before/after source records. A separate publication-time read-only check matched all **88 unique runtime and test files** to both the recorded hashes and the exact committed bytes.

This packet publishes completed regression evidence for the C2 visual-defect repairs. Its scope covers automated behavior and source integrity. Film render results, native-frame inspection, continuous playback, listening, artistic scores and overall Documentary Grade acceptance require their own movie-bound evidence; none is assigned here.

[Normalized results and all 173 test IDs](results.json) · [Complete source provenance](source-provenance.json)

## Completed runs

| Actual run label | Distinct tests | Recorded helper elapsed duration | Result | Evidence |
|---|---:|---:|---|---|
| `c2-core-final` | 142 | 111.435901 s | Pass | [Original log](logs/c2-core-final.log) |
| `c2-demo-final-resume-01` | 21 | 554.666569 s | Pass | [Original log](logs/c2-demo-final-resume-01.log) |
| `c2-readability-final-resume-01` | 10 | 1166.529664 s | Pass | [Original log](logs/c2-readability-final-resume-01.log) |
| **Total, counted once** | **173** | Individual run durations above | **Pass** | No duplicate focused or historical counts |

The durations are the original helper's measurements. The unittest logs separately retain their test-runner timings. The two resumed suites ran as separate fresh processes, so their durations are not summed into a total wall-clock claim.

All 173 full test identities are distinct across these three completed runs. Their original imported names and repo-relative module/class/method identities are retained in `results.json`. The result records contain empty failure, error and skip lists. The selected modules and their actual logged case counts are:

| Repository test module | Cases | Completed run |
|---|---:|---|
| [test_compositor_render.py](../../../../skills/direct-mental-world-motion/tests/test_compositor_render.py) | 19 | `c2-core-final` |
| [test_compositor_transfers.py](../../../../skills/direct-mental-world-motion/tests/test_compositor_transfers.py) | 32 | `c2-core-final` |
| [test_documentary_audio_review.py](../../../../skills/direct-mental-world-motion/tests/test_documentary_audio_review.py) | 6 | `c2-core-final` |
| [test_documentary_backgrounds.py](../../../../skills/direct-mental-world-motion/tests/test_documentary_backgrounds.py) | 6 | `c2-core-final` |
| [test_documentary_demo.py](../../../../skills/direct-mental-world-motion/tests/test_documentary_demo.py) | 21 | `c2-demo-final-resume-01` |
| [test_documentary_object_materials.py](../../../../skills/direct-mental-world-motion/tests/test_documentary_object_materials.py) | 11 | `c2-core-final` |
| [test_documentary_readability.py](../../../../skills/direct-mental-world-motion/tests/test_documentary_readability.py) | 10 | `c2-readability-final-resume-01` |
| [test_documentary_temporal_type.py](../../../../skills/direct-mental-world-motion/tests/test_documentary_temporal_type.py) | 8 | `c2-core-final` |
| [test_look_profile.py](../../../../skills/direct-mental-world-motion/tests/test_look_profile.py) | 30 | `c2-core-final` |
| [test_profile_render.py](../../../../skills/direct-mental-world-motion/tests/test_profile_render.py) | 15 | `c2-core-final` |
| [test_visible_exposure.py](../../../../skills/direct-mental-world-motion/tests/test_visible_exposure.py) | 8 | `c2-core-final` |
| [test_brand_single_source.py](../../../../tests/test_brand_single_source.py) | 7 | `c2-core-final` |

## What these checks cover

The selected core suites exercise registered object transfers, visible exposure, temporal typography, object materials, compositor rendering, profile rendering, profile validation, documentary backgrounds, brand settings from a single source and audio-review behavior. The documentary suite builds both real demo looks from the committed voice and all fifty authored scenes. Its checks include complete wording, source-bound assets, depth relationships, notice/ledger clearance, native margins, camera activity and sound-cue timing. The readability suite performs native-pixel checks for protected copy, complete surface ownership, print contrast, opaque materials and exposed cutout strokes, with deliberately broken controls where the test defines them.

These are the existing selected repository tests, executed without a fixture or threshold change for this publication. The complete per-method identities and exact source hashes define the tested scope. The packet does not add the older 849-check matrix, previous film scores or partial interrupted runs to its total.

## Original incomplete attempts and fresh successful runs

Two earlier final-source attempts did not produce a completed `result.json`. Their evidence remains incomplete:

| Original attempt | Preserved log | Recorded partial progress | Counted in 173 |
|---|---|---|---:|
| `c2-demo-final` | [Exact original empty log](logs/c2-demo-final-incomplete.log) | 0 bytes; no completed result | 0 |
| `c2-readability-final` | [Exact original partial log](logs/c2-readability-final-incomplete.log) | 911 bytes; three `ok` markers and an unfinished fourth method; no completed result | 0 |

The interruption cause is unknown. The original files were retained unchanged, and a coordination observation was recorded before starting new unique attempts. The successful `c2-demo-final-resume-01` and `c2-readability-final-resume-01` runs each executed their complete original suite through the same unchanged helper. Their completed results establish the 21 and 10 passes in the table. No partial run was relabeled as complete, and no missing result was reconstructed.

The original observation is identified in `results.json` by its evidence-relative source label, SHA-256 and size. Both incomplete logs are copied here byte-for-byte, including the empty documentary log. Their absence of a completed result is part of the recorded history.

## The 59 focused checks are already included

The earlier `final-59-01` run passed **8 visible-exposure, 32 transfer and 19 compositor-render cases** on the same runtime digest. Its [unchanged log](logs/final-59-01-overlapping.log) and original result identity are retained in this packet.

All 59 full class/method identities were compared with the completed core log, removing only the core runner's `c_regression_` import prefix. Every focused case is present in the 142-test core suite. The focused run therefore adds **zero** to the 173 distinct-test total. `results.json` records this explicit overlap check and the actual focused-run identities.

## Execution and source integrity

The recorded helper is `run_c_regressions.py`, **4,376 bytes**, SHA-256 `a847d8364315719165473b3526eeffaffc58bc624da34f5e6565612a7120b86f`. It loads the actual selected unittest modules, uses the repository's local offline harness and checks source identities before and after execution. It sets the local numerical-library thread limits to one and uses a fresh temporary directory for each run.

Each completed result records the native `libseccomp.so.2` syscall filter with `EPERM`, inherited by child processes. The unchanged helper also requires an attempted local AF_INET socket creation to raise `PermissionError` before it begins the tests. The detailed denied-syscall list and its process/descendant scope are preserved in `results.json`. No host-wide network-policy or independent-workstation claim follows from this evidence.

The **76-file runtime digest** is:

```text
b5d2b88c293bc5384c01761a2a57754db07062161fb3401a4ffdebe6a027edb1
```

`source-provenance.json` lists all **76 runtime files plus 12 selected test modules**, with repo-relative paths, SHA-256, byte size, role and the runs that recorded them. The publication-time check read each current file and compared it with the original result records and `git show` at the public source commit. All 88 matched, and every completed run's before/after inventories were equal. This inventory is the regression runner's defined code scope; it is not the production asset inventory or an assertion that every repository test was run.

## Raw record identities and portable publication

The original completed JSON records have these identities:

| Evidence-relative source label | Bytes | SHA-256 of the original JSON |
|---|---:|---|
| `regressions/c2-core-final/result.json` | 39011 | `c7a0055ba8ad998c1ea3870a2714411797559bf33ec0860d862cd584f6b21119` |
| `regressions/c2-demo-final-resume-01/result.json` | 34324 | `11dd5e2c46bc5ca34177fec349113585f14115116b10b1f3dc8aeeb381654105` |
| `regressions/c2-readability-final-resume-01/result.json` | 34339 | `a80d1f77f448480005f9cd43aee85004b2b0d267d4469db87c6a22f753ca7ab5` |

The separate combined audit is identified as `regressions/c2-final-test-audit-01.json`, **47,190 bytes**, SHA-256 `028e0df9a14d6ecde8272d076a8832a7735067db811612f20c30c26f981c79e6`. It establishes the distinct-ID count and the independent source-byte checks. The original interruption observation is identified separately in `results.json`.

The two published JSON files are normalized portable records. Repository code paths are relative to the repository root. Original evidence paths are represented by logical source labels; these labels identify retained source records and do not promise files at those paths inside this Git folder. Machine-specific absolute paths, private file identifiers and private download URLs are omitted. Counts, decisions, durations, actual source/result/log hashes, sizes, network restrictions and logged test identities come directly from the original records. Raw JSON hashes identify the retained original JSON bytes, not the normalized publication files. Every published `.log` retains its original bytes and original SHA-256.

This packet contains no new render or review decision. Its completed result is **173 distinct passing regressions on the stated source, with unchanged and independently verified code identities**.
