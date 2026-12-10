"""Current six-mode producer pixels, permissions, clocks and offline adapters."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

SCRIPTS = Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0, str(SCRIPTS))
import collage_cutouts as studio
import prepare_cutouts as legacy
from build_look_profile import build_profile
from look_profile import load_profile
from compositor.collage_looks import PRE_GRADE_MARKER, _read_marker, pregrade_asset
from image_provider import CAPABILITY_SCHEMA, ImageSession


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def record(path, identity, kind="photo", root=None):
    return {"id": identity, "path": path.relative_to(root or path.parent).as_posix(), "kind": kind, "sha256": sha(path),
        "source": {"kind": "procedural", "creator": "Original test fixture", "locator": "Locally authored geometric verification artwork"},
        "rights": {"status": "owned", "license": "Original fixture", "allows_derivatives": True, "allows_commercial": True,
                   "attribution": "", "owned_declaration": "Original verification artwork authored locally for this project"}}


def parts():
    return [{"id": "body", "part": "torso", "polygon": [[40,27],[88,27],[88,84],[40,84]], "pivot": [64,66]},
            {"id": "head", "part": "head", "polygon": [[48,5],[80,5],[80,38],[48,38]], "pivot": [64,30], "parent": "body"},
            {"id": "held", "part": "prop", "polygon": [[70,38],[89,38],[89,55],[70,55]], "pivot": [76,45], "parent": "head", "amplitude_degrees": 0}]


class CollageCutoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory(prefix="collage-cutout-profile-"); cls.addClassCleanup(cls.shared.cleanup)
        cls.profile_path = Path(cls.shared.name)/"look/look_profile.json"
        build_profile(output=cls.profile_path, look_preset="parchment_scrapbook")
        cls.profile = load_profile(cls.profile_path)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="collage-cutout-case-"); self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name); self.image_path = self.root/"source.png"
        image = Image.new("RGB", (128,96), "#808080"); draw = ImageDraw.Draw(image)
        draw.rectangle((43,27,84,80), fill="#b9303f"); draw.ellipse((51,7,76,34), fill="#bd8f62")
        image.save(self.image_path); self.entries = [record(self.image_path, "subject")]
        self.manifest = self.root/"assets.json"; self.save_manifest()

    def save_manifest(self):
        self.manifest.write_text(json.dumps({"schema":"mental-world-assets/1", "project_use":"commercial", "assets":self.entries})+"\n")

    def add_mask(self, identity="mask", size=(128,96)):
        image = Image.new("L", size); ImageDraw.Draw(image).rectangle((43,7,84,80), fill=255)
        path = self.root/(identity+".png"); image.save(path); self.entries.append(record(path,identity,"mask")); self.save_manifest(); return path

    def run_mode(self, mode="clean", name=None, **kwargs):
        return studio.process_cutout({"manifest":self.manifest,"asset_id":"subject"}, self.root/(name or mode), self.profile_path, mode=mode, **kwargs)

    def provider_source(self, profile, size=(128,128)):
        session = ImageSession(self.root/"provider", {"schema":CAPABILITY_SCHEMA,"providers":[]})
        result = session.request_image("cutout_object", "original geometric subject", "1:1", list(size), True,
            profile, session.root/"prepared.png", asset_id="prepared", supplied={"manifest":str(self.manifest),"asset_id":"subject"})
        path = Path(result["path"]); self.entries.append(record(path,"prepared","photo",self.root)); self.save_manifest()
        source = {"manifest":self.manifest,"asset_id":"prepared","image_provenance":{
            "path":session.provenance_path.relative_to(self.root).as_posix(),"sha256":sha(session.provenance_path),"asset_id":"prepared"}}
        return session, result, source

    def test_clean_has_real_silhouette_separate_brand_shadows_and_receipts(self):
        report = self.run_mode(); self.assertEqual(report["parameters"]["method_used"],"colorkey")
        self.assertEqual(report["gate1"],"unreviewed")
        self.assertEqual(set(report["outputs"]),{"cutout.png","mask.png","contact_shadow.png","drop_shadow.png","checkerboard.png"})
        p = report["geometry"]["source_origin"][0]
        with Image.open(self.root/"clean/cutout.png") as im:
            self.assertEqual(im.getpixel((p+3,p+3))[3],0); self.assertEqual(im.getpixel((p+64,p+54))[3],255)
            self.assertIsNotNone(_read_marker(im.convert("RGBA")))
        for name in ("contact_shadow.png","drop_shadow.png"):
            with Image.open(self.root/"clean"/name) as image:
                self.assertIsNotNone(image.getbbox()); self.assertEqual(list(image.size),report["geometry"]["output_size"])
        self.assertEqual(report["details"]["shadows"]["opacity"],self.profile["component_skin"]["shadow_opacity"])

    def test_torn_border_has_deckle_and_separately_prepared_profile_paper(self):
        report = self.run_mode("torn_paper", seed=11); self.run_mode("torn_paper",name="other",seed=12)
        with Image.open(self.root/"torn_paper/torn_paper.png") as a, Image.open(self.root/"torn_paper/mask.png") as mask, Image.open(self.root/"other/torn_paper.png") as b:
            self.assertGreater(np.count_nonzero(np.asarray(a)[...,3]),np.count_nonzero(np.asarray(mask)))
            self.assertNotEqual(a.tobytes(),b.tobytes())
            border = (np.asarray(a)[...,3]>250)&(np.asarray(mask)==0)
            self.assertGreater(float(np.std(np.asarray(a)[...,:3][border])),0)
        material = report["details"]["material"]
        self.assertEqual(material["octaves"],[32,10,4]); self.assertEqual(material["paper_role"],"paper")
        self.assertEqual(material["paper_pregrade"]["application"],"applied_once")

    def test_bounded_distance_matches_independent_nearest_point_geometry(self):
        mask = np.zeros((17,23),np.uint8); mask[4,6] = 255; mask[11,17] = 255
        measured = studio._distance_outside(Image.fromarray(mask),6)
        for y in range(17):
            for x in range(23):
                expected = min(7, np.hypot(y-4,x-6), np.hypot(y-11,x-17))
                self.assertAlmostEqual(float(measured[y,x]),expected,places=5)

    def test_selective_colour_has_one_colour_subject_and_monochrome_background(self):
        self.run_mode("selective_color")
        with Image.open(self.root/"selective_color/selective_color.png") as im:
            bg, hero = im.getpixel((3,3)), im.getpixel((64,50))
            self.assertEqual(bg[0],bg[1]); self.assertEqual(bg[1],bg[2]); self.assertGreater(max(hero)-min(hero),30)

    def test_split25d_real_numpy_layers_are_aligned_and_reconstruction_disclosed(self):
        with patch.object(studio,"_optional_cv2",return_value=None): report = self.run_mode("split25d")
        self.assertEqual(report["details"]["inpaint"]["method"],"numpy_multiscale_diffusion")
        self.assertEqual(report["details"]["inpaint"]["quality"],"lower_quality_reconstruction")
        for name in ("hero_cutout.png","hero_torn.png","bg_clean_inpainted.png","bg_bw_inpainted.png"):
            with Image.open(self.root/"split25d"/name) as im: self.assertEqual(im.size,(128,96))
        with Image.open(self.root/"split25d/bg_clean_inpainted.png") as bg:
            self.assertLess(max(bg.getpixel((64,54)))-min(bg.getpixel((64,54))),10)
        with Image.open(self.root/"split25d/bg_bw_inpainted.png") as bg:
            a=np.asarray(bg); np.testing.assert_array_equal(a[...,0],a[...,1]); np.testing.assert_array_equal(a[...,1],a[...,2])

    def test_diffusion_preserves_known_pixels(self):
        y,x=np.mgrid[:50,:70]; original=np.stack((x*3,y*4,x+y),axis=-1).astype(np.uint8)
        hole=np.zeros((50,70),bool); hole[16:34,23:47]=True
        result, report = studio.diffusion_fill(Image.fromarray(original),hole,iterations=50)
        np.testing.assert_array_equal(np.asarray(result)[~hole],original[~hole])
        self.assertEqual(report["quality"],"lower_quality_reconstruction")

    def test_existing_partial_alpha_precedes_masks_and_is_not_squared(self):
        im=Image.new("RGBA",(128,96),(80,30,10,0)); ImageDraw.Draw(im).rectangle((40,20,90,80),fill=(180,60,30,128)); im.save(self.image_path)
        self.entries[0]=record(self.image_path,"subject"); self.save_manifest()
        with patch.object(legacy,"_model_mask",side_effect=AssertionError("Must not infer")):
            report=self.run_mode(mask="absent",model={"path":"absent.onnx"},erode_px=0,feather_px=0)
        p=report["geometry"]["source_origin"][0]
        with Image.open(self.root/"clean/cutout.png") as cutout: self.assertEqual(cutout.getpixel((p+60,p+50))[3],128)
        self.assertEqual(report["parameters"]["method_used"],"alpha")

    def test_supplied_mask_precedes_configured_available_model_in_both_apis(self):
        self.add_mask()
        with patch.object(legacy,"_model_available",return_value=True),patch.object(legacy,"_model_mask",side_effect=AssertionError("Must use supplied mask")):
            new=self.run_mode(mask="mask",model={"path":"absent.onnx"})
            old=legacy.prepare_cutout(self.manifest,"subject",self.root/"old",mask_asset="mask",model_path="absent.onnx")
        self.assertEqual(new["parameters"]["method_used"],"mask"); self.assertEqual(old["parameters"]["method_used"],"mask")

    def test_unavailable_optional_model_is_an_explicit_grey_fallback(self):
        with patch.object(legacy,"_model_available",return_value=False): report=self.run_mode(model={"path":"not-fetched.onnx"})
        self.assertEqual(report["parameters"]["method_used"],"colorkey")
        self.assertTrue(any("unavailable" in note for note in report["matting"]["selection_notes"]))
        with self.assertRaisesRegex(ValueError,"license evidence"):
            self.run_mode(name="blocked",method="rembg",model={"path":"not-present.onnx"})

    def test_verified_provider_fit_padding_is_not_a_grey_subject_rectangle(self):
        session,result,source=self.provider_source(self.profile_path)
        self.assertFalse(result["provenance"]["is_cutout"])
        report=studio.process_cutout(source,self.root/"fitted",self.profile_path)
        self.assertEqual(report["matting"]["source_alpha_interpretation"],"padding")
        self.assertEqual(report["pregrade"]["application"],"already_applied")
        p=report["geometry"]["source_origin"][0]
        with Image.open(self.root/"fitted/cutout.png") as cutout:
            self.assertEqual(cutout.getpixel((p+4,p+22))[3],0); self.assertEqual(cutout.getpixel((p+64,p+70))[3],255)
        bad=deepcopy(source); bad["image_provenance"]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"hash changed"): studio.process_cutout(bad,self.root/"bad",self.profile_path)

    def test_markerless_legacy_provider_is_replayed_without_a_second_grade(self):
        old=self.root/"legacy-look/look_profile.json"; build_profile(output=old)
        _,result,source=self.provider_source(old)
        with Image.open(result["path"]) as im: self.assertNotIn(PRE_GRADE_MARKER,im.info); before=im.copy()
        report=studio.process_cutout(source,self.root/"legacy-prepared",old)
        self.assertEqual(report["source_pregrade"]["provider_replay"]["additional_grade_applications"],0)
        self.assertEqual(report["pregrade"]["application"],"already_applied")
        p=report["geometry"]["source_origin"][0]
        with Image.open(self.root/"legacy-prepared/cutout.png") as im: self.assertEqual(im.getpixel((p+64,p+70))[:3],before.getpixel((64,70))[:3])
        with self.assertRaisesRegex(ValueError,"different grade/chapter"): studio.process_cutout(source,self.root/"wrong",self.profile_path)
        carry=studio.process_cutout(source,self.root/"carry",self.profile_path,pregrade_policy="preserve_existing",pregrade_reason="Carry the documented archival treatment into this era")
        self.assertEqual(carry["pregrade"]["application"],"preserved_existing_treatment")

    def test_markerless_recipe_must_reproduce_actual_pixels(self):
        old=self.root/"legacy-look/look_profile.json"; build_profile(output=old)
        session,_,source=self.provider_source(old)
        data=json.loads(session.provenance_path.read_text()); data["images"][0]["pregrade"]["parameters"]["lift"]=[.2,.2,.2]
        session.provenance_path.write_text(json.dumps(data)); source["image_provenance"]["sha256"]=sha(session.provenance_path)
        with self.assertRaisesRegex(ValueError,"do not reproduce"): studio.process_cutout(source,self.root/"bad",old)

    def test_ambiguous_rectangular_alpha_is_preserved_until_padding_is_declared(self):
        with Image.open(self.image_path) as source:
            im=Image.new("RGBA",(128,128)); im.alpha_composite(source.convert("RGBA"),(0,16))
        im.save(self.image_path); self.entries[0]=record(self.image_path,"subject"); self.save_manifest()
        preserved=self.run_mode(name="rectangle",erode_px=0,feather_px=0)
        keyed=self.run_mode(name="padding",source_alpha_role="padding",erode_px=0,feather_px=0)
        self.assertEqual(preserved["parameters"]["method_used"],"alpha"); self.assertEqual(keyed["parameters"]["method_used"],"colorkey")
        self.assertTrue(any("opaque rectangle" in note for note in preserved["matting"]["selection_notes"]))

    def test_prepared_pixels_are_checked_before_derivation_and_restamped(self):
        with Image.open(self.image_path) as im: prepared,_=pregrade_asset(im.convert("RGBA"),self.profile,preserve_neutral_key=True)
        metadata=PngInfo(); metadata.add_text(PRE_GRADE_MARKER,prepared.info[PRE_GRADE_MARKER]); prepared.save(self.image_path,pnginfo=metadata)
        self.entries[0]=record(self.image_path,"subject"); self.save_manifest(); before=sha(self.image_path)
        report=self.run_mode(); p=report["geometry"]["source_origin"][0]
        with Image.open(self.root/"clean/cutout.png") as im:
            self.assertEqual(im.getpixel((p+64,p+50))[:3],prepared.getpixel((64,50))[:3]); self.assertIsNotNone(_read_marker(im.convert("RGBA")))
        self.assertEqual(sha(self.image_path),before)
        prepared.putpixel((64,50),(1,2,3,255)); prepared.save(self.root/"changed.png",pnginfo=metadata)
        self.entries.append(record(self.root/"changed.png","changed")); self.save_manifest()
        with self.assertRaisesRegex(ValueError,"receipt does not match"):
            studio.process_cutout({"manifest":self.manifest,"asset_id":"changed"},self.root/"bad",self.profile_path)

    def test_mask_shape_rights_and_changed_source_fail_before_publication(self):
        self.add_mask(size=(64,48))
        with self.assertRaisesRegex(ValueError,"never stretched"): self.run_mode(mask="mask")
        self.entries[0]["rights"]["allows_derivatives"]=False; self.save_manifest()
        with self.assertRaisesRegex(ValueError,"derivative"): self.run_mode()
        self.entries[0]=record(self.image_path,"subject"); self.save_manifest(); self.image_path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"hash changed"): self.run_mode()

    def test_used_mask_is_rechecked_after_processing_before_atomic_publish(self):
        mask=self.add_mask(); original=studio._still_outputs
        def mutate(*args,**kwargs):
            result=original(*args,**kwargs); mask.write_bytes(b"changed after use"); return result
        with patch.object(studio,"_still_outputs",side_effect=mutate),self.assertRaisesRegex(ValueError,"hash changed"):
            self.run_mode(mask="mask")
        self.assertFalse((self.root/"clean").exists()); self.assertEqual(list(self.root.glob(".collage-cutout-*")),[])

    def test_solid_contour_fills_holes_and_removes_detached_specks(self):
        mask=np.zeros((80,96),bool); mask[15:70,25:73]=True; mask[35:50,40:55]=False; mask[2:5,3:6]=True
        filled=studio.fill_main_contour(mask)
        self.assertTrue(filled[40,45]); self.assertFalse(filled[3,4])
        clean=studio.clean_alpha(Image.fromarray(np.uint8(mask)*255),solid=True)
        self.assertEqual(clean.getpixel((45,40)),255)

    def test_numpy_temporal_blend_is_measured_and_not_claimed_as_flow(self):
        first=np.zeros((32,32),np.uint8); first[7:25,7:25]=200; second=first.copy(); second[7:25,7:25]=220
        with patch.object(studio,"_optional_cv2",return_value=None): result,report=studio.stabilize_alpha(Image.fromarray(second),Image.fromarray(first))
        self.assertEqual(result.getpixel((16,16)),213); self.assertFalse(report["motion_compensated"])
        self.assertEqual(report["method"],"numpy_temporal_blend"); self.assertGreater(report["changed_coverage_pixels"],0)
        with patch.object(studio,"_optional_cv2",return_value=None),self.assertRaisesRegex(ValueError,"unavailable"):
            studio.stabilize_alpha(Image.fromarray(second),Image.fromarray(first),method="flow")

    def test_puppet_parent_joint_actually_carries_prop_and_two_step_pixels_change(self):
        report=self.run_mode("puppet_parts",parts=parts(),animation={"kind":"two_step","fps":12,"duration_seconds":.5})
        rig=report["details"]["rig"]; matrices=studio.puppet_matrices(rig,0)
        np.testing.assert_allclose(matrices["held"],matrices["head"])
        self.assertFalse(np.allclose(matrices["head"],matrices["body"]))
        self.assertEqual(rig["animation"]["motion_blur_subframes"],1)
        with Image.open(self.root/"puppet_parts/puppet_frames/frame_00000000.png") as a,Image.open(self.root/"puppet_parts/puppet_frames/frame_00000001.png") as b,Image.open(self.root/"puppet_parts/puppet_frames/frame_00000002.png") as c:
            self.assertNotEqual(a.tobytes(),b.tobytes()); self.assertEqual(a.tobytes(),c.tobytes())
        manifest=json.loads((self.root/"puppet_parts/puppet.sequence.json").read_text())
        self.assertEqual(manifest["frame_count"],6); self.assertEqual(manifest["mode"],"RGBA")
        self.assertEqual(manifest["source"]["extracted_frame_count"],6)

    def test_micro_puppet_has_actual_shutter_and_rejects_missing_or_invalid_joints(self):
        report=self.run_mode("puppet_parts",parts=parts(),animation={"duration_seconds":.2})
        self.assertEqual(report["details"]["rig"]["animation"]["motion_blur_subframes"],3)
        self.assertEqual(report["details"]["rig"]["animation"]["shutter_frames"],.5)
        with self.assertRaisesRegex(ValueError,"anatomy"): self.run_mode("puppet_parts",name="none")
        bad=parts(); bad[0]["parent"]="head"
        with self.assertRaisesRegex(ValueError,"cycle"): self.run_mode("puppet_parts",name="cycle",parts=bad)
        bad=parts(); bad[1]["pivot"]=[300,20]
        with self.assertRaises(ValueError): self.run_mode("puppet_parts",name="pivot",parts=bad)

    def test_outputs_are_hash_bound_and_repeatable_without_changing_inputs(self):
        before=sha(self.image_path); first=self.run_mode("torn_paper",name="one",seed=21); second=self.run_mode("torn_paper",name="two",seed=21)
        self.assertEqual(first,second); self.assertEqual(sha(self.image_path),before)
        for name,detail in first["outputs"].items():
            self.assertEqual(sha(self.root/"one"/name),detail["sha256"])
            self.assertEqual((self.root/"one"/name).read_bytes(),(self.root/"two"/name).read_bytes())
        self.assertEqual(first["processor_sources"][str(SCRIPTS/"collage_cutouts.py")],sha(SCRIPTS/"collage_cutouts.py"))

    def test_legacy_dispatch_works_and_preserves_old_route_and_cleanup_controls(self):
        report=legacy.prepare_cutout(self.manifest,"subject",self.root/"dispatch",mode="selective_color",look_profile=self.profile_path,
            erode_px=0,choke_px=2,feather_px=.4,collage_options={"model":{"path":"not-used.onnx"}})
        self.assertEqual(report["schema"],studio.SCHEMA); self.assertEqual(report["matting"]["cleanup"]["erode_px"],2)
        self.assertEqual(report["matting"]["cleanup"]["feather_px"],.4)
        old=legacy.prepare_cutout(self.manifest,"subject",self.root/"old",key="#808080")
        self.assertEqual(old["schema"],"mental-world-cutout/1")
        self.assertEqual(set(old["outputs"]),{"cutout.png","mask.png","shadow.png","preview.png"})

    def test_invalid_options_and_existing_results_are_preserved(self):
        out=self.root/"clean"; out.mkdir(); (out/"keep.txt").write_text("prior result")
        with self.assertRaisesRegex(ValueError,"preserved"): self.run_mode()
        self.assertEqual((out/"keep.txt").read_text(),"prior result")
        for options in ({"erode_px":True},{"feather_px":float("nan")},{"source_alpha_role":"guess"},{"pregrade_policy":"preserve_existing"}):
            with self.subTest(options=options),self.assertRaises(ValueError): self.run_mode(name="invalid",**options)
        with self.assertRaisesRegex(ValueError,"object"):
            legacy.prepare_cutout(self.manifest,"subject",self.root/"bad",mode="clean",look_profile=self.profile_path,collage_options=[])

    def test_local_registered_architectures_bypass_download_and_use_single_cpu_threads(self):
        captured={}; ort=ModuleType("onnxruntime"); ort.__version__="controlled test adapter"
        ort.SessionOptions=SimpleNamespace; ort.ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL="sequential")
        ort.disable_telemetry_events=lambda:captured.update(telemetry_disabled=True)
        class InstalledSession:
            @classmethod
            def download_models(cls,*args,**kwargs): raise AssertionError("Downloader must not be called")
            def __init__(self,name,settings,providers):
                captured.update(name=name,path=self.download_models(),settings=vars(settings),providers=providers)
                self.inner_session=SimpleNamespace(get_providers=lambda:providers)
            def predict(self,image): return [Image.new("L",image.size,255)]
        sessions=ModuleType("rembg.sessions"); sessions.sessions_class=[InstalledSession]
        package=ModuleType("rembg"); package.sessions=sessions
        for kind in ("birefnet-general","u2net_human_seg"):
            with self.subTest(kind=kind):
                InstalledSession.name=classmethod(lambda cls,name=kind:name)
                with patch.dict(sys.modules,{"onnxruntime":ort,"rembg":package,"rembg.sessions":sessions}),patch.object(legacy,"_network_guard"):
                    result=legacy._local_worker(self.image_path,self.root/"already-local.onnx",self.root/"mask-output.png",kind)
                self.assertEqual(captured["name"],kind); self.assertEqual(captured["path"],str(self.root/"already-local.onnx"))
                self.assertEqual(captured["providers"],["CPUExecutionProvider"]); self.assertEqual(captured["settings"]["intra_op_num_threads"],1)
                self.assertIn("explicit local weights",result["engine"])

    def test_actual_cross_process_model_lock_prevents_overlap(self):
        log=self.root/"events.jsonl"
        code="""import sys,json,time
