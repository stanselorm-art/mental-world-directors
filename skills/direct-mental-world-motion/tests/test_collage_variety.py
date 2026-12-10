"""Compare real compiled projects, including same-film editions and changed sources."""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_look_profile import build_profile
from collage_variety import SCHEMA, compare, inventory
from test_collage_transitions import scene, torn_scene


class VarietyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.root = Path(cls.folder.name)
        for name in ("archival_crt", "parchment_scrapbook"):
            build_profile({"name": "Staging study", "fictional": True, "look_preset": name},
                          output=cls.root / name / "look_profile.json")

    def write(self, name, *, earlier=False, same_finish=False, same_id=False):
        spec = scene() if earlier else torn_scene()
        if not earlier:
            spec["total_frames"] = 150
            last = deepcopy(spec["shots"][0])
            last.update(id="S3", start_frame=90, end_frame=150)
            spec["shots"].append(last)
            spec["transitions"].append({"id": "B2", "from": "S2", "to": "S3",
                "type": "dissolve", "start_frame": 82, "cut_frame": 90, "end_frame": 106,
                "execution": {"name": "z_rotation_sweep", "parameters": {}}})
        preset = "archival_crt" if earlier or same_finish else "parchment_scrapbook"
        spec["look_profile"] = preset + "/look_profile.json"
        path = self.root / (name + ".json")
        path.write_text(json.dumps(spec))
        names = ["street_diorama", "street_diorama"] if earlier else [
            "gallery_wall", "living_archive", "gallery_wall"]
        plan = {"schema": SCHEMA, "film_id": "first" if earlier or same_id else "next",
                "scene": path.name, "scene_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "shots": [{"shot_id": shot["id"], "archetype": archetype,
                           "action": "The study rectangle crosses the pinned disc."}
                          for shot, archetype in zip(spec["shots"], names)]}
        record = self.root / (name + "-staging.json")
        record.write_text(json.dumps(plan))
        return record

    def test_actual_new_mechanisms_and_settings_count_once(self):
        report = compare(self.write("new"), self.write("old", earlier=True))
        self.assertEqual(report["status"], "meets_planning_rule")
        self.assertEqual(report["new_archetypes"], ["gallery_wall", "living_archive"])
        self.assertEqual(report["new_showpieces"], ["torn_paper_rip", "z_rotation_sweep"])
        self.assertEqual([r["frame"] for r in report["current"]["showpiece_boundaries"]], [30, 90])

    def test_no_prior_and_same_film_do_not_prove_variety(self):
        current = self.write("edition", same_id=True)
        self.assertEqual(compare(current)["status"], "unverified_previous_film_unavailable")
        self.assertEqual(compare(current, self.write("prior", earlier=True))["status"], "same_film_not_a_comparison")

    def test_colour_or_staging_changes_do_not_replace_a_new_finish(self):
        result = compare(self.write("restyled", same_finish=True), self.write("archive", earlier=True))
        self.assertFalse(result["different_finish"])
        self.assertEqual(result["status"], "revise_choices")

    def test_repeated_staging_and_missing_shots_cannot_inflate_counts(self):
        current = self.write("repeat")
        plan = json.loads(current.read_text())
        plan["shots"][1]["archetype"] = "gallery_wall"
        current.write_text(json.dumps(plan))
        self.assertEqual(compare(current, self.write("previous", earlier=True))["status"], "revise_choices")
        plan["shots"].pop()
        current.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError, "per actual shot"):
            inventory(current)

    def test_changed_scene_and_duplicate_shot_ids_fail(self):
        current = self.write("changed")
        plan = json.loads(current.read_text())
        plan["shots"][1]["shot_id"] = "S1"
        current.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError, "actual ordered ID"):
            inventory(current)
        with (self.root / plan["scene"]).open("a") as stream:
            stream.write("\n")
        with self.assertRaisesRegex(ValueError, "identity changed"):
            inventory(current)


if __name__ == "__main__":
    unittest.main()
