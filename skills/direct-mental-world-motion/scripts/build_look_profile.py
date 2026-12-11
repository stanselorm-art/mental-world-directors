#!/usr/bin/env python3
"""Build a complete, licensed, offline brand look and its measured colour grade."""
# Optional collage recipes adapted from Paul Dantas (2026), MIT, pinned at
# c2c32f4f26680fad736008cfea066403c24473c7, references/02-colors-and-looks.md
# and scripts/style_grade.py under skills/documentary-collage-motion/.
# Full notice: third_party/documentary-collage-motion/LICENSE; SOURCE_NOTES.md.
# Optional type guidance follows the same source's 05-typography-and-modules.md.
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile

from asset_manifest import confined_file, file_sha256
from brand_engine import BrandEngineError, run as run_brand_engine, runtime_provenance
from compositor.finishing import resolved_settings, numeric_grade
from look_profile import (CRAFT, FONT_ROLES, NEUTRAL_PALETTE, PALETTE_ROLES,
    ProfileError, color_rgb, contrast_ratio, leaves, read_json, repair_style,
    rgb_hex, semantic_leaves, strict_json_loads, validate_profile, validate_svg,
    LOOK_PRESETS, CADENCES, look_variants, reconcile_calibration)
from make_brand_grade import generate_grade

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CATALOG = REPO_ROOT / "assets/fonts/catalog.json"
DEFAULT_COLLAGE_CATALOG = REPO_ROOT / "assets/fonts/collage-catalog.json"
ENGINE = Path(__file__).with_name("brand_engine_cli.cjs")
STYLE_SECTIONS = ("palette", "textures", "finishing", "motion", "transition_preferences", "component_skin", "sound", "thumbnail")
KIT_KEYS = {"sound_palette", "marks_per_minute", "copy_budget", "speech_wps", "schema", "name", "fictional", "brand", "archetypes", "worlds", "journey", "palette", "fonts", "textures", "finishing", "motion", "transition_preferences", "component_skin", "sound", "thumbnail", "grade_options", "logo", "description", "guidelines", "brand_role", "subject", "look_preset", "cadence", "cadence_phase", "era_split", "collage_typography"}
ENGINE_KEYS = {"name", "archetypes", "worlds", "journey", "brightness", "saturation", "neutral_world", "primary_font", "secondary_font", "aesthetics", "approved_aesthetic_override", "hue_mode", "hues", "expression_weights", "expression_weight_units"}


def _json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def _input(value, label):
    if value is None:
        return None, Path.cwd(), None
    if isinstance(value, (str, Path)):
        path = Path(value).resolve()
        data = read_json(path)
        root, reference = path.parent, str(path)
    elif isinstance(value, dict):
        # In-memory kits deliberately resolve local asset paths against cwd.
        data = strict_json_loads(_json_bytes(value))
        root, reference = Path.cwd(), "in-memory " + label
    else:
        raise ProfileError(f"{label} must be a local JSON path or object")
    if not isinstance(data, dict):
        raise ProfileError(f"{label} must be a JSON object")
    return data, root, reference


def _merge(target, incoming, prefix=""):
    if not isinstance(incoming, dict):
        raise ProfileError(f"{prefix or 'style'} must be an object")
    for key, value in incoming.items():
        if key not in target:
            raise ProfileError(f"Unknown style field: {prefix}/{key}")
        if isinstance(target[key], dict):
            _merge(target[key], value, prefix + "/" + key)
        else:
            target[key] = deepcopy(value)


def _base_profile(project_bpm):
    if isinstance(project_bpm, bool) or not isinstance(project_bpm, (int, float)) or not math.isfinite(project_bpm) or project_bpm <= 0:
        raise ProfileError("Project BPM must be a finite positive number; pass the approved project value")
    finish = resolved_settings()
    finish["halation"]["color"] = NEUTRAL_PALETTE["paper"]
    return {"schema": "documentary-look-profile/1",
        "brand": {"name": "Documentary Grade default", "fictional": True, "archetypes": [], "worlds": [], "journey": None, "logo": None, "identity_source": "neutral_default"},
        "palette": deepcopy(NEUTRAL_PALETTE), "brand_colors": list(NEUTRAL_PALETTE.values()), "fonts": {},
        "textures": {"paper_kind": "parchment", "surface": "paper", "edge": "clean", "grain_character": "fine", "strength": .025},
        "finishing": finish, "grade": {},
        "motion": {"easing": "ease_in_out_cubic", "overshoot": 0, "speed": 1, "highlight_style": "swipe", "transition_seconds": .5},
        "transition_preferences": ["dissolve", "passing", "foreground_match_cut"],
        "component_skin": {"corner_radius": 3, "line_width": 2, "padding": 24, "tracking": 0, "line_spacing": 1.15, "icon_style": "line", "shadow_opacity": .22},
        "sound": {"genre": "minimal documentary score", "instruments": ["piano", "soft pad", "wood percussion"], "timbre": "soft organic", "reverb_space": "small studio", "bpm": project_bpm, "voice_gain_db": 0, "music_gain_db": -10, "sfx_gain_db": -8, "ambience_gain_db": -20, "sfx_brightness": .45, "sfx_pitch": 1, "reverb_delay_ms": 45, "reverb_decay": .12, "score_density": .35, "sting_notes": [0, 7, 12], "rhythm_division": 2, "sfx_parameters": {}},
        "thumbnail": {"background_role": "base", "text_role": "ink", "accent_role": "primary_accent", "hero_treatment": "paper_object", "max_words": 4, "display_weight": "heavy"},
        "craft": deepcopy(CRAFT), "provenance": {}, "overrides": [], "adjustments": [],
        "source_resolution": {"method": "neutral_default", "original_palette": {}, "snapshots": [], "font_substitutions": [], "notice": "No brand supplied: explicit Documentary Grade default; no company identity is inferred"}}


