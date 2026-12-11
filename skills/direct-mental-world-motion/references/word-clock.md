# Voice-driven motion

Load the final alignment from `align_words.py`. Keep its recognition or approximation status with the film. Rebuild the clock each time the take changes. Before designing a shot, call `clock.retime(plan_timing.build_plan(...))`. This preserves the total and section edges, but moves interior cuts to the nearest silent frame in a gap of at least 150 ms within half a second. Inspect every retained exception and give its editorial reason in the ledger.

```python
from word_clock import WordClock, crossing
clock = WordClock(alignment["words"], "30000/1001")
contact = clock.cue("seal#2")
draw_from = clock.ends_on("seal#2", 12)
first_visible = clock.reveal("seal#2")
finish = clock.counter_end("arrives")
flip = draw_from + crossing(counter_samples, approved_threshold)
```

Use global frame numbers. A negative preparation time requires a longer lead or an earlier setup shot. Never truncate the build silently. The reveal lead is about 80 ms, with a floor at frame zero. Address repeated tokens by one-based occurrence or use the zero-based alignment index in Python. End the counter at or before the final visible frame of its sentence. Change its colour from the samples crossing the actual threshold.

In a Tier B scene, supply `word_alignment` as the alignment object or its word list. On a camera or layer pose, replace the frame with `"word_sync": {"lands_on": "seal#2"}`. For a preceding pose use `{"ends_on": "seal#2", "duration_frames": 12}` inside that field. For text use `{"reveal_on": "seal#2"}`. The renderer resolves these before geometry validation, then prepares an opaque incoming plane six frames ahead. Keep all gestures on the same clock across both halves of a transition. Use the scene's existing transition meaning and match its anchor. A layer's optional `word_seed` names a stable random stream under its shot ID.

For Tier A import `wordClock` from `scripts/word_clock.mjs`. Call it with the same alignment and FPS. Use `prepare(cut)` to mount the covered next composition, and `cue`, `ends_on`, `reveal` and `counter_end` for its poses. No wall-clock timers are involved.

The Tier B `compositor.word_motion` kit samples blur, overshoot, path exposure, type-on, count, stagger, colour, drawn lines and a resting cursor. Use brand colours from the profile. Choose a trajectory and reach from the profile's motion settings. For particle sampling call `seeded(shot_id, property_name, particle_index)` once per independently sampled property. Always retain the actual number when adding counter jitter.
