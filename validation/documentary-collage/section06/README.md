# Section 6 — complete review evidence and measured motion

The current implementation passed **181 distinct tests on 10 December 2026**:
26 Gate 1/Gate 2 tests, 32 reviewer/parser tests, 22 motion-audit/Gate 3 tests,
and 101 existing regression and publication checks. There were no failures,
errors or skips. `results.json` lists every test and the 77 source identities
rechecked before committing. Individual reports and logs retain their actual
execution times and precise source scope.

The tools add to the earlier native review gates. Gate 1 expands every prepared
asset/state from a complete hashed plan and creates both native light/dark
checker composites and separate navigation sheets. Gate 2 renders exactly 24
actual native timestamps, including supplied risk landmarks. Gate 3 decodes the
actual final movie and preserves every existing boundary frame while adding the
overview, every shot's progression and mechanism-aware showpiece strips.

The documented cutout-to-gates example was executed, producing 26 native Gate 1
images from 13 prepared asset states, and 24 native Gate 2 images. Both complete
packages passed the real reviewer integrity validator. Selected small proof
images are retained here; a reduced sheet is not a native inspection record.

The retained H.264 tear fixture selects frames **29, 34, 38 and 46**. Its two
interior decoded samples expose the progressing tear, rather than showing only
the intact sheet at the cut. The source PNG sequence has 60 of 60 byte-identical
intended holds. Its encoded frames contain small differences: the revised audit
reports zero material off-grid changes and **47 ambiguous holds**, with status
`inconclusive_small_decoded_changes`. It preserves the raw measurements and
correction trail; it does not assert that compression caused every difference.

The reviewer creates no automatic opening acknowledgments, visual verdicts,
rubric scores, playback claims or listening approvals. Synthetic declarations
inside parser tests remain test data. These technical fixtures and the small
mechanism inspection are **not** the four completed documentary-demo films and
do not satisfy their final artistic acceptance requirement.

Reproduce the new technical tests from the repository root:

```bash
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_collage_gates.py -v
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_collage_review.py -v
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_collage_gate3.py -v
python -m unittest discover -s skills/direct-mental-world-motion/tests -p test_audit_motion.py -v
```

The two complete command guides are `references/collage-gates.md` and
`references/collage-motion-audit.md` inside the motion skill. Original upstream
concepts, exclusions and MIT attribution are recorded in `SOURCE_NOTES.md` and
the pinned `third_party/documentary-collage-motion/source_manifest.json`.
