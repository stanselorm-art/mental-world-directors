# Brand-driven chapters, title sting and end card

## Contents

1. Bind the identity and keep the craft fixed.
2. Build an original title sting.
3. Mark a real chapter turn.
4. Use the lower-third system.
5. Finish with an end card.
6. Place sound, holds and transitions.
7. Export the same native graphics to Tier A.
8. Review and evidence.

## 1. Bind the identity and keep the craft fixed

The native `title_sting`, `chapter_card`, `lower_third` and `end_card` components
read the film's validated `direction/look_profile.json`. Their display, text
and numeral fonts are actual local licensed files. Palette roles, material,
grain character, corners, edge treatment, line weight, motion personality and
sound identity come from that profile. Content fields contain exact approved
copy and chapter identifiers. They do not contain a second brand theme.

Add the profile reference to the scene, relative to the scene file:

```json
{
  "schema": "mental-world-compositor/1",
  "look_profile": "direction/look_profile.json"
}
```

This is a root-field excerpt; retain the complete scene's dimensions, FPS,
shots, all four semantic roles and transitions. The renderer binds the profile
before validating or drawing layers. A stale font, logo, notice, LUT or profile
hash invalidates a resume. `finishing.json` records the effective shared finish.

A title card is one information plane. Place it inside a shot containing
independent background, midground and foreground groups plus atmosphere.
Animate the camera and appropriate planes at their real depths. Three to five
temporal samples and the same final grade/bloom/halation/vignette/grain stack
remain required. A full-frame title screenshot does not replace those groups.

For the usual `focal_length:1200` camera, z values of `1800`, `0` and `-600`
give camera translation ratios `0.4 : 1 : 2`; compensate initial position and
scale with the formulas in [compositor.md](compositor.md). Keep essential type
inside the applicable format's safe area after projection and motion blur.

## 2. Build an original title sting

The supplied vector mark settles on a small material tile drawn from the
profile's base role. A rule reveals from the accent role while exact film-title
copy remains readable. The mark's horizontal settlement and opacity use the
profile's speed, easing and spatial overshoot. The tile and rule are original
local procedural geometry; they do not reproduce a channel's intro or template.

```json
{
  "id": "film_title",
  "role": "midground",
  "kind": "component",
  "component": "title_sting",
  "size": [1180, 500],
  "font_size": 76,
  "label_size": 28,
  "text": "The Shared Route",
  "subtitle": "An original fictional demonstration",
  "require_logo": true,
  "start_frame": 180,
  "end_frame": 198,
  "x": 960,
  "y": 540,
  "z": 0,
  "keyframes": [
    {"frame": 180, "rotation": -1.5},
    {"frame": 228, "rotation": 0}
  ]
}
```

`text` is required and must be a nonempty string. `subtitle` is optional exact
copy. `require_logo` is a boolean, default `false`. If it is `true`, a missing
licensed profile logo fails. If it is `false` and no logo exists, the component
renders film-title typography and a procedural rule; it does not invent a mark.

When a logo exists, the component loads that exact validated standalone SVG.
The local FFmpeg/librsvg decoder rasterizes its original paths. External
resources, scripts, document entities, embedded image assets and live SVG text
are rejected. The original SVG file is never rewritten, recolored, traced or
recreated with a font. Runtime caches bind rasterization to the source hash and
requested size; they cache the vector pixels, not the mark's moving placement.

The base-colored backing tile makes the actual supplied mark legible without
changing its colors. Inspect the particular official artwork against that tile;
the profile validator cannot infer every logo's intended clear space or variant.
Request the appropriate supplied variant when the mark is unsuitable. Do not
derive an unauthorized reversed or recolored mark. Numeric grade protection
does not certify the combined spatial finish's effect on a visible logo.

The component records `logo_source` with the original path, SHA-256, local
rasterizer, panel/mark bounds and sampled opacity. At full opacity the opaque
mark pixels match the exact source raster before the common film finish.

## 3. Mark a real chapter turn

Use a chapter card when the argument, era, location or question changes. The
chapter number uses the profile's numeral font; the title uses its display font;
the chapter label and optional subtitle use its text font. A short accent rule
reveals on the same global clock. Light accents receive a paper-ink casing when
needed for graphical contrast, retaining the original accent rather than
inventing a darker brand color.

```json
{
  "id": "chapter_two",
  "role": "midground",
  "kind": "component",
  "component": "chapter_card",
  "size": [1080, 480],
  "font_size": 68,
  "label_size": 26,
  "chapter_number": "02",
  "chapter_label": "CHAPTER",
  "text": "The turning point",
  "subtitle": "One decision. A wider effect.",
  "start_frame": 720,
  "end_frame": 736,
  "x": 960,
  "y": 540,
  "z": 0
}
```

`chapter_number` must be an exact nonempty string or a positive integer; the
renderer does not infer chronology. Strings permit an approved `02`, `II` or
other authored identifier. `chapter_label` defaults to `CHAPTER` and may be
replaced with approved localized copy. `text` is required; `subtitle` is optional.
All supplied copy is measured in the selected fonts. Overflow fails and asks
for recomposition instead of shrinking, abbreviating or dropping words.

Keep the title's fully readable period long enough for all relevant copy. An
internal rule reveal does not reset the narrative clock or change the six
transition meanings. The outgoing shot, the chapter turn and the next thought
must remain visible and audible through their actual boundary.

## 4. Use the lower-third system

