#!/usr/bin/env python3
"""Offline Python evaluator of the unchanged Brand Colour Studio CLI contract.

The palette rows, full font records and aesthetic database are JSON literals in
the original ``brand_engine.cjs``. They are parsed as data, never executed. Source
hashes and fixed-catalogue English collation orders make an upstream change fail
closed until this port and its parity tests are deliberately updated. No Node,
network, optional Python package, font download or replacement database is used.

This implements the JSON API of ``brand_engine_cli.cjs``. Browser-only Pantone,
nearest-colour and compact prompt helpers remain in the original JavaScript.
"""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import sys


class BrandEngineError(ValueError):
    """An invalid descriptor or unverified source cannot produce a brand look."""


SCRIPT_DIR = Path(__file__).resolve().parent
SOURCE_HASHES = {
    "brand_engine.cjs": "40752e336990d00f886157cc2db3380d9db77c956333207e0e43676fa3ddb85e",
    "brand_engine_cli.cjs": "4eb0c3d11b94e97af1ce7fbd1f744e59cdca2f9732ad0c558b9bd2e062174d67",
    "brand_engine_collation.json": "6e32d11ddd00adbde835a695bf5504bc098a9aac1cb5013c3ef1159cf27378d2",
    "../references/brand-creative-lenses.json": "e06a5101aa942f78ed612e964faf4a73c69c75e37dee68604dfeeb0b91b92bd3",
    "../references/brand-aesthetics-index.json": "c551bab4a4ce231bc99b0647be3241f2b4f3b8d99ac381031f89258a3e515035",
}
ARCHETYPES = [
    {"name": name, "h": hue, "min": low, "max": high, "group": group}
    for name, hue, low, high, group in [
        ("Outlaw", 0, 346, 15, "white"), ("Hero", 30, 16, 45, "white"),
        ("Innocent", 60, 46, 75, "white"), ("Jester", 90, 76, 105, "black"),
        ("Sage", 120, 106, 135, "black"), ("Explorer", 150, 136, 165, "black"),
        ("Caregiver", 180, 166, 195, "black"), ("Everyman", 210, 196, 225, "black"),
        ("Creator", 240, 226, 255, "black"), ("Ruler", 270, 256, 285, "white"),
        ("Magician", 300, 286, 315, "white"), ("Lover", 330, 316, 345, "white"),
    ]
]
ARCHETYPE_BY_NAME = {a["name"]: a for a in ARCHETYPES}
WORLDS = [
    {"name": name, "min": low, "max": high, "black": black, "white": white}
    for name, low, high, black, white in [
        ("Horror", 6, 23, 1, 95), ("X-Punk", 24, 40, 2, 96),
        ("Sci-Fi", 41, 57, 3, 97), ("Fantasy", 58, 74, 4, 98),
        ("Neutral", 75, 92, 5, 99),
    ]
]
GENRES = [
    {"name": name, "min": low, "max": high}
    for name, low, high in [
        ("Monster in the House", 13, 20), ("Whydunit", 21, 27),
        ("Institutionalized", 28, 34), ("SuperHero", 35, 41),
        ("Golden Fleece", 42, 49), ("Dude with a Problem", 50, 56),
        ("Rites of Passage", 57, 63), ("Out Of a Bottle", 64, 70),
        ("Buddy Love", 71, 77), ("The Fool Triumphant", 78, 85),
    ]
]
PRESET_SOURCE = {
    "filename": "Archetype Values - All.csv",
    "sha256": "239cb4d38cebb8ba713893eac6bce396e338a4fb3f745a4c9c965631737659d3",
    "columns": ["ID", "Group", "ClusterID", "Set", "Main Hue", "Secondary Hue", "Tetiary Hue"],
    "count": 1464, "pure": 12, "dual": 132, "triad": 1320,
}
FONT_SOURCE = {"filename": "font-archetype-export-2026-07-10.json", "recordCount": 1951}
ROLES = ["Primary", "Secondary", "Tertiary", "Black", "White"]
KEYS = ["primary", "secondary", "tertiary", "black", "white"]
TAGS = ["PA", "SA", "TA", "BK", "WH"]
ALIASES = {a["name"].lower(): a["name"] for a in ARCHETYPES}
ALIASES.update({"warrior": "Hero", "seeker": "Explorer", "destroyer": "Outlaw",
                "orphan": "Everyman", "regular person": "Everyman", "fool": "Jester"})
CATEGORY_LABELS = {
    "text_sans": "Text sans serif", "text_serif": "Text serif",
    "display_sans": "Display sans serif", "display_serif": "Display serif",
    "script": "Script", "monospace": "Monospace", "decorative": "Decorative",
    "blackletter": "Blackletter", "symbol": "Symbols",
}
TIER_LABELS = {"exact": "Exact ordered assignment", "full": "Full archetype coverage",
               "pair": "Two-archetype fallback", "single": "One-archetype fallback",
               "none": "No archetype match"}
TIER_ORDER = {name: i for i, name in enumerate(TIER_LABELS)}
WORLD_ORDER = ["Fantasy", "Sci-Fi", "X-Punk", "Horror", "Neutral"]
WORLD_ALIASES = {"fantasy": "Fantasy", "sci-fi": "Sci-Fi", "science fiction": "Sci-Fi",
                 "science-fiction": "Sci-Fi", "scifi": "Sci-Fi", "x-punk": "X-Punk",
                 "horror": "Horror", "neutral": "Neutral"}
SPECIAL_PURPOSE = re.compile(
    r"material\s+(?:icons|symbols)|\b(?:barcode|barcodes|music|math|symbols\d*|icons|emoji|signwriting)\b"
    r"|^Libre Barcode\b|^(?:Linefont|Wavefont|Flow Block|Flow Circular|Flow Rounded|Redacted|Redacted Script)$"
    r"|\b(?:Guides|Arrows)$", re.I | re.ASCII)
