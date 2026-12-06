# Section 15: production lessons and final-film verification

This packet records the Section 15 checks against the exact Tier A and Tier B movies used for Section 14. It adds evidence for visible passing motion and match-cut anchor position. The original movies, generated annotations, triage, reports and self-score documents are preserved byte for byte. Section 15 has its own artifact manifest and does not revise the Section 14 inventory or its acceptance claims.

## What changed

The warning-only triage now accepts observations of the actual final movie's native frames. Every supplied PNG must have the correct movie hash, file hash, dimensions and frame number. During sequential movie decoding, its complete RGB pixel array must equal the corresponding decoded frame. The annotations identify the material feature and observed position; the code does not pretend to recognize heroes automatically.

For `passing`, triage intersects the declared motion interval, observed visibility interval, final boundary interval and delivered movie interval. A move completed only in trimmed handles produces a warning. Missing observations, or fewer than two differing observed positions in the visible overlap, remain unverified. The incoming element's ownership is checked against the boundary's incoming shot.

For `foreground_match_cut`, observations must be on exactly the final outgoing frame and first incoming frame. Euclidean anchor displacement is divided by frame width, and a displacement **strictly greater than 10%** is flagged. This warning threshold does not relax the existing exact handoff-state validator, continuity rules or visual-review requirements. A smaller unexplained reset can still be unacceptable.

The focused triage suite passed **28 tests** in the isolated Section 15 draft, including exact-threshold behavior, vertical displacement, missing observations, invisible/handle-only motion, stationary samples, stale hashes, incorrect frame pixels and native H.264-to-PNG verification. The integrating change runs the complete regression suite separately; this packet does not stand in for that result.

## Actual final-film measurements

Both movies are 1920 × 1080, 24 fps and 349 frames. Each Section 15 scan completed a full sequential decode of all 349 frames, checked all 349 timestamps and square-pixel geometry, and matched **seven complete native PNGs** against the encoded movie: five passing samples at frames 113–117 and the match-cut endpoints at 233 and 234.

| Finding | Tier A | Tier B |
| --- | --- | --- |
| Decoded frames and checked timestamps | 349 / 349 | 349 / 349 |
| Native transition PNGs verified against decoded pixels | 7 | 7 |
| B04 final boundary, half-open frame interval | [112, 118) | [112, 118) |
| B04 observed visible motion overlap | [113, 118), five frames | [113, 118), five frames |
| B04 displacement between observed trim positions | 1,410.5 px | 1,410.5 px |
| B08 anchor displacement estimate | 0.01225 px | 0.05521 px |
| B08 warning threshold | Greater than 192 px | Greater than 192 px |
| New passing or match-cut warnings | None | None |
| Retained existing warnings | 12 near-flat-area + 12 text-contrast | 12 near-flat-area + 12 text-contrast |
| Overall quality pass | `null` | `null` |

The passing anchor is the centre of the visually identified narrow bright gold jamb trim at native row 50. It moves through x = 107.5, 461.0, 813.0, 1165.5 and 1518.0 on frames 113–117. Only the observed interval 113–118 inclusive is declared; no unseen handle movement is asserted.

For Tier A, the match anchor is the gold plaque on the lower-right portion of the ivory ring-bound record. The measured centres are [1454.212380, 725.419691] and [1454.215676, 725.407891]. For Tier B, the anchor is the blue circular seal on the folded-corner record: [1545.735070, 861.774638] and [1545.739248, 861.719587]. These are colour-area centroid estimates inside manually identified regions of the actual final PNGs. Their small fractional differences do not imply subpixel perceptual accuracy. No planned handoff coordinates were substituted for observations.

The exact movie hashes are:

| Tier | SHA-256 |
| --- | --- |
| A | `8b8e849d74b9cd855cb2d507f196607f61dce683cbe71c18bd2f9a7a99949b1f` |
| B | `c7b1706c6367bfae080a95f6e735f4dbf62dccb7b25de5266e1895b59901ca74` |

