import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
from word_clock import WordClock, crossing, seeded, bind_scene
from compositor import word_motion as m
from plan_timing import build_plan, estimated_duration

WORDS = [dict(text="It",start=.1,end=.3),dict(text="moves",start=.45,end=.9),
         dict(text="it.",start=1.2,end=1.5)]


class SpeechTests(unittest.TestCase):
    def test_cue(self):
        clock = WordClock(WORDS, 25)
        self.assertEqual(clock.cue("it"), 3)
        self.assertEqual(clock.cue("IT#2"), 30)
        self.assertEqual(clock.ends_on("it#2", 9), 21)
        self.assertEqual(clock.reveal("it#2"), 28)
        self.assertEqual(clock.counter_end("it#2"), 37)
        self.assertEqual(crossing([2, 4, 8], 6), 2)
        with self.assertRaises(ValueError):
            clock.cue("it#3")

    def test_silence(self):
        clock = WordClock(WORDS, 30)
        self.assertEqual(clock.snap(7), 9)
        self.assertEqual(clock.snap(51), 51)
        self.assertEqual(clock.snap(32), 32)
        brief = WordClock([WORDS[0], {**WORDS[1], "start":.449}], 30)
        self.assertEqual(brief.snap(7), 7)
        plan = build_plan(estimated_duration(2.4))
        adjusted = clock.retime(plan)
        self.assertEqual(adjusted["shots"][1]["start_frame"], 35)
        self.assertEqual(adjusted["equation"], plan["equation"])
        self.assertEqual(sum(s["frames"] for s in adjusted["shots"]), 72)

    def test_bind(self):
        scene = {"word_alignment":WORDS, "shots":[{"id":"A","layers":[
            {"keyframes":[{"word_sync":{"lands_on":"it"}}]}]}]}
        pose = bind_scene(scene)["shots"][0]["layers"][0]["keyframes"][0]
        self.assertEqual(pose, {"frame":3})
        self.assertEqual(seeded("B",1).random(), seeded("B",1).random())

    def test_verbs(self):
        image = Image.new("RGBA", (8,8), "blue")
        self.assertEqual(m.blur_in(image,1,4).getpixel((3,3)), (0,0,255,255))
        self.assertGreater(m.pop(.8), 1)
        trail = m.travel(image, (32,8), lambda f:(f*16,0),1)
        self.assertGreater(trail.getbbox()[2]-trail.getbbox()[0],8)
        self.assertEqual(m.type_on("word", 2, 2), "wo")
        self.assertEqual(m.count_to("A",1,70,1), (70,0))
        self.assertEqual(m.stagger(5,3,6),23)
        self.assertEqual(m.recolour(image,"red",1).getpixel((0,0)),(255,0,0,255))
        self.assertEqual(m.draw_path(image,[(0,0),(4,4)],1,"red",1).getpixel((4,4)),(255,0,0,255))
        self.assertEqual(m.cursor((0,0),(5,5),2,8,10), (5,5))

    @unittest.skipUnless(shutil.which("node"), "Tier A runtime unavailable")
    def test_other_tier(self):
        js = 'import {wordClock} from "' + (SCRIPTS/"word_clock.mjs").as_uri() + '";'
        js += "const c=wordClock("+json.dumps(WORDS)+",30);"
        js += 'console.log([c.cue("it#2"),c.ends_on("it#2",4),c.reveal("it#2"),c.snap(7)].join(","));'
        self.assertEqual(subprocess.check_output(["node","--input-type=module","-e", js], text=True).strip(),"36,32,34,9")


if __name__ == "__main__":
    unittest.main()
