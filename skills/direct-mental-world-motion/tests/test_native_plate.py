"""Native RGBA parity, manifest integrity and deterministic local seek API."""
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
from build_look_profile import build_profile
from look_profile import load_profile
from export_native_plate import export_plate,render_plate_frame,validate_spec


class NativePlateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        build_profile(output=self.root/"look_profile.json")
        self.profile=load_profile(self.root/"look_profile.json")
        self.spec={"schema":"documentary-native-plate/1","look_profile":"look_profile.json","kind":"component",
                   "spec":{"component":"counter","size":[420,260],"font_size":50,"label_size":20,"from":0,"to":42,"label":"Exact data","start_frame":5,"end_frame":10},
                   "fps":"30000/1001","start_frame":5,"end_frame":13,"seed":17}
        self.path=self.root/"plate.json";self.path.write_text(json.dumps(self.spec))
    def tearDown(self): self.tmp.cleanup()

    def test_exported_pngs_are_exact_native_rgba_at_each_global_frame(self):
        report=export_plate(self.path,self.root/"export")
        self.assertEqual(report["status"],"complete");self.assertEqual(report["fps"],"30000/1001")
        self.assertEqual(set(report["frames"]),set(map(str,range(5,13))))
        for frame in (12,5,7,9,7):
            row=report["frames"][str(frame)]
            with Image.open(self.root/"export"/row["file"]) as image:
                expected=render_plate_frame(self.spec,self.profile,frame)
                self.assertEqual(image.mode,"RGBA")
                self.assertEqual(image.tobytes(),expected.tobytes())
        self.assertEqual(report["frames"]["9"]["source_metadata"]["display_text"],"42")
        self.assertEqual(report["frames"]["12"]["sha256"],report["frames"]["9"]["sha256"])
        self.assertEqual(report["profile_sound"],self.profile["sound"])
        self.assertEqual(report["profile_motion"],self.profile["motion"])

    def test_text_plates_preserve_alpha_exact_words_and_timing(self):
        spec=deepcopy(self.spec);spec.update(kind="text",start_frame=5,end_frame=13)
        spec["spec"]={"size":[420,180],"font_size":36,"text":"One change","font_role":"text","padding":20,"words":[{"text":"One","start_frame":5,"end_frame":8},{"text":"change","start_frame":8,"end_frame":12}],"reveal_words":True}
        self.path.write_text(json.dumps(spec));report=export_plate(self.path,self.root/"text")
        with Image.open(self.root/"text"/report["frames"]["5"]["file"]) as image:
            self.assertEqual(image.getpixel((0,0))[3],0)
            self.assertEqual(image.tobytes(),render_plate_frame(spec,self.profile,5).tobytes())
        words=report["frames"]["5"]["source_metadata"]["words"]
        self.assertTrue(words[0]["visible"]);self.assertFalse(words[1]["visible"])

    def test_resume_repairs_pngs_and_refuses_changed_profile(self):
        report=export_plate(self.path,self.root/"export")
        path=self.root/"export"/report["frames"]["7"]["file"];path.write_bytes(b"interrupted")
        repaired=export_plate(self.path,self.root/"export",resume=True)
        self.assertEqual(report["frames"],repaired["frames"])
        checkpoint=(self.root/"export"/"plate_checkpoint.json").read_bytes()
        value=json.loads((self.root/"look_profile.json").read_text());value["motion"]["speed"]=1.2
        (self.root/"look_profile.json").write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError,"inputs changed"):
            export_plate(self.path,self.root/"export",resume=True)
        self.assertEqual(checkpoint,(self.root/"export"/"plate_checkpoint.json").read_bytes())

    def test_invalid_ranges_and_output_symlinks_are_refused(self):
        for changes in ({"kind":"image"},{"end_frame":5},{"start_frame":5.5},{"look_profile":"https://invalid.example/profile.json"},{"unknown":"value"}):
            value={**self.spec,**changes}
            with self.subTest(changes=changes),self.assertRaises(ValueError): validate_spec(value)
        (self.root/"target").mkdir();(self.root/"link").symlink_to(self.root/"target",target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"symlink"):
            export_plate(self.path,self.root/"link")

    @unittest.skipUnless(shutil.which("node"),"Optional local Node is needed only to execute the viewer's seek-contract test")
    def test_viewer_javascript_seeks_reverse_and_repeated_frames_without_clock(self):
        report=export_plate(self.path,self.root/"export")
        html=(self.root/"export"/"index.html").read_text()
        self.assertNotIn("http://",html);self.assertNotIn("https://",html)
        self.assertNotIn("setInterval",html);self.assertNotIn("requestAnimationFrame",html)
        script=re.search(r"<script>(.*?)</script>",html,re.S).group(1)
        source=self.root/"viewer.js";source.write_text(script)
        checked=subprocess.run([shutil.which("node"),"--check",str(source)],capture_output=True,text=True)
        self.assertEqual(checked.returncode,0,checked.stderr)
        # Real JS execution with a deterministic image-load harness. PNG pixels
        # are independently compared above; this is not a browser screenshot.
        harness=self.root/"seek-test.cjs"
        harness.write_text('''const fs=require('fs'),vm=require('vm');
const shown={src:'',decode:async()=>{}};
class LocalImage {set src(value){this.value=value;queueMicrotask(()=>this.onload());} get src(){return this.value;}}
const context={window:{},document:{documentElement:{dataset:{}},getElementById:()=>shown},Image:LocalImage};
vm.runInNewContext(fs.readFileSync(process.argv[2],'utf8'),context);
(async()=>{await context.window.__PLATE_READY__;const result=[];
for(const frame of [12,5,7,7,9]){const row=await context.window.renderFrame(frame);result.push([row.frame,context.window.__PLATE_FRAME__,shown.src]);}
let refused=false;try{await context.window.renderFrame(13);}catch(e){refused=true;}
console.log(JSON.stringify({result,refused}));})().catch(e=>{console.error(e);process.exit(1);});
''')
        run=subprocess.run([shutil.which("node"),str(harness),str(source)],capture_output=True,text=True,timeout=20)
        self.assertEqual(run.returncode,0,run.stderr)
        result=json.loads(run.stdout)
        self.assertTrue(result["refused"])
        for asked,shown,file in result["result"]:
            self.assertEqual(asked,shown);self.assertEqual(file,report["frames"][str(asked)]["file"])


if __name__=="__main__": unittest.main()
