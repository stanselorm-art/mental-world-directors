"""Contract/evidence regressions. File fixtures test integrity, not media appearance."""
import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / "scripts" / "validate_shot_design.py"
SPEC = importlib.util.spec_from_file_location("shot_design", MODULE)
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)


def comparison(prior):
    return {"prior": prior,
            "composition_delta": "The upright container becomes a diagonal beam connecting two suspended masses.",
            "action_or_relationship_delta": "Accumulation becomes leverage: a small coin tips the heavier opposing mass.",
            "meaning_delta": "The image advances from elapsed time to the disproportionate agency of wealth."}


def manifest():
    designs = [
        {"tableau_key": "coin-time-vessel", "motif_group": "containers", "subject_roles": ["coin", "vessel"],
         "spatial_structure": "Coins stack vertically inside an upright vessel.", "dominant_action": "Coins accumulate until they overflow.",
         "meaning": "Money is accumulated time."},
        {"tableau_key": "coin-leverage-beam", "motif_group": "levers", "subject_roles": ["coin", "beam"],
         "spatial_structure": "A small coin and a large mass balance at opposite ends of a diagonal beam.", "dominant_action": "The small coin tips the beam.",
         "meaning": "Wealth changes the leverage of a purchase."},
        {"tableau_key": "coin-between-vessels", "motif_group": "containers", "subject_roles": ["coin", "vessel"],
         "spatial_structure": "A coin bridges two overturned vessels across an open gulf.", "dominant_action": "The coin spans the gulf while the vessels separate.",
         "meaning": "Assets create access across otherwise disconnected systems."},
    ]
    shots = []
    for i, design in enumerate(designs):
        design["focal_hierarchy"] = "The moving coin is the primary focus; its surrounding mechanism explains its role."
        design["shared_brand_material"] = "Spearix engraved silver, dark plum and obsidian"  # Reuse of material is allowed.
        design["layer_roles"] = {"background": "A vast archive frames wealth as accumulated agency.",
                                 "midground": "The mechanism expresses how the local economic system works.",
                                 "foreground": "The coin and its relation communicate this sentence's claim."}
        closest = "S01" if i == 2 else (f"S{i:02}" if i else None)
        earlier = sorted({f"S{i:02}", closest}) if i else []
        shots.append({"id": f"S{i + 1:02}", "start_frame": i * 30, "end_frame": (i + 1) * 30,
                      "script_unit": ["A dollar per second", "Prices become relative", "Assets create access"][i],
                      "design": design,
                      "audit": {"scope": "all_prior_shots", "compared_through": f"S{i:02}" if i else None,
                                "closest_prior": closest, "same_motif_prior": ["S01"] if i == 2 else [],
                                "comparisons": [comparison(x) for x in earlier]}})
    state = {"x": 0.5, "y": 0.5, "scale": 0.18, "vx": 0.1, "vy": 0.0,
             "scale_rate": 0.0, "rotation": 0.0, "omega": 0.0, "opacity": 1.0}
    boundaries = []
    for i in (1, 2):
        boundaries.append({"id": f"B{i:02}", "from": f"S{i:02}", "to": f"S{i + 1:02}",
                           "start_frame": i * 30 - 4, "cut_frame": i * 30, "end_frame": i * 30 + 4,
                           "operation": "foreground_match_cut", "semantic_cause": "The same unit of value acquires a different role.",
                           "motion_path": "The coin continues right while the new mechanism resolves behind it.",
                           "handoff": {"frame": i * 30, "kind": "object", "owner": "shared",
                                       "outgoing_anchor": "The coin's outer circular rim", "incoming_anchor": "The same rim in the new mechanism",
                                       "out_state": dict(state), "in_state": dict(state)},
                           "protected_copy": [{"id": "rate", "strategy": "persistent_overlay",
                                               "implementation": "Keep the rate above the changing mechanical layers with its transform unchanged."}] if i == 1 else []})
    return {"schema": validator.SCHEMA, "fps": 30, "total_frames": 90, "expected_shots": 3,
            "shots": shots, "read_holds": [{"id": "rate", "text": "$1 per second", "start_frame": 12, "end_frame": 44}],
            "boundaries": boundaries}


