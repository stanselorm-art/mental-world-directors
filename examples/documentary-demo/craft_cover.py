"""Build a parcel cover from the actual encoded picture and inspect the delivered JPEG."""
from hashlib import sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path
import subprocess as sp
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

SKILLS = Path(__file__).resolve().parents[2]/"skills"
sys.path[:0] = [str(SKILLS/s/"scripts") for s in ("direct-mental-world-motion","design-mental-world-flyers")]
import check_thumbnail as checks
from caption_craft import check_copy
from compositor.typography import render_type
from look_profile import load_profile


def digest(path):
    h=sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):
            h.update(block)
    return h.hexdigest()


def save(path, data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf8")


def cover(root):
    root=Path(root).resolve()
    out=root/"cover-review"
    out.mkdir(exist_ok=True)
    movie=root/"film.mp4"
    profile=load_profile(root/"look_profile.json")
    shots=json.loads((root/"shots.json").read_text(encoding="utf8"))
    budget=profile.get("copy_budget") or json.loads((root/"editorial_profile.json").read_text())["copy_budget"]
    tall=not shots[0]["title"]
    shot=shots[0 if tall else 1]
    if shot["hero"]!="parcel":
        raise ValueError("Choose a new cover after changing the opening object")
    index=shot["cue_frame"]
    movie_sha=digest(movie)
    raw=sp.check_output(["ffmpeg","-nostdin","-v","error","-threads","2","-i",str(movie),
        "-vf",f"select=eq(n\\,{index})","-frames:v","1","-c:v","png","-f","image2pipe","-"])
    frame=Image.open(BytesIO(raw)).convert("RGB")
    if frame.size != ((1080,1920) if tall else (1920,1080)):
        raise ValueError("Remeasure the cover crop on this master")
    (out/"frame.png").write_bytes(raw)
    # Exclude the exact caption, running header, logo and track. Keep the photographed
    # relationship between the box and its stamp or the parcel and its route.
    box=(0,381,1080,1461) if tall else (15,131,903,975)
    crop=frame.crop(box)
    crop.save(out/"parcel.png")
    roles=profile["thumbnail"]
    background,ink,accent=(profile["palette"][roles[k+"_role"]] for k in ("background","text","accent"))
    path=Path(profile["_runtime"]["fonts"]["display"])
    def record(path):
        return dict(path=os.path.relpath(path,out),sha256=digest(path))
    def layout(vertical):
        size=(1080,1920) if vertical else (1280,720)
        im=Image.new("RGBA",size,background)
        target=(1080,1080) if vertical else (722,702)
        plane=ImageOps.contain(crop,target,Image.Resampling.LANCZOS)
        w,h=plane.size
        y,x=np.indices((h,w))
        falloff=np.minimum(y,h-y-1)/round(.12*h)
        if not vertical:
            falloff=np.minimum(falloff,(w-x-1)/36)
        plane.putalpha(Image.fromarray((np.clip(falloff,0,1)*255).astype("uint8")))
        im.alpha_composite(plane,(0,450 if vertical else (720-h)//2))
        d=ImageDraw.Draw(im)
        # The waybill track stops at a missing interval.
        y=1514 if vertical else 640
        end=950 if vertical else 1204
        thick=12 if vertical else 8
        d.line((94,y,end-160,y),accent,thick)
        d.line((end-104,y,end,y),ink,thick)
        for i in (-144,-128):
            d.line((end+i-9,y+17,end+i+9,y-17),accent,thick//2)
        position=[52,153] if vertical else [701,52]
        text="TOO LATE?" if vertical else "TOO\nLATE?"
        px=233 if vertical else 188
        spec=dict(text=text,size=[976,354] if vertical else [555,562],font=os.path.relpath(path,out),
            font_size=px,color=ink,tracking=profile["component_skin"]["tracking"],
            line_spacing=profile["component_skin"]["line_spacing"],padding=10,
            align="center",vertical_align="middle",wrap=False)
        font=ImageFont.truetype(str(path),px)
        check_copy(text,"thumbnail",font,spec["size"][0]-20,budget)
        raster=render_type(spec,frame=0,fps=24,asset_root=out)
        im.alpha_composite(raster,tuple(position))
        mask=Image.new("L",size)
        mask.paste(raster.getchannel("A"),tuple(position))
        mask_path=out/("vertical-glyphs.png" if vertical else "glyphs.png")
        mask.save(mask_path)
        region=dict(id="question",font_role="display",font_sha256=digest(path),position=position,
                    spec=spec,text=text,mask=record(mask_path))
        return im.convert("RGB"),mask,region,raster.info["words"],font
    wide,mask,region,words,font=layout(False)
    wide.save(out/"thumbnail.png")
    checks._preview(wide,profile).save(out/"preview.png")
    manifest=dict(schema=checks.SCHEMA,headline="TOO LATE?",visible_text=["TOO LATE?"],
        profile=record(root/"look_profile.json"),image=dict(record(out/"thumbnail.png"),size=list(wide.size)),
        preview=dict(record(out/"preview.png"),size=list(checks.PREVIEW_SIZE),method="contain_lanczos",
                     content_box=checks.CONTENT_BOX),text_regions=[region],
        heroes=[dict(record(out/"parcel.png"),id=shot["id"],kind="object",
                     rights={"status":"owned","owned_declaration":"Procedural Aster Relay frame, see CREDITS.md"})])
    save(out/"thumbnail.json",manifest)
    report=checks.check_thumbnail(out/"thumbnail.json",profile_path=root/"look_profile.json")
    save(out/"thumbnail-check.json",report)
    if report["status"]!="valid":
        raise ValueError(report["errors"])
    # The earlier PNG gate has a fixed landscape contract. Also measure the final
    # JPEG itself in its posting orientation at the same small-screen thresholds.
    im,mask,region,words,font=layout(True) if tall else (wide,mask,region,words,font)
    im.save(out/"cover.jpg",quality=96,subsampling=0,optimize=True)
    jpeg=Image.open(out/"cover.jpg").convert("RGB")
    size=(94,168) if tall else (168,94)
    preview=ImageOps.contain(jpeg,size,Image.Resampling.LANCZOS)
    preview.save(out/"posting-small.png")
    metrics=[]
    x,y=region["position"]
    for word in words:
        l,t,r,b=word["box"]
        bounds=tuple(map(math.floor,(l+x,t+y)))+tuple(map(math.ceil,(r+x,b+y)))
        isolated=Image.new("L",jpeg.size)
        isolated.paste(mask.crop(bounds),bounds[:2])
        small=isolated.resize(preview.size,Image.Resampling.LANCZOS)
        l,t,r,b=small.point(lambda v:255 if v>=64 else 0).getbbox()
        native=checks._local_contrast(jpeg,isolated,small=False)["ratio"]
        reduced=checks._local_contrast(preview,small,small=True)["ratio"]
        glyph=min(font.getmask(c).getbbox()[3]-font.getmask(c).getbbox()[1]
                  for c in word["text"] if c.isalnum())*preview.height/jpeg.height
        margin=min(l,t,preview.width-r,preview.height-b)
        if (native<checks.MIN_MASTER_CONTRAST or reduced<checks.MIN_PREVIEW_CONTRAST or
                b-t<checks.MIN_WORD_INK_HEIGHT or glyph<checks.MIN_GLYPH_HEIGHT or margin<checks.MIN_EDGE_CLEARANCE):
            raise ValueError(f"Cover needs recomposition for {word['text']}")
        metrics.append(dict(word=word["text"],native_contrast=native,preview_contrast=reduced,
                            ink_height=b-t,glyph_height=glyph,margin=margin))
    if digest(movie)!=movie_sha:
        raise ValueError("Movie changed during cover review")
    summary={"pass":True,"status":"valid","manual_review_required":True,"frame":index,"shot":shot["id"],
             "reason":"The parcel meets the stamp." if tall else "One parcel floats above its promised route.",
             "movie_sha256":movie_sha,"crop":box,"source":record(out/"frame.png"),
             "image":record(out/"cover.jpg"),"size":jpeg.size,"words":metrics,"text_region":region,
             "scope":"PNG thumbnail gate plus decoded posting JPEG contrast, clearance and ink measurements."}
    save(out/"posting-check.json",summary)
    (root/"cover.jpg").write_bytes((out/"cover.jpg").read_bytes())
    return summary


if __name__=="__main__":
    for folder in sys.argv[1:]:
        print(folder,cover(folder)["words"])
