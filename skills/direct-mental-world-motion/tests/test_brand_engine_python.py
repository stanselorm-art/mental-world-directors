"""Parity with the real local JS engine, plus genuinely Node-free profile builds."""
from copy import deepcopy
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import brand_engine as engine

BASE = {"archetypes": ["Magician", "Ruler", "Outlaw"], "worlds": ["Sci-Fi"], "journey": "Rites of Passage"}
NODE = shutil.which("node")
NODE_BRIDGE = r"""
const fs=require('fs'),path=require('path');
const scripts=process.argv[1], C=require(path.join(scripts,'brand_engine_cli.cjs'));
const E=require(path.join(scripts,'brand_engine.cjs'));
const query=JSON.parse(fs.readFileSync(0,'utf8'));
let output;
if(query.mode==='run')output=query.cases.map(x=>C.run(x));
else if(query.mode==='palette')output=query.cases.map(x=>E.palette(x));
else if(query.mode==='aesthetics')output=query.cases.map(x=>E.AestheticEngine.recommend(x.worlds,x.focus));
else if(query.mode==='confirmed')output=query.cases.map(x=>E.FontEngine.recommend(x.state,{primaryTypeface:x.name,secondaryTypeface:x.name}).confirmedPrimary);
else if(query.mode==='errors')output=query.cases.map(x=>{try{return {result:C.run(x)}}catch(e){return {error:e.message}}});
else if(query.mode==='args')output=query.cases.map(x=>{try{return {result:C.run(C.inputFromArgs(x))}}catch(e){return {error:e.message}}});
else if(query.mode==='collation'){
 const source=fs.readFileSync(path.join(scripts,'brand_engine.cjs'),'utf8');
 const literal=name=>{const pattern=new RegExp('^  const '+name+'\\s*=\\s*');const line=source.split('\n').find(line=>pattern.test(line));return JSON.parse(line.replace(pattern,'').replace(/;\s*$/,''));};
 output={font_names:literal('RECORDS').filter(x=>typeof x.font_name==='string'&&x.font_name.trim()).map(x=>x.font_name).sort((a,b)=>a.localeCompare(b,'en')),
 aesthetic_ids:literal('DATABASE').aesthetics.slice().sort((a,b)=>a.aesthetic.localeCompare(b.aesthetic,'en',{sensitivity:'base',numeric:true})||a.id.localeCompare(b.id,'en')).map(x=>x.id)};
}else throw Error('Unknown test mode');
process.stdout.write(JSON.stringify(output));
"""


def node_result(mode, cases=None):
    result = subprocess.run([NODE, "-e", NODE_BRIDGE, str(SCRIPTS)],
                            input=json.dumps({"mode": mode, "cases": cases}), text=True,
                            capture_output=True, check=True, timeout=180)
    return json.loads(result.stdout)


class ContractAssertions(unittest.TestCase):
    def assert_contract(self, actual, expected, pointer=""):
        """Integers/strings/order exact; binary64 metadata tolerates 1e-10."""
        if isinstance(expected, dict):
            self.assertIsInstance(actual, dict, pointer)
            self.assertEqual(set(actual), set(expected), pointer)
            for key in expected:
                self.assert_contract(actual[key], expected[key], pointer + "/" + str(key))
        elif isinstance(expected, list):
            self.assertIsInstance(actual, list, pointer)
            self.assertEqual(len(actual), len(expected), pointer)
            for i, (left, right) in enumerate(zip(actual, expected)):
                self.assert_contract(left, right, pointer + "/" + str(i))
        elif type(expected) is float:
            self.assertIs(type(actual) in (int, float), True, pointer)
            self.assertTrue(math.isclose(actual, expected, rel_tol=0, abs_tol=1e-10),
                            f"{pointer}: {actual!r} != {expected!r}")
        else:
            # bool and int are distinct in the JSON contract despite Python's
            # `True == 1`; numerical integral floats are valid JS numbers.
            if isinstance(expected, bool):
                self.assertIsInstance(actual, bool, pointer)
            self.assertEqual(actual, expected, pointer)


