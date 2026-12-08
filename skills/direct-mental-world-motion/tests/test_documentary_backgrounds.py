"""Material structure and continuity checks, not an artistic pass label."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image, ImageColor

REPO = Path(__file__).resolve().parents[3]
DEMO = REPO / "examples/documentary-demo"
SCRIPTS = REPO / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
from compositor.backgrounds import background_plane
from compositor.renderer import Renderer, project
from build_look_profile import build_profile


def kit(name):
    return json.loads((DEMO / "brands" / name / "brand_kit.json").read_text())


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, DEMO / filename)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


class DocumentaryBackgroundTests(unittest.TestCase):
    def test_material_is_deterministic_and_does_not_depend_on_company_name(self):
        profile = kit("northvale")
        original = deepcopy(profile)
        first = background_plane((384,216), profile, 61027)
        renamed = deepcopy(profile)
        renamed["name"] = "Unrelated supplied company"
        renamed["brand"] = {"name":"Another name"}
        np.testing.assert_array_equal(first, background_plane(first.size, renamed, 61027))
        self.assertEqual(profile, original)
        self.assertFalse(np.array_equal(first, background_plane(first.size, profile, 61028)))
        self.assertTrue(first.info["background_material"]["global_field"])
        self.assertFalse(first.info["background_material"]["temporal_noise"])

    def test_structure_changes_with_material_even_when_palette_is_identical(self):
        fine, coarse = kit("northvale"), kit("voltcrate")
        coarse["palette"] = deepcopy(fine["palette"])
        coarse["textures"]["strength"] = fine["textures"]["strength"]
        a = np.asarray(background_plane((768,432),fine,61027),np.float32)
        b = np.asarray(background_plane((768,432),coarse,61027),np.float32)
        self.assertFalse(np.array_equal(a,b))
        # Brushing has longer horizontal structures than vertical ones. An
        # isotropic per-pixel grain increase would not meet this check.
        horizontal = np.abs(np.diff(b[...,1],axis=1)).mean()
        vertical = np.abs(np.diff(b[...,1],axis=0)).mean()
        self.assertGreater(vertical, horizontal * 1.2)
        self.assertEqual(int(a[...,3].min()),255)
        self.assertEqual(int(b[...,3].min()),255)

    def test_zero_material_strength_preserves_the_exact_selected_palette_role(self):
        for name in ["northvale","voltcrate"]:
            profile = kit(name)
            profile["textures"]["strength"] = 0
            for role in ["base","secondary_accent"]:
                with self.subTest(name=name,role=role):
                    image = background_plane((64,36),profile,61027,background_role=role)
                    expected = ImageColor.getcolor(profile["palette"][role],"RGBA")
                    self.assertEqual(image.getextrema(),tuple((x,x) for x in expected))

    def test_every_declared_paper_and_surface_renders_an_opaque_local_plane(self):
        profile = kit("northvale")
        for paper in ["parchment","newsprint","kraft","glossy"]:
            for surface in ["paper","velvet","metal","concrete","glass"]:
                with self.subTest(paper=paper,surface=surface):
                    value = deepcopy(profile)
                    value["textures"].update(paper_kind=paper,surface=surface)
                    image = background_plane((128,72),value,27)
                    self.assertEqual((image.size,image.mode),((128,72),"RGBA"))
                    self.assertEqual(image.getchannel("A").getextrema(),(255,255))

    def test_unsupported_materials_or_sizes_do_not_silently_fall_back(self):
        for field,value in [("surface","unknown"),("paper_kind","unknown"),
                            ("grain_character","unknown"),("edge","unknown"),("strength",.2)]:
            with self.subTest(field=field):
                profile = kit("northvale"); profile["textures"][field] = value
                with self.assertRaises(ValueError): background_plane((64,36),profile,1)
        for size in [(0,36),(64,1),(True,36),(10000,10000)]:
            with self.subTest(size=size):
                with self.assertRaises(ValueError): background_plane(size,kit("northvale"),1)

    @unittest.skipUnless(shutil.which("ffmpeg"),"The existing local voice fixture needs FFmpeg")
    def test_demo_reuses_one_bound_background_behind_every_shot(self):
        art = module("documentary_background_art_test","demo_art.py")
        with mock.patch.dict(sys.modules,{"demo_art":art}):
            plan_module = module("documentary_background_plan_test","demo_plan.py")
        audio = module("documentary_background_audio_test","demo_audio.py")
        with tempfile.TemporaryDirectory(prefix="documentary-background-test-") as temporary:
            root = Path(temporary)
            voice = audio.prepare_voice(root/"voice")
            plan,_ = plan_module.build_demo_plan(voice,bpm=100)
            profile_path = root/"direction/look_profile.json"
            build_profile(DEMO/"brands/northvale/brand_kit.json",output=profile_path,project_bpm=100)
            # This test concerns actual scene construction and backdrop reuse;
            # fifty expensive physical prop studies are covered elsewhere.
            with mock.patch.object(art,"prop",return_value=Image.new("RGBA",(8,8),(255,255,255,255))):
                scene,_,assets = art.build_scene(plan,profile_path,root/"art")
            layers = [next(x for x in shot["layers"] if x["id"]=="material-background") for shot in scene["shots"]]
            self.assertEqual(len(layers),50)
            self.assertTrue(all(layer==layers[0] for layer in layers))
            self.assertEqual(len(assets["backgrounds"]),1)
            record=assets["backgrounds"][0]
            path=root/"art"/record["path"]
            self.assertEqual(record["sha256"],hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(record["profile_sha256"],assets["profile_sha256"])
            self.assertIn("compositor/backgrounds.py",assets["generator_sources"])
            self.assertEqual(len(assets["assets"]),100)
            renderer=Renderer(scene,root/"art",scale=.1)
            for boundary in scene["transitions"]:
                index=next(i for i,shot in enumerate(scene["shots"]) if shot["id"]==boundary["from"])
                before,after=renderer.scene["shots"][index:index+2]
                frame=boundary["cut_frame"]
                a=renderer.shot(before,frame,only_layer="material-background")
                b=renderer.shot(after,frame,only_layer="material-background")
                np.testing.assert_array_equal(a,b)
                self.assertEqual(float(a[...,3].min()),1)
            for shot in scene["shots"]:
                for frame in [shot["start_frame"],shot["end_frame"]-1]:
                    transformed=project(layers[0],shot["camera"],frame,1920,1080)
                    half_w=layers[0]["size"][0]*transformed["scale"]/2
                    half_h=layers[0]["size"][1]*transformed["scale"]/2
                    self.assertLess(transformed["x"]-half_w,0)
                    self.assertGreater(transformed["x"]+half_w,1920)
                    self.assertLess(transformed["y"]-half_h,0)
                    self.assertGreater(transformed["y"]+half_h,1080)


if __name__ == "__main__":
    unittest.main()