# ECMAScript WhiteSpace and LineTerminator sets (Python's \s additionally accepts
# several control characters that JavaScript does not trim).
JS_WHITESPACE = "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
MISSING = object()


def _clean(value):
    return value.strip(JS_WHITESPACE) if isinstance(value, str) else ""


def _truthy(value):
    # Empty arrays and objects are true in JavaScript.
    return not (value is None or value is False or value == "" or
                isinstance(value, (int, float)) and (value == 0 or isinstance(value, float) and math.isnan(value)))


def _js_string(value):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ",".join("" if item is None else _js_string(item) for item in value)
    if isinstance(value, dict):
        return "[object Object]"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def normalize(value):
    return ALIASES.get(_js_string(value if _truthy(value) else "").strip(JS_WHITESPACE).lower())


def _unique(values):
    result = []
    for value in values:
        if _truthy(value) and value not in result:
            result.append(value)
    return result


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _integer(value):
    return _finite(value) and int(value) == value


def _nullish(value, default):
    return default if value is None else value


def _utf16_slice(value, end):
    return value.encode("utf-16-le", errors="surrogatepass")[:end * 2].decode("utf-16-le", errors="surrogatepass")


def half_up(value):
    return math.floor(value + .5)


def _midpoint(a, b):
    return half_up((a + b) / 2)


def _clamp(value, low=0, high=100):
    return min(high, max(low, value))


def normalize_worlds(values):
    error = "Select between one and three known worlds for aesthetic matching."
    if not isinstance(values, list):
        raise BrandEngineError(error)
    mapped = [WORLD_ALIASES.get(_clean(value).lower()) for value in values]
    if None in mapped or not 1 <= len(set(mapped)) <= 3:
        raise BrandEngineError(error)
    return [world for world in WORLD_ORDER if world in mapped]


def verify_sources(directory=SCRIPT_DIR):
    """Verify authoritative bytes before evaluating or recording provenance."""
    directory = Path(directory)
    for relative, expected in SOURCE_HASHES.items():
        try:
            actual = hashlib.sha256((directory / relative).read_bytes()).hexdigest()
        except OSError as exc:
            raise BrandEngineError(f"Required local brand-engine source is unavailable: {relative}") from exc
        if actual != expected:
            raise BrandEngineError(f"Brand-engine source hash changed: {relative}; update the Python port and parity evidence explicitly")


def runtime_provenance():
    verify_sources()
    return {"implementation": "python-stdlib", "contract": "brand_engine_cli.cjs run(input)",
            "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "sources": deepcopy(SOURCE_HASHES),
            "collation": "Pinned English catalogue orders from the unchanged JavaScript engine; no runtime Node process",
            "numeric_comparison": "Exact integer RGB/HEX and ordered selections; binary64 metadata compared with absolute tolerance 1e-10"}


def _literal(source, name):
    match = re.search(r"^  const " + re.escape(name) + r"\s*=\s*", source, re.M)
    if match is None:
        raise BrandEngineError(f"Embedded brand-engine table is missing: {name}")
    try:
        value, end = json.JSONDecoder().raw_decode(source[match.end():])
    except (ValueError, TypeError) as exc:
        raise BrandEngineError(f"Embedded brand-engine table is not JSON: {name}") from exc
    if not source[match.end() + end:].startswith(";"):
        raise BrandEngineError(f"Embedded brand-engine table has an unexpected boundary: {name}")
    return value


def _hue_in_archetype(hue, archetype):
    low, high = archetype["min"], archetype["max"]
    return _integer(hue) and 0 <= hue < 360 and ((hue >= low or hue <= high) if low > high else low <= hue <= high)


def _shorten(value, limit):
    text = re.sub("[" + re.escape(JS_WHITESPACE) + "]+", " ", _clean(value))
    if len(text.encode("utf-16-le")) // 2 <= limit:
        return text
    fragment = _utf16_slice(text, limit - 1)
    space = fragment.rfind(" ")
    return (fragment[:space] if space > limit * .65 else fragment) + "…"


