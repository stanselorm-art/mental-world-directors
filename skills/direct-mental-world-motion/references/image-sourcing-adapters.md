# Images for a complete documentary collage

Plan the images the story needs, then obtain every planned image. A provider's availability does not change the shot-count formula or excuse missing scenes. Keep the fixed Documentary Grade craft contract and use the active `look_profile.json` for the variable brand appearance.

Prompt and neutral-background concepts are adapted in original English from Paul Dantas's `99phx/documentary-collage-motion`, `references/06-assets-and-prompts.md`, commit `c2c32f4f26680fad736008cfea066403c24473c7`. The MIT notice is retained at `third_party/documentary-collage-motion/LICENSE`. No source acquisition script or assumption that an archive is automatically public domain is adopted.

## Select an available provider honestly

For illustrative or fictional imagery, prefer supplied assets, the host's built-in image tool, licensed web imagery, an already installed and enabled image provider, an already installed local model, then procedural illustration. For real subjects, use supplied or licensed web imagery. When neither is available, provide a visibly illustrative procedural substitute and disclose it on screen. The user's own people, places, logos and products should use the user's supplied material whenever available.

The provider module does not discover a host tool by guessing an executable or contacting a service. The host records its observed capabilities explicitly. `detect_providers()` can run using the standard library alone. Pillow, NumPy, profile validation and image processing load only when an image is actually prepared. Local model packages are optional; no model is downloaded by this route.

A capability manifest has this shape:

```json
{
  "schema": "documentary-image-capabilities/1",
  "providers": [
    {
      "id": "host_image",
      "kind": "host",
      "name": "Host built-in image tool",
      "available": true,
      "observed_in_session": true,
      "evidence": "The host observed its built-in image tool in this session.",
      "mode": "handoff",
      "paid": false
    }
  ]
}
```

Supported kinds are `host`, `web`, `connector` and `local_model`; the local procedural route is always added. Mode is `callback` or `handoff`. Declare `paid` as a JSON boolean for each provider. An omitted, numeric or quoted value makes the provider unavailable. A callback is available only when the caller supplies a callable under the matching provider id. A connector or local model also needs `already_installed: true` and `enabled: true`. These fields record current observations; they do not configure or install anything.

Do not label a provider available merely because this document describes it. If it disappears, record the observed failure and continue through the remaining providers. The built-in tool may be available to the agent while being inaccessible to Python; use the handoff below in that situation.

## One interface and one durable image plan

The basic interface is:

```python
request_image(
    purpose, prompt, aspect, size, cutout_ready,
    look_profile, out_path, *, session=None, **options
)
```

It returns `status`, `path`, `provider`, `prompt_used` and provenance when complete. An external handoff returns `status: awaiting_external_result`, the exact request and no output path. Pending work is not a successful image.

For a project, use `ImageSession`:

```python
from image_provider import ImageSession

session = ImageSession(
    "outputs/northvale-images",
    capabilities="image-capabilities.json",
    project_use="commercial",
    generation_enabled=True,
)
rows = [
    {
        "id": "dispatch-parcel",
        "shot_id": "S01",
        "purpose": "cutout_object",
        "template": "cutout_object",
        "prompt": "An unbranded delivery parcel with physical folds and paper tape",
        "aspect": "1:1",
        "size": [1024, 1024],
        "cutout_ready": True,
        "subject_kind": "fictional",
        "subject_type": "object",
        "out_path": "images/dispatch-parcel.png",
    }
]
plan = session.create_plan(rows, look_profile="outputs/northvale/look_profile.json")
print(plan["total_images"])
# Show the complete image list and count to the user before production.
progress = session.run_plan(look_profile="outputs/northvale/look_profile.json")
```

Create the plan after the shot ledger has been approved. Add one row for every required cutout, plate, document, texture and packaging hero. There is no imposed image-count limit. Larger films commonly need many dozens of distinct assets; the story and uniqueness gate determine the list. A per-file byte budget and pixel bounds protect an individual operation, not the total image supply.

