# Restore the retained acceptance movies

Both original 1080p MP4 files are retained as ordered binary parts. Each movie has seven parts: six parts of 8 MiB and one shorter final part. The parts are an exact byte split of the already reviewed files. There is no transcoding, new render, soundtrack change or new artistic claim.

The tracked transport parts are capped at 8 MiB. The restore format also rejects any part at or above its broader 24 MiB safety ceiling; that ceiling does not change this packet's 8 MiB part size.

## Restore the movies

From the repository root, run:

```bash
python acceptance-packaging/restore_films.py
```

Python 3 and its standard library are sufficient. The command needs no network access, credentials, FFmpeg, Blender or additional package installation. To restore only one movie, add `--tier A` or `--tier B`.

| Tier | Restored path | Exact bytes | SHA-256 |
| --- | --- | ---: | --- |
| A | `examples/documentary-grade-demo/acceptance/tier-a/film.mp4` | 53,030,352 | `8b8e849d74b9cd855cb2d507f196607f61dce683cbe71c18bd2f9a7a99949b1f` |
| B | `examples/documentary-grade-demo/acceptance/tier-b/film.mp4` | 52,187,371 | `c7b1706c6367bfae080a95f6e735f4dbf62dccb7b25de5266e1895b59901ca74` |

[film-parts.json](film-parts.json) records each part's order, exact size, SHA-256 and Git blob ID. The complete MP4 paths are ignored generated outputs; the parts, manifest and restore helper are tracked. Run the command before opening a movie path or running the preserved extraction/triage commands.

## Verification and failure behavior

The helper validates the manifest, streams each part once, and checks both every part and the complete movie against the recorded size and SHA-256. It writes to a temporary file beside the destination and publishes only the fully verified file. Publication uses an atomic, nonoverwriting hard link, followed by temporary-file removal. The destination filesystem must support local hard links; unsupported publication fails without a partial movie or an overwrite.

A complete existing movie with the expected size and hash is skipped, including when its parts are no longer present. A corrupt, unrelated or symlink output is refused. Missing, truncated, oversized or changed parts fail restoration; a wrong whole-film hash also fails. Temporary output is removed after a normal failure. A concurrent output is accepted only if it has the expected bytes. These guarantees apply to each movie separately: a correctly restored Tier A file remains valid if Tier B subsequently fails.

The recorded [restore checks](validation/restore-checks.json) cover real split/restore round trips for both movies, repeated verified skips, and small fixtures for missing/corrupt parts, wrong final hashes, existing outputs and publication races. [The check script](check_restore.py) can be run with `python acceptance-packaging/check_restore.py`; it restores into temporary directories and leaves repository movie outputs unchanged.

## Original evidence stays unchanged

The original [Section 14 artifact manifest](../examples/documentary-grade-demo/acceptance/section14-artifacts.json) describes the **complete artifact set after restoration**. Its full-film entries have deliberately not been replaced with part entries. Once restored, the original file sizes and hashes still verify. The new part manifest is a separate transport inventory.

Existing frozen source files, reports, test logs and evidence manifests keep their original bytes. Their commit IDs identify the original local validation history, including Section 14 commit `beb97dd30be62182eb8fe1a79ec8dd35d1b263d6`; they are not claims that a packaging replacement commit has the same Git ID. The original branch and commits remain preserved. The [Section 14 preservation record](validation/section14-preservation.json) compares the replacement against that original tree and verifies every retained manifest artifact after restoring the movies.

The compact evidence packet's existing reproduction limits remain in force. Restoring the MP4s does not restore omitted editable Blender projects, prepared assets or all intermediate frames, and does not turn sampled-frame review or technical audio measurements into continuous playback or listening review.

## Section 15 provenance

The original final local validation commit is `72e88b2777373d5c1731a55003696f3f217a97f5`. The unchanged `section15-integration.json` still records its original Section 14 parent, `beb97dd30be62182eb8fe1a79ec8dd35d1b263d6`. Those are historical validation identifiers; replacement packaging commits have different IDs. The [Section 15 preservation record](validation/section15-preservation.json) verifies the original manifests and the unchanged 139-file regression-source aggregate. The existing 529 tests/checks plus two metadata validations remain the original recorded execution; the 11 restore checks are separate packaging verification.
