# Local documentary sound design

Sound explains movement, weight, scale and changes in the argument. Build it from the actual narration, the approved mental world and the authored visual events. A continuous music track is not coverage of every camera move or transformation, and a successful loudness check is not a listening review. Follow the sound/voice criteria in [documentary-grade.md](documentary-grade.md), the recording procedure in [voice-recording-guide.md](voice-recording-guide.md) and the fixed narration clock in [timing-cli.md](timing-cli.md).

Use only local synthesis/processing, the verified bundled CC0 sounds and the user's supplied, licensed files. Do not add a hosted music, sound or voice generator, connector, API or model download. Preserve the authorized voice route and the original unpadded narration master. A test tone may exercise processing; it must never be delivered or described as a spoken performance.

## 1. Source selection and the original twelve categories

Prefer an appropriate sound from the user's local, rights-checked `assets/sfx/` collection, then an explicitly mapped vendored CC0 sound, then procedural synthesis for an uncovered category. Enable the bundled tier with `--cc0-inventory`; omitting that optional argument preserves the existing user-asset → procedural route. File existence, a recognizable filename or a library subscription does not establish permission. Use the asset manifest contract in [asset-sourcing.md](asset-sourcing.md), retain the actual source and licence hashes, and preserve required attribution. An invalid matching file is a problem to resolve, not a reason to hide its failed validation behind an automatic generated replacement.

The [local inventory](../../../assets/sfx/cc0/inventory.json) contains 109 original OGG files from `Barty-Bart/motion-graphics` at commit `3d83d987d658601d8a1269eb691622bdcd427335`. Every file has its source, SHA-256, Git blob hash, exact byte count, declared category and CC0 evidence. The [original licence notice](../../../assets/sfx/cc0/LICENSES.md) is preserved unchanged. Its discussion of nonbundled sources is historical provenance; those entries are absent from the operational inventory and are never downloaded. The original upstream scripts are not a production dependency.

The brief's eleven descriptive sound families expose twelve selectable categories: **mechanical clicks and ratchets are separate categories**. The categories describe materials/actions; they are not a command to use every effect in every film.

| Category | Construction and useful role | Parameters and listening decisions to retain |
| --- | --- | --- |
| `whoosh` | Filtered noise with a changing tonal component gives moving air, mass or a screen-space handoff. | Duration, frequency sweep, filter/brightness, envelope, direction, seed and actual peak landmark. Use a softer, darker treatment for a slow move. |
| `riser` | Increasing pitch, bandwidth or density anticipates a meaningful reveal. | Rise duration, start/end frequency, noise/tonal balance, crest and release. Its payoff must belong to an actual event. |
| `sub_hit` | A short low-frequency body gives a major impact weight. | Fundamental/sweep, decay, level and phase relationship to the other layers. Keep it out of the non-sub high-pass path. |
| `impact` | A composite strike combines low weight, midrange body and a short high transient. | Relative layer levels, transient/peak position, material brightness and decay. A large hit should correspond to a consequential reveal. |
| `paper_rustle` | Modulated filtered noise follows paper or card friction. | Activity/envelope, bandwidth, duration and gesture. Avoid using a metal click for a visibly soft sheet. |
| `page_turn` | A distinct lift, sweep and landing follows the physical turn of a page or card. | Turn length, edge-on instant, landing strength and stereo movement. It is more structured than a constant rustle. |
| `mechanical_click` | A brief transient and resonant body mark a latch, stop, contact or restrained type action. | Resonance, damping, duration and level. Preserve consonants instead of placing a loud click over each syllable. |
| `ratchet` | A sequence of mechanical teeth communicates stepped movement or accumulation. | Tooth rate/count, timing variation, brightness and final stop. Repetition within one mechanism does not create new film shots. |
| `typewriter` | Key/return transients can support a visibly typewritten document. | Key density, duration and level. Use only when the world and visible behavior justify that machine. |
| `camera_shutter` | A compact mechanical open/close gesture marks a photographic capture or reveal. | Timing, brightness and decay. Do not imply a real archival photograph was taken when the image is fictional. |
| `glitch` | Short gated/noisy or stepped tonal changes express a deliberate discontinuity. | Burst timing, density, brightness and level. Avoid accidental harsh peaks and unsupported technological symbolism. |
| `room_tone` | A quiet continuous texture joins a space across ordinary edits. | Noise color, low-level modulation, seed, length and crossfade/loop treatment. It cannot stand in for speech or for an unmapped visual-event cue. |

Record the actual selected source, category, seed and synthesis parameters. Repeating the same deterministic seed is useful for reproducing a project; it is not a creative requirement to repeat the same envelope at every boundary. Alter a sound only for a material, motion or narrative reason.

## 2. Establish a musical clock and a dramatic shape

The music uses the **same positive BPM as the shot-count formula**, default **140 BPM**. Record that shared value, exact sample rate, beat origin and actual note/percussion events or measured beat evidence. A filename containing `140bpm`, a requested tempo, or a beat detector's guess is not proof that the supplied audio follows the project grid.

For an authored score at sample rate `R`, derive beat `n` from the original clock rather than repeatedly adding a rounded interval:

```text
beat_sample(n) = half_up((beat_origin_seconds + n * 60 / project_BPM) * R)
```

At 140 BPM and 48 kHz, a beat spans exactly `144000/7` samples. The integer spacings therefore alternate as necessary; rounding one beat and repeating that integer would drift. Keep note starts/ends, velocities, instruments/rights and rendered music hash with the score. A licensed track needs its actual tempo/beat-offset evidence and any authorized edits; do not time-stretch it silently to make a label true.

Shape the music around the argument: establish a restrained opening, grow density/register as evidence accumulates, create space before a consequential figure, and release tension at the payoff. Sparse or half-time passages retain the underlying beat clock. Cut placement still follows the actual narration and causal turns; not every spoken word or picture boundary belongs on a beat. Preserve meaningful quiet without leaving required visual actions unmapped.

### Brand sound identity and optional preset suggestions

Keep the approved genre, instruments, sonic signature, mix and project BPM in `look_profile.json`. When developing the brand sound identity, consider an inquisitive staccato piano figure or a minimal synth pulse for `archival_crt`. For `parchment_scrapbook`, try vintage documentary jazz with plucked bass and a light reed melody. Let a shared motif bridge chapters in `era_split`. These suggestions need a fit with the brand before adoption. The preset leaves the score and BPM unchanged.

Prefer the user's recording, then an available local speech synthesizer, then the operating system's voice. Keep narration, sound searches and music generation offline. Use the existing bundled narration only for its documented demo.