The session writes `image_plan.json` atomically after each result. It records chosen providers, exact requests, attempts, actual output hashes and explained substitutions. Resume with the same rows, profile and project-use settings. Completed images are rehashed and skipped; changed output bytes, changed plan inputs or a different profile fail instead of quietly becoming a new production. Use a new plan for intentional creative changes. If `provenance.json` or `CREDITS.md` is missing, the session reconstructs the missing file from retained records. It checks completed image hashes before rebuilding lost provenance. A conflict with an existing file stops the resume and preserves the conflicting file for inspection.

Use separate project directories for different brands and generation-enabled/disabled runs. A procedural-only run sets `generation_enabled=False` and supplies no web rows or web capability. Disabling generation by itself still permits properly licensed web images when explicitly provided.

## Host-tool handoff and injected adapters

For a handoff, run the plan to write `handoffs/<id>.request.json`. The agent reads the exact `request.prompt_used`, dimensions, purpose and subject declarations, then performs the already available host image-tool operation. Save the actual returned image locally. The result JSON has schema `documentary-image-result/1`, the original `request_sha256`, the actual local `path`, exact `prompt_used`, observed `provider_name`, acquisition date and any returned seed. Do not invent a seed or a tool execution.

Build a result from the recorded request rather than retyping its prompt:

```python
import json
from pathlib import Path

pending = json.loads(Path("outputs/northvale-images/handoffs/dispatch-parcel.request.json").read_text())
request = pending["request"]
result = {
    "schema": "documentary-image-result/1",
    "request_sha256": request["request_sha256"],
    "path": "outputs/actual-host-result.png",
    "prompt_used": request["prompt_used"],
    "provider_name": "Host built-in image tool",
}
# Run this only after the host has actually produced the file above.
completed = session.complete_handoff(
    "dispatch-parcel", result,
    look_profile="outputs/northvale/look_profile.json",
)
```

A refusal result uses the same schema/hash with `status: refused` and the actual `reason`. Completing that handoff records the refusal and resumes the remaining provider order. A generation refusal or rate limit must not remove an image row or shorten the film. Where appropriate, source a cleared web image; otherwise finish the row procedurally. The plan's final `substitutions` array identifies every such change. The plan updates after each handoff, including a web handoff that completes after a host refusal. The pending provider, request and attempt history must match the plan. A later user-requested upgrade gets a new plan/version; the prior production remains reviewable.

For in-process integration, pass `adapters={provider_id: callable}` to `ImageSession`. The callable receives a copy of the exact request and returns an actual local `path`, `prompt_used`, provider name and any seed/date. A web callable instead returns `path` and complete `rights` metadata. Raise `ProviderRefused` with the actual refusal or return `status: refused` with a reason. Programming errors and invalid evidence fail visibly; they are not relabelled as a provider outage.

Generated inputs are fresh by default. `input_images` requires `reuse_approved=True` based on the user's explicit approval, and every input is hash recorded. Do not send a previous generation back to a provider without that approval.

## Paid providers

A provider marked `paid: true` is never called without a confirmation tied to the current complete plan and its image total. Present that total and the proposed existing provider before the first paid operation. Record the user's actual response with:

```python
session.confirm_paid_images(
    "connected_image_provider",
    expected_image_count=plan["total_images"],
    actor="user",
    confirmation="The user's actual confirmation, recorded from this conversation.",
)
```

Record only the response the user actually gave. The session cannot authenticate the speaker. Each paid callback or handoff must still match the planned provider declaration, image count and an outstanding row's exact request, including the prompt, asset ID, shot, dimensions and destination. An extra or changed request is outside that approval. If approval is absent, the session records why the paid route was skipped and continues with the available fallback. A new plan requires a new matching confirmation. Do not add providers, accounts or paid services as part of production.

## Prompt templates and useful procedural counterparts

All seven templates inject the active palette roles, paper/surface/edge/grain material settings and grade-derived lighting tints. Every prompt prohibits text, letters, numbers, logos, trademarks and watermarks. Set readable copy as real compositor type. Cutout-ready prompts request a flat uniform neutral `#808080` background, generous margins and no background shadow or floor.

