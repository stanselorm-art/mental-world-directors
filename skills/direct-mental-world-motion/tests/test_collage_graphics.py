"""Native raster, exact-clock, role-binding and failure tests for eight planes."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
REPO=SCRIPTS.parents[2]
sys.path.insert(0,str(SCRIPTS))
from compositor.collage_graphics import component_events
from compositor.collage_typography import typography_defaults
from compositor.components import ALL_COMPONENTS, COLLAGE_COMPONENTS, COMPONENTS, render_component
from compositor.profile_skin import bind_scene, skin_component, skin_type
from compositor.typography import clusters, render_type
from compositor.renderer import Renderer
from export_native_plate import render_plate_frame, native_motion_scene
from build_look_profile import build_profile
from look_profile import load_profile
from render_brand_board import component_samples
from test_profile_render import resolved_fixture


def graphic_samples():
    """Original test copy. Timing is shared by every brand, not a styling input."""
    text="We kept our map."
    return {
        "flash_word":{"text":"Again.","words":[{"text":"Again.","start_frame":6,"end_frame":22}],"climax":True,"font_size":68},
        "typewriter_selection":{"text":text,"font_size":25,"typing_frames":list(range(2,2+len(clusters(text)))),
            "selection":{"word_indices":[2,3],"step_frames":[26,31],"punch_start_frame":23,"punch_end_frame":34,"scale":2.4}},
        "hand_drawn_callout":{"path":"M1 4 Q16 0 21 8 C26 18 40 10 42 3","draw_start_frame":3,"draw_end_frame":14},
        "vertical_odometer":{"values":["1990","1997","2002","2008","2012"],"update_frames":[2,8,17,29,39],"font_size":73,"row_height":130},
        "radar_tags":{"rings":4,"radar_center":[.30,.5],"radar_radius":.32,"font_size":22,"tags":[
            {"id":"north","text":"NORTH","position":[.54,.25],"size":[174,54],"start_frame":2,"settle_frame":8},
            {"id":"lane","text":"RIVER","position":[.62,.5],"size":[174,54],"start_frame":10,"settle_frame":16},
            {"id":"park","text":"PARK","position":[.73,.75],"size":[174,54],"start_frame":18,"settle_frame":24}]},
        "speech_stamp_pop":{"variant":"stamp","text":"FILED","font_size":58,"contact_frame":10},
        "ink_bleed":{"text":"Still here.","font_size":62,"reveal_end_frame":20},
        "graphic_metaphor":{"meaning":"Two groups connect across a gap","font_size":22,
            "nodes":[{"id":"left","shape":"circle","meaning":"One group","position":[.20,.46],"size":[.22,.31],
                      "keyframes":[{"frame":0,"x":.2},{"frame":20,"x":.29}],"label":"A"},
                     {"id":"right","shape":"diamond","meaning":"The other group","position":[.78,.54],"size":[.23,.32],
                      "label":"B","color_role":"paper","role_change":{"frame":26,"color_role":"primary_accent","reason":"Shared ownership"}}],
            "links":[{"id":"connection","from":"left","to":"right","meaning":"A bridge between them", "start_frame":8,"end_frame":24,"control":[.5,.16]}]},
    }


def exact_spec(kind, **changes):
    return {"component":kind,"id":"test-"+kind,"kind":"component","size":[720,400],
            "master_size":[1280,720],"start_frame":0,"end_frame":61,**deepcopy(graphic_samples()[kind]),**changes}


def drawing_fixture(root):
    """Isolate graphics from builder tests, but use exact real catalog font bytes."""
    profile=resolved_fixture(root)
    catalog=json.loads((REPO/"assets/fonts/collage-catalog.json").read_text())
    profile["collage_typography"]=typography_defaults()
    for role,key in catalog["defaults"].items():
        record=deepcopy(catalog["fonts"][key]);profile["fonts"][role]=record
        for field in ("path","license_path"):
            record[field]=str(REPO/"assets/fonts"/record[field])
        profile["_runtime"]["fonts"][role]=record["path"]
    return profile


class GraphicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=tempfile.TemporaryDirectory()
        cls.root=Path(cls.folder.name);cls.profile=drawing_fixture(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def render(self,kind,frame=30,*,profile=None,data_frame=None,seed=17,**changes):
        return render_component(exact_spec(kind,**changes),frame=frame,fps=30,seed=seed,asset_root=self.root,
                                look_profile=profile or self.profile,data_frame=data_frame)

    def test_additive_dispatch_preserves_board_sample_registry(self):
        self.assertEqual(COMPONENTS,{s["component"] for s in component_samples()})
        self.assertEqual(len(COMPONENTS),12);self.assertEqual(len(ALL_COMPONENTS),20)
        self.assertEqual(COLLAGE_COMPONENTS,set(graphic_samples()))
        self.assertFalse(COLLAGE_COMPONENTS & COMPONENTS)

    def test_eight_actual_planes_return_distinct_rasters_and_serializable_evidence(self):
        hashes=set()
        for kind in sorted(COLLAGE_COMPONENTS):
            with self.subTest(kind=kind):
                image=self.render(kind,32)
                self.assertTrue(image.getbbox());self.assertEqual(image.mode,"RGBA")
                self.assertEqual(image.info["profile_skin"]["accent"],self.profile["palette"]["primary_accent"])
                self.assertEqual(image.info["profile_sound"],self.profile["sound"])
                self.assertEqual(image.info["profile_motion"],self.profile["motion"])
                self.assertEqual(image.info["typography_role_evidence"]["master_size"],[1280,720])
                json.dumps(image.info,allow_nan=False)
                hashes.add(hashlib.sha256(image.tobytes()).hexdigest())
        self.assertEqual(len(hashes),8)

    def test_no_unprofiled_route_or_fake_font_substitution(self):
        spec=exact_spec("flash_word")
        with self.assertRaisesRegex(ValueError,"profile"):
            render_component(spec,frame=6,fps=30,seed=0,asset_root=self.root)
        with self.assertRaisesRegex(ValueError,"enabled"):
            self.render("flash_word",profile=resolved_fixture(self.root))
        with self.assertRaisesRegex(ValueError,"master_size"):
            self.render("flash_word",master_size=None)
        changed=deepcopy(self.profile);changed["_runtime"]["fonts"]["editorial_serif_italic"]="no-fallback.ttf"
        with self.assertRaisesRegex(ValueError,"font file"):
            self.render("flash_word",profile=changed)

    def test_false_scene_style_is_replaced_with_exact_profile_settings(self):
        base=self.render("ink_bleed",16)
        forced=self.render("ink_bleed",16,font="nonexistent",fontpath="mismatch",color="#FE00AA",accent="#000000",
                           texture_strength=1,tracking=7,glass=True,_profile_motion={"speed":100})
        self.assertEqual(base.tobytes(),forced.tobytes())
        self.assertEqual(base.info["typography_role_evidence"],forced.info["typography_role_evidence"])

    def test_scene_master_dimensions_control_ordinary_type_and_graphics(self):
        descriptive={"id":"caption","kind":"text","size":[320,90],"text":"Hold this exact copy.",
                     "font_role":"condensed_impact_caps","typography_usage":"subject_behind"}
        sample=exact_spec("flash_word");sample.pop("master_size");sample.pop("font_size")
        scene={"width":1920,"height":1080,"look_profile":self.profile,
               "shots":[{"id":"S","layers":[descriptive,sample]}]}
        bound,_=bind_scene(scene,self.root)
        title,graphic=bound["shots"][0]["layers"]
        self.assertEqual(title["font_size"],210);self.assertAlmostEqual(title["tracking"],8.4)
        self.assertEqual(title["text"],descriptive["text"])
        self.assertEqual(graphic["font_size"],62);self.assertEqual(graphic["master_size"],[1920,1080])
        self.assertNotIn("master_size",sample)
        scene["shots"][0]["layers"][0]["master_size"]=[320,90]
        with self.assertRaisesRegex(ValueError,"actual scene"):
            bind_scene(scene,self.root)

    def test_ordinary_role_default_and_collage_tracking_are_distinct(self):
        standard=skin_type({"text":"Mixed Case","font_size":32},self.profile)
        headline=skin_type({"text":"Mixed Case","font_role":"headline_sans","master_size":[1280,720]},self.profile)
        self.assertEqual(standard["tracking"],self.profile["component_skin"]["tracking"])
        self.assertEqual(headline["font_size"],35);self.assertAlmostEqual(headline["tracking"],1.4)
        self.assertEqual(headline["text"],"Mixed Case")

    def test_flash_has_three_blank_paper_frames_and_exact_cue_pop(self):
        blanks=[self.render("flash_word",f) for f in (3,4,5)]
        self.assertEqual(len({image.tobytes() for image in blanks}),1)
        self.assertTrue(all(image.info["display_text"]=="" for image in blanks))
        self.assertGreater(float(np.asarray(blanks[0])[...,:3].std()),0)
        at=self.render("flash_word",6);settled=self.render("flash_word",10.5)
        self.assertEqual(at.info["display_text"],"Again.");self.assertEqual(at.info["blank_frames"],[3,4,5])
        self.assertAlmostEqual(at.info["pop_scale"],.84);self.assertAlmostEqual(settled.info["pop_scale"],1)
        self.assertNotEqual(at.tobytes(),settled.tobytes())
        self.assertEqual(self.render("flash_word",5.8).info["display_text"],"Again.")
        for values in ({"text":"Two words"},{"words":[{"text":"Other","start_frame":6,"end_frame":8}]},
                       {"words":[{"text":"Again.","start_frame":2,"end_frame":8}]}):
            with self.subTest(values=values),self.assertRaises(ValueError):self.render("flash_word",**values)

    def test_typewriter_cursor_follows_exact_non_reflowing_graphemes(self):
        first=self.render("typewriter_selection",2);second=self.render("typewriter_selection",3)
        self.assertEqual(first.info["display_text"],"W");self.assertEqual(second.info["display_text"],"We")
        self.assertGreater(second.info["cursor"][0],first.info["cursor"][0])
        self.assertEqual(first.info["typed_regions"][0]["box"][:2],second.info["typed_regions"][0]["box"][:2])
        text="a\u0301 b c";ticks=list(range(1,len(clusters(text))+1))
        chosen={"word_indices":[1,2],"step_frames":[10,13],"punch_start_frame":8,"punch_end_frame":17,"scale":2.2}
        accented=self.render("typewriter_selection",1,text=text,typing_frames=ticks,selection=chosen)
        self.assertEqual(accented.info["display_text"],"a\u0301")

    def test_typewriter_word_steps_have_two_real_handles_and_full_closeup(self):
        before=self.render("typewriter_selection",25);one=self.render("typewriter_selection",26);two=self.render("typewriter_selection",35)
        self.assertEqual(before.info["selection_handles"],[])
        self.assertEqual(one.info["selection_word_indices"],[2]);self.assertEqual(two.info["selection_word_indices"],[2,3])
        self.assertFalse(two.info["cursor_visible"]);self.assertEqual(len(two.info["selection_handles"]),2)
        self.assertAlmostEqual(two.info["punch_scale"],2.4)
        self.assertGreater(two.info["selection_boxes"][0][2]-two.info["selection_boxes"][0][0],one.info["selection_boxes"][0][2]-one.info["selection_boxes"][0][0])
        for handle in two.info["selection_handles"]:
            x,y=map(round,handle["center"])
            self.assertTrue(0<=x<two.width and 0<=y<two.height)
            self.assertLess(np.max(np.abs(np.array(two.getpixel((x,y))[:3],dtype=int)-np.array([188,158,88]))),4)

    def test_typewriter_refuses_missed_steps_bad_focus_and_unfit_selection(self):
        sample=graphic_samples()["typewriter_selection"]
        for values in ({"typing_frames":[1,2]},
                       {"selection":{**sample["selection"],"word_indices":[2,4]}},
                       {"selection":{**sample["selection"],"scale":2.61}},
                       {"selection":{**sample["selection"],"word_indices":[0,1,2,3],"step_frames":[26,29,32,35],"scale":2.6},"font_size":36}):
            with self.subTest(values=values),self.assertRaises(ValueError):self.render("typewriter_selection",**values)

    def test_typewriter_shutter_samples_share_discrete_information_tick(self):
        frames=[self.render("typewriter_selection",12+v) for v in (-.24,0,.24)]
        self.assertEqual(len({image.tobytes() for image in frames}),1)
        while_zooming=[self.render("typewriter_selection",31+v,data_frame=29) for v in (-.2,.2)]
        self.assertTrue(all(image.info["selection_word_indices"]==[2] for image in while_zooming))
        self.assertNotEqual(while_zooming[0].info["punch_scale"],while_zooming[1].info["punch_scale"])

    def test_callout_trims_true_arc_length_and_finishes_oval_without_arrow(self):
        before=self.render("hand_drawn_callout",2);middle=self.render("hand_drawn_callout",8);after=self.render("hand_drawn_callout",14)
        self.assertIsNone(before.getbbox());self.assertTrue(middle.getbbox());self.assertTrue(after.getbbox())
        actual=sum(math.dist(a,b) for path in middle.info["visible_paths"] for a,b in zip(path,path[1:]))
        self.assertAlmostEqual(actual/middle.info["full_path_length"],middle.info["stroke_progress"],places=6)
        spec=exact_spec("hand_drawn_callout",ellipse=[.05,.12,.9,.76]);del spec["path"]
        oval=render_component(spec,frame=14,fps=30,seed=17,asset_root=self.root,look_profile=self.profile)
        self.assertFalse(oval.info["arrowhead"]);self.assertEqual(oval.info["path_source"],"authored_ellipse")
        self.assertAlmostEqual(math.dist(oval.info["visible_paths"][0][0],oval.info["visible_paths"][0][-1]),0,places=5)
        with self.assertRaisesRegex(ValueError,"0.32"):
            self.render("hand_drawn_callout",draw_end_frame=24)

    def test_odometer_jumps_at_ticks_without_any_shutter_digit_mix(self):
        prior=self.render("vertical_odometer",16);current=self.render("vertical_odometer",17)
        self.assertEqual(prior.info["display_text"],"1997");self.assertEqual(current.info["display_text"],"2002")
        self.assertNotEqual(prior.tobytes(),current.tobytes())
        for offset in (-.25,-.12,0,.12,.25):
            self.assertEqual(current.tobytes(),self.render("vertical_odometer",17+offset).tobytes())
            self.assertEqual(prior.tobytes(),self.render("vertical_odometer",17+offset,data_frame=16).tobytes())
        self.assertEqual(current.info["mask_stops"],[[0,0],[.22,1],[.78,1],[1,0]])
        self.assertEqual(len(current.info["rendered_rows"]),3)

    def test_odometer_mask_has_real_faded_context_and_opaque_center(self):
        image=self.render("vertical_odometer",17);alpha=np.asarray(image.getchannel("A"))
        self.assertEqual(alpha[0].max(),0);self.assertEqual(alpha[-1].max(),0)
        self.assertEqual(alpha[150:250].max(),255)
        self.assertGreater(alpha[:80].max(),0);self.assertLess(alpha[:80].max(),255)
        with self.assertRaisesRegex(ValueError,"one explicit"):
            self.render("vertical_odometer",update_frames=[1,2])
        with self.assertRaisesRegex(ValueError,"solid"):
            self.render("vertical_odometer",row_height=10)

    def test_radar_rings_pulse_and_tags_arrive_in_authored_order(self):
        first=self.render("radar_tags",2);second=self.render("radar_tags",10);third=self.render("radar_tags",28)
        self.assertEqual([row["id"] for row in first.info["tags"]],["north"])
        self.assertEqual([row["id"] for row in second.info["tags"]],["north","lane"])
        self.assertEqual([row["id"] for row in third.info["tags"]],["north","lane","park"])
        self.assertNotEqual(first.info["radar_radii"],second.info["radar_radii"])
        x,y,w,h=map(round,third.info["tags"][-1]["box"])
        self.assertEqual(third.getpixel((x+round(min(w,h)*.16),y+h//2))[3],0)
        self.assertGreater(third.getpixel((x+w-6,y+6))[3],0)
        tags=graphic_samples()["radar_tags"]["tags"];tags[-1]["start_frame"]=9
        with self.assertRaisesRegex(ValueError,"staggered"):self.render("radar_tags",tags=tags)

    def test_speech_and_stamp_have_real_approach_and_different_silhouettes(self):
        stamp=self.render("speech_stamp_pop",0);contact=self.render("speech_stamp_pop",10)
        speech=self.render("speech_stamp_pop",0,variant="speech");settled=self.render("speech_stamp_pop",10,variant="speech")
        self.assertAlmostEqual(stamp.info["pop_scale"],1.5);self.assertAlmostEqual(contact.info["pop_scale"],1)
        self.assertAlmostEqual(speech.info["pop_scale"],.2);self.assertAlmostEqual(settled.info["pop_scale"],1)
        self.assertNotEqual(contact.tobytes(),settled.tobytes())
        self.assertGreater(settled.getpixel((round(.245*720),round(.85*400)))[3],0)
        self.assertEqual(contact.info["authored_events"][0]["family"],"stamp_slam")
        self.assertEqual(contact.info["authored_events"][0]["sync_frame"],10)

    def test_ink_uses_real_seeded_displacement_then_returns_exact_font_alpha(self):
        old=self.render("ink_bleed",0);wet=self.render("ink_bleed",10);dry=self.render("ink_bleed",20)
        self.assertIsNone(old.getbbox());self.assertTrue(wet.getbbox());self.assertTrue(dry.getbbox())
        self.assertNotEqual(wet.tobytes(),self.render("ink_bleed",10,seed=77).tobytes())
        self.assertEqual(wet.tobytes(),self.render("ink_bleed",10,seed=17).tobytes())
        self.assertEqual(dry.tobytes(),self.render("ink_bleed",30,seed=77).tobytes())
        self.assertEqual(dry.info["final_glyph_alpha_sha256"],dry.info["actual_glyph_alpha_sha256"])
        self.assertNotEqual(wet.info["final_glyph_alpha_sha256"],wet.info["actual_glyph_alpha_sha256"])
        self.assertEqual((dry.info["blur_px"],dry.info["displacement_px"]),(0,0))

    def test_metaphor_connects_actual_moving_nodes_then_changes_a_role(self):
        before=self.render("graphic_metaphor",3);middle=self.render("graphic_metaphor",16);after=self.render("graphic_metaphor",30)
        self.assertLess(before.info["nodes"][0]["pose"]["x"],middle.info["nodes"][0]["pose"]["x"])
        self.assertEqual(before.info["relationships"][0]["visible_paths"],[])
        self.assertGreater(middle.info["relationships"][0]["progress"],0)
        self.assertLess(middle.info["relationships"][0]["progress"],1)
        self.assertEqual(after.info["nodes"][1]["color_role"],"primary_accent")
        self.assertEqual(before.info["nodes"][1]["color_role"],"paper")
        bad=graphic_samples()["graphic_metaphor"]["links"];bad[0]["to"]="missing"
        with self.assertRaisesRegex(ValueError,"actual node"):
            self.render("graphic_metaphor",links=bad)

    def test_events_are_real_authored_steps_not_pcm_or_visibility_claims(self):
        for kind in sorted(COLLAGE_COMPONENTS):
            with self.subTest(kind=kind):
                spec=skin_component(exact_spec(kind),self.profile)
                before=deepcopy(spec);events=component_events(spec,30)
                self.assertEqual(before,spec);self.assertTrue(events)
                self.assertEqual(len(events),len({event["id"] for event in events}))
                self.assertTrue(all(event["start_frame"]<event["end_frame"] and event["sync_frame"]==event["start_frame"] for event in events))
                self.assertTrue(all("not observed" in event["scope"] for event in events))
                self.assertEqual(self.render(kind,17).info["authored_events"],events)
        events=component_events(skin_component(exact_spec("typewriter_selection"),self.profile),30)
        self.assertEqual([e["sync_frame"] for e in events if "selection_word_index" in e],[26,31])
        self.assertEqual([e["sync_frame"] for e in events if "cluster_index" in e],graphic_samples()["typewriter_selection"]["typing_frames"])

    def test_role_or_motion_changes_reach_real_pixels(self):
        other=deepcopy(self.profile);other["motion"]["speed"]=1.9;other["palette"]["primary_accent"]="#825641"
        for kind,at in (("ink_bleed",10),("hand_drawn_callout",7),("flash_word",8),("radar_tags",18),("graphic_metaphor",20)):
            with self.subTest(kind=kind):self.assertNotEqual(self.render(kind,at).tobytes(),self.render(kind,at,profile=other).tobytes())

    def test_no_silent_overflow_or_invalid_data_clock(self):
        with self.assertRaisesRegex(ValueError,"overflow|clip"):
            self.render("speech_stamp_pop",5,font_size=240)
        for value in (True,-1,1.25):
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,"data_frame"):
                self.render("vertical_odometer",17,data_frame=value)

    def test_punch_requires_deliberate_context_crop_and_unclipped_selection(self):
        chosen=graphic_samples()["typewriter_selection"]["selection"]
        text="We kept the old map."
        values={"text":text,"typing_frames":list(range(2,len(clusters(text))+2)),"selection":chosen}
        with self.assertRaisesRegex(ValueError,"allow_context_crop"):
            self.render("typewriter_selection",35,**values)
        values["selection"]={**chosen,"allow_context_crop":True}
        image=self.render("typewriter_selection",35,**values)
        self.assertTrue(image.info["allow_context_crop"])
        for handle in image.info["selection_handles"]:
            x,y=handle["center"];r=handle["radius"]
            self.assertGreaterEqual(min(x-r,y-r),0);self.assertLessEqual(x+r,image.width);self.assertLessEqual(y+r,image.height)
        values["selection"]={**values["selection"],"word_indices":[0,1,2,3,4],"step_frames":[26,31,36,41,46]}
        with self.assertRaisesRegex(ValueError,"handles"):
            self.render("typewriter_selection",49,**values)

    def test_stamp_and_transparent_ink_follow_the_declared_carrier(self):
        base=self.render("speech_stamp_pop",10);paper=self.render("speech_stamp_pop",10,ground_role="paper")
        self.assertEqual(base.info["label_carrier"],self.profile["palette"]["base"])
        self.assertEqual(paper.info["label_carrier"],self.profile["palette"]["paper"])
        self.assertTrue(paper.info["stamp_casing"])
        self.assertGreaterEqual(min(base.info["label_contrast_ratio"],paper.info["label_contrast_ratio"]),4.5)
        self.assertNotEqual(base.info["text_ink"],paper.info["text_ink"])
        for kind in ("vertical_odometer","ink_bleed"):
            with self.subTest(kind=kind):
                self.assertNotEqual(self.render(kind,30).tobytes(),self.render(kind,30,ground_role="paper").tobytes())
        with self.assertRaisesRegex(ValueError,"paper"):
            self.render("flash_word",ground_role="base")

    def test_real_tier_a_plate_and_tier_b_source_share_retained_information_state(self):
        # Actual seven-role profile, producer, renderer, three-sample plate,
        # and final whole-composition cadence. No simulated successful profile.
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/"look_profile.json"
            build_profile(output=out,collage_typography=True,cadence="posterize_10")
            profile=load_profile(out)
            spec=exact_spec("vertical_odometer",size=[320,180],font_size=29,row_height=60)
            spec.pop("master_size")
            value={"schema":"documentary-native-plate/1","kind":"component","look_profile":str(out),
                   "fps":30,"start_frame":0,"end_frame":61,"seed":17,"spec":spec}
            plate=render_plate_frame(value,profile,17)
            self.assertEqual(plate.size,(320,180));self.assertEqual(len(plate.info["native_motion"]["sample_times"]),3)
            self.assertGreater(np.asarray(plate.getchannel("A")).max(),200)
            self.assertEqual(plate.getpixel((0,0))[3],0)
            self.assertEqual(len(plate.info["native_motion"]["events"]),5)
            renderer=Renderer(native_motion_scene(value,profile),folder)
            # At 30/10 retained updates are 0,3,...,15,18. The authored
            # frame-17 change remains on the old information state until 18.
            early=renderer.render(15);held=renderer.render(17)
            self.assertEqual(early.tobytes(),held.tobytes());self.assertEqual(renderer.frame_evidence["source_frame"],15)
            actual=renderer.render(18);self.assertNotEqual(held.tobytes(),actual.tobytes())
            rows=list(renderer.frame_evidence["source_metadata"].values())
            source=next(row["metadata"] for row in rows if row["layer_id"]==spec["id"])
            self.assertEqual(source["display_text"],"2002");self.assertEqual(source["information_frame"],18)
            self.assertEqual(source["typography_role_evidence"]["master_size"],[320,180])


if __name__=="__main__":unittest.main()
