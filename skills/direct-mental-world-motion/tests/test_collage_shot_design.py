"""Collage declarations/evidence integrity, never a rendered-quality certificate."""
import copy
from fractions import Fraction
import importlib.util
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("shot_design_legacy_fixtures", Path(__file__).with_name("test_shot_design.py"))
legacy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(legacy)
validator = legacy.validator


def speed_seam():
    return {"kind": "speed_blur", "coordinate_space": "master_pixels",
            "outgoing_vector": [160, 80], "incoming_vector": [80, 40],
            "outgoing_seconds": .22, "incoming_seconds": .25, "blur_px": 14}


def collage_manifest(name="z_rotation_sweep", operation="foreground_match_cut"):
    data = legacy.manifest()
    boundary = data["boundaries"][1]
    boundary.update(start_frame=52, end_frame=76, operation=operation,
                    execution={"name": name, "parameters": {}})
    boundary["handoff"]["kind"] = {"wipe": "edge", "iris": "aperture", "dissolve": "field"}.get(operation, "object")
    if operation in {"foreground_match_cut", "cut"}:
        boundary["seam"] = speed_seam()
    if operation == "passing":
        boundary["handoff"].update(owner="S03", persists_until_frame=88,
                                  incoming_role="The incoming curtain continues beside the revealed bridge.")
    if name == "torn_paper_rip":
        boundary["execution"]["parameters"] = {"incoming_hero_layer": "bridge-hero", "hero_start_frame": 62,
                                                   "duration_seconds": .44, "hero_delay_seconds": .08}
    elif name == "portal_flythrough":
        boundary["execution"]["parameters"] = {"portal_layer": "hollow-ring", "portal_start_scale": 1,
                                                   "portal_end_scale": 5.8, "inner_start_scale": 1,
                                                   "inner_end_scale": 1/5.8, "incoming_start_scale": 1}
    elif name == "silhouette_lens_wipe":
        boundary["execution"]["parameters"] = {"layer": "incoming-curtain", "persists_until_frame": 88,
                                                   "incoming_role": boundary["handoff"].get("incoming_role", "The incoming curtain remains beside the bridge.")}
    if name == "hard_beat_cut":
        boundary["execution"]["parameters"] = {"word_layer": "climax-word", "word": "WHY",
            "blank_frames": [57, 58, 59], "syllable_frame": 60,
            "source_layers": [{"shot_id": "S03", "layer_id": "climax-word"}]}
        boundary["seam"] = {"kind": "dry", "word": "WHY", "syllable_frame": 60}
        data["shots"][2]["copy"] = [{"id": "climax", "text": "WHY", "start_frame": 0,
                                      "end_frame": 12, "min_read_frames": 10}]
        data["shots"][2]["word_cues"] = [{"word": "WHY", "start_frame": 0, "end_frame": 5}]
    return data