@lru_cache(maxsize=1)
def source_data():
    """Load and index pinned JSON tables; callers must not mutate this cache."""
    verify_sources()
    core = (SCRIPT_DIR / "brand_engine.cjs").read_text(encoding="utf-8")
    rows, fonts, database = (_literal(core, name) for name in ("PRESET_ROWS", "RECORDS", "DATABASE"))
    collation = json.loads((SCRIPT_DIR / "brand_engine_collation.json").read_text(encoding="utf-8"))
    if (collation["engine_sha256"] != SOURCE_HASHES["brand_engine.cjs"] or
            collation["cli_sha256"] != SOURCE_HASHES["brand_engine_cli.cjs"]):
        raise BrandEngineError("Fixed catalogue collation is bound to different brand-engine sources")
    presets = {}
    for row in rows:
        names, hues = [name.strip() for name in row[3].strip("{}").split(",")], row[4:7]
        if (len(names) != 3 or any(name not in ARCHETYPE_BY_NAME for name in names) or
                any(not _integer(h) or not 0 <= h < 360 for h in hues)):
            raise BrandEngineError("Invalid embedded CSV row " + str(row[0]))
        key = tuple(names)
        if key in presets:
            raise BrandEngineError("Duplicate embedded CSV preset: " + row[3])
        warnings = []
        for i, (name, hue) in enumerate(zip(names, hues)):
            a = ARCHETYPE_BY_NAME[name]
            if not _hue_in_archetype(hue, a):
                warnings.append(f"{ROLES[i]} {name} is {hue}° in CSV row {row[0]}, outside the earlier {a['min']}–{a['max']}° wheel range. The CSV value is kept exactly.")
        presets[key] = dict(id=row[0], group=row[1], clusterId=row[2], set=row[3], archetypes=names, hues=hues, warnings=warnings)
    font_rows = []
    for record in fonts:
        if not _clean(record.get("font_name")):
            continue
        assigned = re.search(r"\{([^{}]+)\}", _clean(record.get("target_archetype_set_label")))
        evaluated = {key: normalize(record.get(source)) for key, source in
                     [("primary", "primary_archetype"), ("secondary", "secondary_archetype"), ("shadow", "shadow_archetype")]}
        font_rows.append({"record": record, "name": record["font_name"],
                          "assigned": [n for n in map(normalize, assigned[1].split(",")) if n] if assigned else [],
                          "evaluated": evaluated, "traits": _unique(evaluated.values()),
                          "worlds": _unique("Sci-Fi" if w == "Science Fiction" else w for w in (record.get("world_of_font") or [])),
                          "special": record.get("category") == "symbol" or bool(SPECIAL_PURPOSE.search(record["font_name"]))})
    font_names = [font["name"] for font in font_rows]
    if len(set(font_names)) != len(font_names) or set(font_names) != set(collation["font_names"]):
        raise BrandEngineError("Fixed font collation does not cover the exact catalogue")
    aesthetic_rows = []
    for record in database["aesthetics"]:
        worlds, prediction = normalize_worlds(record["worlds"]), record.get("gptPrediction")
        accepted = False
        if record.get("source") == "gpt-approved" and prediction and prediction.get("predictedWorldId") == record.get("approvedWorldId"):
            try:
                accepted = worlds == normalize_worlds(prediction.get("worlds")) and bool(_clean(prediction.get("reasoning")))
            except BrandEngineError:
                pass
        def safe_url(value):
            return _clean(value) if _clean(value).lower().startswith("https://") else None
        aesthetic_rows.append({"id": record["id"], "name": record["aesthetic"], "worlds": worlds, "category": record["category"],
                               "manualOverride": record.get("source") == "manual-override",
                               "description": _shorten(prediction["reasoning"], 280) if accepted else f"Approved assignment: {' + '.join(worlds)}. No current reference description supplied.",
                               "descriptionSource": "Approved reference commentary" if accepted else "Approved assignment only",
                               "referenceUrl": safe_url(record.get("sourcePageUrl")),
                               "imageUrl": safe_url(record.get("sourceImageUrl") or (record.get("image") or {}).get("sourceUrl"))})
    ids = [record["id"] for record in aesthetic_rows]
    if len(set(ids)) != len(ids) or set(ids) != set(collation["aesthetic_ids"]):
        raise BrandEngineError("Fixed aesthetic collation does not cover the exact catalogue")
    aesthetic_rank = {key: i for i, key in enumerate(collation["aesthetic_ids"])}
    aesthetic_rows.sort(key=lambda record: aesthetic_rank[record["id"]])
    return {"presets": presets, "fonts": font_rows, "font_rank": {name: i for i, name in enumerate(collation["font_names"])},
            "aesthetics": aesthetic_rows, "aesthetic_rank": aesthetic_rank,
            "aesthetic_source": {"filename": "aesthetic-worlds-export.json", "recordCount": len(database["aesthetics"]),
                                 "schemaVersion": database["schemaVersion"], "exportedAt": database["exportedAt"]},
            "lenses": json.loads((SCRIPT_DIR / "../references/brand-creative-lenses.json").read_text(encoding="utf-8")),
            "aesthetic_index": json.loads((SCRIPT_DIR / "../references/brand-aesthetics-index.json").read_text(encoding="utf-8"))}


def lookup_preset(selections):
    if not isinstance(selections, list) or len(selections) != 3:
        return None
    names = [s if isinstance(s, str) else s["name"] for s in selections]
    return deepcopy(source_data()["presets"].get(tuple("Everyman" if n == "Regular Person" else n for n in names)))


def suggested_preset(selections):
    names = [s if isinstance(s, str) else s["name"] for s in selections]
    names = ["Everyman" if n == "Regular Person" else n for n in names]
    if len(set(names)) != 2:
        return None
    repeated = next(n for n in names if names.count(n) == 2)
    return lookup_preset([repeated, repeated, next(n for n in names if n != repeated)])


def world_settings(names, neutral_world="blend"):
    if not isinstance(names, list) or not 1 <= len(names) <= 3 or len(set(names)) != len(names):
        raise BrandEngineError("Select one, two or three different worlds.")
    chosen = []
    for name in names:
        world = next((w for w in WORLDS if w["name"] == name), None)
        if world is None:
            raise BrandEngineError("Unknown world: " + _js_string(name))
        chosen.append(world)
    low, high = min(w["min"] for w in chosen), max(w["max"] for w in chosen)
    tones = chosen if neutral_world == "blend" else [w for w in chosen if w["name"] == neutral_world]
    if not tones:
        raise BrandEngineError("The tonal world must be one of the selected worlds.")
    return {"min": low, "max": high, "exactMid": (low + high) / 2, "mid": _midpoint(low, high),
            "black": _midpoint(min(w["black"] for w in tones), max(w["black"] for w in tones)),
            "white": _midpoint(min(w["white"] for w in tones), max(w["white"] for w in tones)),
            "tonalRule": neutral_world, "names": list(names)}


def genre_settings(name):
    genre = next((g for g in GENRES if g["name"] == name), None)
    if genre is None:
        raise BrandEngineError("Unknown mental movie: " + _js_string(name))
    return {**genre, "exactMid": (genre["min"] + genre["max"]) / 2, "mid": _midpoint(genre["min"], genre["max"])}


