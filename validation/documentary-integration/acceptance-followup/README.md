# Documentary acceptance follow-up evidence

This directory preserves the regression and source-audit evidence for the December 8, 2026 acceptance follow-up. Original reports and logs have not been rewritten to conceal the first failure. This publication changes no renderer, material, profile, scene, test, or historical `final-audit` file.

## Sequence and revisions

| Evidence | Revision | UTC run interval | Result |
| --- | --- | --- | --- |
| [First full matrix](tests/README.md) | `ef835317a3e65ee88c55944c544ddb236df2d65c` | 11:10:56–11:34:39 | Failed: two brand subtests of one wheel-contrast method |
| [Focused diagnosis](wheel-diagnostic/DIAGNOSIS.md) | Same production revision; corrected test subsequently committed | Completed 11:40:29 | Authored wheel geometry and fractional coverage checked, with a failing dark-ink control |
| [Final full matrix](tests-final/README.md) | `4cc25f7403ac6aecc3c409d32125167e3f87f1e7` | 11:41:10–12:06:12 | Passed: 684 unittest cases + 143 custom checks, plus 2 metadata validations |

The final total is **827 test cases/custom checks**, with **0 skips, 0 failures and 0 errors**. The two metadata validations are reported separately. The 10 source/notice checks in the earlier source audit are also retained separately; they are not added to the final matrix total.

Production was frozen at `ef835317`. The only tracked-file difference at the final matrix revision `4cc25f7` is `skills/direct-mental-world-motion/tests/test_documentary_readability.py`. That commit changes the wheel test; it does not change production pixels or sound. Both runs recorded **171 tracked source files**, identical before and after their respective runs, unchanged HEAD, and no tracked worktree changes. Comparing the two source inventories identifies only that test file as changed between runs. The complete final matrix finished at **12:06:12 UTC**, not when its shorter groups finished.

## Why the first run failed

Both failures came from `DocumentaryReadabilityTests.test_native_cutout_bicycle_wheels_have_visible_contrast`: its Northvale and Voltcrate subtests. The first motion run still executed 604 unittest cases; the two failed subtests are not two additional test cases. The original failure output remains in [tests/motion-unittest.stderr.log](tests/motion-unittest.stderr.log).

The old test promoted every changed output RGB value to an opaque mask. After source supersampling, that includes low-coverage antialiased fringes. Its broad horizontal crop also includes larger bicycle wheels overlapping the market, where removing the entire hero does not preserve the actual adjacent bicycle surfaces. The correction measures the originally intended exposed rightmost wheel against the scene base: its ellipse is derived from authored bicycle geometry, and its source coverage passes through the same reduction, projection and shutter sampling as the image.

**The acceptance thresholds were not lowered:** solid coverage remains at least 0.99, the test requires more than 300 solid pixels, and first-percentile contrast must remain at least 3:1. The original dark-ink bicycle is rendered as a negative control and must fail that same 3:1 gate.

| Brand | Final solid pixels | Current wheel: first-percentile contrast | Dark-ink control: first-percentile contrast |
| --- | ---: | ---: | ---: |
| Northvale | 2,190 | 9.09704715 | 1.08749894 |
| Voltcrate | 2,229 | 11.05671227 | 1.00053618 |

[corrected-test.json](wheel-diagnostic/corrected-test.json) records the final focused measurement. [measurements.json](wheel-diagnostic/measurements.json) preserves earlier diagnostic masks, including a preliminary geometric mask with different pixel counts. Those earlier values are not substituted for the final test results. The broad region still fails even with corrected coverage: 2.94503119 for Northvale and 2.60836454 for Voltcrate. This correction does not claim that all overlapping rims satisfy 3:1 or that the film has passed an artistic rubric.

## Source and licence evidence

[source-audit.md](source-audit.md) and [source-audit.json](source-audit.json) are exact copies of the fresh verification completed at **11:10:48 UTC**. They record current GitHub root-licence reads for the seven brief-listed Adopt repositories and three approved iArt relocations, all matching retained notices; 31 pinned source paths; 109 local CC0 sound payloads; four catalogue fonts; and 10 passing notice/inventory tests. They include source URLs, pinned revisions, Git blob IDs, retained-file hashes, and stated limits. This publication adds no upstream code, assets, services, or adoption decisions.

The source audit cites the preserved earlier Sections 1–15 audit. It does not claim that the original upgrade brief was newly obtained or is tracked. Historical audit files remain unchanged.

## Contents and integrity

- `tests/` and `tests-final/`: exact original directories, including stdout/stderr, per-group results, summaries, and before/after source inventories.
- `wheel-diagnostic/`: exact original Markdown/JSON reports and all 20 diagnostic PNGs. These are diagnostic renders/crops and masks from production scenes, not a claim of continuous review of the encoded film.
- `source-audit.md` and `source-audit.json`: exact original adoption/notice verification.
- `matrix_runner.py.txt`: byte-identical copy of the runner, also retained by each matrix. The text extension preserves the frozen source inventory; no executable Python source file was added to the repository.
- `publication-manifest.json`: source/destination hashes and sizes for each copied file, image validity metadata, omitted-cache hashes, and publication checks.
- `SHA256SUMS`: hashes for every other file in this publication, including the manifest and this README.

Eight recomputable 1920×1080 Boolean `.npy` mask caches, totaling 16,589,824 bytes, were deliberately omitted. Their paths, sizes and hashes are recorded in the manifest; the original PNG masks and measured results are preserved. No Python cache, rendered movie, project cache, or unrelated large asset is included.

Run `sha256sum -c SHA256SUMS` from this directory to check the package. Each matrix summary also authenticates its original raw logs and inventory files. The runner is preserved for provenance; its metadata-validator path is specific to the recorded sandbox and may need an explicitly supplied local equivalent elsewhere. No claim is made that this exact sandbox path exists on other machines.

These tests verify implementation behavior and source integrity. They do not replace native frame inspection, continuous playback, listening, a professional human performance, or an honest final design self-score.

The staged Git whitespace advisory reports original blank lines at EOF in the source-audit Markdown and two timing logs, plus one original trailing space in the failed unittest log. These exact capture bytes are intentionally retained so their recorded hashes remain valid; the advisory is not reported as a passing check.