### Brand-driven procedural chapter score

`scripts/make_documentary_score.py` writes a real 48 kHz stereo PCM24 score and a complete note/event report. Its validated `look_profile.json` supplies BPM, genre, instrumentation, timbre, rhythmic subdivision, density, sonic-signature notes and room. The timeline supplies narrative chapter starts and energy, a title-sting frame, and explicitly silent music-drop intervals. No company name is used to select a sound. Bowed harmonics, damped modal keys, pulse harmonics, filtered bass and wood/electronic percussion are original procedural approximations; the report never describes them as recorded orchestral performances.

For a 60-second, 24 fps example, save this complete timeline as `score-timeline.json`. Replace its authored chapter positions with the actual project's positions; do not change narration timing to match this illustration.

```json
{"fps":"24","total_frames":1440,"seed":61027,"sting_frame":168,"chapters":[{"id":"opening","start_frame":0,"energy":0.35},{"id":"origin","start_frame":240,"energy":0.55},{"id":"crisis","start_frame":816,"energy":0.85},{"id":"repair","start_frame":1152,"energy":0.45}],"music_drops":[[236,244],[812,820],[1148,1156]]}
```

```bash
python3 scripts/make_documentary_score.py --look-profile /absolute/project/direction/look_profile.json --timeline /absolute/project/score-timeline.json --out /absolute/project/assets/music/score.wav
```

The report records exact rational beat spacing, every rendered note, instrument mapping, clipped final tails, chapter energy, silence intervals, finite room reflections and the applied linear peak scaling. The returned sample count equals the picture clock. Music drops happen after the room reflections, so their declared interval is actually silent. The note grid establishes composition timing; it does not replace listening, independently measured tempo or artistic review. User-supplied licensed music remains the preferred route when it better serves the film.

## 3. Place events on the source and picture clocks

For each declared camera move, transition, type pop and graphic action, record an event ID, its visual/word ID, source category/file, timing landmark, gain, duration and rights/seed. Several simultaneous graphics may share one designed event when their cause and audible gesture are shared; list every covered visual ID explicitly. Do not invent additional identical clicks merely to increase a count.

Distinguish three times: the **source-file start**, its **chosen source peak/onset**, and the **target picture/word landmark**. A whoosh that should peak two frames before a cut must start early enough for that peak to arrive. Starting the whole WAV two frames before the cut usually means something different.

```text
target_peak_sample = half_up((cue_frame + offset_frames) * R / exact_fps)
event_start_sample = target_peak_sample - measured_source_peak_sample
```

Use the actual decoded/synthesized source when locating its peak. Maximum absolute sample amplitude is a reproducible sample landmark, not a psychoacoustic guarantee of the perceived center of a noisy gesture. Inspect the waveform and listen; if a different onset or crest carries the action, author that choice explicitly rather than relabeling a different sample as the measured peak. A negative start or a tail beyond the declared picture end must be resolved or reported explicitly. Never hide lost pre-roll or truncated tails by changing narration T.

Word-led cues should originate in the source seconds/sample positions whenever possible. Frame offsets express intentional relationships to visible cuts; they are not a substitute for the word-alignment evidence. Preserve `approximate_alignment` labels and manually check stressed-word cues when the source timing is approximate. Recheck neighboring sounds after changing a phrase, cut or visual settlement.

Treat event gain, stem gain and final mastering as three separate stages. The placement defaults are per-event fader starting points, not guaranteed output peaks or integrated loudness. Source levels vary, coincident effects add, sidechain processing changes the music, and mastering changes the combined result. Measure the actual files and adjust by listening rather than treating a requested number as a measured result.

### Frame-exact collage Foley

