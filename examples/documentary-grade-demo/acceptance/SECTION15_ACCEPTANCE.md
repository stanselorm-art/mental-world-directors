# Section 15: integrated production lessons

**Packaging note:** restore the original movies with `python acceptance-packaging/restore_films.py` before running these final-film checks. The [packaging guide](../../../acceptance-packaging/README.md) explains the lossless parts and original local validation commit IDs; all immutable Section 15 reports and integration records remain unchanged.

Section 15 adds warning-only checks for the two transition problems identified by the production brief and makes the remaining production rules explicit. The change follows the separate Section 14 commit `beb97dd30be62182eb8fe1a79ec8dd35d1b263d6`.

## Implemented behavior

| Production lesson | Result |
| --- | --- |
| FFprobe is missing | Existing exact PCM-WAV duration and explicit FFmpeg fallbacks are preserved. The Section 14 restricted Tier B run exercised the no-FFprobe path through the completed render and evidence extraction. |
| Pillow is absent from Blender Python | Texture generation runs in system Python; Blender loads prepared image files. The actual Tier A plate run follows this split. |
| Hero moves away from the lighting | The directing rules require a following/attached key light or checks at relevant moved positions for each shot, including the start, greatest excursion and settlement when needed. |
| Fill lights become visible glowing blobs | Rules keep light sources outside the camera frustum during camera travel and use off-camera area lights for volumetric scenes where appropriate. Actual output still needs visual inspection. |
| Passing motion occurs only in trimmed handles | New triage intersects the movement, visibility, final-boundary and delivered-movie intervals. A handle-only move warns. A declared overlap needs at least two differing observed positions on pixel-verified native frames; missing evidence remains unverified. |
| A claimed match cut has a large position jump | New triage measures the same identified feature on exactly the last outgoing and first incoming frames. Euclidean displacement strictly greater than 10% of native frame width warns. This does not relax the existing exact handoff-state gate. |
| Synthetic voice and procedural audio limit quality | The instructions and reviewed demo rubrics disclose these sources and keep unlistened performance/quality categories unverified. Supplied human narration and rights-cleared local audio remain the improvement path. |

The annotations name an observed feature; the code does not pretend to recognize the hero automatically. The PNG hash, movie hash, dimensions and frame number must match, and the entire RGB image is compared with the corresponding frame during sequential decoding. Stale, resized, wrong-frame or altered evidence is rejected.

## Verification on the actual films

| Check | Tier A | Tier B |
| --- | ---: | ---: |
| Final decoded frames / verified timestamps | 349 / 349 | 349 / 349 |
| Native transition PNGs checked against final decoded pixels | 7 | 7 |
| Visible passing-motion overlap | 5 frames | 5 frames |
| Passing trim movement during that overlap | 1,410.5 px | 1,410.5 px |
| Observed match-cut displacement | 0.01225 px | 0.05521 px |
| Match-cut warning threshold | Greater than 192 px | Greater than 192 px |
| New transition warnings | 0 | 0 |
| Existing warnings retained | 24 | 24 |

The tiny centroid differences are measurements inside manually identified regions, not claims of subpixel perceptual accuracy. Twelve native boundary images per movie were visually inspected; seven per movie also support the automated position measurements. The recorded decisions remain limited to those frames.

The detailed [Section 15 evidence packet](section15/README.md) contains the reports, images, observations, extraction sidecars and rerun command. These scans ran before integration in the isolated draft. [Integration binding](section15-integration.json) verifies that all seven applied files, including the triage implementation, are byte-identical to that verified draft, and that all 322 retained Section 14 artifacts remain unchanged. The old verification summary retains its original date and draft paths as provenance.

## Regression and release scope

The focused triage suite contains 28 passing tests, including ten new cases for threshold behavior, vertical jumps, invisible/handle-only motion, missing or stationary observations, stale hashes and wrong-frame pixels. The complete integrated run passed **529 tests/checks with zero failures and zero skips**, plus both skill metadata validations. It reran all 361 motion tests, including all 18 demo-pipeline cases, together with 21 flyer tests, four offline-harness tests, both ten-check brand suites, 68 timing checks and 55 choreography checks. The [complete regression record](tests-section15/SUMMARY.md) retains exact test IDs, logs and source hashes.

Neither missing warnings nor a valid evidence contract certifies artistic quality. Both movies retain their 12 near-flat-area and 12 text-contrast warnings, known finite-sample blur limitations, and null overall `quality_pass`. Playback rhythm, sound and voice remain unverified because no normal-speed viewing or listening was performed.

This completes the repository implementation and its recorded technical acceptance work. The upgrade branch is intended for review; merging and publishing the installed skills are separate actions.
