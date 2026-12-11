from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from PIL import Image, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"skills/direct-mental-world-motion/scripts"))
from caption_craft import parse, schedule, paint, argument, correct, default_budget, check_copy, inventory
from build_look_profile import build_profile
from look_profile import validate_profile
from compositor.typography import render_type

FONT = ROOT/"assets/fonts/Lato-Regular.ttf"
TEXT = "== A\n@bottom The *bus* / stops here.\n== B\nDoors *open* here @top"
WORDS = [dict(text=w,start=i*.4,end=i*.4+.3) for i,w in enumerate("The bus stops here Doors open here".split())]


class CaptionTests(unittest.TestCase):
    def test_authoring(self):
        blocks = parse(TEXT)
        self.assertEqual(argument(blocks,"Bus open"),"bus open")
        self.assertEqual(blocks[0]["rendered_lines"],2)
        self.assertEqual(blocks[1]["shot"],"B")
        with self.assertRaises(ValueError):
            argument(blocks,"bus closes")
        for bad in ("one", "two *bad* *marks*", "one / two / three", "a b c d e f g h","*unclosed mark"):
            with self.assertRaises(ValueError):
                parse("== A\n"+bad)

    def test_hold(self):
        blocks = parse(TEXT)
        entries = schedule(blocks,WORDS,25,"shorts")
        self.assertEqual(entries[0]["end"]-entries[0]["cues"][-1],20)
        self.assertEqual(entries[0]["reveals"][1],8)
        with self.assertRaises(ValueError):
            schedule(blocks,WORDS,25,"shorts",total_frames=72)
        with self.assertRaises(ValueError):
            schedule(blocks,WORDS,25,"presenter",heroes=[1])
        with self.assertRaises(ValueError):
            schedule(blocks,WORDS,25,"presenter",heroes=[1,3,5])
        entries = schedule(blocks,WORDS,25,"presenter",heroes=[6],total_frames=83)
        self.assertTrue(entries[-1]["hero"])
        self.assertEqual(len(entries),7)

    def test_fixes(self):
        fixes = [{"index":1,"from":"bus","to":"car"}]
        result = correct(WORDS,fixes)
        self.assertEqual(result[1]["start"],WORDS[1]["start"])
        self.assertEqual(WORDS[1]["text"],"bus")
        with self.assertRaises(ValueError):
            correct(result,fixes)

    def test_real_width(self):
        font = ImageFont.truetype(str(FONT),44)
        b = default_budget()
        check_copy("iii","title",font,50,b)
        with self.assertRaises(ValueError):
            check_copy("WWW","title",font,50,b)
        b["width_factors"][font.getname()[0]] = 3
        with self.assertRaises(ValueError):
            check_copy("iii","title",font,50,b)
        with self.assertRaises(ValueError):
            render_type({"font":str(FONT),"font_size":20,"size":[400,180],
                         "text":"word\nnext","_copy_budget":b,"copy_kind":"label"},
                        frame=0,fps=24,asset_root=ROOT)

    def test_profile_and_pixels(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"look_profile.json"
            profile = build_profile(kit={"name":"Line","copy_budget":default_budget(),
                                         "speech_wps":[2,3]},output=path)
            self.assertTrue(validate_profile(profile,path.parent)["passed"])
            bad = deepcopy(profile)
            bad["copy_budget"]["characters"]["median"]=120
            self.assertFalse(validate_profile(bad,path.parent)["passed"])
            entries = schedule(parse(TEXT),WORDS,25,"shorts")
            image = Image.new("RGB",(540,960),profile["palette"]["base"])
            self.assertEqual(image.tobytes(),paint(image,entries,4,profile,d,"documentary").tobytes())
            one = paint(image,entries,9,profile,d,"shorts")
            two = paint(image,entries,15,profile,d,"shorts")
            self.assertNotEqual(one.tobytes(),two.tobytes())
            self.assertTrue(inventory([{"font":"display","text":"Line","kind":"title",
                                        "width":420,"px":40}],profile,d))


if __name__ == "__main__":
    unittest.main()
