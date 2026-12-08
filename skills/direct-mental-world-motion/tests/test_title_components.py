"""Real brand-vector pixels, exact title copy and global chapter timing."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
REPO=SCRIPTS.parents[2]
sys.path.insert(0,str(SCRIPTS))
from build_look_profile import build_profile
from look_profile import load_profile
from compositor.components import render_component
from compositor.renderer import open_local_image,Renderer


class TitleComponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);cls.profiles={}
        for brand in ("northvale","voltcrate"):
            path=cls.root/brand/"look_profile.json"
            kit=REPO/f"examples/documentary-demo/brands/{brand}/brand_kit.json"
            bpm=json.loads(kit.read_text())["sound"]["bpm"]
            build_profile(kit=kit,output=path,project_bpm=bpm)
            cls.profiles[brand]=load_profile(path)
        path=cls.root/"neutral"/"look_profile.json";build_profile(output=path)
        cls.neutral=load_profile(path)
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def render(self,kind,profile=None,frame=20,**changes):
        spec={"component":kind,"size":[800,420],"font_size":42,"label_size":22,"text":"The shared route","subtitle":"An original fictional film","start_frame":5,"end_frame":21}
        if kind=="chapter_card": spec["chapter_number"]="02"
        spec.update(changes)
        profile=profile or self.profiles["northvale"]
        return render_component(spec,frame=frame,fps=24,seed=17,asset_root=self.root,look_profile=profile)

    def test_title_and_end_card_keep_exact_supplied_vector_rgb(self):
        for brand,profile in self.profiles.items():
            for kind in ("title_sting","end_card"):
                with self.subTest(brand=brand,kind=kind):
                    source=Path(profile["_runtime"]["logo_path"]);before=source.read_bytes()
                    image=self.render(kind,profile,require_logo=True)
                    evidence=image.info["logo_source"]
                    self.assertEqual(evidence["sha256"],hashlib.sha256(before).hexdigest())
                    x,y,w,h=evidence["mark_box"]
                    mark=open_local_image(source,[w,h]);pixels=np.asarray(mark)
                    actual=np.asarray(image)[y:y+h,x:x+w]
                    opaque=pixels[...,3]==255
                    self.assertGreater(np.sum(opaque),100)
                    np.testing.assert_array_equal(actual[...,:3][opaque],pixels[...,:3][opaque])
                    self.assertEqual(source.read_bytes(),before)
                    self.assertEqual(evidence["opacity"],1)

    def test_all_new_components_use_brand_and_exact_clock_endpoints(self):
        for kind in ("title_sting","chapter_card","end_card"):
            with self.subTest(kind=kind):
                north=self.render(kind,self.profiles["northvale"])
                volt=self.render(kind,self.profiles["voltcrate"])
                self.assertNotEqual(north.tobytes(),volt.tobytes())
                self.assertNotEqual(self.render(kind,frame=5).tobytes(),north.tobytes())
                self.assertEqual(north.tobytes(),self.render(kind,frame=30).tobytes())
                self.render(kind,frame=12);self.render(kind,frame=30)
                self.assertEqual(self.render(kind,frame=12).tobytes(),self.render(kind,frame=12).tobytes())
                self.assertEqual(north.info["sound_event"],"graphic."+kind)
                self.assertEqual(north.info["profile_sound"],self.profiles["northvale"]["sound"])

    def test_chapter_uses_exact_identifier_and_distinct_font_roles(self):
        profile=self.profiles["voltcrate"]
        image=self.render("chapter_card",profile,chapter_number="II",chapter_label="PART",text="An exact chapter")
        regions={r["text"]:r for r in image.info["text_regions"]}
        self.assertEqual(regions["II"]["font_path"],profile["_runtime"]["fonts"]["numerals"])
        self.assertEqual(regions["An exact chapter"]["font_path"],profile["_runtime"]["fonts"]["display"])
        self.assertEqual(regions["PART"]["font_path"],profile["_runtime"]["fonts"]["text"])
        self.assertEqual(image.info["chapter_number"],"II")

    def test_no_logo_is_typography_only_or_explicitly_refused(self):
        for kind in ("title_sting","end_card"):
            image=self.render(kind,self.neutral)
            self.assertNotIn("logo_source",image.info)
            self.assertFalse(image.info["title_system"]["exact_logo_present"])
            with self.assertRaisesRegex(ValueError,"exact licensed logo"):
                self.render(kind,self.neutral,require_logo=True)

    def test_invalid_copy_number_and_logo_requirements_fail(self):
        for kind in ("title_sting","chapter_card","end_card"):
            with self.subTest(kind=kind),self.assertRaisesRegex(ValueError,"nonempty title"):
                self.render(kind,text="")
        for value in (0,False,None,""):
            with self.subTest(chapter=value),self.assertRaisesRegex(ValueError,"chapter_number"):
                self.render("chapter_card",chapter_number=value)
        with self.assertRaisesRegex(ValueError,"require_logo"):
            self.render("title_sting",require_logo="yes")
        with self.assertRaisesRegex(ValueError,"overflow"):
            self.render("end_card",text="Unabridgedcopy"*100)


if __name__=="__main__": unittest.main()
