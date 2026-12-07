# Section 2 regression evidence

This archive records a **Section 2 regression pass: 575 checks (404 + 171), plus two skill metadata validations**. There were **zero failures, errors or skips**. It records execution and source integrity; it does not establish artistic quality or final Documentary Grade integration acceptance.

## Tested revision and source integrity

- Final tested commit: `6c63386ebab52532308ca5a166ef994396e65754`.
- Final tested tree: `4d4cdb4f0c4cf8f5af7aee235a183796d415870b`.
- The full motion suite began at commit `1da375f70a9b3388b2f450ae8ac7d156fed72023`, tree `7268385a3d7bab76e2710dfe167261bd0f61b9e9`, and finished at the final tested revision above. The intervening commit changed only `README.md`, `SOURCE_NOTES.md` and `references/reference-led-direction.md`. The suite's 103 Python file hashes were identical before and after the run.
- All **103 tested files** were rehashed against the current checkout when this archive was created; sizes and SHA-256 values matched the saved manifest. Their bytes also matched the final tested Git tree. These source-integrity findings are bound to those code/test files and the tested tree, not to every document in the current working tree.
- Each remaining suite recorded the same final tested commit before and after execution and a clean working tree.

A separate correction to the offline-only policy wording is being made after this regression run. Those documentation edits are outside the tested tree and outside this archive commit. Their follow-up metadata/documentation validation must be recorded separately; this evidence does not silently certify the later wording.

The [tested-file manifest](motion-tested-files.json) states its exact scope: Python files under the motion scripts, motion tests and existing Documentary Grade demo. It is not a claim that every repository asset was part of that 103-file code manifest. The CC0 inventory suite separately checks its bundled asset inventory.

## Results and saved filenames

| Suite | Result | Receipt | Complete output |
| --- | --- | --- | --- |
| Full motion unittest discovery | 404 / 404 | [motion-unittest-receipt.json](motion-unittest-receipt.json) | [motion-unittest.log](motion-unittest.log) |
| Motion brand engine | 10 / 10 | [motion-brand-engine.json](motion-brand-engine.json) | [motion-brand-engine.stdout.log](motion-brand-engine.stdout.log), [motion-brand-engine.stderr.log](motion-brand-engine.stderr.log) |
| Flyer brand engine | 10 / 10 | [flyer-brand-engine.json](flyer-brand-engine.json) | [flyer-brand-engine.stdout.log](flyer-brand-engine.stdout.log), [flyer-brand-engine.stderr.log](flyer-brand-engine.stderr.log) |
| Motion timing | 68 / 68 | [motion-timing.json](motion-timing.json) | [motion-timing.stdout.log](motion-timing.stdout.log), [motion-timing.stderr.log](motion-timing.stderr.log) |
| Motion choreography | 55 / 55 | [motion-choreography.json](motion-choreography.json) | [motion-choreography.stdout.log](motion-choreography.stdout.log), [motion-choreography.stderr.log](motion-choreography.stderr.log) |
| Flyer unittest discovery | 21 / 21 | [flyer-unittest.json](flyer-unittest.json) | [flyer-unittest.stdout.log](flyer-unittest.stdout.log), [flyer-unittest.stderr.log](flyer-unittest.stderr.log) |
| Offline acceptance harness | 4 / 4 | [offline-harness.json](offline-harness.json) | [offline-harness.stdout.log](offline-harness.stdout.log), [offline-harness.stderr.log](offline-harness.stderr.log) |
| CC0 inventory discovery | 3 / 3 | [cc0-inventory.json](cc0-inventory.json) | [cc0-inventory.stdout.log](cc0-inventory.stdout.log), [cc0-inventory.stderr.log](cc0-inventory.stderr.log) |
| Motion skill metadata | 1 / 1 | [motion-metadata.json](motion-metadata.json) | [motion-metadata.stdout.log](motion-metadata.stdout.log), [motion-metadata.stderr.log](motion-metadata.stderr.log) |
| Flyer skill metadata | 1 / 1 | [flyer-metadata.json](flyer-metadata.json) | [flyer-metadata.stdout.log](flyer-metadata.stdout.log), [flyer-metadata.stderr.log](flyer-metadata.stderr.log) |

The [remainder summary](remainder-summary.json) contains all nine remainder receipts and totals 171 regression checks plus two metadata validations. The [motion receipt](motion-unittest-receipt.json) records the separate 404-test run, runtime, starting/ending revisions and warning details. Every per-suite receipt retains its command, execution context, counts and available log hashes.

All **31 original `.json` and `.log` files** were copied byte-for-byte. The archive excludes the temporary `remainder-runner.py` orchestration script. Historical absolute paths inside receipts are deliberately unchanged; use the same basename in this directory to locate the archived evidence. All **19 log hashes** and the tested-file manifest hash were verified before copying and again against the archived copies.

