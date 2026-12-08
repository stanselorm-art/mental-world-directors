# Bicycle contrast regression diagnosis

Checked: 2026-12-08T11:40:29.771069+00:00. Production source: `ef835317a3e65ee88c55944c544ddb236df2d65c`. Only the test changed after this source freeze.

## Finding

The old test turned every changed RGB output value into an opaque semantic mask. Three-sample source antialiasing makes a small RGB change at partially covered wheel/spoke fringes normal; promoting that change to full coverage incorrectly included these fringes among solid samples. Its horizontal crop also included the larger overlapping bicycles over the market. Removing the whole hero to make the reference background does not preserve the other bicycle surfaces beneath those samples.

The actual rightmost wheel is bright and distinct in the native 1920×1080 frame 260 for both brands. The corrected test derives this wheel’s ellipse from its authored center and radii, obtains role coverage before source supersampling, and filters that coverage through the same source reduction, layer resize, projection, and shutter samples. It retains the solid-coverage threshold of 0.99, at least 300 solid pixels, and 1st-percentile contrast of at least 3.0. No color or measured-contrast threshold selects the geometric region.

## Measurements

| Brand | Mask | Solid pixels | 1st-percentile contrast | Pixels below 3 |
|---|---|---:|---:|---:|
| northvale | Original broad binary mask | 18919 | 1.02256169 | 5237 |
| northvale | Broad region with corrected coverage | 7651 | 2.94503119 | 135 |
| northvale | Final authored wheel ellipse | 2190 | 9.09704715 | 0 |
| northvale | Original dark-ink negative control, same ellipse | 2190 | 1.08749894 | 2190 |
| voltcrate | Original broad binary mask | 18864 | 1.00994249 | 8835 |
| voltcrate | Broad region with corrected coverage | 7786 | 2.60836454 | 3589 |
| voltcrate | Final authored wheel ellipse | 2229 | 11.05671227 | 0 |
| voltcrate | Original dark-ink negative control, same ellipse | 2229 | 1.00053618 | 2229 |

The broad corrected-coverage region still fails. This report does not claim that all overlapping rims maintain 3:1 against the counterfactual scene with the complete hero removed. Native inspection showed the residual samples on the larger bicycle rims over the gray market, rather than the isolated rightmost wheel against the scene base. This narrower regression check is not a general composition or artistic acceptance.

## Verification

The edited test method passed both brands in 13.00 seconds using the prepared production ledger scenes. Regenerated hero bicycle arrays were first checked byte-for-byte against the production ledger PNGs. Positive and hero-absent 1920×1080 frames were reused from the exact diagnostic renders; the original dark-ink frames were rendered by the edited test itself. `git diff --check` passed. The parent agent runs the final full matrix separately.

Changed repository file: `skills/direct-mental-world-motion/tests/test_documentary_readability.py`. Production renderer, procedural materials, scene plans, profiles and current renders were unchanged.

Evidence: `corrected-test.json`, `measurements.json`, both `*-frame260.png`, both `*-frame260-without-hero.png`, both `*-frame260-dark.png`, both `*-below3.png`, and native right-wheel crops in this directory.
