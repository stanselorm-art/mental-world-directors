# Original synthetic narration

The bundled `narration.flac` is a newly synthesized reading of the original 171-word fictional Aster Relay script. It was authored locally with the already installed stock CMU Flite SLT voice. It is not a human recording, an imitation of a reference narrator or an endorsement by CMU. The original source contains 962,080 mono samples at 16,000 Hz, exactly 60.13 seconds. No padding, pause or time stretch was used to satisfy the requested length or shot-count formula.

`assets/voice/timing.json` records the actual source PCM hash, FLAC hash, full script, engine-library hashes and every synthesis word interval. The lossless FLAC was decoded and compared byte for byte with the synthesized PCM. Word intervals came from the same utterance's Word → SylStructure → Segment relations. Their timing basis is `synthetic_timing`, not recognition or an independently verified forced alignment. First-syllable stress is the stock engine's linguistic flag, not a listening assessment.

The complete matching installed tool notice is retained in `FLITE-DEBIAN-COPYRIGHT.txt`. Its CMU and CMU/Edinburgh permission notices apply to the synthesis tools. Packaging and unrelated platform licences are retained as part of that verbatim evidence; none of those implementations is copied. The synthesizer, executable, libraries and model weights are not redistributed. The new audio is a generated reading of this project's original text.

Ordinary production only decodes the bundled FLAC through existing local FFmpeg. `author_voice_fixture.py` is an optional asset-authoring utility and is never invoked by `run_demo.py`. It fails if the stock local libraries are absent and does not acquire anything. Different voices and human recordings need their own explicit source and rights records.

Stock compact synthesis has limited bandwidth and expressive prosody. Successful decoding, actual word times and measured loudness do not establish compelling narration. No human listening or performance score is asserted in this provenance record.