@unittest.skipUnless(NODE, "Real Node parity is an optional development check; production requires only Python")
class RealNodeParityTests(ContractAssertions):
    def test_all_1728_ordered_blends_and_360_explicit_hues(self):
        cases = []
        names = [a["name"] for a in engine.ARCHETYPES]
        world_sets = [list(c) for n in (1, 2, 3) for c in itertools.combinations(engine.WORLD_ORDER, n)]
        for i, ordered in enumerate(itertools.product(names, repeat=3)):
            cases.append({**engine.default_state(), "archetypes": [{"name": n, "h": None} for n in ordered],
                          "worlds": world_sets[i % len(world_sets)], "genre": engine.GENRES[i % 10]["name"]})
        for hue in range(360):
            cases.append({**engine.default_state(), "hueMode": "custom",
                          "archetypes": [{"name": n, "h": h} for n, h in zip(BASE["archetypes"], (hue, (hue + 120) % 360, (hue + 240) % 360))],
                          "worlds": world_sets[hue % len(world_sets)], "genre": engine.GENRES[hue % 10]["name"]})
        expected = node_result("palette", cases)
        for i, (case, reference) in enumerate(zip(cases, expected)):
            with self.subTest(case=i):
                self.assert_contract(engine.palette(case), reference)
        self.assertEqual(sum(x["available"] for x in expected[:1728]), 1464)

    def test_full_cli_results_across_worlds_journeys_aliases_and_font_roles(self):
        cases = []
        presets = list(engine.source_data()["presets"].values())
        # Pure, repeated and every archetype as the primary of multiple triads.
        chosen = presets[:24] + presets[144::47]
        for i, preset in enumerate(chosen):
            cases.append({**BASE, "archetypes": preset["archetypes"], "worlds": [engine.WORLD_ORDER[i % 5]], "journey": engine.GENRES[i % 10]["name"]})
        for n in (1, 2, 3):
            for worlds in itertools.combinations(engine.WORLD_ORDER, n):
                bounds = engine.world_settings(list(worlds))
                for brightness, neutral in ((bounds["min"], "blend"), (bounds["max"], worlds[-1])):
                    cases.append({**BASE, "worlds": list(reversed(worlds)), "brightness": brightness, "neutral_world": neutral})
        for genre in engine.GENRES:
            for saturation in (genre["min"], genre["max"]):
                cases.append({**BASE, "journey": genre["name"], "saturation": saturation})
        families = ["Metamorphous", "Orbitron", "Lato", "Yrsa", "Open Sans", "Roboto", "Cormorant Garamond",
                    "Material Symbols Outlined", "Libre Barcode 128", "Redacted", "Edu NSW ACT Foundation", "Uncatalogued Family"]
        for i, family in enumerate(families):
            cases.append({**BASE, "primary_font": family, "secondary_font": families[-i-1]})
        cases += [
            {**BASE, "archetypes": ["warrior", "seeker", "orphan"], "worlds": ["science fiction", "FANTASY", "scifi"]},
            {**BASE, "archetypes": ["destroyer", "fool", "regular person"]},
            {**BASE, "archetypes": ["Magician", "Ruler", "Magician"]},
            {**BASE, "hue_mode": "custom", "hues": [0, 180, 359], "expression_weights": [0, .7, .3], "expression_weight_units": "client fractions"},
            {**BASE, "aesthetics": ["Angura Kei", "Divine Machinery", "unknown aesthetic"]},
            {**BASE, "aesthetics": ["Angura Kei", "Divine Machinery"], "approved_aesthetic_override": True},
            {**BASE, "name": "🟣" * 53, "primary_font": "  mEtAmOrPhOuS  ", "secondary_font": "ORBITRON", "expression_weights": [2, 1, 0], "expression_weight_units": None},
            {"archetypes": BASE["archetypes"], "worlds": BASE["worlds"], "genre": BASE["journey"], "brightness": None, "saturation": None},
        ]
        expected = node_result("run", cases)
        for i, (case, reference) in enumerate(zip(cases, expected)):
            with self.subTest(case=i):
                before = deepcopy(case)
                self.assert_contract(engine.run(case), reference)
                self.assertEqual(case, before)

    def test_every_catalogue_font_confirmation_preserves_classification_and_evidence(self):
        ordered = BASE["archetypes"]
        state = {"archetypes": [{"name": n} for n in ordered], "worlds": BASE["worlds"]}
        names = [f["name"] for f in engine.source_data()["fonts"]]
        references = node_result("confirmed", [{"state": state, "name": name} for name in names])
        self.assertEqual(len(references), 1951)
        for name, reference in zip(names, references):
            with self.subTest(font=name):
                self.assert_contract(engine.confirmed_font(name, ordered), reference)

    def test_all_world_subsets_aesthetic_evidence_and_focus(self):
        cases = [{"worlds": list(c)} for n in (1, 2, 3) for c in itertools.combinations(engine.WORLD_ORDER, n)]
        for record in engine.source_data()["aesthetics"]:
            cases.append({"worlds": record["worlds"], "focus": record["id"]})
        cases += [{"worlds": ["Neutral"], "focus": "missing"}, {"worlds": ["Horror"], "focus": ""}]
        for i, (case, reference) in enumerate(zip(cases, node_result("aesthetics", cases))):
            with self.subTest(case=i):
                self.assert_contract(engine.recommend_aesthetics(case["worlds"], case.get("focus", "")), reference)

    def test_fixed_catalogue_collation_matches_real_english_node_comparison(self):
        reference = node_result("collation")
        saved = json.loads((SCRIPTS / "brand_engine_collation.json").read_text())
        self.assertEqual(saved["font_names"], reference["font_names"])
        self.assertEqual(saved["aesthetic_ids"], reference["aesthetic_ids"])

    def test_cli_arguments_preserve_reference_numeric_and_list_semantics(self):
        base = ["--archetypes", "Magician,Ruler,Outlaw", "--worlds", "Sci-Fi", "--journey", "Rites of Passage"]
        cases = [base + ["--brightness", n] for n in ("42", "0x2A", "0b101010", "0o52", "4.2e1", "4_2", "")]
        cases += [base + ["--primary-font", "Metamorphous", "--secondary-font", "Orbitron", "--aesthetics", "Angura Kei|Divine Machinery", "--approved-aesthetic-override"], base + ["--unknown", "x"]]
        for args, reference in zip(cases, node_result("args", cases)):
            with self.subTest(args=args):
                try:
                    actual = {"result": engine.run(engine.input_from_args(args))}
                except engine.BrandEngineError as exc:
                    actual = {"error": str(exc)}
                self.assert_contract(actual, reference)

    def test_invalid_inputs_fail_with_the_reference_messages(self):
        cases = [None, [], {}, {**BASE, "archetypes": ["Hero"]}, {**BASE, "archetypes": ["Hero", "Unknown", "Sage"]}]
        cases += [{**BASE, **change} for change in [
            {"worlds": []}, {"worlds": ["Fantasy", "Sci-Fi", "Horror", "Neutral"]}, {"worlds": ["New world"]},
            {"worlds": "Fantasy"}, {"journey": "Invented"}, {"journey": None}, {"journey": False},
            {"brightness": 100}, {"brightness": True}, {"brightness": 42.5}, {"saturation": 20}, {"saturation": "60"},
            {"neutral_world": "Fantasy"}, {"hue_mode": None}, {"hue_mode": "approximate"},
            {"hue_mode": "custom", "hues": [1, 2]}, {"hue_mode": "custom", "hues": [1, True, 2]},
            {"hue_mode": "custom", "hues": [-1, 1, 2]}, {"hue_mode": "custom", "hues": [0, 1, 360]},
            {"expression_weights": []}, {"expression_weights": [0, 0, 0]}, {"expression_weights": [1, -1, 2]},
            {"expression_weights": [True, 1, 2]}, {"aesthetics": None}, {"aesthetics": [42]},
        ]]
        for i, (case, reference) in enumerate(zip(cases, node_result("errors", cases))):
            with self.subTest(case=i):
                self.assertIn("error", reference)
                with self.assertRaises(engine.BrandEngineError) as caught:
                    engine.run(case)
                self.assertEqual(str(caught.exception), reference["error"])


