# Bundled synthetic narration provenance

`assets/voice/northline-narration.flac` is a newly synthesized reading of the
original forty-word demonstration script in `assets/voice/script.txt`. Northline
is an invented workshop for this example, unrelated to actual companies. This is
the stock **CMU Flite SLT** synthetic voice, with no claim of endorsement,
impersonation, human recording or expressive human performance.

The narration was synthesized locally with the installed Flite 2.2 shared
libraries. `assets/voice/timing.json` preserves their actual SHA256 digests,
the original decoded PCM digest, the bundled FLAC digest, the complete spoken
word inventory and the actual synthesis-engine word/segment timestamps. The
source has **232240 mono samples at 16000 Hz: exactly 14.515 seconds**. No pause,
time stretch or extra word was added to meet a shot count. The runtime resamples
this existing lossless recording to a 48000 Hz unpadded PCM24 WAV and measures it.

Word starts and ends were extracted from the same synthesized utterance using
Flite's `Word → SylStructure → Segment` relations. They are marked
`synthetic_timing`; they are neither ASR recognition nor forced alignment of a
separate recording. They preserve the engine's C-float timestamps and are not
an independent perceptual verification. Their 24 fps quantization uses global
half-open intervals and half-up rounding; sub-frame words are disclosed rather
than artificially lengthened.

## Licences and retained notices

The complete copyright record shipped with the installed `libflite1` package is
retained verbatim in **FLITE-DEBIAN-COPYRIGHT.txt**. Its Flite/CMU sections grant
free use and redistribution under the stated notice, modification and
non-endorsement conditions. The separate CMU/Edinburgh language-component
notice is preserved in that file as well. The package also lists licences for
build tools, packaging and unrelated platform code; this example does not
redistribute those tools or relicense them. In particular, its Debian packaging
GPL notice is not a claim that the original demonstration text is GPL software.

The actual stock voice libraries and weights are **not bundled**. The new FLAC
is a synthesis output, not a copy of the model. No Flite executable, model or
library is needed to run the demo. The local package notice is the provenance
evidence for the installed synthesis tools; a reader should retain it with this
asset. The voice is not an assurance that a production narrator or another voice
model has the same terms.

Primary upstream references, provided for auditing rather than runtime access:

- <https://github.com/festvox/flite>
- <https://github.com/festvox/flite/blob/master/COPYING>
- <https://www.festvox.org/cmu_arctic/>

The original demo text, procedural score and local glue code were authored for
this repository. No third-party song, music loop, human narration or downloaded
sound effect was incorporated. The original CMU authors and their institutions
do not endorse Northline or this project.

## Reproducibility and limits

Production calls `audio_demo.prepare_audio`; it **only decodes the bundled
FLAC through an existing local FFmpeg**. It does not call TTS, acquire a model,
install a package or access the network. Synthesis is an asset-authoring step
that has already been performed, not a hidden production prerequisite.

The raw source was produced with `flite_init`, `register_cmu_us_slt(NULL)`,
`flite_synth_text`, `utt_wave` and `cst_wave_save_riff`. For each Word item,
the preceding Segment's `end` and the last daughter Segment's `end` supply its
recorded interval. The WAV was losslessly encoded using the existing local
FFmpeg: `-c:a flac -compression_level 8 -sample_fmt s16 -map_metadata -1`.
The synthesis libraries were used without modification; the new script,
timing-export glue, FLAC packaging and runtime resampling are this project's
additions. Library identity alone cannot promise bit-identical resynthesis on
all operating systems, so the actual bundled decoded PCM hash is checked.

The source bandwidth and prosody remain those of a compact, stock synthetic
voice. Decode success, measured loudness and word timing are technical evidence;
they do not constitute a listening review or establish a compelling narration
performance. The demonstration must label that limitation in its review.
