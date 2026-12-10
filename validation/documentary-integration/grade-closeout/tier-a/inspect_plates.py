"""Render a proof sheet from a completed Tier A artwork folder."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[4]
DEMO = ROOT / "examples/documentary-demo"
sys.path.insert(0, str(DEMO))
from tier_a import SHOT_PLATES, digest
from compositor.renderer import Renderer


def proof(art, output, *, scale):
    scene = json.loads((art / "scene.json").read_text())
    manifest = json.loads((art / "plates-3d/plates.json").read_text())
    inputs = manifest["inputs"]
    if not manifest["complete"] or inputs["launcher_sha256"] != digest(DEMO / "tier_a.py"):
        raise ValueError("Run the current Tier A attachment stage before sampling")
    if {s["shot_id"]: s["motif"] for s in manifest["attached_shots"]} != SHOT_PLATES:
        raise ValueError("Shot placement differs from the current stage")
    profile = Path(scene["look_profile"])
    if not profile.is_absolute():
        profile = art / profile
    if digest(profile) != inputs["profile_sha256"]:
        raise ValueError("Plate profile differs from the compositor profile")
    for item in [*manifest["distance_plates"].values(), *manifest["stamp_edges"]]:
        if digest(art / item["path"]) != item["sha256"]:
            raise ValueError(f"Altered plate or stamp edge {item['path']}")
    brand = json.loads(profile.read_text())["brand"]["name"]
    record = {"brand": brand, "profile_sha256": inputs["profile_sha256"],
              "blender": inputs["blender"]["version"],
              "launcher_sha256": inputs["launcher_sha256"], "worker_sha256": inputs["worker_sha256"],
              "plate_hashes": manifest["distance_plates"], "stamp_edges": manifest["stamp_edges"],
              "scale": scale, "samples": [], "creative_approval": None}
    output.mkdir(parents=True, exist_ok=False)
    # Sample the two former collision sites as well as all present plate uses.
    subjects = sorted([*SHOT_PLATES, "S30", "S35"])
    sheet = Image.new("RGB", (3 * 512, ((len(subjects)+2)//3) * 314), "black")
    pen = ImageDraw.Draw(sheet)
    renderer = Renderer(scene, art, scale=scale)
    shots = {shot["id"]: shot for shot in scene["shots"]}
    for index, sid in enumerate(subjects):
        shot = shots[sid]
        frame = (shot["start_frame"] + shot["end_frame"]) // 2
        image = renderer.render(frame)
        image.save(output / f"{sid}.png", compress_level=1)
        row = {"id": sid, "frame": frame, "mode": image.mode, "dimensions": list(image.size),
               "pixels_sha256": hashlib.sha256(image.tobytes()).hexdigest(), "plate": SHOT_PLATES.get(sid)}
        record["samples"].append(row)
        x, y = index % 3 * 512, index // 3 * 314
        sheet.paste(image.resize((512, 288), Image.Resampling.LANCZOS), (x, y))
        label = (row["plate"] or "native geometry only").replace("_", " ")
        pen.text((x+10, y+293), f"{sid}   Frame {frame}   {label}", fill="white")
        print(brand, sid, frame, flush=True)
    sheet.save(output / "samples.jpg", quality=91)
    record["sheet_sha256"] = digest(output / "samples.jpg")
    (output / "samples.json").write_text(json.dumps(record, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("art", type=Path, help="Tier A art directory containing scene.json and plates-3d")
    parser.add_argument("output", type=Path, help="New proof directory")
    parser.add_argument("--scale", type=float, choices=(.5, 1.), default=.5)
    args = parser.parse_args()
    proof(args.art.resolve(), args.output.resolve(), scale=args.scale)
