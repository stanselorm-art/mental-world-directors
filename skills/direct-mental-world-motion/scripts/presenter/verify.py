"""Draw back face measurements and audit actual decoded edit points."""

from fractions import Fraction
from pathlib import Path
import subprocess as sp

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .media import FF, RATE, audio, digest, frames, levels, meter, probe, save


def detect(image):
    """Return landmarks only when a local detector can resolve a single face."""
    try:
        import mediapipe as mp
        with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=2) as detector:
            result = detector.process(np.asarray(image)).multi_face_landmarks
            if result and len(result) == 1:
                pts = result[0].landmark
                return "mesh", [(round(pts[k].x*image.width), round(pts[k].y*image.height))
                                for k in (10, 168, 13, 152)]
    except (ImportError, AttributeError, OSError, RuntimeError):
        pass
    try:
        import cv2
        def boxes(name, area):
            model = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_" + name + ".xml")
            return model.detectMultiScale(area, 1.1, 6)
        g = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)
        faces = boxes("frontalface_default", g)
        if len(faces) == 1:
            x, y, w, h = map(int, faces[0])
            eyes = boxes("eye", g[y:y+2*h//3, x:x+w])
            mouth = boxes("smile", g[y+h//2:y+h, x:x+w])
            if len(eyes) == 2 and len(mouth) == 1:
                mid = x+w//2
                return "cascade", [(mid, y), (mid, y+round(np.mean(eyes[:, 1]+eyes[:, 3]/2))),
                    (mid, int(y+h//2+mouth[0][1]+mouth[0][3]//2)), (mid, y+h-1)]
    except (ImportError, AttributeError, OSError, RuntimeError):
        pass
    raise ValueError("Mark head top, eyes, mouth and chin on this master manually")


def measure(master, out, *, points=None, frame=0, palette, font):
    image = frames(master, [frame])[frame]
    w, h = image.size
    kind, pts = detect(image) if points is None else ("manual", points)
    if len(pts) != 4 or not all(0 <= x < w and 0 <= y < h for x, y in pts) or any(
            a[1] >= b[1] for a, b in zip(pts, pts[1:])):
        raise ValueError("Need four ordered in-frame landmarks")
    head, eyes, mouth, chin = (p[1] for p in pts)
    extent = round(.65 * (chin-head))
    left, right = max(0, pts[1][0]-extent), min(w, pts[1][0]+extent)
    if w >= h:
        band = ([w//20, h//10, left-w//40, int(.85*h)] if left > w-right else
                [right+w//40, h//10, int(.95*w), int(.85*h)])
    else:
        band = [w//10, h//12, int(.9*w), head-h//40]
    if band[2]-band[0] < w*.15 or band[3]-band[1] < h*.1:
        raise ValueError("Insufficient clear panel. Reframe or choose a different layout")
    eye_band = [left, max(0, eyes-h//20), right, min(h, eyes+h//20)]
    geom = {"master_sha256": digest(master), "size": [w,h], "frame": frame, "method": kind,
        "landmarks": dict(zip(("head", "eyes", "mouth", "chin"), pts)), "card": band,
        "eye_band": eye_band, "title_line": (band[1]+band[3])//2,
        "caption_baseline": min(round(.90*h), chin+round(.08*h))}
    draw = ImageDraw.Draw(image, "RGBA")
    for i in range(1,20):
        colour = palette["ink"]+"32"
        draw.line((w*i/20, 0, w*i/20, h), colour)
        draw.line((0, h*i/20, w, h*i/20), colour)
    face = ImageFont.truetype(str(font), max(12, h//40))
    for label, (x,y) in geom["landmarks"].items():
        draw.line((left, y, right, y), palette["secondary_accent"], 2)
        draw.ellipse((x-5, y-5, x+5, y+5), palette["primary_accent"])
        draw.text((right-6, y-4), label.upper(), palette["ink"], font=face, anchor="rb",
                  stroke_fill=palette["base"], stroke_width=2)
    draw.rectangle(band, outline=palette["primary_accent"], width=3)
    for label, x, x1 in [("title_line",band[0],band[2]), ("caption_baseline",w//20,w*19//20)]:
        y = geom[label]
        draw.line((x, y, x1, y), palette["primary_accent"], 2)
        draw.text((x+8, y-5), label.upper().replace("_"," "), palette["ink"], face, anchor="lb",
                  stroke_fill=palette["base"], stroke_width=2)
    image.save(Path(out)/"geometry.png")
    return save(Path(out)/"geometry.json", geom)


def gaze_hold(master, dest, anchor, through):
    """Freeze only the picture, without shifting a single sound or later frame."""
    if not (0 <= anchor < through < probe(master)["frames"]):
        raise ValueError("Invalid hold")
    graph = f"[0:v]split[a][b];[a][b]freezeframes=first={anchor+1}:last={through}:replace={anchor}[v]"
    sp.run(FF + ["-i",str(master),"-filter_complex",graph,"-map","[v]","-map","0:a",
                 "-c:a","copy","-c:v","libx264","-threads","2","-crf","12",str(dest)], check=True)
    if probe(master)["frames"] != probe(dest)["frames"]:
        raise ValueError("Picture hold changed duration")


def verify(source, master, timeline, geom, last_word_end, out, *, eyes_review=None, open_reference=None):
    """last_word_end is the aligned source time in seconds, including any trailing consonant."""
    identity = digest(master)
    rate = Fraction(timeline["fps"])
    edits = timeline["edits"]
    meta = probe(master)
    if (identity != geom["master_sha256"] or meta["frames"] != edits[-1]["stop"] or
            Fraction(meta["fps"]) != rate):
        raise ValueError("Measure this exact cut first")
    src, dst = audio(source), audio(master, 2)
    def sample(frame):
        return round(frame*RATE/rate)
    retained = np.zeros(len(src), dtype=bool)
    for e in edits:
        retained[sample(e["source"]):sample(e["out"])] = True
    delta = np.abs(np.diff(dst, axis=0))
    limit = .5 * float(np.percentile(delta, 99.9))
    clipped = int(np.count_nonzero(np.abs(dst) >= 1))
    peaks, gaps, jumps, cells = [], [], [], [0]
    for i, e in enumerate(edits):
        a, b = sample(e["source"]), sample(e["out"])
        # 10 ms immediately outside either side. A contiguous retained neighbour is excluded.
        for l, r in [(max(0, a-480), a), (b, min(len(src), b+480))]:
            removed = src[l:r][~retained[l:r]]
            if len(removed):
                peaks.append(float(20 * np.log10(max(1e-9, float(abs(removed).max())))))
        x = sample(e["offset"])
        curve = levels(dst[x:sample(e["stop"])].mean(axis=1))
        threshold = max(-65, timeline["gate_db"] + 10*np.log10(
            max(1e-12,float(np.mean(dst[:sample(edits[-1]["stop"])]**2))) /
            max(1e-12,float(np.mean(src[retained]**2)))))
        voiced = np.flatnonzero(curve > threshold)
        gaps.append(int(voiced[0]) if len(voiced) else len(curve))
        if i:
            jumps.append(float(delta[x-49:x+48].max()))
        cells.extend(range(max(e["offset"],e["stop"]-3),e["stop"]))
    pictures = frames(master, cells)
    tiles = [pictures[k].crop(geom["eye_band"]) for k in cells]
    w,h = tiles[0].size
    sheet = Image.new("RGB", (3*w, h*(1+len(edits))))
    for i, tile in enumerate(tiles):
        x = i+2
        sheet.paste(tile, ((x%3)*w, (x//3)*h))
    sheet.save(Path(out)/"eyes.png")
    eyes = {"frames": cells, "pass":False, "method":"awaiting inspection"}
    if open_reference is not None:
        ref = np.asarray(open_reference.crop(geom["eye_band"]).convert("L"), dtype=float)
        errors = [float(np.mean(np.abs(np.asarray(tile.convert("L"))-ref))) for tile in tiles]
        eyes.update({"method":"fixed synthetic rig, measured mean grey error vs open drawing",
                     "errors":errors, "pass":max(errors)<3})
    elif eyes_review and eyes_review.get("master_sha256") == identity:
        eyes.update({"method":"manual", "pass":eyes_review.get("hook_open") is True and
                     eyes_review.get("lens") is True and bool(eyes_review.get("note")),
                     "review":eyes_review})
    r = meter(master)
    tail = float(edits[-1]["out"]/rate)-last_word_end
    if not float(edits[-1]["source"]/rate) <= last_word_end:
        raise ValueError("Final word must belong to the last source clip")
    relaxed = timeline["preset"] == "documentary"
    checks = {
        "edges": {"pass": all(v < -32 for v in peaks), "dropped_dbfs":peaks},
        "air": {"pass": bool(np.median(gaps)<(135 if relaxed else 60) and max(gaps)<(650 if relaxed else 400)),
                "ms":gaps, "median_ms":float(np.median(gaps))},
        "joins":{"pass":all(j < limit for j in jumps), "max_steps":jumps, "limit":limit},
        "delivery":{"pass": clipped==0 and abs(r["input_i"]+14)<=1 and r["input_tp"] < -1,
                    "lufs":r["input_i"],"dbtp":r["input_tp"],"clipped_samples":clipped},
        "eyes":eyes, "last_word":{"pass":tail>=.15,"tail_ms":round(1000*tail, 2)}}
    return save(Path(out)/"verify-cut.json", {"master_sha256":identity, "checks":checks,
        "pass":all(c["pass"] for c in checks.values())})
