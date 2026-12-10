# Tier A picture review and staging corrections

**10 December 2026 · Both brands sampled · Whole-film approval remains open**

The recovered Northvale master and the new two-brand proofs are different revisions. The old movie shows why the staging changed. The new sheets show the revised compositions. Frame numbers below are zero-based within the named revision.

## Current composition proofs

| Brand | Contact sheet | Plate, edge and frame hashes |
| --- | --- | --- |
| Northvale | [18 frames](northvale.jpg) | [Northvale record](northvale.json) |
| Voltcrate | [18 frames](voltcrate.jpg) | [Voltcrate record](voltcrate.json) |

I ran the local Cycles worker in Blender 4.3.2 on this host for both brand profiles. It produced six editable dioramas and six transparent 1200 × 550 renders. Each used 24 samples and two CPU threads. The first Northvale attempt hit the 45-second worker timeout under load. The checkpoint let the following attempt verify the completed depot and bridge and retry the desk. After adjusting the stamp and nearby positions, I rebuilt all six with the final launcher. Both 1,444-frame scenes passed timeline, shot-design and choreography validation for 50 shots and 49 boundaries. The structural checker covers 1,225 declared pairings per brand. The visual review covered the selected frames below.

[The Tier A stage](../../../../examples/documentary-demo/tier_a.py) now places each of the sixteen background appearances separately. Its distance treatment mixes the lit faces with the profile base colour using the profile's shadow strength. It keeps each alpha value, including solid faces, cast shadows and fine edges. The original PNG and editable model remain available. The two stamps get a paper-coloured edge underneath the original image at the same depth and on the same keyframes. The source art, camera, information, reading windows and cuts stay unchanged.

I rendered 36 individual 1920 × 1080 PNGs and inspected both contact sheets. I also opened Northvale 847 and 946 and Voltcrate 946 at full size. Each sheet includes the sixteen shots with added environments plus S30 and S35, where the original drawings now stand alone.

| Frames | What changed in the new samples |
| --- | --- |
| 51, 272, 355, 487, 535, 1309 | The small depot sits beside the route, above the bicycles or below the shelf. At 487 the roof and handlebars separate cleanly. At 1309 the lower right depot corner is still close to a handlebar. |
| 332, 644, 731, 946, 1261 | The desk sits clear of the handoff, chart, stamp and balance. The paper edge distinguishes the dark stamp handle from the stock at 946 while the counter remains readable. |
| 774, 916, 1091, 1120, 1235 | A small crossing relates the second ledger page, the late parcel, the hidden liability, the letter and the published warning to the same event. Its repeated angle still reads as a reused model. |
| 847 and 974 | The single crossed-out span reads clearly against the river. The dispatcher has one enlarged open ledger behind the group. Both scenes retain the original props without a second drawing passing through them. |

The desk and depot read as miniature models, particularly against Voltcrate's bright magenta. How often the repeated cues draw attention during playback remains untested. No updated film was encoded in this check. The stills cannot settle motion, timing through the cuts, listening quality or independent workstation execution.

## Recovered Northvale master

The [recovery record](recovery.json) covers **382 of 382** PNGs and 531,885,322 matching bytes. I checked the master and [index](../../../../examples/documentary-demo/completion/northvale-tier-a/native-index.json) against the [original spot review](../../../../examples/documentary-demo/completion/northvale-tier-a/native-spot-review.json). FFmpeg decoded all 1,444 frames at 24 fps on each of three passes. Every selected frame matched its presentation timestamp, dimensions, file size and SHA-256. The selected set equals the union of all 50 shots' indexed states and every frame in the 49 boundary windows.

I reviewed the complete selection at reduced size on 20 sheets. I opened seven individual 1920 × 1080 images at full size in this review. They cover frames 39, 260, 323, 347, 725, 831 and 965. The earlier twelve-image spot review is separate. The other selected PNGs still need full-size inspection.

| Old master | Observation |
| --- | --- |
| Opening and handoff | At 34–36 two parcels overlap during the dissolve. By 39 the barcode, title and disclosure read clearly. At 260 the three bicycles overlap in front of the market. At 323 two hands pass a parcel over a ticket. At 347 the word SPEED covers part of the bicycles while the watch clears the right edge. |
| Inventory and growth | The shelf, district count and chart establish growth from one district to twelve. The [disclosure recheck](../../../../examples/documentary-demo/completion/northvale-tier-a/native-spot-review-amendment.json) confirms the complete line at 389. The earlier missing-letter finding was withdrawn. |
| Closure and discovery | The dark handle lacks contrast at 725 and again beside the completion count. At [831](../../../../examples/documentary-demo/completion/northvale-tier-a/frames/frame_000831.png) two different crossing designs intersect. At 965 the smaller desk and page lines compete with the ledger behind the dispatcher. These findings motivated the staging changes above. |
| Repair and ending | At 1138–1140 the incoming REPAIR title overlaps a fading seal. It resolves by 1142. A warning leads to the zero balance, then the closing letter and MAKE PROBLEMS VISIBLE. |

A fresh FFmpeg EBU R128 measurement of that master reproduced the [original meter reading](../../../../examples/documentary-demo/completion/northvale-tier-a/loudness.json) of −14.0 LUFS integrated, 1.4 LU range and −2.7 dBTP. The [machine triage](../../../../examples/documentary-demo/completion/northvale-tier-a/pipeline-triage.json) and [unscored categories](../../../../examples/documentary-demo/completion/northvale-tier-a/pipeline-self-score.json) retain their original status. No end-to-end viewing or listening sign-off is recorded here.

## Reproduce

Run these commands from the repository root. Set the movie path to the original Northvale Tier A delivery. For proofs, use the artwork folder containing the attached scene and plates from the [optional local Tier A route](../../../../examples/documentary-demo/README.md#optional-tier-a-with-original-local-blender-plates). Each output folder must be new.

```sh
CHECK=validation/documentary-integration/grade-closeout/tier-a
python "$CHECK/recover_native.py" "$MOVIE" /tmp/northvale-recovery --batch 165
ffmpeg -nostdin -nostats -hide_banner -threads 1 -i "$MOVIE" -map 0:a:0 -af ebur128=peak=true -vn -f null -
python "$CHECK/inspect_plates.py" "$ART" /tmp/tier-a-proof --scale 1
python -B -m unittest discover -s skills/direct-mental-world-motion/tests -p 'test_documentary_tier_a.py'
```

The recovery command rejects a different movie and checks the exact historical PNG bytes. A different FFmpeg or compression build can write different bytes for equivalent pixels. Use the version in the recovery record when reproducing the check. Add `--keep` to retain the original index and all native PNGs. The index still contains historical paths to the production ledger and contact sheets. The recovery tool restores the frame files only.

The proof command renders shot midpoints as PNGs, makes a labelled JPEG and records the digest of each uncompressed pixel buffer. The checked-in JPEGs and JSON files use the brand name in place of `samples`. The fifteen Tier A regression tests passed, including checks for preserved alpha, projected positions, conflicting subjects and stamp tracking.

The repository images are compact previews. Each JSON records the SHA-256 of its preview, the original sheet and the uncompressed frame pixels.
