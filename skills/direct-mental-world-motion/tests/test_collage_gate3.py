"""Actual encoded-frame selection and additive, fail-closed collage evidence."""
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
import collage_gate3 as gate
from media_tools import resolve_tool, tool_command


def encoded_fixture(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    frames=root/"inputs";frames.mkdir()
    for frame in range(150):
        image=Image.new("RGB",(160,90),(frame,36,71))
        ImageDraw.Draw(image).rectangle((5+(frame%45)*3,30,13+(frame%45)*3,69),fill=(235,210,71))
        image.save(frames/f"frame_{frame:04d}.png")
    movie=root/"actual-encoded.mkv"
    command=tool_command(resolve_tool("ffmpeg",required=True),["-v","error","-threads","1","-framerate","30",
            "-i",str(frames/"frame_%04d.png"),"-c:v","ffv1","-level","3","-pix_fmt","bgr0","-threads","1",str(movie)])
    subprocess.run(command,check=True,capture_output=True)
    names=["torn_paper_rip","portal_flythrough","silhouette_lens_wipe","z_rotation_sweep"]
    plan={"schema":"mental-world-shot-design/1","fps":"30","total_frames":150,"expected_shots":5,
          "shots":[{"id":f"S{i+1}","start_frame":i*30,"end_frame":(i+1)*30} for i in range(5)],
          "boundaries":[{"id":f"B{i+1}","from":f"S{i+1}","to":f"S{i+2}","start_frame":(i+1)*30-8,
                         "cut_frame":(i+1)*30,"end_frame":(i+1)*30+16,
                         "execution":{"name":name,"parameters":{}}} for i,name in enumerate(names)]}
    manifest=root/"plan.json";manifest.write_text(json.dumps(plan,indent=2)+"\n")
    return movie,manifest,plan


class Gate3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        cls.movie,cls.manifest,cls.plan=encoded_fixture(cls.root/"fixture")
        cls.out=cls.root/"gate3"
        cls.evidence=gate.build_gate3(cls.movie,cls.manifest,cls.out,full_shots=["S3"])

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_native_decode_preserves_every_boundary_and_required_collage_views(self):
        evidence=self.evidence;coverage=evidence["coverage"]
        self.assertEqual(evidence["status"],"generated_review_required")
        self.assertEqual(coverage["timestamp_frames"],[(149*i)//23 for i in range(24)])
        self.assertEqual(len(set(coverage["timestamp_frames"])),24)
        self.assertEqual([row["frames"] for row in coverage["shots"]],[[i*30,i*30+14,i*30+29] for i in range(5)])
        self.assertEqual([row["frames"] for row in coverage["showpieces"]],[[29,34,38,46],[51,56,59,76],[81,86,90,106],[111,116,128,136]])
        index=json.loads((self.out/"native/index.json").read_text())
        self.assertEqual(index["status"],"extracted_only")
        self.assertEqual(index["extraction"]["decoded_frames"],150)
        self.assertTrue(index["extraction"]["full_resolution"])
        self.assertEqual(gate.native.digest(self.out/"native/index.json"),coverage["native_index_sha256"])
        records={row["frame"]:row for row in index["frames"]}
        for boundary in self.plan["boundaries"]:
            self.assertTrue(set(range(boundary["start_frame"]-1,boundary["end_frame"]+1))<=set(records))
        self.assertTrue(set(range(60,90))<=set(records))
        for frame,row in records.items():
            with Image.open(self.out/"native"/row["file"]) as actual,Image.open(self.movie.parent/"inputs"/f"frame_{frame:04d}.png") as original:
                self.assertEqual(actual.convert("RGB").tobytes(),original.tobytes())
        self.assertEqual(len([row for row in evidence["images"] if row["role"]=="native_navigation"]),len(index["sheets"]))

    def test_every_sheet_cell_binds_a_separate_native_image_and_actual_bounds(self):
        rows={row["id"]:row for row in self.evidence["images"]}
        for row in rows.values():
            path=self.out/row["file"]
            self.assertEqual(gate.native.digest(path),row["sha256"])
            if row["scope"]=="native":
                self.assertEqual(len(row["frames"]),1);self.assertEqual(row["cells"],[])
            else:
                self.assertEqual(row["frames"],sorted({cell["frame"] for cell in row["cells"]}))
                for cell in row["cells"]:
                    original=rows[cell["image_id"]]
                    self.assertEqual(original["scope"],"native")
                    self.assertEqual(cell["sha256"],original["sha256"])
                    self.assertEqual([cell["frame"]],original["frames"])
                    x0,y0,x1,y1=cell["box"]
                    self.assertTrue(0<=x0<x1<=row["width"] and 0<=y0<y1<=row["height"])

    def test_exact_shared_reviewer_accepts_real_extraction_without_visual_pass(self):
        from collage_review import validate_evidence
        verified=validate_evidence(self.out/"evidence.json")
        self.assertIsInstance(verified,dict)
        self.assertNotIn("VERDICT: PASS",json.dumps(verified))

    def test_short_timeline_and_shots_use_all_distinct_available_frames(self):
        self.assertEqual(gate.overview_frames(1),[0])
        self.assertEqual(gate.overview_frames(7),list(range(7)))
        self.assertEqual(gate.progression_frames(8,9),[8])
        self.assertEqual(gate.progression_frames(8,10),[8,9])
        self.assertEqual(gate.progression_frames(8,11),[8,9,10])
        self.assertEqual(gate.progression_frames(8,18),[8,12,17])
        for bad in (0,-1,True,2.5):
            with self.subTest(bad=bad),self.assertRaises(ValueError):gate.overview_frames(bad)

    def test_bad_showpiece_window_and_unknown_full_shots_fail_before_output(self):
        bad=deepcopy(self.plan);bad["boundaries"][0]["start_frame"]=30
        path=self.root/"bad-showpiece.json";path.write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError,"lead-in"):
            gate.build_gate3(self.movie,path,self.root/"bad-showpiece")
        self.assertFalse((self.root/"bad-showpiece").exists())
        with self.assertRaisesRegex(ValueError,"unknown shot"):
            gate.build_gate3(self.movie,self.manifest,self.root/"bad-shot",full_shots=["missing"])
        self.assertFalse((self.root/"bad-shot").exists())

    def test_existing_evidence_is_not_overwritten(self):
        before=(self.out/"evidence.json").read_bytes()
        with self.assertRaisesRegex(ValueError,"earlier evidence"):
            gate.build_gate3(self.movie,self.manifest,self.out)
        self.assertEqual((self.out/"evidence.json").read_bytes(),before)

    def test_mutated_native_picture_fails_closed_before_manifest_publication(self):
        original=gate.make_sheet
        changed=False
        def mutate(root,*args,**kwargs):
            nonlocal changed
            result=original(root,*args,**kwargs)
            if not changed:
                path=next((root/"native/frames").glob("*.png"))
                path.write_bytes(path.read_bytes()+b"changed after extraction")
                changed=True
            return result
        out=self.root/"mutated"
        with mock.patch.object(gate,"make_sheet",side_effect=mutate),self.assertRaisesRegex(ValueError,"changed"):
            gate.build_gate3(self.movie,self.manifest,out)
        self.assertTrue((out/"FAILED.json").is_file())
        self.assertTrue((out/"_INCOMPLETE.json").is_file())
        self.assertFalse((out/"evidence.json").exists())

    def test_wrong_movie_clock_never_creates_completed_evidence(self):
        bad=deepcopy(self.plan);bad["fps"]="24"
        path=self.root/"wrong-fps.json";path.write_text(json.dumps(bad))
        out=self.root/"wrong-clock"
        with self.assertRaisesRegex(ValueError,"differs"):
            gate.build_gate3(self.movie,path,out)
        self.assertFalse((out/"evidence.json").exists())

    def test_real_posterized_tear_strip_contains_decoded_in_progress_halves(self):
        from build_look_profile import build_profile
        from look_profile import load_profile
        from compositor.renderer import Renderer
        from compositor.cli import render_project
        from test_collage_transitions import torn_scene
        root=self.root/"real-tear";root.mkdir()
        repo=SCRIPTS.parents[2]
        kit=repo/"examples/documentary-demo/brands/northvale/brand_kit.json"
        kit_data=json.loads(kit.read_text())
        profile_path=root/"look_profile.json"
        build_profile(kit=kit,output=profile_path,project_bpm=kit_data["sound"]["bpm"],cadence="posterize_10")
        profile=load_profile(profile_path)
        for name,colour,mark in (("old",profile["palette"]["paper"],profile["palette"]["paper_ink"]),
                                 ("new",profile["palette"]["base"],profile["palette"]["primary_accent"])):
            image=Image.new("RGB",(160,90),colour)
            draw=ImageDraw.Draw(image)
            if name=="old":
                for x in range(0,160,20):draw.rectangle((x,8,x+7,82),fill=mark)
            else:draw.rectangle((0,45,159,57),fill=mark)
            image.save(root/(name+".png"))
        scene=torn_scene();scene["look_profile"]=str(profile_path)
        for shot,name in zip(scene["shots"],("old","new")):
            shot["layers"][0]={"id":"ground","kind":"image","role":"background","size":[160,90],
                               "x":80,"y":45,"z":0,"path":name+".png"}
        scene_path=root/"scene.json";scene_path.write_text(json.dumps(scene))
        rendered=render_project(scene_path,root/"render",encode_video=True)
        transition=scene["transitions"][0]
        plan={"schema":"mental-world-shot-design/1","fps":30,"total_frames":90,"expected_shots":2,
              "shots":[{key:shot[key] for key in ("id","start_frame","end_frame")} for shot in scene["shots"]],
              "boundaries":[{key:transition[key] for key in ("id","from","to","start_frame","cut_frame","end_frame","execution")} ]}
        manifest=root/"plan.json";manifest.write_text(json.dumps(plan))
        evidence=gate.build_gate3(Path(rendered["encode"]["path"]),manifest,root/"evidence")
        chosen=evidence["coverage"]["showpieces"][0]["frames"]
        self.assertEqual(chosen,[29,34,38,46])
        rows={row["frames"][0]:row for row in evidence["images"] if row["scope"]=="native"}
        plain=deepcopy(scene)
        plain["transitions"]=[{"id":"B1","from":"S1","to":"S2","type":"fade",
                               "start_frame":29,"cut_frame":30,"end_frame":31}]
        incoming=Renderer(plain,root)
        renderer=Renderer(scene,root)
        with Image.open(root/"evidence"/rows[29]["file"]) as image:before=np.asarray(image.convert("RGB"),dtype=np.int16)
        for frame in chosen[1:3]:
            expected=np.asarray(renderer.render(frame),dtype=np.int16)
            execution=renderer.frame_evidence["collage_executions"]["B1"]
            self.assertTrue(execution["fibre_edges_visible"])
            self.assertGreater(renderer.frame_evidence["cadence"]["source_frame"],30)
            clean=np.asarray(incoming.render(frame),dtype=np.int16)
            with Image.open(root/"evidence"/rows[frame]["file"]) as image:actual=np.asarray(image.convert("RGB"),dtype=np.int16)
            self.assertLess(float(np.abs(actual-expected).mean()),4.)
            # Actual decoded pixels contain advancing old-sheet material:
            # neither an unchanged previous image nor the clean incoming world.
            self.assertGreater(np.count_nonzero(np.max(np.abs(actual-before),axis=2)>12),100)
            self.assertGreater(np.count_nonzero(np.max(np.abs(actual-clean),axis=2)>12),100)


if __name__=="__main__":unittest.main()
