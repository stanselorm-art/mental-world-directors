# Historical Documentary Grade acceptance — baseline 59c6db1

**Historical evidence. For the completed correction run, see [the current completion report](../completion/COMPLETION.md).**

This page keeps the original baseline media and findings. The later completion packet uses explicitly labelled JPEG navigation previews for its current films and lists its separately delivered full-resolution records in [external-evidence.json](../completion/external-evidence.json). Those new previews do not replace the historical native files linked below or change the scope of the earlier inspection.

**At this baseline, the implementation was complete and the Documentary Grade output target was NOT MET.** Both brand versions finished the real offline pipeline and technical delivery checks. Actual native-frame review preserves unresolved typography failures, geometric nonphotographic imagery and repeated composition patterns. Neither film is an overall craft pass, and neither invalid final gate has been weakened.

This preserves the original baseline evidence supplement for the `documentary-integration` branch. It does not merge the branch or republish either installed skill. Full movies, stems, editable projects and native-review archives are delivered externally; no MP4 or media ZIP belongs in this repository evidence folder.

## What actually executed

Both versions use the same original fictional Aster Relay story, **171 words**, identical stock local synthetic narration and fifty editorial windows. The narration source lasts 60.13 seconds; the delivered picture covers **1,444 frames at 24 fps, 1920 × 1080, or 60.1666667 seconds**. Northvale uses a 100 BPM composition grid; Voltcrate uses 140 BPM. The fixed craft requirements share one pipeline, while each profile supplies its palette, fonts, materials, grade, motion and sound settings.

Each fresh project completed all fifteen pipeline stages under inherited Linux network denial in the existing sandbox. Parent/child socket-denial probes and execution receipts are preserved in [Northvale](northvale/offline-execution.json) and [Voltcrate](voltcrate/offline-execution.json). The runs use original procedural drawings, bundled licensed fonts, retained CC0 sounds and procedural audio. They acquire no user assets, hosted generation, accounts, credentials, servers or paid services during execution. Upstream scope and licences remain authoritative in [SOURCE_NOTES.md](../../../SOURCE_NOTES.md).

| Actual output | Northvale | Voltcrate |
| --- | --- | --- |
| Encoded movie SHA-256 | `ef093c3e6c49876938499369f2476d5a12de7920c73bd648add5837fd1dac373` | `394f0bb1768dba80a644bb4401a7a61466e8d36476c8b7fb3f8b36c25c80454a` |
| Full video decode | 1,444 frames; 1920 × 1080; 24 fps | 1,444 frames; 1920 × 1080; 24 fps |
| Inspected selected native frames | 382 unique PNGs | 382 unique PNGs |
| Shot and complete boundary coverage | All 50 shots and all 49 windows | All 50 shots and all 49 windows |
| Final design gate | **Invalid: S22** | **Invalid: S04, S22, B03, B21** |
| Integrated loudness | −14.0 LUFS | −14.0 LUFS |
| Measured true peak | −2.7 dBTP | −2.8 dBTP |
| Loudness range | 1.4 LU | 1.4 LU |
| Processed stems | Four aligned 48 kHz stereo PCM24 stems | Four aligned 48 kHz stereo PCM24 stems |

Each stem has 2,888,000 samples and starts at sample zero. The actual premaster/master reconstruction reproduces the original PCM exactly. Voice PCM is identical between versions; music, SFX and ambience differ. These are numerical and provenance results, not a listening judgment. See the [independent audio audit](independent-audio-audit.md), its [complete records](independent-audio-audit.json), and the final-movie [Northvale loudness](northvale/loudness.json) and [Voltcrate loudness](voltcrate/loudness.json). Encoded-file details are in [Northvale encode](northvale/encode.json) and [Voltcrate encode](voltcrate/encode.json).

## Boards, comparison, native frames and packaging

The seven-pair [brand_comparison.jpg](historical-comparison/brand_comparison.jpg) and its [hash/PTS sidecar](historical-comparison/brand_comparison.json) compare exact matching frames, including the late end card. Reduced comparison sheets are navigation previews; native frame files retain 1920 × 1080 pixels.