| Template | Composition | Local fallback |
| --- | --- | --- |
| `cutout_character` | A clearly fictional full-body figure, crisp rim lighting, generous margins; usually 3:4 | An original articulated paper figure with separate garment, head and held prop shapes |
| `cutout_object` | One unbranded object in three-quarter view, real material detail; 1:1 or 3:4 | An original folded parcel, physical stamp or unlettered circular instrument selected from the subject prompt |
| `cutout_hand` | Top-down illustrative hand performing the specified action | A shaped paper hand holding an unlettered pen |
| `diorama_plate` | One-point perspective, atmosphere, empty open foreground; 16:9 master | Invented architectural depth, floor perspective, side structures and haze |
| `paper_surface` | Fine fibres and restrained stains, flat illumination, clear centre | Brand-tinted multi-scale fibre/noise paper for documents and compositor type |
| `flatlay_desk` | Props only at the outer edges, centre approximately 65% clear, diagonal-light intent | Tactile brand-tinted desk with edge-confined papers and round props |
| `crumple_sprite` | Crisp crumpled-paper silhouette and internal folds | Original irregular paper outline and folded shaded facets |

The procedural interpretation is recorded explicitly. It is an illustrative substitute, not an exact photograph or proof that a requested real object was photographed. Inspect it and improve the scene when its meaning or craft falls short. No fallback automatically receives a visual pass.

## Author a scene-specific procedural drawing

The default procedural templates remain useful for general substitutes. A film may need exact original drawings such as a particular machine, an occluder or a visual metaphor. Inject an explicit Python drawing callable into `ImageSession` and put a `procedural_recipe` object on each row that needs it. The drawing still runs under provider kind `procedural`; it is never labelled as a user photograph or a generated model result.

```python
from pathlib import Path
from film_drawings import draw_asset

factory = {
    "id": "film-original-art",
    "version": "1",
    "description": "Original drawings for the film's approved prop list",
    "render": draw_asset,
    "source_files": [Path("film_drawings.py"), Path("prop_recipes.json")],
}
session = ImageSession("outputs/film-images", generation_enabled=False,
                       procedural_factory=factory)
```

`draw_asset(request, profile, target)` writes the exact requested PNG and returns `{"path": str(target), "interpretation": "Description of the actual drawing"}`. It reads its dimensions from `request["size"]`, its recipe from `request["procedural_recipe"]`, and all colours, type and materials from the supplied profile. Use the same drawing route as a fallback in generation-enabled plans. External provider refusals remain recorded separately from the eventual illustration.

The factory's id, version, description, callable bytecode, source and declared local dependencies are hashed into the request and plan. Use a module-level function without hidden closure state. Declare every implementation, recipe and asset dependency; this mechanism does not infer a Python dependency graph. Exact implementation copies are preserved under `procedural_sources/` and linked from image provenance. Source changes before or during drawing, altered retained copies, changed recipes and mismatched resume settings fail visibly. The output path must remain the exact target inside the image project. Do not treat an implementation exception as a provider outage.

Recipes are JSON data, with finite numbers and no imports or executable snippets. The command-line plan does not import a module named in JSON. A host integrates its already reviewed callable through the Python API. Rows without `procedural_recipe` continue using the existing template implementation; their plan contracts and pixels are unchanged.

## Factual subjects and marks

Classify each row as `real`, `illustrative` or `fictional`, and declare its subject type. Generation is disabled for every real subject, including people, places, events, objects and genuine documents. Use a cleared real source, or a visibly illustrative symbolic fallback. The latter records `on_screen_label_required: true` so factual films disclose the reconstruction. Generated people are fictional; generated paper never pretends to be a genuine court record, patent or newspaper. Invented document mastheads, if needed, are composed as real type separately.

Logos are outside the generation route. Use the user's supplied vector through the existing brand-profile asset validation. Do not make a replacement logo, generate another company's trademark, or silently redraw a supplied mark.

## Licensed web images

Search and inspect the individual source page and its licence before downloading. General search-result presence is not permission. Prefer public-domain/CC0 collections and correctly licensed CC BY or CC BY-SA images; Unsplash, Pexels and Pixabay may be used under their own applicable terms. An archive.org item needs its actual licence field recorded and consistent with the declared licence. Do not infer public-domain status from its host or collection name.

