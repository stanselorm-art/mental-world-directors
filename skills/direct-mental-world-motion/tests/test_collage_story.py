"""Measured Aster Relay edit, continuity ledger and real raster regressions."""
from pathlib import Path
import json
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageDraw, ImageChops

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT/"examples/documentary-demo"
SCRIPTS = ROOT/"skills/direct-mental-world-motion/scripts"
# The older demonstration also has sibling modules named demo_plan and demo_art.
sys.path.insert(0, str(SCRIPTS))
names = ("demo_art", "demo_plan", "collage_props", "demo_audio", "collage_story")
saved = {n: sys.modules.pop(n) for n in names if n in sys.modules}
with mock.patch.object(sys, "path", [str(DEMO), *sys.path]):
    import collage_story as story
    from demo_audio import prepare_voice
    from build_look_profile import build_profile
    from look_profile import load_profile
for name in names:
    sys.modules.pop(name, None)
sys.modules.update(saved)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Bundled voice needs FFmpeg")
class CollageStoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        folder = Path(cls.temp.name)
        cls.voice = prepare_voice(folder/"voice", fps=30)
        cls.profiles = []
        for brand, preset, cadence in (("northvale", "parchment_scrapbook", "posterize_12"),
                                       ("voltcrate", "war_room_telemetry", "posterize_10")):
            kit = DEMO/"brands"/brand/"brand_kit.json"
            settings = folder/brand/"look_profile.json"
            build_profile(kit, output=settings, project_bpm=json.loads(kit.read_text())["sound"]["bpm"],
                          look_preset=preset, cadence=cadence)
            cls.profiles.append(load_profile(settings))
        # Small controlled plates make raster equality failures easy to diagnose.
        cls.paths = {}
        palette = cls.profiles[0]["palette"]
        ground = folder/"backdrop.png"
        Image.new("RGB",(256,144),palette["base"]).save(ground)
        cls.paths[0,"backdrop"] = ground
        for i in range(1,51):
            for role in ("hero","context"):
                path = folder/f"{i}-{role}.png"
                plate = Image.new("RGBA",(90,62))
                ImageDraw.Draw(plate).ellipse((i%24,8,78,50),fill=palette["ink" if role=="hero" else "secondary_accent"])
                plate.save(path)
                cls.paths[i,role] = path

    def test_measured_edit_and_all_prior_comparisons(self):
        for p in self.profiles:
            plan,ledger,scene = story.build_story(p,self.paths,self.voice)
            self.assertEqual((plan["fps"],plan["total_frames"],plan["formula"]["chosen_shots"]),("30",1804,50))
            self.assertEqual(len(plan["words"]),171)
            self.assertTrue(all(report["status"]=="valid" for report in plan["validation"].values()))
            self.assertEqual(sum(len(s["audit"]["comparisons"]) for s in ledger["shots"]),1225)
            self.assertEqual(len(ledger["boundaries"]),49)
            self.assertGreaterEqual(len({e["preset"] for e in scene["_physical_events"]}),3)
            self.assertTrue(any(s["behind"] and s["label"] for s in scene["shots"]))
            seams = [b["seam"] for b in ledger["boundaries"] if b.get("seam")]
            self.assertGreaterEqual(len(seams),3)
            self.assertTrue(all(row["outgoing_vector"]==row["incoming_vector"] for row in seams))
            self.assertEqual(scene["cadence_clock"].mode,p["cadence"])
            self.assertEqual(scene["ledger"],ledger)
            json.dumps((plan,ledger),allow_nan=False)

    def test_rip_snapshot_matches_last_delivered_exposure_and_sweep_covers_frame(self):
        plan,ledger,scene = story.build_story(self.profiles[0],self.paths,self.voice)
        def render(frame):
            return story.render_frame(scene,frame,size=(320,180))
        cut = ledger["boundaries"][story.RIP_AFTER-1]["cut_frame"]
        self.assertEqual(render(cut).tobytes(),render(cut-1).tobytes())
        self.assertIsNotNone(ImageChops.difference(render(cut),render(cut+7)).getbbox())
        self.assertEqual(render(cut).tobytes(),render(cut+1).tobytes())
        self.assertEqual(scene["shots"][story.RIP_AFTER]["layers"][1]["_physical_motion"]["start_frame"],cut+2)
        sweep = ledger["boundaries"][story.SWEEP_AFTER-1]
        self.assertEqual(sweep["execution"]["parameters"]["degrees"],38)
        for t in (-3,0,3):
            image = render(sweep["cut_frame"]+t)
            for corner in ((0,0),(319,0),(0,179),(319,179)):
                self.assertGreater(sum(image.getpixel(corner)),0)
        with self.assertRaises(ValueError):
            render(plan["total_frames"])

    def test_missing_image_or_mistimed_voice_stops_edit(self):
        with self.assertRaises((KeyError,ValueError)):
            story.build_story(self.profiles[0],{k:v for k,v in self.paths.items() if k!=(50,"hero")},self.voice)
        broken = {**self.voice,"timing":{**self.voice["timing"],"words":self.voice["timing"]["words"][:-1]}}
        with self.assertRaisesRegex(ValueError,"spoken word"):
            story.build_story(self.profiles[0],self.paths,broken)


if __name__ == "__main__":
    unittest.main()
