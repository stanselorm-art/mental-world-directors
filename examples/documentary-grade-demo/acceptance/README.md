# Recorded acceptance evidence

**Restore the movies first:** run `python acceptance-packaging/restore_films.py` from the repository root. The complete MP4s are generated from tracked, verified 8 MiB parts; see the [packaging guide](../../../acceptance-packaging/README.md). The unchanged artifact manifests describe the complete files after restoration, and their commit IDs refer to the original local validation commits.

This directory preserves the Section 14 execution records and finished Northline demonstration artifacts from the upgrade branch. The two picture routes use the same fictional script, measured narration, 12-shot plan, 349-frame timeline and four-stem audio. Tier B uses Python/Pillow/NumPy/FFmpeg; Tier A uses actual Blender plates within the same layered animation.

The completed findings are recorded in [Section 14](SECTION14_ACCEPTANCE.md). [Section 15](SECTION15_ACCEPTANCE.md) records the subsequent production fixes and their separate final-film measurements.

## Contents

| Path | Evidence |
| --- | --- |
| `tier-b/film.mp4`, `tier-a/film.mp4` | Actual 1920×1080 encoded movies, not quarter-resolution previews. |
| `tier-*/movie-measurement/` | Complete final MP4 decode logs and independent measurements of its audio stream. |
| `shared-audio/` | Four processed stems, their premaster, the mastered PCM mix and byte-identity records for both preparations. |
| `tier-*/manual-review.json`, `tier-*/contact-review.json` | Literal native-frame observations with reviewer identities and inspection scope. |
| `tier-*/final-reviewed-ledger.json`, `tier-*/final-validation.json` | Original complete-project review contract and the unchanged final validator's result. |
| `tier-*/self-score-reviewed.json` | The nine-category rubric with observations, limitations and unverified categories. |
| `tier-*/review/` | The generator's unchanged reports, source-bound annotations, cue inventories, masks, sound buses, extraction audits and small contact sheets. |
| `tier-*/audio-score/`, `tier-*/audio-source/` | Actual authored score events and voice-source provenance. |
| `tier-*/samples/` | Three representative native decoded-frame PNGs. |
| `render-sources/`, `render-source-snapshot.json` | Exact source bytes used for Section 14, preserved independently of subsequent upgrades. |
| `tests-section14/`, `tests-section15/` | Actual test logs and their scope/count records. |
| `section15/`, `section15-integration.json` | Separate final-frame transition checks, native evidence and exact-code integration binding. |

## Re-extract native picture evidence

The compact packet retains the movies and image hashes instead of committing all intermediate render PNGs and all 140 selected decoded PNGs per movie. Run these commands from the repository root, with compatible existing Python/Pillow/FFmpeg installations:

```bash
python skills/direct-mental-world-motion/scripts/extract_review_evidence.py \
  examples/documentary-grade-demo/acceptance/tier-b/film.mp4 \
  examples/documentary-grade-demo/acceptance/tier-b/shot-ledger.json \
  --out examples/documentary-grade-demo/acceptance/tier-b/review/evidence \
  --full-resolution --full-shots S07,S11

python skills/direct-mental-world-motion/scripts/extract_review_evidence.py \
  examples/documentary-grade-demo/acceptance/tier-a/film.mp4 \
  examples/documentary-grade-demo/acceptance/tier-a/shot-ledger.json \
  --out examples/documentary-grade-demo/acceptance/tier-a/review/evidence \
  --full-resolution --full-shots S07,S11
```

Each output directory must be new. The commands decode every movie frame and extract the declared action/read samples, every complete boundary window, and every frame of the two contact shots. The saved `review/evidence-index.json` records the original extraction. A new extraction is an independent run; preserve its tool/version and hash results. Extraction alone is not a review decision.

## Scope and reproduction limits

The original final-reviewed ledgers deliberately retain the absolute paths and hashes that were actually verified in the complete render projects. This compact packet is not advertised as a complete relocated project for rerunning that validator: generated plate images, editable `.blend` files, intermediate render frames and some prepared source artifacts are omitted. The inventories preserve their identities. Reproduce a complete project with the demo runner and perform a fresh review, or retain the original project with all of its files.

The 45 preserved source files establish the exact Section 14 code/input version independently of later triage changes. The generated unscored review reports also remain unchanged; subsequent manual reviews and scans are separate evidence.

Technical checks, native still-frame observations and listening are different kinds of evidence. No normal-speed playback or listening review is claimed by these records. Null rubric categories remain unverified, and any score below four is a disclosed limitation rather than an artistic pass. The synthetic voice, procedural soundtrack and finite temporal samples must be considered when judging production quality.