def default_state():
    preset = lookup_preset(["Hero", "Explorer", "Ruler"])
    return {"version": 4.7, "name": "", "archetypes": [{"name": name, "h": preset["hues"][i]} for i, name in enumerate(preset["archetypes"])],
            "worlds": ["Fantasy"], "genre": "Golden Fleece", "brightness": None, "saturation": None,
            "neutralWorld": "blend", "activeRole": 0, "hueMode": "preset"}


def validate_state(value):
    if not isinstance(value, dict):
        raise BrandEngineError("Invalid session.")
    state = default_state()
    if isinstance(value.get("name"), str):
        state["name"] = _utf16_slice(value["name"], 100)
    if not isinstance(value.get("archetypes"), list) or len(value["archetypes"]) != 3:
        raise BrandEngineError("A session must contain three archetypes.")
    if "hueMode" in value and value["hueMode"] not in ("preset", "custom"):
        raise BrandEngineError("Unknown hue mode.")
    state["hueMode"] = "custom" if value.get("hueMode") == "custom" else "preset"
    state["archetypes"] = []
    for selection in value["archetypes"]:
        if not isinstance(selection, dict):
            raise BrandEngineError("Invalid archetype selection.")
        name = selection.get("name")
        if name == "Regular Person":
            name = "Everyman"
        if not isinstance(name, str) or name not in ARCHETYPE_BY_NAME:
            raise BrandEngineError("Unknown archetype: " + _js_string(name))
        hue = selection.get("h")
        if state["hueMode"] == "custom" and (not _integer(hue) or not 0 <= hue < 360):
            raise BrandEngineError("Manual hues must be whole numbers from 0° to 359°.")
        state["archetypes"].append({"name": name, "h": hue if state["hueMode"] == "custom" else None})
    if state["hueMode"] == "preset":
        preset = lookup_preset(state["archetypes"])
        for i, archetype in enumerate(state["archetypes"]):
            archetype["h"] = preset["hues"][i] if preset else None
    state["worlds"] = list(value.get("worlds") or [])
    state["neutralWorld"] = _nullish(value.get("neutralWorld"), "blend")
    world, genre = world_settings(state["worlds"], state["neutralWorld"]), genre_settings(value.get("genre"))
    state["genre"] = genre["name"]
    for key, bounds in (("brightness", world), ("saturation", genre)):
        number = value.get(key)
        if number is not None and (not _integer(number) or not bounds["min"] <= number <= bounds["max"]):
            raise BrandEngineError(key + " is outside the selected range.")
        state[key] = number
    active = value.get("activeRole")
    state["activeRole"] = active if _integer(active) and 0 <= active < 3 else 0
    return state


def hsv_to_hsl(hue, saturation, brightness):
    v, s = brightness / 100, saturation / 100
    lightness = v * (1 - s / 2)
    sl = 0 if lightness <= 0 or lightness >= 1 else (v - lightness) / min(lightness, 1 - lightness)
    return {"h": hue % 360, "s": _clamp(sl * 100), "l": lightness * 100}


def _from_hsv(hue, saturation, brightness, extra=None):
    h, s, b = (hue % 360) / 60, saturation / 100, brightness / 100
    chroma = b * s
    x, m = chroma * (1 - abs(h % 2 - 1)), b - chroma
    parts = ((chroma, x, 0) if h < 1 else (x, chroma, 0) if h < 2 else (0, chroma, x)
             if h < 3 else (0, x, chroma) if h < 4 else (x, 0, chroma) if h < 5 else (chroma, 0, x))
    rgb = [half_up(_clamp((channel + m) * 255, 0, 255)) for channel in parts]
    maximum = max(rgb)
    cmyk = ({"c": 0, "m": 0, "y": 0, "k": 100} if maximum == 0 else
            {**{key: _clamp((maximum - channel) / maximum * 100) for key, channel in zip(("c", "m", "y"), rgb)},
             "k": _clamp((255 - maximum) / 255 * 100)})
    return {**(extra or {}), "hsb": {"h": hue % 360, "s": saturation, "b": brightness},
            "hsl": hsv_to_hsl(hue, saturation, brightness), "rgb": rgb,
            "hex": "#" + "".join(f"{channel:02X}" for channel in rgb), "cmyk": cmyk}


def _from_hsl(hue, saturation, lightness, extra):
    sl, ll = saturation / 100, lightness / 100
    v = ll + sl * min(ll, 1 - ll)
    result = _from_hsv(hue, 0 if v == 0 else _clamp(2 * (1 - ll / v) * 100), v * 100, extra)
    result["hsl"] = {"h": hue % 360, "s": saturation, "l": lightness}
    return result


def palette(value):
    state = validate_state(value)
    world, genre = world_settings(state["worlds"], state["neutralWorld"]), genre_settings(state["genre"])
    brightness, saturation = _nullish(state["brightness"], world["mid"]), _nullish(state["saturation"], genre["mid"])
    preset = lookup_preset(state["archetypes"])
    shared = {"world": world, "genre": genre, "brightness": brightness, "saturation": saturation,
              "preset": preset, "hueMode": state["hueMode"], "presetSource": deepcopy(PRESET_SOURCE),
              "warnings": list(preset["warnings"]) if preset else []}
    if state["hueMode"] == "preset" and preset is None:
        return {**shared, "available": False, "colours": [], "suggestion": suggested_preset(state["archetypes"]),
                "reason": "No CSV preset exists for this exact ordered combination."}
    colours = [_from_hsv(a["h"], saturation, brightness,
                        {"key": KEYS[i], "role": ROLES[i], "tag": TAGS[i], "index": i, "archetype": a["name"]})
               for i, a in enumerate(state["archetypes"])]
    neutrals = []
    for i, kind in enumerate(("black", "white"), 3):
        candidates = [c for c in colours if ARCHETYPE_BY_NAME[c["archetype"]]["group"] == kind]
        pool = candidates or colours
        chosen = min(pool, key=lambda c: (c["hsb"]["h"] if kind == "white" else -c["hsb"]["h"], c["index"]))
        neutrals.append(_from_hsl(chosen["hsl"]["h"], chosen["hsl"]["s"], world[kind],
                                 {"key": kind, "role": ROLES[i], "tag": TAGS[i], "index": i, "archetype": chosen["archetype"],
                                  "sourceIndex": chosen["index"], "sourceRole": chosen["role"], "sourceHue": chosen["hsb"]["h"],
                                  "fallback": not candidates, "sourceCandidates": [c["index"] for c in pool],
                                  "sourceHsl": dict(chosen["hsl"]), "targetLightness": world[kind]}))
    return {**shared, "available": True, "colours": colours + neutrals}


