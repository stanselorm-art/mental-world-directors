# Independent final export audit

**Byte and evidence linkage verification passed. Both films remain below target or unverified for Documentary Grade acceptance.**

| Export | ZIP parts | Decompressed members hashed | Uncompressed bytes | Supplemental records | Final design gate |
| --- | ---: | ---: | ---: | ---: | --- |
| Northvale | 7 | 770 | 980,183,746 | 74 | invalid |
| Voltcrate | 8 | 771 | 1,235,438,348 | 75 | invalid |

All 1,541 members in 15 ordinary ZIP parts were decompressed and checked against their recorded SHA-256 and size. Movie, state, archive, extra-evidence, proof, portable scene and rubric evidence links matched. Every ZIP stayed below its recorded 200 MiB cap; archive names were safe and unique. Twenty-two small repository proof copies also matched the reviewed/exported sources. These are delivery integrity checks, not additional software unit tests.

## Retained findings

- Northvale retains the S22 held-chart defect.
- Voltcrate retains S04 and S22 shot failures and B03 and B21 boundary failures.
- Both rubrics give Layering/depth and Typography 3/5, sampled Finishing, Writing and visual Brand fit 4/5, and Camera, Editing rhythm, Sound design and Voice null.
- Each native review inventory preserves 382 selected frames covering all 50 shots and 49 boundaries. The supplied review does not represent continuous playback or listening.

## Delivery labels

The unchanged original pipeline rubric is at `proofs/self-score.json`. The later actual review is `reviewed-self-score.json` and is also preserved in verified supplemental evidence. Present the later review as the final self-score; keep the earlier file as an audit snapshot.

The exporter itself retained original caches at export time. A separate `cache-removal.json` receipt then records removal of reproducible render/sequence PNGs after export verification. Include that receipt with final delivery. The original state and its absolute paths remain audit records; use the separately hashed portable scene in a fresh output directory for editing/rendering.

## Source and review scope

The recorded production commit `f05e9ec84ec1437aad3bfc766d569527e9af4fbb` maps to published commit `59c6db157b954a807daf07f281ef916bb8488734` with the identical recorded tree `75e42844e1d3226826d8089ccb18ed697768f3a9`. This audit checked the saved binding and byte hashes, without making a new Git or server query.

No source files or original project files were modified by this audit. No new visual, playback or listening claim was made. Earlier actual visual/audio-provenance observations remain in their separately hashed journals and reports. Windows execution, independent local-machine Tier A validation, Library availability and GitHub publication were not independently observed here.

## Exact movie hashes

- **Northvale:** `ef093c3e6c49876938499369f2476d5a12de7920c73bd648add5837fd1dac373`
- **Voltcrate:** `394f0bb1768dba80a644bb4401a7a61466e8d36476c8b7fb3f8b36c25c80454a`

The JSON audit gives exact paths, hashes, supporting receipt identities and full check scope.
