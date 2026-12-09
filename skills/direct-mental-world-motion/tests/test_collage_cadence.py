"""Exact clocks, decoded retained pixels and discrete-source integration.

These are local mechanical fixtures. They do not constitute film playback,
listening, an aesthetic score or an estimate from a single sampled frame.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np
from PIL import Image, ImageDraw

SCRIPTS = Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0, str(SCRIPTS))
from compositor.cadence import Cadence, floor_timestamp
from compositor.renderer import Renderer
from compositor.physical_motion import shake_offset
from compositor.components import render_component
from compositor.cli import render_project
from compositor.profile_skin import skin_component
from compositor.finishing import finish_frame
from compositor.collage_looks import profile_at_frame
from export_native_plate import render_scene_plate_frame, render_motion_plate_frame, _native_motion_renderer
from media_tools import resolve_tool, tool_command
from build_look_profile import build_profile
from look_profile import load_profile
from test_profile_render import resolved_fixture
import test_collage_transitions as _physical
import test_collage_secondary as _secondary
import test_physical_motion as _physical_motion
physical_scene = _physical.scene
torn_scene = _physical.torn_scene


def small_scene(*, cut=7, total=24, fps=30):
    value = physical_scene(width=160, height=90)
    value.update(total_frames=total, fps=fps)
    for index, shot in enumerate(value["shots"]):
        shot["start_frame"] = 0 if index == 0 else cut
        shot["end_frame"] = cut if index == 0 else total
        hero = shot["layers"][2]
        hero["x"] = 25 if index == 0 else 140
        hero["y"] = 35 if index == 0 else 65
        hero["keyframes"] = [{"frame": shot["start_frame"], "x": hero["x"]},
                             {"frame": shot["end_frame"]-1, "x": 120 if index == 0 else 30}]
        hero["fill_role"] = "primary_accent"
    value["transitions"] = [{"id": "B1", "from": "S1", "to": "S2", "type": "foreground_match_cut",
                             "start_frame": cut-1, "cut_frame": cut, "end_frame": cut+1}]
    return value


class CadenceClockTests(unittest.TestCase):
    def test_exact_30fps_10_and_12_clocks_and_user_phase(self):
        scene = small_scene(cut=19, total=60)
        for mode, phase, expected in (
            ("posterize_10", 0, [0,3,6,9,12]),
            ("posterize_10", 1, [0,2,5,8,11]),
            ("posterize_12", 0, [0,3,5,8,10]),
            ("posterize_12", 1, [0,2,4,7,9])):
            with self.subTest(mode=mode, phase=phase):
                clock = Cadence.from_scene(scene, {"cadence":mode, "cadence_phase":phase})
                self.assertEqual(clock.update_frames()[:5], expected)
                self.assertEqual(clock.source_frame(19), 19)
                self.assertEqual([frame-19 for frame in clock.update_frames(19,34)],
                                 Cadence(mode,phase,Fraction(30),15,(0,)).update_frames())
        self.assertEqual(Cadence.from_scene(scene).source_frame(11), 11)

    def test_fractional_clock_matches_independent_sequential_bucket_oracle(self):
        scene = small_scene(cut=37, total=9000, fps="30000/1001")
        for mode, target, phase in (("posterize_10",10,100003),("posterize_12",12,7)):
            clock = Cadence.from_scene(scene, {"cadence":mode,"cadence_phase":phase})
            anchor = 0; previous_bucket = None; retained = None
            for frame in range(scene["total_frames"]):
                if frame in (0,37):
                    anchor = frame; previous_bucket = None
                value = Fraction((frame-anchor+phase)*target,1)/Fraction(scene["fps"])
                bucket = value.numerator//value.denominator
                if bucket != previous_bucket:
                    retained = frame
                self.assertEqual(clock.source_frame(frame), retained)
                previous_bucket = bucket

    def test_cut_timestamp_is_floored_using_exact_fraction(self):
        self.assertEqual(floor_timestamp(20,30), "0.6666")
        self.assertEqual(floor_timestamp(536,30), "17.8666")
        for fps in (Fraction(30),Fraction(30000,1001)):
            for frame in (0,1,20,536,123456):
                self.assertLessEqual(Fraction(floor_timestamp(frame,fps)),Fraction(frame)/fps)
                self.assertLess(Fraction(frame)/fps-Fraction(floor_timestamp(frame,fps)),Fraction(1,10000))
        record = Cadence.from_scene(small_scene(cut=20,total=45)).describe()
        self.assertEqual(record["cut_times"][1], {"frame":20,"exact_seconds":"2/3","floor_seconds_4dp":"0.6666"})

    def test_invalid_modes_phases_rates_ranges_and_scene_overrides_fail(self):
        for profile in ({"cadence":"posterize_24"},{"cadence_phase":-1},{"cadence_phase":True},
                        {"cadence_phase":.5},{"cadence":None}):
            with self.subTest(profile=profile),self.assertRaises(ValueError):
                Cadence.from_scene(small_scene(),profile)
        with self.assertRaisesRegex(ValueError,"exceed"):
            Cadence.from_scene(small_scene(fps=8),{"cadence":"posterize_10"})
        with self.assertRaisesRegex(ValueError,"look_profile"):
            Cadence.from_scene({**small_scene(),"cadence":"posterize_10"})
        clock=Cadence.from_scene(small_scene())
        for frame in (-1,24,1.5,True):
            with self.assertRaises(ValueError):clock.source_frame(frame)


class CadencePixelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.profile=resolved_fixture(self.root)
        self.profile["brand"]={"name":"Fictional cadence fixture","archetypes":[]}

    def renderer(self,value=None,mode="posterize_12",phase=0):
        profile=deepcopy(self.profile)
        profile.update(cadence=mode,cadence_phase=phase)
        value=deepcopy(value or small_scene());value["look_profile"]=profile
        return Renderer(value,self.root)

    def test_holds_include_actual_grain_after_three_temporal_samples(self):
        renderer=self.renderer();smooth=self.renderer(mode="smooth")
        first=renderer.render(0);record=deepcopy(renderer.frame_evidence)
        self.assertEqual(len(record["sample_times"]),3)
        self.assertEqual(record["cadence"]["source_evaluation"],"evaluated_retained_source")
        with patch.object(renderer,"_render_smooth_frame",wraps=renderer._render_smooth_frame) as draw:
            one=renderer.render(1);two=renderer.render(2)
            self.assertEqual(draw.call_count,0)
        self.assertEqual(first.tobytes(),one.tobytes());self.assertEqual(first.tobytes(),two.tobytes())
        self.assertEqual(first.tobytes(),smooth.render(0).tobytes())
        self.assertNotEqual(first.tobytes(),smooth.render(1).tobytes())
        held=renderer.frame_evidence
        self.assertEqual(held["cadence"]["source_evaluation"],"reused_finished_raster")
        self.assertIsNone(held["cadence"]["evaluated_source_frame"])
        self.assertEqual(held["source_frame"],0);self.assertEqual(held["output_frame"],2)
        self.assertEqual(held["sample_times"],record["sample_times"])

    def test_random_access_uses_actual_tick_and_cut_is_immediate(self):
        renderer=self.renderer(phase=1);smooth=self.renderer(mode="smooth")
        for frame in (12,1,7,8,6,7,15,11):
            expected=renderer.cadence.source_frame(frame)
            self.assertEqual(renderer.render(frame).tobytes(),smooth.render(expected).tobytes())
        self.assertEqual(renderer.delivery_source_frame(7),7)
        self.assertNotEqual(renderer.render(6).tobytes(),renderer.render(7).tobytes())

    def test_absent_and_explicit_smooth_preserve_legacy_pixels_and_evidence(self):
        for value in (small_scene(fps=24),{**small_scene(),"look_profile":deepcopy(self.profile)}):
            before=Renderer(deepcopy(value),self.root)
            after=Renderer(deepcopy(value),self.root)
            if after.profile is not None:
                after=self.renderer(value,mode="smooth",phase=5)
            for frame in (0,1,6,7,8,20):
                self.assertEqual(before.render(frame).tobytes(),after.render(frame).tobytes())
                self.assertEqual(before.frame_evidence,after.frame_evidence)

    def test_counter_raster_uses_one_retained_tick_across_real_shutter_samples(self):
        value=small_scene(cut=19,total=60)
        for shot in value["shots"]:
            shot["layers"][1]={"id":"number","kind":"component","role":"midground","component":"counter",
                "size":[150,90],"font_size":26,"label_size":12,"from":0,"to":9999,
                "start_frame":0,"end_frame":60,"x":80,"y":45}
        renderer=self.renderer(value)
        frames=[];original=render_component
        def capture(spec,**kwargs):
            image=original(spec,**kwargs)
            if spec.get("component")=="counter":frames.append((kwargs["frame"],kwargs["data_frame"],image.info["display_text"]))
            return image
        with patch("compositor.renderer.render_component",side_effect=capture):
            renderer.render(4)
        self.assertGreaterEqual(len(frames),3)
        self.assertEqual({row[1] for row in frames},{3})
        self.assertEqual(len({row[2] for row in frames}),1)
        self.assertGreater(len({row[0] for row in frames}),1)
        data=[row["metadata"] for row in renderer.frame_evidence["source_metadata"].values() if row["layer_id"]=="number"]
        self.assertEqual(data[0]["discrete_data_frame"],3)

    def test_counter_data_clock_does_not_change_ordinary_component_api(self):
        spec=skin_component({"component":"counter","size":[240,140],"font_size":32,"from":0,"to":200,
                             "start_frame":0,"end_frame":20},self.profile)
        a=render_component(spec,frame=4.2,fps=30,seed=1,asset_root=self.root)
        b=render_component(spec,frame=4.2,fps=30,seed=1,asset_root=self.root,data_frame=4)
        self.assertEqual(a.tobytes(),b.tobytes())
        self.assertEqual(b.info["numeral_frame"],4)
        with self.assertRaises(ValueError):render_component(spec,frame=4,fps=30,seed=1,asset_root=self.root,data_frame=4.2)

    def test_final_snapshot_tear_reuses_actual_previous_posterized_finished_frame(self):
        renderer=self.renderer(torn_scene(),mode="posterize_12",phase=0)
        result=renderer.render(30)
        evidence=deepcopy(renderer.frame_evidence["collage_executions"]["B1"])
        previous=renderer.render(29)
        self.assertEqual(result.tobytes(),previous.tobytes())
        self.assertEqual(evidence["snapshot_output_frame"],29)
        self.assertEqual(evidence["snapshot_source_frame"],28)
        self.assertEqual(evidence["snapshot_rgb_sha256"],hashlib.sha256(previous.tobytes()).hexdigest())
        self.assertEqual(renderer.render(31).tobytes(),result.tobytes())
        self.assertNotEqual(renderer.render(33).tobytes(),result.tobytes())

    def test_opaque_scene_plate_uses_finished_cadence_but_isolated_plane_defers_it(self):
        renderer=self.renderer()
        a=render_scene_plate_frame(renderer,0);b=render_scene_plate_frame(renderer,2)
        self.assertEqual(a.tobytes(),b.tobytes());self.assertEqual(a.getextrema()[3],(255,255))
        value={"schema":"documentary-native-plate/1","look_profile":"pixel_fixture.json","kind":"shape",
            "spec":{"size":[30,20],"shape":"rectangle","fill_role":"primary_accent","x":40,"y":40,
                    "keyframes":[{"frame":0,"x":40},{"frame":10,"x":120}]},
            "canvas_size":[160,90],"fps":30,"start_frame":0,"end_frame":12}
        profile=deepcopy(self.profile);profile["cadence"]="posterize_12"
        native=_native_motion_renderer(value,profile)
        first=render_motion_plate_frame(native,0);next_frame=render_motion_plate_frame(native,1)
        self.assertNotEqual(first.tobytes(),next_frame.tobytes())
        self.assertIn("Deferred",next_frame.info["cadence"]["application"])

    def secondary_fixture(self):
        fixture=_secondary.CollageSecondaryTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        self.root=fixture.root
        self.profile=resolved_fixture(self.root)
        self.profile["brand"]={"name":"Fictional cadence fixture","archetypes":[]}
        return fixture

    def test_three_blank_delivered_frames_survive_misaligned_cut_and_user_phase(self):
        fixture=self.secondary_fixture();value=fixture.hard_beat_scene()
        item=value["transitions"][0];item.update(start_frame=20,cut_frame=32,end_frame=48)
        item["seam"]["syllable_frame"]=32
        value["shots"][0]["end_frame"]=32;value["shots"][1]["start_frame"]=32
        word=value["shots"][1]["layers"][0]
        for cue in word.get("words",[]):cue.update(start_frame=32,end_frame=48)
        for phase in (0,1,2):
            renderer=self.renderer(value,mode="posterize_10",phase=phase)
            images={frame:renderer.render(frame,finishing=False).tobytes() for frame in range(28,33)}
            self.assertEqual(images[29],images[30]);self.assertEqual(images[30],images[31])
            self.assertNotEqual(images[28],images[29]);self.assertNotEqual(images[31],images[32])
            self.assertEqual(renderer.cadence.source_frame(29),29)
            self.assertEqual(renderer.cadence.cuts,(0,32))
            self.assertEqual(renderer.cadence.frame_record(29)["forced_update_events"][0]["reason"],"hard_beat_three_frame_breath_start")

    def test_halftone_all_three_delivered_phases_and_clean_release_remain_present(self):
        fixture=self.secondary_fixture();value=fixture.scene("halftone_print_in",{"cell_px":8,"blur_px":0})
        renderer=self.renderer(value,mode="posterize_10",phase=1)
        images=[]
        for frame in range(90,94):
            images.append(renderer.render(frame,finishing=False).tobytes())
            self.assertEqual(renderer.frame_evidence["source_frame"],frame)
        self.assertEqual(len(set(images)),4)
        self.assertEqual(renderer.cadence.cuts,(0,90))

    def test_portal_last_retained_outgoing_tick_has_actual_full_aperture(self):
        fixture=_physical.PhysicalExecutionTests();fixture.root=self.root
        value=fixture.portal_scene()
        renderer=self.renderer(value,phase=0)
        before=renderer.render(29,finishing=False)
        record=renderer.frame_evidence["collage_executions"]["B1"]
        self.assertEqual(renderer.frame_evidence["source_frame"],29)
        self.assertEqual(record["takeover_frame"],29)
        self.assertEqual(record["aperture_min_alpha"],1)
        self.assertAlmostEqual(record["outer_scale"]*record["inner_scale"],1)
        self.assertEqual(before.tobytes(),renderer.render(30,finishing=False).tobytes())

    def test_silhouette_delivered_cut_is_fully_opaque_under_cadence(self):
        fixture=_physical.PhysicalExecutionTests();fixture.root=self.root
        renderer=self.renderer(fixture.silhouette_scene(),phase=2)
        renderer.render(30,finishing=False)
        record=renderer.frame_evidence["collage_executions"]["B1"]
        self.assertEqual(renderer.frame_evidence["source_frame"],30)
        self.assertGreaterEqual(record["cut_delivery_exposure_min_alpha"],1-1e-7)

    def test_heavy_contact_preserves_three_distinct_delivered_shakes_and_release(self):
        value=_physical_motion.scene(_physical_motion.base_layer("heavy_drop",contact_frame=7),end=30)
        renderer=self.renderer(value,mode="posterize_10",phase=1)
        smooth=self.renderer(value,mode="smooth")
        camera=renderer.scene["shots"][0]["camera"]
        active=[frame for frame in range(5,14) if shake_offset(camera,renderer.delivery_source_frame(frame))!=(0.,0.)]
        self.assertEqual(active,[7,8,9])
        images=[]
        for frame in (7,8,9,10):
            result=renderer.render(frame,finishing=False)
            self.assertEqual(renderer.frame_evidence["source_frame"],frame)
            self.assertEqual(result.tobytes(),smooth.render(frame,finishing=False).tobytes())
            images.append(result.tobytes())
        self.assertEqual(len(set(images)),4)
        events=renderer.cadence.describe()["additional_update_events"]
        self.assertEqual([row["frame"] for row in events],[7,8,9,10])
        self.assertEqual(events[0]["reason"],"heavy_drop_contact")
        self.assertEqual(events[-1]["reason"],"heavy_drop_shake_release")
        self.assertEqual(events[0]["source"],{"kind":"physical_layer","id":"S1:hero"})
        self.assertEqual(renderer.motion_events[0]["sync_frame"],7)

    def test_built_era_profile_changes_finish_at_cut_and_preserves_old_finished_tear(self):
        path=self.root/"era_profile.json"
        kit={"name":"Fictional cadence and era test","look_preset":"era_split",
             "cadence":"posterize_12","cadence_phase":0,
             "era_split":{"chapters":[
                 {"id":"archive","start_frame":0,"preset":"archival_crt","boundary":None},
                 {"id":"present","start_frame":30,"preset":"parchment_scrapbook",
                  "boundary":{"from":"S1","to":"S2","motivation":"The archive gives way to present physical evidence"}}]}}
        build_profile(kit,output=path)
        profile=load_profile(path)
        value=torn_scene();value["look_profile"]="era_profile.json"
        source=self.root/"era-scene.json";source.write_text(json.dumps(value))
        renderer=Renderer(value,self.root)
        previous=renderer.render(29)
        self.assertEqual(renderer.frame_evidence["active_look"]["chapter"],"archive")
        first=renderer.render(30)
        self.assertEqual(previous.tobytes(),first.tobytes())
        record=renderer.frame_evidence["collage_executions"]["B1"]
        self.assertEqual(record["snapshot_source_frame"],28)
        self.assertEqual(record["snapshot_evidence"]["active_look"]["chapter"],"archive")
        self.assertEqual(renderer.frame_evidence["active_look"]["chapter"],"present")
        renderer.render(33)
        fibre=renderer.frame_evidence["collage_executions"]["B1"]["fibre_material_profile"]
        self.assertEqual(fibre["source_frame"],28)
        self.assertEqual(fibre["chapter"],"archive")
        self.assertEqual(fibre["look_preset"],"archival_crt")
        self.assertEqual(fibre["numeric_grade_parameters"],profile["era_split"]["chapters"][0]["finishing"]["grade"])
        self.assertTrue(fibre["numeric_grade_applied"])
        self.assertEqual(renderer.scene["shots"][0]["layers"][0]["_profile_look"]["_active_chapter"],"archive")
        self.assertEqual(renderer.scene["shots"][1]["layers"][0]["_profile_look"]["_active_chapter"],"present")
        final=renderer.render(48)
        raw=renderer.render(48,finishing=False)
        active=profile_at_frame(profile,48,scene=renderer.scene)
        expected=finish_frame(raw,active["finishing"],frame=48,seed=value["seed"],profile=active)
        self.assertEqual(final.tobytes(),expected.tobytes())
        old=profile_at_frame(profile,0,scene=renderer.scene)
        self.assertNotEqual(final.tobytes(),finish_frame(raw,old["finishing"],frame=48,seed=value["seed"],profile=old).tobytes())
        report=render_project(source,self.root/"era-delivery",start=28,end=34)
        self.assertEqual(report["completed_frame_count"],6)
        self.assertEqual(report["cadence"]["used_source_frames"],[28,30,33])
        manifest=json.loads((self.root/"era-delivery"/"finishing.json").read_text())
        self.assertEqual(len(manifest["era_split"]["chapters"]),2)
        self.assertIn("Initial chapter",manifest["settings_scope"])

    def test_real_decoded_video_retains_cadence_cuts_exact_pts_and_audio_duration(self):
        # Production H.264 carries codec error, so compare all adjacent decoded
        # pixels and separate held-frame error from actual moving update deltas.
        # Full frame/PTS/audio decode is also performed by the normal encoder.
        ffmpeg=resolve_tool("ffmpeg",required=True)
        value=small_scene(cut=7,total=24);value["look_profile"]=deepcopy(self.profile)
        value["look_profile"].update(cadence="posterize_12",cadence_phase=1)
        path=self.root/"scene.json";path.write_text(json.dumps(value))
        audio=self.root/"sound.wav";sample_count=38400
        samples=np.int16(np.sin(2*np.pi*220*np.arange(sample_count)/48000)*2000)
        with wave.open(str(audio),"wb") as stream:
            stream.setnchannels(2);stream.setsampwidth(2);stream.setframerate(48000)
            stream.writeframes(np.column_stack((samples,samples)).tobytes())
        report=render_project(path,self.root/"delivery",encode_video=True,audio=audio)
        self.assertEqual(report["status"],"complete")
        self.assertEqual(report["encode"]["decode"]["decoded_frames"],24)
        self.assertEqual(report["encode"]["decode"]["fps"],"30")
        self.assertTrue(report["encode"]["decode"]["pts_verified"])
        self.assertGreaterEqual(report["encode"]["audio_decode"]["decoded_sample_frames"],sample_count)
        self.assertLess(report["encode"]["audio_decode"]["decoded_sample_frames"]-sample_count,2048)
        command=tool_command(ffmpeg,["-v","error","-nostdin","-i",report["encode"]["path"],"-map","0:v:0","-an","-f","rawvideo","-pix_fmt","rgb24","-"])
        decoded=subprocess.run(command,stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=30).stdout
        pictures=np.frombuffer(decoded,np.uint8).reshape((24,90,160,3)).astype(np.float32)
        differences=np.abs(pictures[1:]-pictures[:-1]).mean(axis=(1,2,3))
        clock=Cadence.from_scene(value,value["look_profile"])
        update=np.array([clock.source_frame(frame)==frame for frame in range(1,24)])
        self.assertGreater(float(differences[update].min()),float(differences[~update].max())*3+.05)
        self.assertEqual(report["cadence"]["used_source_frames"],clock.update_frames())
        self.assertEqual(report["cadence"]["evaluated_source_frames"],clock.update_frames())
        self.assertEqual(report["cadence"]["top_level_source_evaluations"],len(clock.update_frames()))
        self.assertEqual(report["cadence"]["finished_raster_cache_reuses"],24-len(clock.update_frames()))

    def test_two_real_workers_match_serial_retained_pngs_and_semantic_evidence(self):
        value=small_scene(cut=7,total=24);value["look_profile"]=deepcopy(self.profile)
        value["look_profile"].update(cadence="posterize_12",cadence_phase=1)
        path=self.root/"parallel-scene.json";path.write_text(json.dumps(value))
        serial=render_project(path,self.root/"serial",workers=1)
        parallel=render_project(path,self.root/"parallel",workers=2)
        self.assertEqual(serial["fingerprint"],parallel["fingerprint"])
        for frame in range(24):
            a,b=(report["frames"][str(frame)] for report in (serial,parallel))
            self.assertEqual(a["sha256"],b["sha256"])
            self.assertEqual((self.root/"serial"/a["file"]).read_bytes(),
                             (self.root/"parallel"/b["file"]).read_bytes())
            for key in ("source_frame","sample_times","source_metadata"):
                self.assertEqual(a["evidence"][key],b["evidence"][key])
            # A worker can evaluate a retained frame independently of another
            # worker's cache. The image clock and evidence of sampled sources
            # must agree; pretending cache histories agree would be false.
            execution={"source_evaluation","evaluated_source_frame"}
            self.assertEqual({k:v for k,v in a["evidence"]["cadence"].items() if k not in execution},
                             {k:v for k,v in b["evidence"]["cadence"].items() if k not in execution})
        for report in (serial,parallel):
            cadence=report["cadence"]
            self.assertEqual(cadence["top_level_source_evaluations"]+cadence["finished_raster_cache_reuses"],24)
            self.assertEqual(cadence["used_source_frames"],cadence["planned_update_frames"])
            self.assertEqual(cadence["evaluated_source_frames"],cadence["planned_update_frames"])


if __name__=="__main__":unittest.main()
