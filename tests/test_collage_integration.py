"""Licensing and complete inventory for the optional collage path."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "third_party/documentary-collage-motion"
PIN = "c2c32f4f26680fad736008cfea066403c24473c7"


class CollageIntegrationTests(unittest.TestCase):
    def test_complete_upstream_scope_and_unchanged_license(self):
        source = json.loads((BUNDLE/"source_manifest.json").read_text())
        self.assertEqual(source["commit"], PIN)
        self.assertIn(PIN,(ROOT/"SOURCE_NOTES.md").read_text())
        paths = {row["path"]:row for row in source["files"]}
        self.assertEqual(len(paths),20)
        self.assertEqual(sum("/references/" in path for path in paths),9)
        self.assertEqual(sum("/scripts/" in path for path in paths),7)
        self.assertEqual({Path(path).name for path,row in paths.items() if row["disposition"]=="excluded"},
                         {"archive_fetcher.py","setup_env.sh"})
        notice = (BUNDLE/"LICENSE").read_bytes()
        self.assertEqual(hashlib.sha256(notice).hexdigest(),"0bcf897d43559212d099059b3a2fa536644ae4b6c0d3ed0c2974312f54566292")
        self.assertEqual(hashlib.sha256(notice).hexdigest(),paths["LICENSE"]["sha256"])
        self.assertIn(b"Copyright (c) 2026 Paul Dantas",notice)

    def test_every_adapted_source_has_named_destinations_and_python_headers(self):
        manifest = json.loads((BUNDLE/"source_manifest.json").read_text())
        for source in manifest["files"]:
            if source["disposition"]!="adapted":
                self.assertIn(source["disposition"],("excluded","retained_notice"))
                continue
            self.assertTrue(source["adapted_files"],source["path"])
            self.assertEqual(len(set(source["adapted_files"])),len(source["adapted_files"]))
            for relative in source["adapted_files"]:
                with self.subTest(source=source["path"],destination=relative):
                    path = ROOT / relative
                    self.assertTrue(path.is_file() and path.resolve().is_relative_to(ROOT))
                    if path.suffix == ".py":
                        header = "\n".join(path.read_text().splitlines()[:32])
                        self.assertIn(Path(source["path"]).name,header)
                        self.assertIn("MIT",header)

    def test_production_record_distinguishes_review_scopes_and_source_modes(self):
        run = json.loads((ROOT/"examples/documentary-demo/collage-results.json").read_text())
        self.assertEqual({(f["brand"],f["mode"]) for f in run["films"]},
                         {(b,m) for b in ("northvale","voltcrate") for m in ("mixed","procedural")})
        self.assertEqual(len({f["master_sha256"] for f in run["films"]}),4)
        for film in run["films"]:
            images = film["images"]
            self.assertEqual(images["planned"],images["completed"])
            self.assertEqual(sum(images["providers"].values()),images["completed"])
            if film["mode"]=="mixed":
                self.assertTrue({"host","web"}.issubset(images["providers"]))
            else:
                self.assertEqual(set(images["providers"]),{"procedural"})
            self.assertEqual(film["motion"]["decoded_frames"],film["frames"])
            self.assertEqual(film["gates"]["shot_triptychs"],film["shots"])
            self.assertEqual(film["gates"]["encoded_samples"],24)
            self.assertEqual(film["gates"]["preflight"],24)
            self.assertGreaterEqual(film["gates"]["showpiece_strips"],2)
            if any(v is None or v<4 for v in film["provisional_self_scores"].values()):
                self.assertNotEqual(run["overall_acceptance"],"accepted")

    def test_completed_evidence_rejects_changed_sources_and_review_frames(self):
        import tempfile
        sys.path.insert(0,str(ROOT/"examples/documentary-demo"))
        self.addCleanup(sys.path.pop,0)
        from run_collage import check_evidence
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)/"gate1"
            directory.mkdir()
            src = directory/"source"
            img = directory/"image"
            src.write_bytes(b"source")
            img.write_bytes(b"picture")
            manifest = dict(gate="gate1",status="generated_review_required",
                sources=[dict(path=src.name,sha256=hashlib.sha256(src.read_bytes()).hexdigest())],
                images=[dict(file=img.name,sha256=hashlib.sha256(img.read_bytes()).hexdigest())])
            (directory/"evidence.json").write_text(json.dumps(manifest))
            check_evidence(Path(tmp),"gate1")
            for file in (src,img):
                before = file.read_bytes()
                file.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    check_evidence(Path(tmp),"gate1")
                file.write_bytes(before)

    def test_entire_film_planned_in_either_mode_before_production(self):
        sys.path.insert(0,str(ROOT/"examples/documentary-demo"))
        self.addCleanup(sys.path.pop,0)
        from collage_images import rows, BLUEPRINTS, sheet_rows
        online = list(rows({"path":"cleared-local-photo.jpg"}))
        offline = list(rows())
        self.assertEqual([r["id"] for r in online],[r["id"] for r in offline])
        self.assertEqual(len({r["id"] for r in online}),2*len(BLUEPRINTS)+1)
        self.assertFalse(any("web" in r for r in offline))
        self.assertEqual(Counter(r["shot_id"] for r in online if r["shot_id"]!="all"),
                         Counter({f"S{n+1:02d}":2 for n in range(len(BLUEPRINTS))}))
        self.assertEqual({r["id"] for r in online if r["subject_kind"]=="real"},{"s44-hero"})
        self.assertTrue(all("procedural_recipe" in r for r in online))
        self.assertTrue(all("geometry_constraint" not in r["procedural_recipe"] for r in online+offline))
        self.assertEqual(sum(r["subject_kind"]=="fictional" for r in online),100)
        depth = next(r for r in offline if r["id"]=="s08-context")
        self.assertEqual(depth["purpose"],"diorama_plate")
        self.assertFalse(depth["cutout_ready"])
        sheet_rows(online)
        self.assertEqual([r["id"] for r in online],[r["id"] for r in offline])
        groups = [r["procedural_recipe"]["sheet"] for r in online if r["purpose"]=="cutout_sheet"]
        self.assertEqual(groups,[dict(index=i,cell=c) for i in range(1,12) for c in range(9)])
        self.assertEqual({r["id"] for r in online if r["purpose"]!="cutout_sheet"},
                         {"s00-backdrop","s44-hero"})


if __name__ == "__main__":
    unittest.main()
