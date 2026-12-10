#!/usr/bin/env python3
"""Local image planning, honest provider handoffs, rights checks and fallbacks.

Prompt/cutout concepts adapted from 99phx/documentary-collage-motion,
skills/documentary-collage-motion/references/06-assets-and-prompts.md,
with opt-in source pregrading informed by references/02-colors-and-looks.md
and scripts/style_grade.py in the same upstream skill,
commit c2c32f4f26680fad736008cfea066403c24473c7, Paul Dantas (2026), MIT.
Notice: third_party/documentary-collage-motion/LICENSE. Original implementation.

No remote generation client is embedded here. The host observes capabilities,
performs tool calls, and supplies real local result files through an injected
callable or an exact request/result handoff. Missing results remain pending.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import date, datetime, timezone
from fractions import Fraction
import hashlib
import ipaddress
import inspect
import json
import math
import marshal
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler

from asset_manifest import load_manifest, require_asset, file_sha256, confined_file

CAPABILITY_SCHEMA = "documentary-image-capabilities/1"
PLAN_SCHEMA = "documentary-image-plan/1"
PROVENANCE_SCHEMA = "documentary-image-provenance/1"
REQUEST_SCHEMA = "documentary-image-request/1"
RESULT_SCHEMA = "documentary-image-result/1"
PROVIDER_KINDS = ("host", "web", "connector", "local_model", "procedural")
TEMPLATES = {
    "cutout_character": "A clearly fictional full-body illustrative figure, photographic paper texture, crisp studio rim lighting, centred with generous margins; no frame, no border.",
    "cutout_object": "One isolated unbranded prop in three-quarter view, believable material texture, soft directional light, generous clean margins, crisp silhouette; no floor.",
    "cutout_hand": "A top-down illustrative hand performing the specified action, natural proportions and material detail, generous margins, softly lit subject.",
    "diorama_plate": "An illustrative architectural world in one-point perspective, atmospheric haze and fine film texture, an empty open foreground reserved for a composited hero, no watermark.",
    "paper_surface": "A blank physical paper surface with fine fibres and subtle stains, an entirely clear centre, soft flat even lighting, no watermark.",
    "flatlay_desk": "A top-down tactile work surface, thematic unbranded props strictly along the outer edges, the central 65 percent clear for compositing, diagonal window lighting, no watermark.",
    "crumple_sprite": "A crumpled paper ball with tactile folds, crisp silhouette and internal crease shadows; no cast shadow on the backdrop.",
}
PURPOSE_TEMPLATE = {"cutout_sheet": "cutout_object", "cutout_person": "cutout_character", "cutout_character": "cutout_character",
                    "cutout_object": "cutout_object", "cutout_hand": "cutout_hand",
                    "background_plate": "diorama_plate", "diorama_plate": "diorama_plate",
                    "texture": "paper_surface", "document_prop": "paper_surface",
                    "paper_surface": "paper_surface", "flatlay_desk": "flatlay_desk",
                    "crumple_sprite": "crumple_sprite", "thumbnail_hero": "cutout_object"}
NOTICE = ("Provider and permission records bind declarations and actual local bytes. "
          "They do not authenticate ownership or certify visual quality. Gate 1 inspection remains required.")


class ProviderRefused(RuntimeError):
    """An actual adapter refusal, including an observed rate limit."""


class ProviderUnavailable(ProviderRefused):
    """An observed provider capability became unavailable."""


def _now():
    return datetime.now(timezone.utc).isoformat()


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise ValueError(name + " must be nonempty text")
    return value.strip()


def _id(value):
    value = _text(value, "image/provider id")
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value) is None or value in {".", ".."}:
        raise ValueError("Image/provider ids must be portable names")
    return value


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _guard(path):
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("Image paths must not follow symbolic links")
    return path


def _atomic(path, data):
    path = _guard(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        _guard(path)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _json(path, value):
    _atomic(path, (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode())


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _file(path):
    path = _guard(path)
    if not path.is_file():
        raise ValueError("Expected an existing local file: " + str(path))
    return {"path": str(path), "sha256": file_sha256(path), "size_bytes": path.stat().st_size}


def _verify(record):
    actual = _file(record["path"])
    if actual["sha256"] != record.get("sha256") or ("size_bytes" in record and actual["size_bytes"] != record["size_bytes"]):
        raise ValueError("Recorded image/evidence bytes changed: " + record["path"])
    return Path(actual["path"])


def _sheet_cell(source, cell):
    """Find quiet gutters near each nominal third and keep registration per row.

    At the nominal cut one hand-drawn prop may protrude into the neighbouring
    cell. Prefer the centre of a clean gap. Do not attempt to repair a missing
    gutter by painting over an object.
    """
    import numpy as np
    from PIL import Image
    if (type(cell) is not int or not 0 <= cell < 9 or source.width != source.height
            or source.width < 90):
        raise ValueError("Expected a square source and one of nine planned cells")
    side = source.width
    y, x = divmod(cell, 3)

    def gutters(width, crop):
        limits = [0]
        span = max(2, width // 28)
        for k in (1, 2):
            mid = round(width*k/3)
            strip = np.asarray(crop(mid-span,mid+span).convert("RGB"), dtype=np.int16)
            neutral = strip[(np.ptp(strip,axis=2) <= 12)
                            & (np.abs(strip.mean(axis=2)-128) <= 28)]
            base = np.median(neutral, axis=0) if len(neutral) else 128
            foreground = (np.ptp(strip,axis=2)>12) | (np.max(np.abs(strip-base),axis=2)>15)
            density = foreground.sum(axis=0)
            if density[span] == 0:
                cut = span
            else:
                # Choose the nearest clear run and use a little space on either side.
                choices = np.flatnonzero(density == density.min())
                cut = min(choices, key=lambda pos: abs(pos-span))
            left = right = int(cut)
            while left and density[left-1] == 0:
                left -= 1
            while right+1 < len(density) and density[right+1] == 0:
                right += 1
            limits.append(mid-span+(left+right+1)//2)
        return limits+[width]

    rows = gutters(side, lambda a,b: source.crop((0,a,side,b)).transpose(Image.Transpose.TRANSPOSE))
    top, bottom = rows[y:y+2]
    cols = gutters(side, lambda a,b: source.crop((a,top,b,bottom)))
    box = (cols[x], top, cols[x+1], bottom)
    return source.crop(box), box


def _sheet_alpha(image, key):
    """Retain coloured cloth or ink whose brightness happens to match the grey."""
    import numpy as np
    from PIL import Image
    rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
    chroma = np.ptp(rgb, axis=2)
    edge = np.concatenate((chroma[0], chroma[-1], chroma[:,0], chroma[:,-1]))
    cutoff = int(np.clip(np.percentile(edge, 75)+4, 8, 18))
    colour = np.clip((chroma-cutoff)*32, 0, 255).astype(np.uint8)
    return Image.fromarray(np.maximum(np.asarray(key), colour))


def _retain_paper(coverage, data, source_sha256, cell):
    """Restore verified opaque material inside a cutout, never outside its cell."""
    from PIL import ImageDraw
    if (not isinstance(data, dict) or data.get("source_sha256") != source_sha256
            or type(data.get("cell")) is not int or data["cell"] != cell or type(cell) is not int
            or type(data.get("polygons")) is not list or not data["polygons"]):
        raise ValueError("An opacity repair must match the original sheet and selected cell")
    restored = coverage.copy()
    draw = ImageDraw.Draw(restored)
    for points in data["polygons"]:
        if not isinstance(points, list) or len(points) < 3:
            raise ValueError("A repair polygon needs at least three vertices")
        ring = []
        for vertex in points:
            if (not isinstance(vertex, list) or len(vertex) != 2
                    or not all(type(v) in (int,float) and 0 <= v <= 1 for v in vertex)):
                raise ValueError("Use normalized coordinates inside this source cell")
            ring.append(tuple(min(d-1,round(v*d)) for v,d in zip(vertex, coverage.size)))
        draw.polygon(ring, fill=255)
    return restored


def _preserve(source, directory, prefix):
    before = _file(source)
    suffix = Path(source).suffix.lower() or ".bin"
    target = _guard(Path(directory) / (_id(prefix) + "-" + before["sha256"][:16] + suffix))
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if file_sha256(target) != before["sha256"]:
            raise ValueError("An immutable source copy was altered")
    else:
        with Path(source).open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
    if _file(source) != before or file_sha256(target) != before["sha256"]:
        raise ValueError("Source changed during preservation")
    return _file(target)


def _profile(value):
    from look_profile import load_profile
    if isinstance(value, dict):
        runtime = value.get("_runtime", {})
        if not runtime.get("profile_path"):
            raise ValueError("Pass a look-profile path or a dictionary returned by load_profile")
        profile = load_profile(runtime["profile_path"])
        if runtime.get("sha256") != profile["_runtime"]["sha256"]:
            raise ValueError("The loaded look profile changed")
        if value.get("_active_chapter") is not None:
            from compositor.collage_looks import profile_for_chapter
            return profile_for_chapter(profile, value["_active_chapter"])
        return profile
    return load_profile(value)


def _asset_profile(profile, chapter):
    if profile.get("look_preset") == "era_split" or profile.get("_active_chapter") is not None:
        from compositor.collage_looks import profile_for_chapter
        if chapter is None and profile.get("_active_chapter") is not None: return profile
        return profile_for_chapter({**profile,"look_preset":"era_split"}, chapter)
    if chapter is not None and profile.get("_active_chapter") != chapter:
        raise ValueError("The asset chapter does not match its actual look profile")
    return profile


def _dimensions(size, aspect):
    if isinstance(size, int) and not isinstance(size, bool):
        ratio = Fraction(str(aspect).replace(":", "/"))
        size = (size, round(size / ratio)) if ratio >= 1 else (round(size * ratio), size)
    if not isinstance(size, (list, tuple)) or len(size) != 2 or any(type(n) is not int or not 16 <= n <= 8192 for n in size):
        raise ValueError("Image dimensions must be two integers from16 through8192 pixels")
    ratio = Fraction(str(aspect).replace(":", "/"))
    if ratio <= 0 or abs(size[0] / size[1] - float(ratio)) > 2 / min(size):
        raise ValueError("Pixel dimensions disagree with the requested aspect")
    return tuple(size)


def _url(value, name):
    value = _text(value, name)
    p = urlparse(value)
    if p.scheme not in {"http", "https"} or not p.hostname or p.username or p.password or any(c.isspace() for c in value) or any(c in value for c in '<>"'):
        raise ValueError(name + " must be a public HTTP(S) URL without embedded credentials")
    if p.hostname.lower() in {"localhost", "localhost.localdomain"} or p.hostname.lower().endswith(".localhost"):
        raise ValueError("Local network image URLs are not source evidence")
    try:
        address = ipaddress.ip_address(p.hostname)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise ValueError("Non-public network image URLs are not permitted")
    return value


def _license(value):
    text = _text(value, "licence name").lower().strip().replace("_", "-")
    clean = re.sub(r"[\s-]+", " ", text)
    # Parse canonical CC links only. A licence-shaped path on another
    # domain, or a longer URL containing it, is not a CC declaration.
    cc_url = re.fullmatch(r"https?://(?:www\.)?creativecommons\.org/(publicdomain|licenses)/([a-z-]+)/([1-4]\.0|2\.5)/?", text)
    if cc_url:
        family, terms, version = cc_url.groups()
        if family == "licenses":
            clean = "cc " + terms.replace("-", " ") + " " + version
        elif version == "1.0":
            clean = {"mark": "public domain mark", "zero": "cc0"}.get(terms, "")
    if clean in {"public domain", "public domain mark", "public domain mark 1.0", "pdm 1.0", "no known restrictions"}:
        return {"name": "Public domain", "attribution_required": False, "share_alike": False, "nc": False, "nd": False}
    if clean in {"cc0", "cc0 1.0", "cc0 1.0 universal"}:
        return {"name": "CC0-1.0", "attribution_required": False, "share_alike": False, "nc": False, "nd": False}
    for custom in ("unsplash", "pexels", "pixabay"):
        if clean in {custom, custom + " licence", custom + " license", custom + " content license", custom + " content licence"}:
            return {"name": custom.title() + " License", "attribution_required": False, "share_alike": False, "nc": False, "nd": False}
    match = re.fullmatch(r"cc\s+by(?P<mod>(?:\s+(?:nc|nd|sa))*)(?:\s+(?P<version>[1-4]\.0|2\.5))?", clean)
    if match:
        mods = match.group("mod").split()
        if len(mods) != len(set(mods)) or ("nd" in mods and "sa" in mods):
            raise ValueError("Ambiguous Creative Commons terms")
        return {"name": "CC-BY" + "".join("-" + m.upper() for m in mods) + ("-" + match.group("version") if match.group("version") else ""),
                "attribution_required": True, "share_alike": "sa" in mods, "nc": "nc" in mods, "nd": "nd" in mods}
    raise ValueError("Reuse licence is missing, unsupported or not cleared: " + value)


def _rights(metadata, *, project_use, edits):
    if not isinstance(metadata, dict):
        raise ValueError("Web reuse requires source and licence metadata")
    for key in ("source_page_url", "direct_file_url", "license_url"):
        _url(metadata.get(key), key)
    author = _text(metadata.get("author"), "source author")
    retrieved = _text(metadata.get("retrieved_at"), "retrieval date")
    try:
        date.fromisoformat(retrieved[:10])
    except ValueError as exc:
        raise ValueError("Retrieval date must start with YYYY-MM-DD") from exc
    if project_use not in {"commercial", "noncommercial"}:
        raise ValueError("Project use must be commercial or noncommercial")
    if any(metadata.get(key) for key in ("watermarked", "watermarked_stock", "has_watermark")):
        raise ValueError("Watermarked images and stock previews are not cleared sources")
    if type(metadata.get("user_owned", False)) is not bool:
        raise ValueError("Ownership must be declared as a boolean")
    if metadata.get("user_owned"):
        _text(metadata.get("owner_declaration"), "the user's ownership/use declaration")
        license_record = {"name": "User-owned", "attribution_required": False, "share_alike": False, "nc": False, "nd": False}
    else:
        license_record = _license(metadata.get("license_name"))
    if license_record["nc"] and project_use == "commercial":
        raise ValueError("Non-commercial terms do not permit this commercial/brand project")
    if license_record["nd"] and edits:
        raise ValueError("No-derivatives terms do not permit cutout, grade, crop or collage")
    if metadata.get("all_rights_reserved") or (metadata.get("editorial_only") and project_use == "commercial"):
        raise ValueError("The image restrictions exclude this use")
    if metadata.get("identifiable_private_person"):
        raise ValueError("Identifiable private individuals cannot be sourced through the web-image route")
    if metadata.get("identifiable_public_figure") and metadata.get("usage_context", "advertising" if project_use == "commercial" else "documentary") == "advertising":
        release = metadata.get("release_evidence")
        if not isinstance(release, dict):
            raise ValueError("Advertising use of an identifiable public figure needs a recorded release")
        _verify(release)
    if metadata.get("contains_logo") and not (metadata.get("usage_context") == "factual_commentary" and not edits):
        raise ValueError("Other-company marks require unchanged factual-commentary use")
    source_host = urlparse(metadata["source_page_url"]).hostname.lower()
    if source_host == "archive.org" or source_host.endswith(".archive.org"):
        field = metadata.get("archive_license_field")
        if not field or _license(field)["name"] != license_record["name"]:
            raise ValueError("An archive item needs an explicit matching reuse licence field")
    evidence = metadata.get("rights_evidence")
    if not isinstance(evidence, dict):
        raise ValueError("A locally saved licence/permission page and its hash are required")
    _verify(evidence)
    if metadata.get("user_owned") and not metadata.get("owner_declaration"):
        raise ValueError("User-site ownership needs the user's explicit declaration")
    return {**deepcopy(metadata), "author": author, "license": license_record, "edits": list(edits),
            "project_use": project_use, "notice": NOTICE}


def register_web_image(path, *, source_page_url=None, direct_file_url=None, author=None,
                       license_name=None, license_url=None, retrieved_at=None,
                       rights_evidence=None, edits=None, project_use="commercial",
                       metadata=None, provenance_path=None, **declarations):
    """Validate an already downloaded image and hash its saved permission evidence.

    This checks recorded terms; it does not infer rights from the hosting site.
    A registration with edits=[] represents an unchanged source. request_image
    rechecks permission for its actual pregrade/resize before deriving a plate.
    """
    from PIL import Image
    info = deepcopy(metadata or {})
    for key, value in {"source_page_url": source_page_url, "direct_file_url": direct_file_url,
                       "author": author, "license_name": license_name, "license_url": license_url,
                       "retrieved_at": retrieved_at, "rights_evidence": rights_evidence}.items():
        if value is not None:
            info[key] = value
    info.update(declarations)
    edits = [] if edits is None else edits
    if not isinstance(edits, list) or any(not isinstance(x, str) or not x.strip() for x in edits):
        raise ValueError("Edits must be a list of actual named operations")
    rights = _rights(info, project_use=project_use, edits=edits)
    record = _file(path)
    with Image.open(path) as im:
        im.verify()
    result = {"provider": "web", "source": record, "rights": rights, "registered_at": _now()}
    if provenance_path:
        _json(provenance_path, result)
    return result


class _PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _url(newurl, "redirect URL")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_web_image(metadata, out_path, *, project_use="commercial", edits=None,
                    byte_budget=64 * 1024 * 1024, timeout=30):
    """Optional explicitly invoked urllib fetch after local rights verification.

    The per-file byte budget bounds memory/disk, not the number of planned images.
    All source discovery and licence-page inspection happen in the host first.
    """
    from PIL import Image
    edits = ["grade", "resize", "collage"] if edits is None else edits
    _rights(metadata, project_use=project_use, edits=edits)
    if type(byte_budget) is not int or byte_budget <= 0 or not 0 < timeout <= 60:
        raise ValueError("Supply a positive byte budget and a timeout up to60 seconds")
    output = _guard(out_path)
    if output.exists():
        raise ValueError("Fetch output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
            request = Request(_url(metadata["direct_file_url"], "direct image URL"), headers={"User-Agent": "DocumentaryLocalImageFetch/1"})
            with build_opener(_PublicRedirect()).open(request, timeout=timeout) as response:
                _url(response.url, "final image URL")
                total = 0
                while block := response.read(min(1024 * 1024, byte_budget + 1 - total)):
                    total += len(block)
                    if total > byte_budget:
                        raise ValueError("Image exceeds the declared per-file byte budget")
                    stream.write(block)
            stream.flush(); os.fsync(stream.fileno())
        with Image.open(temporary) as im:
            im.verify()
        os.replace(temporary, output)
        return register_web_image(output, metadata=metadata, edits=edits, project_use=project_use)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def detect_providers(capabilities=None, adapters=None):
    """Report only capabilities explicitly observed by the current host/session.

    Manifest: {schema:documentary-image-capabilities/1, providers:[{id, kind,
    name, available, observed_in_session, evidence, mode:callback|handoff,
    already_installed, enabled, paid}]}. Connector/local availability also
    requires already_installed and enabled. No discovery invokes a service.
    """
    if isinstance(capabilities, (str, Path)):
        capabilities = _load(capabilities)
    capabilities = capabilities or {"schema": CAPABILITY_SCHEMA, "providers": []}
    if not isinstance(capabilities, dict) or capabilities.get("schema") != CAPABILITY_SCHEMA or not isinstance(capabilities.get("providers"), list):
        raise ValueError("Use an explicit documentary-image-capabilities/1 manifest")
    adapters = adapters or {}
    result, ids = [], set()
    for supplied in capabilities["providers"]:
        row = deepcopy(supplied)
        ident = _id(row.get("id"))
        if ident in ids or ident == "procedural" or row.get("kind") not in PROVIDER_KINDS[:-1]:
            raise ValueError("Providers need unique ids and a supported external/local kind")
        ids.add(ident)
        _text(row.get("name"), "provider name")
        declared = row.get("available") is True and row.get("observed_in_session") is True and bool(row.get("evidence"))
        if row.get("kind") in {"connector", "local_model"}:
            declared = declared and row.get("already_installed") is True and row.get("enabled") is True
        if row.get("mode") not in {"callback", "handoff"}:
            raise ValueError("Provider mode must be callback or handoff")
        row["available"] = bool(declared and (row["mode"] == "handoff" or callable(adapters.get(ident))))
        if type(row.get("paid")) is not bool:
            row["available"] = False
            row["unavailable_reason"] = "An explicit boolean paid declaration is required"
            row["paid"] = None
        row["confirm_before_paid_calls"] = row["paid"]
        row["availability_scope"] = "Explicit session declaration and adapter presence, not a successful remote request"
        result.append(row)
    result.append({"id": "procedural", "kind": "procedural", "name": "Local Pillow/NumPy", "mode": "builtin", "available": True, "paid": False, "confirm_before_paid_calls": False})
    return {"schema": CAPABILITY_SCHEMA, "providers": result, "observed_at": _now()}


def provider_order(*, subject_kind="illustrative", generation_enabled=True):
    if subject_kind not in {"real", "illustrative", "fictional"}:
        raise ValueError("Subject kind must be real, illustrative or fictional")
    order = ["user", "web", "host", "connector", "local_model", "procedural"] if subject_kind == "real" else ["user", "host", "web", "connector", "local_model", "procedural"]
    return order if generation_enabled else [x for x in order if x not in {"host", "connector", "local_model"}]


def build_prompt(purpose, prompt, aspect, size, cutout_ready, look_profile, *, template=None,
                 subject_kind="illustrative", subject_type="object"):
    profile = _profile(look_profile)
    _dimensions(size, aspect)
    template = template or PURPOSE_TEMPLATE.get(purpose)
    if template not in TEMPLATES:
        raise ValueError("Choose one of the seven image templates")
    if subject_type == "logo":
        raise ValueError("Logos must come from supplied vector files through the brand profile, never image generation")
    if subject_kind not in {"real", "illustrative", "fictional"}:
        raise ValueError("Unknown subject kind")
    subject = _text(prompt, "image subject prompt")
    palette = "; ".join(role + "=" + value for role, value in profile["palette"].items())
    texture = profile["textures"]
    material = "; ".join(str(k) + "=" + str(v) for k, v in texture.items())
    grade = profile["grade"]["parameters"]
    style = TEMPLATES[template]
    if purpose == "cutout_sheet":
        if not cutout_ready or subject_kind == "real" or aspect != "1:1":
            raise ValueError("Cutout sheets are square fictional collages")
        style = ("Square 3 by 3 sprite sheet of exactly NINE tactile editorial paper sculptures. "
                 "Each centred in its own equal square invisible cell. Leave a clear grey gutter "
                 "on ALL sides of each object. No dividers, no outlines of cells. Each separate "
                 "miniature fits fully inside 76 percent of its cell. Vibrant layered hand-cut "
                 "paper with visible fibre edges, sharply lit, very high contrast. Avoid grey on objects.")
    result = style + " Subject/action: " + subject + ". "
    result += "Brand palette roles: " + palette + ". Brand material: " + material + ". "
    result += "Lighting colour coherence: highlight tint " + json.dumps(grade["highlight_tint"]) + ", shadow tint " + json.dumps(grade["shadow_tint"]) + ". "
    if cutout_ready:
        result += "Completely flat uniform neutral grey #808080 background; no cast shadow, no backdrop shadow, no floor; preserve generous margins. "
    if subject_type == "document":
        result += "Illustrative reconstruction of a blank invented document; never imitate a genuine filing or publication. "
    result += "No text, no letters, no numbers, no logos, no trademarks, no watermark. All readable type will be composited separately. "
    result += "Aspect " + str(aspect) + "; pixels " + "x".join(map(str, _dimensions(size, aspect))) + "."
    if purpose == "cutout_sheet":
        result = result.rsplit("Aspect ", 1)[0] + "Square high-resolution contact sheet, 3 columns by 3 rows."
    return {"template": template, "prompt": result, "look_profile_sha256": profile["_runtime"]["sha256"],
            "generation_permitted": subject_kind != "real"}


def _procedural(request, profile, target):
    """Build useful original cutout/plate material, not an alleged photograph."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    from look_profile import color_rgb
    w, h = request["size"]
    seed = int(_digest({k: request[k] for k in ("asset_id", "template", "subject_prompt")})[:16], 16)
    rng = np.random.default_rng(seed)
    colors = {key: tuple(round(c * 255) for c in color_rgb(value)) for key, value in profile["palette"].items()}
    paper, ink, accent, base = (colors[k] for k in ("paper", "paper_ink", "primary_accent", "base"))
    template = request["template"]
    yy, xx = np.mgrid[0:h, 0:w]
    fine = rng.normal(0, 1.8 + profile["textures"]["strength"] * 30, (h, w))
    fibre = np.sin(xx * .15 + np.sin(yy * .019) * 2) + np.sin(yy * .73) * .7
    rgb = np.clip(np.asarray(paper)[None, None, :] + (fine + fibre)[..., None], 0, 255).astype(np.uint8)
    plate = Image.fromarray(rgb, "RGB").convert("RGBA")
    if template in {"cutout_object", "cutout_character", "cutout_hand", "crumple_sprite"}:
        plate = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(plate)
    def box(coords): return tuple(round(v * (w if i % 2 == 0 else h)) for i, v in enumerate(coords))
    def poly(points, fill): draw.polygon([(round(x*w), round(y*h)) for x,y in points], fill=fill)
    def line(points, fill, width=.009): draw.line([(round(x*w),round(y*h)) for x,y in points], fill=fill, width=max(1,round(min(w,h)*width)), joint="curve")
    description = template
    if template == "cutout_object":
        subject = request["subject_prompt"].lower()
        if any(term in subject for term in ("coin", "clock", "wheel", "dial", "token")):
            draw.ellipse(box((.17,.17,.83,.83)), fill=accent, outline=ink, width=max(1,w//100))
            draw.ellipse(box((.24,.24,.76,.76)), fill=paper, outline=ink, width=max(1,w//140))
            for angle in range(0,360,30):
                a=math.radians(angle); line([(.5+.23*math.cos(a),.5+.23*math.sin(a)),(.5+.27*math.cos(a),.5+.27*math.sin(a))],ink,.006)
            line([(.5,.33),(.5,.5),(.65,.57)],ink,.012)
            description="unlettered circular instrument / token"
        elif "stamp" in subject:
            draw.rounded_rectangle(box((.38,.17,.62,.57)), radius=max(2,w//20), fill=accent, outline=ink, width=max(1,w//120))
            draw.rounded_rectangle(box((.19,.52,.81,.76)), radius=max(2,w//45), fill=base, outline=ink, width=max(1,w//120))
            draw.rectangle(box((.24,.75,.76,.80)),fill=paper)
            description="unlettered physical stamp"
        else:
            poly([(.18,.32),(.59,.18),(.84,.35),(.45,.51)],paper)
            poly([(.18,.32),(.45,.51),(.45,.82),(.18,.63)],accent)
            poly([(.45,.51),(.84,.35),(.84,.65),(.45,.82)],base)
            line([(.18,.32),(.59,.18),(.84,.35),(.84,.65),(.45,.82),(.18,.63),(.18,.32)],ink,.009)
            line([(.40,.25),(.66,.43),(.66,.74)],paper,.035)
            description="folded parcel / physical symbolic prop"
    elif template == "cutout_character":
        draw.ellipse(box((.40,.09,.60,.28)),fill=paper,outline=ink,width=max(1,w//160))
        poly([(.34,.29),(.66,.29),(.74,.60),(.61,.65),(.59,.90),(.48,.90),(.48,.65),(.41,.90),(.30,.90),(.34,.61),(.26,.60)],base)
        poly([(.34,.30),(.47,.50),(.46,.69),(.31,.62)],accent)
        line([(.48,.30),(.51,.48),(.55,.30)],paper,.02)
        draw.rounded_rectangle(box((.60,.46,.79,.63)),radius=max(1,w//50),fill=paper,outline=ink,width=max(1,w//160))
        description="clearly illustrative fictional paper figure"
    elif template == "cutout_hand":
        poly([(.18,.76),(.30,.45),(.43,.40),(.48,.23),(.55,.20),(.60,.25),(.56,.45),(.68,.31),(.75,.33),(.77,.39),(.64,.55),(.78,.49),(.83,.54),(.80,.61),(.64,.69),(.49,.80)],paper)
        line([(.18,.76),(.30,.45),(.43,.40),(.48,.23),(.55,.20),(.60,.25),(.56,.45)],ink,.01)
        poly([(.14,.72),(.45,.82),(.39,.94),(.10,.86)],base)
        line([(.53,.51),(.80,.16)],accent,.024)
        description="illustrative articulated hand with an unlettered pen"
    elif template == "diorama_plate":
        draw.rectangle(box((0,0,1,.58)),fill=base)
        poly([(0,.1),(.42,.35),(.42,.68),(0,.88)],accent)
        poly([(1,.1),(.58,.35),(.58,.68),(1,.88)],ink)
        for k in range(6):
            y=.66+k*k*.009
            line([(0,y),(1,y)],accent,.004)
        for x in (0,.17,.33,.67,.83,1): line([(.5,.54),(x,1)],ink,.004)
        for side in [0,1]:
            for n in range(4):
                x=.04+n*.087 if side==0 else .71+n*.087
                top=.16+n*.047 if side==0 else .30-n*.047
                draw.rectangle(box((x,top,x+.05,.60)),fill=paper)
        haze=Image.new("RGBA",(w,h),paper+(0,)); hd=ImageDraw.Draw(haze)
        hd.ellipse(box((.30,.23,.70,.73)),fill=paper+(75,))
        plate=Image.alpha_composite(plate,haze.filter(ImageFilter.GaussianBlur(min(w,h)*.06)))
        description="invented one-point architectural diorama with an open foreground"
    elif template == "flatlay_desk":
        grain=np.sin(xx*.045+np.sin(yy*.008)*5)*5 + fine
        surface=np.clip(np.asarray(base)[None,None,:]+grain[...,None],0,255).astype(np.uint8)
        plate=Image.fromarray(surface,"RGB").convert("RGBA"); draw=ImageDraw.Draw(plate)
        for n in range(1,7): draw.line((0,n*h//7,w,n*h//7),fill=paper+(75,),width=max(1,h//300))
        draw.rounded_rectangle(box((.025,.08,.145,.40)),radius=max(1,w//100),fill=paper,outline=accent,width=max(1,w//140))
        for x,y in [(.88,.13),(.92,.24),(.88,.86),(.10,.87)]:
            draw.ellipse(box((x-.04,y-.04,x+.04,y+.04)),fill=accent,outline=ink,width=max(1,w//180))
        description="invented desk with props confined to the outer margins"
    elif template == "crumple_sprite":
        angles=np.linspace(0,2*math.pi,19,endpoint=False)
        radii=rng.uniform(.26,.36,len(angles))
        outline=[(.5+float(r)*math.cos(float(a)),.5+float(r)*math.sin(float(a))) for r,a in zip(radii,angles)]
        poly(outline,paper)
        for n in range(0,len(outline),2):
            centre=(.5+float(rng.uniform(-.08,.08)),.5+float(rng.uniform(-.08,.08)))
            poly([outline[n],outline[(n+1)%len(outline)],centre],tuple(max(0,c-18-n%4*7) for c in paper))
            line([outline[n],centre,outline[(n+4)%len(outline)]],ink,.003)
        description="original crumpled paper sprite with folded facets"
    else:
        draw.ellipse(box((.78,.76,.94,.92)),outline=tuple(max(0,c-15) for c in paper),width=max(1,w//160))
        description="blank fibre paper / invented document surface for real compositor type"
    target.parent.mkdir(parents=True,exist_ok=True)
    plate.save(target,format="PNG")
    return {"path":str(target),"provider_name":"Local Pillow/NumPy","seed":seed,"interpretation":description,
            "disclosure":"Original procedural illustration; not a photograph, genuine archival document or depiction of a real event.","generated_at":_now()}


def _factory_contract(factory):
    """Bind explicitly injected Python drawing code; JSON never imports code.

    Callers declare every local implementation/recipe dependency. This records
    those files and the callable's own source, not an inferred dependency graph.
    """
    if factory is None:
        return None
    if not isinstance(factory, dict) or not callable(factory.get("render")):
        raise ValueError("A procedural factory requires an explicit Python render callable")
    if not inspect.isfunction(factory["render"]) or factory["render"].__closure__:
        raise ValueError("Use a module-level procedural function with explicit recipe data, not hidden closure state")
    source = inspect.getsourcefile(factory["render"])
    if source is None or not Path(source).is_file():
        raise ValueError("The procedural callable must have a real, reviewable source file")
    declared = factory.get("source_files")
    if not isinstance(declared, list) or not declared:
        raise ValueError("Declare the procedural implementation and recipe source files")
    files = {_file(path)["path"]: _file(path) for path in [source, *declared]}
    return {"id": _id(factory.get("id")), "version": _text(factory.get("version"), "factory version"),
            "description": _text(factory.get("description"), "factory description"),
            "callable": {"qualified_name": factory["render"].__qualname__,
                         "code_sha256": hashlib.sha256(marshal.dumps(factory["render"].__code__)).hexdigest()},
            "source_files": [files[path] for path in sorted(files)],
            "scope": "Explicit callable source and caller-declared local dependencies; no automatic dependency discovery."}


class ImageSession:
    """One writer per project; atomically journal every request and actual result."""
    def __init__(self, project_dir, capabilities=None, adapters=None, *, project_use="commercial", generation_enabled=True, procedural_factory=None):
        if project_use not in {"commercial", "noncommercial"} or type(generation_enabled) is not bool:
            raise ValueError("Supply explicit project use and generation-enabled boolean")
        self.root=_guard(project_dir); self.root.mkdir(parents=True,exist_ok=True)
        self.adapters=dict(adapters or {})
        self.procedural_factory=procedural_factory
        self.factory_contract=_factory_contract(procedural_factory)
        self.capabilities=detect_providers(capabilities,self.adapters)
        self.project_use=project_use; self.generation_enabled=generation_enabled
        self.plan_path=self.root/"image_plan.json"; self.provenance_path=self.root/"provenance.json"

    def _owned(self,path):
        path=_guard(path if Path(path).is_absolute() else self.root/path).resolve()
        try: path.relative_to(self.root.resolve())
        except ValueError as exc: raise ValueError("Image outputs must stay inside their project") from exc
        return path

    def _save_plan(self,plan):
        done = [row for row in plan["images"] if row["status"] == "done"]
        plan["completed_images"] = len(done)
        plan["substitutions"] = [
            {"id": row["id"], "provider": row["result"]["provider"],
             "reasons": row["result"]["provenance"]["substitution_reasons"]}
            for row in done if row["result"]["provenance"]["substitution_reasons"]
        ]
        plan["updated_at"]=_now()
        plan["state_sha256"]=_digest({k:v for k,v in plan.items() if k!="state_sha256"})
        _json(self.plan_path,plan)

    def _plan(self):
        plan=_load(self.plan_path)
        if plan.get("schema")!=PLAN_SCHEMA or plan.get("state_sha256")!=_digest({k:v for k,v in plan.items() if k!="state_sha256"}):
            raise ValueError("Image plan integrity check failed")
        if plan["project_use"]!=self.project_use or plan["generation_enabled"]!=self.generation_enabled:
            raise ValueError("Resume with the same declared project use and generation setting")
        if plan.get("procedural_factory") is not None:
            self._verify_factory(plan["procedural_factory"])
        self._verify_journal(plan)
        return plan

    def _verify_journal(self, plan):
        """Recover missing sidecars from completed rows, never overwrite edits."""
        done = [r for r in plan["images"] if r["status"] == "done"]
        if not done:
            return
        expected = {r["id"]: r["result"]["provenance"] for r in done}
        missing = not _guard(self.provenance_path).exists()
        if missing:
            for row in done:
                self._check_result(row["result"])
            # Handoffs can finish out of planning order.
            images = sorted(expected.values(), key=lambda r: r["registered_at"])
            data = {"schema": PROVENANCE_SCHEMA, "images": images, "notice": NOTICE}
        else:
            data = _load(self.provenance_path)
            if data.get("schema") != PROVENANCE_SCHEMA or not isinstance(data.get("images"), list):
                raise ValueError("Image provenance has an invalid schema")
            actual = {r["asset_id"]: r for r in data["images"]}
            # A result can be journalled just before the process exits, ahead
            # of its plan checkpoint. _stored verifies it when the row resumes.
            if (len(actual) != len(data["images"])
                    or not actual.keys() <= {r["id"] for r in plan["images"]}
                    or any(actual.get(k) != v for k, v in expected.items())
                    or any(r["id"] in actual and actual[r["id"]]["request_sha256"] != r["request"]["request_sha256"]
                           for r in plan["images"])):
                raise ValueError("Image provenance conflicts with the recorded plan")
        credits = _guard(self.root / "CREDITS.md")
        content = self._credit_bytes(data)
        if credits.exists() and credits.read_bytes() != content:
            # Only recover the exact previous credits if the journal has
            # advanced by one image since the last saved plan checkpoint.
            old = {**data, "images": [entry for entry in data["images"] if entry["asset_id"] in expected]}
            if (missing or len(data["images"]) != len(done)+1
                    or data["images"][-1]["asset_id"] in expected
                    or credits.read_bytes() != self._credit_bytes(old)):
                raise ValueError("CREDITS.md conflicts with recorded image provenance")
            last = data["images"][-1]
            self._stored(last["asset_id"], last["request_sha256"])
            _atomic(credits, content)
        if missing:
            _json(self.provenance_path, data)
        if not credits.exists():
            _atomic(credits, content)

    def _verify_factory(self, expected=None):
        current=_factory_contract(self.procedural_factory)
        if current is None or current!=self.factory_contract or (expected is not None and current!=expected):
            raise ValueError("Procedural factory or declared source bytes changed; create a new image plan")
        return current

    def _custom_procedural(self, request, profile, target):
        contract=self._verify_factory(request["procedural_factory"])
        target=self._owned(target)
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():
            raise ValueError("An unrecorded procedural result already occupies its immutable target")
        result=self.procedural_factory["render"](deepcopy(request),deepcopy(profile),target)
        self._verify_factory(contract)
        if not isinstance(result,dict) or "path" not in result or self._owned(result["path"])!=target or not target.is_file():
            raise ValueError("A procedural factory must write and return the exact requested project PNG")
        preserved=[_preserve(_verify(record),self.root/"procedural_sources",contract["id"]+"-"+str(i))
                   for i,record in enumerate(contract["source_files"])]
        result=dict(result)
        result.update(provider_name="Original procedural artwork: "+contract["id"],
                      procedural={"factory":contract,"recipe":deepcopy(request["procedural_recipe"]),"preserved_sources":preserved})
        result.setdefault("disclosure","Original procedural illustration; invented artwork, not archival evidence.")
        result.setdefault("rights",{"license":"Original project procedural artwork", "attribution":"Implementation and recipe sources retained with the image provenance."})
        return result

    def create_plan(self,rows,*,look_profile):
        if not isinstance(rows,list) or not rows:
            raise ValueError("Plan every required image as a nonempty row list")
        profile=_profile(look_profile); prepared=[]; ids=set(); outputs=set()
        for original in rows:
            if not isinstance(original,dict): raise ValueError("Each image-plan row must be an object")
            row=deepcopy(original); ident=_id(row.get("id"))
            if ident in ids: raise ValueError("Image-plan ids must be unique")
            ids.add(ident); _text(row.get("shot_id"),"shot id")
            output=self._owned(row.get("out_path", "images/"+ident+".png"))
            if output in outputs: raise ValueError("Image rows cannot share an output file")
            outputs.add(output); row["out_path"]=str(output.relative_to(self.root))
            request=self._request(row["purpose"],row["prompt"],row["aspect"],row["size"],row.get("cutout_ready",False),profile,output,
                                  asset_id=ident,shot_id=row["shot_id"],template=row.get("template"),subject_kind=row.get("subject_kind","illustrative"),subject_type=row.get("subject_type","object"),
                                  reuse_approved=row.get("reuse_approved",False),input_images=row.get("input_images"),
                                  look_chapter=row.get("look_chapter"),pregrade_policy=row.get("pregrade_policy","error"),pregrade_reason=row.get("pregrade_reason"),procedural_recipe=row.get("procedural_recipe"))
            row.update(status="planned",request=request,attempts=[],result=None,chosen_provider=self._candidate_order(request,row.get("supplied"),row.get("web"))[0]["id"])
            prepared.append(row)
        contract={"rows":rows,"look_profile_sha256":profile["_runtime"]["sha256"],"project_use":self.project_use,"generation_enabled":self.generation_enabled}
        if any("procedural_recipe" in r["request"] for r in prepared):
            contract["procedural_factory"]=self._verify_factory()
        fingerprint=_digest(contract)
        if self.plan_path.exists():
            plan=self._plan()
            if plan["contract_sha256"]!=fingerprint: raise ValueError("Plan inputs changed; create a new project/plan instead of overwriting history")
            for row in plan["images"]:
                if row["status"]=="done": self._check_result(row["result"])
            return plan
        plan={"schema":PLAN_SCHEMA,"contract_sha256":fingerprint,"created_at":_now(),"project_use":self.project_use,
              "generation_enabled":self.generation_enabled,"look_profile":_file(profile["_runtime"]["profile_path"]),
              "capabilities":self.capabilities,"total_images":len(prepared),"count_notice":"Show this complete image list and total to the user before production.",
              "images":prepared,"paid_confirmations":{},"status":"planned","notice":NOTICE}
        if "procedural_factory" in contract:plan["procedural_factory"]=contract["procedural_factory"]
        self._save_plan(plan);return plan

    def confirm_paid_images(self,provider_id,*,expected_image_count,actor,confirmation):
        plan=self._plan();provider=next((p for p in self.capabilities["providers"] if p["id"]==provider_id and p["paid"]),None)
        if (provider is None or not provider["available"] or provider not in plan["capabilities"]["providers"]
                or type(expected_image_count) is not int or expected_image_count != plan["total_images"]):
            raise ValueError("Confirm the named paid provider and the complete project's planned image count")
        plan["paid_confirmations"][provider_id]={"expected_image_count":expected_image_count,"actor":_text(actor,"confirming actor"),
            "confirmation":_text(confirmation,"actual user confirmation"),"recorded_at":_now(),"contract_sha256":plan["contract_sha256"],
            "scope":"Caller-recorded user confirmation; the library cannot authenticate the speaker."}
        self._save_plan(plan)

    def _request(self,purpose,prompt,aspect,size,cutout_ready,look_profile,out_path,*,asset_id,shot_id=None,template=None,
                 subject_kind="illustrative",subject_type="object",reuse_approved=False,input_images=None,
                 look_chapter=None,pregrade_policy="error",pregrade_reason=None,procedural_recipe=None):
        if type(cutout_ready) is not bool or subject_type not in {"object","person","place","event","document","texture","logo"}:
            raise ValueError("Use a boolean cutout flag and a supported subject type")
        if type(reuse_approved) is not bool:
            raise ValueError("Generated-image reuse approval must be a boolean")
        if input_images and not reuse_approved: raise ValueError("Generated-image reuse requires explicit user approval")
        profile=_asset_profile(look_profile,look_chapter)
        built=build_prompt(purpose,prompt,aspect,size,cutout_ready,profile,template=template,subject_kind=subject_kind,subject_type=subject_type)
        record={"schema":REQUEST_SCHEMA,"asset_id":_id(asset_id),"shot_id":shot_id,"purpose":purpose,"subject_prompt":prompt,
                "aspect":str(aspect),"size":list(_dimensions(size,aspect)),"cutout_ready":cutout_ready,
                "subject_kind":subject_kind,"subject_type":subject_type,"template":built["template"],"prompt_used":built["prompt"],
                "look_profile_sha256":built["look_profile_sha256"],"generation_permitted":built["generation_permitted"],
                "out_path":str(self._owned(out_path)),"input_images":[_file(p) for p in (input_images or [])],"reuse_approved":bool(reuse_approved)}
        if profile.get("look_preset"):
            from compositor.collage_looks import grade_identity
            if pregrade_policy not in {"error","preserve_existing"}:
                raise ValueError("Unknown asset pregrade policy")
            if pregrade_policy=="preserve_existing":_text(pregrade_reason,"explicit existing-treatment reason")
            record.update(look_preset=profile["look_preset"],look_chapter=profile.get("_active_chapter"),
                          grade_identity=grade_identity(profile),pregrade_policy=pregrade_policy,pregrade_reason=pregrade_reason)
        if purpose == "cutout_sheet":
            position = procedural_recipe.get("sheet") if isinstance(procedural_recipe, dict) else None
            if (not isinstance(position, dict) or type(position.get("index")) is not int
                    or position["index"] < 1 or type(position.get("cell")) is not int
                    or not 0 <= position["cell"] < 9):
                raise ValueError("Each sheet cutout needs a positive sheet index and a cell from 0 to 8")
        if procedural_recipe is not None:
            if not isinstance(procedural_recipe,dict) or not procedural_recipe:
                raise ValueError("A procedural recipe must be a nonempty JSON object")
            record["procedural_recipe"]=json.loads(_canonical(procedural_recipe))
            if "geometry_constraint" in procedural_recipe:
                _text(procedural_recipe["geometry_constraint"], "required authored geometry")
            record["procedural_factory"]=self._verify_factory()
        record["request_sha256"]=_digest(record);return record

    def _candidate_order(self,request,supplied,web):
        rows=[]
        for kind in provider_order(subject_kind=request["subject_kind"],generation_enabled=self.generation_enabled):
            if kind=="user" and supplied: rows.append({"id":"user","kind":"user","available":True,"mode":"provided","paid":False})
            elif kind != "procedural" and request.get("procedural_recipe", {}).get("geometry_constraint") and request["subject_kind"] != "real":
                # An exact registered diagram must come from its authored drawing.
                continue
            elif kind=="web" and web: rows.append({"id":"provided_web","kind":"web","available":True,"mode":"provided","paid":False})
            elif kind not in {"host","connector","local_model"} or request["generation_permitted"]:
                rows.extend(p for p in self.capabilities["providers"] if p["kind"]==kind and p["available"])
        return rows

    def _check_result(self,result):
        for key in ("output","original"):
            _verify(result["provenance"][key])
        for record in result["provenance"].get("procedural",{}).get("preserved_sources",[]):_verify(record)
        rights=result["provenance"].get("rights",{})
        if rights.get("rights_evidence"): _verify(rights["rights_evidence"])
        if rights.get("release_evidence"): _verify(rights["release_evidence"])
        return result

    def _stored(self,ident,request_sha):
        if not self.provenance_path.exists():return None
        data=_load(self.provenance_path)
        if data.get("schema")!=PROVENANCE_SCHEMA:raise ValueError("Unknown provenance schema")
        for row in data["images"]:
            if row["asset_id"]==ident:
                if row["request_sha256"]!=request_sha:raise ValueError("An image id already belongs to a different request")
                return self._check_result({"status":"done","path":row["output"]["path"],"provider":row["provider"],"prompt_used":row["prompt_used"],"provenance":row})
        return None

    def _finish(self,request,provider,result,profile,attempts):
        import numpy as np
        from PIL import Image, ImageOps
        from compositor.finishing import numeric_grade
        for record in request["input_images"]:
            _verify(record)
        source=_guard(result["path"])
        rights=deepcopy(result.get("rights",{}));intended_edits=["profile pregrade", "resize", "collage"]
        if provider["kind"]=="web":
            registered=register_web_image(source,metadata=rights,project_use=self.project_use,edits=intended_edits)
            rights=registered["rights"]
        sheet = (request["purpose"] == "cutout_sheet" and provider["kind"] in {"host","connector","local_model"})
        if sheet and self.plan_path.exists() and self.provenance_path.exists():
            # Also enforce the shared original on callbacks and single-ID
            # handoffs. A partial retry must not silently combine two sheets.
            index = request["procedural_recipe"]["sheet"]["index"]
            peers = {r["id"] for r in self._plan()["images"]
                     if r["purpose"] == "cutout_sheet"
                     and r["request"]["procedural_recipe"]["sheet"]["index"] == index}
            digest = _file(source)["sha256"]
            for prior in _load(self.provenance_path)["images"]:
                if (prior["asset_id"] in peers and prior["provider_kind"] in {"host","connector","local_model"}
                        and prior["original"]["sha256"] != digest):
                    raise ValueError("Cannot mix cells from a different original in this sheet")
        raw=_preserve(source,self.root/"originals","sheet" if sheet else request["asset_id"])
        for key in ("rights_evidence","release_evidence"):
            if rights.get(key):
                evidence=_verify(rights[key]);rights[key]=_preserve(evidence,self.root/"rights",request["asset_id"]+"-"+key)
        with Image.open(source) as opened:
            im=ImageOps.exif_transpose(opened).convert("RGBA")
        original_size=list(im.size)
        source_is_cutout=im.getchannel("A").getextrema()[0] < 255
        edits=["profile pregrade", "collage"] if provider["kind"]=="web" else ["profile pregrade"]
        if sheet:
            position = request.get("procedural_recipe", {}).get("sheet", {})
            cell = position.get("cell")
            im, box = _sheet_cell(im, cell)
            edits.insert(0, f"Cutout sheet cell {cell} at {box}")
        repair = result.get("opacity_repair")
        if repair is not None and not (sheet and result.get("extract_neutral_key")):
            raise ValueError("Opacity repair requires a generated sheet and neutral key")
        if result.get("extract_neutral_key"):
            if not request["cutout_ready"] or provider["kind"] not in {"host", "connector", "local_model"}:
                raise ValueError("Neutral key extraction requires a generated cutout request")
            from collage_cutouts import matte
            coverage, report = matte(im, None, method="auto", key_tolerance=.065, key_softness=.04)
            if sheet:
                coverage = _sheet_alpha(im, coverage)
                edits.append("Retain coloured paper near the neutral key luminance")
                if repair is not None:
                    coverage = _retain_paper(coverage,repair,raw["sha256"],cell)
                    edits.append("Restore opaque material with source-bound polygons")
            if coverage.getextrema() != (0, 255):
                raise ValueError("Neutral key lacks clear foreground and transparent background")
            im.putalpha(coverage)
            source_is_cutout = True
            edits.append("collage cutout using " + report["method_used"] + " before grade")
        preparation=None
        if profile.get("look_preset"):
            from compositor.collage_looks import pregrade_asset, stamp_pregrade, grade_identity, PRE_GRADE_MARKER
            if request.get("grade_identity")!=grade_identity(profile) or request.get("look_chapter")!=profile.get("_active_chapter"):
                raise ValueError("The image request is bound to a different actual grade/chapter")
            im,preparation=pregrade_asset(im,profile,preserve_neutral_key=request["cutout_ready"],
                                         existing=request.get("pregrade_policy","error"),reason=request.get("pregrade_reason"))
        # Fit within the requested plate; preserve the entire subject, with alpha
        # outside it. Never crop a hand/head or fabricate missing source pixels.
        if im.size!=tuple(request["size"]):
            edits.append("fit entire source inside requested plate with transparent padding")
            im=ImageOps.contain(im,tuple(request["size"]),Image.Resampling.LANCZOS)
            fitted=Image.new("RGBA",tuple(request["size"]),(0,0,0,0));fitted.alpha_composite(im,((fitted.width-im.width)//2,(fitted.height-im.height)//2))
            if preparation is not None:fitted.info.update(im.info)
            im=fitted
        array=np.asarray(im).copy();rgb=array[...,:3]/255.0
        grade=profile["grade"]["parameters"]
        if preparation is None:
            corrected=rgb*.82+numeric_grade(rgb,grade)*.18
            if request["cutout_ready"]:
                neutral=np.max(np.abs(array[...,:3].astype(np.int16)-128),axis=-1)<=1
                corrected[neutral]=rgb[neutral]
            array[...,:3]=np.clip(np.rint(corrected*255),0,255).astype(np.uint8)
        else:
            im,preparation=stamp_pregrade(im,preparation,operation="fit entire prepared source with transparent padding" if original_size!=list(im.size) else None)
        output=self._owned(request["out_path"])
        if output.suffix.lower()!=".png":raise ValueError("Derived image outputs use lossless .png")
        if output.exists():raise ValueError("Refusing to replace an unrecorded derived image")
        output.parent.mkdir(parents=True,exist_ok=True)
        temporary=output.with_name("."+output.name+".pending")
        try:
            if preparation is None:
                Image.fromarray(array,"RGBA").save(temporary,format="PNG")
            else:
                from PIL.PngImagePlugin import PngInfo
                metadata=PngInfo();metadata.add_text(PRE_GRADE_MARKER,im.info[PRE_GRADE_MARKER])
                im.save(temporary,format="PNG",pnginfo=metadata)
            os.replace(temporary,output)
        finally:temporary.unlink(missing_ok=True)
        _verify(raw)
        if _file(profile["_runtime"]["profile_path"])["sha256"]!=request["look_profile_sha256"]:raise ValueError("Profile changed while preparing an image")
        disclosure=result.get("disclosure") or ("Illustrative reconstruction; invented image, not genuine archival evidence." if provider["kind"] in {"host","connector","local_model","procedural"} else "Adapted source image; consult its provenance and licence.")
        row={"asset_id":request["asset_id"],"shot_id":request["shot_id"],"request_sha256":request["request_sha256"],
             "provider":provider["id"],"provider_kind":provider["kind"],"provider_name":result.get("provider_name",provider.get("name",provider["id"])),
             "prompt_used":request["prompt_used"] if provider["kind"] in {"host","connector","local_model","procedural"} else None,
             "search_query":request["subject_prompt"] if provider["kind"]=="web" else None,
             "acquired_at":result.get("generated_at",_now()),"registered_at":_now(),"seed":result.get("seed"),"cutout_requested":request["cutout_ready"],
             "is_cutout":source_is_cutout,"original":raw,"original_dimensions":original_size,"output":_file(output),
             "look_profile_sha256":request["look_profile_sha256"],"pregrade":preparation if preparation is not None else {"blend":.18,"parameters":grade,"neutral_key_background_protected":request["cutout_ready"],"master_grade_still_required":True},
             "rights":rights,"edits":edits,"intended_use":"collage in the recorded project","disclosure":disclosure,"on_screen_label_required":request["subject_kind"]=="real" and provider["kind"] in {"host","connector","local_model","procedural"},
             "interpretation":result.get("interpretation"),"attempts":deepcopy(attempts),"substitution_reasons":[a["reason"] for a in attempts if a.get("status") in {"refused","unavailable","paid_confirmation_missing","generation_disallowed"}],
             "gate1":"unreviewed","notice":NOTICE}
        if repair is not None:
            row["opacity_repair"] = deepcopy(repair)
        if result.get("procedural") is not None:row["procedural"]=deepcopy(result["procedural"])
        data=_load(self.provenance_path) if self.provenance_path.exists() else {"schema":PROVENANCE_SCHEMA,"images":[],"notice":NOTICE}
        if any(r["asset_id"]==row["asset_id"] for r in data["images"]):raise ValueError("Provenance id already exists")
        data["images"].append(row);_json(self.provenance_path,data);self._credits(data)
        return {"status":"done","path":str(output),"provider":provider["id"],"prompt_used":row["prompt_used"],"provenance":row}

    def _credits(self, data):
        _atomic(self.root / "CREDITS.md", self._credit_bytes(data))

    @staticmethod
    def _credit_bytes(data):
        lines=["# Image credits and source disclosures","",NOTICE,""]
        for row in data["images"]:
            rights=row.get("rights",{});lic=rights.get("license",{})
            lines.extend(["## "+row["asset_id"],"", "Provider: "+row["provider_name"]+". "+row["disclosure"],""])
            if isinstance(lic,dict) and lic:
                lines.extend(["Author: "+rights["author"]+". Licence: "+lic["name"]+".","", "Source: "+rights["source_page_url"],"", "Licence: "+rights["license_url"],"", "Edits: "+", ".join(row["edits"])+".",""])
                if lic["attribution_required"]:lines.extend(["Include this author, source and licence in the film's credits card or accompanying description.",""])
                if lic["share_alike"]:lines.extend(["Share-alike applies to this adapted image: distribute its adaptation under the recorded compatible licence, retain attribution and identify changes. This record does not resolve rights in unrelated film elements.",""])
            elif isinstance(lic,str):
                lines.extend(["Permission: "+lic+". "+str(rights.get("attribution", "")), ""])
            if row["on_screen_label_required"]:lines.extend(["On-screen disclosure required: Illustrative reconstruction.",""])
        return ("\n".join(lines) + "\n").encode()

    def request_image(self,purpose,prompt,aspect,size,cutout_ready,look_profile,out_path,*,asset_id=None,shot_id=None,template=None,
                      subject_kind="illustrative",subject_type="object",supplied=None,web=None,reuse_approved=False,input_images=None,
                      refused_providers=None,look_chapter=None,pregrade_policy="error",pregrade_reason=None,procedural_recipe=None):
        profile=_asset_profile(_profile(look_profile),look_chapter)
        request=self._request(purpose,prompt,aspect,size,cutout_ready,profile,out_path,asset_id=asset_id or Path(out_path).stem,
                              shot_id=shot_id,template=template,subject_kind=subject_kind,subject_type=subject_type,reuse_approved=reuse_approved,input_images=input_images,
                              look_chapter=profile.get("_active_chapter"),pregrade_policy=pregrade_policy,pregrade_reason=pregrade_reason,procedural_recipe=procedural_recipe)
        stored=self._stored(request["asset_id"],request["request_sha256"])
        if stored:return stored
        refused_providers = refused_providers or {}
        attempts = [{"provider": ident, "status": "refused", "reason": _text(reason, "observed refusal")}
                    for ident, reason in refused_providers.items()]
        for provider in self._candidate_order(request,supplied,web):
            ident,kind=provider["id"],provider["kind"]
            if ident in refused_providers:
                continue
            if provider["paid"]:
                plan=self._plan() if self.plan_path.exists() else None
                confirmation=plan.get("paid_confirmations",{}).get(ident) if plan else None
                if confirmation:
                    planned = next((r for r in plan["images"] if r["id"] == request["asset_id"]), None)
                    if not planned or planned["request"] != request or planned["status"] != "planned":
                        raise ValueError("This paid request is outside the approved image plan")
                if (not confirmation or confirmation["contract_sha256"] != plan["contract_sha256"]
                        or confirmation["expected_image_count"] != plan["total_images"]
                        or provider not in plan["capabilities"]["providers"]):
                    attempts.append({"provider":ident,"status":"paid_confirmation_missing","reason":"No paid call made: present the complete image plan count and obtain the user's explicit confirmation first."});continue
            if provider["mode"]=="handoff":
                pending={"schema":REQUEST_SCHEMA,"provider":provider,"request":request,"attempts":attempts,"created_at":_now(),
                         "instructions":"Use the already available host tool or licensed source search. Return an actual local result and exact request_sha256; no result means no completed image."}
                _json(self.root/"handoffs"/(request["asset_id"]+".request.json"),pending)
                return {"status":"awaiting_external_result","provider":ident,"path":None,"prompt_used":request["prompt_used"],"request":request,"attempts":attempts,
                        "handoff_sha256":_digest(pending)}
            try:
                if kind=="user":
                    loaded=load_manifest(supplied["manifest"]);record,path=require_asset(loaded,supplied["asset_id"])
                    if record["kind"] not in {"photo","cutout","texture"}:raise ValueError("Use exact logo/font routes separately from image preparation")
                    rights=deepcopy(record["rights"])
                    if self.project_use=="commercial" and not rights["allows_commercial"]:
                        raise ValueError("Supplied image does not permit this commercial project")
                    if rights.get("evidence_path"):rights["rights_evidence"]=_file(confined_file(loaded["root"],rights["evidence_path"]))
                    result={"path":str(path),"rights":rights,"provider_name":"User-supplied cleared asset","disclosure":"User-supplied image; edits and exact original bytes retained."}
                elif kind=="web" and provider["mode"]=="provided":
                    result={"path":web["path"],"rights":web["metadata"],"provider_name":"Licensed web source"}
                elif kind=="procedural":
                    if not request["generation_permitted"]:
                        attempts.append({"provider": "generation", "status": "generation_disallowed",
                                         "reason": "No cleared factual source was available. Disclose the procedural illustration on screen."})
                    target=self.root/"procedural"/(request["asset_id"]+"-"+request["request_sha256"][:12]+".png")
                    result=self._custom_procedural(request,profile,target) if "procedural_recipe" in request else _procedural(request,profile,target)
                else:
                    result=self.adapters[ident](deepcopy(request))
                    if not isinstance(result,dict):raise ValueError("An image adapter must return a result object")
                    if result.get("status")=="refused":raise ProviderRefused(_text(result.get("reason"),"refusal reason"))
                    if kind in {"host","connector","local_model"} and result.get("prompt_used")!=request["prompt_used"]:
                        raise ValueError("Generated results must record the exact executed prompt")
                attempts.append({"provider":ident,"status":"produced","at":_now()})
                return self._finish(request,provider,result,profile,attempts)
            except ProviderRefused as exc:
                attempts.append({"provider":ident,"status":"refused","reason":_text(str(exc),"refusal reason"),"at":_now()})
        raise RuntimeError("No image produced; the procedural fallback must remain available")

    def run_plan(self,*,look_profile):
        plan=self._plan();profile=_profile(look_profile)
        if profile["_runtime"]["sha256"]!=plan["look_profile"]["sha256"]:raise ValueError("The plan's look profile changed")
        _verify(plan["look_profile"])
        for index,row in enumerate(plan["images"]):
            if row["status"]=="done":self._check_result(row["result"]);continue
            for record in row["request"]["input_images"]:
                _verify(record)
            if row["status"]=="awaiting_external_result":
                # The image and provenance may have been written immediately
                # before a crash, while the plan still has its pending row.
                stored = self._stored(row["id"], row["request"]["request_sha256"])
                if stored is None:
                    continue
                if (stored["provider"] != row["result"]["provider"]
                        or stored["path"] != row["request"]["out_path"]):
                    raise ValueError("Recorded result does not match its pending provider or destination")
                row.update(status="done", result=stored, attempts=stored["provenance"]["attempts"])
                self._save_plan(plan)
                continue
            result=self.request_image(row["purpose"],row["prompt"],row["aspect"],row["size"],row.get("cutout_ready",False),profile,self.root/row["out_path"],
                asset_id=row["id"],shot_id=row["shot_id"],template=row.get("template"),subject_kind=row.get("subject_kind","illustrative"),subject_type=row.get("subject_type","object"),
                supplied=row.get("supplied"),web=row.get("web"),input_images=row.get("input_images"),reuse_approved=row.get("reuse_approved",False),refused_providers=row.get("refused_providers"),
                look_chapter=row.get("look_chapter"),pregrade_policy=row.get("pregrade_policy","error"),pregrade_reason=row.get("pregrade_reason"),procedural_recipe=row.get("procedural_recipe"))
            row.update(status=result["status"],result=result,attempts=result.get("attempts",result.get("provenance",{}).get("attempts",[])))
            plan["status"]="in_progress";self._save_plan(plan)
        plan["status"]="complete" if all(r["status"]=="done" for r in plan["images"]) else "awaiting_external_result"
        self._save_plan(plan);return plan

    def complete_handoff(self,asset_id,result,*,look_profile):
        ident=_id(asset_id);pending=_load(self.root/"handoffs"/(ident+".request.json"));request=pending["request"]
        if request.get("request_sha256") != _digest({k:v for k,v in request.items() if k!="request_sha256"}):
            raise ValueError("Pending request content changed")
        if self.plan_path.exists():
            plan = self._plan()
            original = next((r for r in plan["images"] if r["id"] == ident), None)
            if (not original or original["status"] != "awaiting_external_result"
                    or original["request"] != request
                    or original["result"]["provider"] != pending["provider"]["id"]
                    or original["attempts"] != pending["attempts"]
                    or ("handoff_sha256" in original["result"]
                        and original["result"]["handoff_sha256"] != _digest(pending))
                    or ("handoff_sha256" not in original["result"]
                        and pending["provider"] not in plan["capabilities"]["providers"])):
                raise ValueError("Handoff does not belong to the recorded image plan")
        if isinstance(result,(str,Path)):result=_load(result)
        if result.get("schema")!=RESULT_SCHEMA or result.get("request_sha256")!=request["request_sha256"]:
            raise ValueError("Result must bind the exact pending request")
        profile=_profile(look_profile)
        if profile["_runtime"]["sha256"]!=request["look_profile_sha256"]:raise ValueError("Pending request uses a different profile")
        if result.get("status")=="refused":
            if not self.plan_path.exists():raise ValueError("Record refusal in an image plan before resuming fallbacks")
            plan=self._plan();row=next(r for r in plan["images"] if r["id"]==ident)
            row.setdefault("refused_providers",{})[pending["provider"]["id"]]=_text(result.get("reason"),"actual refusal")
            row["status"]="planned";row["result"]=None;self._save_plan(plan)
            return self.run_plan(look_profile=profile)
        if pending["provider"]["kind"] in {"host","connector","local_model"} and result.get("prompt_used")!=request["prompt_used"]:
            raise ValueError("Result prompt differs from the actual requested prompt")
        profile=_asset_profile(profile,request.get("look_chapter"))
        completed=self._finish(request,pending["provider"],result,profile,[*pending["attempts"],{"provider":pending["provider"]["id"],"status":"produced","at":_now(),"route":"explicit_host_handoff"}])
        _json(self.root/"handoffs"/(ident+".result.json"),{**result,"accepted_output":completed["provenance"]["output"]})
        if self.plan_path.exists():
            plan=self._plan();row=next(r for r in plan["images"] if r["id"]==ident)
            row.update(status="done",result=completed,attempts=completed["provenance"]["attempts"])
            plan["status"]="complete" if all(r["status"]=="done" for r in plan["images"]) else "in_progress"
            self._save_plan(plan)
        return completed


def request_image(purpose,prompt,aspect,size,cutout_ready,look_profile,out_path,*,session=None,**options):
    """Provider-neutral entry point; absent session capabilities mean local fallback."""
    if session is None:
        out_path=Path(out_path).absolute()
        session=ImageSession(out_path.parent)
    return session.request_image(purpose,prompt,aspect,size,cutout_ready,look_profile,out_path,**options)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project",type=Path,required=True)
    parser.add_argument("--profile",type=Path,required=True)
    parser.add_argument("--capabilities",type=Path)
    parser.add_argument("--project-use",choices=("commercial","noncommercial"),default="commercial")
    parser.add_argument("--disable-generation",action="store_true")
    sub=parser.add_subparsers(dest="operation",required=True)
    plan=sub.add_parser("plan");plan.add_argument("rows",type=Path)
    sub.add_parser("run")
    complete=sub.add_parser("complete");complete.add_argument("asset_id");complete.add_argument("result",type=Path)
    args=parser.parse_args(argv)
    try:
        session=ImageSession(args.project,args.capabilities,project_use=args.project_use,generation_enabled=not args.disable_generation)
        if args.operation=="plan":result=session.create_plan(_load(args.rows),look_profile=args.profile)
        elif args.operation=="complete":result=session.complete_handoff(args.asset_id,args.result,look_profile=args.profile)
        else:result=session.run_plan(look_profile=args.profile)
        print(json.dumps({"status":result.get("status"),"total_images":result.get("total_images"),"completed_images":result.get("completed_images"),"project":str(session.root)},indent=2))
        return 0 if result.get("status") in {"complete","done","planned"} else 75
    except (ValueError,OSError,KeyError) as exc:
        print(json.dumps({"status":"error","error":str(exc)}));return 2


if __name__=="__main__":
    raise SystemExit(main())
