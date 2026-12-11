from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/direct-mental-world-motion/scripts"))
from motion_qa import audit, coverage, detect_speech, inspect_movie, preflight
from see_measure import draw, guides


def plan():
    words = [{"text":str(i),"start":i*.4,"end":i*.4+.3} for i in range(12)]
    return {"mode":"documentary","words":words,"duration":4.8,"fps":10,"width":160,"height":90,
            "boundaries":[{"frame":24,"reason":"Match the state change during continuous speech"}],
            "type":[{"role":"caption","px":5}],"captions":[{"text":"Draw a *line*"}],
            "speech":[[w["start"],w["end"]] for w in words],"tracks":{"dot":[[f,f+10,20] for f in range(48)]}}


class MotionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def movie(self,*,hold=0,blank=False,jump=False):
        p = plan()
        frames = []
        for f in range(48):
            x = 10+max(0,f-hold)
            if jump and f==14:
                x = 100
            p["tracks"]["dot"][f][1] = x
            a = np.zeros((90,160),dtype=np.uint8)
            if not blank or f not in (23,24):
                a[10:30,x:x+20] = 230
            frames.append(a.tobytes())
        path = self.root/"test.mkv"
        subprocess.run(["ffmpeg","-loglevel","error","-y","-f","rawvideo","-pix_fmt","gray","-r","10",
                        "-s","160x90","-i","-","-c:v","ffv1","-threads","1",str(path)],
                       input=b"".join(frames),check=True)
        return path, p

    def test_living_hold_and_stills(self):
        video,p = self.movie()
        result = audit(video,p,self.root)
        self.assertTrue(result["passed"],result)
        self.assertEqual(len(result["stills"]),3)
        self.assertTrue((self.root/"guides-000024.png").is_file())
        self.assertFalse(audit(video,{**p,"tracks":{}},self.root)["passed"])

    def test_limits(self):
        for mode,hold in [("shorts",12),("documentary",40),("brand",25)]:
            for extra in [-1,0]:
                video,p = self.movie(hold=hold+extra)
                result = inspect_movie(video,{**p,"mode":mode})
                self.assertEqual(result["passed"],extra<0,result)

    def test_bare_and_jumps(self):
        self.assertFalse(inspect_movie(*self.movie(blank=True))["passed"])
        self.assertTrue(inspect_movie(*self.movie(jump=True))["jumps"])

    def test_plan(self):
        p = plan()
        self.assertTrue(preflight(p)["passed"])
        p["type"][0]["px"]=2
        self.assertFalse(preflight(p)["passed"])
        p = plan()
        p["speech"] = [[0.,4.8]]
        self.assertFalse(preflight(p)["passed"])
        self.assertAlmostEqual(coverage(p["words"],p["speech"]),.75)
        p = plan()
        p["words"][1]["heard"]="wrong"
        self.assertFalse(preflight(p)["passed"])
        p["words"][1]["resolution"]="Read and corrected at word 1"
        self.assertTrue(preflight(p)["passed"])
        p["captions"] = [{"text":"two words"}]*3
        self.assertTrue(preflight(p)["warnings"])
        p["captions"][0] = {"text":"*too* *much*"}
        self.assertFalse(preflight(p)["passed"])

    def test_speech(self):
        path = self.root/"test.wav"
        subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","sine=d=1",str(path)],check=True)
        self.assertEqual(detect_speech(path),[[0.,1.]])

    def test_grid(self):
        image = Image.new("RGB",(108,192))
        self.assertEqual(len(guides(*image.size)),4)
        self.assertTrue(draw(image,[{"label":"arm","line":[15,12,97,121]}]).getbbox())


if __name__ == "__main__":
    unittest.main()
