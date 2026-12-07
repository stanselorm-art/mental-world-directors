"""Original procedural documentary props and deliberately varied depth tableaux.

No photograph, external artwork, system font or brand constant is used. The
illustrations are explicitly fictional, laid out like physical print/cutout
collages. Every colour, material, font, motion and sound choice is profile-bound.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
from look_profile import load_profile
from compositor.profile_skin import skin_component, material_plane, apply_card_edge
from compositor.typography import render_type
from compositor.renderer import Renderer


# The fifty propositions are authored against the exact narration word windows.
# These are content and spatial choices; company-specific styling lives nowhere
# in this table. Repeat objects acquire a different relationship and action.
BLUEPRINTS = [
 ("ASTER RELAY", "parcel", "warehouse", "lower_third", "A single parcel emerges from the small company behind it."),
 ("EVERY PARCEL", "parcel", "route", "type", "A parcel travels toward a promised route, with its dispatch ticket above."),
 ("TOMORROW", "clock", "parcel", "type", "The clock becomes larger than the parcel: the deadline is the promise."),
 ("THE PROMISE", "ticket", "market", "type", "A delivery ticket bridges the marketplace and the customer-facing claim."),
 ("ONE PROMISE", "parcel_stack", "warehouse", "counter", "Many parcels surround the single promise that made the service known."),
 ("THE PROMISE OF TOMORROW", "clock", "ledger", "title_sting", "The clock and ledger frame the original film title and exact creator mark."),
 ("ORIGIN", "market", "route", "chapter_card", "The first chapter locates a small market within the route system."),
 ("THREE RIDERS", "bicycle", "market", "counter", "Three bicycle silhouettes connect the market to a measured rider count."),
 ("ONE MARKET", "market", "bicycle", "map_route", "A route threads the market stalls instead of presenting an abstract world map."),
 ("TRUST", "handshake", "ticket", "quote_card", "Two parcel-bearing hands meet across the shared ticket."),
 ("SPEED", "clock", "bicycle", "type", "A clock faces a bicycle wheel to question the obvious speed story."),
 ("SHARED ROUTE", "ledger", "route", "document_callout", "A route sheet lies over the network and becomes the system's shared record."),
 ("KNOWN CUSTOMERS", "people", "market", "type", "A customer circle surrounds the small marketplace, emphasising familiarity."),
 ("HAND TO HAND", "handshake", "parcel", "type", "A physical transfer places the parcel between two people."),
 ("EVENING", "clock", "warehouse", "type", "A low clock sits over the warehouse shelf to mark the daily reconciliation."),
 ("CHECK", "checklist", "bicycle", "type", "A check mark lands on the riders' inventory rather than on a speed dial."),
 ("BOOK", "ledger", "shelf", "type", "The book opens toward the visible stock on the shelf."),
 ("DAILY CHECK", "shelf", "checklist", "newspaper_headline", "A shelf of remaining parcels sits beneath the daily-check headline."),
 ("2018 / 2021", "route", "warehouse", "timeline_bar", "A horizontal date scale carries the route from its origin into expansion."),
 ("REACH", "districts", "market", "type", "District tiles fan out from the small original market."),
 ("TWELVE DISTRICTS", "districts", "route", "counter", "Twelve district blocks stand behind their explicit count."),
 ("EXPANSION", "parcel_stack", "districts", "data_chart", "An indexed coverage chart rises beside a growing stack of parcels."),
 ("EXPANSION", "dashboard", "ledger", "data_chart", "The same chart stays readable while a dashboard replaces the physical parcels."),
 ("ONE NUMBER", "dashboard", "parcel_stack", "counter", "A single performance dial dominates the deliveries behind it."),
 ("COMPLETED", "stamp", "ticket", "type", "A completion stamp lands across a delivery ticket."),
 ("REFUNDS", "envelope", "ledger", "type", "A refund envelope sits outside the main ledger's field of attention."),
 ("OTHER PAGE", "ledger", "envelope", "document_callout", "The second ledger leaf becomes the foreground, revealing a separated record."),
 ("NIGHT", "rain", "bridge", "type", "Rain diagonals cross the bridge in an isolated dark tableau."),
 ("CRISIS", "bridge", "rain", "chapter_card", "The crisis chapter turns on the physical crossing, with rain behind it."),
 ("BRIDGE CLOSED", "bridge", "parcel_stack", "map_route", "A blocked crossing interrupts the route while parcels gather at its edge."),
 ("GREEN", "dashboard", "bridge", "type", "The dashboard remains calm above a disrupted crossing."),
 ("GREEN", "ticket", "clock", "type", "A completion ticket stays in view while the clock exposes lateness."),
 ("LATE", "clock", "parcel_stack", "type", "The clock eclipses the waiting parcels to expose elapsed time."),
 ("STILL COUNTED", "stamp", "dashboard", "counter", "The same stamp continues to count late work as completed."),
 ("DISPATCHER", "people", "ledger", "lower_third", "A dispatcher silhouette stands between two records."),
 ("THE BOTTLENECK", "ledger", "bridge", "comparison_split", "Two sheets align twelve districts with one crossing."),
 ("TWELVE", "districts", "ledger", "type", "The district grid takes the whole field; the comparison sheet remains behind."),
 ("ONE CROSSING", "bridge", "districts", "map_route", "Many routes converge on the single bridge, making dependence visible."),
 ("HIDDEN", "parcel_stack", "envelope", "type", "A tall parcel stack conceals the small refund envelope at its base."),
 ("COST OF PROMISE", "envelope", "clock", "quote_card", "The envelope and clock flank the cost of the original promise."),
 ("REPAIR", "barrier", "warehouse", "chapter_card", "An expansion barrier closes while the repair chapter opens."),
 ("SECOND ROUTE", "route", "bridge", "map_route", "A second path bypasses the fragile crossing."),
 ("DELAYS PUBLISHED", "notice", "clock", "newspaper_headline", "A public notice places the delay where customers can see it."),
 ("REFUNDS PAID", "coins", "envelope", "counter", "A coin stack transfers into the refund envelope and clears the balance."),
 ("RECOVERY", "warehouse", "route", "type", "The warehouse returns as part of a smaller, more legible network."),
 ("SLOWER / STEADIER", "clock", "bicycle", "timeline_bar", "A slower clock and the returning bicycle move toward a steady end state."),
 ("USEFUL NUMBERS", "ledger", "dashboard", "quote_card", "The open book takes priority over the impressive dial."),
 ("REVEAL PROBLEMS", "notice", "districts", "document_callout", "A warning is surfaced directly against the system it explains."),
 ("EARLY", "envelope", "people", "type", "The signal reaches the customer before a parcel failure has to be reported."),
 ("MAKE PROBLEMS VISIBLE", "parcel", "route", "end_card", "The original mark closes a story in which the promise now rests on visible evidence."),
]


def colour_mix(a, b, amount):
    aa, bb = np.array(ImageColor.getrgb(a)), np.array(ImageColor.getrgb(b))
    return tuple(np.rint(aa * (1 - amount) + bb * amount).astype(int))


def prop(kind, profile, *, variant=0, size=(900, 620), cutout=False):
    """Draw an original physical prop; all visible colour comes from the profile."""
    width, height = size; palette = profile["palette"]
    spec = skin_component({"component": "document_callout", "size": list(size)}, profile)
    canvas = Image.new("RGBA", size) if cutout else material_plane(size, spec, variant + 91)
    draw = ImageDraw.Draw(canvas)
    ink, paper, accent = palette["paper_ink"], palette["paper"], palette["primary_accent"]
    # Unfilled strokes and silhouettes need the base/ink contrast pair when
    # exposed as a cutout; contours on filled paper faces keep paper/paper_ink.
    exposed = palette["ink"] if cutout else ink
    shade = colour_mix(paper, ink, .18); dark = colour_mix(paper, ink, .70)
    width_line = max(3, round(profile["component_skin"]["line_width"] * 2))
    def box(points, fill, outline=ink, line=width_line):
        draw.polygon([(round(x * width), round(y * height)) for x, y in points], fill=fill, outline=outline, width=line)
    def line(points, fill=ink, stroke=width_line):
        draw.line([(round(x * width), round(y * height)) for x, y in points], fill=fill, width=stroke, joint="curve")
    def ellipse(bounds, fill=None, outline=ink, stroke=width_line):
        draw.ellipse(tuple(round(v * (width if i % 2 == 0 else height)) for i, v in enumerate(bounds)), fill=fill, outline=outline, width=stroke)
    def parcel(x, y, scale=.55):
        points=[(x,y),(x+scale*.7,y-scale*.18),(x+scale,y),(x+scale*.3,y+scale*.2)]
        box(points,paper)
        box([points[0],points[3],(points[3][0],y+scale*.65),(x,y+scale*.45)],shade)
        box([points[3],points[2],(x+scale,y+scale*.45),(points[3][0],y+scale*.65)],dark)
        line([(x+scale*.35,y-scale*.09),(x+scale*.64,y+scale*.1),(x+scale*.64,y+scale*.55)],accent,width_line*3)
        box([(x+scale*.46,y+scale*.26),(x+scale*.86,y+scale*.13),(x+scale*.86,y+scale*.29),(x+scale*.46,y+scale*.42)],paper,line=max(1,width_line//2))
    if kind in {"parcel", "parcel_stack"}:
        if kind == "parcel": parcel(.18,.28,.65)
        else:
            for x,y,s in [(.12,.49,.33),(.45,.47,.37),(.32,.19,.43),(.62,.66,.23)]: parcel(x,y,s)
    elif kind == "clock":
        ellipse((.24,.10,.76,.86),paper,ink,width_line*2)
        ellipse((.28,.16,.72,.80),None,accent,width_line)
        for i in range(12):
            angle=2*math.pi*i/12
            line([(.5+.18*math.sin(angle),.48-.29*math.cos(angle)),(.5+.20*math.sin(angle),.48-.32*math.cos(angle))])
        angle=math.radians(30+(variant*17)%300)
        line([(.5,.48),(.5+.14*math.sin(angle),.48-.23*math.cos(angle))],ink,width_line*3)
        line([(.5,.48),(.64,.60)],accent,width_line*2);ellipse((.48,.45,.52,.51),accent,accent)
    elif kind in {"ledger", "checklist", "notice", "ticket"}:
        if kind == "ledger":
            box([(.08,.20),(.46,.12),(.5,.22),(.55,.12),(.92,.20),(.92,.84),(.55,.76),(.5,.86),(.46,.76),(.08,.84)],paper)
            line([(.5,.23),(.5,.84)],accent,width_line*2)
            ranges=[(.14,.43),(.57,.86)]
        else:
            box([(.15,.10),(.83,.10),(.83,.88),(.15,.88)],paper)
            ranges=[(.23,.74)]
        for left,right in ranges:
            for row in range(6):
                y=.28+row*.075;line([(left,y),(right,y)],shade,max(2,width_line//2))
                if kind == "checklist" or row == variant % 6:
                    line([(left+.01,y-.012),(left+.025,y+.012),(left+.055,y-.035)],accent,width_line)
        if kind == "notice":
            box([(.28,.24),(.70,.24),(.70,.48),(.28,.48)],accent)
            line([(.49,.28),(.49,.39)],ink,width_line*2);ellipse((.478,.42,.502,.45),ink,ink)
        if kind == "ticket":
            for index in range(15):
                line([(.25+index*.028,.63),(.25+index*.028,.78)],ink,max(2,(index%3+1)*2))
    elif kind in {"warehouse", "market", "shelf"}:
        if kind == "warehouse":
            box([(.10,.40),(.50,.14),(.90,.40),(.90,.88),(.10,.88)],shade)
            box([(.07,.41),(.50,.10),(.93,.41),(.89,.46),(.50,.20),(.11,.46)],accent)
            for x in (.20,.43,.66): box([(x,.50),(x+.14,.50),(x+.14,.83),(x,.83)],paper)
        elif kind == "market":
            for x in (.10,.39,.68):
                box([(x,.40),(x+.22,.40),(x+.22,.85),(x,.85)],shade)
                for k in range(4): box([(x+k*.055,.27),(x+(k+1)*.055,.27),(x+(k+1)*.055,.49),(x+k*.055,.49)],accent if k%2 else paper)
                line([(x-.02,.49),(x+.24,.49)])
        else:
            for y in (.27,.57,.87): line([(.08,y),(.92,y)],exposed,width_line*3)
            for x,y in ((.18,.13),(.48,.12),(.34,.42),(.67,.43),(.12,.72)):
                parcel(x,y,.16)
    elif kind == "bicycle":
        # Three actual bikes, not three differently named copies of one plane.
        # Exposed linework sits directly on the scene base in a cutout. Paper
        # ink remains appropriate only when an opaque paper print is behind it.
        for offset in (0,.29,.58):
            for x in (.08+offset,.25+offset): ellipse((x-.06,.54,x+.06,.74),None,exposed,width_line)
            line([(.08+offset,.64),(.15+offset,.42),(.25+offset,.64),(.08+offset,.64),(.21+offset,.44),(.25+offset,.64)],accent,width_line)
            line([(.14+offset,.40),(.18+offset,.40)],exposed);line([(.21+offset,.44),(.24+offset,.36),(.27+offset,.36)],exposed)
    elif kind in {"route", "districts", "bridge"}:
        if kind == "districts":
            for row in range(3):
                for column in range(4):
                    x=.13+column*.19;y=.14+row*.24
                    box([(x,y),(x+.15,y),(x+.15,y+.18),(x,y+.18)],accent if (row+column+variant)%5==0 else shade)
        elif kind == "route":
            line([(.08,.75),(.28,.58),(.47,.67),(.65,.27),(.90,.16)],accent,width_line*3)
            line([(.12,.23),(.37,.34),(.55,.50),(.77,.64),(.90,.78)],exposed if cutout else dark,width_line)
            for x,y in ((.08,.75),(.47,.67),(.90,.16)):
                ellipse((x-.025,y-.04,x+.025,y+.04),paper,ink,width_line)
        else:
            for shift in (0,.14,.28):
                line([(.05,.55+shift),(.25,.50+shift),(.5,.58+shift),(.74,.52+shift),(.95,.60+shift)],shade,width_line*2)
            line([(.12,.46),(.87,.46)],exposed,width_line*3)
            for x in (.19,.78): line([(x,.24),(x,.79)],exposed,width_line*3)
            line([(.19,.24),(.48,.43),(.78,.24)],accent,width_line*2)
            if variant in (27,28,29,30,37):
                line([(.46,.36),(.56,.56)],palette["warning"],width_line*4)
                line([(.56,.36),(.46,.56)],palette["warning"],width_line*4)
    elif kind in {"people", "handshake"}:
        if kind == "people":
            for x,y,scale in ((.27,.30,.8),(.51,.21,1),(.75,.33,.7)):
                ellipse((x-.07*scale,y-.10*scale,x+.07*scale,y+.10*scale),exposed,exposed)
                box([(x-.12*scale,y+.14*scale),(x+.12*scale,y+.14*scale),(x+.17*scale,y+.50*scale),(x-.17*scale,y+.50*scale)],accent if scale==1 else shade)
        else:
            box([(.04,.61),(.30,.45),(.47,.49),(.52,.65),(.33,.76),(.08,.84)],shade)
            box([(.96,.20),(.73,.36),(.56,.32),(.48,.47),(.71,.60),(.93,.49)],accent)
            parcel(.38,.25,.28)
    elif kind == "dashboard":
        box([(.08,.15),(.92,.15),(.92,.84),(.08,.84)],dark)
        ellipse((.28,.24,.72,.75),paper,ink,width_line*2)
        for i in range(7):
            angle=-math.pi*.75+i*math.pi*1.5/6
            line([(.5+.16*math.sin(angle),.5-.23*math.cos(angle)),(.5+.18*math.sin(angle),.5-.27*math.cos(angle))],ink,width_line)
        line([(.5,.5),(.65,.34)],accent,width_line*3)
        ellipse((.12,.22,.16,.28),accent,accent)
    elif kind == "envelope":
        box([(.14,.24),(.86,.24),(.86,.81),(.14,.81)],paper)
        line([(.14,.24),(.50,.60),(.86,.24)],accent,width_line*2)
        line([(.14,.81),(.41,.53)]);line([(.86,.81),(.59,.53)])
        ellipse((.64,.32,.77,.49),None,palette["warning"],width_line*2)
    elif kind == "coins":
        for x,levels in ((.23,3),(.47,5),(.71,2)):
            for row in range(levels):
                y=.77-row*.09
                draw.rounded_rectangle((int((x-.11)*width),int((y-.06)*height),int((x+.11)*width),int((y+.04)*height)),radius=12,fill=accent,outline=ink,width=width_line)
                ellipse((x-.11,y-.10,x+.11,y+.01),paper,ink,width_line)
    elif kind == "stamp":
        box([(.31,.14),(.69,.14),(.63,.48),(.79,.59),(.79,.77),(.21,.77),(.21,.59),(.37,.48)],shade)
        box([(.18,.78),(.82,.78),(.82,.85),(.18,.85)],accent)
        line([(.39,.54),(.47,.64),(.64,.43)],ink,width_line*3)
    elif kind == "barrier":
        box([(.10,.34),(.90,.34),(.90,.57),(.10,.57)],paper)
        for x in (.12,.32,.52,.72): box([(x,.34),(x+.12,.34),(x+.02,.57),(x-.08,.57)],accent)
        line([(.23,.58),(.17,.88)],exposed,width_line*3);line([(.77,.58),(.83,.88)],exposed,width_line*3)
    elif kind == "rain":
        rng=np.random.default_rng(variant+26)
        for x,y in rng.uniform(.12,.88,(30,2)):
            line([(x,y),(x-.035,y+.11)],accent if y>.5 else shade,width_line)
        ellipse((.24,.10,.54,.34),shade,shade);ellipse((.40,.05,.75,.35),shade,shade)
    else:
        raise ValueError(f"Unimplemented authored prop: {kind}")
    if not cutout:
        # Photo-print edge and asymmetric mounting tabs are original geometry.
        inset=max(12,width_line*2)
        draw.rectangle((inset,inset,width-inset-1,height-inset-1),outline=colour_mix(paper,ink,.25),width=max(1,width_line//2))
        apply_card_edge(canvas,spec,variant+91)
    canvas.info.update(provenance="Original procedural fictional illustration",kind=kind,
                       profile_sha256=profile["_runtime"]["sha256"])
    return canvas


def component_content(index, blueprint, start, end):
    text, hero, context, component, meaning = blueprint
    value={"component":component,"size":[700,390],"font_size":70,"label_size":32,
           "start_frame":start,"end_frame":min(end,start+5),"text":text}
    if component == "lower_third": value.update(size=[700,240],font_size=77,subtitle="")
    elif component == "counter":
        number,label={4:(1,"PROMISE"),7:(3,"RIDERS"),20:(12,"DISTRICTS"),23:(100,"COMPLETED"),33:(100,"COMPLETED"),43:(0,"OWED")}[index]
        value.update({"from":number if index==43 else 0,"to":number,"label":label,"font_size":158,"end_frame":min(end,start+3)})
    elif component == "map_route":
        paths={8:"M 0 80 L 25 55 L 50 75 L 100 10",29:"M 0 50 L 35 50 L 49 50",37:"M 0 10 L 50 50 L 100 50 M 0 90 L 50 50",41:"M 0 50 L 25 50 L 45 10 L 75 10 L 100 50"}
        value.update(path=paths[index],title="",font_size=56)
    elif component == "timeline_bar":
        value.update(min=0,max=1,events=[{"value":0,"label":"2018" if index==18 else "SLOWER"},{"value":1,"label":"2021" if index==18 else "STEADIER"}])
    elif component == "comparison_split":
        value.update(left={"label":"DISTRICTS","value":12},right={"label":"CROSSINGS","value":1},font_size=104,label_size=28)
    elif component == "data_chart":
        value.update(title="",data=[{"label":"2018","value":1},{"label":"2021","value":12}],max=12,font_size=70)
    elif component == "newspaper_headline": value.update(masthead="",date="",font_size=76)
    elif component == "chapter_card": value.update(chapter_number={6:"01",28:"02",40:"03"}[index],chapter_label="",size=[1100,500],font_size=124)
    elif component == "title_sting": value.update(size=[1300,560],font_size=113,require_logo=True,end_frame=min(end,start+8))
    elif component == "end_card": value.update(size=[1200,500],font_size=105,require_logo=True,end_frame=min(end,start+4))
    return value


def text_backing(layer, profile, asset_root):
    """Protect bare copy with compact, opaque, profile-base reading surfaces.

    Exact font layout supplies one padded rectangle per text row. Keeping the
    original source-plane size and every transform makes the matte and glyphs
    project together through the shared camera, including disclosure handoffs.
    The stable surface covers the whole phrase while word cues remain unchanged.
    Component cards already provide their own paper and do not use this helper.
    """
    if layer.get("kind") != "text":
        raise ValueError("Only bare text needs this reading surface")
    raster = render_type(layer, frame=0, fps=24, asset_root=asset_root,
                         look_profile=profile)
    rows = {}
    for word in raster.info["words"]:
        left, top, right, bottom = word["box"]
        row = rows.setdefault((top, bottom), [left, top, right, bottom])
        row[0], row[2] = min(row[0], left), max(row[2], right)
    if not rows:
        raise ValueError("A reading surface requires visible copy")
    padding = max(3, math.ceil(raster.info["font_size"] * .12))
    width, height = raster.size
    geometry = ("role", "size", "x", "y", "z", "scale", "scale_x", "scale_y",
                "rotation", "opacity", "keyframes", "easing")
    backing = {key: deepcopy(layer[key]) for key in geometry if key in layer}
    backing.update(id=layer["id"] + "-backing", kind="shape", fill_role="base",
                   primitives=[{"shape": "rectangle", "fill_role": "base",
                                "box": [max(0, math.floor(left - padding)),
                                        max(0, math.floor(top - padding)),
                                        min(width - 1, math.ceil(right + padding)),
                                        min(height - 1, math.ceil(bottom + padding))]}
                               for left, top, right, bottom in rows.values()])
    return backing


def build_scene(plan, profile_path, directory):
    profile=load_profile(profile_path); root=Path(directory).resolve(); root.mkdir(parents=True,exist_ok=True)
    assets=root/"props"; assets.mkdir(exist_ok=True)
    scene={"schema":"mental-world-compositor/1","width":1920,"height":1080,"fps":"24",
           "total_frames":plan["total_frames"],"seed":61027,"look_profile":str(Path(profile_path).resolve()),
           "style_mode":"documentary","motion_blur":{"subframes":3,"shutter":.5},"shots":[],"transitions":[]}
    records=[]; generated=[]
    camera_points=[]
    for step,frame in enumerate(range(0,plan["total_frames"],96)):
        camera_points.append({"frame":frame,"x":(-18 if step%2 else 18),"y":(-8 if step%2 else 8),"zoom":(1.018 if step%2 else 1)})
    camera_points.append({"frame":plan["total_frames"],"x":0,"y":0,"zoom":1.008})
    global_camera={"focal_length":1200,"keyframes":camera_points}
    def placed(identifier,role,kind,size,x,y,z,**options):
        factor=1200/(1200+z)
        return {"id":identifier,"role":role,"kind":kind,"size":list(size),"z":z,
                "x":960+(x-960)/factor,"y":540+(y-540)/factor,"scale":1/factor,**options}
    def save_prop(kind,index,which,cutout=False):
        image=prop(kind,profile,variant=index,size=(900,620),cutout=cutout)
        path=assets/f"{index+1:02d}-{which}-{kind}.png";image.save(path,compress_level=3)
        generated.append({"path":str(path.relative_to(root)),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                          "source":"original_procedural","kind":kind,"profile_sha256":profile["_runtime"]["sha256"]})
        return str(path.relative_to(root))
    for index,(shot,blueprint) in enumerate(zip(plan["shots"],BLUEPRINTS)):
        start,end=shot["start_frame"],shot["end_frame"]
        text,hero,context,component,meaning=blueprint
        layout=index%6
        # Six different spatial relations, not colour-only camera variants.
        positions=[(1330,570,460,650,1050,300),(1180,650,490,390,1450,250),
                   (1300,440,520,710,520,270),(1240,600,500,430,1550,690),
                   (1360,610,450,480,1150,245),(1260,460,500,690,440,270)]
        hx,hy,cx,cy,bx,by=positions[layout]
        cx=max(cx,460)  # Preserve the same 5% inset for wide card text.
        hero_path=save_prop(hero,index,"hero",cutout=layout in (1,4))
        context_path=save_prop(context,index,"context")
        background=placed("context","background","image",(620,426),bx,by,1200,path=context_path,rotation=(-9 if index%2 else 8),opacity=.52)
        primary=placed("hero","midground","image",(870,599),hx,hy,0,path=hero_path,rotation=(-4 if index%2 else 4),effects={"shadow":{"blur":14,"offset":[11,16],"opacity":profile["component_skin"]["shadow_opacity"]}})
        entry=4 if end-start>=23 else 2
        primary["keyframes"]=[{"frame":start,"x":primary["x"]-28,"rotation":primary["rotation"]-2},
                              {"frame":start+entry,"x":primary["x"],"rotation":primary["rotation"]},
                              {"frame":end,"x":primary["x"],"rotation":primary["rotation"]}]
        if component=="type":
            # Keep exact headline glyphs inside the 5% delivery safe area
            # throughout the profile's camera easing and spatial overshoot.
            cx=max(cx,540)
            content=placed("information","foreground","text",(810,270),cx,cy,-480,text=text,font_role="display",color_role="ink",font_size=118 if len(text)<13 else 94,padding=8,vertical_align="middle")
        else:
            spec=component_content(index,blueprint,start,end)
            if component in {"title_sting","chapter_card","end_card"}:
                cx,cy=960,560
                primary.update(opacity=.36);background.update(opacity=.3)
            content=placed("information","foreground","component",spec.pop("size"),cx,cy,-480,**spec)
        # Actual synthesis word cues animate selected exact headline tokens.
        visible=text.split(); timed=[]
        for token in visible:
            candidates=[w for w in plan["words"] if w["index"] in shot["word_indices"] and w["normalized_text"].lower()==token.lower().strip(".,:?!")]
            if not candidates: timed=[];break
            word=candidates[0];timed.append({"text":token,"start_frame":word["start_frame"],"end_frame":word["end_frame"]})
        if timed and all(w["end_frame"]>w["start_frame"] for w in timed) and all(a["end_frame"]<=b["start_frame"] for a,b in zip(timed,timed[1:])) and component in {"type","document_callout"}:
            content["words"]=timed
        else:
            timed=[]
        # Small finite atmospheric planes preserve depth without a full-frame
        # raster cost. The profile finishing stack separately supplies grain.
        atmosphere=placed("air","atmosphere","shape",(150,150),1780,220,-600,shape="ellipse",fill_role="primary_accent",fill=[255,255,255,22],focus_blur=4,opacity=.22)
        atmosphere["keyframes"]=[{"frame":start,"x":atmosphere["x"]-25,"y":atmosphere["y"]+10},{"frame":end,"x":atmosphere["x"]+25,"y":atmosphere["y"]-10}]
        # Exact fictional-production label stays at a readable delivery size.
        disclosure=placed("disclosure","foreground","text",(700,55),500,100,-480,text="ASTER RELAY  /  FICTIONAL STORY",font_role="text",font_size=27,padding=3,tracking=1)
        camera=deepcopy(global_camera)
        if index==22:  # carry exact chart raster, position and reveal clock
            previous=scene["shots"][-1]
            carried=deepcopy(next(l for l in previous["layers"] if l["id"]=="information"))
            content=carried
        layers = [background, primary]
        if content["kind"] == "text":
            layers.append(text_backing(content, profile, root))
        layers.extend([content, atmosphere, text_backing(disclosure, profile, root), disclosure])
        scene["shots"].append({"id":shot["id"],"start_frame":start,"end_frame":end,"camera":camera,
                               "layers":layers})
        records.append({"id":shot["id"],"headline":text,"component":component,"hero":hero,"context":context,
                        "composition":f"layout {layout+1}: hero at {hx},{hy}; information at {cx},{cy}; context at {bx},{by}",
                        "meaning":meaning,"motif_group":hero,"subject_roles":[hero+" foreground proposition",context+" contextual evidence",component+" information mechanism"],
                        "read_copy":text,"action_end_frame":start+entry,"timed_words":timed,
                        "layers":{"background":context+" locates the causal setting","midground":hero+" carries the physical story action","foreground":text+" exposes the editorial proposition"}})
    # Profile preferences choose only among operations with a valid causal handoff.
    preferred=next((value for value in profile["transition_preferences"] if value in {"dissolve","wipe"}),"dissolve")
    for index,(before,after) in enumerate(zip(scene["shots"],scene["shots"][1:])):
        cut=after["start_frame"]
        half=min(3,max(1,round(profile["motion"]["transition_seconds"]*24/2)))
        scene["transitions"].append({"from":before["id"],"to":after["id"],"type":preferred,
                                     "start_frame":cut-half,"cut_frame":cut,"end_frame":cut+half,"direction":"right"})
    # Read the actual rendered component copy, including numeric labels. Use
    # those words to budget visibility; a friendly headline is not a substitute
    # for what the information plane really prints.
    probe=Renderer(scene,root)
    from fractions import Fraction
    from plan_timing import ceil_frames
    for record,shot,bound in zip(records,scene["shots"],probe.scene["shots"]):
        content=next(layer for layer in bound["layers"] if layer["id"]=="information")
        probe.source(content,shot["end_frame"]-1)
        key=hashlib.sha256(json.dumps(content,sort_keys=True).encode("utf-8")).hexdigest()
        metadata=probe.source_metadata[key]["metadata"]
        copy=content["text"] if content["kind"]=="text" else " ".join(row["text"] for row in metadata.get("text_regions",[]))
        record["visible_copy"]=copy
        record["minimum_read_frames"]=ceil_frames((Fraction(1,4)+Fraction(3,10)*len(copy.split()))*24) if copy else 0
        record["copy_reveal_frame"]=(content["end_frame"]-1 if content.get("component")=="counter" and content.get("from")!=content.get("to") else shot["start_frame"])
        record["actual_content_geometry"]={key:content[key] for key in ("x","y","z","scale","size")}
    # Short editorial windows keep the required reading interval by narrowing
    # their transitions, never by shortening copy or changing the timing formula.
    halves=[row["cut_frame"]-row["start_frame"] for row in scene["transitions"]]
    for index,(shot,record) in enumerate(zip(scene["shots"],records)):
        if index in (21,22):
            continue  # exact labels carry continuously across both tableaux
        while True:
            incoming=halves[index-1] if index else 0
            outgoing=halves[index] if index<49 else 0
            start=max(shot["start_frame"]+incoming,record["copy_reveal_frame"])
            if shot["end_frame"]-outgoing-start>=record["minimum_read_frames"]:
                break
            candidates=[value for value in (index-1 if index else None,index if index<49 else None) if value is not None and halves[value]>1]
            if not candidates:
                raise ValueError(f"{shot['id']}: actual copy needs more time; re-author the shot: {record['visible_copy']}")
            halves[max(candidates,key=lambda value:halves[value])]-=1
    for index,row in enumerate(scene["transitions"]):
        row["start_frame"],row["end_frame"]=row["cut_frame"]-halves[index],row["cut_frame"]+halves[index]
    for index,(shot,record) in enumerate(zip(scene["shots"],records)):
        incoming=halves[index-1] if index else 0;outgoing=halves[index] if index<49 else 0
        record["copy_start_frame"]=max(shot["start_frame"]+incoming,record["copy_reveal_frame"])
        record["copy_end_frame"]=shot["end_frame"]-outgoing
    records[21]["copy_end_frame"]=scene["shots"][21]["end_frame"]
    records[22]["copy_start_frame"]=scene["shots"][22]["start_frame"]
    path=root/"scene.json";path.write_text(json.dumps(scene,indent=2)+'\n')
    manifest={"schema":"documentary-demo-procedural-assets/1","profile_sha256":profile["_runtime"]["sha256"],
              "artwork":"Original fictional geometric illustrations; simulated prints, never historical photographs",
              "assets":generated,"generator_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (root/"procedural-assets.json").write_text(json.dumps(manifest,indent=2)+'\n')
    (root/"art-direction.json").write_text(json.dumps(records,indent=2)+'\n')
    Renderer(scene,root)  # Validate profile, exact dimensions, roles and assets now.
    return scene,records,manifest
