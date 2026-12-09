# Tool routing for motion production

Choose an **already available local tool** to solve a named shot requirement after the art direction is clear. Start with `production-tiers.md` and the actual environment report; Tier B supplies the Python/Pillow/NumPy/FFmpeg route when an advanced renderer is unavailable. Verify installed versions, interfaces, runtime dependencies and permission for this project's use before integration. The December 2026 source audit below is a starting point, not a promise of an available runtime.

Do not add a generation service, account, credential, server or paid production dependency. Still-image sourcing follows the explicit exception in `image-sourcing-adapters.md`: prefer the host's built-in generator for illustrative subjects and licensed web images for factual subjects. Only an existing image connection may be used, with approval before its first paid call and the expected image count disclosed. Video, voice and music generation services remain excluded. External host skills are optional when already present. Do not acquire packages, browsers, model weights or repositories during production, and do not use `npx` as an implicit installer. After sourcing, all rendering uses local files. A refusal or missing optional provider selects the licensed/procedural fallback and records the change without cutting shots.

| Tool/source | Use when | Integration and limits |
|---|---|---|
| Remotion | Exact typography, editorial timing, masks, collage planes, repeatable rendering and editable React scenes | Verify already installed compatible packages, browser/binaries and the applicable licence. Read `remotion-production.md`; any external Remotion skills are optional. Preserve true asset separation and authored choreography. |
| Video Shotcraft | A concrete camera, object or transition recipe helps a scene | Study and adapt selected recipes, including their full helper dependencies; do not import its product-UI identity. Match real references with rendered frames and test the resulting edit. |
| librosa | Duration, onsets, energy or beat analysis is needed offline | It analyzes audio; it does not narrate, compose or master. PCM sample count remains exact for narration duration. Keep the authored BPM grid and semantic word cues authoritative. |
| Manim Community | A numerical or geometric transformation is more clearly implemented as a specialist insert | Render a branded element/scene with declared FPS, dimensions and alpha handling, then compose it into the one master timeline. Simple native SVG may be sufficient. |
| React Three Rapier | Weight, collisions or joints are necessary to the visible argument | Bake body transforms or reset/replay deterministic snapshots for arbitrary frame seeks. A fixed step alone does not guarantee frame-order independence. |
| PixelFX | A deliberately selected pixel-art effect fits the established world and story | Bake an effect to a sprite sheet with seed/palette/timing; avoid live mutable state. Pixel-game styling and stock characters are not default Spearix assets. |
| Lemo Opuscar | A material example or isolated compatible rendering helper is useful | Treat its frame renderer as an alternative, not a second compulsory pipeline. Study material behavior selectively. Do not vendor its documentation catalogue into this plugin. |

## Selected integration details

**Video Shotcraft:** inspect `demos/camera/depth-layer-moves/MultiplaneReal.tsx`, `demos/camera/space-camera-moves/ExplodedView.tsx`, `demos/opening/text-as-mask/TextAsMask.tsx`, `demos/transition/line-carry-transition/LineCarryTransition.tsx` and `demos/typography/type-assembly-moves/TextOnPath.tsx` when those movements serve a shot. They import fixture helpers and are not standalone components. Its repository root package is a test harness; the rendering template has a separate package. Preserve action and reading phases instead of compressing every complete recipe into the same short shot. A foreground object aperture can suit a thin-stroked brand font better than a giant text mask.

**librosa:** `get_duration(path=...)`, `load(..., sr=None)`, `onset.onset_detect`, `feature.rms` and `beat.beat_track` are useful analysis routes. `bpm=140.0` supplies tempo; `start_bpm=140.0` is only an initial estimate. RMS is not integrated loudness or true peak. Check the pinned release's Python requirement rather than installing development main indiscriminately.

**Manim:** use the Community API, not the different `3b1b/manim` API. `Scene`, `Text`, `SVGMobject`, transformations and trackers can represent exact relationships. Validate the exported clip and font behavior. Account for Cairo/Pango and optional LaTeX only when actually required.

**Rapier:** match React/Fiber/Rapier major versions. Use fixed simulation steps and a stored seed/state; precompute per-frame translations and rotations when possible. Test direct late-frame rendering, backward seeking and sequential rendering for consistent results. Do not use a free-running physics clock in an offline film.

**PixelFX:** inspect the chosen effect and dependencies, configure seed/palette, bake through its renderer when available, then use frame-indexed sprite data. Inspect source-specific asset notices. Do not introduce its gallery font or human/character sprites automatically.

**Lemo:** its deterministic `window.render(t)`/readiness contract can inform a compatible adapter, but a Remotion project does not need a redundant renderer. Keep any selected MIT code and notices isolated. Write original reusable guidance for this skill and use links for its separately licensed documentation.

## Licensing and provenance

| Source | Inspected license and action |
|---|---|
| https://github.com/Vincentwei1021/video-shotcraft | Apache-2.0. Retain relevant license/notices and mark adapted code. References to external films do not license their footage or branding. |
| https://github.com/librosa/librosa | ISC. Retain notices when distributing source. |
| https://github.com/ManimCommunity/manim | MIT, including upstream and Community notices. |
| https://github.com/pmndrs/react-three-rapier | MIT. Check bundled runtime and assets as well. |
| https://github.com/patch-gg/pixelfx | MIT code with third-party adaptation notices. Its Patch Pixel gallery font is excluded; use approved brand fonts. |
| https://github.com/lemomo-ai/lemo-opuscar | Split license: MIT code, CC BY-NC documents, CC BY demo media with exclusions. Extra permission covers making/delivering one's own films, including client films; it does not grant unrestricted documentation redistribution in a commercial plugin. |
| https://www.remotion.dev/docs/license | Remotion has separate terms. An example repository's license does not relicense Remotion. |

Record the actual selected local version/commit, used files, changes, asset provenance and notices in the project. Verify the installed version's licence rather than treating this historical table as permission for every later version or use. Remotion has its own [licensing terms](https://www.remotion.dev/docs/license); use it only when this project is permitted without adding a paid dependency, otherwise select Tier B. Do not bundle unused repositories, model weights or sample libraries. No listed source authorizes purchases, credential collection or bypassing access controls. A failed optional tool does not justify silently claiming it was used.

## Supplied builder adaptations

The uploaded Shot Builder contributes reusable object/world reference planning; Motion Builder contributes a consistent motion sheet and causal action grammar; Remotion Builder contributes a canonical scene system and per-beat choreography. Preserve these practices while replacing incompatible defaults with the current brief.

Do not rely on the supplied `sync.py` as a complete final validator: the inspected implementation did not enforce all advertised narration coverage, cue-bound and final-settle checks. Use this skill's actual measured timeline/choreography helpers and inspect the render. Verify that editable controls influence output; declarations and labels alone do not establish functionality. The uploads' claimed external component collections are not included assets.