See the unchanged [Tier A triage report](tier-a-section15-triage.json), [Tier B triage report](tier-b-section15-triage.json) and [verification summary](section15-final-verification.json). Their sidecar directories retain decode timestamps, per-frame metrics, commands, tool version, probe output and the original manifest/annotation snapshots.

## Attributed visual review and its limits

The assistant reviewer `/root/section15_design` inspected all twelve requested native frames per tier: B04 frames 111–118 and B08 frames 232–235. The [Tier A boundary record](tier-a-section15-boundary-review.json) and [Tier B boundary record](tier-b-section15-boundary-review.json) preserve every inspected frame's hash and literal edge, copy and continuity observations. All twelve PNGs per tier are retained here; seven are additionally bound to the automated transition measurements.

Both boundary decisions are `pass` in the explicit **sampled_frames** scope for each tier. At B04, the incoming jamb visibly travels rightward, the workshop remains established at frame 118, and no blank edge flash is visible. The words “seven desks” fade intact before the passing edge; “workshop” appears intact afterwards. At B08, the record remains visibly stable while complete “replaced” copy changes to complete “shared record” copy. No duplicate record or visibly displaced anchor appears in the inspected window.

The gold passing edge has visible stepped translucent shoulders from sparse temporal sampling. This remains a disclosed limitation. The reviewer did not perform continuous real-time playback or listen to the soundtrack. Neither the visual decisions nor the absence of new transition warnings establishes an overall aesthetic pass. The 24 pre-existing warnings per movie remain in the reports for contextual review.

## The remaining production lessons

| Lesson | Retained or added behavior |
| --- | --- |
| Missing `ffprobe` | Preserve native-tool resolution and the existing PCM timing and explicit-native-FFmpeg evidence fallbacks. The final scans in this packet used available `ffprobe`; they are not evidence of a no-ffprobe run. Fallback behavior is covered by the tool tests. |
| No Pillow in Blender Python | Generate Pillow/NumPy textures with system Python before rendering. Blender loads prepared assets and does not install those packages during a render. The new transition checks execute in system Python and do not add imports to Blender scripts. |
| Hero moves out of the light | Track/attach the key light to the hero, or inspect each shot's lighting style frames at relevant moved positions. Include start, greatest excursion and settlement when coverage changes. A light left at the original scene origin is insufficient. |
| Glowing fill emitter in frame | Keep sources outside the camera frustum throughout camera travel; use off-camera area lights where point lights in volume would form distracting blobs. Inspect the whole frame, including hotspots and lost silhouette. A named area light alone is not a visual pass. |
| Synthetic voice and simple procedural audio | Disclose the actual voice, music and SFX sources. Correct timing, cue density and loudness do not establish a convincing performance or rich sound. Listening stays unverified when it has not occurred; a supplied human read or rights-cleared local audio is the improvement route. No hosted generation service is introduced. |

## Preservation and reproduction

`section15-artifacts.json` inventories only this packet's copied files, with their SHA-256 hashes, sizes and original paths. The helper verifies the movies and the original `annotations.json`, `triage.json`, `report.json` and `self-score.json` hashes before and after packaging. It refuses an existing destination. The Section 14 manifest is not rewritten.

The reports retain their original absolute provenance paths and exact bytes. The Section 15 annotations and all dependencies used by their triage checks are copied with their relative directory structure. The complete original extraction index is retained as provenance, but this packet contains only the twelve boundary PNGs per tier rather than every frame referenced by that larger index. Movies and source shot ledgers remain in the Section 14 packet beside this directory.

To rerun a scan from the repository root after applying Section 15, use a new output path:

```bash
python skills/direct-mental-world-motion/scripts/quality_triage.py \
  examples/documentary-grade-demo/acceptance/tier-a/film.mp4 \
  examples/documentary-grade-demo/acceptance/tier-a/shot-ledger.json \
  --annotations examples/documentary-grade-demo/acceptance/section15/tier-a/review/section15-annotations.json \
  --output /tmp/tier-a-section15-rerun.json
```

Use the corresponding `tier-b` paths for Tier B. Measurement and annotation-binding helpers are preserved under `review-tools/`; they document how the existing observations were measured and bound, and do not replace the required visual identification of a feature.
