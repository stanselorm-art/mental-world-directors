# Author the reading rhythm

Keep one UTF-8 `captions.txt` beside each film. Start a shot with two equals signs, a space and its ID. Each following line is one block. Use two to seven words and no more than two rendered lines. Place a slash where the second line should begin. Wrap one word in asterisks when it carries the idea. The two optional position instructions are `@top` and `@bottom`.

```text
== A
@bottom The *bus* / stops here.
== B
Doors *open* here. @top
```

Break at a clause or just before the picture demonstrates a new word. Read `argument(parse(text))` alone and ask whether the key words convey the point. Pass the approved wording as the second argument to check it on later renders. Store recognition corrections separately in `caption_fixes.json` as an array of objects with zero-based `index`, exact original `from` and replacement token `to`. Use an empty array when no correction is needed. Timing edits belong in the alignment.

Import `caption_craft.load_track(directory, words, fps, mode, total_frames=length)` to validate both files against the final take. It returns half-open frame intervals. Call `paint(image, track, frame, profile, profile_folder, mode)` after the picture grade, before encoding. The profile folder resolves the actual font paths. The text uses only profile ink, ground and accent roles. Do not change the font to squeeze a line in.

Documentary subtitles are off by default. When enabled with `burn=True`, write sentence-case lines, set each block's `burn` flag before scheduling and review the lower title-safe lane. For a branded master use the brand's font and colours, and author the slots. In a vertical cut the current word is bold and earlier words dim. Only the key word receives an accent background, five frames after onset. Lanes alternate by default to leave each block visible at least 800 ms after the last word arrives. Do not cover a mechanism with a previous block. If a lane would collide, change the break and review the pair.

In presenter mode, provide one fixed measured `baseline` to `paint`. Use the chin or microphone line established on that exact clip. Pass up to two indices as `heroes` to the scheduler. Each selected word fills about two thirds of the frame and needs 600 ms before the next word arrives. Every other word gets its own page. Resolve short holds by choosing a better moment in the take.

## Brand limits

Supply `copy_budget` in the brand kit before building the profile. Start with `caption_craft.default_budget()` and replace its example lines, line counts, case, punctuation, width factors and character counts with values from the brand's actual samples. The median warns and the 90th percentile is the ceiling. Use `mixed`, `upper`, `lower` or `sentence` case. Keep each width multiplier at least one. A family name overrides the body, display or caption factor for that face. The actual painted width and advance remain lower bounds.

The text compositor and thumbnail check apply the budget after wrapping. Give standalone text layers a `copy_kind` of `title`, `lower_third`, `label`, `caption` or `thumbnail`. For other drawing routes run `inventory(rows, profile, profile_folder)` on every alternative. Each row supplies kind, exact text including breaks, font role, native pixel size in `px` and available pixel width in `width`. Shorten copy or recompose when it fails. Keep the motion QA type minima unchanged.