def final_manifest(root):
    data = manifest()

    def artifact(name, payload, frame=None, render_sha=None):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload.encode())
        item = {"path": name, "sha256": validator.file_digest(path)}
        if frame is not None:
            item["frame"] = frame
        if render_sha:
            item["render_sha256"] = render_sha
        return item

    sources = [artifact("src/Film.tsx", "test fixture source; no media is decoded by this validator")]
    render = artifact("out/Film.mp4", "test fixture movie bytes")
    render.update(plan_sha256=validator.plan_digest(data), sources_sha256=validator.sources_digest(sources))
    evidence = {"reviewer": "Regression fixture; this is not an artistic approval", "sources": sources, "render": render,
                "extraction": {"method": "Synthetic regression fixtures; this is not actual frame extraction",
                               "command": "test_shot_design.py:final_manifest writes deterministic fixture bytes",
                               "render_sha256": render["sha256"], "frame_basis": "zero_based_decoded_master_frame"},
                "shot_reviews": [], "boundary_reviews": []}
    for shot in data["shots"]:
        frames = [shot["start_frame"] + x for x in (1, 10, 24)]
        samples = [artifact(f"frames/{shot['id']}_{f}.png", f"fixture frame {f}", f, render["sha256"]) for f in frames]
        evidence["shot_reviews"].append({"id": shot["id"], "scope": "sampled_frames", "decision": "pass", "samples": samples,
                                         "key_frame": frames[1], "observation": "Three fixture samples represent the declared action states.",
                                         "comparison_observation": "The mechanism, arrangement and visible action differ from the nearest earlier design."})
    for boundary in data["boundaries"]:
        frames = [boundary["start_frame"] - 1, boundary["handoff"]["frame"], boundary["end_frame"]]
        samples = [artifact(f"frames/{boundary['id']}_{f}.png", f"fixture boundary frame {f}", f, render["sha256"]) for f in frames]
        evidence["boundary_reviews"].append({"id": boundary["id"], "scope": "sampled_frames", "decision": "pass", "samples": samples,
                                             "observation": "Fixture records the three exact boundary phases.",
                                             "copy_observation": "Held text has a separate persistent layer in the declared transition."})
    data["evidence"] = evidence
    return data


