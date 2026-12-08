# Subject modes for still artwork

Record `style_mode` in the flyer brief. The allowed values are **`mental_world`** and **`documentary`**. An omitted value means `mental_world`; write that resolved value explicitly before production. An unknown, blank or contradictory value needs correction and must not silently become documentary permission.

| Mode | Allowed subject treatment | Required boundary |
| --- | --- | --- |
| `mental_world` | The existing default: inanimate objects, words, numbers, symbols and their meaningful relationships. | Keep the foreground and subject construction inanimate. Do not introduce a human protagonist or person cutout by habit. |
| `documentary` | An explicitly requested documentary treatment may use authentic photographs/cutouts of people, clearly nonphotographic illustrative reconstructions, objects, documents and maps as foreground subjects. People are optional. | Rights, identity/context and truthful depiction must be checked for every real-person image. Never fabricate a photograph of a real person or depict that person doing something the evidence does not support. |

These are subject-policy choices, not replacements for the brand engine or the user's mental-world method. A documentary flyer still has one clear message and all three meaningful layers. Its foreground may be a permitted person photograph; its midground explains a supported relationship or evidence; its background establishes the approved world's material/atmosphere. Preserve exact branding, typography, logo geometry, reading hierarchy and distinct-concept requirements.

## Select the mode without inventing authorization

Keep the default unless the user has selected documentary treatment, including a clear instruction to feature supplied real-person photography. Record that actual instruction or an already approved inherited mode in the brief. A documentary topic, an aesthetic's source image containing a person, or the availability of a portrait does not by itself authorize switching modes. Do not ask again when the user has already made the choice.

The minimal brief fields are deliberately simple:

```json
{"style_mode":"mental_world"}
```

For an authorized documentary treatment, the value is `"documentary"`. The field records the production choice; it does not establish a photo's rights, authenticity or factual context. Keep the source/depiction review beside it. No narration file, BPM, scene count, animation timeline or transition schedule is required for either mode on a still-only job.

## Retain a reviewable record for every real-person image

Use project-local originals and derivatives with their actual file hashes. Keep these records in the flyer brief or a separate source ledger; no motion skill or extra connector is needed to follow this policy:

| Record | What it must establish |
| --- | --- |
| Subject and purpose | Who is depicted, the image's role in the message, and whether identity is known or unverified. Do not invent a name from appearance. |
| Original source | For photography, the actual supplied photograph/scan, source/creator, acquisition/provenance and original file hash. For a clearly nonphotographic reconstruction, retain the actual artwork origin and supporting identity/action/context sources; a camera-original photograph is not required for every illustration. A filename or generated resemblance is not an authentic photograph. |
| Rights and conditions | The applicable permission/licence, its supporting record, intended use, attribution and relevant restrictions. File possession alone does not prove permission. |
| Original context | What the image actually shows, and any supported date, location, event or action. Keep unknown details unknown. |
| Derivative preparation | Original-to-cutout/crop path, derivative hash, masks, recorded edits and their effect on what the image conveys. Preserve the original for comparison. |
| Depiction in this flyer | Exact caption and surrounding message; whether placement could falsely imply attendance, endorsement, co-location or an action. Check the complete composite, not the cutout alone. |
| Reconstruction/disclosure | Any illustrative background, recreated document or diagram, with the exact visible label and placement. The label must remain readable in the intended small output. |
| Review result | Reviewer, actual file/hash, source comparison, observations, corrections and unresolved limitations. A declared pass is not a substitute for those observations. |

Verify the licence/permission for each selected photo and its proposed use. Retain any necessary credit in the final artwork or accompanying placement required by the permission. A rights declaration and a file hash help track evidence; they do not independently prove that a supplied claim about ownership is true.

## Preserve the person's actual appearance and context

Prepare authentic source photos with controlled crop, background removal, masks and coherent compositing. Keep the visible person faithful to the source. Do not generate a substitute face, change a pose or expression to assert an unsupported event, add an object to imply an action that did not occur, or manufacture a photographic scene involving a real person. A label does not turn a fabricated real-person photograph or false action into an allowed documentary source.

A clearly nonphotographic `illustrative_reconstruction` of a real person is permitted in authorized documentary mode when identity, depicted action and context remain truthful and supported. Retain the illustration's rights and source evidence, distinguish known facts from illustrative choices, and include a visible reconstruction label. Its evidence may be appropriate source records rather than a camera-original photograph. This allowance never permits a fake photograph or an invented action presented as something that person did; a disclosure label cannot cure either problem.

A real portrait can appear beside a clearly identified illustrative map or diagram without pretending that the person posed in that setting. Make the separation and caption truthful. Do not composite photographs from different times or places in a way that falsely presents a shared meeting or attendance. An archival-style border, paper grain or date stamp must not invent an archival date, institution or original document.

Label illustrative reconstructions clearly. Use objects, diagrams, typography or an obviously illustrative environment to explain a process when no authentic scene exists. Do not describe those elements as original documentary evidence. Keep factual wording and quotation attribution tied to their actual sources, and keep fictional teaching scenarios explicitly fictional.

World texture may shape the surrounding paper, framing, light and supporting materials. It must not disguise an altered real-person identity or conceal an edit that changes the factual claim. Review cutout edges, masking, lighting and the source-to-final meaning together; a technically clean cutout can still be misleading in context.

## Inspect the actual still and carry the mode forward

Before delivery, compare each real-person depiction with its original source, confirm the recorded rights/context, and inspect the complete saved image at full size and its intended small size. Check disclosure labels, exact captions, identity, legibility, all three semantic layers and the authorized brand. Correct unsupported associations or missing disclosures before calling the documentary flyer complete. Keep uncertain source facts and unperformed reviews explicitly unresolved.

The standalone `scripts/check_flyer.py` checks dimensions, declared text/fonts/assets and related objective properties. It does **not** validate `style_mode`, recognize people, authenticate photos, establish rights or determine whether a composite misrepresents an event. Follow the policy above through explicit source and visual review even when that checker passes. An optional motion companion policy validator can check compatible declarations/evidence records when available; installing it is not a requirement for static artwork and it cannot establish historical truth from a hash.

For an authorized matching adaptation, preserve the approved mode, source context and image rights while recomposing for the new ratio. A different portrait or mode label pasted into an unchanged tableau is not automatically a new concept. If animation is requested, pass the mode and source/depiction record to Mental World Motion Director along with the layered artwork. Its motion-specific timing and transition rules apply only to that animated deliverable; documentary permission does not authorize ordinary B-roll in this graphics workflow.
