# Independent audio evidence audit — corrected documentary demos

Both corrected final movies meet the measured delivery loudness target. All four exported stems have the expected clock and format; the producer’s actual premaster and master replays match the original PCM payloads exactly. The shared voice payload is identical, while music, SFX and ambience differ between the two verified brand profiles.

**This is a technical evidence audit. No audio was heard or perceptually reviewed, so Sound and Voice remain unverified and no overall quality pass is assigned.**

Verified at: `2026-12-07T12:24:26.486733+00:00`.

## Measured results

| Check | Northvale | Voltcrate |
|---|---:|---:|
| Encoded integrated loudness | -14.00 LUFS | -14.00 LUFS |
| Encoded true peak (meter) | -2.70 dBTP | -2.80 dBTP |
| Conservative true-peak upper bound | -2.65 dBTP | -2.75 dBTP |
| Loudness range | 1.40 LU | 1.40 LU |
| Delivery target: −14 ±1 LUFS, true peak ≤−1 dBTP | Pass | Pass |
| Processed stem samples, each | 2,888,000 | 2,888,000 |
| Premaster replay PCM | Bit exact | Bit exact |
| Master replay PCM | Bit exact | Bit exact |
| Completed supporting artifacts checked | 22 | 22 |
| Authored cue events checked | 216 | 216 |
| Retained supplementary warnings | 82 | 72 |
| Sound / Voice performance | Unverified / unscored | Unverified / unscored |

Each of the four processed stems is stereo PCM24 at 48,000 Hz, starts at sample zero, and contains 2,888,000 samples. That clock equals 1,444 frames at 24 fps (60.166667 seconds). Actual RIFF/WAVE headers and complete PCM payloads were parsed independently; WAVE_FORMAT_EXTENSIBLE PCM headers were normalized to PCM format 1.

The encoded-video measurements come from the saved FFmpeg `ebur128` output bound to the fresh movie hashes. The 0.05 dB allowance accounts for the meter’s 0.1 dB reporting resolution. Replay command logs report successful runs; independently computed original premaster and master PCM hashes equal the producer’s reconstructed PCM hashes. The audit did not repeat the producer’s media operations.

## Brand separation

| Processed stem | Comparison of complete PCM payloads |
|---|---|
| Voice | Identical |
| Music | Different |
| SFX | Different |
| Ambience | Different |

Shared voice PCM SHA-256: `17d1888f1937ac11503d862d8b4919f10d58c793f0b7192bc831dfadf3412541`.

Both the original and relocated cue reports are checked. The original copy is byte identical; the relocated copy changes only confined bus paths and explicit review provenance. SFX, sub and ambience review-bus bytes match their source files. Each cue’s profile binding, pitch, brightness, reverb settings, timing bounds and source declaration are verified.

## Cue coverage and provenance

Each version contains 216 authored events: 50 camera cues, 50 hero cues, 49 graphic reveals, 49 adjacent transitions and 18 kinetic-word cues. S23 intentionally carries the existing data chart across its cut, so it has no invented new graphic-reveal event. These are authored event-map facts, not acoustic or visual detection results.

### Northvale

Selected vendored CC0 assets: `barty-kit-click`, `barty-typing-fs-323432-typing`, `barty-kit-impact`. All used source bytes, Git blob hashes, declared CC0 rights, inventory bindings and retained notice hashes agree. Procedural cues are bound to the local generator hash and recorded integer seeds. Source counts: `{"procedural_local": 167, "vendored_cc0_asset": 49}`.

Profile settings include SFX pitch ratio `0.85`, brightness `0.3`, reflection delay `74 ms`, and decay `0.22`. Profile SHA-256: `675d451637b9a4d05d25130ffa147bd07a6fdcf5a9be961100c3d1ba1799f042`.

The original procedural score uses a `100` BPM composition grid and `126` recorded note events. Its profile identity, exact rational beat grid and rendered-wave hash agree with the mix inputs. All three declared chapter-drop intervals contain zero PCM in the actual original score wave. The named instruments are documented synthesis approximations.

Supplementary warning counts: `{"near_flat_area": 50, "structurally_frozen_run": 32}`. SFX density status: `authored_cues_hash_verified`. Text and logo annotation checks: `unverified` / `unverified`.

Fresh movie SHA-256: `ef093c3e6c49876938499369f2476d5a12de7920c73bd648add5837fd1dac373`.

Producer report: [Northvale audio-review.json](northvale-audio/audio-review.json); SHA-256 `d99e8602e04ba912de17ec4b6c1e30151901eb5bb6aa0b99a929e2af8cf278be`.

### Voltcrate

Selected vendored CC0 assets: `barty-kit-click`, `barty-kit-whoosh`, `barty-typing-fs-323432-typing`, `barty-kit-impact`. All used source bytes, Git blob hashes, declared CC0 rights, inventory bindings and retained notice hashes agree. Procedural cues are bound to the local generator hash and recorded integer seeds. Source counts: `{"procedural_local": 118, "vendored_cc0_asset": 98}`.

Profile settings include SFX pitch ratio `1.2`, brightness `0.85`, reflection delay `22 ms`, and decay `0.1`. Profile SHA-256: `a7945a0517ad1580d60f01bbc27601334f275eca842267bdef0c1716507b064b`.

The original procedural score uses a `140` BPM composition grid and `596` recorded note events. Its profile identity, exact rational beat grid and rendered-wave hash agree with the mix inputs. All three declared chapter-drop intervals contain zero PCM in the actual original score wave. The named instruments are documented synthesis approximations.

Supplementary warning counts: `{"near_flat_area": 50, "structurally_frozen_run": 22}`. SFX density status: `authored_cues_hash_verified`. Text and logo annotation checks: `unverified` / `unverified`.

Fresh movie SHA-256: `394f0bb1768dba80a644bb4401a7a61466e8d36476c8b7fb3f8b36c25c80454a`.

Producer report: [Voltcrate audio-review.json](voltcrate-audio/audio-review.json); SHA-256 `34024d08caefded34cdf8368db4e92306d20f296182711f00720f79d76bc65cb`.

## Verification scope and limits

- No audio was heard or perceptually inspected. Sound craft and Voice performance remain unverified and unscored.
- The parent attempted a local four-second audition; the tool returned "audio content omitted because you do not support audio input". No listening conclusion follows from that attempt.
- The producer performed the actual stem summing and mastering replay. This independent audit read its successful command logs and compared recorded reconstruction hashes with independently parsed source PCM payloads; it did not repeat the media operations.
- Event counts verify the authored scene/cue map, timing bounds and source provenance. They do not prove perceived synchronization, musicality, intelligibility or sound design quality.
- Score tempo is an authored composition-grid value, not a perceptual BPM measurement. Named instruments are procedural approximations; no recorded instrumental performance is claimed.
- Supplementary stillness and flat-layer warnings are retained for review. They do not assign a quality score or establish that a shot fails.
- Supplementary text and logo contrast annotations are unavailable; those automated checks remain unverified. Separate actual visual reviews are outside this audio audit.
- The final AAC meter reports one decimal place. The conservative true-peak bound adds half that resolution (0.05 dB) before comparison with the −1 dBTP ceiling.
- No native frame evidence was re-extracted or copied by the audio verifier; original pipeline reviews and first-run outputs remain separate.

The accompanying [independent-audio-audit.json](independent-audio-audit.json) retains the complete checked movie, stem, profile, selected-source and supporting-artifact records, plus the exact numeric measurements and reconstruction filters. Movie and producer-report hashes were rechecked immediately before this combined audit was written.
