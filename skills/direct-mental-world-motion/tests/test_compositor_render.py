"""Pixel mathematics, transitions and deterministic global-frame sampling."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from compositor.easing import ease, keyframes
from compositor.renderer import (Renderer, SCHEMA, LAYER_DEFAULTS, associated_image, composite,
                                 fingerprint, premultiply, project, scene_assets, unpremultiply,
                                 validate_scene, warp_plane)


def plane(identifier, role, color, opacity=1, **extra):
    return {"id": identifier, "role": role, "kind": "shape", "size": [64, 40],
            "shape": "rectangle", "box": [0, 0, 63, 39], "fill": color,
            "x": 32, "y": 20, "z": 0, "opacity": opacity, **extra}


def scene(two=False, kind="dissolve"):
    shots=[]
    for i, color in enumerate(["#ff0000", "#0000ff"] if two else ["#000000"]):
        shots.append({"id": f"S{i}", "start_frame": i*6 if two else 0, "end_frame": (i+1)*6 if two else 12,
                      "layers": [plane("bg", "background", color), plane("mg", "midground", "#ffffff", 0),
                                 plane("fg", "foreground", "#ffffff", 0), plane("atmo", "atmosphere", "#ffffff", 0)]})
    result={"schema": SCHEMA, "width": 64, "height": 40, "fps": 30, "total_frames": 12,
            "background": "#000000", "seed": 17, "shots": shots, "transitions": [],
            "motion_blur": {"subframes": 3, "shutter": 1}}
    if two:
        result["transitions"]=[{"from": "S0", "to": "S1", "type": kind, "start_frame": 4, "cut_frame": 6, "end_frame": 8, "field": "#000000"}]
    return result


class EasingTests(unittest.TestCase):
    def test_easing_endpoints_symmetry_and_long_tails(self):
        for name in ("linear", "cubic", "quintic", "ease_out_cubic", "hold", [.42, 0, .58, 1]):
            self.assertAlmostEqual(ease(name, 0), 0)
            self.assertAlmostEqual(ease(name, 1), 1)
        for name in ("cubic", "quintic", [.42, 0, .58, 1]):
            for t in (.1, .3, .7): self.assertAlmostEqual(ease(name, t)+ease(name, 1-t), 1, places=9)
        self.assertLess(ease("quintic", .1), ease("cubic", .1))

    def test_unknown_nonfinite_and_invalid_bezier_rejected(self):
        for name in ("spring_guess", [-.1, 0, 1, 1], [0, float("nan"), 1, 1]):
            with self.assertRaises(ValueError): ease(name, .5)
        with self.assertRaises(ValueError): ease("linear", float("inf"))

    def test_independent_keyed_properties_hold_without_reset(self):
        spec={"x": 99, "keyframes": [{"frame": 10, "x": 2}, {"frame": 20, "y": 8}, {"frame": 30, "x": 6}]}
        self.assertEqual(keyframes(spec, 0, {"x": 0, "y": 0}), {"x": 2., "y": 8.})
        self.assertEqual(keyframes(spec, 20, {"x": 0, "y": 0}), {"x": 4., "y": 8.})
        self.assertEqual(keyframes(spec, 100, {"x": 0, "y": 0}), {"x": 6., "y": 8.})


class AlphaTests(unittest.TestCase):
    def test_invisible_rgb_never_contaminates_alpha_edges(self):
        pixels=np.zeros((8,8,4),np.uint8); pixels[:,:,:3]=[255,0,255];pixels[2:6,2:6]=[255,255,255,255]
        a=premultiply(Image.fromarray(pixels,"RGBA"))
        self.assertTrue(np.all(a[a[...,3]==0,:3]==0))
        t={**LAYER_DEFAULTS,"x":8.3,"y":8.6,"rotation":17,"scale":1.3}
        result,x,y=warp_plane(a,t,(16,16))
        edges=result[(result[...,3]>0)&(result[...,3]<1)]
        self.assertGreater(len(edges),0)
        np.testing.assert_allclose(edges[:,:3],np.repeat(edges[:,3:4],3,axis=1),atol=1/255)

    def test_sourceover_and_blend_equations(self):
        d=premultiply(Image.new("RGBA",(1,1),(0,0,255,128)))
        s=premultiply(Image.new("RGBA",(1,1),(255,0,0,128)))
        a=128/255
        np.testing.assert_allclose(composite(d,s)[0,0],[a,0,a*(1-a),a+a*(1-a)],atol=1e-7)
        red=premultiply(Image.new("RGBA",(1,1),(255,0,0,255)))
        blue=premultiply(Image.new("RGBA",(1,1),(0,0,255,255)))
        np.testing.assert_allclose(composite(blue,red,"multiply")[0,0],[0,0,0,1])
        np.testing.assert_allclose(composite(blue,red,"screen")[0,0],[1,0,1,1])
        np.testing.assert_allclose(composite(blue,red,"add")[0,0],[1,0,1,1])

    def test_associated_sampler_quantization_and_subpixel_shift(self):
        a=premultiply(Image.new("RGBA",(5,5),(202,101,30,147)))
        im=associated_image(a)
        np.testing.assert_allclose(np.asarray(im)/255,a,atol=.5/255+1e-7)
        t={**LAYER_DEFAULTS,"x":8,"y":8,"rotation":13}
        b1,x1,y1=warp_plane(a,t,(16,16));t["x"]+=.4
        b2,x2,y2=warp_plane(a,t,(16,16))
        canvases=[]
        for b,x,y in ((b1,x1,y1),(b2,x2,y2)):
            canvas=np.zeros((16,16,4));canvas[y:y+b.shape[0],x:x+b.shape[1]]=b;canvases.append(canvas)
        self.assertGreater(np.abs(canvases[0]-canvases[1]).sum(),.1)

    def test_translucent_scene_composites_over_black(self):
        s=scene();s["background"]="#00000000"
        s["shots"][0]["layers"][0]["fill"]="#ff000080"
        r=Renderer(s,".",subframes=1)
        self.assertEqual(r.render(0,finishing=False).getpixel((20,20)),(128,0,0))


class RendererTests(unittest.TestCase):
    def test_perspective_parallax_speed_ratios(self):
        moves=[]
        for z in (1800,0,-600):
            layer={"x":32,"y":20,"z":z}
            a=project(layer,{"x":0},0,64,40);b=project(layer,{"x":10},0,64,40)
            moves.append(a["x"]-b["x"])
        np.testing.assert_allclose(moves,[4,10,20])

    def test_temporal_blur_equals_three_analytical_exposures(self):
        s=scene(); fg=s["shots"][0]["layers"][2]
        fg.update({"size":[4,20],"box":[0,0,3,19],"opacity":1,"y":20,"easing":"linear",
                   "keyframes":[{"frame":0,"x":5},{"frame":11,"x":60}]})
        r=Renderer(s,".")
        expected=sum(r.instantaneous(t) for t in r.sample_times(5))/3
        pixels=np.asarray(r.render(5,finishing=False))/255
        np.testing.assert_allclose(pixels,expected[...,:3],atol=.5/255+1e-7)
        sharp=Renderer(s,".",subframes=1).render(5,finishing=False)
        self.assertNotEqual(sharp.tobytes(),r.render(5,finishing=False).tobytes())

    def test_motion_is_independent_of_frame_order_and_cache(self):
        s=scene();s["shots"][0]["layers"][2].update({"opacity":1,"size":[12,12],"box":[0,0,11,11],"fill":"#d6a15f","keyframes":[{"frame":0,"x":12},{"frame":11,"x":52}]})
        first=Renderer(s,".");hashes={i:hashlib.sha256(first.render(i).tobytes()).hexdigest() for i in (0,5,11)}
        second=Renderer(s,".")
        for i in (11,5,0,5):self.assertEqual(hashlib.sha256(second.render(i).tobytes()).hexdigest(),hashes[i])
        self.assertEqual(len(set(hashes.values())),3)
        # Fixed raw pixels, not PNG compression or platform metadata.
        self.assertEqual(hashes, GOLDEN_HASHES)

    def test_numeric_grade_guard_rejects_excessive_drift(self):
        s=scene();s["brand_colors"]=["#d6a15f","#192c35"]
        self.assertTrue(Renderer(s,".").brand_grade_report["passed"])
        s["finishing"]={"grade":{"lift":[.5,.5,.5]}}
        with self.assertRaisesRegex(ValueError,"DeltaE76"):Renderer(s,".")

    def test_surface_material_preserves_alpha_and_hue_direction(self):
        s=scene();layer=s["shots"][0]["layers"][2]
        layer.update({"opacity":1,"size":[40,30],"box":[5,5,34,24],"fill":"#a0502880","surface_texture":{"kind":"paper","seed":7,"options":{"strength":.1}}})
        r=Renderer(s,"."); packed=r.source(layer,0); a=np.asarray(packed)
        self.assertEqual(set(np.unique(a[...,3])),{0,128})
        self.assertTrue(np.all(a[a[...,3]==0,:3]==0))
        visible=a[a[...,3]>0,:3].astype(float)
        self.assertLess(np.abs(visible[:,0]-visible[:,1]*2).max(),3)

    def test_rejects_nonfinite_invalid_depth_missing_roles_and_unknown_blend(self):
        cases=[]
        a=scene();a["shots"][0]["layers"].pop();cases.append(a)
        a=scene();a["shots"][0]["layers"][0]["z"]=-1200;cases.append(a)
        a=scene();a["shots"][0]["layers"][0]["scale"]=False;cases.append(a)
        a=scene();a["shots"][0]["layers"][0]["blend_mode"]="overlay_guess";cases.append(a)
        a=scene();a["shots"][0]["camera"]={"x":float("nan")};cases.append(a)
        a=scene();a["shots"][0]["layers"][0]["keyframes"]=[{"frame":1,"x":2},{"frame":1,"x":4}];cases.append(a)
        for case in cases:
            with self.subTest(case=case),self.assertRaises(ValueError):Renderer(case,".")

    def test_input_asset_hashes_change_and_svg_is_not_a_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);Image.new("RGB",(4,4),"red").save(root/"image.png");(root/"font.ttf").write_bytes(b"font fixture")
            s=scene();s["shots"][0]["layers"][0].update({"kind":"image","path":"image.png"})
            s["shots"][0]["layers"][1].update({"kind":"component","component":"map_route","path":"M0 0 L100 100","font":"font.ttf"})
            self.assertEqual([p.name for p in scene_assets(s,root)],["font.ttf","image.png"])
            a,_=fingerprint(s,root,1,3);(root/"font.ttf").write_bytes(b"edited font fixture");b,_=fingerprint(s,root,1,3)
            self.assertNotEqual(a,b)
            layer=s["shots"][0]["layers"][1]
            layer["fontpath"]=layer.pop("font")
            self.assertIn(root/"font.ttf",scene_assets(s,root))
            s["shots"][0]["layers"][0]["path"]="https://example.org/image.png"
            with self.assertRaisesRegex(ValueError,"Remote assets"):scene_assets(s,root)


class TransitionTests(unittest.TestCase):
    def test_dissolve_has_two_live_shots_at_midpoint(self):
        r=Renderer(scene(True,"dissolve"),".",subframes=1)
        np.testing.assert_allclose(r.instantaneous(6)[20,20],[.5,0,.5,1])
        np.testing.assert_allclose(r.instantaneous(4)[20,20],[1,0,0,1])
        np.testing.assert_allclose(r.instantaneous(8)[20,20],[0,0,1,1])

    def test_fade_iris_close_through_field_at_declared_asymmetric_cut(self):
        for kind in ("fade","iris"):
            s=scene(True,kind);s["transitions"][0].update({"start_frame":3,"end_frame":7,"field":"#00ff0080"})
            r=Renderer(s,".",subframes=1);middle=r.instantaneous(6)
            np.testing.assert_allclose(middle,np.broadcast_to([0,128/255,0,128/255],middle.shape),atol=1e-7)

    def test_wipe_replaces_directionally(self):
        for direction in ("left","right","up","down"):
            s=scene(True,"wipe");s["transitions"][0]["direction"]=direction
            a=Renderer(s,".",subframes=1).instantaneous(6)
            if direction=="right": p,q=(20,5),(20,58)
            elif direction=="left":p,q=(20,58),(20,5)
            elif direction=="down":p,q=(5,30),(35,30)
            else:p,q=(35,30),(5,30)
            np.testing.assert_allclose(a[p],[0,0,1,1]);np.testing.assert_allclose(a[q],[1,0,0,1])

    def test_match_cut_is_instantaneous_and_temporal_samples_do_not_smear(self):
        s=scene(True,"foreground_match_cut");s["transitions"][0].update({"start_frame":6,"end_frame":6})
        r=Renderer(s,".")
        self.assertEqual(r.render(5,finishing=False).getpixel((20,20)),(255,0,0))
        self.assertEqual(r.render(6,finishing=False).getpixel((20,20)),(0,0,255))
        self.assertGreaterEqual(min(r.sample_times(6)),6)

    def test_passing_uses_incoming_geometry_and_composites_it_once(self):
        s=scene(True,"passing");s["transitions"][0]["passing_layer"]="pass"
        owner=plane("pass","foreground","#ffffff80",size=[8,48],box=[0,0,7,47],easing="linear",
                    keyframes=[{"frame":4,"x":-4},{"frame":8,"x":68}])
        s["shots"][1]["layers"].append(owner)
        r=Renderer(s,".",subframes=1);a=r.instantaneous(6)
        np.testing.assert_allclose(a[20,4],[0,0,1,1]);np.testing.assert_allclose(a[20,60],[1,0,0,1])
        np.testing.assert_allclose(a[20,32],[128/255,128/255,1,1],atol=1/255)
        s["transitions"][0]["passing_layer"]="foreign"
        with self.assertRaisesRegex(ValueError,"incoming-owned"):Renderer(s,".")


# Frame 5 includes the ordinary-plane exposure guard: the requested 1-frame
# shutter spans 9.04583 native pixels and is bounded to 3.78960 pixels.
GOLDEN_HASHES = {0: "b32f79447c73b96ca2ec2294c5b140bd98564edb2a731958668cd93f965c630a",
                 5: "3ac04b49c68a6d65b75a5ea02af8ce51d4ed4d17a50421f8f61b7b512ea4efd3",
                 11: "1de9c315f2477928bd42e129a1ac6a847911cec897ddc05b4f4caeb8a87f1bac"}

if __name__ == "__main__":
    unittest.main()
