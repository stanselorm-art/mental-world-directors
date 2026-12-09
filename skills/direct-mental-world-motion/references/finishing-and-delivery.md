# Probe, edit and verify the actual deliverable

Use an explicit edit contract for every final trim, caption burn or encode. The
contract binds the input bytes, half-open frame interval, frame rate, caption
artwork and font files. An exit code alone does not establish that the movie
matches it. This workflow adapts the local probe → edit → verify approach of
[kajisho5/ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill/tree/7d7c17b031631308c8a0aaefbd5b3e3211b62930)
in original implementation and prose. Preserve its MIT notice in
`third_party/licenses/kajisho5-ffmpeg-skill-LICENSE.txt` when redistributing the
adaptation. No third-party checkout is required at runtime.

## 1. Decide what the edit means

Keep the unpadded narration master, original picture master, sources and aligned
stems. A delivery trim must not silently alter the measured narration duration,
approved shot count, shot ledger or evidence boundaries. A changed film needs
updated timing, ledgers and review evidence. Prefer re-rendering the authored
scene when a layout, camera, transition or object relationship changes.

Use `scripts/finish_edit.py` for a contiguous frame-exact excerpt or final encode
of an already composed constant-frame-rate master. The supported geometry is
square pixels, even dimensions and no display rotation. It preserves the source
dimensions and frame rate. Recompose a vertical or 4:5 derivative in the scene
engine; this tool does not disguise a crop or letterbox as an authored adaptation.
Use SDR BT.709 masters with the project colour interpretation already resolved.
Do not relabel an HDR or wide-gamut source as BT.709.

## 2. Plan before encoding

Run from the motion skill directory:

```bash
python scripts/finish_edit.py plan /absolute/project/master.mp4 \
  --out /absolute/project/edits/excerpt-plan.json \
  --start-frame 48 --end-frame 288 --fps 24
```

This describes a ten-second excerpt: frames 48 through 287 inclusive. Frame 288
is excluded. The plan records SHA-256 identities, exact rational FPS, operations,
the encoding policy and the scope of verification. It does not modify the source
or render a new movie. Use a new plan path; completed plans are preserved.

Inspect the contract, especially the actual source and cut interval. Changing an
input after planning invalidates its identity. Do not edit a recorded digest to
hide a changed source: author a new plan for the new input. The implementation
checks its supported fields; it never executes a command string from the JSON.

## 3. Prepare exact captions

Create ASS caption artwork from the approved words and actual word/phrase
alignment. Caption times are relative to **the edited output's zero**, after the
cut. Apply the final scene geometry first. Keep the original words, punctuation
and uncertainty labels; approximate alignment needs a review of stressed-word
cues. A caption reveal is an event inside the counted shot, not a new shot.

For an integration production, resolve caption colours, font, treatment, safe
area and sizes from `direction/look_profile.json`. Preserve that profile and its
approval with the authored ASS. The edit tool burns the supplied artwork without
restyling it: there is no default client colour or substitute typeface in the
burner. The separate brand-look stage owns profile generation and validation.

Supply local authorised font files and their notices. The ASS style font family
and every inline family override must match an actual supplied font family; a
missing match is an error. Font existence does not establish glyph coverage.
Inspect all actual cue text and caption states, including non-Latin glyphs,
punctuation, diacritics and the platform overlay zones.

```bash
python scripts/finish_edit.py plan /absolute/project/master.mp4 \
  --out /absolute/project/edits/captioned-plan.json \
  --start-frame 0 --end-frame 1440 --fps 24 \
  --captions /absolute/project/captions/output-clock.ass \
  --fonts-dir /absolute/project/assets/fonts
```

Do not use a web font reference or rely on a renderer's fallback font. The tool
copies the selected files into a new local output directory and passes fixed
local filenames to FFmpeg's ASS filter. It does not interpolate an untrusted
path into filter syntax. It requires FFmpeg's local ASS renderer for this
operation; if that filter is unavailable, use the existing native compositor
type layers and re-render, preserving the same look profile and alignment.

## 4. Encode a new artifact

