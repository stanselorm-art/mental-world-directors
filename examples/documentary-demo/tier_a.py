"""Optional local Blender environment plates for the two-brand documentary.

The native picture, exact copy, word clock and all existing props remain intact.
Three original static dioramas add distant physical context to selected shots.
System Python validates the profile and artifacts; Blender uses its bundled
Python only. No tool, texture, model or package is acquired by this route.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCRIPTS = ROOT / "skills/direct-mental-world-motion/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from detect_environment import tool_status
from look_profile import load_profile
from media_tools import tool_command

SCHEMA = "documentary-local-3d-plates/1"
PLATE_SIZE = (1200, 550)
MOTIFS = ("dispatch_depot", "bridge_crossing", "reconciliation_desk")
# Neutral camera coordinates in the negative space of each authored tableau.
# A depot can establish a rider's origin, and the bridge can foreshadow its
# failure. Never draw another bridge over the actual crossing or a second
# record over a ledger. A held shot keeps its same position and depth.
ENVIRONMENTS = {
    # Shot, physical context, neutral screen centre x/y, projected width.
    "S02": ("dispatch_depot", 310, 824, 460),
    "S08": ("dispatch_depot", 1440, 231, 710),
    "S10": ("reconciliation_desk", 1260, 250, 660),
    "S11": ("dispatch_depot", 529, 343, 735),
    "S16": ("dispatch_depot", 1460, 530, 636),
    "S18": ("dispatch_depot", 1220, 915, 440),
    "S22": ("reconciliation_desk", 1500, 210, 591),
    "S25": ("reconciliation_desk", 1580, 205, 410),
    "S27": ("bridge_crossing", 1150, 177, 455),
    "S33": ("bridge_crossing", 1600, 173, 440),
    "S34": ("reconciliation_desk", 385, 220, 450),
    "S39": ("bridge_crossing", 327, 545, 441),
    "S40": ("bridge_crossing", 503, 303, 631),
    "S43": ("bridge_crossing", 1252, 220, 536),
    "S44": ("reconciliation_desk", 1212, 220, 550),
    "S46": ("dispatch_depot", 616, 307, 751),
}
SHOT_PLATES = {sid: spec[0] for sid, spec in ENVIRONMENTS.items()}


def stage_plate(shot_id, profile, relative_path):
    """Lift screen-space staging onto the plane behind both moving props."""
    _, cx, cy, width = ENVIRONMENTS[shot_id]
    focal, depth = 1200, 1800
    factor = focal / (focal + depth)
    return {"id": "local-3d-environment", "role": "background", "kind": "image",
            "size": list(PLATE_SIZE), "path": relative_path, "opacity": 1.,
            "easing": profile["motion"]["easing"], "z": depth,
            "x": 960 + (cx - 960) / factor, "y": 540 + (cy - 540) / factor,
            "scale": width / PLATE_SIZE[0] / factor}


def distance_print(plate, profile):
    """Recede lit faces into the brand atmosphere while preserving occlusion."""
    # Changing only layer opacity would let a second drawing of the subject
    # leak through the solid surfaces. Keep transparent edges and shadows.
    if plate.mode != "RGBA":
        raise ValueError("Distance treatment requires the original plate alpha")
    background = Image.new("RGB", plate.size, profile["palette"]["base"])
    retained = .5 + .5 * profile["component_skin"]["shadow_opacity"]
    rgb = Image.blend(background, plate.convert("RGB"), retained)
    rgb.putalpha(plate.getchannel("A"))
    return rgb


def stamp_underprint(shot, profile, asset_root):
    """Follow the moving rubber stamp with a thin paper edge on dark stock."""
    index = next(i for i, row in enumerate(shot["layers"]) if row["id"] == "hero")
    hero = shot["layers"][index]
    source = guard(asset_root / hero["path"])
    if not source.resolve().is_relative_to(asset_root):
        raise ValueError("Stamp source must belong to the demo artwork")
    target = guard(asset_root / "plates-3d" / (shot["id"] + "-stamp-edge.png"))
    with Image.open(source) as image:
        edge = Image.new("RGBA", image.size, profile["palette"]["paper"])
        edge.putalpha(image.getchannel("A").filter(ImageFilter.MaxFilter(9)))
        edge.save(target)
    # Equal depth retains exact parallax. The compositor uses stable depth
    # order, so the stamp covers the underprint except for its outside edge.
    layer = deepcopy(hero)
    layer.pop("effects", None)
    layer.update(id="stamp-paper-edge", path=target.relative_to(asset_root).as_posix())
    shot["layers"].insert(index, layer)
    return {"shot_id": shot["id"], "path": layer["path"], "sha256": digest(target),
            "source_sha256": digest(source)}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def guard(path):
    path = Path(path).absolute()
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError("A plate artifact path cannot follow a symlink: " + str(path))
    return path


def save(path, value):
    path = guard(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         prefix="." + path.name, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        guard(path)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def existing_blender(executable):
    if not executable:
        raise ValueError("Tier A requires an explicit existing --blender executable; Tier B needs none")
    selected = Path(executable).expanduser().resolve()
    if not selected.is_file():
        raise ValueError("The supplied local Blender executable does not exist")
    status = tool_status("blender", str(selected))
    if not status.get("available") or tuple(status.get("version_tuple") or ()) < (4, 2, 0):
        raise ValueError("This optional plate route requires an already installed Blender 4.2 or newer")
    return {**status, "sha256": digest(selected)}


def artifact_paths(directory, motif):
    return [directory / (motif + suffix) for suffix in
            (".png", ".blend", "-input.json", "-render.json", "-blender.log")]


def validate_plate(directory, row, inputs):
    """A success flag cannot substitute for the original bytes and render proof."""
    motif = row.get("motif") if isinstance(row, dict) else None
    if motif not in MOTIFS or set(row) != {"motif", "path", "sha256", "artifacts", "command"}:
        raise ValueError("Malformed local 3D plate record")
    paths = artifact_paths(directory, motif)
    records = row["artifacts"]
    if (not isinstance(records, list) or len(records) != len(paths) or
            [item.get("path") for item in records] != [path.name for path in paths]):
        raise ValueError("A local 3D plate must retain its complete artifact inventory")
    for path, record in zip(paths, records):
        guard(path)
        if not path.is_file() or record.get("sha256") != digest(path) or record.get("bytes") != path.stat().st_size:
            raise ValueError("A completed local 3D artifact changed: " + path.name)
    if row["path"] != paths[0].name or row["sha256"] != records[0]["sha256"]:
        raise ValueError("A local 3D plate points to a different image")
    with Image.open(paths[0]) as image:
        image.load()
        if image.mode != "RGBA" or image.size != PLATE_SIZE:
            raise ValueError("Local 3D plates must retain exact RGBA dimensions")
        low, high = image.getchannel("A").getextrema()
        if low != 0 or high == 0:
            raise ValueError("The environment plate needs transparent space and visible geometry")
    with paths[1].open("rb") as stream:
        if stream.read(7) != b"BLENDER":
            raise ValueError("The editable 3D source is not a real uncompressed Blender file")
    request = json.loads(paths[2].read_text())
    report = json.loads(paths[3].read_text())
    expected = {"motif": motif, "size": list(PLATE_SIZE), "profile_sha256": inputs["profile_sha256"]}
    if any(request.get(key) != value or report.get(key) != value for key, value in expected.items()):
        raise ValueError("The worker result is not bound to its exact profile and requested geometry")
    if (report.get("engine") != "CYCLES" or report.get("device") != "CPU" or
            report.get("geometry_objects", 0) < 10 or report.get("motion_scope") != "static_geometry_compositor_motion" or
            report.get("palette") != inputs["palette"] or report.get("textures") != inputs["textures"]):
        raise ValueError("The worker record is missing actual profile-driven geometry evidence")
    expected_command = tool_command(inputs["blender"]["path"],
        ["--background", "--factory-startup", "--disable-autoexec", "--python-exit-code", "2",
         "--python", HERE / "blender_scene.py", "--", paths[2]])
    if row["command"] != expected_command:
        raise ValueError("The plate was not produced by the bound local worker command")


def build_plates(profile_path, directory, *, blender, max_plates=None):
    """Render/checkpoint original dioramas, optionally one bounded stage pass.

    A partial result never writes plates.json or claims completed execution.
    Previously finished motifs are byte-checked before the next one starts.
    """
    if max_plates is not None and (type(max_plates) is not int or not 1 <= max_plates <= len(MOTIFS)):
        raise ValueError("A bounded plate pass must render one to three new motifs")
    profile_path = guard(Path(profile_path).absolute()).resolve()
    profile = load_profile(profile_path)
    status = existing_blender(blender)
    directory = guard(directory).resolve()
    worker = HERE / "blender_scene.py"
    inputs = {"profile_sha256": digest(profile_path), "palette": profile["palette"],
              "textures": profile["textures"], "motion": profile["motion"],
              "blender": status, "launcher_sha256": digest(__file__), "worker_sha256": digest(worker),
              "size": list(PLATE_SIZE), "motifs": list(MOTIFS)}
    fingerprint = hashlib.sha256(json.dumps(inputs, sort_keys=True, allow_nan=False).encode()).hexdigest()
    checkpoint = directory / "checkpoint.json"
    if directory.exists():
        if not checkpoint.is_file():
            raise ValueError("Existing local 3D output lacks an owned checkpoint")
        progress = json.loads(checkpoint.read_text())
        if progress.get("schema") != SCHEMA or progress.get("inputs") != inputs or progress.get("fingerprint") != fingerprint:
            raise ValueError("The local 3D sources/profile changed; render into a new output directory")
    else:
        directory.mkdir(parents=True)
        progress = {"schema": SCHEMA, "fingerprint": fingerprint, "inputs": inputs, "plates": []}
        save(checkpoint, progress)
    if (not isinstance(progress.get("plates"), list) or len(progress["plates"]) > len(MOTIFS) or
            [row.get("motif") for row in progress["plates"]] != list(MOTIFS[:len(progress["plates"])])):
        raise ValueError("Completed local plates must be the exact ordered motif prefix")

    def unchanged():
        for path, expected in ((profile_path, inputs["profile_sha256"]), (Path(__file__), inputs["launcher_sha256"]),
                               (worker, inputs["worker_sha256"]), (Path(status["path"]), status["sha256"])):
            if digest(path) != expected:
                raise ValueError("A local 3D input changed during rendering: " + str(path))

    produced = 0
    for ordinal, motif in enumerate(MOTIFS):
        unchanged()
        if ordinal < len(progress["plates"]):
            validate_plate(directory, progress["plates"][ordinal], inputs)
            continue
        if max_plates is not None and produced >= max_plates:
            break
        image, blend, request, report, log = artifact_paths(directory, motif)
        for path in (image, blend, request, report, log):
            guard(path)
        config = {"motif": motif, "size": list(PLATE_SIZE), "profile": str(profile_path),
                  "profile_sha256": inputs["profile_sha256"], "samples": 24, "threads": 2,
                  "seed": 60271 + ordinal, "output": str(image), "blend": str(blend), "report": str(report)}
        save(request, config)
        command = tool_command(status["path"], ["--background", "--factory-startup", "--disable-autoexec",
                              "--python-exit-code", "2", "--python", worker, "--", request])
        with log.open("wb") as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=45,
                                    check=False, shell=False)
        if result.returncode:
            raise RuntimeError("The local Blender worker failed; inspect " + str(log))
        unchanged()
        row = {"motif": motif, "path": image.name, "sha256": digest(image), "command": command,
               "artifacts": [{"path": path.name, "sha256": digest(path), "bytes": path.stat().st_size}
                             for path in (image, blend, request, report, log)]}
        validate_plate(directory, row, inputs)
        progress["plates"].append(row)
        produced += 1
        save(checkpoint, progress)
        print(json.dumps({"tier": "A", "rendered_local_3d_plate": motif, "completed": len(progress["plates"]),
                          "total": len(MOTIFS)}), flush=True)
    complete = len(progress["plates"]) == len(MOTIFS)
    result = {**progress, "status": "rendered_review_required" if complete else "incomplete",
              "complete": complete, "tier": "A", "quality_pass": None,
              "scope": "Three actual static local Blender dioramas. The original native compositor supplies camera parallax, eased motion, temporal blur and the final profile grade.",
              "machine_scope": "Execution host recorded by the caller; this is not evidence of an independent workstation."}
    if complete:
        save(directory / "plates.json", result)
    return result


def add_environment_plates(scene, records, profile_path, asset_root, *, blender, completed_plates=None):
    """Add distant plates without replacing any native prop, copy or timing."""
    asset_root = guard(Path(asset_root).resolve())
    profile = load_profile(profile_path)
    if (scene.get("width"), scene.get("height"), str(scene.get("fps"))) != (1920, 1080, "24"):
        raise ValueError("The authored environment layout requires the native 1080p/24 fps demo")
    if [shot.get("id") for shot in scene.get("shots", [])] != [f"S{i:02d}" for i in range(1, 51)]:
        raise ValueError("The environment route requires the unchanged fifty-shot demo")
    if [row.get("id") for row in records] != [shot["id"] for shot in scene["shots"]]:
        raise ValueError("Environment plates must bind the matching art-direction records")
    if any(any(layer.get("id") == "local-3d-environment" for layer in shot["layers"]) for shot in scene["shots"]):
        raise ValueError("Environment plates are already attached")
    directory = asset_root / "plates-3d"
    result = completed_plates if completed_plates is not None else build_plates(profile_path, directory, blender=blender)
    if not result.get("complete"):
        raise ValueError("Environment attachment requires all three completed local plates")
    if completed_plates is not None:
        if result["inputs"]["profile_sha256"] != digest(profile_path):
            raise ValueError("Completed local plates use a different profile")
        for row in result["plates"]:
            validate_plate(directory, row, result["inputs"])
    rows = {row["motif"]: row for row in result["plates"]}
    augmented, directions = deepcopy(scene), deepcopy(records)
    if len(result["plates"]) != len(MOTIFS) or set(rows) != set(MOTIFS):
        raise ValueError("Missing or repeated local 3D motif")
    prints = {}
    for motif, row in rows.items():
        target = guard(directory / (motif + "-distance.png"))
        with Image.open(directory / row["path"]) as plate:
            image = distance_print(plate, profile)
            image.save(target)
        prints[motif] = {"path": str(target.relative_to(asset_root).as_posix()),
                         "sha256": digest(target), "source_sha256": row["sha256"]}
    attached, edges = [], []
    for shot, record in zip(augmented["shots"], directions):
        motif = SHOT_PLATES.get(shot["id"])
        if motif is None:
            continue
        layer = stage_plate(shot["id"], profile, prints[motif]["path"])
        shot["layers"].insert(0, layer)
        if record.get("hero") == "stamp":
            edges.append(stamp_underprint(shot, profile, asset_root))
            record["layers"]["midground"] += " with a brand-paper edge"
        record["layers"]["background"] += "; distant original local 3D " + motif.replace("_", " ")
        _, cx, cy, width = ENVIRONMENTS[shot["id"]]
        record["composition"] += f"; distant 3D context at {cx},{cy}, width {width}"
        attached.append({"shot_id": shot["id"], "motif": motif, "layer": deepcopy(layer)})
    result = {**result, "distance_plates": prints, "stamp_edges": edges,
              "attached_shots": attached, "native_props_replaced": 0,
              "copy_and_clock": "All original layers, camera curves, transition windows and copy/reading holds are unchanged."}
    save(directory / "plates.json", result)
    save(asset_root / "scene.json", augmented)
    save(asset_root / "art-direction.json", directions)
    return augmented, directions, result
