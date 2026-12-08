"""A real one-accent override must reach every rendered brand surface.

The two cases use the same authored content, exact hero bytes, fonts, timing,
textures and layout. Only one approved palette pointer is overridden. Both
pre-finish and finished pixels are compared, so a changed grade or a changed
manifest alone cannot make the test pass. These are binding/propagation checks;
they do not replace visual review of the finished design.

The constant guard names the active brand-facing drawing modules explicitly.
Neutral defaults, font catalogues, approved brand kits and legacy no-profile
primitive defaults are data or compatibility inputs, not exceptions within the
scanned modules. There are no ignored lines or constant allow-lists in scope.
"""
from __future__ import annotations

import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageColor, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
MOTION = ROOT / "skills/direct-mental-world-motion"
DEMO = ROOT / "examples/documentary-demo"
sys.path.insert(0, str(MOTION / "scripts"))
from build_look_profile import build_profile
from compositor.components import COMPONENTS, render_component
from compositor.finishing import finish_frame
from look_profile import load_profile
from render_brand_board import component_samples


ACTIVE_BRAND_DRAWING = (
    "skills/direct-mental-world-motion/scripts/compositor/components.py",
    "skills/direct-mental-world-motion/scripts/compositor/typography.py",
    "skills/direct-mental-world-motion/scripts/compositor/profile_skin.py",
    "skills/direct-mental-world-motion/scripts/compositor/renderer.py",
    "skills/direct-mental-world-motion/scripts/render_brand_board.py",
    "skills/direct-mental-world-motion/scripts/export_native_plate.py",
    "skills/design-mental-world-flyers/scripts/make_thumbnail.py",
    "skills/design-mental-world-flyers/scripts/check_thumbnail.py",
    "examples/documentary-demo/demo_art.py",
)
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def font_names():
    catalog = json.loads((ROOT / "assets/fonts/catalog.json").read_text())
    names = {record["family"] for record in catalog["fonts"].values()}
    names.update(Path(record["path"]).stem for record in catalog["fonts"].values())
    # Include the preserved legacy fonts: their family names belong in their
    # data records, just as current catalogue family names do.
    names.update(("MW Demo Sans", "MW Demo Serif", "Arial", "Helvetica", "Roboto"))
    return names


def constant_violations(source, names):
    """Find literal brand colours and named fonts in executable Python strings.

    AST inspection covers literals inside dictionaries, arguments, markup and
    f-strings. Comments are not executable; docstrings receive the same scan as
    every other string. This deliberately does not claim general data-flow
    analysis of computed colours or unknown third-party font-family aliases.
    """
    family = re.compile(r"(?<![\w])(?:" + "|".join(re.escape(x) for x in sorted(names)) + r")(?![\w])", re.I)
    result = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        for rule, pattern in (("literal_color", HEX_COLOR), ("literal_font", family)):
            if pattern.search(node.value):
                result.append({"line": node.lineno, "rule": rule})
    return result