def _mapped_style(archetypes, worlds):
    """Documented material/personality interpretation; never palette arithmetic."""
    out = {}
    world = next((name for name in worlds if name != "Neutral"), "Neutral")
    materials = {"Neutral": {"paper_kind": "parchment", "surface": "paper", "edge": "clean", "grain_character": "fine", "strength": .025},
        "Fantasy": {"paper_kind": "parchment", "surface": "velvet", "edge": "die_cut", "grain_character": "fine", "strength": .04},
        "Sci-Fi": {"paper_kind": "glossy", "surface": "glass", "edge": "clean", "grain_character": "fine", "strength": .018},
        "X-Punk": {"paper_kind": "newsprint", "surface": "metal", "edge": "torn", "grain_character": "coarse", "strength": .065},
        "Horror": {"paper_kind": "kraft", "surface": "concrete", "edge": "torn", "grain_character": "coarse", "strength": .06}}
    if world not in materials:
        raise ProfileError(f"Unknown world {world!r}; use a canonical brand-engine world")
    out["textures"] = materials[world]
    primary = archetypes[0] if archetypes else None
    if primary in {"Ruler", "Sage", "Lover"}:
        out.update(motion={"easing": "ease_in_out_quint", "overshoot": 0, "speed": .75, "highlight_style": "swipe", "transition_seconds": .8}, finishing={"grain": {"strength": .006, "size": .8}, "halation": {"strength": .025}, "vignette": {"strength": .14}}, sound={"genre": "chamber documentary", "instruments": ["piano", "strings", "wood percussion"], "timbre": "organic", "reverb_space": "hall", "sfx_brightness": .3, "sfx_pitch": .85, "reverb_delay_ms": 90, "reverb_decay": .28, "score_density": .25, "sting_notes": [0, 7, 12], "rhythm_division": 1})
    elif primary in {"Outlaw", "Hero"}:
        out.update(motion={"easing": "ease_out_cubic", "overshoot": .08, "speed": 1.4, "highlight_style": "box", "transition_seconds": .3}, finishing={"grain": {"strength": .018, "size": 1.8}, "vignette": {"strength": .2}, "aberration_px": .65}, sound={"genre": "percussive electronic", "instruments": ["synth", "pulse", "percussion"], "timbre": "metallic digital", "reverb_space": "tight room", "sfx_brightness": .8, "sfx_pitch": 1.2, "reverb_delay_ms": 25, "reverb_decay": .1, "score_density": .7, "sting_notes": [0, 7, 3, 12], "rhythm_division": 4})
    elif primary == "Jester":
        out.update(motion={"easing": "ease_out_cubic", "overshoot": .12, "speed": 1.3, "highlight_style": "scale_pop", "transition_seconds": .35}, sound={"genre": "playful percussive", "instruments": ["mallet", "wood percussion", "bass"], "timbre": "bright wood", "reverb_space": "studio", "sfx_brightness": .65, "sfx_pitch": 1.2, "score_density": .6, "sting_notes": [0, 4, 7, 12], "rhythm_division": 4})
    elif primary == "Magician":
        out.update(motion={"easing": "ease_in_out_quint", "overshoot": .02, "speed": .9, "highlight_style": "glow", "transition_seconds": .7}, transition_preferences=["iris", "passing", "dissolve"], sound={"genre": "atmospheric documentary", "instruments": ["glass pad", "piano", "soft percussion"], "timbre": "resonant", "reverb_space": "large chamber", "reverb_delay_ms": 130, "reverb_decay": .35, "score_density": .3, "sting_notes": [0, 7, 14], "rhythm_division": 2})
    return out


def _run_engine(descriptor):
    payload = {key: deepcopy(value) for key, value in descriptor.items() if key in ENGINE_KEYS}
    try:
        data = run_brand_engine(payload)
    except BrandEngineError as exc:
        raise ProfileError("Brand engine rejected the confirmed descriptor: " + str(exc)) from exc
    if data.get("status") != "ok":
        raise ProfileError("The exact ordered brand-engine preset is unavailable; confirm a supported descriptor instead of inventing colours")
    return data, payload


def _engine_palette(engine):
    colors = {row["key"]: row["hex"] for row in engine["palette"]["colours"]}
    palette = {"base": colors["black"], "ink": colors["white"], "primary_accent": colors["primary"], "secondary_accent": colors["secondary"], "warning": colors["tertiary"], "paper": colors["white"], "paper_ink": colors["black"]}
    palette["accent_ink"] = max((colors["black"], colors["white"]), key=lambda c: contrast_ratio(c, palette["primary_accent"]))
    return palette


def _record_origins(origins, section, value, kind, reference, reason):
    for pointer, _ in leaves(value, "/" + section):
        origins[pointer] = {"kind": kind, "reference": reference, "reason": reason}


def _catalog(path):
    data, root, reference = _input(path or DEFAULT_CATALOG, "font catalog")
    if data.get("schema") != "documentary-font-catalog/1" or not isinstance(data.get("fonts"), dict) or not isinstance(data.get("defaults"), dict):
        raise ProfileError("Font catalog must use documentary-font-catalog/1 with fonts and defaults")
    return data, root, reference


def _collage_catalog(path):
    from compositor.collage_typography import CATALOG_SCHEMA, COLLAGE_FONT_ROLES
    catalog, root, reference = _input(path or DEFAULT_COLLAGE_CATALOG, "collage font catalog")
    if (catalog.get("schema") != CATALOG_SCHEMA or not isinstance(catalog.get("fonts"), dict)
            or not isinstance(catalog.get("defaults"), dict) or set(catalog["defaults"]) != set(COLLAGE_FONT_ROLES)
            or any(identity not in catalog["fonts"] for identity in catalog["defaults"].values())):
        raise ProfileError("Collage font catalog needs its separate schema and a real default for every role")
    return catalog, root, reference


def _add_collage_fonts(profile, requests, *, source_kind, source_reference, source_root,
                       stage, asset_dir, base_catalog, base_root, role_catalog, engine, origins):
    from compositor.collage_typography import COLLAGE_FONT_ROLES, choose_role, check_font_record, typography_defaults
    catalog, catalog_root, catalog_reference = role_catalog
    profile["collage_typography"] = typography_defaults()
    _record_origins(origins, "collage_typography", profile["collage_typography"], "derived",
                    "references/brand-look-system.md#collage-typography-roles",
                    "Opt-in role guidance from the pinned typography reference, scaled to master dimensions at use time")
    records = {}
    explicit_base = {role for role in FONT_ROLES if requests.get(role) is not None}
    for role in COLLAGE_FONT_ROLES:
        request = requests.get(role)
        if request is None:
            record, root, resolution = choose_role(role, catalog, catalog_root,
                bound_fonts=profile["fonts"], bound_root=stage, explicit_base_roles=explicit_base, engine=engine)
            if resolution["method"] == "closest_eligible_local_OFL_role":
                kind, reference = "substitution", catalog_reference
                profile["source_resolution"]["font_substitutions"].append(deepcopy(resolution))
            else:
                kind, reference = "derived", "/fonts/" + resolution["source_role"]
            reason = resolution["reason"]
        else:
            if isinstance(request, str):
                if request in catalog["fonts"]:
                    record, root = catalog["fonts"][request], catalog_root
                elif request in base_catalog["fonts"]:
                    record, root = base_catalog["fonts"][request], base_root
                else:
                    raise ProfileError("Unknown local collage font catalog ID: " + request)
            else:
                record, root = request, source_root
            kind, reference = source_kind, source_reference
            reason = "Explicitly supplied licensed brand face for this role; real file traits verified"
            resolution = {"role": role, "method": "explicit_brand_role", "reason": reason}
        bundled = _bundle_record(record, root, stage, asset_dir, role)
        try:
            actual = check_font_record(bundled, stage, role, fallback=kind == "substitution")
        except (KeyError, OSError, ValueError) as exc:
            raise ProfileError(role + ": " + str(exc)) from exc
        # Existing font records may omit optional metadata. Populate the actual
        # face properties on new roles only; never rewrite the base three.
        for field in ("family", "style", "font_version", "copyright"):
            bundled[field] = actual[field]
        resolution.update(selected_family=actual["family"], selected_sha256=actual["sha256"], actual_traits=actual)
        profile["fonts"][role] = bundled
        records[role] = resolution
        _record_origins(origins, "fonts/" + role, bundled, kind, reference, reason)
    profile["source_resolution"]["collage_font_resolution"] = records
    _snapshot(profile, stage, asset_dir, "collage-font-catalog", catalog)


