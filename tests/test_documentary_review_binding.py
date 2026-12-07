"""Explicit observation integrity, using labelled synthetic PNG fixtures."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import tempfile
import unittest

from PIL import Image

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("documentary_review_binding_tests", REPO / "examples/documentary-demo/bind_review.py")
review = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review)


class ReviewBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="explicit-native-review-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.movie_hash = "a" * 64
        shots, boundaries, shot_notes, boundary_notes, frame_ids = [], [], [], [], set()
        for i in range(3):
            identity = f"S{i+1:02}"
            samples = [i * 30 + value for value in (1, 10, 24)]
            frame_ids.update(samples)
            shots.append({"id": identity, "start_frame": i * 30, "end_frame_exclusive": (i+1)*30,
                          "key_frame": samples[1], "states": [{"frame": frame} for frame in samples]})
            shot_notes.append({"id": identity, "decision": "pass", "key_frame": samples[1],
                "inspected_frame_ids": samples, "observation": "Synthetic test observation; no film was inspected.",
                "comparison_observation": "Fixture records distinct per-shot images; no aesthetic judgement."})
        for i in (1, 2):
            identity = f"B{i:02}"
            samples = list(range(i * 30 - 5, i * 30 + 5))
            frame_ids.update(samples)
            boundaries.append({"id": identity, "extracted_inclusive_range": [samples[0], samples[-1]]})
            boundary_notes.append({"id": identity, "decision": "pass", "inspected_frame_ids": samples,
                "observation": "Synthetic full-window test record; no playback approval.",
                "copy_observation": "Fixture carries no real protected copy."})
        frames = []
        for frame in sorted(frame_ids):
            path = self.root / f"frame-{frame}.png"
            Image.new("RGB", (16, 9), (frame, 70, 150)).save(path)
            frames.append({"frame": frame, "file": path.name, "sha256": review.digest(path), "width": 16, "height": 9})
        self.index = {"schema": "mental-world-review-extraction/1", "status": "extracted_only",
            "source": {"video_sha256": self.movie_hash, "width": 16, "height": 9},
            "extraction": {"full_resolution": True, "geometry": "Native decoded dimensions; no resize or crop"},
            "frames": frames, "shots": shots, "boundaries": boundaries}
        self.notes = {"schema": "documentary-native-review/1", "reviewer": "Synthetic unit-test fixture",
                      "movie_sha256": self.movie_hash, "shot_reviews": shot_notes, "boundary_reviews": boundary_notes}

    def bind(self):
        return review.bind_observations(self.notes, self.index, self.root, self.movie_hash)

    def test_complete_explicit_notes_bind_without_creating_a_playback_or_listening_claim(self):
        result = self.bind()
        self.assertEqual(result["inspection_coverage"]["explicitly_inspected_frames"], len(self.index["frames"]))
        self.assertEqual(result["inspection_coverage"]["listening"], "unverified")
        self.assertEqual(result["inspection_coverage"]["continuous_playback"], "unverified")
        self.assertTrue(all(row["scope"] == "sampled_frames" for row in result["shot_reviews"]))

    def test_failed_and_unverified_findings_are_preserved_exactly(self):
        self.notes["shot_reviews"][1]["decision"] = "fail"
        self.notes["boundary_reviews"][0]["decision"] = "unverified"
        result = self.bind()
        self.assertEqual(result["shot_reviews"][1]["decision"], "fail")
        self.assertEqual(result["boundary_reviews"][0]["decision"], "unverified")

    def test_a_contact_sheet_subset_cannot_stand_in_for_the_full_boundary_window(self):
        self.notes["boundary_reviews"][0]["inspected_frame_ids"].pop(3)
        with self.assertRaisesRegex(ValueError, "complete native boundary"):
            self.bind()

    def test_all_selected_shot_states_must_be_explicitly_inspected(self):
        self.index["shots"][0]["states"].append({"frame": 25})
        with self.assertRaisesRegex(ValueError, "shot-state images remain uninspected"):
            self.bind()

    def test_missing_or_uninspected_key_frame_cannot_be_inferred(self):
        del self.notes["shot_reviews"][0]["key_frame"]
        with self.assertRaisesRegex(ValueError, "selected key frame"):
            self.bind()

    def test_changed_png_or_movie_hash_invalidates_the_observations(self):
        self.notes["movie_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "actual movie hash"):
            self.bind()
        self.notes["movie_sha256"] = self.movie_hash
        (self.root / self.index["frames"][0]["file"]).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Missing or changed"):
            self.bind()

    def test_resized_rehashed_image_is_not_native_evidence(self):
        row = self.index["frames"][0]
        path = self.root / row["file"]
        Image.new("RGB", (8, 5)).save(path)
        row["sha256"] = review.digest(path)
        with self.assertRaisesRegex(ValueError, "native RGB PNG"):
            self.bind()

    def test_blank_or_omitted_observations_do_not_become_automatic_passes(self):
        self.notes["shot_reviews"][0]["comparison_observation"] = " "
        with self.assertRaisesRegex(ValueError, "literal observation"):
            self.bind()

    def test_traversal_in_an_index_is_refused_before_reading_external_files(self):
        self.index["frames"][0]["file"] = "../outside.png"
        with self.assertRaisesRegex(ValueError, "confined relative"):
            self.bind()


if __name__ == "__main__":
    unittest.main()
