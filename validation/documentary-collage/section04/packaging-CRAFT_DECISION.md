# Optical type underprint: Section 4 packaging correction

The original actual Voltcrate CRT flyer measured 4.0874 for its title and
4.3897 for its subtitle against the unchanged 4.5 minimum. Those measurements
used the original rendered glyph alpha masks at the existing 0.9 core
threshold and the existing four-pixel derived background ring.

Read-only ablation of the saved prefinish identified combined optical loss:
removing fringe alone produced 4.6397/5.0397 for title/subtitle; removing
scanlines alone produced 4.9785/5.2998. These diagnostic variants were not
published as production fixes. The full optical treatment remains enabled.
Exact diagnostic records are in `../packaging-optics-diagnosis/ablation.json`.

The implemented correction is an actual underprint in the editable
composition. For an opt-in collage profile with pre-blur or chromatic fringe,
the original glyph alpha is dilated by the ceiling of the profile's component
line width plus three pre-blur radii plus its edge fringe. The profile's
thumbnail background colour fills that support beneath the unchanged letters.
The support is background, not additional text ink. No glyph mask is eroded,
threshold changed, favourable pixels substituted, or finish selectively
removed from the type. A saved support mask and the actual settings/radius
are recorded in each text region's `optical_underprint` evidence.

The SVG uses a live SourceAlpha morphology/flood/composite filter on its live
text element, so the support follows edited text rather than retaining a stale
text bitmap. The native prefinish contains the same dilation-based underprint.
The complete shared grade, CRT optics, glow, vignette, grain and delivery
finish still run once over the composed image. The no-preset route does not
add this treatment and retains the prior text/composition operations.

All three real collage packaging tests passed. They build both brands, retain
the existing native and thumbnail contrast thresholds, independently regenerate
every original glyph alpha mask, verify the exact support dilation, verify the
editable SVG filters, and compare saved final RGB byte-for-byte with one shared
finishing call on the saved prefinish. Actual Voltcrate title, subtitle and
footer each satisfy the original 4.5 gate. These are technical checks, not a
creative-acceptance or normal-speed viewing decision.