def _font_choice(role, catalog, engine, engine_input, selection_cache):
    available = [(identifier, record) for identifier, record in catalog["fonts"].items() if record.get("license") == "OFL-1.1"]
    if not available:
        raise ProfileError("No locally licensed OFL font is available for fallback; supply local licensed brand fonts")
    default_id = catalog["defaults"].get(role)
    if engine is None:
        if default_id not in dict(available):
            raise ProfileError(f"The neutral {role} font must have an OFL-1.1 notice")
        return default_id, {"role": role, "method": "explicit neutral OFL catalog default", "selected_id": default_id, "reason": "No confirmed engine font descriptor; a neutral default is disclosed"}
    matching_role = "secondary" if role == "text" else "primary"
    shortlist = engine["fonts"][matching_role]["candidates"]
    ranks = {row["fontName"].casefold(): i for i, row in enumerate(shortlist)}
    ordered = engine["fonts"]["selectedOrderedArchetypes"]
    worlds = engine["state"]["worlds"]
    rows = []
    for identifier, font in available:
        family = font.get("family", "")
        if family not in selection_cache:
            query = {**engine_input, "primary_font": family, "secondary_font": family}
            probe, _ = _run_engine(query)
            selection_cache[family] = probe["fonts"]["confirmedPrimary"]
        returned = selection_cache[family]
        evidence = returned.get("catalogueEvidence", {})
        if returned.get("specialPurpose") or (role == "text" and evidence and not evidence.get("bodyTextCandidate")):
            continue
        match = evidence.get("match", {})
        tier = match.get("tier", "none")
        matched = match.get("matchedArchetypes", [])
        priority = sum(weight for name, weight in zip(ordered, (3, 2, 1)) if name in matched)
        # The original engine's shortlist order wins where available. Outside
        # that shortlist its exact returned matching tier/priority determines
        # the closest available family; local role tags break remaining ties.
        rank = ({"exact": 0, "full": 1, "pair": 2, "single": 3, "none": 4}.get(tier, 4), -priority, ranks.get(family.casefold(), 100), -len(set(evidence.get("worlds", [])) & set(worlds)), -(role in font.get("tags", [])), -(identifier == default_id), identifier)
        rows.append((rank, identifier, evidence))
    if not rows:
        raise ProfileError(f"No eligible local OFL font for {role}; supply a licensed font file")
    _, chosen, evidence = min(rows, key=lambda row: row[0])
    return chosen, {"role": role, "selected_id": chosen, "method": "unchanged engine shortlist and returned coverage evidence, restricted to available OFL fonts; local role/default tie-breaks", "engine_evidence": evidence, "evaluated_families": sorted(selection_cache), "reason": "Brand font not supplied; closest classified available OFL choice" if evidence.get("match", {}).get("tier", "none") != "none" else "No available font covers a selected archetype; disclosed unclassified neutral fallback requires brand-board review"}