class ShotDesignTests(unittest.TestCase):
    def assert_invalid(self, data, fragment, **kwargs):
        report = validator.validate(data, **kwargs)
        self.assertEqual(report["status"], "invalid", report)
        self.assertTrue(any(fragment in e for e in report["errors"]), report)

    def test_distinct_shots_allow_same_material_and_recurring_object(self):
        report = validator.validate(manifest())
        self.assertEqual(report["status"], "valid", report)
        self.assertEqual(report["declared_all_prior_pairs"], 3)
        self.assertEqual(report["visual_quality"], "not_certified")

    def test_tier_finishing_and_documentary_metadata_cannot_waive_uniqueness(self):
        data = manifest()
        data.update(style_mode="documentary", production_tier="B",
                    finishing={"grain": {"strength": 0.01}, "motion_blur": {"subframes": 5}})
        self.assertEqual(validator.validate(data)["status"], "valid")
        data["shots"][2]["design"] = copy.deepcopy(data["shots"][0]["design"])
        data["shots"][2]["design"]["tableau_key"] = "retitled-and-regraded"
        self.assert_invalid(data, "repeated subject/spatial tableau")

    def test_all_six_meanings_preserve_strict_declared_handoff_states(self):
        for operation in ("fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"):
            with self.subTest(operation=operation):
                data = manifest()
                boundary = data["boundaries"][0]
                boundary["operation"] = operation
                boundary["handoff"]["kind"] = {"fade": "field", "iris": "aperture"}.get(operation, "object")
                if operation == "passing":
                    boundary["handoff"].update(owner="S02", incoming_role="The incoming beam opens the new mechanism.", persists_until_frame=50)
                self.assertEqual(validator.validate(data)["status"], "valid")
                boundary["handoff"]["in_state"]["x"] += 0.000001
                self.assert_invalid(data, "abrupt anchor reset")

    def test_quality_scores_cannot_replace_missing_final_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = final_manifest(Path(tmp))
            data["evidence"]["quality_report"] = {"status": "technical_pass", "scores": {"finishing": 5}}
            data["evidence"]["shot_reviews"][0]["decision"] = "unverified"
            self.assert_invalid(data, "reviews are unresolved", stage="final", base_dir=Path(tmp))

    def test_renamed_tableau_with_camera_variant_fails(self):
        data = manifest()
        data["shots"][2]["design"] = copy.deepcopy(data["shots"][0]["design"])
        data["shots"][2]["design"].update(tableau_key="new-macro-name", camera="macro orbit", crop="tight")
        self.assert_invalid(data, "repeated subject/spatial tableau")

    def test_copy_number_color_swap_cannot_create_new_shot(self):
        data = manifest()
        data["shots"][2]["design"] = copy.deepcopy(data["shots"][0]["design"])
        data["shots"][2]["design"].update(copy="$1 billion", color="red")
        self.assert_invalid(data, "reused tableau_key")

    def test_cosmetic_whitespace_case_and_role_order_do_not_evade_check(self):
        data = manifest()
        prior = data["shots"][0]["design"]
        data["shots"][2]["design"].update(subject_roles=[" VESSEL ", "COIN"], spatial_structure="  " + prior["spatial_structure"].upper())
        self.assert_invalid(data, "repeated subject/spatial tableau")

    def test_nonadjacent_motif_inventory_is_required(self):
        data = manifest()
        data["shots"][2]["audit"]["same_motif_prior"] = []
        self.assert_invalid(data, "same_motif_prior")

    def test_all_prior_coverage_and_closest_comparison_required(self):
        data = manifest()
        data["shots"][2]["audit"]["compared_through"] = "S01"
        data["shots"][2]["audit"]["comparisons"] = [comparison("S02")]
        self.assert_invalid(data, "audit must cover all prior")
        self.assert_invalid(data, "missing comparisons")

    def test_missing_boundary_and_gap_fail(self):
        data = manifest()
        data["boundaries"].pop()
        data["shots"][1]["start_frame"] += 1
        self.assert_invalid(data, "N-1")
        self.assert_invalid(data, "timeline gap/overlap")

    def test_duplicate_shot_id_and_count_mismatch_fail(self):
        data = manifest()
        data["shots"][2]["id"] = "S01"
        self.assert_invalid(data, "duplicate shot ID")
        self.assert_invalid(manifest(), "approved formula count", expected_shots=4)

    def test_anchor_reset_in_each_motion_dimension_fails(self):
        for key in validator.STATE:
            with self.subTest(key=key):
                data = manifest()
                data["boundaries"][0]["handoff"]["in_state"][key] += -0.1 if key == "opacity" else 0.1
                self.assert_invalid(data, "abrupt anchor reset")

    def test_missing_copy_protection_fails(self):
        data = manifest()
        data["boundaries"][0]["protected_copy"] = []
        self.assert_invalid(data, "protected_copy must cover")

    def test_passing_requires_incoming_owned_persistent_element(self):
        data = manifest()
        boundary = data["boundaries"][0]
        boundary["operation"] = "passing"
        self.assert_invalid(data, "passing requires")
        boundary["handoff"].update(owner="S02", incoming_role="The beam becomes the incoming scene's load-bearing bridge.", persists_until_frame=50)
        self.assertEqual(validator.validate(data)["status"], "valid")

    def test_old_ledger_blank_design_and_nonfinite_data_fail_closed(self):
        self.assert_invalid({"shots": [{"id": "S01"}]}, "old ledgers")
        for value in ("", "unique", None):
            data = manifest()
            data["shots"][0]["design"]["meaning"] = value
            self.assert_invalid(data, "concrete, nonblank")
        data = manifest()
        data["shots"][0]["camera"] = float("nan")
        self.assert_invalid(data, "finite JSON")

    def test_malformed_enums_are_errors_not_exceptions(self):
        for key in ("kind", "owner"):
            data = manifest()
            data["boundaries"][0]["handoff"][key] = []
            self.assertEqual(validator.validate(data)["status"], "invalid")
        data = manifest()
        data["boundaries"][0]["operation"] = []
        self.assert_invalid(data, "unsupported transition")

    def test_malformed_boundary_identity_and_pair_fail_cleanly(self):
        for field in ("id", "from", "to"):
            for value in (None, [], {"wrong": "type"}):
                with self.subTest(field=field, value=value):
                    data = manifest()
                    data["boundaries"][0][field] = value
                    self.assertEqual(validator.validate(data)["status"], "invalid")

    def test_final_hash_evidence_passes_without_claiming_visual_quality(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = validator.validate(final_manifest(Path(tmp)), "final", Path(tmp))
            self.assertEqual(report["status"], "valid", report)
            self.assertEqual(report["recorded_review_scopes"], ["sampled_frames"])
            self.assertEqual(report["visual_quality"], "not_certified")

    def test_missing_final_evidence_fails(self):
        self.assert_invalid(manifest(), "source-file hashes", stage="final")

    def test_failed_unverified_or_missing_review_decision_is_unresolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for key in ("shot_reviews", "boundary_reviews"):
                for decision in ("fail", "unverified", None):
                    data = final_manifest(root)
                    data["evidence"][key][0]["decision"] = decision
                    self.assert_invalid(data, "reviews are unresolved", stage="final", base_dir=root)

    def test_source_file_hash_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_manifest(root)
            (root / "src/Film.tsx").write_text("changed after export")
            self.assert_invalid(data, "SHA-256 mismatch", stage="final", base_dir=root)

    def test_stale_plan_and_render_links_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_manifest(root)
            data["shots"][0]["design"]["meaning"] = "Updated proposition after export."
            self.assert_invalid(data, "plan_sha256 mismatch", stage="final", base_dir=root)
            data = final_manifest(root)
            data["evidence"]["shot_reviews"][0]["samples"][0]["render_sha256"] = "0" * 64
            self.assert_invalid(data, "another render hash", stage="final", base_dir=root)

    def test_extraction_provenance_and_frame_basis_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_manifest(root)
            data["evidence"].pop("extraction")
            self.assert_invalid(data, "zero_based_decoded_master_frame", stage="final", base_dir=root)
            data = final_manifest(root)
            data["evidence"]["extraction"]["frame_basis"] = "rounded_seconds"
            self.assert_invalid(data, "zero_based_decoded_master_frame", stage="final", base_dir=root)

    def test_boundary_before_during_after_and_full_review_coverage_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_manifest(root)
            data["evidence"]["boundary_reviews"][0]["samples"].pop(1)
            self.assert_invalid(data, "before/handoff/after", stage="final", base_dir=root)
            data["evidence"]["shot_reviews"].pop()
            self.assert_invalid(data, "missing reviews", stage="final", base_dir=root)

    def test_repeated_keyframe_evidence_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_manifest(root)
            first, second = data["evidence"]["shot_reviews"][:2]
            duplicate = copy.deepcopy(first["samples"][1])
            duplicate["frame"] = second["key_frame"]
            second["samples"][1] = duplicate
            self.assert_invalid(data, "key-frame evidence reused", stage="final", base_dir=root)

    def test_playback_label_requires_covering_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_manifest(root)
            review = data["evidence"]["boundary_reviews"][0]
            review["scope"] = "playback"
            self.assert_invalid(data, "playback clip", stage="final", base_dir=root)
            review["clip"] = {**data["evidence"]["render"], "render_sha256": data["evidence"]["render"]["sha256"],
                              "start_frame": 0, "end_frame": 90}
            report = validator.validate(data, "final", root)
            self.assertEqual(report["status"], "valid", report)
            self.assertEqual(report["recorded_review_scopes"], ["playback", "sampled_frames"])


if __name__ == "__main__":
    unittest.main()
