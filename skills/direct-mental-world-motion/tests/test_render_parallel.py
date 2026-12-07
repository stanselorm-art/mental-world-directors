"""Actual multi-process pixels, frame evidence, checkpoints and resume."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
from build_look_profile import build_profile
from compositor.cli import render_project,atomic_json,frame_name
from compositor.render_parallel import render_frames


class ParallelRenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        build_profile(kit={"name":"Parallel fixture","fictional":True},output=self.root/"look_profile.json")
        layers=[{"id":role,"role":role,"kind":"shape","size":[60,50],"shape":"ellipse","x":x,"y":y,"z":z,"opacity":alpha}
                for role,x,y,z,alpha in (("background",100,60,1800,1),("midground",160,120,0,1),("foreground",260,160,-600,.5),("atmosphere",40,30,-700,.08))]
        layers[1]={"id":"information","role":"midground","kind":"component","component":"counter","size":[220,170],"font_size":44,"label_size":16,"label":"Exact data","from":0,"to":42,"start_frame":0,"end_frame":12,"x":160,"y":120,"z":0,"keyframes":[{"frame":0,"rotation":-5},{"frame":11,"rotation":5}]}
        first={"id":"S1","start_frame":0,"end_frame":6,"camera":{"keyframes":[{"frame":0,"x":-3},{"frame":11,"x":3}]},"layers":layers}
        second=deepcopy(first);second.update(id="S2",start_frame=6,end_frame=12)
        second["layers"][1]={"id":"information","role":"midground","kind":"component","component":"quote_card","size":[220,170],"text":"Local change","attribution":"Fictional quote","font_size":28,"label_size":14,"x":160,"y":120,"z":0}
        self.scene={"schema":"mental-world-compositor/1","look_profile":"look_profile.json","width":320,"height":240,"fps":24,"total_frames":12,"seed":19,"motion_blur":{"subframes":3,"shutter":.5},"shots":[first,second],"transitions":[{"from":"S1","to":"S2","type":"dissolve","start_frame":4,"cut_frame":6,"end_frame":8}]}
        self.path=self.root/"scene.json";self.path.write_text(json.dumps(self.scene))
    def tearDown(self): self.tmp.cleanup()

    def test_serial_parallel_and_repaired_resume_have_identical_real_frames(self):
        serial=render_project(self.path,self.root/"serial",workers=1)
        parallel=render_project(self.path,self.root/"parallel",workers=2,chunk_frames=3)
        self.assertEqual(serial["fingerprint"],parallel["fingerprint"])
        self.assertEqual(serial["frames"],parallel["frames"])
        for frame in range(12):
            self.assertEqual((self.root/"serial"/frame_name(frame)).read_bytes(),(self.root/"parallel"/frame_name(frame)).read_bytes())
            row=parallel["frames"][str(frame)]
            self.assertEqual(row["evidence"]["frame"],frame)
            self.assertEqual(len(row["evidence"]["sample_times"]),3)
            self.assertTrue(row["evidence"]["source_metadata"])
        (self.root/"parallel"/frame_name(7)).write_bytes(b"interrupted PNG")
        repaired=render_project(self.path,self.root/"parallel",workers=3,resume=True)
        self.assertEqual(serial["frames"],repaired["frames"])
        self.assertEqual(repaired["status"],"complete")

    def test_partial_parallel_run_can_resume_with_different_worker_count(self):
        partial=render_project(self.path,self.root/"render",workers=2,end=5,chunk_frames=2)
        self.assertEqual(partial["status"],"incomplete")
        self.assertEqual(set(partial["frames"]),set(map(str,range(5))))
        finished=render_project(self.path,self.root/"render",workers=3,resume=True,start=5)
        serial=render_project(self.path,self.root/"serial")
        self.assertEqual(serial["frames"],finished["frames"])

    def test_only_parent_writes_checkpoint_and_manifest(self):
        log=self.root/"writers.txt";parent=os.getpid()
        def record(path,data):
            with log.open("a") as output: output.write(str(os.getpid())+"\n")
            return atomic_json(path,data)
        with patch("compositor.cli.atomic_json",side_effect=record):
            report=render_project(self.path,self.root/"render",workers=2,chunk_frames=2)
        self.assertEqual(set(log.read_text().splitlines()),{str(parent)})
        self.assertEqual(report["execution"]["checkpoint_writer"],"parent")

    def test_time_budget_is_incomplete_and_resumable(self):
        report=render_project(self.path,self.root/"render",workers=2,time_limit_seconds=1e-9)
        self.assertEqual(report["status"],"incomplete")
        self.assertEqual(report["stop_reason"],"time_budget")
        self.assertEqual(report["completed_frame_count"],0)
        finished=render_project(self.path,self.root/"render",workers=2,resume=True)
        self.assertEqual(finished["completed_frame_count"],12)

    def test_worker_render_failure_is_saved_as_incomplete(self):
        self.scene["shots"][0]["layers"][1]["to"]="invalid numeric data"
        self.path.write_text(json.dumps(self.scene))
        with self.assertRaisesRegex(ValueError,"failed in a local worker"):
            render_project(self.path,self.root/"render",workers=2)
        report=json.loads((self.root/"render"/"checkpoint.json").read_text())
        self.assertEqual(report["status"],"incomplete")
        self.assertIn("failed in a local worker",report["error"])

    def test_invalid_workers_and_duplicate_assignments_are_refused(self):
        for workers in (0,9,True,1.5):
            with self.subTest(workers=workers),self.assertRaisesRegex(ValueError,"workers"):
                render_project(self.path,self.root/str(workers),workers=workers)
        with self.assertRaisesRegex(ValueError,"only one worker"):
            list(render_frames(self.scene,self.root,self.root/"duplicates",[0,0],scale=1,subframes=3,workers=2,expected_fingerprint="invalid"))


if __name__=="__main__": unittest.main()