[archive.json](archive.json) maps each saved evidence filename and this README to its SHA-256, byte count and original location. This README is newly authored and has no original location. `archive.json` excludes its own self-referential hash; the enclosing Git tree binds the manifest file.

## Exact commands executed

The commands below ran from the repository root. The metadata validator's absolute path records the installed skill-creator location used in this environment; it is not a required production dependency or an instruction to install a personal skill. The processes used `PYTHONDONTWRITEBYTECODE=1`; Python commands otherwise retain the exact arguments recorded in their receipts.

```bash
python3 -B -m unittest discover -s skills/direct-mental-world-motion/tests -p 'test_*.py' -v
node skills/direct-mental-world-motion/scripts/brand_engine_test.cjs
node skills/design-mental-world-flyers/scripts/brand_engine_test.cjs
python3 -B skills/direct-mental-world-motion/scripts/timing_test.py
python3 -B skills/direct-mental-world-motion/scripts/choreography_test.py
python3 -B -m unittest discover -s skills/design-mental-world-flyers/tests -p 'test_*.py' -v
python -m unittest discover -s tools -p test_offline_acceptance.py -v
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
python3 /home/agent/.codex/skills/oai/skill-creator/scripts/quick_validate.py skills/direct-mental-world-motion
python3 /home/agent/.codex/skills/oai/skill-creator/scripts/quick_validate.py skills/design-mental-world-flyers
```

These runs did not include the optional original-HTML or sample-audio parity inputs. The skill checks validate repository metadata, not installation state or runtime artistic behavior.

## GitHub publication and final policy check

The commit identifiers in the original receipts describe the local test checkout.
The authenticated GitHub publication creates its own commit metadata while
preserving each exact file tree. [publication.json](publication.json) maps those
local commits to their GitHub commits and verified tree hashes. The final tested
tree is available in GitHub commit
[`1c343f01dc1c5584175d9c4b5c5a7559b2a378e7`](https://github.com/stanselorm-art/mental-world-directors/commit/1c343f01dc1c5584175d9c4b5c5a7559b2a378e7).

After the full regression run, eight Markdown documents were corrected to
remove the legacy exception for host-native generation and enforce Section 0's
offline production rule. README also gained the already-tested root inventory
command. [section0-policy-checks.json](section0-policy-checks.json) records both
metadata validations passing again, the one existing companion-selection test
that depends on the skill document passing again, the policy scan, a clean
source diff whitespace check and all 103 tested Python files remaining unchanged.
These are targeted checks of the final documentation correction, not a second
full-suite run or additional unique regression cases.

The original 31 evidence files remain byte-for-byte unchanged. The policy check
receipt is an additional preserved source file; the publication mapping is a new
record. Their hashes and the updated README hash are retained in `archive.json`.

## Known limit retained in the evidence

The full motion run emitted **one nonfatal `ResourceWarning`** from `scripts/extract_review_evidence.py:483` about an unclosed stderr text stream. Its separate `tracemalloc` guidance line is also preserved; those two lines represent one warning event. The suite still completed with exit code 0 and no failed, errored or skipped tests. The warning is recorded without claiming it was repaired.

The automated checks do not perform or approve visual direction, listening quality, factual storytelling, shot uniqueness as perceived by a viewer, or the final self-score rubric. The optional review extractor's output remains `extracted_only`, and quality triage remains `triage_only` with `quality_pass: null`.

### Preserved log whitespace

The exact original `motion-timing.stdout.log` ends with an additional blank line. The full `git diff --cached --check` reports the single finding `motion-timing.stdout.log:280: new blank line at EOF`. The captured bytes and their recorded SHA-256 are preserved; the log was not edited and whitespace settings were not weakened. Every non-log staged file passes the same whitespace check. This is an explicit evidence-preservation exception, not a source-code defect or failed regression test.

## Remaining integration scope

At this Section 2 checkpoint the following work remains outside this evidence pass:

- **Section 3A:** the brand look profile, grade generator, look validator, schema and brand boards, with all styling and sound settings driven by `look_profile.json`.
- **Section 3:** the new integration files, reusable components and production pipeline required by the brief.
- **Section 4:** the brand-driven thumbnail and 4:5 flyer workflow.
- **Section 5:** the new integration acceptance tests and their required cross-brand checks.
- **Demo delivery:** render `examples/documentary-demo` offline with Northvale and Voltcrate; provide both brand boards, `brand_comparison.jpg`, representative frames, both thumbnails, both 4:5 flyers, actual loudness measurements and honest self-score rubrics.
- **Pull request:** open `documentary-integration` into `main` with title `Documentary Grade integration + brand-driven looks`, an inventory of changed files and source repositories/licences, and the final limitations. Keep the pull request unmerged.

Passing these Section 2 regressions does not mark any remaining item complete or waive the fixed craft requirements, brand identity rules, source integrity gates or actual-film review.
