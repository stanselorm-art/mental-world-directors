"""Regression coverage for the two delivery cutout sheets and registered masks."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills/direct-mental-world-motion/scripts"
DEMO = ROOT / "examples/documentary-demo"
sys.path.insert(0, str(SCRIPTS))
from image_provider import _sheet_cell, _sheet_alpha, _retain_paper, CAPABILITY_SCHEMA


class SheetTests(unittest.TestCase):
    def test_gutter_follows_overrun_and_preserves_both_edges(self):
        plate = Image.new("RGB", (300,300), "gray")
        d = ImageDraw.Draw(plate)
        d.rectangle((12,15,87,80), fill="blue")
        d.rectangle((96,10,178,89), fill="red")
        left, a = _sheet_cell(plate, 0)
        middle, b = _sheet_cell(plate, 1)
        self.assertEqual(a[2],b[0])
        self.assertTrue(87 < a[2] <= 96)
        self.assertNotIn((255,0,0), [colour for _,colour in left.getcolors()])
        self.assertEqual(middle.getpixel((96-b[0],25)),(255,0,0))
        for number in [-1,9,True]:
            with self.assertRaises(ValueError):
                _sheet_cell(plate,number)
        with self.assertRaises(ValueError):
            _sheet_cell(plate.crop((0,0,299,300)), 0)

    def test_grey_luminance_cloth_and_hand_checked_metal(self):
        img = Image.new("RGB",(100,100),"gray")
        ImageDraw.Draw(img).rectangle((30,35,49,59), fill=(109,140,126))
        keyed = _sheet_alpha(img,Image.new("L",img.size))
        self.assertEqual(keyed.getpixel((40,50)),255)
        self.assertEqual(keyed.getpixel((20,50)),0)
        data = dict(source_sha256="original",cell=8,polygons=[[[.1,.1],[.3,.1],[.3,.3],[.1,.3]]])
        repaired = _retain_paper(keyed,data,"original",8)
        self.assertEqual(repaired.getpixel((20,20)),255)
        self.assertEqual(repaired.getpixel((50,20)),0)
        for bad in [dict(source_sha256="other"),dict(cell=2),dict(polygons=[]),
                    dict(polygons=[[[0,0],[0,1],[1.1,1]]])]:
            with self.assertRaises(ValueError):
                _retain_paper(keyed,{**data,**bad},"original",8)

    def test_full_sheet_protocol(self):
        # Isolate only the colliding demo names. Restoring sys.modules in
        # full would unload NumPy and Pillow components imported by this test.
        isolated = ("demo_art", "collage_images", "collage_props")
        prior = {name: sys.modules.pop(name) for name in isolated if name in sys.modules}
        try:
            with patch.object(sys, "path", [str(DEMO), *sys.path]):
                from collage_images import sheet_rows, rows, prepare_profile, accept_sheet, session
        finally:
            for name in isolated:
                sys.modules.pop(name, None)
            sys.modules.update(prior)
        requests=sheet_rows(list(rows({"path":"licensed.jpg"})))
        self.assertEqual(sum(r["purpose"]=="cutout_sheet" for r in requests),99)
        self.assertEqual(sum(r["subject_kind"]=="real" for r in requests),1)
        self.assertTrue(all("geometry_constraint" not in r["procedural_recipe"] for r in requests))
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            profile=prepare_profile(folder,"northvale")
            (folder/"capabilities.json").write_text(json.dumps(dict(schema=CAPABILITY_SCHEMA,
                providers=[dict(id="host",kind="host",name="Offline test handoff",
                    mode="handoff",available=True,observed_in_session=True,evidence="Controlled test",paid=False)])))
            project=folder/"sheets"
            group=requests[1:10]
            for r in group:
                r["size"]=[100,100]
            run=session(project,folder)
            run.create_plan(group,look_profile=profile)
            plan=run.run_plan(look_profile=profile)
            self.assertEqual({r["chosen_provider"] for r in plan["images"]},{"host"})
            self.assertEqual(len({r["request"]["prompt_used"] for r in plan["images"]}),1)
            art=Image.new("RGB",(300,300),"gray")
            pen=ImageDraw.Draw(art)
            for i in range(9):
                x,y=i%3*100,i//3*100
                pen.rectangle((x+20,y+20,x+50+i*3,y+80),fill="blue")
            source=folder/"sheet.png"
            art.save(source)
            # Simulate an interruption after provenance but before the
            # second cell's plan checkpoint and credit update.
            from image_provider import RESULT_SCHEMA
            def complete(row, path):
                request = row["request"]
                return run.complete_handoff(row["id"], dict(
                    schema=RESULT_SCHEMA, request_sha256=request["request_sha256"],
                    prompt_used=request["prompt_used"], path=str(path),
                    extract_neutral_key=True), look_profile=profile)

            complete(plan["images"][0], source)
            alternate = folder/"alternate.png"
            art.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(alternate)
            with self.assertRaisesRegex(ValueError, "different original"):
                complete(plan["images"][1], alternate)
            credits = project/"CREDITS.md"
            before = credits.read_bytes()
            checkpoint = run.plan_path.read_bytes()
            second = complete(plan["images"][1], source)
            credits.write_bytes(before)
            run.plan_path.write_bytes(checkpoint)
            recovered = run.run_plan(look_profile=profile)
            self.assertEqual(recovered["completed_images"], 2)
            self.assertEqual(recovered["images"][1]["result"], json.loads(json.dumps(second)))
            self.assertIn(plan["images"][1]["id"], credits.read_text())
            accept_sheet(project,profile,folder,1,source)
            result=run.run_plan(look_profile=profile)
            self.assertEqual(result["status"],"complete")
            records=[r["result"]["provenance"] for r in result["images"]]
            self.assertEqual(len({r["original"]["sha256"] for r in records}),1)
            self.assertEqual(len({r["output"]["sha256"] for r in records}),9)
            self.assertTrue(all(r["edits"][0].startswith("Cutout sheet cell ") for r in records))
            accept_sheet(project,profile,folder,1,source)
            art.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(source)
            with self.assertRaisesRegex(ValueError,"different original"):
                accept_sheet(project,profile,folder,1,source)


if __name__ == "__main__":
    unittest.main()