| Evidence | Northvale | Voltcrate |
| --- | --- | --- |
| Brand board | [Board](northvale/brand_board.png) | [Board](voltcrate/brand_board.png) |
| Profile snapshot | [Profile](northvale/look_profile.json) | [Profile](voltcrate/look_profile.json) |
| Seven native samples | [Opening](northvale/frames/frame_000020.png), [title](northvale/frames/frame_000204.png), [chapter](northvale/frames/frame_000240.png), [chart](northvale/frames/frame_000638.png), [crisis](northvale/frames/frame_000810.png), [later sequence](northvale/frames/frame_001000.png), [end card](northvale/frames/frame_001427.png) | [Opening](voltcrate/frames/frame_000020.png), [title](voltcrate/frames/frame_000204.png), [chapter](voltcrate/frames/frame_000240.png), [chart](voltcrate/frames/frame_000638.png), [crisis](voltcrate/frames/frame_000810.png), [later sequence](voltcrate/frames/frame_001000.png), [end card](voltcrate/frames/frame_001427.png) |
| Selected thumbnail | [1280 × 720](northvale/thumbnail.png), [168 × 94](northvale/thumbnail-168x94.png) | [1280 × 720](voltcrate/thumbnail.png), [168 × 94](voltcrate/thumbnail-168x94.png) |
| Three thumbnail propositions | [Concepts](northvale/thumbnail-concepts.jpg), [small previews](northvale/thumbnail-concepts-168x94.png) | [Concepts](voltcrate/thumbnail-concepts.jpg), [small previews](voltcrate/thumbnail-concepts-168x94.png) |
| 4:5 flyer | [1080 × 1350](northvale/flyer.png) | [1080 × 1350](voltcrate/flyer.png) |
| Packaging checks | [Report](northvale/packaging-report.json) | [Report](voltcrate/packaging-report.json) |
| Full composition overview | [Fifty shots](northvale/composition-overview.jpg) | [Fifty shots](voltcrate/composition-overview.jpg) |

The profile snapshots are inspection records; their bundled fonts, logo, grade and notices are retained in the external editable packages. An isolated JSON snapshot is not a standalone runtime bundle. The thumbnail and flyer share the same profile and exact font assets, with actual small-preview/glyph checks and separate manual inspection. Those packaging checks do not certify the film's typography.

## Actual defects and corrective actions

**Northvale S22:** frame 631 shows vertically separated translucent `12` labels while the 2021 chart bar grows. The coverage-chart read hold is `[630,687)`, so this is held-copy ghosting. Frame 630 is clear in this version. The [unaltered native frame](northvale/defects/native-frame-000631.png), [copy manifest](northvale/defects/manifest.json) and [explicit review amendment](northvale/defects/chart-read-hold-recheck.json) preserve the observed failure and the correction of the earlier mistaken hold interpretation.

**Voltcrate S04/B03:** frame 103 is already inside the headline read hold `[103,124)`. THE and PROMISE are present, but gray glyphs on averaged olive/acid blocks have weak contrast. Two manually located 5 × 5 native-pixel samples measure 2.8224:1 and 2.6592:1. These spot samples corroborate the actual visible weakness; they do not claim exhaustive glyph recognition. [Native frame 103](voltcrate/defects/native-frame-000103.png) and its [unscaled headline crop](voltcrate/defects/native-crop-000103.png) preserve the evidence.

**Voltcrate S22/B21:** frames 630–631 show multiple vertical positions of `12` inside the same `[630,687)` chart hold. [Native frame 630](voltcrate/defects/native-frame-000630.png) and [native frame 631](voltcrate/defects/native-frame-000631.png) retain the exact encoded-image evidence. The [detailed proof](voltcrate/defects/README.md) and [hash manifest](voltcrate/defects/evidence.json) include clean settled comparisons, crop coordinates and corrective actions.

The chart/value movement must settle before the reading hold, including shutter sampling, or its value label must remain fixed while the bar moves. The highlight handoff must preserve actual composited glyph contrast during the hold. Re-render and inspect the affected first-held and adjacent frames before claiming acceptance. No final-review decision was converted to a pass. The later B22 chart carry remains readable in the inspected native window; that success does not erase these hold-start failures.

