# Northvale revision 2: completed render and native-frame review

**The Northvale revision-2 render is complete, and its technical and sampled-native-frame checks pass. Documentary Grade acceptance remains `not_accepted`.** Writing is the only scored rubric category; the other eight remain unverified. The final Voltcrate revision-2 result is still pending.

This is an incremental result for `examples/documentary-demo`. The craft requirement stays fixed across companies; `look_profile.json` supplies the selected brand's colour, typography, texture, motion and sound choices. This result uses the Northvale kit. Aster Relay is an explicitly fictional demonstration story, separate from the creator brand.

## Completed work and measured result

| Item | Observed result |
|---|---|
| Pipeline | All 15 stages complete, including final encode, extraction and packaging |
| Film | 60.1667 seconds; 1920×1080; 24 fps; 1,444 picture frames |
| Story structure | 50 shots |
| Sequential decode | Complete video and audio decode passed |
| Native review | All 689 selected native PNGs inspected; 50 shot records and 49 complete boundary windows |
| Unchanged offline binder | Exit 0; final design validation `valid` |
| Final encoded AAC loudness | −14.0 LUFS integrated; 1.4 LU loudness range; −2.7 dBTP |
| Repository regressions | 849 tests/checks plus 2 metadata validations passed |
| Overall acceptance | `not_accepted`; full perceptual review remains incomplete |

The duration is rounded to four decimal places; the exact picture duration is 1,444/24 seconds. Loudness was measured using FFmpeg `ebur128` with true-peak reporting at 0.1 dB resolution. Its passing result establishes the measured level of the final encoded audio, not the quality of the sound design or spoken delivery.

Four explicit review files supplied the native observations. Their records were merged without changing any decision, reviewer or literal observation, then passed through the existing binder under network denial. The binder covers the complete extraction selection and its selected boundary windows. It retains `visual_quality: not_certified`, with continuous playback and listening unverified. The 689 inspected images are selected stills from a 1,444-frame film; they are not a claim that the whole film was watched in motion.

## What the images establish—and what remains unresolved

The inspected native images show the stronger woven background, protected complete type and object transfers resolving into coherent endpoint compositions. They also retain material limitations: several transition middles have broad blur or translucent overlap, copy and its backing change abruptly, large props retain flat or faceted surfaces, and sparse arrangements recur. These observations are preserved rather than converted into an automatic craft score.

Several apparent missing-letter impressions in the full-frame image display were investigated with exact source crops. The enlarged crops showed intact strokes, so those impressions were explicitly retracted. The detailed evidence keeps both the initial observations and the corrections.

The still review does not settle whether the morphs feel smooth at normal speed, whether the edit has the right rhythm, or whether the narration and mix work when heard. No qualifying complete playback or audible review has yet been recorded for this revised film.

## Current self-score

| Category | Score | Evidence status |
|---|---:|---|
| Layering/depth | Unverified | No final numerical score |
| Camera | Unverified | No final numerical score |
| Finishing | Unverified | No final numerical score |
| Typography | Unverified | No final numerical score |
| Editing rhythm | Unverified | Normal-speed review incomplete |
| Sound design | Unverified | Audible review incomplete |
| Voice | Unverified | Audible performance review incomplete |
| Writing | **4/5** | Complete fictional script and provenance read |
| Brand fit | Unverified | No final numerical score |

The writing score covers the documented fictional narrative: the promise, growth, misleading metric, disruption and operational response form a causal sequence. It does not score spoken cadence, voice quality or historical accuracy about a real company. In `results.json`, each of the eight unverified categories is explicitly `null`. No all-categories-at-least-four result is claimed.

## Revisions and regression evidence

| Boundary | Commit |
|---|---|
| Rendering implementation | `dc702fb9080c4e28ff9661ca362593e67e2f28bc` |
| Tested revision | `da9fa1dd56b7a5d8d7aad8a70f9c0b176b6eac22` |
| Published regression report | `fa44e70076e26a6d71cf8c529811e703d66a17af` |

The tested revision changes two test fixtures after the rendering implementation; it does not change production runtime bytes. The complete matrix passed 706 unit tests and 143 custom checks, plus two metadata validations, with no skips, failures or errors. All 175 tracked source files remained unchanged during that run. Original failing evidence and the explanations for the test repairs remain preserved.

See the existing [revision-2 regression results](../../../../validation/documentary-integration/acceptance-followup/revision2/results.json) and [regression notes](../../../../validation/documentary-integration/acceptance-followup/revision2/README.md). These are implementation checks; they do not substitute for visual playback, listening or an independent workstation reproduction.

## Remaining acceptance work

Complete the actual whole-film visual and audible review, score the eight outstanding categories using appropriate evidence, and address any confirmed deficiency. Complete Voltcrate's final revision-2 render and independent review before refreshing the final dual-brand comparison and delivery. The recorded acceptance status stays `not_accepted` until the required evidence and quality standard are satisfied.

This directory contains a portable aggregate. Detailed source-bound observations and execution records are retained separately; private workspace locations, private file identifiers and movie/source hash inventories are intentionally absent here.
