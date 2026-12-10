# Motion and Gate 3 technical evidence

The current focused suite passed **22/22 tests**, with zero failures, errors or skips and an unchanged source inventory. `motion-tests.json` and `motion-tests.log` bind that execution. These are mechanical tests, not film acceptance.

`tear-fixture.mp4` is a three-second, 160×90 synthetic fixture rendered at 30 fps with `posterize_10`, then encoded through the actual H.264 exporter. `tear-proof.png` places native decoded frames **29, 34, 38 and 46** without scaling or cropping; labels are outside the image cells. Both interior samples contain advancing sheet material and differ from the previous intact sheet and the clean incoming world. The current test recipe is `Gate3Tests.test_real_posterized_tear_strip_contains_decoded_in_progress_halves` in `test_collage_gate3.py`; it uses the actual `torn_scene` helper in `test_collage_transitions.py` and a freshly built supplied-kit profile.

The first audit treated low-amplitude decoded changes as phase violations. That interpretation is preserved in `tear-original-audit.json` and `tear-original-proof-receipt.json`. The corrected classification is in `tear-material-audit.json`, with the explicit correction and identity checks in `tear-audit-correction.json`. The encoded movie and proof pixels were not changed.

The corrected report has **zero material off-grid changes and 47 ambiguous small-difference holds**. It remains `inconclusive_small_decoded_changes`. All **60 declared source PNG holds** were separately verified byte-identical to their retained source frames. Metrics alone do not prove why encoded pixels differ; small subpixel changes and reconstruction remain possible explanations. The strict RGB-change rate, native deltas and warnings are retained. Nothing here establishes whole-film viewing, listening or an artistic score.

The copied scene and plan preserve the exact generated input bytes, including their original local paths. To produce a new complete fixture at new paths, run the retained recipe helper from the repository root, supplying a new output directory:

```sh
python -B validation/documentary-collage/section06/retain_torn_proof.py \
  . outputs/section06-tear-proof
```

This executes the actual test assertions and writes the clip, native extraction, profile, source images, strip and current audit. It records a new execution; it does not recreate historical timestamps or the earlier erroneous classification. `recheck_torn_audit.py` records the comparison made against the original preserved trial; its historical correction narrative belongs to that trial, not an arbitrary new run. Original receipt hashes and newly generated receipt hashes must remain distinguishable.