All actual observations are retained in [Northvale notes](northvale/native-review.json) and [Voltcrate notes](voltcrate/native-review.json). The unchanged final validator reports [Northvale invalid](northvale/final-design-validation.json) and [Voltcrate invalid](voltcrate/final-design-validation.json). Their bound [Northvale ledger](northvale/reviewed-shot-ledger.json) and [Voltcrate ledger](voltcrate/reviewed-shot-ledger.json) link the movie, sources, native images and explicit reviewer decisions. The [root inspection journal](root-inspection-journal.json) records additional actual viewing and its limits.

## Reviewed self-score

The minimum target is 4/5 in every category. **Both films fall below it.**

| Category | Northvale | Voltcrate |
| --- | --- | --- |
| Layering/depth | 3 | 3 |
| Camera | Unverified / null | Unverified / null |
| Finishing | 4 | 4 |
| Typography | 3 | 3 |
| Editing rhythm | Unverified / null | Unverified / null |
| Sound design | Unverified / null | Unverified / null |
| Voice | Unverified / null | Unverified / null |
| Writing | 4 | 4 |
| Brand fit | 4 | 4 |

The [Northvale rubric](northvale/SELF_SCORE.md) and [Voltcrate rubric](voltcrate/SELF_SCORE.md) explain each score, observation and next corrective action; their [Northvale JSON](northvale/self-score.json) and [Voltcrate JSON](voltcrate/self-score.json) bind exact movie hashes. The original exported pipeline rubric, whose uninspected categories were all null, remains preserved. This later reviewed self-score is the authoritative supplement for the reviewed scope, not a replacement of the original audit history.

The props remain geometric illustrations on simulated paper, with repeated left-information/right-hero/two-print arrangements. This does not attain the brief's photographic cutout richness or sufficient compositional variety. No reviewer experienced normal-speed continuous playback or heard the audio. Sampled frames cannot establish camera smoothness or editing rhythm; loudness and waveform hashes cannot establish narration performance or sound craft.

## Code verification and production identity

The final regression matrix records **765 passing tests/checks plus two skill metadata validations**, with no skipped tests. See the [matrix summary](../../../validation/documentary-integration/section-5-final/README.md) and [exact commands/log hashes](../../../validation/documentary-integration/section-5-final/summary.json).

The separate [source-freeze audit](source-freeze-and-test-evidence-audit.md) and [per-file records](source-freeze-and-test-evidence-audit.json) verify all 160 tracked Python/Node/schema sources, all 67 frozen production inputs, and 74 stage-bound repository sources per project against the tested commit. All 20 preserved stdout/stderr files retain their recorded hashes. The local production commit and published/tested `59c6db157b954a807daf07f281ef916bb8488734` share the exact tree recorded in [production-freeze.json](production-freeze.json) and [source-publication.json](source-publication.json). Passing tests do not override the native output failures.

## Delivery, reproducibility and remaining limits

Full movies and partitioned archives are external deliverables, with actual member hashes and archive readback checks. The [independent final export audit](independent-final-export-audit.md) and its [detailed audit record](independent-final-export-audit.json) record the completed delivery verification. They include four stems, generated editable scene/props, profile assets/notices, editable packaging and all native review evidence. This repository contains the source and compact review packet, not those media archives.

After verified export, reproducible picture and representative-sequence caches were removed to make room for delivery. [Northvale](northvale/cache-removal.json) and [Voltcrate](voltcrate/cache-removal.json) receipts preserve that operation. The unchanged original project state is now an audit snapshot and **cannot resume** with those caches absent. The separately labelled portable scene can render afresh with the matching repository/runtime and bundled inputs; path relocation does not turn the original state into a resumable project.

This acceptance covers fresh 1080p projects on the existing sandbox's native Tier B compositor. It does not qualify a new independent Tier A workstation, an optional framework route, long-form films, 4K rendering, human listening, or normal-speed playback. Earlier upgrade evidence remains separate. No merge or installed-skill republish is part of these results. Further visual corrections and the unverified reviews are required before an overall Documentary Grade claim.
