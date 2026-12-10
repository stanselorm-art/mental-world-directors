"""Independent encoded-pixel clocks, grain/static warnings and local scopes."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image, ImageDraw

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
import audit_motion as audit
from build_look_profile import build_profile
from media_tools import resolve_tool,tool_command


def save(path,value):Path(path).write_text(json.dumps(value,indent=2)+"\n")


def encode_fixture(root,name,indices,*,fps=30,static=False,noise=False,cut=17,mp4=False,size=(128,96)):
    directory=Path(root)/name;directory.mkdir()
    inputs=directory/"inputs";inputs.mkdir()
    for frame,index in enumerate(indices):
        if static:image=Image.new("RGB",size,(81,113,132))
        elif noise:
            rng=np.random.default_rng(1000+index)
            image=Image.fromarray(np.uint8(np.clip(128+rng.normal(0,12,(*size[::-1],3)),0,255)))
        else:
            image=Image.new("RGB",size,(25+index,40 if index<cut else 135,73))
            draw=ImageDraw.Draw(image)
            x=8+index*2
            draw.rectangle((x,25,min(size[0]-1,x+20),size[1]-13),fill=(232,190,51))
            draw.rectangle((3,4,30,12),fill=(185,42+index,95))
        image.save(inputs/f"frame_{frame:04d}.png")
    movie=directory/("film.mp4" if mp4 else "film.mkv")
    codec=["-c:v","libx264rgb","-crf","0","-pix_fmt","rgb24"] if mp4 else ["-c:v","ffv1","-level","3","-pix_fmt","bgr0"]
    command=tool_command(resolve_tool("ffmpeg",required=True),["-v","error","-threads","1","-framerate",str(fps),"-i",str(inputs/"frame_%04d.png"),*codec,"-threads","1",str(movie)])
    subprocess.run(command,check=True,capture_output=True)
    return movie


def fixture_scene(profile,*,total=36,cut=17,fps=30):
    def layers():
        return [{"id":role,"kind":"shape","role":role,"size":[128,96] if role=="background" else [20,30],
                 "x":64,"y":48,"fill":"#445566","opacity":0 if role in {"midground","atmosphere"} else 1}
                for role in ("background","midground","foreground","atmosphere")]
    return {"schema":"mental-world-compositor/1","width":128,"height":96,"fps":str(fps),"total_frames":total,
            "look_profile":str(profile),"shots":[{"id":"S1","start_frame":0,"end_frame":cut,"layers":layers()},
            {"id":"S2","start_frame":cut,"end_frame":total,"layers":layers()}],
            "transitions":[{"id":"B1","from":"S1","to":"S2","type":"fade","start_frame":cut-2,"cut_frame":cut,"end_frame":cut+2}]}


class AuditMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        kit=SCRIPTS.parents[2]/"examples/documentary-demo/brands/northvale/brand_kit.json"
        kit_data=json.loads(kit.read_text())
        cls.profile=cls.root/"look_profile.json"
        build_profile(kit=kit,output=cls.profile,project_bpm=kit_data["sound"]["bpm"],cadence="posterize_12")
        cls.scene=fixture_scene(cls.profile);cls.scene_path=cls.root/"scene.json";save(cls.scene_path,cls.scene)
        # Independently authored30:12 holds, with a non-grid cut at17.
        cls.ticks=[0,3,5,8,10,13,15,17,20,22,25,27,30,32,35]
        cls.indices=[max(tick for tick in cls.ticks if tick<=frame) for frame in range(36)]
        cls.movie=encode_fixture(cls.root,"held",cls.indices,mp4=True)
        cls.good=audit.audit_motion(cls.movie,cls.root/"good",scene=cls.scene_path)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_actual_decoded_fraction_holds_and_forced_cut_match_independent_ticks(self):
        report=self.good;timing=report["cadence"]
        self.assertEqual(report["video"]["fps"],"30")
        self.assertEqual(report["video"]["total_frames"],36)
        self.assertEqual(timing["expected_update_frames"],self.ticks)
        self.assertEqual([row["source_frame"] for row in timing["frames"]],self.indices)
        self.assertEqual(timing["actual_changed_frames"],self.ticks[1:])
        self.assertEqual(timing["phase_violations"],[])
        self.assertEqual(timing["status"],"consistent_observed_holds")
        self.assertAlmostEqual(timing["observed_changed_image_fps"],14/(35/30))
        self.assertEqual(report["status"],"measured_review_required")
        self.assertEqual(report["audio_review"],"not_performed")
        for frame,row in enumerate(report["frame_metrics"]):
            with Image.open(self.movie.parent/"inputs"/f"frame_{frame:04d}.png") as source:
                self.assertEqual(row["decoded_rgb_sha256"],hashlib.sha256(source.convert("RGB").tobytes()).hexdigest())

    def test_non_hold_pixel_updates_are_real_phase_violations(self):
        movie=encode_fixture(self.root,"wrong-phase",range(36),mp4=True)
        report=audit.audit_motion(movie,self.root/"wrong-phase-audit",scene=self.scene_path)
        self.assertEqual(report["cadence"]["status"],"inconsistent")
        self.assertIn(1,report["cadence"]["phase_violations"])
        self.assertIn(18,report["cadence"]["phase_violations"])
        self.assertEqual(report["technical_status"],"attention_required")

    def test_static_film_cannot_pass_from_expected_tick_metadata(self):
        movie=encode_fixture(self.root,"static",self.indices,static=True)
        report=audit.audit_motion(movie,self.root/"static-audit",scene=self.scene_path)
        self.assertEqual(report["cadence"]["status"],"inconclusive_no_visible_change")
        self.assertEqual(report["cadence"]["observed_changed_image_fps"],0)
        self.assertTrue(all(row["dead_shot_candidate"] for row in report["shots"]))
        self.assertEqual(report["technical_status"],"attention_required")
        self.assertTrue(report["warnings"])

    def test_grain_does_not_satisfy_coherent_motion(self):
        movie=encode_fixture(self.root,"grain-only",self.indices,noise=True)
        report=audit.audit_motion(movie,self.root/"grain-audit",scene=self.scene_path)
        self.assertGreater(report["cadence"]["observed_changed_image_fps"],0)
        self.assertEqual(report["cadence"]["observed_coherent_change_fps"],0)
        self.assertTrue(all(row["dead_shot_candidate"] for row in report["shots"]))
        self.assertTrue(all("only_unstructured_or_small_pixel_changes" in row["warnings"] for row in report["shots"]))

    def test_automatic_cuts_and_complete_progression_keep_landscape_aspect(self):
        report=audit.audit_motion(self.movie,self.root/"automatic")
        self.assertIn(17,[row["frame"] for row in report["automatic_cut_candidates"]])
        self.assertEqual(report["cadence"]["status"],"unverified_no_scene")
        self.assertEqual(len(report["progression_sheets"]),len(report["shots"]))
        for row in report["samples"]:
            with Image.open(self.root/"automatic"/row["file"]) as image:self.assertEqual(image.size,(128,96))
        for shot in report["shots"]:
            self.assertEqual(shot["frames"],audit.progression_frames(shot["start_frame"],shot["end_frame"]))

    def test_source_runtime_profile_is_not_accepted_as_a_verified_file(self):
        bad=deepcopy(self.scene);bad["look_profile"]={"_runtime":{"sha256":"a"*64},"cadence":"posterize_12"}
        path=self.root/"injected.json";save(path,bad)
        with self.assertRaisesRegex(ValueError,"actual local profile"):
            audit.audit_motion(self.movie,self.root/"injected",scene=path)
        self.assertFalse((self.root/"injected").exists())

    def test_count_and_clock_mismatch_fail_closed(self):
        wrong=encode_fixture(self.root,"wrong-count",self.indices[:-1])
        out=self.root/"wrong-count-audit"
        with self.assertRaisesRegex(ValueError,"decoded 35"):
            audit.audit_motion(wrong,out,scene=self.scene_path)
        self.assertTrue((out/"FAILED.json").exists());self.assertFalse((out/"audit.json").exists())
        wrong=encode_fixture(self.root,"wrong-rate",self.indices,fps=24)
        with self.assertRaisesRegex(ValueError,"frame rate"):
            audit.audit_motion(wrong,self.root/"wrong-rate-audit",scene=self.scene_path)

    def test_old_output_and_changed_input_are_not_certified(self):
        before=(self.root/"good/audit.json").read_bytes()
        with self.assertRaisesRegex(ValueError,"earlier evidence"):
            audit.audit_motion(self.movie,self.root/"good",scene=self.scene_path)
        self.assertEqual((self.root/"good/audit.json").read_bytes(),before)
        path=self.root/"changing-scene.json";save(path,self.scene)
        original=audit._samples
        def change(*args,**kwargs):
            rows=original(*args,**kwargs);path.write_text(path.read_text()+" ");return rows
        out=self.root/"changed"
        with mock.patch.object(audit,"_samples",side_effect=change),self.assertRaisesRegex(ValueError,"changed during audit"):
            audit.audit_motion(self.movie,out,scene=path)
        self.assertFalse((out/"audit.json").exists())

    def test_optional_scanline_metric_has_native_region_and_explicit_limits(self):
        height,width=144,192;y=np.arange(height)
        values=np.uint8(np.clip(140+12*np.sin(2*np.pi*y/6),0,255))
        rgb=np.repeat(np.repeat(values[:,None,None],width,axis=1),3,axis=2)
        measured=audit.scanline_measure(rgb,(.2,.1,.8,.9))
        self.assertEqual(measured["status"],"measured")
        self.assertAlmostEqual(measured["period_px"],6,delta=.35)
        self.assertGreater(measured["peak_to_peak_percent"],10)
        self.assertEqual(measured["region_pixels"],[38,14,154,130])
        self.assertIn("mimic",measured["scope"])
        self.assertEqual(audit.scanline_measure(np.zeros((96,128,3),np.uint8))["status"],"insufficient_region_or_exposure")
        for bad in ((0,0,0,1),(-1,0,1,1),(0,0,1,True),(0,0,float("nan"),1)):
            with self.subTest(bad=bad),self.assertRaises(ValueError):audit.scanline_region(bad)

    def test_authorized_comparison_maps_exact_elapsed_time_and_binds_permission(self):
        permission=self.root/"permission.json"
        record={"schema":audit.PERMISSION_SCHEMA,"kind":"user_own_earlier_film","video_sha256":audit.digest(self.movie),
                "authorized_by":"Local fixture author","statement":"Compare my exact earlier synthetic fixture for this test."}
        save(permission,record)
        report=audit.audit_motion(self.movie,self.root/"comparison",against=self.movie,permission=permission)
        comparison=report["comparison"]
        self.assertTrue(comparison["sheets"])
        self.assertTrue(all(row["current_frame"]==row["comparison_frame"] for row in comparison["mapping"]))
        self.assertEqual(comparison["permission"]["video_sha256"],audit.digest(self.movie))
        self.assertIn("no downloaded",comparison["scope"])

    def test_missing_unbound_or_unapproved_comparisons_are_rejected(self):
        with self.assertRaisesRegex(ValueError,"together"):
            audit.audit_motion(self.movie,self.root/"no-permission",against=self.movie)
        path=self.root/"bad-permission.json"
        good={"schema":audit.PERMISSION_SCHEMA,"kind":"approved_benchmark","video_sha256":audit.digest(self.movie),
              "authorized_by":"Test author","statement":"Approved exact local benchmark."}
        for change in ({"kind":"another_creators_replica"},{"video_sha256":"0"*64},{"statement":""}):
            save(path,{**good,**change})
            with self.subTest(change=change),self.assertRaises(ValueError):audit.comparison_permission(path,self.movie)

    def test_pipeline_does_not_import_opencv(self):
        import builtins
        real=builtins.__import__
        def reject(name,*args,**kwargs):
            if name=="cv2" or name.startswith("cv2."):raise AssertionError("OpenCV must be optional and is not needed by this audit")
            return real(name,*args,**kwargs)
        with mock.patch("builtins.__import__",side_effect=reject):
            report=audit.audit_motion(self.movie,self.root/"no-opencv")
        self.assertEqual(report["video"]["total_frames"],36)

    def test_fractional_master_phase_and_finite_events_are_read_from_shared_schedule(self):
        from compositor.cadence import Cadence
        cadence=Cadence("posterize_12",2,Fraction(30000,1001),30,(0,11),
                         ((15,"heavy_drop_contact","physical_layer","S2:weight"),
                          (16,"heavy_drop_shake_step","physical_layer","S2:weight"),
                          (17,"heavy_drop_shake_step","physical_layer","S2:weight"),
                          (18,"heavy_drop_shake_release","physical_layer","S2:weight")))
        # Literal independently checked local ticks under this exact clock.
        expected=[0,1,3,6,8,11,12,14,15,16,17,18,19,22,24,27,29]
        self.assertEqual(cadence.update_frames(),expected)
        rows=[{"frame":frame,"visible_pixel_change":frame in expected and frame>0,
               "strict_pixel_change":frame in expected and frame>0,"material_image_change":frame in expected and frame>0,
               "ambiguous_small_pixel_change":False,"coherent_image_change":frame in expected and frame>0} for frame in range(30)]
        measured=audit.cadence_measurements(cadence,rows,cadence.fps)
        self.assertEqual(measured["phase_violations"],[])
        self.assertEqual(measured["expected_update_frames"],expected)
        self.assertEqual(measured["frames"][11]["cut_anchor_frame"],11)
        self.assertEqual(measured["frames"][15]["forced_update_events"][0]["reason"],"heavy_drop_contact")


if __name__=="__main__":unittest.main()
