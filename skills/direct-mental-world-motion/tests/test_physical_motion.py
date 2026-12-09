"""Independent geometry, pixel, cache and cue proofs for physical entrances.

These small procedural fixtures do not claim a film's artistic acceptance.
No generator, network, Node or additional dependency is needed.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw, PngImagePlugin

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
from compositor.easing import ease,NAMED_CURVES
from compositor.physical_motion import (PRESETS,prepare_layer,prepare_scene,evaluate_motion,events_for_layer,
    hand_path_state,hand_transform,raster_motion_points,shake_offset,select_preset,preset_weights,diorama_depths)
from compositor.renderer import (Renderer,project,plane_matrix,projected_points,warp_plane,premultiply,
                                 unpremultiply,fingerprint,scene_assets,validate_scene)
from export_native_plate import (SCHEMA as PLATE_SCHEMA,export_plate,render_plate_frame,
                                 native_motion_scene,validate_spec)


def motion_profile(overshoot=.12,speed=1,archetype="Jester"):
    return {"motion":{"overshoot":overshoot,"speed":speed},"sound":{"identity":"fixture wood"},
            "palette":{"primary_accent":"red"},"textures":{"strength":.03},
            "component_skin":{"line_width":3},"brand":{"archetypes":[archetype]}}


def base_layer(preset="rise_snap",**motion):
    return {"id":"hero","role":"midground","kind":"shape","size":[90,60],"shape":"rectangle",
            "box":[1,1,88,58],"fill":"white","x":180,"y":120,
            "physical_motion":{"preset":preset,**motion}}


def prepared(layer,profile=None,*,width=1920,height=1080,end=90):
    return prepare_layer(layer,fps=30,width=width,height=height,shot_start=0,shot_end=end,
                         profile=profile,seed=17)


def scene(layer,*,width=360,height=240,end=90):
    inert=[{"id":"empty-"+role,"role":role,"kind":"shape","size":[1,1],"opacity":0,"fill":"black"}
           for role in ("background","midground","foreground","atmosphere") if role!=layer["role"]]
    return {"schema":"mental-world-compositor/1","width":width,"height":height,"fps":30,
            "total_frames":end,"seed":17,"background":"black","motion_blur":{"subframes":3,"shutter":.5},
            "shots":[{"id":"S1","start_frame":0,"end_frame":end,"layers":[layer,*inert]}],"transitions":[]}


class MotionMathTests(unittest.TestCase):
    def test_six_named_curves_preserve_endpoints_and_character(self):
        self.assertEqual(len(NAMED_CURVES),6)
        for name in NAMED_CURVES:
            self.assertEqual(ease(name,0),0);self.assertEqual(ease(name,1),1)
        self.assertGreater(ease("EXPO_OUT_SNAP",.2),.7)
        self.assertLess(ease("ANTICIPATE_EXIT_IN",.5),.2)
        self.assertAlmostEqual(ease("WHIP_BELL_INOUT",.5),.5,places=10)
        self.assertGreater(max(ease("BACK_OVERSHOOT_POP",i/100) for i in range(101)),1.)
        self.assertEqual(ease("NEVER_DEAD_DRIFT",.371),.371)

    def test_rise_reference_values_resolution_and_live_tail(self):
        layer=prepared(base_layer())
        a,b,c=(evaluate_motion(layer,t) for t in (0,9,89))
        self.assertEqual((a["y"],a["rotation"],a["scale"]),(720.,10.,1.12))
        self.assertEqual((b["y"],b["rotation"],b["scale"]),(0.,-2.,1.))
        self.assertAlmostEqual(c["scale"],1.06)
        tail=[evaluate_motion(layer,t)["scale"] for t in range(54,90)]
        self.assertTrue(all(b>a for a,b in zip(tail,tail[1:])))
        record=layer["_physical_motion"]
        self.assertIn("power4.out",record["curves"]["entry"])
        cue=events_for_layer(layer)[0]
        self.assertEqual(cue["sync_frame"],0);self.assertEqual(cue["arrival_frame"],9)
        self.assertEqual(cue["requested_sync_frame"],-2);self.assertTrue(cue["preroll_clamped"])
        self.assertGreaterEqual(cue["start_frame"],0)

    def test_heavy_drop_contact_is_single_exact_three_frame_camera_event(self):
        bound=prepare_scene(scene(base_layer("heavy_drop"),width=1920,height=1080))
        shot=bound["shots"][0];layer=shot["layers"][0];record=layer["_physical_motion"]
        self.assertEqual((record["contact_frame"],record["rebound_peak_frame"],record["settle_frame"]),(8,10,14))
        self.assertEqual(evaluate_motion(layer,8)["y"],0)
        self.assertAlmostEqual(evaluate_motion(layer,10)["y"],-33.)
        self.assertEqual(evaluate_motion(layer,14)["y"],0)
        active=[t for t in range(20) if shake_offset(shot["camera"],t)!=(0.,0.)]
        self.assertEqual(active,[8,9,10])
        np.testing.assert_allclose(shake_offset(shot["camera"],8),[-7.5,19.5])
        self.assertEqual(bound["_physical_events"][0]["sync_frame"],8)
        # More layers do not repeatedly apply the same global camera event.
        static={"x":960,"y":540}
        self.assertEqual(project(static,shot["camera"],8,1920,1080)["x"],952.5)
        for time in (7.8,8.,8.2):self.assertEqual(shake_offset(shot["camera"],time),(-7.5,19.5))

    def test_brand_zero_overshoot_removes_rebound_without_moving_cues(self):
        quiet=prepared(base_layer("heavy_drop"),motion_profile(0,.75,"Ruler"))
        lively=prepared(base_layer("heavy_drop"),motion_profile(.12,1.4,"Jester"))
        self.assertEqual(quiet["_physical_motion"]["contact_frame"],lively["_physical_motion"]["contact_frame"])
        self.assertNotEqual(evaluate_motion(quiet,4)["y"],evaluate_motion(lively,4)["y"])
        for frame in (8,9,10,11,12,13,14):self.assertEqual(evaluate_motion(quiet,frame)["y"],0)
        for profile in (motion_profile(0),motion_profile(.12)):
            stamp=prepared(base_layer("stamp_pop"),profile)
            values=[evaluate_motion(stamp,t/10)["scale"] for t in range(101)]
            self.assertEqual(values[0],1.7)
            if profile["motion"]["overshoot"]==0:self.assertGreaterEqual(min(values),1)
            else:self.assertLess(min(values),1)

    def test_stamp_visibility_is_instant_for_all_exposure_times(self):
        layer=prepared(base_layer("stamp_pop",start_frame=5,settle_frame=15))
        self.assertEqual(evaluate_motion(layer,4.2)["opacity"],0)
        self.assertEqual({evaluate_motion(layer,t)["opacity"] for t in (4.8,5,5.2)},{1})
        self.assertEqual(evaluate_motion(layer,15)["scale"],1)

    def test_residuals_and_deliberate_hold_are_explicit(self):
        for kind,field in (("push_in","scale"),("pull_out","scale"),("expand","scale"),("lateral","x"),("micro_rotation","rotation")):
            layer=prepared(base_layer(residual={"kind":kind,"end_frame":89}))
            self.assertNotEqual(evaluate_motion(layer,60)[field],evaluate_motion(layer,89)[field])
        layer=prepared(base_layer(residual={"kind":"dramatic_hold","reason":"Pause after the disclosed result","end_frame":89}))
        self.assertEqual(evaluate_motion(layer,60),evaluate_motion(layer,89))
        with self.assertRaisesRegex(ValueError,"reason"):
            prepared(base_layer(residual={"kind":"dramatic_hold"}))

    def test_archetype_weights_are_reproducible_and_profile_driven(self):
        for primary,preferred in (("Ruler","heavy_drop"),("Jester","stamp_pop"),("Sage","hand_follow_path")):
            profile=motion_profile(archetype=primary);weights=preset_weights(profile)
            self.assertEqual(max(weights,key=weights.get),preferred)
            selections=[select_preset(profile,seed=i,identity="hero") for i in range(500)]
            self.assertEqual(selections,[select_preset(profile,seed=i,identity="hero") for i in range(500)])
            self.assertGreater(selections.count(preferred),selections.count("stopmotion_bg_swap"))

    def test_idle_and_puppet_require_real_pivots_and_never_move_headlines(self):
        layer=prepared({"id":"arm","kind":"image","path":"arm.png","pivot":[.1,.8],
                        "idle_motion":{"kind":"y","period_frames":45},
                        "puppet":{"part":"arm","amplitude_degrees":6,"period_frames":48}})
        self.assertAlmostEqual(evaluate_motion(layer,12)["rotation"],6)
        self.assertGreater(evaluate_motion(layer,12)["y"],8)
        for mutation in ({"kind":"text","idle_motion":{"kind":"rotation"}},
                         {"kind":"component","component":"newspaper_headline","idle_motion":{"kind":"y"}},
                         {"kind":"image","puppet":{"part":"arm"}}):
            with self.assertRaises(ValueError):prepared(mutation)

    def test_diorama_camera_ratios_keep_fixed_craft_and_separate_lens_crossing(self):
        rows=diorama_depths()
        self.assertGreaterEqual(rows["background"]["camera_ratio"],.3)
        self.assertLessEqual(rows["background"]["camera_ratio"],.6)
        self.assertEqual(rows["midground"]["camera_ratio"],1)
        for key in ("hero","occluder"):
            self.assertTrue(1.6<=rows[key]["camera_ratio"]<=2.5)
        self.assertEqual(rows["occluder"]["source_action_weight"],3.5)
        self.assertAlmostEqual(rows["occluder"]["camera_ratio"]+rows["occluder"]["local_crossing_ratio"],3.5)

    def test_invalid_parameters_fail_before_rendering(self):
        invalid=[base_layer("fade"),base_layer("rise_snap",parameters={"random":2}),
                 base_layer("heavy_drop",contact_frame=0),base_layer("perspective_toss",parameters={"rotation_y":90}),
                 base_layer("mask_reveal",parameters={"direction":"diagonal"}),
                 base_layer("rise_snap",settle_frame=900)]
        for layer in invalid:
            with self.subTest(layer=layer),self.assertRaises(ValueError):prepared(layer)

    def test_fractional_fps_and_negative_preroll_are_explicit(self):
        layer=base_layer("rise_snap",settle_frame=1)
        out=prepare_layer(layer,fps="30000/1001",width=360,height=240,shot_start=0,shot_end=60)
        event=events_for_layer(out)[0]
        self.assertEqual(event["requested_sync_frame"],-2)
        self.assertEqual(event["start_frame"],0);self.assertTrue(event["preroll_clamped"])
        self.assertEqual(out["_physical_context"]["fps"],"30000/1001")


class ProjectivePixelTests(unittest.TestCase):
    @staticmethod
    def transform(**extra):
        return {"x":100.,"y":80.,"scale":1.,"scale_x":1.,"scale_y":1.,"opacity":1.,"rotation":0.,**extra}

    def test_y_rotation_has_actual_perspective_against_analytic_projection(self):
        t=self.transform(rotation_y=60.,perspective=200.)
        points=projected_points([[0,10],[100,10]],t,(100,20))
        expected=[]
        for x in (-50,50):expected.append([100+200*.5*x/(200+math.sin(math.pi/3)*x),80])
        np.testing.assert_allclose(points,expected,atol=1e-10)
        self.assertNotAlmostEqual(100-points[0,0],points[1,0]-100)

    def test_joint_pivot_stays_fixed_through_xyz_rotation(self):
        t=self.transform(pivot=[.12,.8],rotation=31,rotation_x=22,rotation_y=-43,scale=1.3)
        point=projected_points([[12,64]],t,(100,80))[0]
        np.testing.assert_allclose(point,[100,80],atol=1e-10)
        native=projected_points([[0,0],[100,80]],t,(100,80))
        half=projected_points([[0,0],[100,80]],t,(100,80),.5)
        np.testing.assert_allclose(half,native/2,atol=1e-10)

    def test_projective_alpha_never_leaks_hidden_rgb_and_clips_roi(self):
        pixels=np.zeros((40,70,4),np.uint8);pixels[...,:3]=[255,0,255];pixels[4:36,5:65]=[255,255,255,255]
        source=premultiply(Image.fromarray(pixels,"RGBA"))
        t=self.transform(x=8,y=18,rotation_y=55,rotation_x=18,rotation=13)
        plane,x,y=warp_plane(source,t,(80,60))
        self.assertGreaterEqual(x,0);self.assertGreaterEqual(y,0)
        self.assertLessEqual(x+plane.shape[1],80);self.assertLessEqual(y+plane.shape[0],60)
        edges=plane[(plane[...,3]>0)&(plane[...,3]<1)]
        self.assertGreater(len(edges),0)
        np.testing.assert_allclose(edges[:,:3],np.repeat(edges[:,3:4],3,axis=1),atol=1/255)

    def test_lens_crossing_is_refused(self):
        with self.assertRaisesRegex(ValueError,"lens|singular"):
            plane_matrix(self.transform(rotation_y=80,perspective=10),(100,50))

    def test_toss_pixels_and_exposure_are_deterministic_at_preview_and_native(self):
        spec=scene(base_layer("perspective_toss",parameters={"offset_x":0,"offset_y":0,"perspective":1050}))
        native=Renderer(spec,".");preview=Renderer(spec,".",scale=.5)
        hashes={frame:hashlib.sha256(native.render(frame,finishing=False).tobytes()).hexdigest() for frame in (0,3,7,11)}
        self.assertEqual(len(set(hashes.values())),4)
        for frame in (11,3,0,7,3):
            self.assertEqual(hashlib.sha256(native.render(frame,finishing=False).tobytes()).hexdigest(),hashes[frame])
            self.assertEqual(native.sample_times(frame),preview.sample_times(frame))
            self.assertLessEqual(native._exposure_guard["effective_motion_bound_px"],4)

    def test_unsettled_projective_transfer_preserves_tilt_and_settled_transfer_works(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);Image.new("RGBA",(90,60),"white").save(root/"hero.png")
            layer=base_layer("perspective_toss");layer.update(kind="image",path="hero.png")
            spec=scene(layer,end=60);first=spec["shots"][0];first["end_frame"]=30
            second=deepcopy(first);second.update(id="S2",start_frame=30,end_frame=60)
            second["layers"][0].pop("physical_motion");spec["shots"].append(second)
            boundary={"from":"S1","to":"S2","type":"dissolve","start_frame":5,"cut_frame":30,"end_frame":35,
                      "anchor_transfers":[{"outgoing_layer":"hero","incoming_layer":"hero","mode":"same_object",
                                           "outgoing_object":"object","incoming_object":"object","meaning":"The same supplied paper object persists"}]}
            spec["transitions"]=[boundary]
            renderer=Renderer(spec,root)
            actual_boundary=renderer.scene["transitions"][0]
            actual_first,actual_second=renderer.scene["shots"]
            source,transform,_=renderer.transfer(actual_boundary,actual_boundary["anchor_transfers"][0],
                                                 actual_first,actual_second,5)
            original=project(actual_first["layers"][0],actual_first.get("camera",{}),5,360,240)
            controls=[[0,0],[90,0],[90,60],[0,60]]
            self.assertGreater(abs(transform["rotation_x"])+abs(transform["rotation_y"]),0)
            np.testing.assert_allclose(projected_points(controls,transform,source.size),
                                       projected_points(controls,original,source.size),atol=1e-10)
            self.assertGreater(np.asarray(renderer.render(7,finishing=False)).sum(),0)
            boundary["start_frame"]=20
            actual=Renderer(spec,root).render(30,finishing=False)
            self.assertGreater(np.asarray(actual).sum(),0)


class RasterMotionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)

    def test_mask_reveal_changes_real_alpha_monotonically_and_holds_endpoint(self):
        for direction in ("left","right","up","down"):
            for brush in (False,True):
                layer=base_layer("mask_reveal",parameters={"direction":direction,"brush_edge":brush})
                renderer=Renderer(scene(layer),self.root);actual=renderer.scene["shots"][0]["layers"][0]
                masks=[np.asarray(renderer.source(actual,frame))[...,3] for frame in range(11)]
                self.assertEqual(masks[0].max(),0)
                self.assertTrue(all(np.all(b>=a) for a,b in zip(masks,masks[1:])))
                self.assertGreater(masks[-1].sum(),masks[1].sum())
                self.assertEqual(renderer.source(actual,10).tobytes(),renderer.source(actual,50).tobytes())

    def hand_layer(self):
        hand=Image.new("RGBA",(40,40));draw=ImageDraw.Draw(hand)
        draw.ellipse((7,11,9,13),fill="white")
        draw.rectangle((17,20,37,37),fill=(80,100,140,255));hand.save(self.root/"hand.png")
        return {"id":"hand","role":"midground","kind":"image","path":"hand.png","size":[320,180],
                "x":180,"y":120,"stroke":"red","fit":"stretch",
                "physical_motion":{"preset":"hand_follow_path","start_frame":2,"settle_frame":32,
                                   "parameters":{"points":[[30,40],[270,40],[270,140]],"nib":[.2,.3],"hand_size":[40,40]},
                                   "residual":{"kind":"dramatic_hold","reason":"Inspect the completed authored line","end_frame":89}}}

    def test_hand_nib_is_locked_to_actual_stroke_geometry_at_every_frame(self):
        renderer=Renderer(scene(self.hand_layer()),self.root);layer=renderer.scene["shots"][0]["layers"][0]
        for frame in range(2,33):
            state=hand_path_state(layer["_physical_motion"],frame);transform=hand_transform(layer["_physical_motion"],frame)
            actual_tip=projected_points([[8,12]],transform,(40,40))[0]
            np.testing.assert_allclose(actual_tip,state["nib_point"],atol=1e-10)
            image=unpremultiply(np.asarray(renderer.source(layer,frame),np.float32)/255)
            pixels=np.asarray(image);white=(pixels[...,0]>230)&(pixels[...,1]>230)&(pixels[...,2]>230)&(pixels[...,3]>100)
            y,x=np.nonzero(white);self.assertGreater(len(x),0)
            # The independently painted white nib travels with the evaluated
            # endpoint; it is not a metadata-only registration assertion.
            self.assertLess(math.dist((float(x.mean()),float(y.mean())),state["nib_point"]),1.7)
            if frame>2:self.assertEqual(list(state["paths"][-1][-1]),state["nib_point"])
        self.assertEqual(hand_path_state(layer["_physical_motion"],32)["nib_point"],[270.,140.])

    def test_hand_internal_geometry_enters_exposure_guard_without_probe_rasters(self):
        renderer=Renderer(scene(self.hand_layer()),self.root)
        renderer.render(17,finishing=False)
        report=renderer.frame_evidence["registered_exposure_guard"]
        self.assertGreater(report["requested_by_kind_px"]["physical_raster"],4)
        self.assertLessEqual(report["effective_motion_bound_px"],4)
        self.assertEqual(len(set(renderer.frame_evidence["sample_times"])),3)

    def test_curved_svg_nib_uses_the_same_sampled_continuous_stroke(self):
        layer=self.hand_layer();params=layer["physical_motion"]["parameters"]
        params.pop("points");params["path"]="M30 40 C90 150 200 5 270 140"
        renderer=Renderer(scene(layer),self.root);actual=renderer.scene["shots"][0]["layers"][0]
        for frame in (2,7,15,23,32):
            state=hand_path_state(actual["_physical_motion"],frame)
            picture=unpremultiply(np.asarray(renderer.source(actual,frame),np.float32)/255)
            pixels=np.asarray(picture);y,x=np.nonzero((pixels[...,0]>230)&(pixels[...,1]>230)&(pixels[...,2]>230)&(pixels[...,3]>100))
            self.assertGreater(len(x),0)
            self.assertLess(math.dist((float(x.mean()),float(y.mean())),state["nib_point"]),1.7)
        params["path"]="M30 40 L100 40 M200 100 L270 140"
        with self.assertRaisesRegex(ValueError,"separate timed strokes"):Renderer(scene(layer),self.root)

    def sheets(self):
        for index,color in enumerate(("red","green","blue","yellow")):
            Image.new("RGBA",(90,60),color).save(self.root/f"sheet-{index}.png")
        layer=base_layer("stopmotion_bg_swap",parameters={"sheets":[f"sheet-{i}.png" for i in range(4)]})
        layer.update(role="background",kind="image",path="sheet-0.png")
        return layer

    def test_four_sheet_pixels_switch_without_blends_and_foreground_clock_stays_smooth(self):
        spec=scene(self.sheets());renderer=Renderer(spec,self.root);layer=renderer.scene["shots"][0]["layers"][0]
        sources={frame:renderer.source(layer,frame).tobytes() for frame in (0,12,24,36)}
        self.assertEqual(len(set(sources.values())),4)
        for frame in (36,0,24,12,0):self.assertEqual(renderer.source(layer,frame).tobytes(),sources[frame])
        self.assertEqual(renderer.source(layer,11.7).tobytes(),renderer.source(layer,12.2).tobytes())
        self.assertEqual([row["sync_frame"] for row in renderer.motion_events],[12,24,36])
        plain={"x":0,"y":0,"keyframes":[{"frame":0,"x":0,"easing":"linear"},{"frame":89,"x":89,"easing":"linear"}]}
        self.assertNotEqual(project(plain,{},11.8,360,240)["x"],project(plain,{},12.2,360,240)["x"])

    def test_renamed_or_metadata_only_duplicate_sheet_pixels_are_refused(self):
        layer=self.sheets()
        extra=PngImagePlugin.PngInfo();extra.add_text("different-file","same visible sheet")
        with Image.open(self.root/"sheet-0.png") as image:image.save(self.root/"sheet-1.png",pnginfo=extra)
        self.assertNotEqual((self.root/"sheet-0.png").read_bytes(),(self.root/"sheet-1.png").read_bytes())
        with self.assertRaisesRegex(ValueError,"distinct decoded visible"):Renderer(scene(layer),self.root)

    def test_all_sheet_assets_are_hashed_and_mutations_change_fingerprint(self):
        spec=scene(self.sheets());paths=scene_assets(spec,self.root)
        self.assertEqual({p.name for p in paths},{f"sheet-{i}.png" for i in range(4)})
        before=fingerprint(spec,self.root,1,3)[0]
        Image.new("RGBA",(90,60),"purple").save(self.root/"sheet-3.png")
        self.assertNotEqual(before,fingerprint(spec,self.root,1,3)[0])


class ProfileAndPlateMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from build_look_profile import build_profile
        from look_profile import load_profile
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        cls.path=cls.root/"look_profile.json"
        build_profile(kit={"schema":"documentary-brand-kit/1","name":"Physical motion fixture","fictional":True,
                           "fonts":{"display":"lato-bold","text":"lato-regular","numerals":"lato-bold"},
                           "motion":{"easing":"EXPO_OUT_SNAP"}},output=cls.path)
        cls.profile=load_profile(cls.path)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_named_easing_builds_valid_profile_and_changes_actual_branded_pixels(self):
        from look_profile import validate_profile
        for name in NAMED_CURVES:
            profile=deepcopy(self.profile);profile.pop("_runtime");profile["motion"]["easing"]=name
            self.assertTrue(validate_profile(profile,root=self.root,check_files=True)["passed"])
        layer=base_layer();layer.pop("physical_motion")
        layer["keyframes"]=[{"frame":0,"x":40},{"frame":29,"x":300}]
        spec=scene(layer);spec["look_profile"]=str(self.path)
        bound=Renderer(spec,self.root)
        self.assertEqual(bound.scene["shots"][0]["layers"][0]["easing"],"EXPO_OUT_SNAP")
        alternate=deepcopy(self.profile);alternate["motion"]["easing"]="NEVER_DEAD_DRIFT"
        slow=deepcopy(spec);slow["look_profile"]=alternate
        self.assertNotEqual(bound.render(6,finishing=False).tobytes(),Renderer(slow,self.root).render(6,finishing=False).tobytes())

    def test_physical_rgba_plate_matches_native_exposure_with_perspective_and_pivot(self):
        value={"schema":PLATE_SCHEMA,"look_profile":"look_profile.json","kind":"shape","fps":30,
               "start_frame":0,"end_frame":30,"canvas_size":[360,240],"seed":17,
               "spec":{"size":[100,70],"shape":"rectangle","fill_role":"primary_accent","pivot":[.25,.6],
                       "physical_motion":{"preset":"perspective_toss","parameters":{"offset_x":0,"offset_y":0}}}}
        renderer=Renderer(native_motion_scene(value,self.profile),self.root)
        layer=renderer.scene["shots"][0]["layers"][0];shot=renderer.scene["shots"][0]
        for frame in (0,3,7,11,29,3):
            times=renderer.sample_times(frame)
            expected=unpremultiply(sum(renderer.shot(shot,t,only_layer=layer["id"],transparent=True) for t in times)/len(times))
            actual=render_plate_frame(value,self.profile,frame)
            self.assertEqual(actual.mode,"RGBA");self.assertEqual(actual.size,(360,240))
            self.assertEqual(actual.tobytes(),expected.tobytes())
            self.assertEqual(actual.info["native_motion"]["sample_times"],times)

    def test_motion_plate_export_repair_and_changed_image_resume_refusal(self):
        with tempfile.TemporaryDirectory(dir=self.root) as directory:
            folder=Path(directory);name=folder.name
            Image.new("RGBA",(40,30),"white").save(folder/"prop.png")
            value={"schema":PLATE_SCHEMA,"look_profile":"../look_profile.json","kind":"image","fps":30,
                   "start_frame":0,"end_frame":12,"canvas_size":[120,90],"seed":17,
                   "spec":{"path":f"{name}/prop.png","size":[40,30],"physical_motion":{"preset":"stamp_pop","settle_frame":8}}}
            specification=folder/"plate.json";specification.write_text(json.dumps(value));output=folder/"out"
            report=export_plate(specification,output);self.assertEqual(report["status"],"complete")
            self.assertIn(str(folder/"prop.png"),report["inputs"]["motion_assets"])
            target=output/report["frames"]["3"]["file"];original=target.read_bytes();target.write_bytes(b"broken")
            export_plate(specification,output,resume=True);self.assertEqual(target.read_bytes(),original)
            checkpoint=(output/"plate_checkpoint.json").read_bytes()
            Image.new("RGBA",(40,30),"blue").save(folder/"prop.png")
            with self.assertRaisesRegex(ValueError,"inputs changed"):export_plate(specification,output,resume=True)
            self.assertEqual((output/"plate_checkpoint.json").read_bytes(),checkpoint)


if __name__=="__main__":unittest.main()
