# Local assets and production tiers for still artwork

Use this reference independently of the motion skill. A flyer is a completed still composition with exact copy, meaningful layers and editable source. Documentary Grade applies a craft standard to those materials and their actual presentation; it does not add a narration file, BPM, shot-count formula, camera animation or transition schedule to a static task. Apply the subject policy in `style-modes.md` separately: `mental_world` remains the default and `documentary` requires an actual explicit selection.

## Select a usable local tier

Inspect installed tools and available project assets before promising an output. Verify a small real export with the selected tool, the required font and the intended image format; finding an executable alone does not prove the workflow works. Choose the highest usable tier for the requested result and record the tools/versions, source paths, output dimensions and limitations in the production manifest.

| Tier | Available capability | Still workflow and honest delivery |
| --- | --- | --- |
| **A — Studio** | An installed, usable local studio renderer such as Blender 4.2+, with the required local scene/assets; local layout tools for precise type and final output. | Render original 3D object/material plates or prepare supplied assets, then compose the background, midground, foreground and exact text. Deliver the rendered still plus the actual editable scene/layout and packaged permitted assets. A GPU is optional. |
| **B — Local still production** | System Python with Pillow; NumPy when the chosen texture/effect implementation needs it, plus exact local font files and any supplied assets. | Construct seeded textures, geometric objects, masks, shadows and light with local code; composite supplied rights-cleared images where appropriate. Keep copy, vector geometry and masks editable, then render and inspect the actual PNG. Pillow-only implementations may be used when NumPy is unavailable; record the actual tools. |
| **C — Plan only** | No usable image renderer, or a required asset/font/output capability blocks a faithful final result. | Deliver the complete brief, exact copy, brand decisions, eleven-section specification, layer/composition plan, asset requirements and a reproducible source/render package to the extent possible. Produce clearly labelled previews only when a renderer exists. State the specific unresolved dependency and do not call the package a finished flyer. |

Do not require Blender, Node, FFmpeg, the motion compositor or a special host integration to perform basic flyer planning, source checks or the existing Python layout check. A still does not require FFmpeg. The standalone `scripts/brand_engine.py` computes confirmed ordered brand descriptors, font classifications and aesthetic matches using Python's standard library and the same hashed JSON tables as the unchanged JavaScript engine. Its local fixed-catalogue ordering file preserves the reference English collation; palette/record selection is not approximated. Keep its `runtime_provenance()` record with the result, or retain confirmed values/verified prior results with their exact ordered inputs and source/version. Source changes or an unavailable exact preset require an explicit resolution; never infer a full match from partial evidence or claim an unexecuted run.

Use system Python to prepare textures before a Blender render: Blender's bundled Python must not be assumed to contain Pillow or NumPy. Have the Blender scene load the prepared files. Render the hero with coherent light and inspect its actual pose, contact and silhouette before final compositing. For PDF, use a suitable already available host skill or local exporter; preserve the distinction between a digital RGB proof and a printer-approved, profiled delivery.

## Follow the asset priority and fallback

1. **Retain confirmed identity.** Use the original approved logo and exact licensed font files. Preserve palette values, font roles, proportions and clear space. Do not generate a substitute logo, infer a font licence from a filename or silently fall back to a lookalike typeface.
2. **Use the user's supplied assets when they fit the authorized brief.** Check actual file availability, resolution, content, rights and modification restrictions. A supplied photograph, stock asset or scan is not automatically cleared merely because it is present.
3. **Build missing nonfactual elements locally.** Use Pillow/NumPy, SVG geometry or an available local 3D renderer for original objects, world textures and diagrams. Paper fibres, card, print patterns, dust, light and depth cues can be procedural. Record seeds, numeric parameters and source code so the result can be reproduced. An original decorative document must not invent a genuine archival source, endorsement or historical event.
4. **Resolve a concrete missing requirement honestly.** Continue independent composition and source work, then identify the exact missing original, permission or tool needed. If an exact brand font is absent, request the approved font or an explicitly authorized substitution; a temporary diagnostic font is a labelled proof, not a final brand delivery. A purely local object/word solution can replace a missing illustrative asset when it still expresses the authorized message.

For still imagery, use the host's built-in image generation for fictional/illustrative subjects and verified licensed web images for real subjects before the procedural fallback. Record every needed image in `image_plan.json`, complete every row and retain a `CREDITS.md` with source pages, creators, licences, evidence and derivative operations. The motion companion's `references/image-sourcing-adapters.md` and `scripts/image_provider.py` provide a reusable implementation when available; a standalone flyer can retain the same records directly. An existing connected image provider requires approval before its first paid call, including the expected image count. Never add services, accounts, credentials or servers; video, voice and music generation remain excluded. A refusal or provider limit changes the recorded source, not the promised composition. Run composition offline after sourcing. Do not fetch packages, fonts or model weights automatically. An optional local cutout model requires existing weights and confirmed permission. Public-web images are usable only after their individual licence and intended-use checks; a search result is not permission.