def _bundle_record(record, source_root, stage_root, asset_dir, role, *, logo=False):
    if not isinstance(record, dict):
        raise ProfileError(f"{role} must be a catalog ID or a local file/licence record")
    for key in ("path", "license", "license_path", "source"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ProfileError(f"{role}: a nonempty {key} is required")
    path = confined_file(source_root, record["path"], role)
    notice = confined_file(source_root, record["license_path"], role + " licence")
    if not notice.read_text(encoding="utf-8").strip():
        raise ProfileError(f"{role}: the local licence notice is empty")
    path_hash, notice_hash = file_sha256(path), file_sha256(notice)
    if record.get("sha256", path_hash) != path_hash or record.get("license_sha256", notice_hash) != notice_hash:
        raise ProfileError(f"{role}: source bytes changed from their recorded SHA-256")
    if logo:
        validate_svg(path)
    elif path.suffix.lower() not in {".ttf", ".otf", ".ttc"}:
        raise ProfileError("Brand fonts must be local TTF, OTF or TTC files")
    directory = stage_root / asset_dir / ("logos" if logo else "fonts")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (role + "-" + path_hash[:12] + path.suffix.lower())
    notice_target = directory / (role + "-" + notice_hash[:12] + "-LICENSE.txt")
    target.write_bytes(path.read_bytes())
    notice_target.write_bytes(notice.read_bytes())
    if file_sha256(target) != path_hash or file_sha256(notice_target) != notice_hash:
        raise ProfileError("A source asset changed while it was copied")
    result = {"path": target.relative_to(stage_root).as_posix(), "sha256": path_hash, "license": record["license"], "license_path": notice_target.relative_to(stage_root).as_posix(), "license_sha256": notice_hash, "source": record["source"]}
    if not logo:
        from PIL import ImageFont
        loaded = ImageFont.truetype(str(target), 32)
        result["family"] = record.get("family") or loaded.getname()[0]
        for field in ("style", "font_version", "copyright"):
            if isinstance(record.get(field), str) and record[field].strip():
                result[field] = record[field]
    return result


def _pointer_get(value, pointer):
    if not isinstance(pointer, str) or not pointer.startswith("/") or "~" in re.sub(r"~[01]", "", pointer):
        raise ProfileError("Override pointers must use valid absolute JSON Pointer syntax")
    parts = [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]
    parent = value
    for part in parts[:-1]:
        parent = parent[int(part)] if isinstance(parent, list) else parent[part]
    key = int(parts[-1]) if isinstance(parent, list) else parts[-1]
    return parent, key


def _grade_defaults():
    return {"strength": 1, "contrast": 1.04, "gamma": 1, "saturation": 1,
            "shadow_strength": .06, "highlight_strength": .04, "lut_size": 33}


def _resolve_look_recipes(profile, source, origins, source_kind, source_reference,
                          *, look_preset=None, cadence=None, cadence_phase=None):
    """Resolve recipe < supplied kit < chapter intent before user overrides.

    Recipe defaults never replace identity colours or local licensed assets.
    An absent opt-in leaves both the old structure and grade options unchanged.
    The returned per-chapter options are build inputs, not runtime profile keys.
    """
    source = source or {}
    choices = {key: source[key] for key in ("look_preset", "cadence", "cadence_phase") if key in source}
    for key, value in (("look_preset", look_preset), ("cadence", cadence), ("cadence_phase", cadence_phase)):
        if value is not None:
            choices[key] = value
    preset = choices.get("look_preset")
    if preset is not None and preset not in LOOK_PRESETS:
        raise ProfileError("look_preset must be a supported, explicit local recipe")
    if choices or "era_split" in source:
        profile["cadence"] = choices.get("cadence", "smooth")
        profile["cadence_phase"] = choices.get("cadence_phase", 0)
        if profile["cadence"] not in CADENCES or type(profile["cadence_phase"]) is not int or profile["cadence_phase"] < 0:
            raise ProfileError("Cadence must be smooth/posterize_10/posterize_12 with a nonnegative integer master-frame phase")
        for key in ("cadence", "cadence_phase"):
            explicit = key in choices
            _record_origins(origins, key, profile[key], source_kind if key in source and explicit else "user_answer" if explicit else "default", source_reference if key in source else "explicit local render choice", "Explicit cadence choice; a preset alone stays smooth" if explicit else "Posterization is opt-in; preserve smooth timing and zero phase")
    options = _grade_defaults()
    if preset is None:
        if "era_split" in source or "collage" in source.get("finishing", {}):
            raise ProfileError("Collage chapters or materials require an explicit look_preset")
        if "grade_options" in source:
            _merge(options, source["grade_options"], "/grade_options")
        return options, {}
    from compositor.collage_looks import preset_bundle
    profile["look_preset"] = preset
    _record_origins(origins, "look_preset", preset, source_kind if look_preset is None else "user_answer", source_reference if look_preset is None else "explicit local render choice", "Explicit style recipe; brand identity and fixed craft remain separate")
    base_textures, base_finishing = deepcopy(profile["textures"]), deepcopy(profile["finishing"])
    def physical(name, authored, prefix):
        if name == "era_split" or name not in LOOK_PRESETS:
            raise ProfileError("Every era chapter needs one concrete physical preset")
        bundle = preset_bundle(name, profile["palette"])
        variant = {"textures": deepcopy(base_textures), "finishing": deepcopy(base_finishing), "grade": {}, "preset_calibration": deepcopy(bundle["preset_calibration"])}
        variant["textures"].update(deepcopy(bundle["textures"]))
        variant["finishing"]["collage"] = deepcopy(bundle["finishing"]["collage"])
        _merge(variant["finishing"], bundle["finishing"], prefix + "/finishing")
        resolved_options = _grade_defaults()
        if "soft_contrast" in bundle["grade_options"]:
            resolved_options["soft_contrast"] = 1
        _merge(resolved_options, bundle["grade_options"], prefix + "/grade_options")
        for supplied in (source, authored):
            for section in ("textures", "finishing"):
                if section in supplied:
                    if section == "finishing" and "grade" in supplied[section]:
                        raise ProfileError("Chapter finishing.grade is generated; supply grade_options")
                    _merge(variant[section], supplied[section], prefix + "/" + section)
            if "grade_options" in supplied:
                _merge(resolved_options, supplied["grade_options"], prefix + "/grade_options")
        for section in ("textures", "finishing", "preset_calibration"):
            _record_origins(origins, (prefix + "/" + section).lstrip("/"), variant[section], "derived", "compositor/collage_looks.py at the recorded source commit", "Resolved optional material recipe, constrained by supplied identity and fixed craft")
        for supplied, reason in ((source, "Exact supplied global brand style overrides recipe defaults"), (authored, "Exact supplied chapter style overrides global recipe defaults")):
            for section in ("textures", "finishing"):
                if section in supplied:
                    _record_origins(origins, (prefix + "/" + section).lstrip("/"), supplied[section], source_kind, source_reference, reason)
        return variant, resolved_options
    if preset != "era_split":
        if "era_split" in source:
            raise ProfileError("era_split authoring requires the era_split preset")
        variant, options = physical(preset, {}, "")
        profile.update(variant)
        return options, {}
    era = source.get("era_split")
    if not isinstance(era, dict) or set(era) != {"chapters"} or not isinstance(era["chapters"], list) or len(era["chapters"]) < 2:
        raise ProfileError("era_split requires an explicit object with at least two authored chapters")
    chapters, chapter_options, seen, previous = [], {}, set(), -1
    allowed = {"id", "start_frame", "preset", "boundary", "textures", "finishing", "grade_options"}
    for index, authored in enumerate(era["chapters"]):
        if not isinstance(authored, dict) or set(authored) - allowed or not {"id", "start_frame", "preset", "boundary"} <= set(authored):
            raise ProfileError("Each era chapter needs id, start_frame, preset, boundary; only textures, finishing and grade_options are optional")
        identity, start, boundary = authored["id"], authored["start_frame"], authored["boundary"]
        if not isinstance(identity, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", identity) or identity in seen:
            raise ProfileError("Era chapter IDs must be unique portable local identifiers")
        if type(start) is not int or start < 0 or (index == 0 and start != 0) or start <= previous:
            raise ProfileError("Era chapter starts must begin at zero and increase strictly in integer master frames")
        if index == 0:
            if boundary is not None:
                raise ProfileError("The first chapter boundary must be null")
        elif (not isinstance(boundary, dict) or set(boundary) != {"from", "to", "motivation"}
              or any(not isinstance(v, str) or not v.strip() for v in boundary.values()) or boundary["from"] == boundary["to"]):
            raise ProfileError("Each later chapter requires distinct from/to shot IDs and a nonblank boundary motivation")
        prefix = f"/era_split/chapters/{index}"
        variant, opts = physical(authored["preset"], authored, prefix)
        chapter = {key: deepcopy(authored[key]) for key in ("id", "start_frame", "preset", "boundary")}
        chapter.update(variant)
        chapters.append(chapter)
        chapter_options[identity] = opts
        for key in ("id", "start_frame", "preset", "boundary"):
            _record_origins(origins, prefix.lstrip("/") + "/" + key, chapter[key], source_kind, source_reference, "Authored chapter boundary; actual adjacent shot/cut correspondence is checked when binding a scene")
        seen.add(identity)
        previous = start
    profile["era_split"] = {"chapters": chapters}
    for key in ("textures", "finishing", "grade", "preset_calibration"):
        profile[key] = deepcopy(chapters[0][key])
    return deepcopy(chapter_options[chapters[0]["id"]]), chapter_options


def _apply_overrides(profile, grade_options, overrides, origins):
    if overrides is None:
        return
    if isinstance(overrides, (str, Path)):
        overrides = read_json(overrides)
    if not isinstance(overrides, list):
        raise ProfileError("Overrides must be a list of {pointer, value, reason} records")
    target = {**profile, "grade_options": grade_options}
    for index, record in enumerate(overrides):
        if not isinstance(record, dict) or set(record) != {"pointer", "value", "reason"} or not isinstance(record["reason"], str) or not record["reason"].strip():
            raise ProfileError("Every override needs exactly pointer, value and a nonempty reason")
        pointer = record["pointer"]
        section = pointer.split("/")[1] if isinstance(pointer, str) and pointer.startswith("/") else ""
        if section not in STYLE_SECTIONS + ("grade_options", "cadence", "cadence_phase") or pointer.startswith("/finishing/grade") or pointer == "/finishing" or pointer.startswith("/sound/bpm"):
            raise ProfileError("Overrides may change brand styling, never craft, independent grade parameters, resource paths or project BPM; change licensed fonts/logo through the kit")
        try:
            parent, key = _pointer_get(target, pointer)
            before = deepcopy(parent[key])
        except (KeyError, ValueError, IndexError, TypeError) as exc:
            raise ProfileError(f"Override path does not exist: {pointer}") from exc
        parent[key] = deepcopy(record["value"])
        profile["overrides"].append({"pointer": pointer, "requested": deepcopy(record["value"]), "before": before, "result": deepcopy(record["value"]), "reason": record["reason"]})
        actual_pointer = pointer.replace("/grade_options", "/grade/options", 1)
        for leaf, _ in leaves(record["value"], actual_pointer):
            origins[leaf] = {"kind": "user_answer", "reference": f"override {index + 1}", "reason": record["reason"]}
    for key in STYLE_SECTIONS:
        profile[key] = target[key]
    for key in ("cadence", "cadence_phase"):
        if key in target:
            profile[key] = target[key]


def _snapshot(profile, stage, asset_dir, label, data):
    target = stage / asset_dir / "sources" / (label + ".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(_json_bytes(data))
    profile["source_resolution"]["snapshots"].append({"kind": label, "path": target.relative_to(stage).as_posix(), "sha256": file_sha256(target)})


def _finish_origins(profile, origins):
    repairs = profile["provenance"]
    result = {}
    for pointer, _ in semantic_leaves(profile):
        if pointer in repairs:
            result[pointer] = repairs[pointer]
        elif pointer in origins:
            result[pointer] = origins[pointer]
        elif pointer.startswith("/craft/"):
            result[pointer] = {"kind": "craft", "reference": "references/documentary-grade.md", "reason": "Fixed Documentary Grade requirement; brand overrides cannot lower it"}
        elif pointer.startswith("/grade/") or pointer.startswith("/finishing/grade/") or (pointer.startswith("/era_split/chapters/") and ("/grade/" in pointer or "/preset_calibration/" in pointer)):
            result[pointer] = {"kind": "derived", "reference": "scripts/make_brand_grade.py", "reason": "Generated palette-derived numeric/LUT grade and measured local evidence"}
        elif pointer.startswith("/preset_calibration/"):
            result[pointer] = {"kind": "derived", "reference": "scripts/compositor/collage_looks.py", "reason": "Pinned source starting value with actual resolved kit/clamp value; era top-level data mirrors the opening chapter"}
        else:
            result[pointer] = {"kind": "default", "reference": "references/brand-look-system.md", "reason": "Explicit neutral Documentary Grade default; no unsupported brand fact is inferred"}
    profile["provenance"] = result


def _resolve_optional_effects(profile, origins):
    defaults = {
        "light_leak": {"color": profile["palette"]["primary_accent"], "strength": .12, "opacity": 1, "center": [.08, .45], "radius": .45, "drift_px_per_frame": .12},
        "dust": {"color": profile["palette"]["ink"], "strength": 1, "opacity": .1, "count": 20, "velocity": [.08, -.12], "radius": 2, "blur": .35},
        "scratches": {"color": profile["palette"]["ink"], "strength": 1, "opacity": .06, "count": 3, "velocity": [.13, 0], "width": 1, "blur": 0},
    }
    for kind, values in defaults.items():
        requested = profile["finishing"][kind]
        if requested is None:
            continue
        if not isinstance(requested, dict) or set(requested) - set(values):
            raise ProfileError(f"Unsupported {kind} material settings")
        profile["finishing"][kind] = {**values, **requested}
        for key in set(values) - set(requested):
            _record_origins(origins, "finishing/" + kind + "/" + key, values[key], "derived" if key == "color" else "default", "/palette/" + ("primary_accent" if kind == "light_leak" else "ink") if key == "color" else "references/brand-look-system.md", "Explicit procedural effect parameter; effect colour comes from the current palette")


def _generate_profile_grade(profile, stage, asset_dir, grade_options):
    grade_dir = stage / asset_dir / "grade"
    options = deepcopy(grade_options)
    requested_strength = options.get("strength", 1)
    for attempt in range(9):
        extra = {"preset": profile["look_preset"]} if profile.get("look_preset") else {}
        record = generate_grade(profile["palette"], grade_dir, brand_colors=profile["brand_colors"], font_path=stage / profile["fonts"]["display"]["path"], options=options, **extra)
        enough = True
        if extra:
            from make_brand_grade import read_cube, apply_cube
            import numpy as np
            cube = read_cube(grade_dir / record["lut_path"], record["lut_sha256"])
        for foreground, background in (("ink", "base"), ("paper_ink", "paper"), ("accent_ink", "primary_accent")):
            original = [color_rgb(profile["palette"][foreground]), color_rgb(profile["palette"][background])]
            transformed = numeric_grade(original, record["parameters"])
            enough &= contrast_ratio(rgb_hex(transformed[0]), rgb_hex(transformed[1])) >= 4.5
            if extra:
                raw = np.asarray(original)
                blend = record["asset_pregrade"]["blend"]
                pregraded = np.rint(np.clip(raw * (1 - blend) + numeric_grade(raw, record["parameters"]) * blend, 0, 1) * 255) / 255
                for actual in (apply_cube(raw, cube), numeric_grade(pregraded, record["parameters"]), apply_cube(pregraded, cube)):
                    enough &= contrast_ratio(rgb_hex(actual[0]), rgb_hex(actual[1])) >= 4.5
        if enough:
            break
        shutil.rmtree(grade_dir)
        options["strength"] = 0 if attempt == 7 else options.get("strength", 1) / 2
    else:
        raise ProfileError("Unable to preserve text contrast through the numeric grade")
    if options.get("strength", 1) != requested_strength:
        profile["adjustments"].append({"kind": "grade_contrast_guard", "requested_strength": requested_strength, "resolved_strength": options["strength"], "reason": "Reduced grade amount to retain 4.5 text contrast"})
    for field in ("lut_path", "preview_path", "report_path"):
        record[field] = (Path(asset_dir) / "grade" / record[field]).as_posix()
    profile["grade"] = record
    profile["finishing"]["grade"] = deepcopy(record["parameters"])
    profile["adjustments"].extend(deepcopy(record.get("adjustments", [])))


def _generate_all_profile_grades(profile, stage, asset_dir, grade_options, chapter_options=None):
    """Generate every actual era asset; the opening look owns still packaging."""
    if profile.get("look_preset") != "era_split":
        _generate_profile_grade(profile, stage, asset_dir, grade_options)
    else:
        for index, chapter in enumerate(profile["era_split"]["chapters"]):
            options = (chapter_options or {}).get(chapter["id"], chapter.get("grade", {}).get("options"))
            if options is None:
                raise ProfileError("Each era chapter requires resolved grade options before generation")
            local = {**profile, "look_preset": chapter["preset"], "finishing": deepcopy(chapter["finishing"]), "grade": {}, "adjustments": []}
            _generate_profile_grade(local, stage, Path(asset_dir) / "eras" / chapter["id"], options)
            chapter["grade"] = local["grade"]
            chapter["finishing"] = local["finishing"]
            for record in local["adjustments"]:
                record["chapter_id"] = chapter["id"]
                profile["adjustments"].append(record)
        for key in ("textures", "finishing", "grade", "preset_calibration"):
            profile[key] = deepcopy(profile["era_split"]["chapters"][0][key])
    reconcile_calibration(profile)


def _publish(profile, stage, output, asset_dir, overwrite):
    output.parent.mkdir(parents=True, exist_ok=True)
    target_assets = output.parent / asset_dir
    if output.is_symlink() or target_assets.is_symlink():
        raise ProfileError("Refusing symlink output paths")
    occupied = output.exists() or target_assets.exists()
    if occupied and not overwrite:
        raise ProfileError("Profile or its asset directory already exists; choose a new output or explicit --overwrite")
    backup = None
    if occupied:
        # Only replace an intact prior profile and the exact asset directory it
        # owns. Unrelated or edited files are never removed by --overwrite.
        if not output.is_file() or not target_assets.is_dir():
            raise ProfileError("--overwrite requires a complete existing profile and its owned asset directory")
        previous = read_json(output)
        old = validate_profile(previous, output.parent)
        if not old["passed"]:
            raise ProfileError("Existing profile is invalid or its sources changed; write a new output to preserve it")
        allowed = {Path(p).resolve() for p in old["assets"]}
        actual = {p.resolve() for p in target_assets.rglob("*") if p.is_file()}
        if actual != allowed or any(p.is_symlink() for p in target_assets.rglob("*")):
            raise ProfileError("Owned asset directory contains unrecorded files; write to a new output")
        backup = Path(tempfile.mkdtemp(prefix=".look-backup-", dir=output.parent))
        os.replace(output, backup / output.name)
        os.replace(target_assets, backup / asset_dir)
    staged_profile = stage / output.name
    staged_profile.write_bytes(_json_bytes(profile))
    published_assets = False
    try:
        os.replace(stage / asset_dir, target_assets)
        published_assets = True
        os.link(staged_profile, output)
    except BaseException:
        if published_assets:
            shutil.rmtree(target_assets)
        if backup:
            os.replace(backup / asset_dir, target_assets)
            os.replace(backup / output.name, output)
        raise
    finally:
        if backup and backup.exists():
            shutil.rmtree(backup)


def build_profile(kit=None, descriptor=None, *, output, font_catalog=None, overrides=None, project_bpm=140, overwrite=False, look_preset=None, cadence=None, cadence_phase=None, collage_typography=None, collage_font_catalog=None):
    """Resolve supplied-kit > confirmed-descriptor > explicit-neutral precedence.

    Real-company descriptors need confirmed facts and official supplied marks;
    no identity or logo is reconstructed. Output assets remain self-contained.
    The returned dict is serializable; use load_profile(output) at runtime.
    """
    output = Path(output).absolute()
    if output.suffix.lower() != ".json" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.json", output.name):
        raise ProfileError("Output must be a local JSON filename with a simple portable stem")
    if output.is_symlink():
        raise ProfileError("Refusing a symlink profile output")
    if output.exists() and not overwrite:
        raise ProfileError("Profile already exists; use a new output or explicit --overwrite")
    kit_data, kit_root, kit_reference = _input(kit, "brand kit")
    desc, desc_root, desc_reference = _input(descriptor, "brand descriptor")
    catalog, catalog_root, catalog_reference = _catalog(font_catalog)
    profile = _base_profile(project_bpm)
    origins, engine, engine_input = {}, None, None
    source = kit_data if kit_data is not None else desc
    source_root = kit_root if kit_data is not None else desc_root
    source_kind = "kit" if kit_data is not None else "user_answer"
    source_reference = kit_reference if kit_data is not None else desc_reference
    if kit_data is not None:
        if set(kit_data) - KIT_KEYS:
            raise ProfileError("Unknown kit field(s): " + ", ".join(sorted(set(kit_data) - KIT_KEYS)))
        if kit_data.get("schema", "documentary-brand-kit/1") != "documentary-brand-kit/1":
            raise ProfileError("Unsupported brand kit schema")
        if "brand" in source:
            if not isinstance(source["brand"], dict):
                raise ProfileError("Kit brand must be an identity object")
            source = {**source["brand"], **{k: v for k, v in source.items() if k != "brand"}}
        profile["source_resolution"].update(method="supplied_kit", notice="Supplied kit wins; missing style values receive documented defaults", descriptor_ignored=desc is not None)
        for metadata in ("brand_role", "subject"):
            if metadata in source:
                profile["source_resolution"][metadata] = deepcopy(source[metadata])
        if source.get("brand_role", "creator") not in {"creator", "subject_explicitly_selected"}:
            raise ProfileError("Kit brand_role must be creator or subject_explicitly_selected; a film subject does not silently own the creator look")
    elif desc is not None:
        if desc.get("subject_company") and not desc.get("subject_controls_look"):
            creator = desc.get("creator_brand")
            if not isinstance(creator, dict):
                raise ProfileError("A film about a company needs a confirmed creator/channel brand; supply the subject's official marks separately with rights")
            source = creator
        if source.get("confirmed") is not True:
            raise ProfileError("Brand descriptor is unconfirmed. Confirm the ordered archetypes, world and journey, or supply a kit; real-company branding is never inferred from its name")
        engine, engine_input = _run_engine(source)
        profile["source_resolution"].update(method="confirmed_brand_engine", descriptor_confirmed=True, notice="User-confirmed descriptor evaluated by the Python port of the unchanged local brand engine; verified source tables and ordered matching rules")
    if source is not None:
        if not isinstance(source.get("name"), str) or not source["name"].strip():
            raise ProfileError("A supplied brand needs an explicit nonempty name")
        brand = profile["brand"]
        brand.update(name=source["name"], fictional=source.get("fictional", False), archetypes=deepcopy(source.get("archetypes", [])), worlds=deepcopy(source.get("worlds", [])), journey=source.get("journey"), identity_source="kit" if kit_data is not None else "confirmed_descriptor")
        _record_origins(origins, "brand", brand, source_kind, source_reference, "Supplied identity; a missing logo remains absent")
        if engine is None and (set(source.get("palette", {})) != set(PALETTE_ROLES)) and len(brand["archetypes"]) == 3 and brand["worlds"] and brand["journey"]:
            engine, engine_input = _run_engine(source)
        if engine is not None:
            palette = _engine_palette(engine)
            profile["palette"].update(palette)
            _record_origins(origins, "palette", palette, "brand_engine", "scripts/brand_engine.py", "Python evaluation of the unchanged engine data and arithmetic; black/white assigned to base and readable ink roles")
        if brand["archetypes"] or brand["worlds"]:
            mapped = _mapped_style(brand["archetypes"], brand["worlds"])
            for section, values in mapped.items():
                if isinstance(profile[section], dict):
                    _merge(profile[section], values, "/" + section)
                else:
                    profile[section] = deepcopy(values)
                _record_origins(origins, section, values, "derived", "references/brand-look-system.md#world-and-personality-mapping", "Documented interpretation of supplied ordered archetypes and world; never an engine palette override")
        if "finishing" in source and "grade" in source["finishing"]:
            raise ProfileError("Supply grade_options; finishing.grade is generated once from the palette")
        for section in ("sound_palette", "marks_per_minute", "copy_budget", "speech_wps"):
            if section in source:
                profile[section] = deepcopy(source[section])
                _record_origins(origins, section, source[section], source_kind, source_reference,
                                "Supplied editorial limits, subject to readability checks")
        for section in STYLE_SECTIONS:
            if section not in source:
                continue
            if isinstance(profile[section], dict):
                # sfx_parameters is the intentionally extensible synthesis map.
                if section == "sound" and "sfx_parameters" in source[section]:
                    profile[section]["sfx_parameters"] = deepcopy(source[section]["sfx_parameters"])
                values = {k: v for k, v in source[section].items() if not (section == "sound" and k == "sfx_parameters") and not (section == "finishing" and k == "collage")}
                _merge(profile[section], values, "/" + section)
            else:
                profile[section] = deepcopy(source[section])
            _record_origins(origins, section, source[section], source_kind, source_reference, "Exact supplied brand-layer value")
        if profile["sound"]["bpm"] != project_bpm:
            raise ProfileError("Brand sound BPM differs from the approved project BPM; pass the approved project value, never change the formula through styling")
        original = deepcopy(source.get("palette", {}))
        if not isinstance(original, dict) or set(original) - set(PALETTE_ROLES):
            raise ProfileError("Kit palette must use the documented palette roles")
        for color in original.values():
            color_rgb(color)
        profile["source_resolution"]["original_palette"] = original
        profile["brand_colors"] = list(dict.fromkeys(original.values() if original else profile["palette"].values()))
        if engine is not None:
            profile["brand_colors"] = list(dict.fromkeys(profile["brand_colors"] + [row["hex"] for row in engine["palette"]["colours"]]))
        _record_origins(origins, "brand_colors", profile["brand_colors"], source_kind if original else "brand_engine" if engine else "default", source_reference, "Exact original approved colours retained even when a readable tint is derived")
    profile["finishing"]["halation"]["color"] = profile["palette"]["paper"] if not source or "color" not in source.get("finishing", {}).get("halation", {}) else profile["finishing"]["halation"]["color"]
    if "/finishing/halation/color" not in origins:
        origins["/finishing/halation/color"] = {"kind": "derived", "reference": "/palette/paper", "reason": "Halation tint follows the brand's paper/highlight role"}
    grade_options, chapter_options = _resolve_look_recipes(profile, source, origins, source_kind, source_reference,
        look_preset=look_preset, cadence=cadence, cadence_phase=cadence_phase)
    if source and "grade_options" in source:
        _merge(grade_options, source["grade_options"], "/grade_options")
        _record_origins(origins, "grade/options", source["grade_options"], source_kind, source_reference, "Supplied grade intent, constrained by measured colour preservation")
    _apply_overrides(profile, grade_options, overrides, origins)
    if profile.get("look_preset") == "era_split":
        for index, chapter in enumerate(profile["era_split"]["chapters"]):
            for override in profile["overrides"]:
                pointer = override["pointer"]
                if pointer.startswith(("/finishing/", "/textures/")) or pointer == "/textures":
                    parent, key = _pointer_get(chapter, pointer)
                    parent[key] = deepcopy(override["requested"])
                    for leaf, _ in leaves(override["requested"], f"/era_split/chapters/{index}" + pointer):
                        origins[leaf] = {"kind": "user_answer", "reference": "global explicit override", "reason": override["reason"]}
                elif pointer.startswith("/grade_options/"):
                    parent, key = _pointer_get({"grade_options": chapter_options[chapter["id"]]}, pointer)
                    parent[key] = deepcopy(override["requested"])
        for key in ("textures", "finishing", "grade", "preset_calibration"):
            profile[key] = deepcopy(profile["era_split"]["chapters"][0][key])
    # Keep any explicitly requested override colour as an approved protected
    # swatch too, while retaining every original kit colour unchanged.
    for override in profile["overrides"]:
        if override["pointer"].startswith("/palette/"):
            color_rgb(override["requested"])
            if override["requested"] not in profile["brand_colors"]:
                profile["brand_colors"].append(override["requested"])
    _resolve_optional_effects(profile, origins)
    if profile.get("look_preset") == "era_split":
        for index, chapter in enumerate(profile["era_split"]["chapters"]):
            local = {**profile, "finishing": chapter["finishing"]}
            chapter_origins = {}
            _resolve_optional_effects(local, chapter_origins)
            origins.update({f"/era_split/chapters/{index}" + pointer: record for pointer, record in chapter_origins.items()})
    repair_style(profile)
    output.parent.mkdir(parents=True, exist_ok=True)
    asset_dir = output.stem + ".assets"
    with tempfile.TemporaryDirectory(prefix=".look-profile-", dir=output.parent) as temporary:
        stage = Path(temporary)
        selection_cache = {}
        font_requests = source.get("fonts", {}) if source else {}
        enabled = (source or {}).get("collage_typography", False) if collage_typography is None else collage_typography
        if type(enabled) is not bool:
            raise ProfileError("collage_typography must be an explicit boolean")
        if not enabled and collage_font_catalog is not None:
            raise ProfileError("A collage font catalog requires explicit collage_typography opt-in")
        allowed_roles = set(FONT_ROLES)
        if enabled:
            from compositor.collage_typography import COLLAGE_FONT_ROLES
            allowed_roles.update(COLLAGE_FONT_ROLES)
        if not isinstance(font_requests, dict) or set(font_requests) - allowed_roles:
            raise ProfileError("Fonts require display, text and/or numerals roles; extra collage roles require collage_typography opt-in")
        font_engine, font_engine_input = engine, engine_input
        if (font_engine is None and source is not None
                and any(font_requests.get(role) is None for role in FONT_ROLES)
                and len(profile["brand"]["archetypes"]) == 3
                and profile["brand"]["worlds"] and profile["brand"]["journey"]):
            # A complete supplied palette still needs brand-matched missing
            # fonts. Keep this result out of palette and grade protection.
            font_engine, font_engine_input = _run_engine(source)
        for role in FONT_ROLES:
            request = font_requests.get(role)
            if request is None:
                identifier, selection = _font_choice(role, catalog, font_engine, font_engine_input, selection_cache)
                record, font_root = catalog["fonts"][identifier], catalog_root
                profile["source_resolution"]["font_substitutions"].append(selection)
                kind, reference, reason = "substitution", catalog_reference, selection["reason"]
            elif isinstance(request, str):
                if request not in catalog["fonts"]:
                    raise ProfileError(f"Unknown local font catalog ID: {request}")
                record, font_root = catalog["fonts"][request], catalog_root
                kind, reference, reason = source_kind, source_reference, "Explicit supplied brand font, with its original local licence notice"
            else:
                record, font_root = request, source_root
                kind, reference, reason = source_kind, source_reference, "Explicit supplied local font and rights notice"
            profile["fonts"][role] = _bundle_record(record, font_root, stage, asset_dir, role)
            _record_origins(origins, "fonts/" + role, profile["fonts"][role], kind, reference, reason)
        if enabled:
            _add_collage_fonts(profile, font_requests, source_kind=source_kind, source_reference=source_reference,
                source_root=source_root, stage=stage, asset_dir=asset_dir, base_catalog=catalog,
                base_root=catalog_root, role_catalog=_collage_catalog(collage_font_catalog), engine=font_engine, origins=origins)
        if source and source.get("logo"):
            profile["brand"]["logo"] = _bundle_record(source["logo"], source_root, stage, asset_dir, "logo", logo=True)
            _record_origins(origins, "brand/logo", profile["brand"]["logo"], source_kind, source_reference, "Exact supplied SVG vector and local rights notice; never retyped or redrawn")
        if kit_data is not None:
            _snapshot(profile, stage, asset_dir, "brand-kit", kit_data)
        elif desc is not None:
            _snapshot(profile, stage, asset_dir, "confirmed-descriptor", desc)
        _snapshot(profile, stage, asset_dir, "font-catalog", catalog)
        explicit_render_choices = {key: value for key, value in (("look_preset", look_preset), ("cadence", cadence), ("cadence_phase", cadence_phase)) if value is not None}
        if collage_typography is True:
            explicit_render_choices["collage_typography"] = True
        if explicit_render_choices:
            _snapshot(profile, stage, asset_dir, "explicit-render-choices", explicit_render_choices)
        if font_engine is not None:
            engine_kind = "brand-engine-result" if engine is not None else "brand-engine-font-result"
            _snapshot(profile, stage, asset_dir, engine_kind, font_engine)
            profile["source_resolution"]["engine_input"] = font_engine_input
            profile["source_resolution"]["engine_sha256"] = file_sha256(ENGINE)
            profile["source_resolution"]["engine_core_sha256"] = file_sha256(ENGINE.with_name("brand_engine.cjs"))
            runtime = runtime_provenance()
            profile["source_resolution"]["engine_implementation"] = runtime
            _snapshot(profile, stage, asset_dir, "brand-engine-runtime", runtime)
        _generate_all_profile_grades(profile, stage, asset_dir, grade_options, chapter_options)
        for override in profile["overrides"]:
            target = profile if not override["pointer"].startswith("/grade_options") else {"grade_options": profile["grade"]["options"]}
            parent, key = _pointer_get(target, override["pointer"])
            override["result"] = deepcopy(parent[key])
            override["constrained"] = override["result"] != override["requested"]
        _finish_origins(profile, origins)
        report = validate_profile(profile, stage)
        if not report["passed"]:
            raise ProfileError("Built profile failed validation:\n" + "\n".join(report["errors"]))
        _publish(profile, stage, output, asset_dir, overwrite)
    return profile


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", help="Supplied local documentary-brand-kit/1 JSON")
    parser.add_argument("--descriptor", help="Local brand descriptor with confirmed:true")
    parser.add_argument("--font-catalog", help="Local documentary-font-catalog/1 JSON")
    parser.add_argument("--collage-typography", action="store_true", default=None, help="Resolve four additional licensed typography roles without changing the original three")
    parser.add_argument("--collage-font-catalog", help="Separate local documentary-collage-font-catalog/1; requires collage typography")
    parser.add_argument("--output", required=True, help="Destination direction/look_profile.json")
    parser.add_argument("--overrides", help="Local JSON list of pointer/value/reason records")
    parser.add_argument("--bpm", type=float, default=140, help="The approved project BPM; does not alter the shot formula")
    parser.add_argument("--look-preset", choices=LOOK_PRESETS, help="Optional physical style recipe; era_split requires authored kit chapters")
    parser.add_argument("--cadence", choices=CADENCES, help="Optional posterization; selecting a look alone stays smooth")
    parser.add_argument("--cadence-phase", type=int, help="Nonnegative master-frame phase; cuts always update")
    parser.add_argument("--overwrite", action="store_true", help="Replace only an intact, fully recorded prior profile and its owned assets")
    args = parser.parse_args(argv)
    try:
        profile = build_profile(args.kit, args.descriptor, output=args.output, font_catalog=args.font_catalog, overrides=args.overrides, project_bpm=args.bpm, overwrite=args.overwrite, look_preset=args.look_preset, cadence=args.cadence, cadence_phase=args.cadence_phase, collage_typography=args.collage_typography, collage_font_catalog=args.collage_font_catalog)
        print(json.dumps({"status": "built", "profile": str(Path(args.output).resolve()), "brand": profile["brand"]["name"], "identity_source": profile["brand"]["identity_source"], "grade_maximum_delta_e": profile["grade"]["measurement"]["maximum_delta_e"], "adjustments": len(profile["adjustments"]), "next_gate": "Render and approve the brand board before style frames"}, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