def _body_eligible(font):
    record = font["record"]
    return (record.get("category") in ("text_sans", "text_serif", "monospace") and record.get("clarity") != "low"
            and re.match(r"^(?:Playwrite|Edu)\s", font["name"], re.I | re.ASCII) is None)


def _role_weight(names, ordered):
    return sum(weight for name, weight in zip(ordered, (3, 2, 1)) if name in names)


def classify_font(font, ordered):
    wanted = _unique(ordered)
    assigned = [name for name in wanted if name in font["assigned"]]
    evaluated = [name for name in wanted if name in font["traits"]]
    exact = font["assigned"] == list(ordered)
    use_assigned = exact or len(assigned) > len(evaluated) or (len(assigned) == len(evaluated) and _role_weight(assigned, ordered) >= _role_weight(evaluated, ordered))
    matched = assigned if use_assigned else evaluated
    tier = "exact" if exact else "full" if len(matched) == len(wanted) else "pair" if len(matched) >= 2 else "single" if len(matched) == 1 else "none"
    return {"tier": tier, "label": TIER_LABELS[tier], "basis": "assigned blend" if use_assigned else "evaluated traits",
            "matchedArchetypes": matched, "unmatchedArchetypes": [n for n in wanted if n not in matched],
            "evaluatedMatchedArchetypes": evaluated, "evaluatedMissingArchetypes": [n for n in wanted if n not in evaluated],
            "shadowOnlyMatches": [n for n in matched if font["evaluated"]["shadow"] == n and font["evaluated"]["primary"] != n and font["evaluated"]["secondary"] != n],
            "assignedOrderedArchetypes": list(font["assigned"]), "assignedOrderMatches": exact}


def _font_score(font, match, ordered, worlds, role):
    r, primary, secondary = font["record"], font["evaluated"]["primary"], font["evaluated"]["secondary"]
    score = _role_weight(match["matchedArchetypes"], ordered) * 20
    score += sum((3 if primary == n else 2 if secondary == n else 0) * weight for n, weight in zip(ordered, (3, 2, 1))) * 3
    score += (20 if primary == ordered[0] else 0) + (8 if secondary == ordered[1] else 0)
    score += sum(w in worlds for w in font["worlds"]) * 4
    score += 4 if r.get("archetype_confidence") == "high" else 2 if r.get("archetype_confidence") == "medium" else 0
    score += 8 if r.get("clarity") == "high" else 3 if r.get("clarity") == "medium" else 0
    if role == "secondary":
        score += (18 if r.get("category") in ("text_sans", "text_serif") else 0) + (4 if r.get("ornament_level") == "plain" else 0) + (2 if r.get("spacing_letters") == "open" else 0)
    else:
        score += (8 if r.get("category") in ("display_sans", "display_serif", "text_sans", "text_serif") else 0) + (3 if r.get("originality_level") == "distinctive" else 0)
    return score


def _font_candidate(font, match):
    r = font["record"]
    letterforms = ("clarity", "shape_family", "stroke_width_class", "stroke_contrast", "width", "x_height_size", "spacing_letters", "slant_band", "ornament_level", "primary_impression", "dominant_feature", "counterdominant_feature")
    return {"fontName": font["name"], "category": r["category"], "categoryLabel": CATEGORY_LABELS.get(r["category"], _clean(r["category"]).replace("_", " ")),
            "match": deepcopy(match), "assessedArchetypes": dict(font["evaluated"]), "sourceConfidence": r.get("archetype_confidence") or None,
            "worlds": list(font["worlds"]), "bodyTextCandidate": _body_eligible(font), "letterforms": {key: r[key] for key in letterforms if r.get(key) is not None},
            "sourceAssignment": {"id": r.get("target_archetype_set_id"), "label": r.get("target_archetype_set_label") or None, "reason": r.get("target_archetype_set_match_reason") or None},
            "sourceEvidence": list(r.get("archetype_evidence") or []), "sourceRecordId": r.get("record_id") or None, "specimenUrl": r.get("google_font_url") or None}


def _font_shortlist(pool, ordered, worlds, role, matches):
    rank = source_data()["font_rank"]
    ranked = [(font, matches[font["name"]]) for font in pool if matches[font["name"]]["tier"] != "none"]
    ranked.sort(key=lambda item: (TIER_ORDER[item[1]["tier"]], -_role_weight(item[1]["matchedArchetypes"], ordered),
                                  -_font_score(item[0], item[1], ordered, worlds, role), rank[item[0]["name"]]))
    counts = {tier: sum(match["tier"] == tier for _, match in ranked) for tier in ("exact", "full", "pair", "single")}
    chosen = []
    for tier in counts:
        group = [entry for entry in ranked if entry[1]["tier"] == tier]
        for priority in _unique(_role_weight(match["matchedArchetypes"], ordered) for _, match in group):
            peers = [entry for entry in group if _role_weight(entry[1]["matchedArchetypes"], ordered) == priority]
            categories = set()
            for entry in peers:
                if len(chosen) >= 6:
                    break
                category = entry[0]["record"]["category"]
                if category not in categories:
                    chosen.append(entry)
                    categories.add(category)
            for entry in peers:
                if len(chosen) >= 6:
                    break
                if entry not in chosen:
                    chosen.append(entry)
        if len(chosen) >= 6:
            break
    best = ranked[0][1]["tier"] if ranked else "none"
    return {"bestTier": best, "bestTierLabel": TIER_LABELS[best], "availableMatchCounts": counts,
            "candidates": [_font_candidate(font, match) for font, match in chosen]}