`register_web_image()` checks a real local image plus:

- Source page URL, direct file URL, author, licence name and licence URL.
- Retrieval date and a locally saved rights/permission page with its SHA-256.
- Actual or intended edits and commercial/noncommercial project use.
- Any applicable portrait release and source-use restrictions.

Use `metadata` with those fields, or the named arguments. A `rights_evidence` record contains `path`, `sha256` and optionally `size_bytes`; obtain these from the actual saved page. A callback or provided web row uses `web={"path": image_path, "metadata": metadata}`. The provider rechecks permissions for pregrading and collage even if the source was initially registered unmodified.

Inspect the image for stock watermarks and reject previews. Declare a visible watermark with `watermarked: true`, `watermarked_stock: true` or `has_watermark: true`. The provider refuses any of these flags before download or registration. This check relies on the caller's inspection of the source. Record exact Creative Commons versions, including CC BY or BY-SA 2.5 when applicable. Missing or unknown terms and all-rights-reserved material fail. Noncommercial restrictions fail in commercial or brand work. No-derivatives material fails when edited. Editorial-only material fails in commercial/brand use. Identifiable private individuals are rejected in the web route; advertising use of an identifiable public figure needs recorded release evidence. The user's own website images require an explicit ownership/use declaration and its local evidence. An unchanged factual-commentary logo has a narrow registration route; the derived image pipeline does not treat it as a reusable generated mark.

The optional `fetch_web_image()` helper uses the standard library's `urllib` only. It runs only after the rights metadata and saved evidence validate, writes into the chosen project's `sourced/` location, verifies the downloaded image and records its bytes. It does not search or retrieve permission evidence for the caller. If download access fails, preserve the source URLs, ask the user to supply that particular file when needed, and continue other rows or procedural substitutes. It never changes the permission decision to make a download succeed.

## Preserved originals, grade and credits

Every acquired file is preserved byte for byte under `originals/` before derivative processing. Relevant rights/release evidence is copied and hash bound under `rights/`. The derived lossless PNG retains the whole subject; fitting adds transparent padding instead of cropping off fingers or hair.

A recorded light pregrade blends 18% of the active profile transform into the source. Exact neutral-grey cutout backdrop pixels are protected for later matting. The compositor still applies the normal master grade and finishing. Original and derivative hashes, dimensions, profile identity, provider, exact executed prompt, acquisition date, any seed, cutout status and actual preparation operations are stored in `provenance.json`.

`CREDITS.md` is written from every recorded image. CC BY and CC BY-SA entries identify author, source, licence and changes; include these in the film credits card or description. Share-alike adaptations retain the applicable share-alike obligations. The document does not claim that one source's licence resolves all rights in the finished film. Fictional and procedural images retain their reconstruction disclosures.

Gate 1 remains unreviewed until the real cutout/prop images have been opened on their checkerboards. File existence, metadata and completed plan rows establish production evidence, not artistic acceptance.

## Command-line use

```bash
python scripts/image_provider.py --project outputs/images --profile outputs/look/look_profile.json --capabilities image-capabilities.json plan image-rows.json
python scripts/image_provider.py --project outputs/images --profile outputs/look/look_profile.json --capabilities image-capabilities.json run
python scripts/image_provider.py --project outputs/images --profile outputs/look/look_profile.json --capabilities image-capabilities.json complete dispatch-parcel actual-result.json
```

For a completely procedural run, omit the capability manifest and web rows and add `--disable-generation` to every invocation. Exit 75 means a real external result is pending; it is not completion. The command summaries report actual total and completed rows.

When an authored diagram, path or mask must register at exact coordinates,
record the reason in the drawing recipe's `geometry_constraint`. The session
uses the bound local drawing after checking for a supplied asset. This
exception does not apply to real subjects or to ordinary illustrations.
A generated cutout handoff can request `extract_neutral_key: true` to retain
the original, extract coverage before grading and put the prepared RGBA
image on the review sheet. Inspect neutral surfaces and fine edges.
