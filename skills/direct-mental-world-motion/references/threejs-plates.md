# Optional local three.js plates

## Contents

1. Scope and available tools.
2. Resolve the brand and shared shot contract.
3. Construct a plate and choose its camera.
4. Render from exact frame time.
5. Manage colour, transparency and finishing.
6. Hand plates to the Python compositor.
7. Use the complete Tier B alternative.
8. Review and record the result.
9. Sources and licence.

## 1. Scope and available tools

Use this optional Tier A route for a globe, a spatial map, an inanimate product object or a light-bearing structure whose actual geometry helps explain the script. The ordinary film remains runnable with Python, Pillow, NumPy and FFmpeg. A three.js installation does not increase a shot count or remove any Documentary Grade gate.

Use an existing local Node installation, an existing pinned three.js package and a working local headless browser. Confirm the actual package version and that a representative scene can render before choosing this route. The audited knowledge source targets **three.js r186**, specifically `three@0.186.1`; do not apply its version-specific symbols to a different release without checking the locally installed package. See [production-tiers.md](production-tiers.md) for the existing detector and fallback policy. That detector does not establish availability of this optional three.js/browser route by itself.

Keep browser modules, shaders, textures, fonts and geometry in the project or an existing local package directory. Serve only project-local files when a browser requires a local server. Do not retrieve a module, font, decoder, environment image or example asset during rendering. Record an unavailable package as unavailable and use Section 7. No package installer, account, cloud render or browser editor is part of this route.

## 2. Resolve the brand and shared shot contract

Treat `direction/look_profile.json`, schema `documentary-look-profile/1`, as the brand authority. Its Section 3A builder and validator are the integration contract; this reference does not introduce an independent loader, undocumented command option or a second set of defaults.

Resolve each of the following from that profile before authoring a plate:

| Plate decision | Profile authority |
|---|---|
| Background, visible material colours and emphasis | Palette roles and recorded overrides |
| Print, metal, glass, paper and edge treatment | Texture/material set and component skin |
| Local display/text/numeral font files | Font records, including licence and substitution |
| Camera progression and object response | Motion personality, easing and move-speed settings |
| Reveal choice and handoff | Preferred transitions, interpreted through the existing six meanings |
| Light character and final image treatment | Material direction and finishing parameters |
| Corresponding movement/reveal sounds | Sound identity and the shared sound-placement map |

Pass the resolved values to the authored scene; do not replace them with a default showcase palette, font, material or animation personality. Use the same profile hash for the 3D plate, Python composition, sound, thumbnail and flyer. If the profile changes, invalidate the affected plate and its review evidence.

Keep the original logo as a supplied vector or a faithfully rasterized image at adequate resolution. Do not rebuild its letterforms from a display font, trace a new symbol or attach an unapproved material that changes its identity.

Share the exact FPS, shot start/end frames, hero anchor, camera direction, output dimensions and transition handles with the master ledger. Keep the world, mechanism and explicit message as independently controllable layers. Baking a whole scene into one image and moving it as a unit does not establish three independently moving depth layers.

## 3. Construct a plate and choose its camera

Choose perspective when changing distance should affect apparent size; choose orthographic when a diagram needs stable size relationships. Record field of view or orthographic bounds, camera position, target and clipping planes. Keep the near plane positive and the far plane only as distant as the scene needs.

Model an original object from simple local geometry when possible. Use supplied licensed geometry only with the asset manifest and retained notices. Put geometry, its highlight or receiving surface, and any contact shadow into explicit groups so the material relationship remains clear. A globe is a geometric illustration; boundaries or routes on it need supplied verified geographic data. Never present a fictional outline as a real map.

Set a transparent renderer and transparent clear alpha when exporting a cutout plate. Avoid a full-frame background mesh in that plate. Keep separate passes for a needed shadow or atmosphere instead of flattening them over an arbitrary background.

