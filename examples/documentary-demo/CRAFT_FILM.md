# Aster Relay picture workshop

The two landscape cuts tell the same fictional delivery story. Northvale uses the archival creator kit at its declared 100 BPM. Voltcrate keeps the industrial kit at 140 BPM. The vertical cut uses the latter kit. All editions use the original local drawings and measurements. They make no claims about a real carrier.

## Rebuild in an empty directory

Use the repository root and a writable local disk. The renderer needs Python, Pillow, NumPy and FFmpeg with its usual H.264, FLAC, PCM and AAC support. No new download, browser, GPU or video service is involved.

The companion short includes a folder named `fixture`. Keep both files in that folder intact. It supplies one stock-voice reading and the matching segment timings. Point the first command at that directory. On a machine with the existing local stock Flite SLT libraries, omitting the fixture argument allows the optional [fixture author](author_voice_fixture.py) to produce a new reading. Its word map and voice must agree. A different voice needs fresh alignment, pacing and review. The first two films always use the bundled [original take](notices/VOICE-PROVENANCE.md).

```sh
python examples/documentary-demo/craft_film.py prepare work/relay --short-fixture Shorts/fixture
```

This builds Northvale, Voltcrate, then Shorts inside the output root. The option `--edition Northvale`, `--edition Voltcrate` or `--edition Shorts` runs one edition at any stage. Prepare Voltcrate before Shorts. The portrait director copies its actual approved-source candidates into a separate upright stage, including the quarter-turned stock and the exact prop silhouettes. The copied credit ledger covers the whole source library. Read `plates.json` to locate the subset.

Inspect `words.json`, `shots.json`, the two image plans and their checkerboards. The short's single take uses a uniform tempo change with proportionally adjusted word times and a quiet final caption tail. The same article is visible in the source word map and post-tempo energy trace. Never stretch an individual shot to force the count. The supplied recordings yield 50, 50 and 13 shots respectively. An incompatible recording stops the build.

Complete the script, factual ledger, editorial plan, critic and builder steps for this version. The commands below produce review media. They cannot confer editorial, listening or posting approval.

```sh
python examples/documentary-demo/craft_editor.py plan work/relay/Northvale work/relay/Voltcrate work/relay/Shorts
python examples/documentary-demo/craft_film.py render work/relay
python examples/documentary-demo/craft_sound.py work/relay/Northvale work/relay/Voltcrate work/relay/Shorts
python examples/documentary-demo/craft_audit.py work/relay/Northvale work/relay/Voltcrate work/relay/Shorts
python examples/documentary-demo/craft_film.py review work/relay
python examples/documentary-demo/craft_cover.py work/relay/Northvale work/relay/Voltcrate work/relay/Shorts
python examples/documentary-demo/craft_editor.py finish work/relay/Northvale work/relay/Voltcrate work/relay/Shorts
```

## Inspect the result

- `film.mp4` contains the audition mix. `dry.mp4` carries the narrator alone. Read the input measurements for each file in `loudness.json`. The normalization filter's output statistics describe a hypothetical additional pass.
- `qa/motion_qa.json` records measured speech coverage, stillness, blank boundaries, moving-layer trajectories and extracted guide stills. The supplied tracks follow authored layer centres before optical seam compositing. Full-frame measurements come from the encoded film.
- `gate2` contains native preflight for both horizontal editions. `gate3` contains a separate decoded evidence set with the paper rip, the large rotating sweep and the other joins. The independent reviewer records actual observations using the existing [collage review process](COLLAGE.md). A compact screening leaves continuous playback and full-resolution review separate.
- `hooks` contains two landscape cold opens per brand and five portrait hooks. Full picture-only variants share a common body. Sound previews are four seconds each. `hook_verification.json` records a different prefix for each opening and identical video packet hashes with timestamps after the splice. Compare matching phone-size moments in `hook_comparison.jpg`.
- `copy_measurements.json` reports actual bound font widths. Voltcrate uses the existing OFL Barlow Condensed face in its display and numeral roles. Northvale uses the existing OFL Yrsa face. Both use OFL Lato. Licence notices travel with the profile assets. The source creator kits stay intact.
- The first production pass froze the art before the editorial schema landed, so its editorial options travel in `editorial_profile.json` beside the hash-bound image profile. Fresh production writes the same copy budget and empty approved sound list directly into the profile. An audition does not add a sound to that list.

## What changes on screen

The continuous route marker has an exact shared handover state across the landscape timeline. A moving pool of light reaches each prop on the authored spoken cue, even between the regular print exposures. The second opening magnifies only the physical plate, leaving headline type fixed. The completion stamp has less vertical travel than the other heavy objects so its handle stays below the headline. The dispatcher's single silhouette separates that role from the earlier customers.

In the portrait hook the parcel receives a premature completion stamp. Alternative openings introduce the clock, folding ticket, multiplying backlog and closing ledger. The office record takes over on the word “success”. At the end, the parcel returns beside the completed tracking line. The two caption lanes let one thought remain legible while the next one begins. The cover, caption, proof of rights, approval locks and fresh-version check belong to the delivery stage.

Read the script, dated critic log and individual notes beside the film. The short review package lives under Shorts/output/Shorts/review-01. It deliberately lacks a finished-copy marker. Seek the actual script, plan, style, listening and visual approvals before releasing a version. The room-tone and geometry demonstration has its own [instructions](../presenter-demo/README.md).