def load_builder():
    path = ROOT / "skills/design-mental-world-flyers/scripts/make_thumbnail.py"
    spec = importlib.util.spec_from_file_location("single_source_packaging_builder", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def changed_pixels(left, right):
    """Count changed decoded RGB pixels, independent of file metadata."""
    a, b = np.asarray(left.convert("RGB")), np.asarray(right.convert("RGB"))
    if a.shape != b.shape:
        raise AssertionError("Compared compositions must keep the same canvas")
    return int(np.count_nonzero(np.any(a != b, axis=-1)))


def original_hero(path, palette):
    """One original, text-free object without the accent under test."""
    paper = np.asarray(ImageColor.getrgb(palette["paper"]), dtype=float)
    ink = np.asarray(ImageColor.getrgb(palette["paper_ink"]), dtype=float)
    shade = lambda fraction: tuple(np.rint(paper * (1 - fraction) + ink * fraction).astype(int))
    canvas = Image.new("RGBA", (480, 360))
    draw = ImageDraw.Draw(canvas)
    draw.polygon([(80, 100), (292, 58), (415, 138), (207, 187)], fill=shade(.04))
    draw.polygon([(80, 100), (207, 187), (207, 316), (80, 224)], fill=shade(.25))
    draw.polygon([(207, 187), (415, 138), (415, 262), (207, 316)], fill=shade(.12))
    draw.line([(80, 100), (292, 58), (415, 138), (415, 262), (207, 316), (80, 224), (80, 100)], fill=shade(.8), width=4)
    canvas.save(path)


def package_brief(hero):
    return {
        "concepts": [
            {"id": "hidden-cost", "headline": "THE HIDDEN COST", "proposition": "The hidden cost behind a simple delivery promise", "composition": "hero_right"},
            {"id": "broken-promise", "headline": "ONE BROKEN PROMISE", "proposition": "One missed promise can undermine the whole company", "composition": "hero_left"},
            {"id": "success-hides", "headline": "WHAT SUCCESS HIDES", "proposition": "A successful-looking metric conceals customer harm", "composition": "hero_center"},
        ],
        "recommended_concept": "hidden-cost",
        "hero": {"path": str(hero), "sha256": hashlib.sha256(hero.read_bytes()).hexdigest(),
                 "source": "original_procedural", "rights": "Original regression fixture geometry",
                 "kind": "object", "visible_text": []},
        "flyer": {"title": "The Promise of Tomorrow", "subtitle": "A fictional documentary about the price of a promise.",
                  "footer": "ASTER RELAY / FICTIONAL STORY"},
    }


class BrandConstantGuardTests(unittest.TestCase):
    def test_active_drawing_has_no_literal_brand_colours_or_named_fonts(self):
        names = font_names()
        for relative in ACTIVE_BRAND_DRAWING:
            with self.subTest(path=relative):
                path = ROOT / relative
                self.assertTrue(path.is_file(), "A scoped module cannot silently disappear from the guard")
                self.assertEqual(constant_violations(path.read_text(encoding="utf-8"), names), [])

    def test_guard_detects_markup_nested_literals_and_formatted_strings(self):
        probes = (
            'styles = {"fill": "#123ABC"}',
            'draw(text, font="Yrsa")',
            'svg = f\'<path fill="#123abc">{content}</path>\'',
            'css = "body { font-family: Open Sans Condensed; }"',
            'spec = {"nested": {"font": "fonts/Lato-Bold.ttf"}}',
        )
        for source in probes:
            with self.subTest(source=source):
                self.assertTrue(constant_violations(source, font_names()))
        self.assertEqual(constant_violations('fill = profile["palette"]["primary_accent"]\nfont = profile["fonts"]["display"]["path"]', font_names()), [])


@unittest.skipUnless(shutil.which("ffmpeg"), "Exact supplied-vector rendering requires local FFmpeg/librsvg")
class SingleAccentPropagationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="documentary-single-accent-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.cases = []
        cls.new_accent = "#46C4CE"
        cls.override = {"pointer": "/palette/primary_accent", "value": cls.new_accent,
                        "reason": "Acceptance fixture: change exactly one approved brand value"}
        for name, overrides in (("original", None), ("one-accent-change", [cls.override])):
            path = cls.root / name / "direction/look_profile.json"
            build_profile(DEMO / "brands/northvale/brand_kit.json", output=path, overrides=overrides, project_bpm=100)
            cls.cases.append({"profile": load_profile(path), "profile_path": path, "output": cls.root / name / "package"})
        cls.hero = cls.root / "same-original-hero.png"
        original_hero(cls.hero, cls.cases[0]["profile"]["palette"])
        cls.brief = package_brief(cls.hero)
        builder = load_builder()
        for case in cls.cases:
            case["result"] = builder.build_package(deepcopy(cls.brief), case["profile_path"], case["output"], motion_skill=MOTION)

    def test_fixture_changes_one_palette_value_and_keeps_all_other_authored_settings(self):
        before, after = [case["profile"] for case in self.cases]
        self.assertEqual({key for key in before["palette"] if before["palette"][key] != after["palette"][key]}, {"primary_accent"})
        self.assertEqual(after["palette"]["primary_accent"], self.new_accent)
        self.assertEqual(len(after["overrides"]), 1)
        self.assertEqual(after["overrides"][0]["pointer"], self.override["pointer"])
        self.assertEqual(after["overrides"][0]["requested"], self.new_accent)
        self.assertEqual(after["overrides"][0]["result"], self.new_accent)
        for field in ("textures", "motion", "transition_preferences", "component_skin", "thumbnail", "sound", "craft"):
            with self.subTest(field=field):
                self.assertEqual(before[field], after[field])
        for role in before["fonts"]:
            self.assertEqual(before["fonts"][role]["sha256"], after["fonts"][role]["sha256"])
        # Grade generation is deliberately allowed to respond to the changed
        # palette; every other finishing setting remains identical.
        self.assertEqual({k: v for k, v in before["finishing"].items() if k != "grade"},
                         {k: v for k, v in after["finishing"].items() if k != "grade"})

    def test_every_registered_component_changes_before_and_after_finishing(self):
        samples = component_samples()
        self.assertEqual({row["component"] for row in samples}, COMPONENTS)
        self.assertEqual(len(samples), 12, "Update the acceptance coverage when adding components")
        for sample in samples:
            raw, finished, regions = [], [], []
            for case in self.cases:
                profile = case["profile"]
                spec = {"size": [640, 360], "font_size": 32, "label_size": 18,
                        "start_frame": 0, "end_frame": 61, **sample}
                layer = render_component(spec, frame=60, fps=30, seed=17, asset_root=ROOT, look_profile=profile)
                canvas = Image.new("RGBA", layer.size, profile["palette"]["base"])
                canvas.alpha_composite(layer)
                raw.append(canvas.convert("RGB"))
                finished.append(finish_frame(raw[-1], profile["finishing"], frame=0, seed=17))
                regions.append([(row["text"], row["font_size"]) for row in layer.info["text_regions"]])
            with self.subTest(component=sample["component"]):
                self.assertEqual(regions[0], regions[1], "A colour override must not re-author the copy or type geometry")
                self.assertGreater(changed_pixels(*raw), 10, "The actual component must consume the accent before grade")
                self.assertGreater(changed_pixels(*finished), 10, "The accent must survive the finishing chain")

    def test_all_three_thumbnail_concepts_change_in_raw_finished_and_preview_pixels(self):
        expected = {concept["id"] for concept in self.brief["concepts"]}
        for case in self.cases:
            self.assertEqual({row["id"] for row in case["result"]["concepts"]}, expected)
            self.assertTrue(all(row["check_status"] == "valid" for row in case["result"]["concepts"]))
        for identity in sorted(expected):
            for suffix in ("-prefinish.png", ".png", "-168x94.png"):
                with self.subTest(concept=identity, stage=suffix):
                    with Image.open(self.cases[0]["output"] / ("thumbnail-" + identity + suffix)) as before, Image.open(self.cases[1]["output"] / ("thumbnail-" + identity + suffix)) as after:
                        self.assertGreater(changed_pixels(before, after), 5 if suffix == "-168x94.png" else 200)

    def test_flyer_changes_in_raw_and_finished_pixels_with_passing_source_checks(self):
        for case in self.cases:
            self.assertEqual(case["result"]["flyer_checks"]["status"], "passed")
        for filename in ("flyer-prefinish.png", "flyer.png"):
            with self.subTest(stage=filename):
                with Image.open(self.cases[0]["output"] / filename) as before, Image.open(self.cases[1]["output"] / filename) as after:
                    self.assertEqual(before.size, (1080, 1350))
                    self.assertGreater(changed_pixels(before, after), 200)

    def test_packaging_preserves_exact_hero_copy_fonts_and_glyph_geometry(self):
        for case in self.cases:
            self.assertEqual((case["output"] / "assets/hero.png").read_bytes(), self.hero.read_bytes())
            self.assertEqual(json.loads((case["output"] / "brief.json").read_text())["concepts"], self.brief["concepts"])
        manifests = ["flyer-layout.json", *("thumbnail-" + row["id"] + ".json" for row in self.brief["concepts"])]
        for name in manifests:
            pair = [json.loads((case["output"] / name).read_text()) for case in self.cases]
            with self.subTest(manifest=name):
                self.assertEqual(len(pair[0]["text_regions"]), len(pair[1]["text_regions"]))
                for before, after in zip(pair[0]["text_regions"], pair[1]["text_regions"]):
                    for key in ("text", "position", "spec", "font_sha256"):
                        self.assertEqual(before[key], after[key], key)
                    with Image.open(self.cases[0]["output"] / before["mask"]["path"]) as a, Image.open(self.cases[1]["output"] / after["mask"]["path"]) as b:
                        self.assertEqual(a.tobytes(), b.tobytes(), "Different pixels must come from the accent, not rearranged text")


if __name__ == "__main__":
    unittest.main()
