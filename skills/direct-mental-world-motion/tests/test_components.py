"""Pixel and contract regressions for exact type and information planes."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

SCRIPTS=Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0,str(SCRIPTS))
from compositor.typography import render_type, clusters
from compositor.components import render_component,parse_svg_path,partial_route,route_paths,number_text

ASSETS=SCRIPTS/"compositor/examples"
FONT="assets/DejaVuSans.ttf"


def typed(**changes):
    value={"size":[640,180],"font":FONT,"font_size":40,"text":"A measured change","padding":20,"color":"#efe3d0","vertical_align":"middle"}
    value.update(changes);return value


def render(spec,frame=0):
    return render_type(spec,frame=frame,fps=30,asset_root=ASSETS)


class TypographyTests(unittest.TestCase):
    def test_exact_font_required_and_corrupt_font_rejected(self):
        for path in (None,"assets/not-present.ttf"):
            with self.assertRaises(ValueError):render(typed(font=path))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"broken.ttf";path.write_text("not a font")
            with self.assertRaises(ValueError):render(typed(font=str(path)))

    def test_exact_word_timing_and_visible_pixels(self):
        words=[{"text":"A","start_frame":10,"end_frame":14},{"text":"measured","start_frame":14,"end_frame":22},{"text":"change","start_frame":22,"end_frame":30}]
        spec=typed(words=words,highlight={"style":"block","color":"#d6a15f","text_color":"#192c35"})
        before,at,after=render(spec,9),render(spec,10),render(spec,14)
        self.assertNotEqual(before.tobytes(),at.tobytes())
        self.assertTrue(at.info["words"][0]["highlighted"])
        self.assertFalse(after.info["words"][0]["highlighted"])
        self.assertTrue(after.info["words"][1]["highlighted"])
        self.assertEqual([w["text"] for w in after.info["words"]],[w["text"] for w in words])

    def test_word_mismatch_overlap_and_noninteger_times_rejected(self):
        good=[{"text":"A","start_frame":1,"end_frame":3},{"text":"measured","start_frame":3,"end_frame":7},{"text":"change","start_frame":7,"end_frame":10}]
        for field,value in (("text","inferred"),("start_frame",2.5),("end_frame",5)):
            rows=[dict(row) for row in good];rows[0][field]=value
            with self.assertRaises(ValueError):render(typed(words=rows))

    def test_reveal_words_keeps_global_clock(self):
        spec=typed(text="One",words=[{"text":"One","start_frame":50,"end_frame":60}],reveal_words=True)
        self.assertIsNone(render(spec,49).getbbox())
        self.assertIsNotNone(render(spec,50).getbbox())
        self.assertIsNotNone(render(spec,70).getbbox())
        with self.assertRaises(ValueError):render(typed(reveal_words=True))

    def test_wrapping_and_tracking_are_measured(self):
        a=render(typed(text="TRACK",tracking=0));b=render(typed(text="TRACK",tracking=4))
        self.assertGreater(b.info["words"][0]["box"][2],a.info["words"][0]["box"][2])
        wrapped=render(typed(size=[260,220],text="Measured work moves",font_size=32))
        self.assertGreater(wrapped.info["line_count"],1)
        self.assertEqual(clusters("a\u0301b"),["a\u0301","b"])

    def test_overflow_is_an_error_not_clipped_copy(self):
        for spec in (typed(size=[60,180]),typed(size=[640,30]),typed(size=[200,220],wrap=False),typed(size=[640,180],padding=400)):
            with self.assertRaises(ValueError):render(spec)

    def test_highlight_styles_preserve_transparency_and_timing(self):
        spec=typed(text="Signal",words=[{"text":"Signal","start_frame":5,"end_frame":20}],align="center")
        images=[]
        for style in ("block","underline","scale"):
            image=render(dict(spec,highlight={"style":style,"color":"#ffd074"}),5)
            self.assertEqual(image.mode,"RGBA");self.assertEqual(image.getpixel((0,0))[3],0)
            images.append(image.tobytes())
        self.assertEqual(len(set(images)),3)

    def test_determinism_and_font_record(self):
        a=render(typed(tracking=1.25));b=render(typed(tracking=1.25))
        self.assertEqual(a.tobytes(),b.tobytes())
        self.assertTrue(a.info["font_path"].endswith("DejaVuSans.ttf"))
        self.assertAlmostEqual(a.info["read_hold_seconds"],1.15)


class ComponentTests(unittest.TestCase):
    def base(self,kind,**changes):
        spec={"component":kind,"size":[700,400],"font":FONT,"font_size":36,"padding":24,"start_frame":10,"end_frame":31}
        spec.update(changes);return spec

    def picture(self,spec,frame=30):
        return render_component(spec,frame=frame,fps=30,seed=18,asset_root=ASSETS)

    def test_all_nine_components_have_distinct_real_pixels(self):
        specs=[self.base("document_callout",text="A shared record",title="WORKSHOP NOTE",source="Fictional example"),
               self.base("newspaper_headline",text="The line moves",masthead="NORTHLINE JOURNAL",deck="A fictional workshop study",date="DEMO EDITION"),
               self.base("quote_card",text="Every step needs an owner.",attribution="Fictional case study"),
               self.base("map_route",path="M 0 100 C 30 0 70 200 100 0",title="Fictional route"),
               self.base("counter",**{"from":0,"to":1200,"label":"Orders"}),
               self.base("timeline_bar",events=[{"label":"Start","position":0},{"label":"Change","position":.5},{"label":"Finish","position":1}]),
               self.base("comparison_split",left={"label":"Before","value":7},right={"label":"After","value":1},units=" steps"),
               self.base("lower_third",text="Northline",subtitle="Fictional workshop"),
               self.base("data_chart",data=[{"label":"A","value":10},{"label":"B","value":25},{"label":"C","value":16}],title="Illustrative units")]
        digests=[]
        for spec in specs:
            image=self.picture(spec);self.assertEqual(image.mode,"RGBA");self.assertGreater(np.std(np.asarray(image)[...,:3]),5)
            self.assertEqual(image.info["component"],spec["component"])
            digests.append(hashlib.sha256(image.tobytes()).hexdigest())
        self.assertEqual(len(set(digests)),9)

    def test_counter_exact_endpoint_and_rounding(self):
        spec=self.base("counter",**{"from":0,"to":1234.56,"decimals":2,"prefix":"$"})
        first=self.picture(spec,10);last=self.picture(spec,30);after=self.picture(spec,99)
        self.assertEqual(first.info["display_text"],"$0.00")
        self.assertEqual(last.info["display_text"],"$1,234.56")
        self.assertEqual(last.tobytes(),after.tobytes())
        self.assertEqual(number_text(2.345,{"decimals":2}),"2.35")

    def test_global_component_clock_is_deterministic_out_of_order(self):
        spec=self.base("map_route",points=[[0,0],[50,20],[100,0]])
        middle=self.picture(spec,20);self.picture(spec,29)
        self.assertEqual(middle.tobytes(),self.picture(spec,20).tobytes())
        self.assertNotEqual(middle.tobytes(),self.picture(spec,30).tobytes())

    def test_svg_curves_relative_commands_and_closure(self):
        paths=parse_svg_path("m 10 10 h 20 v 20 q 10 10 20 0 c 10 -10 20 -10 30 0 z")
        self.assertEqual(paths[0][0],(10,10));self.assertEqual(paths[0][-1],(10,10))
        self.assertGreater(len(paths[0]),60)
        for invalid in ("M0 0 A 20 20 0 0 0 30 30","L0 0","M0 0 L1","M0 0 @L20 20","M0 0"):
            with self.assertRaises(ValueError):parse_svg_path(invalid)

    def test_disconnected_routes_never_get_a_connector(self):
        paths=parse_svg_path("M0 0 L10 0 M100 0 L110 0")
        visible=partial_route(paths,.75)
        self.assertEqual(visible,[[(0,0),(10,0)],[(100,0),(105,0)]])
        self.assertEqual(partial_route(paths,0),[])

    def test_geojson_flips_north_and_maps_supplied_coordinates(self):
        spec={"geojson":{"type":"LineString","coordinates":[[0,0],[10,10]]}}
        paths,source=route_paths(spec,(0,0,100,100))
        self.assertEqual(source,"geojson");self.assertEqual(paths,[[(0,100),(100,0)]])
        with self.assertRaises(ValueError):route_paths({"geojson":{"type":"Polygon","coordinates":[]}},(0,0,100,100))

    def test_bad_chart_values_and_crop_scale_rejected(self):
        for values in ({"data":[{"label":"A","value":-1}]},{"data":[{"label":"A","value":3}],"max":2}):
            with self.assertRaises(ValueError):self.picture(self.base("data_chart",**values))

    def test_component_overflow_preserves_long_copy_by_refusal(self):
        with self.assertRaises(ValueError):self.picture(self.base("lower_third",size=[200,80],text="This long content must be recomposed"))
        with self.assertRaises(ValueError):self.picture(self.base("counter",font="missing.ttf"))
        with self.assertRaises(ValueError):self.picture(self.base("counter",end_frame=10))


if __name__=="__main__":unittest.main()