This section adapts the action timing in `references/05-typography-and-modules.md` and `references/09-v2-physical-craft-and-seams.md`, and the synthesis concepts in `scripts/synth_foley.py` from [99phx/documentary-collage-motion](https://github.com/99phx/documentary-collage-motion/tree/c2c32f4f26680fad736008cfea066403c24473c7/skills/documentary-collage-motion). Copyright (c) 2026 Paul Dantas. See the [MIT notice](../../../third_party/documentary-collage-motion/LICENSE).

Use this map for physical collage gestures. Its start anchors take precedence over the generic peak defaults below. Preserve all six transition meanings. A rip can perform an existing wipe and a lens can perform an iris.

| Picture action | Local Foley | Placement |
| --- | --- | --- |
| Zoom, whip pan or snap entrance | `whoosh` | Start two delivery frames before maximum speed. Clamp pre-roll at frame zero. |
| Typed character, odometer step or selection highlight | `typewriter_click` | Trigger once as each character, row or highlight appears. |
| Hand-drawn line or marker sweep | `pen_scratch` or `marker_slash` | Follow the stroke from nib contact through the last drawing frame. |
| Heavy landing, desk stamp or metal collision | `low_thud`, `stamp_slam` or `brass_clank` | Start on contact. A low thud falls from 140 to 38 Hz before the brand pitch transform. |
| Paper crumples, tears or burns | `paper_crinkle`, `paper_rip` or `burn_crackle` | Give each visible posterized change its own pulse. |
| Book pages turn | `page_flip` | Place one flick at each page turn, including rapid sequences. |
| Bubble, word or badge appears | `soft_ui_pop` | Start on the first frame of the new element. |
| Coin, zipper, shutter or sonar action | `coin`, `zipper`, `camera_shutter` or `sonar` | Match the literal object at its action frame. |

Use the renderer's motion events and resolved delivery cadence. Each event has a stable `id`, a `family` and a global `start_frame` or `sync_frame`. Give strokes and continuous material changes an exclusive `end_frame`. Supply `peak_speed_frame` on a whoosh when measuring the speed maximum. A renderer whoosh with only a start already includes its lead. Keep one row per character, contact, page or appearance. Pass the same clock that rendered the film, including its phase, cuts and forced updates. The planner finds the first retained frame showing each action and expands continuous material changes over the retained steps.

For example, run the following from the skill directory with `scripts` on the Python import path. The twelve-frame tear yields four attacks at frames 30, 33, 36 and 39. The whoosh starts at frame 58. Use a fresh output directory.

```python
from compositor.cadence import Cadence
from sfx_kit import SCHEMA, collage_events, render_events

clock = Cadence("posterize_10", 0, 30, 90, (0, 30, 60))
actions = [
    dict(id="sheet", family="paper_rip", start_frame=30, end_frame=42),
    dict(id="lens", family="whoosh", peak_speed_frame=60),
]
events = collage_events(actions, clock.fps, clock.total_frames, clock)
report = render_events(dict(schema=SCHEMA, fps="30", total_frames=90,
                            events=events), "foley-check")
assert [cue["start_sample"] for cue in report["events"]] == [
    48000, 52800, 57600, 62400, 92800
]
```

For production, supply the approved `look_profile.json` through `look_profile=` so pitch, brightness and room reflections reach every sample. Inspect each start, measured peak, reflection tail and any trimming in `cues.json`. Check the final movie for sync and audibility. A retained picture frame alone cannot establish either.

The demo accepts `plan["motion_events"]`. Match `shot_id` and `component` to replace a generic graphic cue with the actual actions. Use the incoming shot and `component="transition"` to replace its boundary cue. The eight fallback placements group by gesture. `flash_word`, `radar_tags`, `speech_stamp_pop` and `graphic_metaphor` use a soft appearance sound. `typewriter_selection` and `vertical_odometer` use a single key. `hand_drawn_callout` and `ink_bleed` use a scratch. Detailed event rows give a stamp its slam, a link its pen stroke and a multi-step graphic every required click.

All fourteen additional local sounds use NumPy for filtering, waveforms and envelopes. The kit splits bass from the stamp, clank and thud before mixing. `SUPPORTED_CATEGORIES` and `PLACEMENTS` expose the combined catalog. The original `CATEGORIES` and `DEFAULT_PLACEMENTS` remain available for older callers.

## 4. Default placement map

The kit's placement keys and defaults are listed below. `gain_db` is per event before stem gain/mastering. Duration is the source gesture length, not an added film duration. `offset_frames` shifts the selected anchor from `cue_frame`; a negative value anticipates the event. **Peak** means the actual source sample peak measured before its placement, whereas **start** aligns the file onset. These defaults are editable starting choices, never a mandatory effect cycle or evidence that a particular world needs paper, metal or a camera.

Author `cue_frame` from the specific visible landmark named in the final column. A camera's reveal/arrival is not necessarily its movement start. For a continuous atmosphere cue, author its beginning and full required duration so it does not restart at ordinary cuts or render chunks. Soft room texture can support a slow move without attaching a loud whoosh to it.

### Placement source order

Every row below first accepts a validated matching user asset. When a CC0 inventory is supplied, its explicit `family_aliases` then map the event family to the upstream category. Selection follows alias order, then the declared original default kit, then asset ID. That deterministic ordering is a reproducible starting choice, not a claim that the first sound is the best creative match. Listen and author a different project asset when the brand's material, timbre or dramatic role requires it.

| Event family / representative placement | Vendored category and initial source | Procedural fallback |
| --- | --- | --- |
| `whoosh` — whip pan, wipe, passing | `whoosh`; original `kit/whoosh.ogg` | Seeded moving-air gesture |
| `impact` — snap zoom, comparison split | `impact`; original `kit/impact.ogg` | Layered transient, body and sub |
| `riser` — orbit or tilt reveal | `riser`; original `kit/riser.ogg` | Seeded anticipation sweep |
| `mechanical_click` — type pop, match cut, timeline | `click`, then `tick`; original `kit/click.ogg` wins the initial mapping | Seeded mechanical click |
| `typewriter` — authored counter/typing gesture | Bundled `typing` recordings | Seeded key transients |
| `room_tone` — drift and continuous world bed | Bundled `ambience` recordings | Seeded room-tone texture |
| `glitch` — explicitly authored discontinuity | Bundled `glitch` recordings | Seeded gated/noisy gesture |
| `paper_rustle` / `page_turn` — document slide, quote, newspaper, photo flip | No paper or page-turn recording is present in this collection | Existing paper-rustle/page-turn synthesis |
| `ratchet`, `camera_shutter`, `sub_hit` | No automatic bundled mapping | Existing category generator |

The library's `pop`, `ding`, `ui-blip` and `transition` categories remain available as source material but are not automatically relabelled into a different event family. To select such a sound deliberately, copy/register it and its licence evidence in the project's validated asset manifest with the authored canonical category. Event `asset_id` continues to select that project manifest; it does not bypass licence checking or name an arbitrary remote file.

The source tier does not change the placement's cue frame, peak/start convention, gain, sub routing or picture duration. Procedural default gesture lengths do not truncate a chosen recording. An explicit event `duration` and `source_start_seconds` select an excerpt; otherwise the complete local file is used, up to the existing 60-second limit. The report retains clipped head/tail sample counts and the actual decoded source landmark.

### Eleven camera moves

| Placement key | Category | Duration | Gain | Offset / anchor | Cue landmark and meaning |
| --- | --- | ---: | ---: | --- | --- |
| `camera.parallax_push` | `room_tone` | 2 s | −26 dB | 0 / start | Move begins; a mapped world-texture gesture supports discovery without a strong transient. |
| `camera.lateral_drift` | `room_tone` | 2 s | −28 dB | 0 / start | Drift begins; keep the atmosphere coherent across adjoining shots. |
| `camera.rack_focus` | `mechanical_click` | 0.12 s | −22 dB | 0 / peak | The newly important plane arrives in focus. Replace the mechanical material when inappropriate. |
| `camera.whip_pan` | `whoosh` | 0.55 s | −12 dB | −2 / peak | Cut/handoff frame; the whoosh crests two frames before it. |
| `camera.snap_zoom` | `impact` | 0.35 s | −12 dB | 0 / peak | Zoom reveal or contact lands; use weight only when the revealed idea warrants it. |
| `camera.orbit_reveal` | `riser` | 0.8 s | −18 dB | −1 / peak | The hidden relationship becomes visible; anticipation crests one frame earlier. |
| `camera.tilt_reveal` | `riser` | 0.7 s | −21 dB | −1 / peak | The decisive new height/extent is revealed. |
| `camera.map_flyover` | `whoosh` | 1 s | −24 dB | 0 / peak | Destination arrival or an authored path turn, recorded explicitly. |
| `camera.document_slide` | `paper_rustle` | 0.4 s | −18 dB | 0 / peak | The paper's most forceful motion/contact, not the later reading hold. |
| `camera.photo_flip` | `page_turn` | 0.55 s | −17 dB | 0 / peak | The authored edge-on/turn landmark; inspect whether its audible crest fits the visible flip. |
| `camera.push_through_layer` | `whoosh` | 0.65 s | −15 dB | −1 / peak | The crossing/handoff plane; the crest anticipates it by one frame. |

### Six transition meanings

| Placement key | Category | Duration | Gain | Offset / anchor | Cue landmark and meaning |
| --- | --- | ---: | ---: | --- | --- |
| `transition.fade` | `room_tone` | 0.6 s | −28 dB | 0 / start | The fade interval begins; preserve the space or deliberately hand it off. |
| `transition.dissolve` | `paper_rustle` | 0.5 s | −24 dB | 0 / peak | The main overlap/transformation landmark; change material when paper is not part of the world. |
| `transition.foreground_match_cut` | `mechanical_click` | 0.12 s | −19 dB | 0 / peak | Exact foreground transfer/cut. One restrained shared event can join both identities. |
| `transition.wipe` | `whoosh` | 0.45 s | −16 dB | −2 / peak | The authored replacement/handoff frame; direction follows the visible boundary. |
| `transition.iris` | `camera_shutter` | 0.25 s | −20 dB | 0 / peak | Aperture closure or reveal, chosen explicitly; the sound does not change the focal anchor. |
| `transition.passing` | `whoosh` | 0.55 s | −16 dB | −2 / peak | Incoming-owned elements take over; use their material/foley when it communicates the cause better. |

The sound assignment cannot redefine an operation. `foreground_match_cut` still transfers the foreground, `dissolve` still blends complete compositions, and `passing` still uses incoming scene elements. Protect exact copy and the fixed timeline as required by [transition-grammar.md](transition-grammar.md).

### Type and twelve information components

| Placement key | Category | Duration | Gain | Offset / anchor | Cue landmark and meaning |
| --- | --- | ---: | ---: | --- | --- |
| `type.pop` | `mechanical_click` | 0.08 s | −24 dB | 0 / peak | Verified stressed word/visible emphasis begins. Applies to a restrained scale pop, color-block arrival or underline emphasis when a tick is appropriate. |
| `graphic.document_callout` | `paper_rustle` | 0.3 s | −20 dB | 0 / peak | The callout's paper/pointer action lands; the source passage remains readable. |
| `graphic.newspaper_headline` | `page_turn` | 0.5 s | −20 dB | 0 / peak | The headline-bearing sheet turns or arrives. |
| `graphic.quote_card` | `paper_rustle` | 0.3 s | −23 dB | 0 / peak | Card arrival/settlement before the complete quotation's read hold. |
| `graphic.map_route` | `ratchet` | 0.5 s | −25 dB | 0 / peak | A meaningful waypoint or route reveal; do not imply geographic measurements from arbitrary teeth. |
| `graphic.counter` | `typewriter` | 0.4 s | −26 dB | 0 / peak | An authored counting emphasis or final value; avoid a distracting sound for every displayed integer. |
| `graphic.timeline_bar` | `mechanical_click` | 0.12 s | −25 dB | 0 / peak | A real dated milestone is revealed. |
| `graphic.comparison_split` | `impact` | 0.3 s | −22 dB | 0 / peak | The comparison becomes intelligible; use a small impact, not a competing explosion. |
| `graphic.lower_third` | `paper_rustle` | 0.25 s | −24 dB | 0 / peak | The label settles; keep the speaker/topic and narration dominant. |
| `graphic.data_chart` | `mechanical_click` | 0.12 s | −25 dB | 0 / peak | A consequential data point or final relationship is revealed. |
| `graphic.chapter_card` | `page_turn` | 0.4 s | −23 dB | 0 / peak | The new chapter's material and rule settle after the music drop. |
| `graphic.title_sting` | `impact` | 0.35 s | −20 dB | 0 / peak | The exact creator mark/title arrives; author a separate riser and profile sonic signature when they serve the reveal. |
| `graphic.end_card` | `sub_hit` | 0.4 s | −23 dB | 0 / peak | Restrained closing weight under the exact mark and final proposition. |

Choose one foreground sonic priority at a time. A shared reveal may combine a short transient, midrange body and designated sub; reduce other concurrent accents and let the tails clear the next phrase. A riser should resolve into its actual reveal rather than ending at a random beat. Match document/metal/glass/material actions to their visible cause, and use room tone to maintain the world through quiet reading intervals.

## 5. Preserve the four-stem handoff

Deliver four processed **48 kHz stereo** stems: voice, music, SFX and ambience. They all begin at sample zero and have the same **picture-length sample count**. Retain the unpadded `assets/voice/Voiceover_Master.wav` separately for formula T and word alignment. Resampling, deliberate delivery padding, picture tails and any authorized source trim must be reported; they must not silently replace that narration master.

Keep non-sub movement and foley clear of unnecessary low rumble while preserving a separate route for designated sub weight. Combine a key hit from its body/transient/sub layers deliberately; do not add the same sub component twice by importing both a full hit and its duplicated auxiliary layer. Duck music from the actual voice signal, with attack/release and gain reduction appropriate to the performance. Do not solve intelligibility by crushing the entire mix.

The four stems are **before final master-bus processing**. Their raw sum reconstructs the premaster, not necessarily the loudness-normalized master. Save the actual master filter graph and its measured first-pass values, rebuild the premaster from the delivered stems, reapply that exact graph, and compare the resulting samples with the delivered PCM master within the stated quantization tolerance. If processing cannot be reconstructed from the supplied material, disclose that failure; a matching file duration is not a reconstruction check.

Target the actual final mix at **−14 LUFS integrated, within ±1 LU**, and **true peak ≤ −1 dBTP**. Record requested settings separately from measurements of the finished PCM and encoded AAC. AAC encoding can change peaks. A separately verified AAC mix is evidence for that exact file; remeasure the final movie's audio if it is encoded again. Numeric analysis and successful decoding establish technical properties, not narration quality, material plausibility, dramatic hierarchy or a completed listening review.

## 6. Use the local SFX kit

Run these commands from the motion skill directory. `sound` writes one standalone effect; `events` renders a full timeline of placed events. Use new output names/directories and keep their provenance records with the resulting WAVs.

```bash
python3 scripts/sfx_kit.py placements
python3 scripts/sfx_kit.py sound whoosh --duration 0.55 --seed 17 --parameters /absolute/project/whoosh-parameters.json --output /absolute/project/assets/sfx/whoosh-17.wav
python3 scripts/sfx_kit.py events /absolute/project/sound-events.json --assets /absolute/project/assets/manifest.json --output-dir /absolute/project/sound-events-render
```

To enable the additional bundled source tier, supply the existing local inventory explicitly:

```bash
python3 scripts/sfx_kit.py events /absolute/project/sound-events.json --assets /absolute/project/assets/manifest.json --cc0-inventory /absolute/mental-world-directors/assets/sfx/cc0/inventory.json --output-dir /absolute/project/sound-events-render
```

Omit `--assets` when there is no user asset manifest. The CC0 loader validates every listed file and its local licence evidence before rendering; it rejects traversal, escaped symlinks, changed bytes, missing files and non-CC0 declarations. A chosen asset and the unchanged inventory are checked again before sound buses are published. OGG decoding uses the existing native FFmpeg with local `file,pipe` protocols only. No codec, repository, recording or model is acquired during production.

`--parameters` names a local JSON object file, not inline JSON or a remote URL. For the second command, save this exact editable object as the indicated `whoosh-parameters.json`:

```json
{"frequency_start":220,"frequency_end":2400,"peak_position":0.7}
```

The standalone command writes a mono PCM24 WAV and a `.sound.json` sidecar with the actual parameters, sample peak and hashes. `--sample-rate` can select a supported standalone rate; the timeline buses remain fixed at 48 kHz.

The Python synthesis API is `sfx_kit.generate_sound(kind, duration, *, sample_rate=48000, seed=0, **parameters)`. It returns a finite mono NumPy `float32` array. A duration is rounded once to samples with exact rational half-up arithmetic. Effects are bounded to **0.005–60 seconds**; create longer ambience through explicitly authored segments/crossfades, not by restarting the same seeded bed at arbitrary render chunk boundaries. The same seed, parameters and numerical environment reproduce the same samples. Keep the actual source/version and output hashes when reproducibility matters.

`peak_db`, shared by all categories, sets the generated **sample peak**, default **−6 dBFS**, in the range −60 to −1. It is not a true-peak ceiling or an integrated loudness target. Other supported defaults are:

| Category | Exact parameter defaults |
| --- | --- |
| `whoosh` | `frequency_start=300`, `frequency_end=3000`, `peak_position=0.7`, `noise_mix=0.8` |
| `riser` | `frequency_start=90`, `frequency_end=1600`, `peak_position=0.94`, `noise_mix=0.5` |
| `sub_hit` | `frequency_start=75`, `frequency_end=35`, `decay=7` |
| `impact` | `sub_frequency=55`, `body_frequency=180`, `decay=7`, `transient_mix=0.6` |
| `paper_rustle` | `crinkles=9`, `brightness=0.7` |
| `page_turn` | `crinkles=5`, `brightness=0.5` |
| `mechanical_click` | `frequency=1800`, `decay=14` |
| `ratchet` | `clicks=8`, `frequency=1200`, `jitter=0.08` |
| `typewriter` | `keys=4`, `frequency=1700`, `jitter=0.1` |
| `camera_shutter` | `frequency=900`, `gap=0.32` |
| `glitch` | `bursts=8`, `hold_samples=18`, `bits=7` |
| `room_tone` | `brightness=0.25`, `hum_hz=50`, `hum_mix=0.08` |

Frequencies are Hz. `peak_position` and shutter `gap` are normalized positions within the gesture, not absolute seconds. Mix/brightness/jitter values are normalized controls; `decay` is a dimensionless envelope control. The API rejects unknown category parameters instead of silently ignoring a misspelling. Do not assume a parameter name from another synthesizer works here.

### Event and asset records

The events document uses schema **`mental-world-sfx-events/1`**, exact `fps`, `total_frames`, `sample_rate: 48000`, a project `seed` and an `events` array. Each event has a unique `id` and a `visual_id`. Set its canonical `category` explicitly or inherit it from a `visual_type` placement key. Give either `cue_frame` for landmark anchoring or `start_seconds` for an explicit timeline source start. `duration`, `gain_db`, `pan`, `seed`, `parameters`, `offset_frames`, `anchor`, `purpose` and `asset_id` make relevant choices explicit. `anchor` is `start` or `peak`; pan ranges from −1 (left) through 0 (center) to +1 (right). `start_seconds` cannot be combined with `anchor` or `offset_frames`: it always names the source start. Keep additional shared-event coverage links in the direction/review record; `visual_id` names the primary linked action and the renderer does not inspect the movie to prove complete coverage.

For local category preference, each matching asset-manifest record needs `kind: "sfx"` and `category` equal to the canonical category ID. The renderer chooses the lexicographically smallest eligible asset ID unless the event's `asset_id` explicitly selects a record of the same kind/category. This deterministic selection is a repeatability rule, not an aesthetic ranking; audition and select the best supplied material deliberately. The full manifest and its rights/evidence hashes are validated. A stale or unauthorized asset is rejected rather than bypassed. When no validated user file matches, an explicitly enabled CC0 inventory supplies a mapped local recording where available; otherwise the seeded local generator supplies the fallback. For a selected file, `source_start_seconds` selects an excerpt inside that asset and explicit `duration` limits it; these are different from timeline `start_seconds`. The placement's procedural default duration does not silently truncate a supplied file. Long supplied files need an explicit excerpt of at most 60 seconds. Procedural parameters do not alter a selected file; the report retains them as ignored parameters rather than pretending synthesis was applied.

The timeline renderer produces **`sfx.wav`**, **`sub.wav`**, **`ambience.wav`** and **`cues.json`**. The first three are equal-length 48 kHz stereo PCM24 buses at sample zero. Their sample count is the ceiling of `total_frames × 48000 / fps`, covering the final picture fraction; internal cue positions and effect lengths use nearest half-up samples. `sub.wav` is an auxiliary low-frequency lane, not a fifth final delivery stem: designated `sub_hit` content and an impact's sub component are excluded from `sfx.wav` and routed there. The mixer folds this lane into the delivered SFX stem without high-passing it. Do not separately re-add the same full hit.

The event Python API is `sfx_kit.render_events(events, output_dir, *, asset_manifest=None, ffmpeg=None, cc0_inventory=None)`, accepting an event dictionary or local JSON path and returning the `mental-world-sfx-cues/1` report. Its `events` records retain the requested cue, `target_sample`, actual/unclipped start, source and retained peak samples, clipped head/tail counts and `peak_target_error_samples`. Peak values describe each float32 stereo event after gain/pan, before overlap and PCM24 quantization; separate whole-bus peaks are reported. The report's `sample_count` is the matching mixer target. Large timelines use memory-mapped buses and chunked WAV writes, with explicit disk-space and RIFF-size limits; these implementation chunks do not restart the sound's master clock.

With the optional inventory, a bundled event reports `provenance.source: "vendored_cc0_asset"`, the inventory and audio hashes, original Git blob, licence/evidence, source declaration, explicit event-family/category mapping and the actual local decode command. User assets retain `supplied_local_asset`; an uncovered family retains `procedural_local` with its seed and fallback reason. Invalid candidates and decode failures are errors, not permission to synthesize a replacement silently. The report identifies the source preference and selected CC0 IDs without asserting that a licence declaration authenticates ownership or that successful decoding establishes musical quality.

The SFX CLI returns 0 after a successful render and 2 for invalid input, rights, decoding or headroom failures. Successful event status is `rendered_needs_listening_review`; it does not declare a complete soundtrack review.

Inspect the cue report's actual source/peak placement, clipping, gain and provenance. A partially out-of-range event must disclose the exact clipped pre-roll/tail; a wholly off-timeline event is an error. A clipped important onset or payoff still fails creative review even if the remaining samples fit. Overloaded event sums require lower event gains or a redesigned overlap; the renderer must not conceal them through unreported normalization or clipping.

## 7. Render and verify the four-stem mix

The mixer accepts already placed timeline sources. It does not invent missing sound cues, infer the music BPM, choose a narration performance, or locate an event inside a standalone WAV. Every input starts at sample zero, including any intentional leading silence. Select exactly one target-length argument: `--samples` is the exact positive count at 48 kHz; `--duration` accepts exact decimal/rational seconds only when they land on that sample grid.

Derive coverage from the locked picture timeline. When `total_frames × 48000 / fps` is nonintegral, explicitly choose its ceiling to cover the final picture fraction and record the less-than-one-sample rounding. Use `--samples` for that choice, matching the SFX report's `sample_count`. Do not round narration T or shorten the target to remove words. Shorter stems receive silent delivery padding. Non-voice source-tail trimming is disclosed; the mixer rejects a narration source longer than the requested picture coverage instead of cutting approved words. Extend the picture or supply a separately authorized, remeasured/re-aligned narration edit.

```bash
python3 scripts/mix_audio.py --voice /absolute/project/assets/voice/Voiceover_Master.wav --voice-prepared --music /absolute/project/assets/music/score.wav --sfx /absolute/project/sound-events-render/sfx.wav --sub /absolute/project/sound-events-render/sub.wav --ambience /absolute/project/sound-events-render/ambience.wav --samples 576000 --out /absolute/project/audio-mix
```

The `576000` example is a **12-second picture**, not a default film duration. Supply the project's actual count. Use `--voice-prepared` only when the selected narration has already received the approved voice treatment; retain its preparation report. Omit that flag for a raw edited source. The default route applies the voice guide's 80 Hz high-pass, light FFT denoise/de-essing, 3:1 compression and corrective EQ. It does not know whether a user-supplied file was already compressed; the flag records the caller's deliberate route, not a listening certificate.

The independent stem faders are `--voice-gain-db` (default `0`), `--music-gain-db` (`-12`), `--sfx-gain-db` (`-3`) and `--ambience-gain-db` (`-18`). Adjust these deliberately: event gains have already been applied by the SFX renderer. Music is high-passed at 35 Hz, non-sub SFX/ambience at 60 Hz, and the optional `--sub` lane bypasses that high-pass before folding into SFX. The actual voice stem drives `sidechaincompress` on the music; the report preserves the threshold, 8:1 ratio, 15 ms attack and 250 ms release and the complete filter graph. These are implemented starting settings, not a promise of ideal ducking for every performance.

Windows uses the same flags with native executable paths and quoted project paths:

```powershell
py -3 scripts/mix_audio.py --voice "C:\Film\assets\voice\Voiceover_Master.wav" --voice-prepared --music "C:\Film\assets\music\score.wav" --sfx "C:\Film\sound-events-render\sfx.wav" --sub "C:\Film\sound-events-render\sub.wav" --ambience "C:\Film\sound-events-render\ambience.wav" --samples 576000 --out "C:\Film\audio-mix" --ffmpeg "C:\Tools\FFmpeg\bin\ffmpeg.exe"
```

FFprobe is optional; `--ffprobe` selects its native executable when available. The audio renders and independent measurements require local FFmpeg. The mixer rejects existing output destinations and publishes a successful directory only after its checks; failed work retains a diagnostic report and does not claim delivery success.

The equivalent Python interface, with `scripts/` on the import path, is:

```text
mix_audio.mix_audio(voice, music, sfx, ambience, out, *, samples=None,
    duration=None, sub=None, voice_prepared=False, ffmpeg=None, ffprobe=None,
    voice_gain_db=0, music_gain_db=-12, sfx_gain_db=-3, ambience_gain_db=-18)
```

It returns the `mental-world-audio-mix/1` report. Successful CLI execution returns 0 with status `technical_pass_human_review_required`; invalid inputs or failed mixing/measurement return 2. Read these retained outputs:

| Output | Meaning |
| --- | --- |
| `voice.wav`, `music.wav`, `sfx.wav`, `ambience.wav` | Processed, aligned, equal-length 48 kHz stereo PCM24 stems **before mastering**. |
| `mix_premaster.wav` | Floating-point sum of those exact delivered stems, using `amix` with normalization disabled so the sum is not silently scaled. |
| `mix_master.wav` | PCM24 result of the recorded two-pass loudness graph. |
| `mix_aac_320k.m4a` | Actual separately encoded AAC test deliverable, requested at 320 kb/s; the request is not a claim of a constant measured bitrate. |
| `mix_report.json` and `logs/` | Input/output hashes, actual decoded lengths, pads/trims, routing/gains, commands, loudness attempts, normalization mode, independent PCM/AAC EBU R128 measurements and reconstruction results. |

The master stage records the requested ceiling and may lower its internal target to keep actual AAC peaks within the final ≤−1 dBTP requirement. It measures both files after each candidate and rejects a missed target rather than reporting the requested value as achieved. The EBU R128 text report has finite displayed precision; its reported peak upper bound is treated conservatively. `linear=true` is a request, so record the actual linear/dynamic result.

Reconstruction is executed, not inferred from the manifest: the mixer sums the delivered stems again, applies the same saved master graph again, and compares the decoded PCM hashes for both results. Its present gate requires bit-identical PCM reconstruction in the same environment. Keep the graph and tool version for later replay. Neither this check nor the encoded-audio check fills in the explicitly unperformed listening review or independently verifies the music tempo.

## 8. Complete offline pipeline example

This example creates a **12-second technical fixture**, not a finished soundtrack or a narrated film. Its voice input is explicitly amplitude-shaped tones. Its music is a simple authored pulse score at 140 BPM. The fixture proves local source generation, real asset hashes, category preference, event placement, sub routing, sidechain processing, equal stem coverage, loudness measurement and reconstruction. It does not prove vocal performance, intelligibility, dramatic quality or listening.

Save the complete program below as `make_sound_fixture.py`. It needs the existing skill's Python scripts and NumPy, creates a new output directory, and writes no remote assets. The local `paper_rustle` is an original generated fixture registered in the manifest; it tests the same local category-selection path used by licensed user assets without inventing a third-party licence.

<!-- sound-fixture-python:start -->
```python
#!/usr/bin/env python3
"""Create tones, an authored pulse score and an owned SFX test asset, offline."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import sys
import wave

import numpy as np

RATE, SECONDS, FPS = 48000, 12, 30
BPM = Fraction(140)

def half_up(value):
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")

def save_pcm24(path, samples):
    samples = np.asarray(samples, dtype=np.float64)
    if samples.ndim == 1:
        samples = samples[:, None]
    if samples.ndim != 2 or samples.shape[1] not in (1, 2):
        raise ValueError("Fixture WAVs must be mono or stereo.")
    if not np.isfinite(samples).all() or np.max(np.abs(samples)) >= 1:
        raise ValueError("Fixture samples must be finite and below full scale.")
    integers = np.rint(samples * (2**23 - 1)).astype(np.int32).reshape(-1)
    packed = np.column_stack(((integers >> 0) & 255,
                              (integers >> 8) & 255,
                              (integers >> 16) & 255)).astype(np.uint8)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(samples.shape[1])
        output.setsampwidth(3)
        output.setframerate(RATE)
        output.writeframes(packed.tobytes())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", required=True, type=Path)
    parser.add_argument("--out", default="sound-fixture", type=Path)
    args = parser.parse_args()
    scripts = args.skill.expanduser().resolve() / "scripts"
    if not (scripts / "sfx_kit.py").is_file():
        raise ValueError("--skill must name the existing motion skill directory.")
    sys.path.insert(0, str(scripts))
    import sfx_kit

    root = args.out.expanduser().absolute()
    root.mkdir(parents=True, exist_ok=False)
    for name in ("voice", "music", "sfx"):
        (root / "assets" / name).mkdir(parents=True)
    shutil.copyfile(Path(__file__).resolve(), root / "make_sound_fixture.py")

    count = RATE * SECONDS
    t = np.arange(count, dtype=np.float64) / RATE
    envelope = np.zeros(count)
    for start, end in ((0.4, 2.5), (3.1, 5.1), (5.7, 8.3), (9.0, 11.5)):
        envelope += np.clip(np.minimum((t - start) / 0.025,
                                       (end - t) / 0.025), 0, 1)
    voice = 0.12 * envelope * (0.8 + 0.2 * np.sin(2 * np.pi * 3.2 * t)) * (
        np.sin(2 * np.pi * 180 * t)
        + 0.3 * np.sin(2 * np.pi * 360 * t)
        + 0.15 * np.sin(2 * np.pi * 720 * t)
    )
    voice_path = root / "assets/voice/Tone_Fixture.wav"
    save_pcm24(voice_path, voice)

    score = np.zeros(count)
    beats = []
    for number in range(28):
        first = half_up(Fraction(number * 60 * RATE, 1) / BPM)
        length = min(int(0.16 * RATE), count - first)
        local = np.arange(length) / RATE
        accent = 1.0 if number % 4 == 0 else 0.55
        amplitude = (0.045 if number < 14 else 0.06) * accent
        pitch = 110 if number < 14 else 146.832
        pulse = amplitude * np.sin(2 * np.pi * pitch * local) * np.exp(-24 * local)
        pulse *= np.minimum(1, local / 0.004)
        score[first:first + length] += pulse
        beats.append({"beat": number, "start_sample": first,
                      "length_samples": length, "frequency_hz": pitch,
                      "amplitude": amplitude})
    music_path = root / "assets/music/Pulse_Score.wav"
    save_pcm24(music_path, np.column_stack((score, score)))

    paper_path = root / "assets/sfx/paper_rustle.wav"
    save_pcm24(paper_path, sfx_kit.generate_sound(
        "paper_rustle", "0.3", sample_rate=RATE, seed=31,
        crinkles=7, brightness=0.55))

    assets = []
    for asset_id, path, kind, category in (
        ("fixture-tone-input", voice_path, "voice", None),
        ("fixture-pulse-score", music_path, "music", None),
        ("owned-paper-rustle", paper_path, "sfx", "paper_rustle"),
    ):
        record = {
            "id": asset_id, "path": path.relative_to(root / "assets").as_posix(),
            "kind": kind, "sha256": digest(path),
            "source": {"kind": "original_procedural_test_fixture",
                       "creator": "Local fixture author",
                       "locator": "make_sound_fixture.py; tones are not narration"},
            "rights": {"status": "owned", "license": "Original procedural fixture",
                       "allows_derivatives": True, "allows_commercial": True,
                       "attribution": "",
                       "owned_declaration": "I authored this local procedural fixture and authorize its use and modification."},
        }
        if category is not None:
            record["category"] = category
        assets.append(record)
    save_json(root / "assets/manifest.json", {
        "schema": "mental-world-assets/1", "project_use": "commercial", "assets": assets})
    save_json(root / "score-events.json", {
        "scope": "Authored pulse-score timing fixture, not a quality-rated soundtrack",
        "project_bpm": str(BPM), "formula_bpm": str(BPM), "sample_rate": RATE,
        "beat_origin_seconds": "0", "sample_count": count, "events": beats,
        "audio_path": "assets/music/Pulse_Score.wav", "audio_sha256": digest(music_path),
        "generator_sha256": digest(root / "make_sound_fixture.py"),
        "sfx_module_sha256": digest(scripts / "sfx_kit.py"),
    })
    save_json(root / "sound-events.json", {
        "schema": "mental-world-sfx-events/1", "fps": str(FPS),
        "total_frames": SECONDS * FPS, "sample_rate": RATE, "seed": 41,
        "events": [
            {"id": "space", "category": "room_tone", "visual_id": "fixture-world",
             "start_seconds": 0, "duration": SECONDS, "gain_db": -28},
            {"id": "handoff", "visual_type": "camera.whip_pan",
             "visual_id": "fixture-handoff", "cue_frame": 90},
            {"id": "paper", "visual_type": "graphic.document_callout",
             "visual_id": "fixture-paper", "cue_frame": 150, "duration": "0.3"},
            {"id": "impact", "visual_type": "camera.snap_zoom",
             "visual_id": "fixture-reveal", "cue_frame": 225},
            {"id": "type", "visual_type": "type.pop",
             "visual_id": "fixture-type", "cue_frame": 270},
            {"id": "anticipation", "visual_type": "camera.orbit_reveal",
             "visual_id": "fixture-orbit", "cue_frame": 315},
        ],
    })
    print(json.dumps({"directory": str(root), "sample_count": count,
                      "bpm": str(BPM), "voice_scope": "non-speech tones"}))

if __name__ == "__main__":
    main()
```
<!-- sound-fixture-python:end -->

Set `MOTION_SKILL_DIR` to the actual installed motion skill directory, then run the exact pipeline from the directory containing the saved program. Each renderer gets a new output directory:

```bash
python3 make_sound_fixture.py --skill "$MOTION_SKILL_DIR" --out sound-fixture
python3 "$MOTION_SKILL_DIR/scripts/asset_manifest.py" sound-fixture/assets/manifest.json
python3 "$MOTION_SKILL_DIR/scripts/sfx_kit.py" events sound-fixture/sound-events.json --assets sound-fixture/assets/manifest.json --output-dir sound-fixture/event-render
python3 "$MOTION_SKILL_DIR/scripts/mix_audio.py" --voice sound-fixture/assets/voice/Tone_Fixture.wav --music sound-fixture/assets/music/Pulse_Score.wav --sfx sound-fixture/event-render/sfx.wav --sub sound-fixture/event-render/sub.wav --ambience sound-fixture/event-render/ambience.wav --samples 576000 --out sound-fixture/mix
```

This deliberately exercises the mixer's raw-input voice chain on non-speech tones; it does not claim those tones are a useful voice. For production use the actual authorized narration, its exact script and preparation record. If that master is already processed, deliberately select `--voice-prepared` instead.

Inspect `event-render/cues.json`: the `paper` event must report `supplied_local_asset` with asset ID `owned-paper-rustle`; categories without a matching asset must report their procedural seed and parameters. The handoff's peak target is `(90 − 2) / 30 × 48000 = 140800` samples, and an untruncated correctly placed event has zero `peak_target_error_samples`. Check the actual report, not this expected arithmetic alone. Confirm all output stems cover **576000 stereo sample frames** and that `mix_report.json` records actual PCM/AAC measurements, successful premaster/master replays, unchanged sources and an unperformed listening review.

The example's `score-events.json` records all 28 authored beat starts, the actual music hash, program hash and shared 140 BPM value. It establishes the origin of this specific pulse grid. It is not independent beat detection, a musical-quality score or proof that an arbitrary supplied song is 140 BPM.

The exact example was executed during implementation with FFmpeg **7.1.5-0+deb13u1**. All four PCM stems contained 576000 stereo sample frames; no source was padded or trimmed. The actual emitted SFX WAV's whoosh peak was independently located at sample **140800**. The selected paper source was the manifest asset, and no event pre-roll or tail was clipped. Independent EBU R128 measurements were **−14.1 LUFS / −7.5 dBTP** for both the PCM master and its AAC test encode; the conservative peak upper bound was **−7.45 dBTP**. The reported normalization mode was linear, and both premaster and master PCM reconstructions were bit-identical. AAC's complete decode included **512 extra padding samples**, recorded separately from the 576000-sample PCM master. These are observed fixture results, not constants every input or encoder must reproduce. Listening and human voice quality remained unverified.

## 9. Review the actual result

Review every meaningful camera, transition, type and graphic event against its sound record. Listen at normal speed when a listening interface is available: judge word intelligibility, whether the selected material matches the visible action, anticipation/impact timing, bass/transient balance, room continuity, music build/drop placement, and the space left for consequential statements. Check useful monitoring levels and the actual delivery channel layout; a louder version can seem more impressive without being better directed.

Keep technical status, timing evidence and listening findings separate. Record the reviewed file/hash, interval, method, literal findings and changes. If no listening interface is available, keep listening, narrative hierarchy and voice performance **unverified**. Do not assign a high sound/voice quality score because FFmpeg completed or the loudness target passed. After a fix, rerender affected buses, remaster, recheck PCM and actual encoded audio, and inspect neighboring cue relationships.

Primary filter references are the official FFmpeg documentation for [sidechaincompress](https://ffmpeg.org/ffmpeg-filters.html#sidechaincompress), [amix](https://ffmpeg.org/ffmpeg-filters.html#amix), [loudnorm](https://ffmpeg.org/ffmpeg-filters.html#loudnorm), [ebur128](https://ffmpeg.org/ffmpeg-filters.html#ebur128), [highpass](https://ffmpeg.org/ffmpeg-filters.html#highpass) and [aresample](https://ffmpeg.org/ffmpeg-filters.html#aresample). The placement choices and synthesis defaults in this guide are authored starting points. The exact installed tool's help, saved commands and actual output measurements establish what ran in a particular project.

## Spotting the event

Use sound_entry to audition a seeded local effect. Its ID, family, intended use, parameters and measured peak offset travel with the recorded choice. Put only heard and explicitly approved IDs in the kit sound_palette. Pass marks_per_minute as a lower and upper bound for brand films. Leave the palette empty pending review. An event_bus audition is a listening copy and cannot stand in for approval. Keep documentary accents sparse. Count 12 to 30 meaningful events per minute in vertical clips. Delete any effect without a punch, number, highlight, click or surface contact.

Supply the contact frame to event_bus. It subtracts the measured peak offset and checks the bus length. Peak targets in dBFS are −12 for marks, −15 for moves and −9.5 for weight. Mix buses linearly. Use presence to compare each 10 ms window with the voice and listen for masking. Use write_pair to print equal-length dry and designed controls with shared headroom. Meter the encoded delivery separately.

## Voice before music

Keep the raw complete recording. Make at most three new takes for named problems. Never assemble a take sentence by sentence. For narration only, pace_take shortens excess air before applying one uniform tempo factor and returns the updated word spans. Inspect trimmed joins and rebuild every cue from the new alignment. Presenter timing is protected.

Identify the harshest or least intelligible passage, then call voice_chain with its start and the word map. Compare clarity EQ around 300 and 3800 Hz, expansion with protected endings and optional low-mid warmth in sequence. Each A/B recording places the unmodified excerpt first, then 250 ms of silence and the candidate. Listen at matching volume. Preserve pitch. Keep the score ducked during speech.
