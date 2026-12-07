"""Actual-pixel regression tests for profile-driven native components and board.

Pixel fixtures supply a resolved runtime object to isolate native drawing from
the separately tested profile builder/validator. Integration tests below also
exercise on-disk profiles, scene-relative paths, fingerprints and resume.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
REPO=SCRIPTS.parents[2]
sys.path.insert(0,str(SCRIPTS))
from compositor.components import COMPONENTS,render_component
from compositor.finishing import DEFAULT_FINISHING
from compositor.profile_skin import (material_plane,motion_progress,profile_keyframes,
                                     skin_component,skin_type)
from compositor.typography import render_type
from compositor.renderer import Renderer, fingerprint, open_local_image
from compositor.cli import render_project
from render_brand_board import board_image,component_samples


def resolved_fixture(root):
    catalog=json.loads((REPO/"assets/fonts/catalog.json").read_text())["fonts"]
    fonts={role:deepcopy(catalog[key]) for role,key in (("display","yrsa-bold"),("text","lato-regular"),("numerals","lato-bold"))}
    for value in fonts.values():
        for key in ("path","license_path"): value[key]=str(REPO/"assets/fonts"/value[key])
    palette={"base":"#102D27","ink":"#F4EFD9","primary_accent":"#BC9E58","secondary_accent":"#778F78","warning":"#C76644","paper":"#F4EFD9","paper_ink":"#102D27","accent_ink":"#102D27"}
    profile={"schema":"documentary-look-profile/1","brand":"Fictional Profile Study","palette":palette,"brand_colors":[palette[k] for k in ("base","ink","primary_accent")],"fonts":fonts,
             "finishing":deepcopy(DEFAULT_FINISHING),"grade":{"parameters":deepcopy(DEFAULT_FINISHING["grade"])},
             "textures":{"paper_kind":"parchment","surface":"velvet","edge":"clean","grain_character":"fine","strength":.025},
             "motion":{"easing":"ease_in_out_cubic","overshoot":0,"speed":.85,"highlight_style":"swipe","transition_seconds":.7},
             "component_skin":{"corner_radius":6,"line_width":2,"padding":24,"tracking":0,"line_spacing":1.1,"icon_style":"line","shadow_opacity":.2},
             "sound":{"identity":"soft local tone"},"thumbnail":{"background_role":"base","text_role":"ink","accent_role":"primary_accent","hero_treatment":"paper_object","max_words":4,"display_weight":"heavy"}}
    path=root/"pixel_fixture.json";path.write_text(json.dumps(profile))
    profile["_runtime"]={"root":str(root),"profile_path":str(path),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"fonts":{r:q["path"] for r,q in fonts.items()}}
    return profile


class ProfilePixelTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.profile=resolved_fixture(self.root)
    def tearDown(self): self.tmp.cleanup()
    def image(self,spec,profile=None,frame=60):
        return render_component({"size":[640,360],"font_size":32,"label_size":18,"start_frame":0,"end_frame":61,**spec},frame=frame,fps=30,seed=17,asset_root=self.root,look_profile=profile or self.profile)

    def test_accent_and_font_changes_reach_every_real_component(self):
        accent=deepcopy(self.profile);accent["palette"]["primary_accent"]="#C83EA5"
        font=deepcopy(self.profile);alternate=str(REPO/"assets/fonts/OpenSans-CondBold.ttf")
        for role in font["fonts"]: font["_runtime"]["fonts"][role]=alternate
        samples=component_samples();self.assertEqual({x["component"] for x in samples},COMPONENTS)
        for item in samples:
            with self.subTest(component=item["component"]):
                before=self.image(item);recoloured=self.image(item,accent);retyped=self.image(item,font)
                self.assertNotEqual(before.tobytes(),recoloured.tobytes())
                self.assertNotEqual(before.tobytes(),retyped.tobytes())
                self.assertTrue(all(Path(row["font_path"]).samefile(alternate) for row in retyped.info["text_regions"]))

    def test_scene_specific_style_values_cannot_override_profile(self):
        spec={"component":"lower_third","text":"Exact content","subtitle":"Exact role","font":"missing.ttf","fontpath":"also-missing.ttf","color":"#ff0000","paper_color":"#ff0000","accent":"#ff0000","texture_strength":0,"corner_radius":61,"tracking":7,"line_spacing":1.5}
        actual=skin_component(spec,self.profile)
        self.assertEqual(actual["text"],spec["text"]);self.assertNotIn("fontpath",actual)
        self.assertEqual(actual["color"],self.profile["palette"]["paper_ink"])
        self.assertEqual(actual["corner_radius"],self.profile["component_skin"]["corner_radius"])
        self.assertEqual(actual["texture_strength"],self.profile["textures"]["strength"])
        self.assertEqual(actual["tracking"],self.profile["component_skin"]["tracking"])
        self.assertEqual(actual["font"],self.profile["_runtime"]["fonts"]["text"])
        self.assertTrue(self.image(spec).getbbox())

    def test_material_family_edge_and_line_weight_change_pixels(self):
        item={"component":"document_callout","title":"A source","text":"Exact words remain intact."}
        baseline=self.image(item)
        for field,value in (("paper_kind","newsprint"),("surface","metal"),("grain_character","coarse"),("edge","torn")):
            changed=deepcopy(self.profile);changed["textures"][field]=value
            with self.subTest(field=field): self.assertNotEqual(baseline.tobytes(),self.image(item,changed).tobytes())
        changed=deepcopy(self.profile);changed["component_skin"]["line_width"]=6
        self.assertNotEqual(self.image({"component":"newspaper_headline","text":"The same news"}).tobytes(),self.image({"component":"newspaper_headline","text":"The same news"},changed).tobytes())

    def test_motion_changes_progress_but_keeps_exact_data_and_endpoints(self):
        slow=deepcopy(self.profile);fast=deepcopy(self.profile)
        slow["motion"].update(speed=.5,overshoot=.25);fast["motion"].update(speed=2,overshoot=.25)
        item={"component":"counter","from":0,"to":42,"label":"exact endpoint"}
        self.assertLess(self.image(item,slow,20).info["value"],self.image(item,fast,20).info["value"])
        for profile in (slow,fast):
            self.assertEqual(self.image(item,profile,0).info["value"],0)
            self.assertEqual(self.image(item,profile,60).info["display_text"],"42")
            self.assertTrue(all(0<=motion_progress(t/100,profile["motion"])<=1 for t in range(101)))
        self.assertEqual(self.image(item,fast,22).tobytes(),self.image(item,fast,22).tobytes())

    def test_low_contrast_graph_marks_keep_brand_accent_with_ink_casing(self):
        from PIL import ImageColor
        profile=deepcopy(self.profile);profile["palette"]["primary_accent"]=profile["palette"]["paper"]
        original=deepcopy(profile["palette"])
        for item in component_samples():
            if item["component"] not in {"data_chart","map_route","timeline_bar"}: continue
            spec=skin_component({"size":[640,360],"font_size":32,"label_size":18,"start_frame":0,"end_frame":61,**item},profile)
            self.assertTrue(spec["_accent_needs_outline"])
            plain=deepcopy(spec);plain["_accent_needs_outline"]=False
            outlined=render_component(spec,frame=60,fps=30,seed=17,asset_root=self.root)
            control=render_component(plain,frame=60,fps=30,seed=17,asset_root=self.root)
            ink=np.array(ImageColor.getrgb(profile["palette"]["paper_ink"]))
            accent=np.array(ImageColor.getrgb(original["primary_accent"]))
            pixels=np.asarray(outlined)[...,:3];previous=np.asarray(control)[...,:3]
            with self.subTest(component=item["component"]):
                self.assertGreater(np.sum(np.all(pixels==ink,axis=-1)),np.sum(np.all(previous==ink,axis=-1)))
                self.assertGreater(np.sum(np.all(pixels==accent,axis=-1)),0)
                self.assertTrue(outlined.info["graphic_contrast"]["ink_casing"])
        self.assertEqual(profile["palette"],original)

    def test_spatial_curves_do_not_move_authored_keyframe_times(self):
        profile=self.profile["motion"]
        spec={"_profile_motion":profile,"keyframes":[{"frame":10,"x":0,"opacity":0},{"frame":50,"x":100,"opacity":1}]}
        self.assertEqual(profile_keyframes(spec,10,{"x":0,"opacity":1}),{"x":0,"opacity":0})
        self.assertEqual(profile_keyframes(spec,50,{"x":0,"opacity":1}),{"x":100,"opacity":1})
        self.assertEqual(profile_keyframes(spec,51,{"x":0,"opacity":1}),{"x":100,"opacity":1})

    def test_all_four_profile_highlights_have_real_distinct_pixels(self):
        spec={"size":[640,180],"text":"Signal","font_size":50,"padding":36,"align":"center","words":[{"text":"Signal","start_frame":5,"end_frame":20}]}
        outputs=[]
        for style in ("swipe","box","scale_pop","glow"):
            profile=deepcopy(self.profile);profile["motion"].update(highlight_style=style,overshoot=.12)
            image=render_type(spec,frame=7,fps=30,asset_root=self.root,look_profile=profile)
            outputs.append(image.tobytes());self.assertTrue(image.info["words"][0]["highlighted"])
        self.assertEqual(len(set(outputs)),4)

    def test_board_uses_every_component_exact_font_and_graded_swatches(self):
        image,report=board_image(self.profile,seed=22)
        self.assertEqual(image.size,(1800,2700))
        self.assertEqual({row["component"] for row in report["components"]},COMPONENTS)
        paths=set(self.profile["_runtime"]["fonts"].values())
        self.assertEqual({row["font_path"] for row in report["type_regions"]},paths)
        for row in report["swatches"]:
            x,y,w,h=row["box"]
            self.assertEqual(image.getpixel((x+w//2,y+25)),tuple(row["before"]))
            self.assertEqual(image.getpixel((x+w//2,y+100)),tuple(row["after"]))
        self.assertEqual(report["approval"],"pending_human_review")
        changed=deepcopy(self.profile);changed["palette"]["primary_accent"]="#C83EA5"
        alternate,other=board_image(changed,seed=22)
        self.assertNotEqual(image.tobytes(),alternate.tobytes())
        self.assertNotEqual(report["thumbnail_sha256"],other["thumbnail_sha256"])
        self.assertTrue(all(a["sha256"]!=b["sha256"] for a,b in zip(report["components"],other["components"])))


def tiny_scene():
    return {"schema":"mental-world-compositor/1","width":96,"height":64,"fps":24,"total_frames":6,"seed":17,"motion_blur":{"subframes":3,"shutter":.5},
            "shots":[{"id":"S1","start_frame":0,"end_frame":6,"camera":{"keyframes":[{"frame":0,"x":-2},{"frame":5,"x":2}]},
                       "layers":[{"id":role,"role":role,"kind":"shape","size":[34,34],"shape":"ellipse","fill":color,"x":48,"y":32,"z":z}
                                 for role,color,z in [("background","#234553",1800),("midground","#aabbcc",0),("foreground","#d6a15f",-600),("atmosphere","#ffffff20",-700)]]}],"transitions":[]}


class ProfileIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from build_look_profile import build_profile
        cls.fixture=tempfile.TemporaryDirectory()
        cls.fixture_root=Path(cls.fixture.name)/"profile with spaces"
        build_profile(kit={"schema":"documentary-brand-kit/1","name":"Fixture","fictional":True,"fonts":{"display":"lato-bold","text":"lato-regular","numerals":"lato-bold"}},output=cls.fixture_root/"look_profile.json")
    @classmethod
    def tearDownClass(cls): cls.fixture.cleanup()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.profile_dir=self.root/"brand look";shutil.copytree(self.fixture_root,self.profile_dir)
        self.profile_path=self.profile_dir/"look_profile.json"
        self.scene_path=self.root/"scenes"/"scene.json";self.scene_path.parent.mkdir()
        self.scene=tiny_scene();self.scene["look_profile"]=os.path.relpath(self.profile_path,self.scene_path.parent)
        self.scene_path.write_text(json.dumps(self.scene))
    def tearDown(self): self.tmp.cleanup()

    def test_scene_relative_profile_controls_style_and_fingerprint_inputs(self):
        from look_profile import load_profile
        profile=load_profile(self.profile_path);renderer=Renderer(self.scene,self.scene_path.parent)
        self.assertEqual(renderer.scene["background"],profile["palette"]["base"])
        self.assertEqual(renderer.scene["finishing"],profile["finishing"])
        atmosphere=renderer.scene["shots"][0]["layers"][-1]
        self.assertEqual(atmosphere["fill"][-1],32)
        self.assertEqual(atmosphere["_profile_motion"],profile["motion"])
        _,evidence=fingerprint(self.scene,self.scene_path.parent,1,3)
        for path in [str(self.profile_path),profile["_runtime"]["lut_path"],*profile["_runtime"]["assets"]]:
            self.assertIn(path,evidence["assets"])
        self.assertIn("documentary-look-profile.schema.json",evidence["code"])

    def test_profile_mutation_refuses_stale_resume_without_touching_checkpoint(self):
        output=self.root/"render";render_project(self.scene_path,output,end=1)
        checkpoint=(output/"checkpoint.json").read_bytes()
        before=fingerprint(self.scene,self.scene_path.parent,1,3)[0]
        profile=json.loads(self.profile_path.read_text());profile["motion"]["speed"]=1.25
        self.profile_path.write_text(json.dumps(profile))
        self.assertNotEqual(before,fingerprint(self.scene,self.scene_path.parent,1,3)[0])
        with self.assertRaisesRegex(ValueError,"Inputs changed"):
            render_project(self.scene_path,output,resume=True)
        self.assertEqual(checkpoint,(output/"checkpoint.json").read_bytes())

    def test_mutated_font_and_lut_assets_are_rejected_before_resume(self):
        from look_profile import load_profile
        profile=load_profile(self.profile_path)
        for path in (Path(profile["_runtime"]["fonts"]["display"]),Path(profile["_runtime"]["lut_path"])):
            original=path.read_bytes();path.write_bytes(original+b"\nchanged asset")
            with self.subTest(path=path.name),self.assertRaisesRegex(ValueError,"Invalid look profile"):
                fingerprint(self.scene,self.scene_path.parent,1,3)
            path.write_bytes(original)

    def test_effect_aliases_and_procedural_edges_obey_profile(self):
        scene=deepcopy(self.scene);layer=scene["shots"][0]["layers"][1]
        layer.update(shape="rectangle",size=[90,60],surface_texture={"kind":"halftone","options":{"strength":.5}},mask={"kind":"torn_paper","options":{"margin":15,"roughness":10}})
        layer["effects"]={name:{"color":"#FF0000","radius":2,"opacity":.4} for name in ("glow","outer_glow","inner_glow","rim_light","shadow")}
        layer["effects"]["torn_paper"]={"margin":15,"roughness":10}
        renderer=Renderer(scene,self.scene_path.parent);actual=renderer.scene["shots"][0]["layers"][1];profile=renderer.profile
        self.assertNotIn("mask",actual);self.assertNotIn("torn_paper",actual["effects"])
        self.assertEqual(actual["_profile_edge"]["edge"],profile["textures"]["edge"])
        self.assertEqual(actual["surface_texture"]["profile_material"]["surface"],profile["textures"]["surface"])
        for name in ("glow","outer_glow","inner_glow"):
            self.assertEqual(actual["effects"][name]["color"],profile["palette"]["primary_accent"])
        self.assertEqual(actual["effects"]["rim_light"]["color"],profile["palette"]["ink"])
        self.assertEqual(actual["effects"]["shadow"]["color"],profile["palette"]["base"])
        pixels=np.asarray(renderer.source(actual,0))
        self.assertFalse(np.any(pixels[...,0].astype(int)>pixels[...,1].astype(int)+2))
        # A clean profile removes the old procedural 15px tear; its actual
        # silhouette still reaches this interior pixel beside the corner.
        plain=deepcopy(actual);plain.pop("effects");plain.pop("surface_texture")
        self.assertEqual(renderer.source(plain,0).getpixel((6,6))[3],255)

    def test_manifest_records_effective_profile_finish_and_fixed_blur(self):
        report=render_project(self.scene_path,self.root/"render",end=1)
        settings=json.loads((self.root/"render"/"finishing.json").read_text())
        profile=json.loads(self.profile_path.read_text())
        self.assertEqual(settings["settings"],profile["finishing"])
        self.assertEqual(report["look_profile"]["profile_path"],str(self.profile_path))
        self.assertEqual(settings["motion_blur"]["subframes"],3)
        with self.assertRaisesRegex(ValueError,"3–5 temporal"):
            Renderer(self.scene,self.scene_path.parent,subframes=1)

    def test_exact_local_svg_rasterization_and_unsafe_vector_refusal(self):
        path=self.root/"mark.svg"
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100"><path fill="#123456" d="M10 10H90V90H10Z"/></svg>')
        original=path.read_bytes();image=open_local_image(path,[200,200])
        self.assertEqual(image.size,(200,200));self.assertEqual(image.getpixel((100,100)),(18,52,86,255))
        self.assertEqual(image.getpixel((0,0))[3],0)
        self.assertEqual(path.read_bytes(),original)
        self.assertEqual(image.info["vector_source"]["sha256"],hashlib.sha256(original).hexdigest())
        for fragment in ('<image href="https://invalid.example/image.png"/>','<text>Unlicensed fallback</text>'):
            path.write_text('<svg xmlns="http://www.w3.org/2000/svg">'+fragment+'</svg>')
            with patch("compositor.renderer.subprocess.run") as process,self.assertRaisesRegex(ValueError,"vector paths"):
                open_local_image(path,[200,200])
            process.assert_not_called()


class SourceCacheTests(unittest.TestCase):
    def test_cached_sources_equal_uncached_pixels_at_every_sample_and_hold(self):
        class UncachedRenderer(Renderer):
            def source(self,layer,frame):
                self.cache.clear()
                return super().source(layer,frame)
        scene=tiny_scene();scene.update(width=320,height=240,total_frames=12)
        shot=scene["shots"][0];shot["end_frame"]=12
        shot["layers"][1]={"id":"card","role":"midground","kind":"component","component":"counter","size":[220,170],"font":str(REPO/"assets/fonts/Lato-Bold.ttf"),"font_size":48,"label_size":16,"label":"Exact data","from":0,"to":42,"start_frame":2,"end_frame":6,"x":160,"y":120,"z":0,"keyframes":[{"frame":0,"rotation":-5},{"frame":11,"rotation":5}]}
        cached=Renderer(scene,REPO);uncached=UncachedRenderer(scene,REPO)
        for frame in (0,3,6,11,3,1,5):
            with self.subTest(frame=frame): self.assertEqual(cached.render(frame).tobytes(),uncached.render(frame).tobytes())
        with patch("compositor.renderer.render_component",wraps=render_component) as raster:
            fresh=Renderer(scene,REPO)
            fresh.render(8);fresh.render(10)
            self.assertEqual(raster.call_count,1)
        self.assertEqual(len(fresh.sample_times(10)),3)
        fresh.render(0);fresh.render(8);fresh.render(0)
        data=next(row["metadata"] for row in fresh.source_metadata.values() if row["layer_id"]=="card")
        self.assertEqual(data["display_text"],"0")
        self.assertEqual(data["raster_phase"],"data_before")


if __name__=="__main__": unittest.main()
