"""Real PNG/alpha, exact source clocks, native layering and export integrity.

Synthetic local fixtures test mechanical consumption. They do not establish
semantic matting quality, normal-speed playback or listening acceptance.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw, PngImagePlugin

SCRIPTS = Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0, str(SCRIPTS))
from compositor.image_sequence import RasterSequence, SequenceRegistry, validate_image_spec
from compositor.renderer import Renderer, fingerprint, scene_assets, source_clock, project
from compositor.cli import render_project
from export_native_plate import export_plate, validate_spec
from media_tools import resolve_tool, tool_command
from test_profile_render import resolved_fixture


def save_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8")


def sequence_fixture(root, name="foreground", *, track="foreground", count=6, fps=30,
                     size=(96,64), profile_sha="a"*64, chapter_id=None, pixels=None):
    directory = Path(root)/name
    directory.mkdir()
    rows = []
    for index in range(count):
        if pixels is not None:
            image = pixels(index)
        elif track == "foreground":
            image = Image.new("RGBA", size)
            ImageDraw.Draw(image).rectangle((18+index,12,47+index,53), fill=(30,210,65,255))
        else:
            image = Image.new("RGB", size, (20+index*20,45,170-index*10))
        path = directory/f"frame_{index:06d}.png"
        info = PngImagePlugin.PngInfo();info.add_text("fixture_source", f"{track}:{index}")
        for key,value in image.info.items():
            if isinstance(value,str):info.add_text(key,value)
        image.save(path, pnginfo=info)
        rows.append({"index":index, "path":path.name, "sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
    clock = Fraction(str(fps))
    value = {"schema":"documentary-raster-sequence/1", "fps":{"numerator":clock.numerator,"denominator":clock.denominator},
             "width":size[0], "height":size[1], "frame_count":count,
             "mode":"RGBA" if track=="foreground" else "RGB", "track":track, "frames":rows,
             "source":{"manifest_sha256":"b"*64,"asset_id":"local-original-video","sha256":"c"*64,
                       "start_seconds":"0","extracted_frame_count":count},
             "look_profile_sha256":profile_sha,"chapter_id":chapter_id}
    path = directory/"sequence.json";save_json(path,value)
    return path,value


def layer_sequence(path, *, role="foreground", start=0, outside="error", **extra):
    return {"id":role,"kind":"image","role":role,"size":[96,64],"x":48,"y":32,"z":0,
            "image_sequence":{"manifest":str(path),"start_frame":start,"outside":outside}, **extra}


def scene_fixture(layers, *, frames=6, fps=30, profile=None):
    occupied = {layer["role"] for layer in layers}
    helper = [{"id":"inert-"+role,"role":role,"kind":"shape","size":[1,1],
               "opacity":0,"fill":[0,0,0,0]} for role in ("background","midground","foreground","atmosphere") if role not in occupied]
    value = {"schema":"mental-world-compositor/1","width":96,"height":64,"fps":str(fps),"total_frames":frames,
             "seed":13,"background":"#132535","motion_blur":{"subframes":3,"shutter":.5},
             "shots":[{"id":"S1","start_frame":0,"end_frame":frames,"layers":[*layers,*helper]}],"transitions":[]}
    if profile is not None:value["look_profile"]=profile
    return value


class SequenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def test_all_pngs_are_verified_before_fingerprint_and_asset_closure_is_complete(self):
        path,value=sequence_fixture(self.root)
        scene=scene_fixture([layer_sequence(path.relative_to(self.root))])
        expected={path,*[path.parent/row["path"] for row in value["frames"]]}
        self.assertEqual(set(scene_assets(scene,self.root)),expected)
        _,inputs=fingerprint(scene,self.root,1,3)
        self.assertEqual(set(inputs["assets"]),set(map(str,expected)))
        (path.parent/value["frames"][-1]["path"]).write_bytes(b"unviewed later source changed")
        with self.assertRaisesRegex(ValueError,"hash mismatch"):fingerprint(scene,self.root,1,3)
        with self.assertRaisesRegex(ValueError,"hash mismatch"):Renderer(scene,self.root)

    def test_true_mode_size_format_and_alpha_are_checked_from_pixels(self):
        for case in ("opaque", "empty", "wrong_mode", "wrong_size", "not_png"):
            with self.subTest(case=case):
                path,value=sequence_fixture(self.root,"bad-"+case,count=1)
                target=path.parent/value["frames"][0]["path"]
                image=Image.new("RGBA",(96,64),(20,70,90,255 if case=="opaque" else 0))
                if case=="wrong_mode":image=image.convert("RGB")
                if case=="wrong_size":image=image.resize((95,64))
                if case=="not_png":image.convert("RGB").save(target,format="JPEG")
                else:image.save(target)
                value["frames"][0]["sha256"]=hashlib.sha256(target.read_bytes()).hexdigest();save_json(path,value)
                with self.assertRaises(ValueError):RasterSequence(path)

    def test_whole_sequence_allows_subject_exit_and_lens_coverage(self):
        path,_=sequence_fixture(self.root,count=2,pixels=lambda index:Image.new("RGBA",(96,64),(25,80,120,0 if index==0 else 255)))
        sequence=RasterSequence(path)
        self.assertEqual(sequence.rows[0]["alpha"]["opaque_pixels"],0)
        self.assertEqual(sequence.rows[1]["alpha"]["transparent_pixels"],0)
        self.assertEqual(sequence.alpha["transparent_pixels"],96*64)

    def test_manifest_contract_rejects_bad_types_unknown_keys_and_traversal(self):
        path,original=sequence_fixture(self.root,count=2)
        changes=[lambda v:v.update(frame_count=True),lambda v:v["fps"].update(numerator=0),
                 lambda v:v["source"].update(start_seconds="-1/2"),lambda v:v["source"].update(extracted_frame_count=3),
                 lambda v:v["frames"][1].update(index=0),lambda v:v["frames"][1].update(path=v["frames"][0]["path"]),
                 lambda v:v["frames"][0].update(path="../outside.png"),lambda v:v.update(unknown_transform="ignored"),
                 lambda v:v.update(look_profile_sha256="A"*64),lambda v:v.update(chapter_id=""),
                 lambda v:v.update(track=[])]
        for change in changes:
            value=deepcopy(original);change(value);save_json(path,value)
            with self.subTest(value=value),self.assertRaises(ValueError):RasterSequence(path)
        path.write_text('{"schema":"x","schema":"y"}')
        with self.assertRaisesRegex(ValueError,"repeats"):RasterSequence(path)

    def test_path_sequence_union_and_local_source_options_are_explicit(self):
        valid=layer_sequence("foreground/sequence.json")
        for changed in ({**valid,"path":"still.png"},{"kind":"image"},{**valid,"kind":"texture"},
                        {**valid,"image_sequence":{"manifest":"x.json"}},
                        {**valid,"image_sequence":{"manifest":"x.json","start_frame":True}},
                        {**valid,"image_sequence":{"manifest":"x.json","start_frame":0,"outside":"loop"}},
                        {**valid,"image_sequence":{"manifest":"x.json","start_frame":0,"outside":[]}},
                        {**valid,"image_sequence":{"manifest":"x.json","start_frame":0,"fps":24}},
                        {**valid,"physical_motion":{"preset":"stopmotion_bg_swap"}}):
            with self.subTest(value=changed),self.assertRaises(ValueError):validate_image_spec(changed)
        path,_=sequence_fixture(self.root)
        for bad in ("https://example.invalid/clip.json","file:///tmp/clip.json"):
            with self.subTest(path=bad),self.assertRaises(ValueError):SequenceRegistry(scene_fixture([layer_sequence(bad)]),self.root,30)
        consumer=self.root/"consumer";consumer.mkdir()
        for reference,base in ((str(path),consumer),("../foreground/sequence.json",consumer)):
            layer=layer_sequence(reference)
            registry=SequenceRegistry(scene_fixture([layer]),base,30)
            self.assertEqual(registry.selection(layer,0).record["selected_index"],0)

    def test_paired_tracks_must_share_exact_source_trim_clock_count_and_start(self):
        foreground,_=sequence_fixture(self.root)
        background,base=sequence_fixture(self.root,"background",track="background")
        layers=[layer_sequence(foreground.relative_to(self.root)),layer_sequence(background.relative_to(self.root),role="background")]
        self.assertEqual(len(SequenceRegistry(scene_fixture(layers),self.root,30).describe()),2)
        for change in (lambda v:v["fps"].update(numerator=24),lambda v:v["source"].update(start_seconds="1/2"),
                       lambda v:v.update(chapter_id="different")):
            value=deepcopy(base);change(value);save_json(background,value)
            with self.assertRaisesRegex(ValueError,"Paired"):SequenceRegistry(scene_fixture(layers),self.root,30)
        save_json(background,base)
        for field,value in (("start_frame",1),("outside","hold")):
            changed=deepcopy(layers);changed[1]["image_sequence"][field]=value
            with self.assertRaisesRegex(ValueError,"Paired"):SequenceRegistry(scene_fixture(changed),self.root,30)
        SequenceRegistry(scene_fixture(layers[:1]),self.root,30)

    def test_profile_and_chapter_cannot_silently_regrade_carried_sources(self):
        profile=resolved_fixture(self.root)
        path,_=sequence_fixture(self.root,profile_sha=profile["_runtime"]["sha256"],chapter_id="archive")
        layer=layer_sequence(path.relative_to(self.root));scene=scene_fixture([layer],profile=profile)
        with self.assertRaisesRegex(ValueError,"profile/chapter"):Renderer(scene,self.root)
        layer.update(pregrade_policy="preserve_existing",pregrade_reason="Carry the authored archive treatment into the present")
        Renderer(scene_fixture([layer],profile=profile),self.root)

    def test_all_embedded_pregrades_bind_pixels_and_keep_disclosed_original_treatment(self):
        from compositor.collage_looks import pregrade_asset,stamp_pregrade,PRE_GRADE_MARKER
        from test_collage_looks import profile as look_fixture
        original=look_fixture("archival_crt");original["_active_chapter"]="archive"
        requested=look_fixture("parchment_scrapbook");requested["_active_chapter"]="present"
        requested["_runtime"]["sha256"]="d"*64
        def pixels(index):
            image=Image.new("RGBA",(96,64));ImageDraw.Draw(image).rectangle((20,10,55,52),fill=(180,70,30,255))
            image,_=pregrade_asset(image,original)
            image,receipt=pregrade_asset(image,requested,existing="preserve_existing",reason="Retain original archive stock")
            return stamp_pregrade(image,receipt,operation="Actual cutout alpha retained")[0]
        path,value=sequence_fixture(self.root,count=2,profile_sha="d"*64,chapter_id="present",pixels=pixels)
        self.assertTrue(all(row["pregrade_receipt_verified"] for row in RasterSequence(path).rows))
        target=path.parent/value["frames"][1]["path"]
        with Image.open(target) as opened:
            marker=json.loads(opened.info[PRE_GRADE_MARKER]);image=opened.copy()
        self.assertEqual(marker["chapter_id"],"archive");self.assertEqual(marker["requested_chapter_id"],"present")
        image.putpixel((30,30),(0,0,255,255))
        info=PngImagePlugin.PngInfo();info.add_text(PRE_GRADE_MARKER,json.dumps(marker));image.save(target,pnginfo=info)
        value["frames"][1]["sha256"]=hashlib.sha256(target.read_bytes()).hexdigest();save_json(path,value)
        with self.assertRaisesRegex(ValueError,"actual decoded source pixels"):RasterSequence(path)


class SequenceClockAndPixelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def registry(self, *, fps=24, master=30, count=12, start=2, outside="error"):
        path,_=sequence_fixture(self.root,"clip-"+str(len(list(self.root.iterdir()))),fps=fps,count=count)
        layer=layer_sequence(path.relative_to(self.root),start=start,outside=outside)
        return SequenceRegistry(scene_fixture([layer]),self.root,master),layer

    def test_exact_rational_mapping_and_random_access_use_no_interpolation(self):
        registry,layer=self.registry(fps="24000/1001",master="30000/1001",count=12,start=2)
        for stamp in (2,3,4,7,12,6,2,9):
            indices=[]
            for offset in (-.4,0,.4):
                selected=registry.selection(layer,stamp+offset);indices.append(selected.record["selected_index"])
                self.assertEqual(selected.record["master_frame"],stamp)
                self.assertEqual(selected.record["source_position"],str(Fraction(stamp-2)*Fraction(4,5)))
                self.assertEqual(selected.image().info["fixture_source"],f"foreground:{(stamp-2)*4//5}")
            self.assertEqual(indices,[(stamp-2)*4//5]*3)
        for bad in (True,float("inf"),float("nan")):
            with self.assertRaises(ValueError):registry.selection(layer,bad)

    def test_explicit_hold_transparent_and_error_cover_both_ends(self):
        for behavior in ("error","hold","transparent"):
            registry,layer=self.registry(fps=30,master=30,count=3,start=2,outside=behavior)
            for frame,expected in ((0,0),(5,2)):
                if behavior=="error":
                    with self.assertRaisesRegex(ValueError,"outside"):registry.selection(layer,frame)
                else:
                    selected=registry.selection(layer,frame);self.assertEqual(selected.record["action"],behavior)
                    if behavior=="hold":self.assertEqual(selected.record["selected_index"],expected)
                    else:
                        self.assertIsNone(selected.record["selected_index"])
                        self.assertIsNone(selected.image().getchannel("A").getbbox())

    def test_selected_bytes_are_rechecked_even_on_a_raster_cache_hit(self):
        path,value=sequence_fixture(self.root,fps=15)
        layer=layer_sequence(path.relative_to(self.root));renderer=Renderer(scene_fixture([layer]),self.root)
        renderer.source(layer,0)
        (path.parent/value["frames"][0]["path"]).write_bytes(b"changed cached source")
        with self.assertRaisesRegex(ValueError,"changed after validation"):renderer.source(layer,1)

    def test_manifest_changes_are_refused_after_constructor_validation(self):
        registry,layer=self.registry()
        path=self.root/layer["image_sequence"]["manifest"]
        value=json.loads(path.read_text());value["source"]["start_seconds"]="1";save_json(path,value)
        with self.assertRaisesRegex(ValueError,"manifest changed"):registry.selection(layer,2)

    def test_real_exposure_freezes_raster_but_keeps_plane_geometry_smooth(self):
        path,_=sequence_fixture(self.root,fps=15)
        layer=layer_sequence(path.relative_to(self.root),keyframes=[{"frame":0,"x":30},{"frame":5,"x":65}])
        renderer=Renderer(scene_fixture([layer]),self.root)
        selected=[];poses=[];original=renderer.source
        def capture(actual,frame):
            result=original(actual,frame)
            if actual["id"]=="foreground":
                selected.append((frame,result.tobytes()));poses.append(project(actual,{},frame,96,64)["x"])
            return result
        with patch.object(renderer,"source",side_effect=capture):renderer.render(3,finishing=False)
        self.assertEqual(len(selected),3);self.assertGreater(len(set(poses)),1)
        self.assertEqual(len({row[1] for row in selected}),1)
        data=next(row["metadata"]["image_sequence"] for row in renderer.frame_evidence["source_metadata"].values() if row["layer_id"]=="foreground")
        self.assertEqual(data["master_frame"],3);self.assertEqual(data["selected_index"],1)
        self.assertTrue(source_clock(layer,3,30)[0])

    def test_lower_rate_cache_refreshes_selected_master_stamp(self):
        path,_=sequence_fixture(self.root,fps=15)
        layer=layer_sequence(path.relative_to(self.root));renderer=Renderer(scene_fixture([layer]),self.root)
        a=renderer.source(layer,0);b=renderer.source(layer,1)
        self.assertIs(a,b)
        record=next(iter(renderer.source_metadata.values()))["metadata"]["image_sequence"]
        self.assertEqual(record["master_frame"],1);self.assertEqual(record["selected_index"],0)

    def test_background_type_foreground_use_real_source_alpha_at_each_tick(self):
        profile=resolved_fixture(self.root)
        fg,_=sequence_fixture(self.root,profile_sha=profile["_runtime"]["sha256"])
        bg,_=sequence_fixture(self.root,"background",track="background",profile_sha=profile["_runtime"]["sha256"])
        text={"id":"type","kind":"text","role":"midground","size":[96,64],"x":48,"y":32,"z":0,
              "font":profile["_runtime"]["fonts"]["display"],"text":"A","font_size":44,"padding":6,
              "align":"center","vertical_align":"middle","color":"#FFFFFF"}
        layers=[layer_sequence(bg.relative_to(self.root),role="background"),text,layer_sequence(fg.relative_to(self.root))]
        renderer=Renderer(scene_fixture(layers),self.root)
        for frame in (0,2,5):
            actual=renderer.render(frame,finishing=False)
            with Image.open(fg.parent/f"frame_{frame:06d}.png") as opened:foreground=opened.convert("RGBA")
            without=deepcopy(renderer.scene);without["shots"][0]["layers"][2]["opacity"]=0
            underneath=Renderer(without,self.root).render(frame,finishing=False).convert("RGBA")
            expected=Image.alpha_composite(underneath,foreground).convert("RGB")
            self.assertEqual(actual.tobytes(),expected.tobytes())
            self.assertEqual(actual.getpixel((25+frame,30)),(30,210,65))
            self.assertNotEqual(actual.tobytes(),Renderer(scene_fixture([layers[0],layers[2]]),self.root).render(frame,finishing=False).tobytes())

    def test_legacy_static_png_pixels_remain_identical(self):
        path,_=sequence_fixture(self.root,count=1)
        sequence=layer_sequence(path.relative_to(self.root))
        static={k:v for k,v in sequence.items() if k!="image_sequence"};static["path"]=str(path.parent.relative_to(self.root)/"frame_000000.png")
        a=Renderer(scene_fixture([sequence],frames=1),self.root).render(0)
        b=Renderer(scene_fixture([static],frames=1),self.root).render(0)
        self.assertEqual(a.tobytes(),b.tobytes())

    def test_registered_transfer_rebuilds_coverage_for_actual_new_source_pixels(self):
        path,_=sequence_fixture(self.root)
        value=scene_fixture([layer_sequence(path.relative_to(self.root))])
        first=value["shots"][0];first["end_frame"]=3
        second=deepcopy(first);second.update(id="S2",start_frame=3,end_frame=6);value["shots"].append(second)
        transfer={"outgoing_layer":"foreground","incoming_layer":"foreground","mode":"same_object",
                  "meaning":"One unchanged actor continues across the authored rooms",
                  "outgoing_object":"actor","incoming_object":"actor"}
        value["transitions"]=[{"from":"S1","to":"S2","type":"dissolve","start_frame":1,"cut_frame":3,
                               "end_frame":5,"anchor_transfers":[transfer]}]
        renderer=Renderer(value,self.root);before,after=renderer.scene["shots"];item=renderer.scene["transitions"][0]
        first_source=renderer.transfer(item,transfer,before,after,2)[0]
        next_source=renderer.transfer(item,transfer,before,after,3)[0]
        self.assertEqual(first_source.getpixel((20,30))[3],255)
        self.assertEqual(next_source.getpixel((20,30))[3],0)
        self.assertEqual(len(renderer.transfer_cache),2)


class SequenceExportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.profile=resolved_fixture(self.root)

    def test_native_rgba_export_seeks_exact_sequences_and_binds_every_source(self):
        path,value=sequence_fixture(self.root,fps=15,profile_sha=self.profile["_runtime"]["sha256"])
        layer=layer_sequence(path.relative_to(self.root));layer.pop("id");layer.pop("kind");layer.pop("role")
        plate={"schema":"documentary-native-plate/1","look_profile":"pixel_fixture.json","kind":"image",
               "spec":layer,"fps":30,"start_frame":0,"end_frame":6}
        specification=self.root/"plate.json";save_json(specification,plate)
        # Resolve the analytical profile explicitly; source/clock parity is
        # tested here. A genuine built profile is exercised below as well.
        with patch("export_native_plate.profile_from",return_value=self.profile):result=export_plate(specification,self.root/"plate")
        self.assertEqual(result["status"],"complete")
        self.assertEqual(result["image_sequences"][0]["verified_png_count"],6)
        for source in [path,*[path.parent/row["path"] for row in value["frames"]]]:
            self.assertIn(str(source),result["inputs"]["motion_assets"])
        for frame in (5,0,2,1):
            record=result["frames"][str(frame)]
            with Image.open(self.root/"plate"/record["file"]) as actual,Image.open(path.parent/f"frame_{frame//2:06d}.png") as source:
                self.assertEqual(actual.tobytes(),source.convert("RGBA").tobytes())
                self.assertEqual(actual.getpixel((0,0))[3],0)
            metadata=record["source_metadata"]["native_motion"]["source_metadata"]
            selected=next(row["metadata"]["image_sequence"] for row in metadata.values() if row["layer_id"]=="plate")
            self.assertEqual(selected["selected_index"],frame//2);self.assertEqual(selected["master_frame"],frame)
        invalid=deepcopy(plate);invalid["spec"]["path"]="also.png"
        with self.assertRaisesRegex(ValueError,"exactly one"):validate_spec(invalid)

    def test_serial_parallel_and_decoded_movie_use_the_same_cadence_source_ticks(self):
        profile=deepcopy(self.profile);profile.update(cadence="posterize_12",cadence_phase=0)
        path,_=sequence_fixture(self.root,count=8,fps=30,profile_sha=profile["_runtime"]["sha256"])
        scene=scene_fixture([layer_sequence(path.relative_to(self.root))],frames=8,profile=profile)
        scene_path=self.root/"scene.json";save_json(scene_path,scene)
        serial=render_project(scene_path,self.root/"serial",workers=1,encode_video=True)
        parallel=render_project(scene_path,self.root/"parallel",workers=2)
        expected=[0,0,0,3,3,5,5,5]
        for frame,selected in enumerate(expected):
            a=serial["frames"][str(frame)];b=parallel["frames"][str(frame)]
            self.assertEqual(a["sha256"],b["sha256"])
            self.assertEqual(a["evidence"]["source_metadata"],b["evidence"]["source_metadata"])
            info=next(row["metadata"]["image_sequence"] for row in a["evidence"]["source_metadata"].values() if row["layer_id"]=="foreground")
            self.assertEqual(info["selected_index"],selected)
        decoded=subprocess.run(tool_command(resolve_tool("ffmpeg",required=True),["-hide_banner","-loglevel","error","-nostdin",'-i',serial["encode"]["path"],
            "-map","0:v:0","-vsync","0","-f","rawvideo","-pix_fmt","rgb24","pipe:1"]),capture_output=True,check=True,timeout=30).stdout
        pixels=np.frombuffer(decoded,np.uint8).reshape(8,64,96,3)
        differences=np.abs(pixels[1:].astype(float)-pixels[:-1]).mean(axis=(1,2,3))
        updates=np.array([expected[frame]!=expected[frame-1] for frame in range(1,8)])
        # Lossy H.264 has codec noise; actual source updates must clearly
        # exceed held-picture errors. PNG byte equality is checked above.
        self.assertGreater(float(differences[updates].min()),float(differences[~updates].max())*3+.05)
        self.assertEqual(serial["encode"]["decode"]["decoded_frames"],8)

    def test_portable_export_keeps_original_sequence_bytes_and_rebases_real_sheet_paths(self):
        from build_look_profile import build_profile
        from test_documentary_export import export
        profile_path=self.root/"look/look_profile.json";build_profile(output=profile_path)
        profile_sha=hashlib.sha256(profile_path.read_bytes()).hexdigest()
        manifest,value=sequence_fixture(self.root,profile_sha=profile_sha)
        sheets=[]
        for index in range(4):
            path=self.root/f"sheet-{index}.png";Image.new("RGB",(96,64),(20+index*30,45+index*10,130)).save(path);sheets.append(path.name)
        background={"id":"sheets","kind":"image","role":"background","path":sheets[0],"size":[96,64],"x":48,"y":32,
                    "physical_motion":{"preset":"stopmotion_bg_swap","start_frame":0,"parameters":{"sheets":sheets},
                                       "residual":{"kind":"dramatic_hold","reason":"Inspect the final sheet after its exact swap"}}}
        scene=scene_fixture([background,layer_sequence(manifest.relative_to(self.root),outside="hold")],frames=40)
        scene["look_profile"]="look/look_profile.json"
        original=self.root/"scene.json";save_json(original,scene)
        master=self.root/"master.wav";master.write_bytes(b"portable consumer path fixture")
        artifacts={("ledger","scene"):original,("brand_look","look_profile"):profile_path,("sound","master"):master}
        files={path.relative_to(self.root).as_posix():{"path":path.relative_to(self.root).as_posix(),
                 "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"size_bytes":path.stat().st_size}
               for path in self.root.rglob('*') if path.is_file()}
        project=SimpleNamespace(root=self.root,files=files,artifact=lambda stage,role:artifacts[(stage,role)])
        raw,report=export._portable_scene(project);portable=json.loads(raw)
        self.assertEqual(len(report["image_sequence_sources"]),7)
        self.assertEqual(portable["shots"][0]["layers"][1]["image_sequence"]["manifest"],"original/foreground/sequence.json")
        self.assertEqual(portable["shots"][0]["layers"][0]["physical_motion"]["parameters"]["sheets"],["original/"+path for path in sheets])
        original_manifest=manifest.read_bytes();bundle=self.root/"bundle";bundle.mkdir()
        for relative in files:
            target=bundle/"original"/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(self.root/relative,target)
        (bundle/"scene.portable.json").write_bytes(raw)
        self.assertEqual((bundle/"original/foreground/sequence.json").read_bytes(),original_manifest)
        a=Renderer(scene,self.root);b=Renderer(portable,bundle)
        for frame in (2,37):self.assertEqual(a.render(frame).tobytes(),b.render(frame).tobytes())
        missing=(manifest.parent/value["frames"][-1]["path"]).relative_to(self.root).as_posix();files.pop(missing)
        with self.assertRaisesRegex(ValueError,"unverified"):export._portable_scene(project)


if __name__=="__main__":unittest.main()
