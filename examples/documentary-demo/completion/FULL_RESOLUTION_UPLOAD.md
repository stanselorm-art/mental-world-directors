# Full-resolution evidence publication

This change restores **55 exact original files totalling 67,464,100 bytes** to the
repository: **54 of the 57 historical external records**, plus the full
1920 × 4256 comparison JPEG. Three original combined execution reports remain
unavailable. The 55 recovered records represent 54 unique Git objects and contain
34 PNGs, 20 JSON files and one JPEG. The canonical comparison JSON is an additional
exact copy of the original extraction sidecar; it is outside that 55-record total.

This is a publication change. It does not rerender or alter the films, images,
review observations, scores, sound measurements, runtime or licences. The saved
movies, audio and complete project/native-review archives remain separate
deliverables; this change does not upload the entire approximately 3 GB delivery
collection to Git.

## Exact files and preserved history

[full-resolution-publication.json](full-resolution-publication.json) is the
current inventory. Each recovered path has its byte count, SHA-256, Git blob
SHA-1, image dimensions where applicable and recorded standalone/archive-member
provenance. Source candidates were accepted by exact size and SHA-256, then copied
without transformation and reread. Archive sources are external delivery files;
the portable verifier checks their recorded identity, not a fresh archive download.

The full-resolution images include 30 native 1920 × 1080 frames, two 1280 × 720
thumbnails, two 1080 × 1350 flyers and the 1920 × 4256 comparison. Both existing
1800 × 3043 brand boards remain byte-identical at their published paths.

The previous canonical comparison JPEG and its preview-wrapper JSON are preserved
exactly under [compact-publication/](compact-publication/). All other historical
JSON inventories and reports retain their original bytes. Their old canonical
preview references describe the earlier publication state; the current manifest
resolves those references to the preserved copies. The other 34 reduced previews
remain at their original paths.

The canonical [comparison JSON](../brand_comparison.json) is byte-identical to
[comparison-extraction-full.json](comparison-extraction-full.json). Its `left/`
and `right/` paths describe the original extraction directory. The current
manifest maps all 14 entries to `completion/northvale/frames/` and
`completion/voltcrate/frames/`, without rewriting that source record. The original
absolute paths inside other evidence remain production provenance.

## Three original aggregate reports remain unavailable

No replacement or reconstructed aggregate was written at these paths. The current
manifest retains the exact original hashes and byte counts:

| Path under `completion/` | Bytes | Required SHA-256 |
| --- | ---: | --- |
| `northvale/offline-execution.json` | 77,553 | `2991cc63de3b40d4d438e6862c00f426d7a1342d315d41febeed53468b655742` |
| `voltcrate/offline-execution.json` | 93,106 | `5ed54134cb0ce5fde0d95efc93ac3b798f90028a85343ffc8a152bd444b3997e` |
| `northvale-tier-a/offline-execution.json` | 95,168 | `60e0122a331b7e43957081eade7ea6ae65ad1c3918637e3424fa5a57b199e92a` |

The recovery checked the saved delivery inventories, 1,405 tracked baseline files
and 1,544 members in eight restored ZIP archives. The three aggregates were absent
from those sources. This does not claim they can never be recovered from another
saved source.

Authentic individual execution receipts remain in the delivered review supplements
with different coverage: **Northvale has 28** (passes 01–26, review-deliver and
review-export); **Voltcrate has one** (pass 32); **Northvale Tier A has 30** (passes
01–29 and review-deliver), plus separate pause/recovery records. Their hashes,
original statuses and coverage are recorded in the current manifest. These
individual receipts are not substitutes for the missing combined reports.

## Local verification

The reproducible local check is:

```bash
python examples/documentary-demo/completion/verify_full_resolution_publication.py \
  --output examples/documentary-demo/completion/full-resolution-publication-checks.json
```

Run it from a Git checkout containing baseline commit
`6a6f359cb219cb28806d42c20da22cf58bfb7da4`, using Python and the existing Pillow
dependency. It performs no network request. The recorded
[JSON results](full-resolution-publication-checks.json) and
[stdout](full-resolution-publication-checks.stdout.log) cover exact target-set
reconciliation, all recovered hashes and image dimensions, the original sidecar
and relocation mappings, all 62 historical exact copies, all 35 preserved
previews, both boards and all 167 frozen source files. The only added Python file
is this publication verifier; it is separate from those 167 historical entries.
The [complete changed-file list](full-resolution-changed-files.txt) contains
67 paths and is checked against the prepared Git tree.

These are new local integrity checks. The historical **803 tests/checks plus two
metadata validations were not rerun** by this publication verifier. Its results
do not attest remote GitHub tree availability; remote commit verification belongs
to the publication receipt. No new visual review, continuous playback or listening
was performed. The existing below-target and unverified craft scores remain
unchanged.