Place the key light relative to the actual hero or update its target from the hero's exact pose. Inspect the start, greatest excursion and final settled pose. Keep emitters outside the camera frustum unless a visible practical light is part of the shot. A camera orbit must not expose an unlit back, floating label or missing surface.

Treat a light-ray plate as a visual device, not evidence that the browser renderer performs physical volumetric scattering. Record whether it uses actual volumetric integration, geometry or a composited effect.

## 4. Render from exact frame time

Use the master clock, never elapsed wall time. For frame index `f` and rational frame rate `P/Q`, evaluate `t = f * Q / P`. An output range is half-open: `[start_frame, end_frame)`. A plate's local time is derived from the global time and its declared start, not from the number of frames already rendered.

Every camera pose, mesh transform, shader parameter and particle position must be a function of that requested time and the recorded seed. Do not advance position by adding a delta on each call. Seeking frame 80 after frame 240 must give the same frame 80 as a fresh process.

Await local images, fonts, geometry and shader compilation before capturing. Record missing files as errors; a blank texture or substituted font is not a valid fallback. Register a frame's completion only after the renderer has produced its pixels. A promise waiting on a later animation tick is unsuitable for a capture process that controls time itself.

Keep random identities stable: generate an object's initial parameters from its seed and evaluate motion analytically at time `t`. Render repeated frames and out-of-order samples to check determinism. Confirm the same property is not animated by both the plate and the Python compositor.

For actual internally animated 3D, motion blur requires valid sub-frame scene evaluations or verified render-side blur. Blurring a final PNG spatially does not prove the underlying trajectory. For a still 3D plate animated only as a depth plane, use the Python compositor's temporal sampling on that plane.

## 5. Manage colour, transparency and finishing

Use sRGB for authored colour images and display-ready plate PNGs. Mark colour textures with the installed renderer's sRGB colour-space setting; leave normals, roughness, metalness, alpha and other scalar maps in the renderer's data/no-colour-space mode. They do not contain display colours. Inspect embedded colour profiles before loading a supplied raster; the Python compositor's RGBA conversion is not an ICC conversion service.

Perform lighting and spatial effects in the renderer's appropriate linear working space. On the audited WebGL post-processing route, linear effects precede the output conversion; `OutputPass` performs tone mapping and output colour conversion once. An effect requiring display-space input, such as the audited FXAA pass, follows that conversion. Do not apply a second output conversion or assume that every similarly named post-processing route has the same ordering.

Keep the brand grade, global grain, vignette, dust and delivery sharpening in the shared film-finishing pass. A plate should not bake a second full-frame grade or vignette. Record any unavoidable material response or local glow separately. Test brand swatches through the complete plate-to-film route as well as the required grade-only chart; the grade chart does not measure changes caused by lighting.

Prefer lossless RGBA PNG for a still plate. Record straight/unassociated versus premultiplied alpha explicitly. The current compositor expects ordinary straight-alpha RGBA images and internally performs associated-alpha transforms. Do not supply already premultiplied RGB under a straight-alpha label.

Check the plate over contrasting backgrounds and at its final scale. Inspect opaque centres, partially transparent edges, holes and shadow falloff. A nonempty alpha channel can still contain an opaque full-frame rectangle or an edge fringe. Compare native pixels before and after the final encode; a thumbnail is insufficient for this check.

## 6. Hand plates to the Python compositor

The current scene schema in [compositor.md](compositor.md) supports a **static local image** through `kind: "image"` and `path`. Use a separate image layer for each independently movable plate, assign its semantic role and depth, and author its global-frame transforms. Match the visible hero anchor after any contain-fit padding; the centre of the PNG rectangle may differ from the centre of the object.

The current renderer does **not** accept an animated image sequence, a video layer or a filename pattern as an image path. A folder of rendered PNGs is retained source material, not an automatically imported animated plate. Do not invent a sequence option or claim animation that the final film does not contain.

Use still 3D plates with independent compositor movement for the supported handoff. If internal geometric animation is essential, use an already verified complete local Tier A renderer with an explicit tested sequence adapter, or redesign with the Tier B mechanisms below. Report the route actually used. Any new adapter must validate frame coverage, image dimensions, alpha convention, source hashes and fractional-time behaviour before it can satisfy the master motion-blur contract.

