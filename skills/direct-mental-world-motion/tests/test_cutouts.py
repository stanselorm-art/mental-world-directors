"""Local cutout pixels, provenance, rights and restricted optional inference."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import prepare_cutouts as cutouts


def record(path, kind="photo", identifier="subject"):
    return {"id":identifier,"path":path.name,"kind":kind,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "source":{"kind":"procedural","creator":"Example author","locator":"Locally authored test fixture"},
            "rights":{"status":"owned","license":"Original work","allows_derivatives":True,"allows_commercial":True,
                      "attribution":"","owned_declaration":"I created this asset and authorize this project use."}}


class CutoutTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.root=Path(self.directory.name)
        self.source=self.root/"source.png";self.manifest=self.root/"manifest.json"
        image=Image.new("RGBA",(32,32),(0,0,255,0));ImageDraw.Draw(image).rectangle([5,5,26,26],fill=(210,80,40,128));image.save(self.source)
        self.entries=[record(self.source)];self.save_manifest()

    def tearDown(self):self.directory.cleanup()

    def save_manifest(self):
        self.manifest.write_text(json.dumps({"schema":"mental-world-assets/1","project_use":"commercial","assets":self.entries}))

    def opaque(self, size=(32,32)):
        Image.new("RGB",size,(220,30,20)).save(self.source);self.entries[0]=record(self.source);self.save_manifest()

    def mask(self, size=(32,32)):
        path=self.root/"mask.png";image=Image.new("L",size,0);ImageDraw.Draw(image).rectangle([5,5,size[0]-6,size[1]-6],fill=255);image.save(path)
        self.entries.append(record(path,"mask","matte"));self.save_manifest();return path

    def run_cutout(self, name="result", **options):
        return cutouts.prepare_cutout(self.manifest,"subject",self.root/name,**options)

    def model(self):
        model=self.root/"fixture.onnx";model.write_bytes(b"test fixture, not an inference model")
        notice=self.root/"model-license.txt";notice.write_text("Test-only license declaration for mocked inference")
        return model,notice

    def test_existing_alpha_keeps_partial_opacity_without_double_multiplication(self):
        report=self.run_cutout(feather_px=0,shadow_blur_px=0)
        self.assertEqual(report["parameters"]["method_used"],"alpha")
        p=report["geometry"]["padding_px"]
        with Image.open(self.root/"result/cutout.png") as image:
            self.assertEqual(image.getpixel((p+16,p+16)),(210,80,40,128))
            self.assertEqual(image.getpixel((p+4,p+4))[3],0)

    def test_fully_opaque_alpha_is_not_claimed_as_extracted_subject(self):
        self.opaque()
        with self.assertRaisesRegex(ValueError,"fully opaque"):self.run_cutout(method="alpha")
        with self.assertRaisesRegex(ValueError,"No usable alpha"):self.run_cutout()
        self.assertFalse((self.root/"result").exists())

    def test_mask_combines_existing_alpha_once(self):
        self.mask()
        report=self.run_cutout(method="mask",mask_asset="matte",feather_px=0)
        self.assertEqual(report["parameters"]["method_used"],"mask")
        p=report["geometry"]["padding_px"]
        with Image.open(self.root/"result/mask.png") as image:self.assertEqual(image.getpixel((p+16,p+16)),128)
        self.assertEqual(report["mask_source"]["record"]["id"],"matte")

    def test_mask_dimensions_cannot_be_silently_stretched(self):
        self.opaque();self.mask((25,25))
        with self.assertRaisesRegex(ValueError,"oriented dimensions"):self.run_cutout(method="mask",mask_asset="matte")

    def test_exif_orientation_is_applied_before_mask_dimensions(self):
        self.source=self.root/"rotated.jpg";image=Image.new("RGB",(18,30),(220,30,20));exif=Image.Exif();exif[274]=6
        image.save(self.source,exif=exif);self.entries=[record(self.source)];self.mask((30,18))
        report=self.run_cutout(method="mask",mask_asset="matte")
        self.assertEqual(report["source_image"]["original_size"],[18,30]);self.assertEqual(report["source_image"]["display_size"],[30,18])
        self.assertEqual(report["source_image"]["exif_orientation"],6)

    def test_color_key_removes_explicit_background_and_preserves_subject(self):
        image=Image.new("RGB",(32,32),"#00ff00");ImageDraw.Draw(image).rectangle([6,6,25,25],fill="#cc3322");image.save(self.source)
        self.entries=[record(self.source)];self.save_manifest();report=self.run_cutout(key="#00ff00",feather_px=0)
        self.assertEqual(report["parameters"]["method_used"],"colorkey");p=report["geometry"]["padding_px"]
        with Image.open(self.root/"result/cutout.png") as image:
            self.assertEqual(image.getpixel((p+2,p+2))[3],0)
            self.assertEqual(image.getpixel((p+16,p+16)),(204,51,34,255))

    def test_color_key_soft_threshold_is_parameterized(self):
        image=Image.fromarray(np.asarray([[[0,0,0],[30,30,30],[255,255,255]]],np.uint8),"RGB")
        values=np.asarray(cutouts.color_key(image,"#000000",.1,.1))[0]
        self.assertEqual(values[0],0);self.assertTrue(0<values[1]<255);self.assertEqual(values[2],255)
        with self.assertRaises(ValueError):cutouts.color_key(image,None)

    def test_one_and_two_pixel_chokes_reduce_exact_matte_support(self):
        image=Image.new("L",(32,32));ImageDraw.Draw(image).rectangle([4,4,27,27],fill=255)
        self.assertEqual(cutouts.clean_mask(image,choke_px=1,feather_px=0).getbbox(),(5,5,27,27))
        self.assertEqual(cutouts.clean_mask(image,choke_px=2,feather_px=0).getbbox(),(6,6,26,26))
        for invalid in (0,3,True,1.5):
            with self.assertRaises(ValueError):cutouts.clean_mask(image,choke_px=invalid)

    def test_feather_never_restores_excluded_background_pixels(self):
        image=Image.new("L",(32,32));ImageDraw.Draw(image).ellipse([5,5,26,26],fill=128)
        result=np.asarray(cutouts.clean_mask(image,feather_px=3))
        self.assertTrue(np.all(result<=np.asarray(image)))
        self.assertGreater(np.count_nonzero((result>0)&(result<128)),0)

    def test_shadow_and_subject_share_padding_with_measured_offset(self):
        report=self.run_cutout(feather_px=0,shadow_blur_px=2,shadow_offset=(6,8),shadow_opacity=.5)
        arrays=[]
        for name in ("cutout.png","shadow.png"):
            with Image.open(self.root/"result"/name) as image:arrays.append(np.asarray(image.getchannel("A"),float))
        self.assertEqual(arrays[0].shape,arrays[1].shape)
        centers=[]
        for a in arrays:
            y,x=np.mgrid[:a.shape[0],:a.shape[1]];centers.append((np.sum(x*a)/a.sum(),np.sum(y*a)/a.sum()))
        np.testing.assert_allclose(np.subtract(centers[1],centers[0]),[6,8],atol=.03)
        with Image.open(self.root/"result/mask.png") as mask:self.assertEqual(list(mask.size),report["geometry"]["output_size"])

    def test_outputs_and_provenance_are_deterministic_and_hash_verified(self):
        first=self.run_cutout("one");second=self.run_cutout("two")
        self.assertEqual(first,second)
        for name,record_ in first["outputs"].items():
            self.assertEqual(hashlib.sha256((self.root/"one"/name).read_bytes()).hexdigest(),record_["sha256"])
            self.assertEqual((self.root/"one"/name).read_bytes(),(self.root/"two"/name).read_bytes())
        self.assertEqual((self.root/"one/provenance.json").read_bytes(),(self.root/"two/provenance.json").read_bytes())

    def test_existing_output_is_preserved(self):
        target=self.root/"result";target.mkdir();(target/"keep.txt").write_text("prior evidence")
        with self.assertRaisesRegex(ValueError,"preserved"):self.run_cutout()
        self.assertEqual((target/"keep.txt").read_text(),"prior evidence")

    def test_unlicensed_and_changed_assets_fail_before_image_use(self):
        self.entries[0]["rights"]["status"]="unknown";self.save_manifest()
        with self.assertRaises(ValueError):self.run_cutout()
        self.entries[0]=record(self.source);self.save_manifest();self.source.write_bytes(b"changed")
        with self.assertRaises(ValueError):self.run_cutout()
        self.assertFalse((self.root/"result").exists())

    def test_empty_source_and_overeroded_subject_are_rejected(self):
        Image.new("RGBA",(32,32)).save(self.source);self.entries=[record(self.source)];self.save_manifest()
        with self.assertRaisesRegex(ValueError,"completely transparent"):self.run_cutout()
        im=Image.new("RGBA",(32,32));im.putpixel((16,16),(255,0,0,255));im.save(self.source);self.entries=[record(self.source)];self.save_manifest()
        with self.assertRaisesRegex(ValueError,"empty subject"):self.run_cutout()

    def test_invalid_icc_is_an_actionable_error(self):
        with Image.open(self.source) as image:image.save(self.root/"icc.png",icc_profile=b"not an ICC profile")
        self.source=self.root/"icc.png";self.entries=[record(self.source)];self.save_manifest()
        with self.assertRaisesRegex(ValueError,"ICC profile"):self.run_cutout()

    def test_auto_prefers_usable_alpha_over_configured_model_or_mask(self):
        with patch.object(cutouts,"_model_mask") as model:
            report=self.run_cutout(model_path="does-not-exist.onnx",mask_asset="missing")
        model.assert_not_called();self.assertEqual(report["parameters"]["method_used"],"alpha")

    def test_missing_model_license_prevents_inference(self):
        self.opaque();model,notice=self.model()
        with patch.object(cutouts,"_model_mask") as infer:
            with self.assertRaisesRegex(ValueError,"license evidence"):self.run_cutout(method="rembg",model_path=model,model_license=notice)
        infer.assert_not_called()

    def test_unavailable_optional_model_can_use_explicit_mask_without_download(self):
        self.opaque();self.mask();model,notice=self.model()
        with patch.object(cutouts,"_model_available",return_value=False),patch.object(cutouts,"_model_mask") as infer:
            report=self.run_cutout(model_path=model,model_license=notice,confirm_model_license=True,mask_asset="matte")
        infer.assert_not_called();self.assertEqual(report["parameters"]["method_used"],"mask");self.assertIsNone(report["model"])
        self.assertIn("absent",report["selection_notes"][0])

    def test_optional_worker_receives_only_explicit_local_configuration(self):
        self.opaque();model,notice=self.model();calls=[]
        def run(command,**kwargs):
            calls.append((command,kwargs))
            with Image.open(command[3]) as source:
                mask=Image.new("L",source.size);ImageDraw.Draw(mask).rectangle([4,4,27,27],fill=255);mask.save(command[5])
            return subprocess.CompletedProcess(command,0,json.dumps({"engine":"mocked local U2Net adapter; no real inference"}),"")
        with patch.object(cutouts,"_model_available",return_value=True),patch.object(cutouts.subprocess,"run",side_effect=run):
            report=self.run_cutout(method="rembg",model_path=model,model_license=notice,confirm_model_license=True)
        command,kwargs=calls[0]
        self.assertEqual(command[2],"--_local-model-worker");self.assertEqual(command[4],str(model));self.assertIs(kwargs["shell"],False)
        self.assertEqual(kwargs["env"]["REMBG_HOME"],str(self.root));self.assertEqual(kwargs["env"]["U2NET_HOME"],str(self.root));self.assertEqual(kwargs["env"].get("HOME"),os.environ.get("HOME"))
        self.assertEqual(kwargs["env"]["OMP_NUM_THREADS"],"1");self.assertEqual(report["model"]["sha256"],hashlib.sha256(model.read_bytes()).hexdigest())

    def test_network_guard_denies_socket_activity_without_affecting_local_io(self):
        hooks=[]
        with patch.object(cutouts.sys,"addaudithook",side_effect=hooks.append):cutouts._network_guard()
        hooks[0]("open",())
        for event in ("socket.connect","socket.getaddrinfo","urllib.Request"):
            with self.assertRaises(RuntimeError):hooks[0](event,())

    def test_worker_constructs_custom_u2net_cpu_session_not_factory(self):
        captured={};ort=ModuleType("onnxruntime");ort.__version__="mock"
        ort.SessionOptions=SimpleNamespace;ort.ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL="sequential");ort.disable_telemetry_events=lambda:captured.update(telemetry_disabled=True)
        class Session:
            def __init__(self,name,settings,**kwargs):
                captured.update(name=name,settings=vars(settings),kwargs=kwargs)
                self.inner_session=SimpleNamespace(get_providers=lambda:["CPUExecutionProvider"])
            def predict(self,image):return [Image.new("L",image.size,255)]
        module=ModuleType("rembg.sessions.u2net_custom");module.U2netCustomSession=Session
        modules={"onnxruntime":ort,"rembg":ModuleType("rembg"),"rembg.sessions":ModuleType("rembg.sessions"),"rembg.sessions.u2net_custom":module}
        with patch.dict(sys.modules,modules),patch.object(cutouts,"_network_guard"):
            result=cutouts._local_worker(self.source,self.root/"model.onnx",self.root/"worker.png")
        self.assertEqual(captured["name"],"u2net_custom");self.assertEqual(captured["kwargs"]["providers"],["CPUExecutionProvider"])
        self.assertEqual(captured["settings"],{"intra_op_num_threads":1,"inter_op_num_threads":1,"execution_mode":"sequential"})
        self.assertTrue(captured["telemetry_disabled"]);self.assertEqual(result["providers"],["CPUExecutionProvider"])


if __name__ == "__main__":unittest.main()
