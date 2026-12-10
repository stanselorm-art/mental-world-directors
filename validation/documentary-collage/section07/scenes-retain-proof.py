"""Reproduce the analytical native-plane proof; no final-film decision."""
import hashlib
import json
from pathlib import Path
import sys
from datetime import datetime, timezone

import numpy as np
from PIL import Image, ImageDraw

repository = Path(sys.argv[1]).resolve()
destination = Path(sys.argv[2]).resolve()
destination.mkdir(parents=True, exist_ok=False)
tests = repository/"skills/direct-mental-world-motion/tests"
sys.path.insert(0, str(tests))
from test_collage_scenes import W, H, make_profiles, entry, scene, group, Renderer, render_plate_frame, unpremultiply

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory():
    paths = [tests/"test_collage_scenes.py", tests/"test_image_sequence.py", repository/"examples/documentary-demo/export_demo.py",
             *sorted((tests.parent/"scripts/compositor").glob("*.py")), tests.parent/"scripts/export_native_plate.py",
             tests.parent/"scripts/build_look_profile.py", tests.parent/"scripts/look_profile.py",
             tests.parent/"scripts/make_brand_grade.py", tests.parent/"schemas/documentary-look-profile.schema.json"]
    paths.extend(repository/"examples/documentary-demo/brands"/name/"brand_kit.json" for name in ("northvale","voltcrate"))
    return {str(p.relative_to(repository)):sha(p) for p in paths}

source = inventory()
stamp = datetime.now(timezone.utc).isoformat()
profiles = make_profiles(destination/"studies")
rows = []
sample = [("text_behind_subject", 9), ("wrapped_text_ribbon", 7), ("page_book_flip", 2),
          ("museum_polaroid_reveal", 30)]
canvas = Image.new("RGB", (W*2,H*4+24*4), "#161616")
draw = ImageDraw.Draw(canvas)
for index, (name, tick) in enumerate(sample):
    for col,(brand, profile) in enumerate(profiles.items()):
        local = destination/"studies"/brand
        recipe = entry(name)
        plate = group(recipe, start=tick, end=tick+1)
        exported = render_plate_frame(plate, profile, tick)
        native = Renderer(scene(recipe), local)
        times = native.sample_times(tick)
        reference = unpremultiply(sum(native.shot(native.scene["shots"][0], t, transparent=True)
                                    for t in times)/len(times))
        if reference.tobytes() != exported.tobytes():
            raise ValueError("Actual RGBA bytes differ between the two native paths")
        image_path = local/(name+".png")
        exported.save(image_path)
        y, x = index*(H+24), col*W
        draw.text((x+5,y+5), f"{brand} / {name} / f{tick}", fill="#eeeeee")
        board = Image.new("RGB", (W,H), "#d2d2d2")
        d = ImageDraw.Draw(board)
        for a in range(0, W, 12):
            for b in range(0, H, 12):
                if (a//12+b//12)%2:
                    d.rectangle((a,b,a+11,b+11), fill="#aeaeae")
        board.paste(exported, mask=exported.getchannel("A"))
        canvas.paste(board,(x,y+24))
        alpha = np.asarray(exported.getchannel("A"))
        rows.append({"brand":brand, "recipe":name, "source_frame":tick, "native_size":[W,H],
                     "profile_sha256":profile["_runtime"]["sha256"], "preset":profile["look_preset"],
                     "temporal_samples":times, "plane_ids":[row["id"] for row in exported.info["native_group"]["planes"]],
                     "tier_a_rgba_sha256":hashlib.sha256(exported.tobytes()).hexdigest(),
                     "tier_b_rgba_sha256":hashlib.sha256(reference.tobytes()).hexdigest(),
                     "png_sha256":sha(image_path),
                     "transparent_pixels":int((alpha==0).sum()), "opaque_pixels":int((alpha==255).sum()),
                     "partial_alpha_pixels":int(((alpha>0)&(alpha<255)).sum())})
out = destination/"scenes-proof.png"
canvas.save(out)
if source != inventory():
    raise ValueError("Source changed during comparison")
report = {"schema":"documentary-collage-native-group-proof/1", "started_at_utc":stamp,
          "completed_at_utc":datetime.now(timezone.utc).isoformat(),
          "scope":"Synthetic local mechanism samples only. At identical smooth global shutter times each native Tier A group is compared to a separately instantiated Tier B transparent-shot evaluation, before the one master finish and cadence. Straight-RGBA bytes match. Checkerboard and labels are inspection-only; no approval or playback claim.",
          "proof_sha256":sha(out), "samples":rows, "source_unchanged":True, "sources":source}
(destination/"scenes-proof.json").write_text(json.dumps(report,indent=2)+"\n", encoding="utf-8")
print(str(out),sha(out))
