"""Real CFR video, room noise and independently timed tones. No optional detector needed."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "skills/direct-mental-world-motion/scripts"))
from presenter import edit, graphics, media, verify
from presenter.lint_overlays import lint, read_plan, write_plan


def fixture():
    pcm = np.random.default_rng(88).normal(0,.00025,media.RATE*4)
    words, clips = [], []
    for i,start in enumerate((.4,2.4)):
        a = round(start*media.RATE)
        pcm[a:a+48000] += .25*np.sin(np.arange(48000)*np.pi/61)
        words.append({"word":["Close","Listen"][i],"start":start-.02,"end":start+1.03})
        clips.append(dict(id=str(i),sentence=words[i]["word"],role="hook" if not i else "close",
                          start=start-.2,end=start+1.25))
    return pcm,words,clips


class Presenter(unittest.TestCase):
    def test_energy_and_presets(self):
        pcm,words,clips = fixture()
        curve = media.levels(pcm)
        self.assertEqual(len(curve),4000)
        gate = media.gate(curve,words)
        self.assertAlmostEqual(gate["gate_db"]-gate["noise_floor_db"],8)
        self.assertTrue(-73 < gate["noise_floor_db"] < -70)
        self.assertAlmostEqual(media.gate(media.levels(pcm*2),words)["gate_db"]-gate["gate_db"],6.02,1)
        times = [edit.plan(curve,words,clips,30,k) for k in edit.PRESETS]
        self.assertEqual(times[0]["edits"][0]["source"],11)
        self.assertEqual(times[0]["edits"][0]["out"],44)
        lengths = [t["edits"][-1]["stop"] for t in times]
        self.assertEqual(len(set(lengths)),4)
        self.assertEqual(sorted(lengths),lengths)
        self.assertTrue(all(type(x["out"])==type(x["source"])==int for t in times for x in t["edits"]))
        # A quiet 43 ms shoulder sits below the hard gate and above the soft one.
        curve[357:400] = gate["gate_db"]-2
        self.assertLess(edit.plan(curve,words,clips,30,"tight")["edits"][0]["source"],11)

    def test_fade_guard_retake_and_shift(self):
        faded = edit.fade(np.ones(2048))
        self.assertTrue(faded[0]==faded[-1]==0 and faded[143]==faded[-144]==1)
        self.assertTrue(0 < faded[142] < 1)
        for change in [{"speed":1.1},{"children":[{"speed_ramp":[1,2]}]}]:
            with self.assertRaises(ValueError):
                edit.speed_guard(change)
        pcm,words,clips = fixture()
        old,new = [edit.plan(media.levels(pcm),words,clips,30,k) for k in ("tight","documentary")]
        cue = edit.shift(82,old)
        shifted = edit.retime([dict(start=cue,end=cue+2,copy="Keep")],old,new)[0]
        self.assertEqual(shifted,dict(start=edit.shift(82,new),end=edit.shift(84,new,end=True),copy="Keep"))
        with self.assertRaises(ValueError):
            edit.shift(57,old)
        clips[1]["sentence"] = clips[0]["sentence"]
        self.assertEqual(edit.select_takes(clips)["roles"],{"1":"close"})
        clips[1]["mic_test"] = True
        self.assertEqual(edit.select_takes(clips)["roles"],{"0":"hook"})
        self.assertEqual(edit.owner({"start":1.5,"end":2.6},clips),"1")

    def test_flags_and_protected_word(self):
        pcm,words,clips = fixture()
        words[0]["word"]="um"
        with tempfile.TemporaryDirectory() as folder:
            flags = edit.scan(pcm,words,folder)
            self.assertEqual(len(flags),1)
            self.assertTrue((Path(folder)/flags[0]["excerpt"]).exists())
            with self.assertRaises(ValueError):
                edit.approve_removals(flags,{},words,30)
            decisions = {flags[0]["excerpt"]:dict(action="remove",reason="Reviewed discard")}
            self.assertEqual(edit.approve_removals(flags,decisions,words,30)["word_indices"],[0])
            words.append(dict(start=1.431,end=1.58,word="protected"))
            with self.assertRaises(ValueError):
                edit.approve_removals(flags,decisions,words,30)

    def test_render_and_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            pcm,words,clips = fixture()
            src = out/"take.mkv"
            media.wav(out/"test.wav",pcm)
            subprocess.run(media.FF+["-f","lavfi","-i","color=c=gray:s=320x180:r=30:d=4",
                "-i",str(out/"test.wav"),"-c:v","ffv1","-c:a","pcm_s16le",str(src)],check=True)
            info = media.index_clip(src,out/"bin",words,"Checker for clipped speech")
            self.assertTrue(media.index_clip(src,out/"bin",words,"Same")["exact_duplicate"])
            self.assertTrue((out/"bin"/info["sha256"]/"contact.jpg").is_file())
            t = edit.plan(media.levels(media.audio(src)),words,clips,30)
            master = out/"cut.mp4"
            edit.render(src,t,master)
            palette = json.loads((ROOT/"examples/documentary-demo/brands/voltcrate/brand_kit.json").read_text())["palette"]
            geom = verify.measure(master,out,points=[(250,30),(250,66),(250,108),(250,128)],
                                palette=palette,font=ROOT/"assets/fonts/DMMono_400Regular.ttf")
            ref = media.frames(master,[0])[0]
            review = verify.verify(src,master,t,geom,words[-1]["end"],out,open_reference=ref)
            self.assertEqual(len(review["checks"]),6)
            self.assertTrue(review["pass"],review)
            bad = verify.verify(src,master,t,geom,words[-1]["end"]+.06,out)
            self.assertFalse(bad["checks"]["last_word"]["pass"])
            self.assertFalse(bad["checks"]["eyes"]["pass"])
            total = t["edits"][-1]["stop"]
            switch = t["edits"][1]["offset"]
            rows,clock = [],[]
            for i,(a,b) in enumerate([(0,switch),(switch,total)]):
                word = words[i]["word"]
                clock.append(dict(word=word,start=a,end=b))
                rows.append(dict(first=i,beat_word=i,last=i,beat=a,start=a,end=b,first_word=word,
                    last_word=word,first_frame=a,last_frame=b,job="cta" if i else "proof",clock="still",
                    claim="drawn",object=word,label=word,turn="New idea",mode="presenter" if i else "visual",
                    evidence="no search needed",mechanism="Reveal",sound="Tone",approved="Test fixture"))
            kwargs = dict(words=clock,fps=30,length=total,layout="wide",cta_from=switch)
            plan = out/"visual-plan.md"
            write_plan(plan,rows)
            self.assertEqual(read_plan(plan),rows)
            self.assertTrue(lint(rows,**kwargs)["pass"])
            look = dict(palette=palette,motion={"speed":1,"easing":"ease_out_cubic","transition_seconds":.2})
            def layer(im, row, i, phase):
                ImageDraw.Draw(im).rectangle((2,1,40,32),fill=palette["ink"])
            final = graphics.compose(master,out,geom,plan,kwargs,look,layer)
            self.assertTrue(graphics.untouched(master,out/"graphics.mkv",final)["pass"])
            rows[0].pop("approved")
            write_plan(plan,rows)
            with self.assertRaises(ValueError):
                graphics.compose(master,out,geom,plan,kwargs,look,layer)
            hold = out/"hold.mp4"
            verify.gaze_hold(master,hold,2,5)
            np.testing.assert_array_equal(media.audio(master),media.audio(hold))


if __name__ == "__main__":
    unittest.main()