```bash
python scripts/finish_edit.py apply /absolute/project/edits/excerpt-plan.json \
  --out /absolute/project/edits/excerpt-v1
```

The source is decoded fully to check its actual frame clock and available range.
The cut is performed with decoded-frame `trim`, followed by an explicit zero
clock. Audio is cut to the corresponding time interval. Re-encoding is required:
packet/keyframe stream-copy cuts cannot promise the same boundary. The output
uses H.264 High, `yuv420p`, CRF 16, BT.709 tags, AAC 320 kbit/s when audio exists,
and a fast-start MP4. These are craft/delivery settings, not brand styling.

Provide `--ffmpeg /absolute/path/to/ffmpeg` when discovery needs an explicit
native executable. No FFprobe dependency is introduced. Existing output
directories are rejected; failed attempts retain `FAILED.json` and logs in their
new directory rather than overwriting an earlier successful result.

## 5. Verify the encoded result

The output folder contains:

- `film.mp4`, the actual new encode;
- `edit_contract.json`, the exact executed plan;
- `verification.json`, input/output identities, full decode facts and warnings;
- decode, encode and audio measurement logs;
- four native PNG endpoints: the first and last retained source frames and the
  first and last encoded frames;
- `review.html`, an offline page with embedded endpoint images and measured facts.

Check the measured frame count equals `end_frame - start_frame`; require constant
cadence, unchanged dimensions and unchanged source hashes. The decoder verifies
PTS correspondence, not merely a container duration. It rejects variable-frame
rate or nonzero-origin masters that do not meet this tool's stated contract.

Measure the **actual encoded audio** with `ebur128=peak=true`. The delivery target
remains −14 LUFS ±1, with true peak at or below −1 dBTP. The report includes the
meter's rounding allowance. A short/silent signal can be unmeasurable; a measured
failure or missing measurement stays visible. A trim or re-encode can change
loudness/peaks: remaster the aligned stems with `mix_audio.py` and verify the new
final artifact when necessary. Do not label an out-of-target file accepted.

## 6. Review before delivery

Inspect source/output endpoints to catch an off-by-one cut, caption delay or
missing first/last state. Also inspect at least one native frame per shot and
every complete transition window using [final-export-evidence.md](final-export-evidence.md).
An endpoint page is a convenient self-check, not full-film evidence. Run
[quality-triage.md](quality-triage.md), retain warnings and perform the actual
visual/listening reviews recorded in [production-qa.md](production-qa.md).

Report technical verification separately from artistic judgement. The utility
leaves `quality_pass` unset and playback/listening unverified. Complete the nine
rubric categories only from actual review; fix or disclose weaknesses. Retain
all stems, profile, exact captions, ledgers, sources and notices with the project.

## 7. Preserve authored collage cadence

An optional `smooth`, `posterize_10` or `posterize_12` cadence comes from the
validated look profile. The native compositor samples continuous movement with
the fixed shutter, applies the complete finishing stack, and then retains the
finished picture according to the rational update map. The encoder must preserve
that master-frame map. It must not use a frame-rate conversion to approximate a
hold or move the audio to a different clock.

Every cut updates, including one that falls between the cadence's usual ticks.
The configured phase restarts at that cut. Inspect a decoded window on both sides
of each boundary: a reported mean effective FPS cannot reveal a late cut. Grain
must be held with the image, and digit values are discrete at updates. For a
torn-paper execution the snapshot is the actual last delivered finished image,
not a newly rendered unheld source frame.

Retain exact integer frames/rational FPS in contracts. Round required decimal
cut metadata downward (`20/30` becomes `0.6666` at four decimal places); do not
reconstruct the native cut from the decimal string. `audit_motion.py` supplies
decoded cadence/phase evidence when the collage review tools are available.
Until the audit and visual review are complete, a valid profile alone establishes
neither phase correctness nor artistic acceptance.

This cadence adaptation follows the material/clock lessons in
`99phx/documentary-collage-motion` reference 02 and `style_grade.py`, pinned to
`c2c32f4f26680fad736008cfea066403c24473c7`. The code and this guidance use the
project's own rational frame contract; retain the upstream MIT notice in
`third_party/documentary-collage-motion/LICENSE`.