def confirmed_font(name, ordered):
    value = _clean(name)
    if not value:
        return None
    font = next((f for f in source_data()["fonts"] if f["name"].lower() == value.lower()), None)
    result = {"fontName": value, "status": "User-confirmed; retain this font for this role.", "inCatalogue": font is not None}
    if font:
        result.update(catalogueEvidence=_font_candidate(font, classify_font(font, ordered)), specialPurpose=font["special"])
    else:
        result["note"] = "No matching family name in the supplied catalogue; do not invent an archetype classification."
    return result


@lru_cache(maxsize=16)
def _font_recommendation(ordered, worlds, primary_name, secondary_name):
    eligible = [f for f in source_data()["fonts"] if not f["special"]]
    primary_fixed, secondary_fixed = confirmed_font(primary_name, ordered), confirmed_font(secondary_name, ordered)
    matches = {f["name"]: classify_font(f, ordered) for f in eligible}
    primary = _font_shortlist([f for f in eligible if not secondary_fixed or f["name"].lower() != secondary_fixed["fontName"].lower()], ordered, worlds, "primary", matches)
    secondary = _font_shortlist([f for f in eligible if _body_eligible(f) and (not primary_fixed or f["name"].lower() != primary_fixed["fontName"].lower())], ordered, worlds, "secondary", matches)
    wanted = _unique(ordered)
    counts = {tier: sum(match["tier"] == tier for match in matches.values()) for tier in TIER_LABELS}
    if counts["exact"]:
        summary = f"{counts['exact']} font {'has an' if counts['exact'] == 1 else 'families have an'} exact ordered assignment for this blend."
    elif counts["full"]:
        summary = f"No exact ordered assignment. {counts['full']} font {'covers' if counts['full'] == 1 else 'families cover'} all {len(wanted)} distinct selected {'archetype' if len(wanted) == 1 else 'archetypes'}."
    elif counts["pair"]:
        summary = f"No full-blend match. {counts['pair']} font families match two of your three archetypes; the unmatched archetype is shown."
    elif counts["single"]:
        summary = "No full-blend or two-archetype match. Only one-archetype suggestions are available; their gaps are shown."
    else:
        summary = "No usable archetype match in the supplied catalogue. The AI must flag this gap and label any outside suggestion as unclassified."
    return {"engineVersion": "1.0", "source": {**FONT_SOURCE, "recordCount": len(source_data()["fonts"]), "eligibleFamilyCount": len(eligible)},
            "selectedOrderedArchetypes": list(ordered), "distinctSelectedArchetypes": wanted, "summary": summary, "availableMatchCounts": counts,
            "matchingPolicy": [
                "Use exact ordered target assignments first, then fonts covering every distinct selected archetype, then two-archetype fallbacks, then explicitly partial one-archetype suggestions.",
                "Assigned blends and evaluated primary / secondary / shadow traits are separate source evidence. A shadow trait is not automatically the brand’s tertiary archetype. Coverage can use either source, never a union of both.",
                "Repeated selections reinforce that archetype; they are not counted as two different matches. Within the same tier, prefer the primary-led pair, then primary + tertiary, then secondary + tertiary, with evaluated role alignment, legibility and world fit as tie-breaks.",
                "Secondary candidates are filtered for readable text categories; known icon, barcode, symbol, music, maths, placeholder and guide-only families are excluded from both roles. These filters do not verify language support or actual font files.",
                "Each list is a shortlist of up to six families with category variety within each tier. Lower tiers provide pairing options when stronger matches are scarce; matching tiers are not quality ratings.",
            ], "archetypeAliases": {"orphan": "Everyman", "warrior": "Hero", "seeker": "Explorer", "destroyer": "Outlaw", "fool": "Jester"},
            "worldAliases": {"Science Fiction": "Sci-Fi"}, "confirmedPrimary": primary_fixed, "confirmedSecondary": secondary_fixed,
            "primary": primary, "secondary": secondary}


def recommend_fonts(state, primary_font="", secondary_font=""):
    ordered = [normalize(a if isinstance(a, str) else a.get("name")) for a in (state.get("archetypes") or [])]
    if len(ordered) != 3 or not all(ordered):
        raise BrandEngineError("Font matching needs three valid selected archetypes.")
    worlds = _unique("Sci-Fi" if w == "Science Fiction" else w for w in (state.get("worlds") or []))
    return deepcopy(_font_recommendation(tuple(ordered), tuple(worlds), _clean(primary_font), _clean(secondary_font)))


def _spread(items, count):
    if len(items) <= count:
        return list(items)
    if count < 1:
        return []
    if count == 1:
        return [items[0]]
    return [items[half_up(i * (len(items) - 1) / (count - 1))] for i in range(count)]


