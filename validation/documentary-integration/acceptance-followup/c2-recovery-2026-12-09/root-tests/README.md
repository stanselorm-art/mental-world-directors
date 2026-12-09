# Fresh repository-root checks after recovery

The documented root command ran against `65926a4d673edc9eecc7b172438921f800258cfd` plus the one-word README policy repair recorded in [results.json](results.json). **All 44 tests passed**, with zero failures, errors or skips. The actual unittest duration was 109.849 seconds; the complete audited wrapper took 111.818 seconds. See [unittest.log](unittest.log).

The first recovery run found one documentation-policy failure: a prohibited credential term occurred in a negative sentence outside the designated root policy section. Replacing it with `credential` preserves the stated prohibition. Runtime, tests and the guard itself were unchanged. The failed-run receipt and complete before/after source inventories are retained in the recovery evidence supplement; this successful run does not erase that earlier result.

The suite ran with inherited kernel network denial. Parent and child denial self-tests passed without an external connection attempt. All 1,743 tracked source records, HEAD/tree and worktree status were identical before and after the successful run. The exact source identity includes the recorded documentation patch; it is not represented as a clean checkout of the base commit.

This is a fresh execution of the root suite, separate from the 173 retained C2 regressions and 36 previously executed delivery-helper cases. Counts are not summed into a fictional new full-suite run. Passing code, policy and synthetic fixture checks does not approve either film's continuous motion, soundtrack or overall creative quality.
