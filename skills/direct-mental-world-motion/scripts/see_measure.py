"""Paint measured native-pixel geometry and optional delivery guides on a 5% grid."""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw


def guides(width, height):
    portrait = height > width
    bounds = {"title-safe": (.1,.1,.9,.9), "action-safe": (.05,.05,.95,.95),
              "platform UI-safe": (.08,.12,.80,.80) if portrait else (.07,.08,.93,.90),
              "caption band": (.1,.61,.8,.78) if portrait else (.1,.77,.9,.90)}
    return [{"label":name,"box":[round(x*width), round(y*height), round(u*width), round(v*height)]}
            for name,(x,y,u,v) in bounds.items()]


def draw(image, measures=(), *, show_guides=True):
    image = image.convert("RGB")
    width, height = image.size
    brush = ImageDraw.Draw(image, "RGBA")
    stroke = max(1, min(width, height)//450)
    for n in range(1, 20):
        x, y = round(n*width/20), round(n*height/20)
        brush.line([x,0,x,height], fill=(255,255,255,60))
        brush.line([0,y,width,y], fill=(255,255,255,60))
    rows = (guides(width,height) if show_guides else []) + list(measures)
    for i, row in enumerate(rows):
        colour = ["#70faff","#fff265","#42ff80","#fa75ec","#ff8345"][i%5]
        if row.get("unsure"):
            brush.text((5,5+13*i),row["label"]+" (unsure)",fill=colour,stroke_width=1,stroke_fill="black")
            continue
        key, = [k for k in ("box","line","point") if k in row]
        coords = row[key]
        if len(coords) != (2 if key=="point" else 4) or not all(0 <= v < limit for v, limit in zip(coords,(width,height)*2)):
            raise ValueError("Use native pixel coordinates inside the frame")
        x,y = coords[:2]
        if key=="point":
            r = 4*stroke
            brush.ellipse((x-r,y-r,x+r,y+r),outline=colour,width=stroke)
        elif key=="box":
            brush.rectangle(coords,outline=colour,width=stroke)
        else:
            brush.line(coords,fill=colour,width=stroke)
        brush.text((x+2,max(0,y-13)), row["label"], fill=colour,stroke_width=1,stroke_fill="black")
    return image


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("still")
    parser.add_argument("measurements",type=Path)
    parser.add_argument("output")
    args = parser.parse_args()
    with Image.open(args.still) as source:
        draw(source,json.loads(args.measurements.read_text(encoding="utf8"))).save(args.output)