class PythonOnlyTests(ContractAssertions):
    def test_standalone_flyer_copy_needs_no_motion_tree_node_or_site_packages(self):
        flyer = ROOT / "skills/design-mental-world-flyers/scripts"
        for name in ("brand_engine.py", "brand_engine_collation.json"):
            self.assertEqual((SCRIPTS / name).read_bytes(), (flyer / name).read_bytes(), name)
        with tempfile.TemporaryDirectory() as temporary:
            isolated = Path(temporary) / "flyer/scripts"
            isolated.mkdir(parents=True)
            for relative in ("brand_engine.py", *engine.SOURCE_HASHES):
                destination = isolated / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(flyer / relative, destination)
            env = {**os.environ, "PATH": str(Path(temporary) / "no-programs")}
            result = subprocess.run([sys.executable, "-I", "-S", str(isolated / "brand_engine.py"), "--json", json.dumps(BASE)],
                                    env=env, text=True, capture_output=True, check=True, timeout=20)
            self.assert_contract(json.loads(result.stdout), engine.run(BASE))

    def test_no_network_or_process_is_used_by_evaluator(self):
        # A genuine subprocess audit fails any spawned process/socket. The
        # installed Node cannot mask a forbidden runtime dependency.
        code = """
import json,sys
sys.path.insert(0,sys.argv[1])
def audit(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect','socket.getaddrinfo'):
        raise AssertionError('Forbidden engine event: '+event)
sys.addaudithook(audit)
from brand_engine import run
result=run(json.loads(sys.argv[2]))
print(json.dumps({'status':result['status'],'hues':result['palette']['preset']['hues']}))
"""
        result = subprocess.run([sys.executable, "-c", code, str(SCRIPTS), json.dumps(BASE)], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), {"status": "ok", "hues": [315, 285, 346]})

    def test_actual_path_without_node_builds_descriptor_missing_fonts_and_controls(self):
        code = """
import json,pathlib,shutil,sys
sys.path.insert(0,sys.argv[1])
from build_look_profile import build_profile
from look_profile import load_profile,ProfileError
from render_brand_board import render_brand_board
assert shutil.which('node') is None
root=pathlib.Path(sys.argv[2]); repo=pathlib.Path(sys.argv[3])
descriptor={'name':'Python-only confirmed brand','fictional':True,'confirmed':True,'archetypes':['Magician','Ruler','Outlaw'],'worlds':['Sci-Fi'],'journey':'Rites of Passage'}
def build(name,**kwargs):
    path=root/name/'look_profile.json'
    profile=build_profile(output=path,**kwargs)
    assert load_profile(path)['_runtime']['validation']['grade']['passed']
    return path,profile
dpath,d=build('descriptor',descriptor=descriptor)
assert d['source_resolution']['engine_implementation']['implementation']=='python-stdlib'
render_brand_board(dpath,root/'descriptor'/'brand_board.jpg')
kit={'name':'Approved complete palette','fictional':True,'archetypes':['Everyman','Sage','Lover'],'worlds':['Neutral'],'journey':'Rites of Passage','palette':d['palette']}
kpath,k=build('missing-fonts',kit=kit)
assert k['palette']==kit['palette']
assert all(row['engine_evidence']['match']['tier']=='exact' for row in k['source_resolution']['font_substitutions'])
assert any(s['kind']=='brand-engine-font-result' for s in k['source_resolution']['snapshots'])
assert not any(s['kind']=='brand-engine-result' for s in k['source_resolution']['snapshots'])
npath,n=build('neutral')
spath,s=build('supplied',kit=repo/'examples/documentary-demo/brands/northvale/brand_kit.json',project_bpm=100)
assert 'engine_input' not in n['source_resolution'] and 'engine_input' not in s['source_resolution']
bad=root/'unsupported'/'look_profile.json'
try:build_profile(descriptor={**descriptor,'archetypes':['Magician','Ruler','Magician']},output=bad)
except ProfileError as exc:assert 'unavailable' in str(exc)
else:raise AssertionError('An unsupported ordered preset was silently substituted')
assert not bad.exists()
print(json.dumps({'node':shutil.which('node'),'validated_profiles':4,'brand_board':(root/'descriptor'/'brand_board.jpg').is_file(),'unsupported_preset':'rejected','font_families':[f['family'] for f in k['fonts'].values()]}))
"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binaries = root / "bin"
            binaries.mkdir()
            for name in ("ffmpeg", "ffprobe"):
                executable = shutil.which(name)
                if executable:
                    (binaries / name).symlink_to(executable)
            env = {**os.environ, "PATH": str(binaries), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
            result = subprocess.run([sys.executable, "-c", code, str(SCRIPTS), str(root), str(ROOT)],
                                    env=env, text=True, capture_output=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = json.loads(result.stdout)
            self.assertIsNone(receipt["node"])
            self.assertEqual(receipt["validated_profiles"], 4)
            self.assertTrue(receipt["brand_board"])
            self.assertEqual(receipt["font_families"], ["Lato", "Lato", "Lato"])

    def test_source_change_is_rejected_before_any_substitution(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "scripts"
            directory.mkdir()
            for relative in engine.SOURCE_HASHES:
                destination = directory / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SCRIPTS / relative, destination)
            engine.verify_sources(directory)
            for relative in engine.SOURCE_HASHES:
                path = directory / relative
                before = path.read_bytes()
                path.write_bytes(before + b"\n")
                with self.subTest(source=relative), self.assertRaisesRegex(engine.BrandEngineError, "source hash changed"):
                    engine.verify_sources(directory)
                path.write_bytes(before)

    def test_caches_and_returned_objects_do_not_contaminate_another_brand(self):
        baseline = engine.run(BASE)
        original_input = deepcopy(BASE)
        changed = engine.run(BASE)
        changed["fonts"]["primary"]["candidates"][0]["sourceEvidence"].clear()
        changed["palette"]["preset"]["hues"][0] = 0
        changed["aesthetics"]["shortlist"][0]["worlds"].clear()
        engine.run({**BASE, "archetypes": ["Sage", "Sage", "Sage"], "worlds": ["Horror", "Fantasy"], "journey": "Whydunit"})
        self.assertEqual(engine.run(BASE), baseline)
        self.assertEqual(BASE, original_input)

    def test_provenance_identifies_python_and_every_pinned_reference(self):
        provenance = engine.runtime_provenance()
        self.assertEqual(provenance["implementation"], "python-stdlib")
        self.assertEqual(provenance["implementation_sha256"], hashlib.sha256((SCRIPTS / "brand_engine.py").read_bytes()).hexdigest())
        for relative, digest in provenance["sources"].items():
            self.assertEqual(digest, hashlib.sha256((SCRIPTS / relative).read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