def secondary_manifest(name):
    operation = sorted(validator.EXECUTION_OPERATIONS[name])[0]
    data = collage_manifest(name, operation)
    data["total_frames"] *= 4
    for row in data["shots"]+data["boundaries"]+data["read_holds"]:
        for field in ("start_frame", "end_frame", "cut_frame"):
            if field in row:
                row[field] *= 4
        if "handoff" in row:
            row["handoff"]["frame"] *= 4
    boundary = data["boundaries"][1]
    start, cut = boundary["start_frame"], boundary["cut_frame"]
    refs = lambda *pairs: [{"shot_id": sid, "layer_id": layer} for sid, layer in pairs]
    matched = {"outgoing_layer": "before-photo", "incoming_layer": "after-photo",
               "source_layers": refs(("S02", "before-photo"), ("S03", "after-photo"))}
    if name == "rack_focus_punch_in":
        p = {**matched, "blur_px": 14, "matched_source_path": "plates/shared-photo.png", "projected_scale_ratio": 2,
             "focus_frames": 9}
    elif name == "match_zoom_out":
        p = {**matched, "frame_layer": "picture-frame", "blur_px": 14, "matched_source_path": "plates/shared-photo.png",
             "projected_scale_ratio": .5, "frame_bounds_at_cut": [0, 0, 200, 200], "picture_bounds_at_cut": [50, 50, 150, 150]}
        p["source_layers"].append({"shot_id": "S03", "layer_id": "picture-frame"})
    elif name == "exponential_zoom_dive":
        p = {"anchor_layer": "hollow-eye", "anchor_at_cut": [100, 100], "zoom": 2.4, "blur_px": 14,
             "source_layers": refs(("S02", "hollow-eye"))}
    elif name == "crumple_toss":
        data.update(width=100, height=100)
        entry = (55+math.sqrt(55**2-4*80*5))/(2*80)
        p = {"container_back_layer": "bin-back", "occluder_layer": "bin-lip",
             "opening_box": [40, 35, 50, 20], "landing_box": [50, 60, 30, 30], "arc_height_px": 20,
             "crumple_seconds": .5, "toss_seconds": .8, "crumple_end_frame": start+15, "toss_end_frame": start+39,
             "container_entry_frame": start+15+entry*24,
             "fold_frames": [start+3*i for i in range(5)], "fold_scales": [1, .85, .65, .45, .20], "ball_scale": .13,
             "source_layers": refs(("S03", "bin-back"), ("S03", "bin-lip"))}
    elif name == "match_position_dissolve":
        p = {**matched, "outgoing_point": [.5, .3], "incoming_point": [.4, .3],
             "landmarks_at_cut": [[100, 100], [101, 100]], "landmark_error_px": 1}
    elif name == "anchor_locked_montage":
        names = [f"sheet-{i}" for i in range(4)]
        p = {"hero_layer": "locked-hero", "outgoing_hero_layer": "earlier-hero", "background_layers": names,
             "cadence": "fixed_six_frames", "jolt_scale": 1.16, "hero_corners_at_cut": [[20, 20], [80, 20], [80, 80], [20, 80]],
             "tick_frames": [cut+6*i for i in range(4)], "interval_frames": [6]*4, "cadence_end_frame": cut+24,
             "rounding": "Cumulative rational seconds rounded to nearest master frame, ties upward",
             "source_layers": refs(("S02", "earlier-hero"), ("S03", "locked-hero"), *(("S03", layer) for layer in names))}
    elif name == "match_object_transfer":
        p = {"transfer_count": 1, "source_layers": refs(("S02", "old-coin"), ("S03", "new-coin"))}
    elif name == "halftone_print_in":
        p = {"cell_px": 8, "blur_px": .6, "print_frames": [cut, cut+1, cut+2], "source_layers": [],
             "print_phases": [{"frame": cut+i, "name": name, "cell_multiplier": cell, "coverage": coverage, "blur_multiplier": blur}
                for i, (name, cell, coverage, blur) in enumerate((
                    ("coarse_impression", 1.5, 1., 1.), ("registered_ink", 1., .72, .5), ("fine_settlement", .65, .36, .25)))]}
    elif name == "hard_beat_cut":
        p = copy.deepcopy(boundary["execution"]["parameters"])
        p.update(blank_frames=[cut-3, cut-2, cut-1], syllable_frame=cut)
        boundary["seam"]["syllable_frame"] = cut
    else:
        p = {"source_layers": []}
    boundary["execution"]["parameters"] = p
    return data


def final_collage_manifest(root):
    data = legacy.final_manifest(root)
    evidence = data["evidence"]
    data = {**collage_manifest(), "evidence": evidence}
    render = evidence["render"]
    render["plan_sha256"] = validator.plan_digest(data)
    review = evidence["boundary_reviews"][1]
    review["samples"] = []
    for frame in (51, 60, 76):
        path = root / f"frames/collage_{frame}.png"
        path.write_text(f"Integrity-test bytes for declared collage boundary frame {frame}; not an image review")
        review["samples"].append({"path": str(path.relative_to(root)), "sha256": validator.file_digest(path),
                                   "frame": frame, "render_sha256": render["sha256"]})
    return data