def recommend_aesthetics(worlds, focus_id=""):
    selected = normalize_worlds(worlds)
    data = source_data()
    candidates = []
    for record in data["aesthetics"]:
        if not all(w in selected for w in record["worlds"]):
            continue
        exact = record["worlds"] == selected
        tier = "exact" if exact else "pair" if len(record["worlds"]) == 2 else "single"
        candidates.append({**deepcopy(record), "match": {"tier": tier,
                           "label": "Exact world match" if exact else "Two-world component" if tier == "pair" else "Single-world component",
                           "matchedWorlds": list(record["worlds"]), "missingWorlds": [w for w in selected if w not in record["worlds"]]}})
    candidates.sort(key=lambda row: (-len(row["worlds"]), data["aesthetic_rank"][row["id"]]))
    grouped = {}
    for candidate in candidates:
        key = "|".join(candidate["worlds"])
        if key not in grouped:
            grouped[key] = {"key": key, "label": ("Exact match · " + " + ".join(candidate["worlds"]) if candidate["match"]["tier"] == "exact" else " + ".join(candidate["worlds"]) + " component"),
                            "worlds": list(candidate["worlds"]), "missingWorlds": list(candidate["match"]["missingWorlds"]), "candidates": []}
        grouped[key]["candidates"].append(candidate)
    groups = sorted(grouped.values(), key=lambda g: (-len(g["worlds"]), sum((WORLD_ORDER.index(w) + 1) * 6 ** (3 - i) for i, w in enumerate(g["worlds"]))))
    exact = [c for c in candidates if c["match"]["tier"] == "exact"]
    shortlist = _spread(exact, 6)
    for coverage in (2, 1):
        if len(shortlist) >= 6:
            break
        components = [g for g in groups if len(g["worlds"]) == coverage and g["missingWorlds"]]
        round_index = 0
        while len(shortlist) < 6 and any(round_index < len(g["candidates"]) for g in components):
            for group in components:
                if len(shortlist) >= 6:
                    break
                if round_index < len(group["candidates"]):
                    shortlist.append(group["candidates"][round_index])
            round_index += 1
    focused = next((c for c in candidates if c["id"] == _clean(focus_id)), None)
    if focused and not any(c["id"] == focused["id"] for c in shortlist):
        if len(shortlist) >= 6:
            shortlist[-1] = focused
        else:
            shortlist.append(focused)
    exact_count, partial_count = len(exact), len(candidates) - len(exact)
    if exact_count:
        summary = f"{exact_count} {'aesthetic matches' if exact_count == 1 else 'aesthetics match'} {' + '.join(selected)} exactly." + (" Component suggestions use only the selected worlds." if partial_count else "")
    elif candidates:
        summary = f"No exact aesthetic is assigned to {' + '.join(selected)}. Component suggestions show which selected worlds they cover and which are missing."
    else:
        summary = "No aesthetic is assigned to the selected worlds in the supplied database."
    return {"source": deepcopy(data["aesthetic_source"]), "selectedWorlds": selected, "summary": summary,
            "exactCount": exact_count, "partialCount": partial_count, "totalCount": len(candidates),
            "groups": groups, "shortlist": shortlist, "focused": focused, "allCandidates": candidates}


def _matching_aesthetics(requested, worlds, override):
    if requested is MISSING:
        requested = []
    if not isinstance(requested, list) or any(not isinstance(value, str) for value in requested):
        raise BrandEngineError("aesthetics must be an array of names or catalogue IDs.")
    selected = normalize_worlds(worlds)
    records = []
    for value in requested:
        query = _clean(value).lower()
        found = next((r for r in source_data()["aesthetic_index"] if r["name"].lower() == query or r["id"].lower() == query), None)
        if not found:
            records.append({"requested": value, "status": "not_found", "record": None})
            continue
        outside, missing = [w for w in found["worlds"] if w not in selected], [w for w in selected if w not in found["worlds"]]
        status = ("approved_creative_override" if override else "outside_selected_worlds") if outside else "compatible_component" if missing else "compatible_exact"
        records.append({"requested": value, "status": status, "outsideSelectedWorlds": outside,
                        "uncoveredSelectedWorlds": missing, "record": deepcopy(found)})
    union = _unique(w for r in records for w in (r["record"]["worlds"] if r["record"] else []))
    return {"requested": records, "combinedRequestedWorlds": union, "exceedsCalculatorWorldLimit": len(union) > 3, "overrideApproved": override,
            "policy": "Requested aesthetics span more than the calculator maximum of 3 worlds. Keep the palette world state valid; an approved cross-aesthetic creative override does not change palette arithmetic." if len(union) > 3 else "Only compatible catalogue directions are automatic recommendations; record any approved creative override separately."}


