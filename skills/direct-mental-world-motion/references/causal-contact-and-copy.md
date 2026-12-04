# Physical contact and readable handoffs

Use this reference when objects load a support, collide, press, open, split, land or trigger an effect, and whenever scene-native text crosses a transition. These are construction and inspection rules; they do not automatically certify physical realism or beauty.

## Author the visible cause before its consequence

Describe and time **approach → visible contact → consequence → settlement → handoff**. Record global `contact_frame`, `first_consequence_frame` and `settled_frame`, plus a short contact hold when the material and pace need one. A paper support must not bend while the load is still airborne; a protective seam must not open before the press reaches it; impact rings and impact SFX must not precede the actual landing. A simultaneous physical response can start at contact when appropriate, but never before it without a visible, intentional cause such as a magnetic field.

In a shot-design manifest, put these optional landmarks under the shot's `action` object so the extraction helper can use them. Retain the core schema's existing `start_frame`, `decisive_frame` and `settled_from_frame` fields where applicable. Keep all values in global zero-based frames and any two declared settlement landmarks consistent; a landmark records the intended state, not proof that the render shows it.

Bind contact to the same geometry that is actually drawn. Use the visible material edge, rather than the enclosing transparent image box, a cast shadow or an unrelated anchor. For an image contained in a box:

```text
scale = min(box_width / native_width, box_height / native_height)
padding_x = (box_width  - native_width  * scale) / 2
padding_y = (box_height - native_height * scale) / 2
contact_in_box = (padding_x, padding_y) + native_material_contact * scale
```

Then apply the actual pivot, rotation, placement and parent transforms. Inspect the alpha contour and the material silhouette; document any alpha threshold used to distinguish solid material from a soft shadow. A bounding rectangle alone may not locate the foot. Compensate for perspective or a sloping base already baked into the artwork.

After contact, derive the object's position from its support's animated contact point. Derive its orientation from the local surface angle when appropriate. For curved supports, inspect both foot corners: an attached midpoint can still hide floating corners. Use a flat bearing region, an intentionally small contact footprint, or a fitting contact construction rather than claiming an impossible rigid fit. For a press, bind the pressing edge and receiving corner to one shared moving point. For separation, keep the closed state through arrival and contact before introducing the gap.

Inspect the frame before contact, contact, any contact hold, first response and the settled state. If a defect was found, inspect the complete short sequence and both adjacent handoff windows from an actual sequential encode. If the cause is shared by several mechanisms, inspect that bounded family once before another full export. Finish related corrections together; do not repeatedly export a whole film while leaving known related failures unexamined.

## Protect global copy and native scene labels

Place clause-level titles and explanatory text on a readable plane when they must continue across several genuinely different shots. Record their full global read interval. A shared title does not permit repeated compositions, and a unique title does not make a reused composition unique.

Inspect **all visible text**, including prices, units, annotations, labels and numbers embedded in moving mechanisms. A stable global headline does not protect native labels from another scene's mask. Two horizontal text fragments can join across a wipe into an unintended word or misleading phrase even when both complete labels are correct.

When native baselines overlap, inspect every intervening frame in that handoff. Choose a mask direction that replaces the line coherently, protect a complete label group, move the reading plane, or deliberately end and begin its visibility. An upward wipe solved the observed Spearix collisions; it is not a mandatory transition for every film. Ordinary partial occlusion is not itself a failure. A false joined word, changed meaning or insufficient reading time is.

Keep exact numbers tied to the aligned spoken cue. Pre-roll for an incoming scene must not disclose its key value early. Use a qualitative global headline when the value belongs to a later native reveal. Keep readability and cue timing under separate review.

## Diagnose the actual stored image

If a contact-sheet preview appears to lose letters or geometry, open the exact decoded frame at a useful size before reporting a defect. Where an unchanged text region should be identical, a stored-pixel comparison can distinguish a display suspicion from a change in the file. Record that narrow result; it is not a general typography test. Do not redesign or rerender to fix a suspicion contradicted by the underlying images.

For an actual sequential-render defect, use the process in `final-export-evidence.md`. Keep failed evidence and the repaired result tied to their respective movie hashes.
