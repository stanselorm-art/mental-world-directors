# Documentary Grade engineering review, 10 December 2026

The 24 fps reference films are the unchanged [C2 deliveries](../../../examples/documentary-demo/acceptance-followup/c2-8f2b674/DOWNLOADS.md). Both run for 1,444 frames at 1920 × 1080. The 30 fps collage editions have separate identities. Each judgement below applies only to the identified bytes.

## What was actually played

I checked both recovered playback archives for CRC errors and ran each original offline review page in headless Chromium. The page hashed its own selected film, played it at normal rate to the end and exported playback telemetry. Every declaration remained unchecked and every score empty for that test. Browser volume and presentation timestamps establish that the media element progressed. They cannot show what a viewer saw or heard.

| Player run | Duration | Clock reached | Frames dropped in headless playback |
| --- | ---: | ---: | ---: |
| [Northvale](northvale-technical-playback.json) | 60.166667 s | 100% | 28 of 1,444 |
| [Voltcrate](voltcrate-technical-playback.json) | 60.166667 s | 100% | 22 of 1,444 |

The measured frame drops belong to this playback environment. Both files previously passed complete decode, and each retained independent audio report measured −14 LUFS. The technical records are intentionally separate from reviewer decisions. Replaying them cannot satisfy an actual viewer's review session.

## Current decisions

I revalidated [Northvale](northvale/acceptance.partial.json) using the original writing decision and recovered native and audio evidence. The [new Voltcrate inspection](voltcrate/README.md) considers the complete merged native findings. Both validators returned exit 1. Writing scores 4/5 and eight categories remain unverified. No automated process has filled those fields.

The [Tier A report](tier-a/README.md) covers recovery of all 382 selected frames, new Blender staging, keyline contrast, affected-shot proofs for both brands and the limitations of that sample. These code corrections affect new renders only.

## Complete a review

Open the extracted packet's local review page and select its original movie. Review the script, source notes and merged native findings. Watch and listen at normal speed, enter observations for all nine categories, export the decision and run the exact command in the packet's recovery handoff. The unchanged validator requires evidence for every category, full declared coverage, all applicable gates and scores of at least 4/5. Keep any correction and its new review under its own media hash.