## Keep a local source and rights ledger

Keep originals unchanged and derivatives separately named. Preserve these fields in the brief, layout manifest or a project-local source ledger; the records require no external service or motion companion:

| Record | Required content |
| --- | --- |
| Identity and role | Asset ID, project-relative path, kind and intended background/midground/foreground/identity role. Distinguish retained original logos/fonts from new artwork. |
| Source | Actual creator/source, supplied origin or local procedural method, original filename and SHA-256 of the real bytes. Record unknown details as unknown. |
| Rights | Owned, licensed or public-domain basis with the actual permission/licence evidence; intended use, allowed modifications, commercial-use conditions and required attribution. Keep a specific ownership declaration for newly authored work, without pretending a declaration is independently verified legal proof. |
| Derivative | Parent source ID/hash, derivative path/hash, crop/mask/edit operations and their effect on meaning. Keep photographic source context and any disclosure record required by `style-modes.md`. |
| Reproducibility | For procedural work, retain code, seed, parameters, tool versions and material/finishing choices. |
| Review | Actual saved image reviewed, reviewer/observations, permission/context limitations and corrections. File hashes establish byte identity, not ownership, authenticity, factual truth or beauty. |

Use actual bytes for hashes. For example, system Python can record a file without invoking a shell or a network service:

```python
from hashlib import sha256
from pathlib import Path

def asset_digest(path):
    source = Path(path)
    if not source.is_file():
        raise ValueError(f"Missing local asset: {source}")
    digest = sha256()
    with source.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
```

For rights-cleared real-person photographs, preserve and compare the authentic original. Cutouts must remain faithful to the supported appearance, action and context. A clearly nonphotographic, truthful illustrative reconstruction uses its own artwork rights plus supported identity/action/context evidence and a readable reconstruction label. Never manufacture a real-person photograph or use a label to excuse a false action. People remain disallowed as protagonists in default `mental_world` mode.

## Preserve freshness and editability

An explicit brand-new-elements brief excludes earlier generated artwork and its derivatives, including crops, recolours, traces, flattened composites and generated-image inputs. Begin new object/world art from new local construction or newly authorized source material, while retaining original supplied logos/fonts and confirmed brand identity separately. A new seed or changed colour alone does not establish a new concept. Matching adaptations may reuse only specifically authorized artwork and must identify the source and adaptation honestly. Follow `fresh-artwork-and-approved-style.md` and `composition-variety.md`.

Compose semantic layers separately, using meaningful light, material, occlusion, support and contact; a background texture pasted behind unrelated decoration is insufficient. Keep one clear hero, an explanatory midground and an intentional world background. Use subtle texture and atmospheric depth where the world calls for them, protect exact copy from ornament and blur, and keep intentional negative space purposeful. Inspect physical contact using visible material edges rather than transparent image bounds. Record finishing choices, preserve recognizable brand colours and inspect the actual full-resolution and reduced-size artwork.

Keep real text, geometry, masks and image layers in the source. Package or embed assets and fonts only as their licences permit; when redistribution is restricted, identify the precise dependency and the source's resulting portability limit. A PNG alone is flattened artwork; an SVG/PDF is not a native Photoshop/Illustrator file. Missing assets, missing fonts and unexecuted renders must remain visible in the report.

## Check and deliver independently

Run the included `scripts/check_flyer.py` with the schema and exact command in `flyer-layout-manifest.md`. It uses Python's standard library and checks declared dimensions, copy/fonts/assets and supported source structures; it is not a raster renderer, a subject-mode validator or a rights/beauty/readability certificate. Apply `style-modes.md` and `production-qa.md` through source review and inspection of the saved image even when the checker succeeds. Compare all promised concepts together and inspect each individually; do not count format adaptations as new concepts.

Save the completed PNG, actual editable source, copy/specification, packaged permitted assets and review/provenance records in the project output folder. Give the user the paths using the host's normal file-delivery method and display the finished image when supported. State the actual tier, tool path/versions, performed checks and remaining limitations. If the result is Tier C, explicitly call it a plan or render package. Animation uses the separate motion workflow and its shot-count, uniqueness and continuity gates only when an animated deliverable is requested.