Keep original plate dimensions and aspect ratio. Use `fit: "contain"` for a complete object; reserve transparent padding for contact shadows. Stretching is only appropriate when the asset's geometry was designed for it. Keep exact titles, labels and counters as separate native type/components when possible so they remain readable and editable.

## 7. Use the complete Tier B alternative

The fallback uses the existing [Python compositor](compositor.md) and supplied or locally procedural inputs. It retains the story, profile, measured timing and quality requirements.

| Optional 3D intent | Existing Tier B construction | Honest representation |
|---|---|---|
| Globe or map with a route | `shape` circle/ellipse plus independent texture and `map_route` | Flat or 2.5D map; use verified coordinates for a real route |
| Product or physical emblem | Separate `shape`/licensed `image` planes, `shadow`, `rim_light`, depth transforms | Authored 2.5D object, not unseen 3D geometry |
| Camera reveal or parallax stack | `camera.keyframes`, explicit `z` planes and layer transforms | Measured depth-plane parallax |
| Light rays or an atmospheric field | Independent `texture` atmosphere and transparent shapes, with bounded glow | Procedural layered atmosphere |
| Spatial timeline or comparison | `timeline_bar`, `comparison_split`, `counter`, `data_chart` | Information graphics with supplied factual values |
| Documents, quoted evidence or labels | `document_callout`, `newspaper_headline`, `quote_card`, `lower_third` | Native exact-font graphics with recorded sources |

Preserve at least three meaningful depth layers plus atmosphere. Keep the same profile-resolved styling in every component and the same event times in the SFX map. A fallback may change how a mechanism is represented; it must not silently change a factual claim, required shot count or approved brand.

## 8. Review and record the result

Retain the authored source, package/version inventory, local asset licences/hashes, profile hash, exact time range, camera/lighting settings, alpha convention and plate outputs. Test first-frame, mid-action and settled states, then every affected handoff in the final movie.

Verify repeat rendering and reverse-order seeking at selected exact times. Inspect camera motion, edge quality, light coverage, native type, safe areas and factual context. Compare the Tier A and Tier B versions at the same times for semantic and brand consistency; pixel identity is not expected across different renderers.

Run the unchanged shot-design, continuity, choreography and final-evidence requirements on the integrated result. A correctly rendered 3D object or an available browser does not certify a complete film. State untested tooling, unsupported animated-plate imports and unreviewed motion honestly.

## 9. Sources and licence

Techniques summarized in original wording from [CloudAI-X/threejs-skills at commit 0e181866f095b5f06d005133876e926515390d95](https://github.com/CloudAI-X/threejs-skills/tree/0e181866f095b5f06d005133876e926515390d95), inspected through GitHub for this integration:

- [Fundamentals](https://github.com/CloudAI-X/threejs-skills/blob/0e181866f095b5f06d005133876e926515390d95/skills/threejs-fundamentals/SKILL.md): cameras, scene structure and transparent rendering.
- [Textures](https://github.com/CloudAI-X/threejs-skills/blob/0e181866f095b5f06d005133876e926515390d95/skills/threejs-textures/SKILL.md): colour/data texture distinctions.
- [Post-processing](https://github.com/CloudAI-X/threejs-skills/blob/0e181866f095b5f06d005133876e926515390d95/skills/threejs-postprocessing/SKILL.md): linear effects and output-conversion order.

The upstream licence is MIT, copyright 2026 CloudAI-X. Its exact licence text is retained in [third_party/licenses/CloudAI-X-threejs-skills-LICENSE.txt](../../../third_party/licenses/CloudAI-X-threejs-skills-LICENSE.txt). No upstream executable code, example artwork or runtime package is vendored by this guide. See the repository's [SOURCE_NOTES.md](../../../SOURCE_NOTES.md) for adoption scope.