sys.path.insert(0,sys.argv[1])
from prepare_cutouts import local_model_lock
with local_model_lock():
 with open(sys.argv[2],'a') as f:f.write(json.dumps({'id':sys.argv[3],'event':'start'})+'\\n');f.flush()
 time.sleep(.1)
 with open(sys.argv[2],'a') as f:f.write(json.dumps({'id':sys.argv[3],'event':'end'})+'\\n');f.flush()
"""
        processes=[subprocess.Popen([sys.executable,"-c",code,str(SCRIPTS),str(log),str(i)],stdout=subprocess.PIPE,stderr=subprocess.PIPE) for i in range(2)]
        for process in processes:
            _,error=process.communicate(timeout=20); self.assertEqual(process.returncode,0,error.decode())
        rows=[json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual([row["event"] for row in rows],["start","end","start","end"])
        self.assertEqual(rows[0]["id"],rows[1]["id"]); self.assertEqual(rows[2]["id"],rows[3]["id"])

    def make_video(self,size=(129,97),alpha=False,fps="12",count=6):
        frames=self.root/"video-inputs"; frames.mkdir()
        for i in range(count):
            image=Image.new("RGBA",size,(128,128,128,0 if alpha else 255)); d=ImageDraw.Draw(image); x=40+i
            d.rectangle((x,24,x+39,80),fill=(180,44,56,255)); d.ellipse((x+8,5,x+31,32),fill=(190,146,92,255))
            if alpha: d.rectangle((x+13,42,x+24,53),fill=(128,128,128,0))
            image.save(frames/f"frame_{i:08d}.png")
        path=self.root/"source-video.mkv"
        command=[shutil.which("ffmpeg"),"-v","error","-framerate",fps,"-start_number","0","-i",str(frames/"frame_%08d.png"),
                 "-frames:v",str(count),"-c:v","ffv1","-level","3","-g","1","-pix_fmt","bgra" if alpha else "bgr0","-threads","1",str(path)]
        result=subprocess.run(command,capture_output=True,timeout=45); self.assertEqual(result.returncode,0,result.stderr.decode())
        self.entries.append(record(path,"video","video")); self.save_manifest(); return path

    def run_video(self,name="roto",**kwargs):
        return studio.process_cutout({"manifest":self.manifest,"asset_id":"video"},self.root/name,self.profile_path,mode="roto_video",**kwargs)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"Existing local media tools required")
    def test_real_roto_exports_matching_keyframes_actual_alpha_and_even_padding(self):
        source=self.make_video(); before=sha(source)
        with patch.object(studio,"_optional_cv2",return_value=None),patch.object(legacy,"_model_available",return_value=False):
            report=self.run_video(fps={"numerator":12,"denominator":1},duration=.5,model={"path":"not-fetched.onnx"})
        self.assertEqual(report["details"]["frame_count"],6); self.assertEqual(report["geometry"]["extracted_size"],[129,97])
        self.assertEqual(report["geometry"]["output_size"],[130,98])
        fg=json.loads((self.root/"roto/foreground.sequence.json").read_text()); bg=json.loads((self.root/"roto/background.sequence.json").read_text())
        self.assertEqual(fg["source"],bg["source"]); self.assertEqual(fg["fps"],bg["fps"])
        self.assertEqual((fg["mode"],bg["mode"]),("RGBA","RGB"))
        for row in report["details"]["frames"]:
            self.assertEqual(row["matting"]["method_used"],"colorkey")
            self.assertEqual(row["matting"]["source_alpha_interpretation"],"opaque")
            self.assertEqual(row["output_padding"],{"right":1,"bottom":1,"applied_after_matting":True})
            self.assertFalse(row["final_cleanup"]["solid_threshold_repeated"])
        for name in ("fg_alpha.webm","bg_source.mp4"):
            measured=report["details"]["exports"][name]
            self.assertTrue(measured["all_keyframes"]); self.assertTrue(measured["all_picture_type_I"])
            self.assertEqual(measured["frame_count"],6); self.assertLessEqual(measured["maximum_timestamp_error_seconds"],.001)
        for row in report["details"]["exports"]["fg_alpha.webm"]["decoded_alpha"]["frames"]:
            self.assertEqual((row["minimum"],row["maximum"]),(0,255)); self.assertEqual(row["opaque_core_error"],0)
            self.assertEqual(row["transparent_background_error"],0); self.assertLessEqual(row["maximum_source_alpha_error"],1)
        for name,detail in report["outputs"].items(): self.assertEqual(sha(self.root/"roto"/name),detail["sha256"])
        self.assertEqual(sha(source),before)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"Existing local media tools required")
    def test_video_masks_use_odd_original_coordinates_before_codec_padding(self):
        self.make_video(count=3); self.add_mask(size=(129,97))
        with patch.object(legacy,"_model_mask",side_effect=AssertionError("Use user mask")):
            report=self.run_video(mask="mask",model={"path":"not-used.onnx"},temporal="blend")
        for row in report["details"]["frames"]:
            self.assertEqual(row["matting"]["method_used"],"mask")
            self.assertEqual(row["matting"]["mask_source"]["image"]["display_size"],[129,97])
        with Image.open(self.root/"roto/frames_rgba/frame_00000000.png") as im:
            self.assertEqual(im.getpixel((60,50))[3],255); self.assertEqual(im.getpixel((129,50))[3],0); self.assertEqual(im.getpixel((60,97))[3],0)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"Existing local media tools required")
    def test_temporal_smoothing_survives_all_final_cleanup_in_actual_pngs(self):
        self.make_video(size=(128,96),count=3)
        with patch.object(studio,"_optional_cv2",return_value=None): report=self.run_video(name="smoothed",temporal="blend")
        def control(current,previous=None,**kwargs): return current.copy(),{"method":"test control without temporal smoothing","motion_compensated":False}
        with patch.object(studio,"stabilize_alpha",side_effect=control): self.run_video(name="control",temporal="blend")
        with Image.open(self.root/"smoothed/frames_rgba/frame_00000001.png") as a,Image.open(self.root/"control/frames_rgba/frame_00000001.png") as b:
            first,second=np.asarray(a)[...,3],np.asarray(b)[...,3]
            self.assertGreater(np.count_nonzero(first!=second),20); self.assertEqual(first[60,60],255); self.assertEqual(first[3,3],0)
        self.assertGreater(report["details"]["frames"][1]["temporal"]["changed_coverage_pixels"],0)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"Existing local media tools required")
    def test_real_existing_video_alpha_and_fractional_rate(self):
        self.make_video(size=(128,96),alpha=True,fps="30000/1001",count=3)
        with patch.object(legacy,"_model_mask",side_effect=AssertionError("Use existing alpha")):
            report=self.run_video(fps="30000/1001",model={"path":"not-used.onnx"},temporal="blend")
        self.assertEqual(report["details"]["fps"],"30000/1001"); self.assertEqual(report["details"]["frame_count"],3)
        for row in report["details"]["frames"]: self.assertEqual(row["matting"]["method_used"],"alpha")
        with Image.open(self.root/"roto/frames_rgba/frame_00000000.png") as im:
            self.assertEqual(im.getpixel((58,47))[3],255); self.assertEqual(im.getpixel((3,3))[3],0)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"Existing local media tools required")
    def test_real_trim_starts_at_exact_source_frame_and_local_zero(self):
        self.make_video(size=(128,96)); report=self.run_video(start=.25,duration=.25,fps=12,temporal="blend")
        self.assertEqual(report["details"]["frame_count"],3); self.assertEqual(report["details"]["frames"][0]["local_timestamp"],"0")
        manifest=json.loads((self.root/"roto/foreground.sequence.json").read_text()); self.assertEqual(manifest["source"]["start_seconds"],"1/4")
        with Image.open(self.root/"roto/frames_in/frame_00000000.png") as actual,Image.open(self.root/"video-inputs/frame_00000003.png") as expected:
            self.assertEqual(actual.convert("RGBA").tobytes(),expected.convert("RGBA").tobytes())

    def test_real_cli_outputs_an_actual_diorama_and_full_provenance(self):
        result=subprocess.run([sys.executable,str(SCRIPTS/"collage_cutouts.py"),"--manifest",str(self.manifest),"--asset","subject",
            "--look-profile",str(self.profile_path),"--mode","split25d","--out",str(self.root/"cli")],capture_output=True,timeout=45)
        self.assertEqual(result.returncode,0,result.stderr.decode()); self.assertEqual(json.loads(result.stdout)["status"],"prepared")
        self.assertTrue((self.root/"cli/bg_clean_inpainted.png").is_file()); self.assertTrue((self.root/"cli/provenance.json").is_file())


if __name__ == "__main__": unittest.main()
