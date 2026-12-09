# Photograph assets that cut out cleanly

Supply the user's own product, location, person and logo material whenever it exists. A photograph of the actual subject is often both more useful and more honest than an invented image. These instructions prepare photographs for the local cutout tools and the first collage review gate; they do not replace permission or brand checks.

The neutral-background and generous-margin guidance is adapted in original English from `99phx/documentary-collage-motion`, `references/06-assets-and-prompts.md`, Paul Dantas (2026), MIT. The retained notice is at `third_party/documentary-collage-motion/LICENSE`.

## Set up the subject and background

Use a flat, uniform neutral-grey background close to `#808080`. Keep it untextured and light it evenly. Separate the subject from it so the subject casts no visible shadow on the backdrop. Add contact and directional shadows later in the compositor, where they can agree with the surrounding scene.

Light the subject softly from a consistent direction, with enough edge separation to retain dark hair, fingers, reflective edges and translucent details. Avoid blown highlights: a bright product edge against bright grey can disappear during masking. Capture a colour reference when accurate product colour matters; preserve that reference alongside the original image.

Leave generous margins around the entire subject. Include complete hands, feet, sleeves, antennae, handles and trailing details. Do not crop them off because a planned frame currently hides them: physical entrances, puppet pivots and parallax may reveal them later.

For a product prop, use a clear three-quarter view that explains its volume. For a hand drawing or holding something, shoot the real action from the intended top-down or oblique camera angle. Place the nib, fingers and object so their contact is visible. Photograph a stable resting pose as well as the action when a two-pose puppet animation will help.

## Capture usable files

Use the camera's highest practical original resolution and a stable focus/exposure setting. Save the original file before cropping, recolouring, sharpening or removing its background. Avoid messaging-service recompression when the original is available. Retain the full-resolution original, any separate mask, rights or release declarations and the capture date.

For a moving subject, lock the camera where possible, keep exposure and white balance stable, and use a background that stays distinguishable throughout the action. Preserve every original frame. The cutout pipeline can provide a transparent foreground and matching background clip with every frame independently seekable; its no-OpenCV temporal blend is a disclosed simpler alternative to motion-guided masks.

Supply company logos as the user's approved vector files. Do not photograph, generate or redraw a mark as a shortcut when the vector is available. Readable product copy or documentary captions should be set as real compositor type whenever the treatment changes; do not ask generation to invent legible text.

## Make a layered diorama from a photograph

The `split25d` route retains the hero's original image coordinates and makes a separate background plate with the removed area filled. Small parallax moves work best when the missing background is simple and the hero has clean edges. A complex hidden scene cannot be reconstructed as documentary fact from unseen pixels.

Keep movement within what the source can support. A filled background is a visual reconstruction, and the NumPy diffusion fallback must be labelled lower quality than a suitably reviewed inpaint. Preserve the original photograph and record cutout, fill, grade and crop operations. Do not alter an archival photograph so it appears to show an event that did not happen.

## Inspect before animation

Open every prepared cutout and prop on alternating light and dark checkerboards. Inspect the actual file, not just its success message. Look for opaque rectangular backgrounds, grey/white edge halos, missing fingers or hair, holes inside solid objects, accidental text, detached parts and exposed black corners when rotated.

Check the final placement as well: feet should meet their contact shadow, a pen nib should meet its stroke, a hand should grip its object and a stamp should meet its impression. Repair these issues before motion and final grading make them harder to isolate. Record the image id, literal observation and correction; automated matting does not grant Gate 1 approval.

The project image plan and provenance record must identify these as supplied photographs, preserve the original hashes and retain the user's permission. Apply the active profile's recorded light pregrade, then the shared master grade in the finished film. Keep the actual subject recognisable and the brand treatment consistent.