class CollageShotDesignTests(unittest.TestCase):
    def invalid(self, data, text, **kwargs):
        report = validator.validate(data, **kwargs)
        self.assertEqual(report["status"], "invalid", report)
        self.assertTrue(any(text in error for error in report["errors"]), report)

    def test_mapping_matches_compositor_and_keeps_exact_six_meanings(self):
        from compositor.collage_transitions import EXECUTION_OPERATIONS
        self.assertEqual(validator.EXECUTION_OPERATIONS, EXECUTION_OPERATIONS)
        self.assertEqual(len(EXECUTION_OPERATIONS), 17)
        self.assertEqual(validator.OPERATIONS, {"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"})

    def test_cut_alias_is_explicit_and_does_not_mutate_the_hashed_plan(self):
        data = collage_manifest(operation="cut")
        before = copy.deepcopy(data)
        digest = validator.plan_digest(data)
        report = validator.validate(data)
        self.assertEqual(report["status"], "valid", report)
        self.assertEqual(data, before)
        self.assertEqual(validator.plan_digest(data), digest)
        self.assertEqual(report["visual_quality"], "not_certified")
        data["boundaries"][1].pop("execution")
        self.invalid(data, "unsupported transition operation")

    def test_semantic_execution_mapping_rejects_all_incompatible_meanings(self):
        for name, allowed in validator.EXECUTION_OPERATIONS.items():
            for operation in validator.OPERATIONS - allowed:
                with self.subTest(name=name, operation=operation):
                    self.invalid(collage_manifest(name, operation), "contradicts the six transition meanings")

    def test_legacy_boundary_cannot_acquire_an_undeclared_seam(self):
        data = legacy.manifest()
        data["boundaries"][1]["seam"] = speed_seam()
        self.invalid(data, "seam requires a named execution")

    def test_nonflash_cut_needs_seam_but_dissolve_sweep_does_not(self):
        data = collage_manifest()
        data["boundaries"][1].pop("seam")
        self.invalid(data, "requires a speed_blur seam")
        data = collage_manifest(operation="dissolve")
        self.assertEqual(validator.validate(data)["status"], "valid")
        data["boundaries"][1]["seam"] = speed_seam()
        self.invalid(data, "cut seam is only valid")

    def test_vector_lengths_may_differ_but_direction_cannot_reverse_or_turn(self):
        self.assertEqual(validator.validate(collage_manifest())["status"], "valid")
        for vector in ([-80, -40], [80, -40], [40, 80], [0, 1]):
            data = collage_manifest()
            data["boundaries"][1]["seam"]["incoming_vector"] = vector
            self.invalid(data, "same normalized direction")

    def test_zero_malformed_boolean_and_nonfinite_vectors_fail(self):
        for vector in ([0, 0], [True, 1], [], [1], [1, 2, 3], "right", [float("inf"), 1], [float("nan"), 0]):
            with self.subTest(vector=vector):
                data = collage_manifest()
                data["boundaries"][1]["seam"]["incoming_vector"] = vector
                self.assertEqual(validator.validate(data)["status"], "invalid")

    def test_coordinate_units_and_resolved_vectors_cannot_disagree(self):
        for field, value, error in (("coordinate_space", "incoming_local", "master_pixels"),
                                    ("incoming_unit", [1, 0], "normalized master-pixel vector"),
                                    ("outgoing_easing", "linear", "ANTICIPATE_EXIT_IN"),
                                    ("incoming_easing", "linear", "EXPO_OUT_SNAP")):
            data = collage_manifest()
            data["boundaries"][1]["seam"][field] = value
            self.invalid(data, error)

    def test_duration_ranges_and_real_available_frames_both_matter(self):
        for field, value in (("outgoing_seconds", .19), ("outgoing_seconds", .26),
                             ("incoming_seconds", .23), ("incoming_seconds", .27)):
            data = collage_manifest()
            data["boundaries"][1]["seam"][field] = value
            self.invalid(data, "permitted range")
        data = collage_manifest()
        data["boundaries"][1]["start_frame"] = 54
        self.invalid(data, "duration exceeds its authored boundary window")
        data = collage_manifest()
        data["boundaries"][1]["end_frame"] = 67
        self.invalid(data, "duration exceeds its authored boundary window")

    def test_positive_blur_and_distance_are_required(self):
        for field in ("blur_px", "distance_px"):
            for value in (0, -1, False, "14"):
                data = collage_manifest()
                data["boundaries"][1]["seam"][field] = value
                self.assertEqual(validator.validate(data)["status"], "invalid")

    def test_dry_cut_requires_actual_single_word_and_cue_at_cut(self):
        data = collage_manifest("hard_beat_cut")
        report = validator.validate(data)
        self.assertEqual(report["status"], "valid", report)
        for key in ("copy", "word_cues"):
            broken = copy.deepcopy(data)
            broken["shots"][2].pop(key)
            self.invalid(broken, "actual incoming shot")
        for field, value in (("word", "WHY NOW"), ("word", "HOW"), ("syllable_frame", 59), ("syllable_frame", True)):
            broken = copy.deepcopy(data)
            broken["boundaries"][1]["seam"][field] = value
            self.assertEqual(validator.validate(broken)["status"], "invalid")
        for key in ("copy", "word_cues"):
            broken = copy.deepcopy(data)
            broken["shots"][2][key][0]["start_frame"] = 1
            self.invalid(broken, "local frame 0")

    def test_second_visible_caption_or_cue_invalidates_dry_exception(self):
        for key, text_field in (("copy", "text"), ("word_cues", "word")):
            data = collage_manifest("hard_beat_cut")
            extra = copy.deepcopy(data["shots"][2][key][0])
            extra[text_field] = "AFTER"
            data["shots"][2][key].append(extra)
            self.invalid(data, "exactly one")

    def test_dry_exception_cannot_be_borrowed_by_another_execution(self):
        data = collage_manifest("hard_beat_cut")
        data["boundaries"][1]["execution"] = {"name": "z_rotation_sweep", "parameters": {}}
        self.invalid(data, "dry seam is reserved")
        data = collage_manifest("hard_beat_cut")
        data["boundaries"][1]["seam"] = speed_seam()
        self.invalid(data, "must use the authored dry exception")

    def test_new_records_do_not_waive_anchor_copy_or_uniqueness_gates(self):
        data = collage_manifest()
        data["boundaries"][1]["handoff"]["in_state"]["vx"] += .01
        self.invalid(data, "abrupt anchor reset")
        data = collage_manifest()
        data["boundaries"][0]["protected_copy"] = []
        self.invalid(data, "protected_copy must cover")
        data = collage_manifest()
        data["shots"][2]["design"] = copy.deepcopy(data["shots"][0]["design"])
        self.invalid(data, "reused tableau_key")

    def test_new_records_reject_unknown_fields_and_bad_types(self):
        for field, value in (("execution", []), ("execution", {"name": []}), ("seam", "speed_blur"), ("seam", {"kind": []})):
            data = collage_manifest()
            data["boundaries"][1][field] = value
            self.assertEqual(validator.validate(data)["status"], "invalid")
        for target in ("execution", "seam"):
            data = collage_manifest()
            data["boundaries"][1][target]["approved_exception"] = True
            self.invalid(data, "unsupported fields")

    def test_four_showpiece_plans_preserve_ordinary_semantics(self):
        for name, operation in (("torn_paper_rip", "wipe"), ("portal_flythrough", "iris"),
                                ("silhouette_lens_wipe", "passing"), ("z_rotation_sweep", "dissolve")):
            with self.subTest(name=name):
                report = validator.validate(collage_manifest(name, operation))
                self.assertEqual(report["status"], "valid", report)
                self.assertEqual(report["declared_execution_count"], 1)

    def test_portal_effective_scale_is_checked_at_both_ends(self):
        for field, value, fragment in (("inner_start_scale", .95, "effective-scale product"),
                                       ("inner_end_scale", .3, "effective-scale product"),
                                       ("incoming_start_scale", 1.45, "must equal 1"),
                                       ("portal_end_scale", .8, "aperture must enlarge")):
            data = collage_manifest("portal_flythrough", "iris")
            data["boundaries"][1]["execution"]["parameters"][field] = value
            self.invalid(data, fragment)
        data = collage_manifest("portal_flythrough", "iris")
        data["boundaries"][1]["execution"]["parameters"].pop("inner_end_scale")
        self.invalid(data, "required field missing")

    def test_tear_checks_physical_duration_and_real_hero_start(self):
        data = collage_manifest("torn_paper_rip", "wipe")
        data["boundaries"][1]["end_frame"] = 70
        self.invalid(data, "shorter than the physical tear")
        data = collage_manifest("torn_paper_rip", "wipe")
        data["boundaries"][1]["execution"]["parameters"]["hero_start_frame"] = 66
        self.invalid(data, "within one frame")
        data = collage_manifest("torn_paper_rip", "wipe")
        data["boundaries"][1]["execution"]["parameters"]["duration_seconds"] = .8
        self.invalid(data, "outside the permitted range")

    def test_silhouette_persistence_cannot_contradict_the_handoff(self):
        data = collage_manifest("silhouette_lens_wipe", "passing")
        data["boundaries"][1]["execution"]["parameters"]["persists_until_frame"] = 82
        self.invalid(data, "agree with its incoming-owned handoff")
        data = collage_manifest("silhouette_lens_wipe", "passing")
        data["boundaries"][1]["handoff"]["owner"] = "S02"
        self.invalid(data, "passing requires an incoming-owned")

    def test_parameter_types_and_unknown_parameters_fail_closed(self):
        for parameters in ({"degrees": True}, {"degrees": 81}, {"outgoing_scale": .8},
                           {"rotation_as_approved": True}, {"overscan_px": "160"}):
            data = collage_manifest()
            data["boundaries"][1]["execution"]["parameters"] = parameters
            self.assertEqual(validator.validate(data)["status"], "invalid")

    def test_all_thirteen_secondary_resolved_parameter_contracts_validate(self):
        heroes = {"torn_paper_rip", "portal_flythrough", "silhouette_lens_wipe", "z_rotation_sweep"}
        for name in validator.EXECUTION_OPERATIONS.keys() - heroes:
            with self.subTest(name=name):
                report = validator.validate(secondary_manifest(name))
                self.assertEqual(report["status"], "valid", report)

    def test_secondary_named_sources_cannot_switch_shots_or_layers(self):
        for name in ("rack_focus_punch_in", "exponential_zoom_dive", "crumple_toss", "anchor_locked_montage", "hard_beat_cut"):
            data = secondary_manifest(name)
            data["boundaries"][1]["execution"]["parameters"]["source_layers"][0]["layer_id"] = "unrelated-layer"
            self.invalid(data, "resolved source_layers")

    def test_matched_picture_and_landmark_arithmetic_rejects_false_measurements(self):
        data = secondary_manifest("match_zoom_out")
        data["boundaries"][1]["execution"]["parameters"]["frame_bounds_at_cut"] = [70, 70, 130, 130]
        self.invalid(data, "surround the complete picture")
        data = secondary_manifest("match_position_dissolve")
        data["boundaries"][1]["execution"]["parameters"]["landmarks_at_cut"][1] = [103, 100]
        self.invalid(data, "within two native pixels")
        data = secondary_manifest("match_position_dissolve")
        data["boundaries"][1]["execution"]["parameters"]["landmark_error_px"] = .1
        self.invalid(data, "agree with landmark_error_px")

    def test_discrete_execution_states_cannot_be_renamed_retimed_or_skipped(self):
        for name, field, value, error in (
                ("crumple_toss", "fold_frames", [208, 209, 210, 211, 212], "five declared folds"),
                ("crumple_toss", "fold_scales", [1, .8, .5, .4, .2], "must equal"),
                ("anchor_locked_montage", "tick_frames", [240, 247, 252, 258], "montage cadence"),
                ("halftone_print_in", "print_frames", [240, 241, 243], "first three incoming"),
                ("hard_beat_cut", "blank_frames", [236, 237, 238], "immediately before")):
            data = secondary_manifest(name)
            data["boundaries"][1]["execution"]["parameters"][field] = value
            self.invalid(data, error)

    def test_crumple_opening_and_descending_trajectory_are_concrete(self):
        data = secondary_manifest("crumple_toss")
        data.pop("width")
        self.invalid(data, "actual master width and height")
        for field, value, error in (("container_back_layer", "bin-lip", "distinct container back/front"),
                                    ("opening_box", [0, 35, 5, 20], "descending trajectory"),
                                    ("container_entry_frame", 230, "container_entry_frame"),
                                    ("ball_scale", .1, "ball_scale must match")):
            data = secondary_manifest("crumple_toss")
            data["boundaries"][1]["execution"]["parameters"][field] = value
            self.invalid(data, error)

    def test_halftone_declarations_cannot_repeat_one_print_state_three_times(self):
        data = secondary_manifest("halftone_print_in")
        phases = data["boundaries"][1]["execution"]["parameters"]["print_phases"]
        phases[1].update(cell_multiplier=1.5, coverage=1., blur_multiplier=1.)
        self.invalid(data, "three distinct coarse, registered and fine states")

    def test_resolved_parameter_schema_covers_every_execution(self):
        self.assertEqual(set(validator.EXECUTION_PARAMETERS), set(validator.EXECUTION_OPERATIONS))
        for name, rule in validator.EXECUTION_PARAMETERS.items():
            self.assertFalse(rule["additionalProperties"], name)
            self.assertTrue(set(rule["required"]) <= rule["properties"].keys(), name)

    def test_json_authoring_schema_matches_runtime_parameter_vocabulary(self):
        schema = json.loads((ROOT / "schemas/mental-world-shot-design.schema.json").read_text())
        self.assertEqual(schema["properties"]["schema"]["const"], validator.SCHEMA)
        for name, rule in validator.EXECUTION_PARAMETERS.items():
            self.assertEqual(schema["$defs"]["parameters_"+name], rule, name)
        self.assertEqual(len(schema["$defs"]["execution"]["oneOf"]), 17)
        self.assertNotIn("execution", schema["$defs"]["boundary"]["required"])
        self.assertNotIn("seam", schema["$defs"]["boundary"]["required"])

    def test_secondary_authored_keys_fit_resolved_schema_without_asset_ceiling(self):
        from compositor.collage_secondary import _PARAMETERS
        for name, keys in _PARAMETERS.items():
            self.assertTrue(keys <= validator.EXECUTION_PARAMETERS[name]["properties"].keys(), name)
        rule = validator.EXECUTION_PARAMETERS["anchor_locked_montage"]["properties"]
        for key in ("background_layers", "tick_frames", "interval_frames"):
            self.assertNotIn("maxItems", rule[key])

    def test_twelve_background_montage_is_limited_by_timeline_not_image_quota(self):
        data = secondary_manifest("anchor_locked_montage")
        boundary = data["boundaries"][1]
        boundary["end_frame"] = 330
        params = boundary["execution"]["parameters"]
        names = [f"sheet-{i}" for i in range(12)]
        params.update(background_layers=names, tick_frames=[240+6*i for i in range(12)],
                      interval_frames=[6]*12, cadence_end_frame=312)
        params["source_layers"] = params["source_layers"][:2]+[{"shot_id": "S03", "layer_id": layer} for layer in names]
        self.assertEqual(validator.validate(data)["status"], "valid")
        boundary["end_frame"] = 300
        self.invalid(data, "fit the transition window")

    def test_execution_source_must_be_in_actual_final_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_collage_manifest(root)
            source = data["evidence"]["sources"][0]
            data["boundaries"][1]["execution"]["sources"] = [{**source, "shot_id": "S02", "layer_id": "archive"}]
            data["evidence"]["render"]["plan_sha256"] = validator.plan_digest(data)
            report = validator.validate(data, "final", root)
            self.assertEqual(report["status"], "valid", report)
            data["boundaries"][1]["execution"]["sources"][0]["sha256"] = "f"*64
            data["evidence"]["render"]["plan_sha256"] = validator.plan_digest(data)
            self.invalid(data, "not in the verified final source inventory", stage="final", base_dir=root)

    def test_renderer_diagnostic_link_is_hashed_render_bound_and_not_a_quality_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_collage_manifest(root)
            path = root / "renderer-diagnostics.json"
            path.write_text(json.dumps({"scope": "synthetic integrity regression only", "covered": True}))
            artifact = {"path": path.name, "sha256": validator.file_digest(path),
                        "render_sha256": data["evidence"]["render"]["sha256"]}
            review = data["evidence"]["boundary_reviews"][1]
            review["execution_evidence"] = {"name": "z_rotation_sweep", "scope": "renderer_diagnostics", "record": artifact}
            report = validator.validate(data, "final", root)
            self.assertEqual(report["status"], "valid", report)
            self.assertEqual(report["visual_quality"], "not_certified")
            review["decision"] = "unverified"
            self.invalid(data, "reviews are unresolved", stage="final", base_dir=root)
            review["decision"] = "pass"
            artifact["render_sha256"] = "0"*64
            self.invalid(data, "another render hash", stage="final", base_dir=root)
            artifact["render_sha256"] = data["evidence"]["render"]["sha256"]
            path.write_text("changed after the retained diagnostic hash")
            self.invalid(data, "SHA-256 mismatch", stage="final", base_dir=root)

    def test_actual_execution_mutation_stales_final_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = final_collage_manifest(root)
            data["boundaries"][1]["execution"]["parameters"]["degrees"] = 30
            self.invalid(data, "plan_sha256 mismatch", stage="final", base_dir=root)

    def test_actual_renderer_resolved_record_enters_ledger_without_private_state(self):
        fixture_spec = importlib.util.spec_from_file_location("secondary_scene_fixtures", Path(__file__).with_name("test_collage_secondary.py"))
        fixture_module = importlib.util.module_from_spec(fixture_spec)
        fixture_spec.loader.exec_module(fixture_module)
        fixture = fixture_module.CollageSecondaryTests()
        fixture.setUp()
        try:
            from compositor.collage_transitions import resolved_execution
            authored = fixture.matched_scene("rack_focus_punch_in")
            for index, shot in enumerate(authored["shots"]):
                shot["id"] = f"S{index+1:02}"
            authored["transitions"][0].update(id="B01", **{"from": "S01", "to": "S02"})
            renderer = fixture.renderer(authored)
            item = renderer.scene["transitions"][0]
            resolved = resolved_execution(item)
            self.assertEqual(set(resolved), {"execution", "seam"})
            data = legacy.manifest()
            data.update(expected_shots=2, total_frames=190, width=160, height=120, read_holds=[])
            data["shots"] = data["shots"][:2]
            for shot, actual in zip(data["shots"], renderer.scene["shots"]):
                shot.update(start_frame=actual["start_frame"], end_frame=actual["end_frame"])
            boundary = data["boundaries"][0]
            boundary.update(start_frame=70, cut_frame=90, end_frame=150, protected_copy=[], **resolved)
            boundary["handoff"]["frame"] = 90
            data["boundaries"] = [boundary]
            report = validator.validate(data)
            self.assertEqual(report["status"], "valid", report)
            self.assertEqual(report["visual_quality"], "not_certified")
        finally:
            fixture.doCleanups()

    def test_all_seventeen_actual_renderer_records_satisfy_the_ledger_contract(self):
        """Cross-agent API gate, using compiled values rather than hand-built measurements."""
        def fixture_module(name, filename):
            spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        core = fixture_module("all_execution_core_fixtures", "test_collage_transitions.py")
        secondary = fixture_module("all_execution_secondary_fixtures", "test_collage_secondary.py")
        core_fixture = core.PhysicalExecutionTests()
        secondary_fixture = secondary.CollageSecondaryTests()
        core_fixture.setUp()
        secondary_fixture.setUp()
        self.addCleanup(core_fixture.doCleanups)
        self.addCleanup(secondary_fixture.doCleanups)

        # These are the same real scene builders used by the pixel regressions.
        # The one explicit z-sweep seam is also the existing authored fixture.
        z_sweep = core.scene("z_rotation_sweep", "cut")
        z_sweep["transitions"][0]["seam"] = core.seam()
        cases = [("tear", core.torn_scene(), core_fixture.root),
                 ("portal", core_fixture.portal_scene(), core_fixture.root),
                 ("silhouette", core_fixture.silhouette_scene(), core_fixture.root),
                 ("rotation_cut", z_sweep, core_fixture.root)]
        secondary_scenes = [
            ("rack", secondary_fixture.matched_scene("rack_focus_punch_in")),
            ("zoom_out", secondary_fixture.matched_scene("match_zoom_out")),
            ("dive", secondary_fixture.scene("exponential_zoom_dive", {"anchor_layer": "hero"})),
            ("crumple", secondary_fixture.crumple_scene()),
            ("torn_expand", secondary_fixture.solid_worlds("torn_paper_expand")),
            ("burnt", secondary_fixture.solid_worlds("burnt_edge_reveal")),
            ("brush", secondary_fixture.solid_worlds("brush_reveal")),
            ("page", secondary_fixture.solid_worlds("page_flip")),
            ("position", secondary_fixture.scene("match_position_dissolve", {
                "outgoing_layer": "hero", "incoming_layer": "hero",
                "outgoing_point": [.5, .5], "incoming_point": [.5, .5]})),
            ("montage_fixed", secondary_fixture.montage_scene()),
            ("montage_accelerating", secondary_fixture.montage_scene("accelerating", 6)),
            ("object", secondary_fixture.transfer_scene()),
            ("halftone", secondary_fixture.scene("halftone_print_in")),
            ("beat", secondary_fixture.hard_beat_scene()),
        ]
        cases += [(label, scene, secondary_fixture.root) for label, scene in secondary_scenes]
        from compositor.collage_transitions import resolved_execution
        from compositor.renderer import Renderer
        covered = set()
        completed = []
        for label, authored, asset_root in cases:
            name = authored["transitions"][0]["execution"]["name"]
            with self.subTest(execution=name, fixture=label):
                renderer = Renderer(authored, asset_root)
                item = renderer.scene["transitions"][0]
                resolved = resolved_execution(item)
                preserved = copy.deepcopy(resolved)
                self.assertEqual(set(resolved) - {"execution", "seam"}, set())
                boundary = {"id": "compiled-"+label, "from": item["from"], "to": item["to"],
                            "operation": item["type"], "start_frame": item["start_frame"],
                            "cut_frame": item["cut_frame"], "end_frame": item["end_frame"], **resolved}
                incoming = copy.deepcopy(renderer.scene["shots"][1])
                if name == "silhouette_lens_wipe":
                    # Author only the ledger ownership fields absent from the
                    # raster fixture, preserving its real declared owner/role.
                    params = resolved["execution"]["parameters"]
                    boundary["handoff"] = {"owner": incoming["id"], "incoming_role": params["incoming_role"],
                                           "persists_until_frame": params["persists_until_frame"]}
                elif name == "hard_beat_cut":
                    # Explicit synthetic authored cue, not an audio alignment
                    # claim. The word comes from the real visible text layer.
                    word_layer = item["execution"]["parameters"]["word_layer"]
                    word = next(layer["text"] for layer in incoming["layers"] if layer["id"] == word_layer)
                    incoming["copy"] = [{"id": "fixture-authored-word", "text": word,
                                         "start_frame": 0, "end_frame": 12, "min_read_frames": 12}]
                    incoming["word_cues"] = [{"word": word, "start_frame": 0, "end_frame": 4}]
                operation, errors, _ = validator.collage_contract(
                    boundary, incoming, Fraction(str(renderer.scene["fps"])),
                    (renderer.scene["width"], renderer.scene["height"]))
                self.assertEqual(errors, [], {"execution": name, "errors": errors, "resolved": resolved})
                self.assertEqual(operation, item["type"])
                self.assertEqual(resolved, preserved, "The ledger validator must not rewrite runtime measurements")
                covered.add(name)
                completed.append(label)
        self.assertEqual(covered, set(validator.EXECUTION_OPERATIONS))
        self.assertEqual(len(completed), 18, "All17 executions plus both montage cadence branches must compile")

    def test_source_identity_is_linked_unique_and_hashed(self):
        data = collage_manifest()
        source = {"shot_id": "S02", "layer_id": "archive", "path": "plates/archive.png", "sha256": "a"*64}
        data["boundaries"][1]["execution"]["sources"] = [source]
        self.assertEqual(validator.validate(data)["status"], "valid")
        for field, value in (("shot_id", "S01"), ("layer_id", ""), ("sha256", "A"*64)):
            broken = copy.deepcopy(data)
            broken["boundaries"][1]["execution"]["sources"][0][field] = value
            self.assertEqual(validator.validate(broken)["status"], "invalid")
        data["boundaries"][1]["execution"]["sources"].append(copy.deepcopy(source))
        self.invalid(data, "repeats a shot/layer identity")


if __name__ == "__main__":
    unittest.main()
