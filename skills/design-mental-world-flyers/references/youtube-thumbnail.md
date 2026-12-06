# A thumbnail that survives a phone-size view

Use this recipe for a **1280 × 720** YouTube thumbnail. It is a still artwork: no narration, BPM or shot-count formula is required. Its subject remains an inanimate object in default `mental_world` mode. A face is optional only in explicitly authorized `documentary` mode with the source, rights and truthful depiction records in `style-modes.md`.

Contents: [composition](#composition-and-copy), [mobile review](#review-the-exact-small-image), [offline fixture](#complete-offline-fixture), [execution](#render-and-inspect-the-fixture).

## Composition and copy

- Select **one face or object hero**, one dominant idea and at most **3–4 visible words** across headline, supporting copy and embedded labels. Fewer words are preferable when the symbol can carry the message. Account for text already present in the base image, including a logo wordmark; a missing inventory is not proof that no other text exists.
- Give the hero a strong, coherent silhouette and a material/light treatment that remains recognizable when small. Let its pose or relationship express a concrete consequence. Do not add unrelated objects merely to fill space or imitate another channel's identity.
- Compose asymmetrically where it serves the idea: a large type mass can balance a sculptural object, while a diagonal path or material edge connects them. Keep the crop intentional, protect important forms, and inspect the platform's actual interface placement when known. Never invent a universal UI-safe region.
- Retain three semantic layers. The background establishes the world; the midground shows a mechanism or supported relationship; the foreground carries the hero and explicit message. A miniature headline above a centred icon is not a substitute for this reasoning.
- Use extreme **local hierarchy and contrast**, not an indiscriminately saturated frame. Aim for at least 7:1 contrast for critical type where the composition permits; 4.5:1 body and 3:1 large-type warning thresholds remain useful lower bounds. Neither a palette comparison nor a contrast number proves that the rendered copy is readable. Check the local background, actual type weight, edges and reduction together.
- Use exact licensed fonts and the approved brand's colour/material logic. Do not invent a new palette because it looks more clickable. Copy, headline placement and shape are editable production choices; brand identity is a confirmed constraint.

The 4.5:1 and 3:1 reference thresholds come from the [W3C contrast-minimum guidance](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html). This recipe's 7:1 target is a design choice for aggressive reduction; a thumbnail contrast measurement is not a certification of WCAG conformance.

## Review the exact small image

The finished thumbnail must have an **exact 168 × 94 PNG preview**. The shared finisher contains the 16:9 image proportionally as 167 × 94 pixels and pads the remaining right-hand pixel; it records the containment box instead of silently distorting the artwork. Inspect that saved preview at its actual pixel size. Opening a large image and imagining that it might work when smaller is not the check.

Read every visible word without zooming. Identify the one hero, its relevant action/state, the path of the eye and the dominant contrast. Compare the phone preview with the full-resolution image: check that the large title remains a readable shape, the hero does not merge with the background, and neither texture nor a disclosure label turns into an illegible smear. Keep factual/reconstruction disclosures readable; if the available space cannot hold them honestly, redesign or choose a different concept.

Record the preview path/hash, observations, any correction and unresolved limitation. A generated preview, a word count or a passing contrast heuristic is **not** a readability or beauty pass. Check the saved source-to-final image as well as the preview. When comparing alternate concepts, evaluate their distinct visual propositions; different crops of this fixture are adaptations of one concept.

## Complete offline fixture

The example is original neutral-brand art, **not Spearix branding or a reusable client template**. “MAKE ROOM” is a two-word conceptual message with no invented offer or event. The dark paper world represents constraint; separated card rails open a path; a lit layered-paper portal makes the new space visible. All artwork is procedural, with one inanimate object hero. The existing licensed **MW Demo Serif** subset supplies the exact headline glyphs; its file retains the repository name `DejaVuSerif-Bold.ttf`, and its bundled licence notice is copied alongside it. It is not a substitution for a client's approved font.

Save the following complete program as `make_thumbnail_fixture.py` in a project folder. It requires local Pillow and NumPy and the installed motion companion solely for its bundled demonstration font. It refuses to overwrite an existing output directory and performs no network operations. Its generated `still.json` is the editable finishing/type specification; the copied generator and separate artwork planes preserve editable geometry and material parameters.

```python
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

parser = ArgumentParser()
parser.add_argument("--motion-skill", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
motion = args.motion_skill.resolve()
font_source = motion / "scripts/compositor/examples/assets/DejaVuSerif-Bold.ttf"
notice_source = font_source.with_name("DejaVu-LICENSE.txt")
if not font_source.is_file() or not notice_source.is_file():
    raise SystemExit("The exact bundled demonstration font and licence are required; no fallback font is selected.")
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)
(out / "assets").mkdir()
shutil.copy2(font_source, out / "assets/MW-Demo-Serif.ttf")
shutil.copy2(notice_source, out / "assets/DejaVu-LICENSE.txt")

WIDTH, HEIGHT, SCALE, SEED = 1280, 720, 2, 73219
SIZE = (WIDTH * SCALE, HEIGHT * SCALE)
rng = np.random.default_rng(SEED)
yy, xx = np.mgrid[:SIZE[1], :SIZE[0]].astype(np.float32)
x, y = xx / SCALE, yy / SCALE
INK, PAPER, GOLD = "#10292C", "#E9DFC9", "#D6A665"

def material(colour, strength=1.6, directional=0):
    base = np.array(tuple(bytes.fromhex(colour[1:])), np.float32)
    low = Image.fromarray(rng.integers(0, 255, (30, 48), dtype=np.uint8), "L")
    low = np.asarray(low.resize(SIZE, Image.Resampling.BICUBIC), np.float32) / 255 - .5
    grain = rng.normal(0, strength, SIZE[::-1]).astype(np.float32)
    field = grain + low * strength * 2 + directional * (1 - x / WIDTH)
    return Image.fromarray(np.uint8(np.clip(base + field[..., None], 0, 255)), "RGB")

def polygon_mask(points):
    mask = Image.new("L", SIZE)
    ImageDraw.Draw(mask).polygon([(round(a * SCALE), round(b * SCALE)) for a, b in points], fill=255)
    return mask

def paint(canvas, mask, surface):
    layer = surface.convert("RGBA")
    layer.putalpha(mask)
    canvas.alpha_composite(layer)

def shadow(canvas, mask, offset=(12, 16), radius=12, opacity=110):
    shifted = Image.new("L", SIZE)
    shifted.paste(mask, (round(offset[0] * SCALE), round(offset[1] * SCALE)))
    alpha = shifted.filter(ImageFilter.GaussianBlur(radius * SCALE))
    alpha = alpha.point(lambda value: round(value * opacity / 255))
    layer = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    layer.putalpha(alpha)
    canvas.alpha_composite(layer)

def arch_mask(offset=(0, 0)):
    dx, dy = offset
    mask = Image.new("L", SIZE)
    draw = ImageDraw.Draw(mask)
    def arch(box, fill):
        left, top, right, bottom = box
        radius = (right - left) / 2
        draw.ellipse(tuple(round(v * SCALE) for v in (left + dx, top + dy, right + dx, top + 2 * radius + dy)), fill=fill)
        draw.rectangle(tuple(round(v * SCALE) for v in (left + dx, top + radius + dy, right + dx, bottom + dy)), fill=fill)
    arch((790, 120, 1110, 610), 255)
    arch((846, 244, 1054, 618), 0)
    return mask

background = material(INK, 1.5).convert("RGBA")
# A broad grazing light makes the paper world a space, not a flat fill.
glow = np.exp(-(((x - 1020) / 440) ** 2 + ((y - 360) / 430) ** 2))
base = np.asarray(background, np.float32).copy()
base[:, :, :3] += glow[..., None] * np.array([9, 16, 16], np.float32)
background = Image.fromarray(np.uint8(np.clip(base, 0, 255)), "RGBA")
back_draw = ImageDraw.Draw(background)
for shift in range(0, 110, 18):
    back_draw.line([(round((1080 + shift) * SCALE), 0), (SIZE[0], round((240 + shift) * SCALE))], fill=(93, 116, 113, 34), width=SCALE)

midground = Image.new("RGBA", SIZE)
# A clear diagonal corridor separates the two banks of constrained card rails.
path = polygon_mask([(788, 704), (923, 493), (1004, 493), (1150, 704)])
paint(midground, path, material("#907C5B", 1.3, 9))
for index in range(7, -1, -1):
    left = polygon_mask([(650 + index * 24, 690), (879 + index * 8, 496),
                         (889 + index * 8, 500), (669 + index * 24, 690)])
    right = polygon_mask([(1077 + index * 25, 690), (1018 + index * 9, 497),
                          (1028 + index * 9, 501), (1095 + index * 25, 690)])
    for mask in (left, right):
        shadow(midground, mask, (3, 5), 2, 85)
        paint(midground, mask, material("#4D6A66", 1.1, 7))
# Warm light beyond the opening gives the path a destination.
light = np.exp(-2 * (((x - 953) / 112) ** 2 + ((y - 470) / 190) ** 2))
warm = Image.new("RGBA", SIZE, (230, 176, 102, 0))
warm.putalpha(Image.fromarray(np.uint8(light * 105), "L"))
midground.alpha_composite(warm)

foreground = Image.new("RGBA", SIZE)
ground_shadow = Image.new("L", SIZE)
ImageDraw.Draw(ground_shadow).ellipse(tuple(round(v * SCALE) for v in (744, 578, 1196, 679)), fill=150)
shadow(foreground, ground_shadow, (0, 6), 22, 165)
front = arch_mask()
shadow(foreground, front, (26, 20), 17, 95)
# A laminated edge follows the same arch into depth. It is one object, not a
# repeated hero. The directional value changes model the lit front and edge.
edge_surface = material("#AD9B79", 1.1, 9)
edge_light = material("#C7B594", .8, 8)
for depth in range(36, 0, -2):
    paint(foreground, arch_mask((depth, depth * .48)), edge_light if depth % 6 == 0 else edge_surface)
paint(foreground, front, material(PAPER, 1.2, 9))
# A narrow left rim and floor contact are derived from actual visible geometry.
rim = ImageDraw.Draw(foreground)
rim.line([(790 * SCALE, 280 * SCALE), (790 * SCALE, 609 * SCALE)], fill=(255, 248, 223, 200), width=2 * SCALE)
rim.line([(790 * SCALE, 610 * SCALE), (846 * SCALE, 610 * SCALE)], fill=(50, 53, 44, 230), width=2 * SCALE)

planes = {"background": background, "midground": midground, "foreground": foreground}
for name, plane in planes.items():
    plane.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS).save(out / f"{name}.png")
composite = background.copy()
composite.alpha_composite(midground)
composite.alpha_composite(foreground)
composite.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS).save(out / "base.png")

config = {
    "schema": "mental-world-still/1", "size": [WIDTH, HEIGHT], "seed": SEED,
    "style_mode": "mental_world", "alpha": {"mode": "reject"},
    "brand_swatches": [INK, PAPER, GOLD],
    "layers": [
        {"id": "paper-surface", "type": "texture", "position": [0, 0],
         "size": [WIDTH, HEIGHT], "kind": "paper",
         "options": {"color": PAPER, "strength": .025, "opacity": .018}},
        {"id": "headline", "type": "text", "position": [70, 174], "size": [550, 350],
         "text": "MAKE\nROOM", "font": "assets/MW-Demo-Serif.ttf", "font_size": 138,
         "color": PAPER, "padding": 2, "align": "left", "vertical_align": "top",
         "tracking": -1, "line_spacing": 1.04, "wrap": False}
    ],
    "finishing": {
        "grade": {"lift": [0, 0, 0], "gamma": [1, 1, 1], "gain": [1, 1, 1],
                  "saturation": 1, "shadow_tint": [0, 0, 0], "highlight_tint": [0, 0, 0]},
        "bloom": {"threshold": .84, "radius": 5, "strength": .045},
        "halation": {"radius": 5, "strength": .015, "color": GOLD},
        "vignette": {"strength": .12, "roundness": 1.6},
        "grain": {"strength": .007, "size": 1, "luminance_weight": .7},
        "aberration_px": 0, "light_leak": None, "dust": None, "scratches": None,
        "sharpen": {"radius": .65, "percent": 12, "threshold": 2},
        "denoise": 0, "delivery_scale": 1
    },
    "thumbnail": {"inventory_complete": True,
                  "heroes": [{"id": "paper-portal", "kind": "object", "description": "One lit laminated-paper portal opening a path between separated card rails."}],
                  "base_visible_text": []}
}
(out / "still.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
source = Path(__file__).resolve()
shutil.copy2(source, out / "make_thumbnail_fixture.py")
ledger = {
    "purpose": "Original neutral-brand demonstration, not client branding or archival evidence.",
    "source": "Locally authored procedural geometry/materials; exact bundled licensed demonstration font.",
    "seed": SEED, "style_mode": "mental_world", "copy": ["MAKE", "ROOM"],
    "layers": {"background": "A textured dark paper world of constraint.",
               "midground": "Separated card rails open a diagonal path.",
               "foreground": "The lit paper portal and exact message make room visible."},
    "font_original": str(font_source), "font_notice": "assets/DejaVu-LICENSE.txt",
    "files": [{"path": p.relative_to(out).as_posix(), "sha256": sha256(p.read_bytes()).hexdigest()}
              for p in sorted(out.rglob("*")) if p.is_file()],
    "review": "Not yet performed; inspect actual final and 168x94 preview after finishing."
}
(out / "source-ledger.json").write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
print(out)
```

## Render and inspect the fixture

From a repository checkout containing both skills and the saved program, these commands generate the actual assets and run the shared finisher. Use a new output folder for each run; on a separately installed setup, pass the actual absolute skill paths instead. No assets or model weights are downloaded.

```bash
python make_thumbnail_fixture.py --motion-skill skills/direct-mental-world-motion --out thumbnail-demo
python skills/design-mental-world-flyers/scripts/finish_still.py --image thumbnail-demo/base.png --config thumbnail-demo/still.json --out thumbnail-demo/finished --motion-skill skills/direct-mental-world-motion
```

The output is `thumbnail-demo/finished/final.png` and `preview-168x94.png`, with the editable specification, resolved finishing report and brand-drift evidence. Preserve the parent fixture folder too: it contains the three editable image planes, source generator, exact font/notice and source ledger. Re-run the generator to change the object geometry or material; change `still.json` for headline/finishing. The JSON and code are reproducible editable source, not a native Photoshop/Illustrator document.

Inspect the actual output files and record the result. Confirm that both words are legible, the opening remains recognizable, the path leads into it, the ivory hero separates from the dark paper, no source labels or unintended text remain, and paper texture stays subordinate to the headline. The numeric grade is neutral in this example, so a zero grade-only brand delta is expected; spatial finishing and the final thumbnail still require inspection. See `still-finishing.md` for dependency resolution, settings, reports and failure behavior.
