# Offline compositor example

This complete **18-second, 540-frame, 30 fps** scene uses fifteen separately authored procedural constructions. It requires Python, Pillow, NumPy and FFmpeg, with no user assets, network access or model. The native source is [scene.json](scene.json); [build_example.py](build_example.py) deterministically writes that JSON from its editable geometry and timing definitions.

The master is **1920 × 1080**. A quarter-size preview is **480 × 270**. The color system is an original fictional workshop study: deep blue `#192c35`, ochre `#d6a15f`, paper `#ece2d0` and a muted supporting teal. These are example choices, not replacements for an approved client brand engine record.

## Run

From the repository root:

```bash
python3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-preview --preview --chunk-frames 30 --encode
python3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-master --chunk-frames 30 --encode
```

On Windows, use `py -3` or the actual system Python path. Pass `--ffmpeg`/`--ffprobe` with native executable paths when necessary. FFprobe is optional; FFmpeg is required for the MP4. The renderer also supports `python3 -m compositor` when the skill's `scripts` directory is on `PYTHONPATH`.

To rebuild the editable scene after changing its geometry:

```bash
python3 skills/direct-mental-world-motion/scripts/compositor/examples/build_example.py
```

Use a new output directory after any scene, font, input or renderer change. Do not resume stale frames against a changed source.

## Checkpointed rendering

```bash
python3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-chunks --start 0 --end 180 --chunk-frames 30
python3 skills/direct-mental-world-motion/scripts/render_scene.py skills/direct-mental-world-motion/scripts/compositor/examples/scene.json --out outputs/compositor-chunks --start 180 --end 540 --chunk-frames 30 --resume --encode
```

Frame ranges are global and half-open. The final encode needs all 540 verified frames. `--time-limit-seconds 45` saves a resumable stop between Python frames and passes the remaining budget to encoding and verification subprocesses. It does not interrupt an individual Python frame or hard-limit initial hashing/checkpoint cleanup. A timed-out encode removes its temporary output and preserves verified PNG frames; resume the same immutable inputs with `--resume`. Keep preview and master outputs separate, with the same sampling and audio choices on resume.

Expected files are the frame PNG sequence, `checkpoint.json`, `finishing.json`, a render or preview manifest, and `film.mp4` when encoding completes. Encode/decode logs accompany the video. Final media is decoded to verify the full frame/PTS grid, size, square pixels, H.264 High, BT.709 and faststart, including when FFprobe is absent. A completed partial range is not a completed film; check total coverage, current input hashes and manifest status. Existing unrelated outputs are preserved rather than overwritten.

## Fifteen distinct constructions

Every shot lasts 36 frames. At 140 BPM, the unchanged approved timing rule gives fifteen shots for an 18-second demonstration duration. No narration was measured for this engine example; production timing must use a real narration master.

| Shot | Headline | Foreground construction and supporting mechanism |
|---|---|---|
| S01 | Hidden delay | Clock and hands above a workshop datum. |
| S02 | Seven desks | Folded note separated from seven staggered desks. |
| S03 | Crossed paths | Central crossing ring over opposing routes. |
| S04 | Missing note | Incomplete document above an offset archive stack. |
| S05 | Work stopped | Box and stop marker above conveyor rollers. |
| S06 | Look closer | Magnifying lens over document lines. |
| S07 | Shared record | Open two-page record above its support. |
| S08 | One source | Central hub and five receiving nodes. |
| S09 | Clear ownership | Ownership stamp above a paper receiving surface. |
| S10 | Direct route | Direct destination arrow against an indirect route. |
| S11 | Fewer steps | Compact staircase over the original longer sequence. |
| S12 | Better handoffs | Bridge spanning two separated supports. |
| S13 | Moving again | Unequal mechanical gears inside a guide circle. |
| S14 | Lasting value | Suspended balance and fulcrum above a datum. |
| S15 | Connected work | Six-node connected arrangement and resolved check. |

Each scene has independently controlled background, midground and foreground planes plus moving dust. Background, midground and foreground camera ratios are **0.4 : 1 : 2**. The motifs have local rotation, the camera drifts and pushes, and the materials retain consistent scale and color. Three subframes per master frame supply motion blur; the finishing stack adds controlled highlights, vignette and animated grain.

The example cycles through the six accepted transition operations to exercise their code paths. This is an engine exercise, not advice to use every transition or a fixed transition duration in a client film. The incoming `passing` rule remains owned by the next shot. A foreground-match cut does not automatically prove the hero's visual relationship or anchor continuity; inspect the rendered boundary before using such a construction in production.

## Type and asset provenance

The two font binaries are documented Latin subsets of DejaVu with internal names **MW Demo Sans** and **MW Demo Serif**. Their file names remain `DejaVuSans.ttf` and `DejaVuSerif-Bold.ttf` for stable example paths. They contain the example's glyphs and are loaded explicitly; no font is downloaded or substituted. Their original outlines and licensing notice are retained in [DejaVu-LICENSE.txt](assets/DejaVu-LICENSE.txt). FontTools was used to author the bundled assets and is not a runtime dependency. Use complete appropriately licensed fonts for new language coverage or exact client branding.

All picture geometry, material fields and seeds are editable in the builder/scene. No photograph, documentary source, stock footage or real company event is asserted. The word highlights are **authored demonstration cues**, not speech alignment. The example is **silent** and makes no voice, sound-design, loudness or listening claim.

## Review and limits

Start with the preview, inspect decisive full-resolution frames and then review every rendered handoff window. Look for repeated overall arrangements, unclear silhouettes, clipping, cutout fringes, material scale, disappearing passing elements and type interrupted by transitions. The technical example does not replace the shot-design manifest, actual narration, audio stems or the existing artistic approval gates.

The [compositor reference](../../../references/compositor.md) documents the full scene schema, exact components, material/finishing settings, encoding contract and limitations. A successful render proves this scene can run locally; it does not automatically confer Documentary Grade on its art direction.
