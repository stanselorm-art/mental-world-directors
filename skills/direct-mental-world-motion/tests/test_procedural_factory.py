"""Authored offline drawings retain the image plan's identity and honest provenance."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from build_look_profile import build_profile
from image_provider import ImageSession, CAPABILITY_SCHEMA, ProviderRefused

DRAWING = '''from PIL import Image, ImageDraw

def render(request, profile, target):
    im=Image.new("RGBA",tuple(request["size"]),(0,0,0,0))
    d=ImageDraw.Draw(im)
    colour=profile["palette"]["primary_accent"]
    if request["procedural_recipe"]["shape"]=="disc":
        d.ellipse((10,10,70,70),fill=colour)
    else:
        d.polygon([(10,70),(40,10),(70,70)],fill=colour)
    im.save(target)
    return {"path":str(target),"interpretation":"Explicit recipe: "+request["procedural_recipe"]["shape"]}
'''


class ProceduralFactoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared=tempfile.TemporaryDirectory()
        cls.profile=Path(cls.shared.name)/"look/look_profile.json"
        build_profile(output=cls.profile)

    @classmethod
    def tearDownClass(cls):cls.shared.cleanup()

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.source=self.root/"draw.py";self.source.write_text(DRAWING)
        spec=importlib.util.spec_from_file_location("fixture_drawing",self.source)
        self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)
        self.factory={"id":"fixture-drawings","version":"1","description":"Two original geometric test drawings",
                      "render":self.module.render,"source_files":[self.source]}

    def rows(self,count=2):
        return [{"id":"asset-"+str(i),"shot_id":"S"+str(i),"purpose":"cutout_object","prompt":"an invented geometric paper prop",
                 "aspect":"1:1","size":[80,80],"cutout_ready":True,"subject_kind":"fictional",
                 "procedural_recipe":{"shape":"disc" if i%2==0 else "triangle"}} for i in range(count)]

    def session(self,name="project",**options):
        return ImageSession(self.root/name,procedural_factory=self.factory,**options)

    def test_all_rows_draw_real_distinct_shapes_and_retain_implementation(self):
        session=self.session(generation_enabled=False)
        session.create_plan(self.rows(),look_profile=self.profile)
        plan=session.run_plan(look_profile=self.profile)
        self.assertEqual((plan["status"],plan["completed_images"]),("complete",2))
        records=[r["result"]["provenance"] for r in plan["images"]]
        self.assertNotEqual(records[0]["original"]["sha256"],records[1]["original"]["sha256"])
        for record in records:
            self.assertEqual(record["provider_kind"],"procedural")
            self.assertIn("Original procedural",record["disclosure"])
            self.assertEqual(Path(record["procedural"]["preserved_sources"][0]["path"]).read_bytes(),self.source.read_bytes())
            with Image.open(record["output"]["path"]) as image:self.assertEqual(image.getchannel("A").getextrema(),(0,255))
        self.assertEqual(session.run_plan(look_profile=self.profile)["completed_images"],2)

    def test_authored_geometry_and_generated_key_share_one_plan(self):
        caps={"schema":CAPABILITY_SCHEMA,"providers":[{"id":"host","kind":"host","name":"Injected test host","available":True,
              "observed_in_session":True,"evidence":"Explicit test callback","mode":"callback","paid":False}]}
        def host(request):
            from PIL import ImageDraw
            path=self.root/"host.png"
            im=Image.new("RGB",(80,80),"#808080")
            ImageDraw.Draw(im).ellipse((10,10,70,70),fill="red")
            im.save(path)
            return {"path":str(path),"prompt_used":request["prompt_used"],"extract_neutral_key":True}
        session=self.session(capabilities=caps,adapters={"host":host})
        rows=self.rows()
        rows[0]["procedural_recipe"]["geometry_constraint"]="Registered axis has to match the path."
        session.create_plan(rows,look_profile=self.profile)
        plan=session.run_plan(look_profile=self.profile)
        self.assertEqual([r["result"]["provider"] for r in plan["images"]],["procedural","host"])
        with Image.open(plan["images"][1]["result"]["path"]) as image:
            self.assertEqual(image.getchannel("A").getextrema(), (0,255))
        self.assertEqual(plan["substitutions"],[])

    def test_observed_halfway_refusal_finishes_every_planned_recipe(self):
        calls=[]
        def host(request):
            calls.append(request["asset_id"])
            if len(calls)>1:raise ProviderRefused("Observed fixture rate limit")
            path=self.root/"host.png";Image.new("RGB",(80,80),"gray").save(path)
            return {"path":str(path),"prompt_used":request["prompt_used"]}
        caps={"schema":CAPABILITY_SCHEMA,"providers":[{"id":"host","kind":"host","name":"Injected test host","available":True,
              "observed_in_session":True,"evidence":"Explicit test callback","mode":"callback","paid":False}]}
        session=self.session(capabilities=caps,adapters={"host":host})
        session.create_plan(self.rows(5),look_profile=self.profile)
        plan=session.run_plan(look_profile=self.profile)
        self.assertEqual(plan["completed_images"],5)
        self.assertEqual([r["result"]["provenance"]["provider_kind"] for r in plan["images"]],["host"]+["procedural"]*4)
        self.assertEqual(len(plan["substitutions"]),4)
        self.assertTrue(all("Observed fixture rate limit" in r["reasons"] for r in plan["substitutions"]))

    def test_declared_source_change_rejects_resume_and_does_not_reuse_old_art(self):
        session=self.session();session.create_plan(self.rows(),look_profile=self.profile)
        session.run_plan(look_profile=self.profile)
        self.source.write_text(DRAWING+"\n# changed implementation\n")
        with self.assertRaisesRegex(ValueError,"changed"):session.run_plan(look_profile=self.profile)
        with self.assertRaisesRegex(ValueError,"changed"):self.session().run_plan(look_profile=self.profile)

    def test_loaded_callable_change_is_not_hidden_by_unchanged_disk_source(self):
        session=self.session();session.create_plan(self.rows(),look_profile=self.profile)
        code=compile(DRAWING.replace('=="disc"','=="triangle"'),str(self.source),"exec")
        namespace={};exec(code,namespace)
        self.factory["render"]=namespace["render"]
        with self.assertRaisesRegex(ValueError,"changed"):session.run_plan(look_profile=self.profile)

    def test_recipe_changes_are_not_silently_reused(self):
        session=self.session();session.create_plan(self.rows(),look_profile=self.profile)
        session.run_plan(look_profile=self.profile)
        rows=self.rows();rows[0]["procedural_recipe"]["shape"]="triangle"
        with self.assertRaisesRegex(ValueError,"changed"):session.create_plan(rows,look_profile=self.profile)

    def test_preserved_source_tampering_invalidates_completed_result(self):
        session=self.session();session.create_plan(self.rows(),look_profile=self.profile)
        plan=session.run_plan(look_profile=self.profile)
        source=plan["images"][0]["result"]["provenance"]["procedural"]["preserved_sources"][0]["path"]
        Path(source).write_text("modified")
        with self.assertRaisesRegex(ValueError,"changed"):session.run_plan(look_profile=self.profile)

    def test_factory_cannot_substitute_an_outside_result(self):
        self.source.write_text(DRAWING.replace('return {"path":str(target),','return {"path":str(target.parent.parent.parent/"outside.png"),'))
        exec(compile(self.source.read_text(),str(self.source),"exec"),self.module.__dict__)
        self.factory["render"]=self.module.render
        session=self.session();session.create_plan(self.rows(),look_profile=self.profile)
        with self.assertRaisesRegex(ValueError,"inside their project"):session.run_plan(look_profile=self.profile)

    def test_factory_and_recipes_are_explicit_json_with_no_import_instructions(self):
        with self.assertRaisesRegex(ValueError,"callable"):
            ImageSession(self.root/"bad",procedural_factory={"render":"some.module:function"})
        with self.assertRaisesRegex(ValueError,"factory"):
            ImageSession(self.root/"plain").create_plan(self.rows(),look_profile=self.profile)
        for recipe in ({"shape":float("nan")},[],{}):
            rows=self.rows();rows[0]["procedural_recipe"]=recipe
            with self.assertRaises((ValueError,TypeError)):self.session().create_plan(rows,look_profile=self.profile)

    def test_legacy_default_request_and_pixels_are_unchanged_without_recipe(self):
        rows=self.rows();[row.pop("procedural_recipe") for row in rows]
        with_factory=self.session("with",generation_enabled=False)
        plain=ImageSession(self.root/"plain",generation_enabled=False)
        for session in (plain,with_factory):
            plan=session.create_plan(rows,look_profile=self.profile)
            self.assertNotIn("procedural_factory",plan)
            self.assertNotIn("procedural_recipe",plan["images"][0]["request"])
        a=plain.run_plan(look_profile=self.profile);b=with_factory.run_plan(look_profile=self.profile)
        self.assertEqual(a["contract_sha256"],b["contract_sha256"])
        for x,y in zip(a["images"],b["images"]):
            self.assertEqual(x["result"]["provenance"]["original"]["sha256"],y["result"]["provenance"]["original"]["sha256"])

if __name__=="__main__":unittest.main()