Use the existing `lower_third` component for a speaker's approved identity or a
short source caption. It shares the same paper/material, text font, accent rule
and contrasting small-text role. It does not infer a person's name, title or
expertise from an image.

```json
{
  "id": "speaker_caption",
  "role": "foreground",
  "kind": "component",
  "component": "lower_third",
  "size": [920, 220],
  "font_size": 42,
  "label_size": 24,
  "text": "Alex Morgan",
  "subtitle": "Fictional project coordinator",
  "x": 620,
  "y": 850,
  "z": -600,
  "scale": 0.5
}
```

This example is explicitly fictional. A real film needs exact authorized copy
and its source. Check the projected rectangle and descenders at native and
phone-preview size. Use ordinary layer keys for entrance, hold and exit; a
component's `start_frame` and `end_frame` are not visibility gates. Avoid placing
credits or labels under platform interface regions in vertical derivatives.

## 5. Finish with an end card

Close the film's argument before presenting a final invitation or attribution.
The end card uses the same exact supplied vector, material tile and rule as the
title sting, with approved final copy and an optional CTA. It does not generate
a web address, social handle or marketing promise.

```json
{
  "id": "closing_card",
  "role": "midground",
  "kind": "component",
  "component": "end_card",
  "size": [1180, 500],
  "font_size": 72,
  "label_size": 26,
  "text": "Keep the route open",
  "subtitle": "An original fictional film",
  "cta": "Explore the project",
  "require_logo": true,
  "start_frame": 1390,
  "end_frame": 1404,
  "x": 960,
  "y": 540,
  "z": 0
}
```

`text` is required. `subtitle` and `cta` are optional strings. `require_logo`
has the same semantics as the title sting. Protect the final readable hold and
the score's actual release. A short final shot needs correspondingly concise
copy and a short settling window; do not reveal a mark after the film has ended.

## 6. Place sound, holds and transitions

All internal component windows use global half-open frames. Missing timing
defaults to `start_frame:0` and an interval of approximately two seconds at the
project FPS. The final settled state is reached at `end_frame - 1`, then held.
Supply explicit windows for real edits. Word cues, if supplied to the title or
end-card main text, must exactly match that text and the approved alignment.

| Event | Sound intent | Placement and profile authority |
|---|---|---|
| `graphic.title_sting` | Short reveal/riser into the brand's sonic identity | Put the sting's decisive event on the visible settlement; use profile timbre, reverb and sting notes. |
| `graphic.chapter_card` | Restrained page/impact turn | Align the accent event with the chapter boundary and score change; avoid masking the opening syllable. |
| `graphic.lower_third` | Quiet paper/object movement | Tie the cue to the actual entrance, with profile organic/digital timbre and conservative voice protection. |
| `graphic.end_card` | Soft closure and sonic identity | Preserve a clean tail at the actual picture endpoint; do not extend the narration measurement to fit music. |

These are editorial intentions, not an independent soundtrack generator. The
component records its `graphic.*` event and profile sound settings; the shared
placement map and sound pipeline choose user-licensed, vendored CC0 or local
procedural audio. Keep the approved BPM equation, complete SFX coverage and
the final measured −14 LUFS / −1 dBTP target. The exact placement map and gain
records are reviewed with the actual mix.

The fixed minimum reading-time starting point remains `0.25 + 0.3 × words`
seconds, with additional time for dense or unfamiliar information. Count the
copy viewers must read, including subtitles and CTAs. Protect this interval
after entrances and through overlaps. A valid component endpoint alone does
not certify the shot's hold, stressed-word cut or 2–4 second meaningful change.

Choose from fade, dissolve, foreground match cut, wipe, iris or passing. Keep
their established ownership and visual meanings; the title sting is a graphic
inside an authored shot, not a seventh transition. Prefer transitions listed
by the brand profile while keeping the narrative reason for each boundary.

## 7. Export the same native graphics to Tier A

`scripts/export_native_plate.py` renders these exact native sources into an
RGBA PNG sequence from the same profile and global cue times. Its local HTML
viewer exposes a promise-returning `renderFrame(globalFrame)` seek function.
The manifest binds profile, code, exact source assets, output dimensions,
integer/rational FPS and every PNG hash. The alpha plates have no independently
invented CSS theme or substituted browser font.

Use the PNGs in an already installed local Tier A compositor or import a
settled static plate as a native image layer. Apply the shared grade and full
finishing once after the final composition. The local viewer demonstrates
source-plate parity; it is not evidence that a particular optional browser,
HyperFrames executable or three.js film render was installed or executed.
See [html-plates.md](html-plates.md) for complete commands and alpha limits.

## 8. Review and evidence

The brand board includes all twelve native components, including these three
new samples, and is a review artifact rather than an approval. Review the real
logo at its smallest projected size, title baseline, paragraph breaks, material
edges, casing around low-contrast accents and all entrance/settlement frames.
Check the complete boundary before and after every chapter.

Keep the source logo and notice, profile hash, exact type identity, frame PNGs,
frame/sample metadata, approved words/cues and sound placement records. Tests
cover original-vector RGB preservation, missing-logo refusal, exact endpoints,
out-of-order determinism and cross-brand palette/font changes. Full-frame
readability, narrative pacing, normal-speed motion and listening remain actual
review tasks. Report anything unreviewed without granting it a score or gate.

This system is original local implementation. No third-party title animation,
channel intro, logo, font outline or external runtime code is copied here.