def run(value):
    """Return the JavaScript CLI's JSON result without invoking a subprocess."""
    verify_sources()
    if not isinstance(value, dict):
        raise BrandEngineError("Input must be a JSON object.")
    if not isinstance(value.get("archetypes"), list) or len(value["archetypes"]) != 3:
        raise BrandEngineError("archetypes requires exactly 3 names in Primary, Secondary, Tertiary order.")
    normalized = list(map(normalize, value["archetypes"]))
    if not all(normalized):
        raise BrandEngineError("Unknown archetype. Use names from the source catalogue.")
    worlds = normalize_worlds(value.get("worlds"))
    journey = _nullish(value.get("journey"), value.get("genre"))
    if not _truthy(journey):
        raise BrandEngineError("journey is required; choose one source mental movie.")
    custom = value.get("hue_mode") == "custom"
    if "hue_mode" in value and value["hue_mode"] not in ("preset", "custom"):
        raise BrandEngineError("hue_mode must be preset or custom.")
    if custom and (not isinstance(value.get("hues"), list) or len(value["hues"]) != 3):
        raise BrandEngineError("Explicit custom hue mode needs hues with exactly 3 integers.")
    state = validate_state({**default_state(), "name": value.get("name") if _truthy(value.get("name")) else "",
                            "archetypes": [{"name": name, "h": value["hues"][i] if custom else None} for i, name in enumerate(normalized)],
                            "worlds": worlds, "genre": journey, "brightness": value.get("brightness"), "saturation": value.get("saturation"),
                            "neutralWorld": _nullish(value.get("neutral_world"), "blend"), "hueMode": "custom" if custom else "preset"})
    colours = palette(state)
    fonts = recommend_fonts(state, _nullish(value.get("primary_font"), ""), _nullish(value.get("secondary_font"), ""))
    weights = None
    if "expression_weights" in value:
        supplied = value["expression_weights"]
        if (not isinstance(supplied, list) or len(supplied) != 3 or any(not _finite(w) or w < 0 for w in supplied) or sum(supplied) <= 0):
            raise BrandEngineError("expression_weights must be 3 supplied nonnegative finite values with a positive total.")
        weights = {"values": deepcopy(supplied), "units": _nullish(value.get("expression_weight_units"), "unspecified user units"),
                   "provenance": "Explicit input; not a default or source-mandated percentage"}
    aesthetics = recommend_aesthetics(worlds)
    requested = _matching_aesthetics(value.get("aesthetics", MISSING), worlds, value.get("approved_aesthetic_override") is True)
    notices = []
    if not colours["available"]:
        notices.append("The exact ordered archetype preset is absent. No hues were invented. A suggested preset, if supplied, requires an explicit ordered-state change.")
    if colours["hueMode"] == "custom":
        notices.append("Applied hues are explicit custom values, not the exact CSV preset.")
    if len(worlds) > 1 and state["neutralWorld"] == "blend":
        notices.append("Mixed-world neutral lightness uses the HTML implementation midpoint assumption.")
    if requested["exceedsCalculatorWorldLimit"]:
        notices.append(requested["policy"])
    if any(r["status"] in ("outside_selected_worlds", "not_found") for r in requested["requested"]):
        notices.append("At least one requested aesthetic is not an automatic compatible match; inspect its status.")
    data = source_data()
    lenses = data["lenses"]
    return {"schema_version": "1.0", "status": "ok" if colours["available"] else "preset_unavailable",
            "source": {"name": "Brand Colour Studio v4.7", "preset": deepcopy(PRESET_SOURCE), "font": deepcopy(FONT_SOURCE), "aesthetic": deepcopy(data["aesthetic_source"])},
            "state": state, "archetype_roles": [{"role": ROLES[i], "name": name, "lens": lenses["ARCHETYPE_LENSES"][name]} for i, name in enumerate(normalized)],
            "creative_expression_weights": weights,
            "font_matching_role_weights": {"values": [3, 2, 1], "meaning": "Internal preference weights used by source font-ranking functions only; not creative brand-expression percentages."},
            "world_lenses": [{"name": name, "lens": lenses["WORLD_LENSES"][name]} for name in worlds],
            "customer_journey": {"name": journey, "lens": lenses["MOVIE_LENSES"][journey], "hero": "customer"},
            "palette": colours, "fonts": fonts,
            "aesthetics": {**requested, "compatibleSummary": aesthetics["summary"], "compatibleCount": aesthetics["totalCount"], "exactCount": aesthetics["exactCount"], "shortlist": aesthetics["shortlist"]},
            "notices": notices, "interpretation": "Source classifications and creative lenses are art-direction inputs, not scientific personality or subconscious-influence claims."}


def _json_input(value):
    def reject_constant(constant):
        raise BrandEngineError("Invalid JSON numeric constant: " + constant)
    return json.loads(value, parse_constant=reject_constant)


def _number_argument(value):
    """The JavaScript Number(string) forms accepted by the reference CLI."""
    text = _clean(value)
    if not text:
        return 0
    if re.fullmatch(r"0[xX][0-9a-fA-F]+|0[bB][01]+|0[oO][0-7]+", text):
        return int(text, 0)
    if re.fullmatch(r"[+-]?(?:Infinity|(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)", text):
        return float(text)
    return math.nan


def input_from_args(argv):
    if not argv or "--help" in argv or "-h" in argv:
        return None
    if argv[0] in ("--input", "--json"):
        if len(argv) != 2:
            raise BrandEngineError("Use " + argv[0] + (" followed by one local JSON file path." if argv[0] == "--input" else " followed by one JSON object string."))
        return _json_input(Path(argv[1]).read_text(encoding="utf-8") if argv[0] == "--input" else argv[1])
    if argv == ["-"]:
        return _json_input(sys.stdin.read())
    result, i = {}, 0
    mapping = {"--journey": "journey", "--primary-font": "primary_font", "--secondary-font": "secondary_font", "--neutral-world": "neutral_world"}
    while i < len(argv):
        arg = argv[i]
        i += 1
        if arg == "--approved-aesthetic-override":
            result["approved_aesthetic_override"] = True
            continue
        if i >= len(argv):
            raise BrandEngineError("Missing value for " + arg)
        value = argv[i]
        i += 1
        if arg in ("--archetypes", "--worlds", "--aesthetics"):
            result[arg[2:]] = [part for part in map(_clean, value.split("|" if arg == "--aesthetics" else ",")) if part]
        elif arg in ("--brightness", "--saturation"):
            result[arg[2:]] = _number_argument(value)
        elif arg in mapping:
            result[mapping[arg]] = value
        else:
            raise BrandEngineError("Unknown argument: " + arg)
    return result


def main(argv=None):
    try:
        value = input_from_args(sys.argv[1:] if argv is None else argv)
        if value is None:
            print("Brand engine: offline ordered archetype, palette, font and aesthetic lookup.\n\nUsage:\n  python scripts/brand_engine.py --input brief.json\n  python scripts/brand_engine.py --archetypes Magician,Ruler,Outlaw --worlds Sci-Fi --journey 'Rites of Passage'\n\nJSON input and result follow the unchanged brand_engine_cli.cjs contract. No Node runtime is required.")
        else:
            print(json.dumps(run(value), ensure_ascii=True, allow_nan=False, indent=2))
        return 0
    except (BrandEngineError, OSError, ValueError, TypeError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
