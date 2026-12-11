"""Independent transparent plates. The master is read-only and sound is stream copied."""
from contextlib import ExitStack
from fractions import Fraction
from pathlib import Path
import json
import math
import subprocess as sp

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .lint_overlays import lint, read_plan
from .media import FF, digest, frames, probe, save


def panel(mode, geom):
    w,h = geom["size"]
    if mode == "visual":
        return (0,0,w,h)
    if mode == "side":
        return (0,0,2*w//3,h) if geom["landmarks"]["eyes"][0] > w/2 else (w//3,0,w,h)
    if mode == "split":
        return (0,0,w,h//2)
    if mode == "lower":
        return (0,3*h//4,w,h)
    return (0,0,0,0)


def lock_hook(path, hook, geom, font, fps):
    path = Path(path)
    if path.exists() and json.loads(path.read_text(encoding="utf8")) != hook:
        raise ValueError("Locked hook differs. Review changes in a new version")
    lines = hook["title"].split("\n")
    l,t,r,b = geom["card"]
    y = geom["title_line"]
    if not (1<=len(lines)<=2 and all(s.strip() and font.getlength(s)<r-l for s in lines)
            and t <= y-font.size*len(lines)/2 and y+font.size*len(lines)/2 <= b
            and hook["geometry"] == geom and hook["stack"] and hook["first_object"]
            and 0<=hook["object_frame"]<=fps*.5 and 2*fps<=hook["title_end"]<=2.5*fps
            and hook["title_end"]<=hook["punch"]<4*fps):
        raise ValueError("Title, object, punch or measured band does not fit")
    if hook.get("payoff_number") is not None and str(hook["payoff_number"]) not in hook["title"]:
        raise ValueError("Include the numerical payoff")
    if not path.exists():
        save(path, hook)
    return digest(path)


def package_hook(final, hook, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sp.run(FF + ["-i",str(final),"-t","4","-c:v","libx264","-threads","2","-crf","14",
                 "-c:a","aac",str(out/"opening.mp4")], check=True)
    ids = [0, hook["title_end"]-1, hook["punch"]]
    stills = frames(final, ids)
    notes = ["# Hook review", "",hook["title"], "", " ".join(hook["stack"]), ""]
    for i, name in zip(ids, ["start","title-exit","punch"]):
        stills[i].save(out/(name+".png"))
        notes += [f"## {name} at frame {i}","",f"![{name}]({name}.png)",""]
    (out/"README.md").write_text("\n".join(notes), encoding="utf8")


def compose(master, out, geom, plan, timing, look, draw, *, masks=None, bridge=None):
    """draw(layer, row, index, phase) paints graphics only. Optional masks are per-frame L PNGs."""
    out = Path(out)
    if geom["master_sha256"] != digest(master):
        raise ValueError("Geometry from a different cut")
    meta = probe(master)
    w,h = geom["size"]
    fps = float(Fraction(meta["fps"]))
    if [meta["width"],meta["height"]] != [w,h] or meta["frames"] != timing["length"] or (
            Fraction(str(timing["fps"])) != Fraction(meta["fps"]) or
            timing["layout"] != ("wide" if w>h else "tall")):
        raise ValueError("Overlay dimensions or frame clock mismatch")
    rows = read_plan(plan)
    result = save(out/"overlay-lint.json", lint(rows, **timing))
    if not result["pass"]:
        raise ValueError(str(result["errors"]))
    plate, final = out/"graphics.mkv", out/"presenter.mp4"
    args = FF + ["-f","rawvideo","-pix_fmt","rgba","-s",f"{w}x{h}","-r",meta["fps"],"-i","-",
                 "-an","-c:v","ffv1","-pix_fmt","bgra","-threads","2",str(plate)]
    motion = look["motion"]
    duration = max(1, round(fps*motion["transition_seconds"]/motion["speed"]))
    audit = []
    full = []
    with sp.Popen(args, stdin=sp.PIPE) as proc:
        for i in range(meta["frames"]):
            row = next((r for r in rows if r["start"] <= i < r["end"]), None)
            mode = row["mode"] if row else "presenter"
            layer = Image.new("RGBA",(w,h))
            a = panel(mode, geom)
            following = next((r for r in rows if r["start"]>i), None)
            b = panel(following["mode"],geom) if following else a
            # Enter a full view on the very first frame. Ease the previous panel
            # toward its coverage before that instant. Never dissolve through it.
            p = 0
            prior = next((r for r in reversed(rows) if r["end"] <= i), None)
            if mode != "visual" and following and following["mode"]=="visual" and i >= following["start"]-duration:
                p = 1-(following["start"]-i)/duration
            elif prior and prior["mode"]=="visual" and mode!="visual" and i < prior["end"]+duration:
                a = panel("visual",geom)
                b = panel(mode,geom)
                p = (i-prior["end"]+1)/duration
            elif row and following and mode != "visual" and row["end"] == following["start"]:
                span = min(duration,row["end"]-row["start"])
                p = max(0,1-(row["end"]-i)/span)
            eased = (1-(1-p)**3 if motion["easing"] == "ease_out_cubic" else
                     16*p**5 if p < .5 else 1-(-2*p+2)**5/2)
            rect = tuple(round(x+(y-x)*eased) for x,y in zip(a,b))
            if rect[2]>rect[0] and rect[3]>rect[1]:
                layer.paste(look["palette"]["base"], rect)
            if row:
                draw(layer, row, i, eased)
            elif p and bridge is not None:
                bridge(layer, i, eased)
            if masks is not None and mode in ("side","split"):
                with Image.open(Path(masks)/f"{i:08}.png") as mask:
                    if mask.size != (w,h) or mask.mode != "L":
                        raise ValueError("Invalid segmentation mask")
                    layer.paste((0,0,0,0), (0,0,w,h),mask)
            if mode == "visual":
                if layer.getchannel("A").getextrema()[0] != 255:
                    raise ValueError(f"Exposed footage in frame {i}")
                full.append(i)
            audit.append([i,mode,*rect])
            proc.stdin.write(layer.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise ValueError("Plate encoding failed")
    save(out/"layout.json", {"opaque_frames":full,"bounds":audit})
    clock = f"settb=expr=1/({meta['fps']}),setpts=N"
    graph = f"[0:v]{clock}[a];[1:v]{clock}[b];[a][b]overlay=format=yuv420:shortest=1[v]"
    sp.run(FF + ["-i",str(master),"-i",str(plate),"-filter_complex",graph,"-map","[v]",
        "-map","0:a:0","-r",meta["fps"],"-fps_mode","cfr","-c:a","copy","-c:v","libx264","-pix_fmt","yuv420p","-crf","13",
        "-preset","veryfast","-threads","2","-movflags","+faststart",str(final)],check=True)
    return final


def untouched(master, plate, final):
    """PSNR on all uncovered luma pixels across the three decoded streams."""
    a,b,c = map(probe,[master,plate,final])
    if any(a[k]!=b[k] or a[k]!=c[k] for k in ("width","height","frames","fps")):
        raise ValueError("Mismatched picture clocks")
    size = a["width"]*a["height"]
    n = total = 0
    worst = 0
    with ExitStack() as stack:
        def reader(path, filt):
            return stack.enter_context(sp.Popen(FF+["-i",str(path),"-an","-vf",filt,
                "-pix_fmt","gray","-threads","1","-f","rawvideo","-"],stdout=sp.PIPE))
        streams = [reader(master,"extractplanes=y"), reader(plate,"alphaextract"),
                   reader(final,"extractplanes=y")]
        try:
            for _ in range(a["frames"]):
                x,alpha,y = [np.frombuffer(r.stdout.read(size),np.uint8) for r in streams]
                if min(map(len,(x,alpha,y))) < size:
                    raise ValueError("Truncated stream")
                if alpha.min() == 255:
                    continue
                mask = alpha == 0
                diff = (x.astype(np.int16)-y)[mask].astype(np.int32)
                if len(diff):
                    err = int((diff*diff).sum())
                    n += len(diff)
                    total += err
                    worst = max(worst,err/len(diff))
            if any(r.stdout.read(1) or r.wait() for r in streams):
                raise ValueError("Decode length mismatch")
        finally:
            for r in streams:
                if r.poll() is None:
                    r.kill()
    if not n:
        raise ValueError("No uncovered samples")
    def db(mse):
        return round(10*math.log10(255**2/max(1e-15,mse)),3)
    return {"pass":db(total/n)>=40 and db(worst)>=40, "psnr_db":db(total/n),
            "worst_frame_db":db(worst),"samples":n,"frames":a["frames"],"plane":"Y, alpha zero",
            "master_sha256":digest(master),"plate_sha256":digest(plate),"final_sha256":digest(final)}
