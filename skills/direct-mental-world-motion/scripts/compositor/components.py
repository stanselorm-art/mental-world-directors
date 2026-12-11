# Adapted from 99phx/documentary-collage-motion at c2c32f4 (MIT, Paul Dantas)
# skills/documentary-collage-motion/references/01-motion-and-easing.md
# skills/documentary-collage-motion/references/02-colors-and-looks.md
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md
# skills/documentary-collage-motion/scripts/style_grade.py
"""Reusable information planes, authored from exact local fonts and supplied data.

Select ``component``. Animation windows use global, half-open frame numbers.
An animated counter/route reaches its final value at ``end_frame - 1``.
SVG routes support M/L/H/V/C/Q/Z, including relative forms; GeoJSON supports
LineString and MultiLineString. Unsupported geometry fails explicitly.
"""
# Discrete numeral clock adapts the no-smeared-digit recipe from
# 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/references/07-production-playbook-and-gotchas.md.
# Optional collage plane dispatch follows references/05-typography-and-modules.md
# in the same pinned tree; implementations are local Pillow/NumPy algorithms.
# Copyright (c) 2026 Paul Dantas. MIT; retained notice:
# third_party/documentary-collage-motion/LICENSE. Numeric drawing is local code.
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import math
import re

from PIL import Image, ImageDraw, ImageOps

from .textures import texture
from .typography import finite, plane_size, render_type, rgba, load_font, word_cue_clock
from .profile_skin import (legacy_color, profile_from, skin_component,
                           material_plane, apply_card_edge, motion_progress,
                           COLLAGE_COMPONENT_FONT_ROLES)

COMPONENTS=frozenset({"document_callout","newspaper_headline","quote_card","map_route","counter","timeline_bar","comparison_split","lower_third","data_chart","chapter_card","title_sting","end_card"})
COLLAGE_COMPONENTS=frozenset(COLLAGE_COMPONENT_FONT_ROLES)
ALL_COMPONENTS=COMPONENTS | COLLAGE_COMPONENTS


def progress(spec, frame, fps):
    start=spec.get("start_frame",0); end=spec.get("end_frame",start+max(1,round(fps*2)))
    if type(start) is not int or type(end) is not int or start<0 or end<=start:
        raise ValueError("Animation needs integer global start_frame and exclusive end_frame > start")
    value=min(1.,max(0.,(frame-start)/max(1,end-start-1))) if end-start>1 else float(frame>=start)
    return motion_progress(value,spec["_profile_motion"]) if "_profile_motion" in spec else value


def number_text(value,spec):
    finite(value,"numeric value")
    decimals=spec.get("decimals",0); grouping=spec.get("grouping",True)
    if type(decimals) is not int or not 0<=decimals<=8 or type(grouping) is not bool:
        raise ValueError("decimals must be 0..8 and grouping must be boolean")
    number=Decimal(str(value)).quantize(Decimal(1).scaleb(-decimals),rounding=ROUND_HALF_UP)
    return format(number,("," if grouping else "")+f".{decimals}f")


def _text(canvas,spec,text,box,*,frame,fps,asset_root,size=None,color=None,align="left",extra=None):
    if not isinstance(text,str): raise ValueError("Component copy must be a string")
    if not text: return
    x,y,w,h=map(round,box)
    if min(w,h)<=0 or x<0 or y<0 or x+w>canvas.width or y+h>canvas.height:
        raise ValueError("Component text box is outside its plane")
    is_label=size is not None and size==spec.get("label_size",max(12,round(spec.get("font_size",36)*.55)))
    selected_font=spec.get("label_font") if is_label else None
    typed={"size":[w,h],"font":selected_font or spec.get("font",spec.get("fontpath")),"font_index":spec.get("font_index",0),"font_size":size or spec.get("font_size",36),"text":text,"color":color or spec.get("color",legacy_color("component_ink")),"tracking":spec.get("tracking",0),"line_spacing":spec.get("line_spacing",1.1),"padding":3,"align":align,"vertical_align":"middle"}
    if "_copy_budget" in spec:
        kind = spec.get("component",spec.get("type"))
        typed["_copy_budget"] = spec["_copy_budget"]
        typed["copy_kind"] = "lower_third" if kind=="lower_third" else "label" if is_label else "title"
    if extra: typed.update(extra)
    # The component is already skinned. Preserve its cue semantics without
    # resolving fonts or colours again or changing the authored copy.
    for key in ("_profile_bound", "_profile_motion", "_profile_sound"):
        if key in spec: typed[key] = spec[key]
    if typed.get("highlight",{}).get("style")=="scale" and typed.get("words"):
        typed["padding"]=max(8,math.ceil(typed["font_size"]*float(typed["highlight"].get("amount",.12))/2)+4)
    image=render_type(typed,frame=frame,fps=fps,asset_root=asset_root)
    canvas.alpha_composite(image,(x,y))
    canvas.info.setdefault("text_regions",[]).append({"text":text,"box":[x,y,w,h],"font_path":image.info["font_path"],"font_size":typed["font_size"],"words":image.info["words"]})


def parse_svg_path(path,samples_per_curve=32):
    if not isinstance(path,str) or not path.strip(): raise ValueError("SVG path must be nonempty")
    if type(samples_per_curve) is not int or samples_per_curve<2: raise ValueError("Curve sampling needs two or more segments")
    regex=re.compile(r"[A-Za-z]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?")
    matches=list(regex.finditer(path)); cursor=0
    for match in matches:
        if path[cursor:match.start()].strip(" \t\r\n,"): raise ValueError("Unsupported SVG punctuation")
        cursor=match.end()
    if path[cursor:].strip(" \t\r\n,"): raise ValueError("Unsupported SVG punctuation")
    tokens=[m.group() for m in matches]; counts={"M":2,"L":2,"H":1,"V":1,"C":6,"Q":4}
    paths=[]; current=[]; position=origin=(0.,0.); index=0; command=None
    while index<len(tokens):
        if tokens[index].isalpha():
            command=tokens[index];index+=1
            if command.upper() not in {*counts,"Z"}: raise ValueError(f"Unsupported SVG command: {command}")
            if command.upper()=="Z":
                if not current: raise ValueError("SVG close needs an open subpath")
                if position!=origin: current.append(origin)
                position=origin;command=None;continue
        if command is None: raise ValueError("SVG coordinates need a command")
        upper=command.upper(); relative=command.islower(); count=counts[upper]
        if index+count>len(tokens) or any(t.isalpha() for t in tokens[index:index+count]): raise ValueError(f"Incomplete SVG {command}")
        values=[finite(v,"SVG coordinate") for v in tokens[index:index+count]];index+=count
        x,y=position
        def point(a,b): return (a+x,b+y) if relative else (a,b)
        if upper=="M":
            if current: paths.append(current)
            position=origin=point(*values);current=[position];command="l" if relative else "L"
        elif not current: raise ValueError("SVG path must begin with M/m")
        elif upper=="L": position=point(*values);current.append(position)
        elif upper=="H": position=(values[0]+x if relative else values[0],y);current.append(position)
        elif upper=="V": position=(x,values[0]+y if relative else values[0]);current.append(position)
        elif upper in {"C","Q"}:
            end=point(*values[-2:]); c1=point(*values[:2]); c2=point(*values[2:4]) if upper=="C" else None
            for step in range(1,samples_per_curve+1):
                t=step/samples_per_curve;u=1-t
                if upper=="C": current.append((u**3*x+3*u*u*t*c1[0]+3*u*t*t*c2[0]+t**3*end[0],u**3*y+3*u*u*t*c1[1]+3*u*t*t*c2[1]+t**3*end[1]))
                else: current.append((u*u*x+2*u*t*c1[0]+t*t*end[0],u*u*y+2*u*t*c1[1]+t*t*end[1]))
            position=end
    if current: paths.append(current)
    if not paths or any(len(line)<2 for line in paths): raise ValueError("Each route subpath needs two points")
    return paths


def _points(value):
    if not isinstance(value,list) or len(value)<2: raise ValueError("A route needs two coordinates")
    out=[]
    for p in value:
        if not isinstance(p,(list,tuple)) or len(p)<2: raise ValueError("Coordinate needs x/y")
        out.append((finite(p[0],"route x"),finite(p[1],"route y")))
    return out


def route_paths(spec,box):
    choices=[key for key in ("path","points","geojson") if key in spec]
    if len(choices)!=1: raise ValueError("map_route needs exactly one SVG path, points or GeoJSON")
    source=choices[0]
    if source=="path": paths=parse_svg_path(spec["path"])
    elif source=="points": paths=[_points(spec["points"])]
    else:
        geom=spec["geojson"]
        if isinstance(geom,dict) and geom.get("type")=="Feature": geom=geom.get("geometry")
        if not isinstance(geom,dict): raise ValueError("Invalid GeoJSON geometry")
        if geom.get("type")=="LineString": paths=[_points(geom.get("coordinates"))]
        elif geom.get("type")=="MultiLineString":
            coords=geom.get("coordinates")
            if not isinstance(coords,list) or not coords: raise ValueError("MultiLineString is empty")
            paths=[_points(line) for line in coords]
        else: raise ValueError("Only GeoJSON LineString/MultiLineString is supported")
    points=[p for line in paths for p in line]
    min_x,min_y=min(p[0] for p in points),min(p[1] for p in points)
    span_x,span_y=max(p[0] for p in points)-min_x,max(p[1] for p in points)-min_y
    if "view_box" in spec:
        vb=spec["view_box"]
        if not isinstance(vb,(list,tuple)) or len(vb)!=4: raise ValueError("view_box needs x,y,width,height")
        min_x,min_y=finite(vb[0],"view x"),finite(vb[1],"view y")
        span_x,span_y=finite(vb[2],"view width",positive=True),finite(vb[3],"view height",positive=True)
    if span_x==span_y==0: raise ValueError("Route has no length")
    bx,by,bw,bh=box;scale=min(bw/span_x if span_x else math.inf,bh/span_y if span_y else math.inf)
    ox,oy=bx+(bw-span_x*scale)/2,by+(bh-span_y*scale)/2
    flip=spec.get("flip_y",source=="geojson")
    if type(flip) is not bool: raise ValueError("flip_y must be boolean")
    mapped=[[(ox+(x-min_x)*scale,oy+((span_y-(y-min_y)) if flip else y-min_y)*scale) for x,y in line] for line in paths]
    return mapped,source


def partial_route(paths,fraction):
    remaining=sum(math.dist(a,b) for line in paths for a,b in zip(line,line[1:]))*min(1,max(0,fraction))
    visible=[]
    for line in paths:
        current=[line[0]]
        for a,b in zip(line,line[1:]):
            distance=math.dist(a,b)
            if remaining>=distance:
                current.append(b);remaining-=distance
            else:
                if remaining>0 and distance>0:
                    t=remaining/distance;current.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
                remaining=0;break
        if len(current)>1: visible.append(current)
        if remaining<=0: break
    return visible


def _logo_panel(canvas,spec,box,u,seed):
    """Place the exact supplied vector on a profile-base material tile."""
    from .renderer import open_local_image
    logo=spec.get("_profile_logo")
    if not logo: return None
    x,y,w,h=map(round,box)
    panel_spec={**spec,"paper_color":spec["_logo_background"]}
    panel=material_plane((w,h),panel_spec,int(seed))
    apply_card_edge(panel,panel_spec,int(seed))
    target=max(1,round(w*.64)),max(1,round(h*.64))
    mark=open_local_image(logo["path"],target)
    evidence=mark.info.get("vector_source")
    if not evidence or evidence["sha256"]!=logo["sha256"]:
        raise ValueError("Title marks must match the exact licensed profile SVG")
    mark=ImageOps.contain(mark,target,Image.Resampling.LANCZOS)
    mark.putalpha(mark.getchannel("A").point(lambda alpha:round(alpha*u)))
    motion=spec.get("_profile_motion")
    travel=u+(float(motion["overshoot"])*math.sin(math.pi*u) if motion else 0)
    displacement=(1-travel)*w*.1
    mark_x,mark_y=round((w-mark.width)/2+displacement),round((h-mark.height)/2)
    panel.alpha_composite(mark,(mark_x,mark_y))
    canvas.alpha_composite(panel,(x,y))
    return {**evidence,"panel_box":[x,y,w,h],"mark_box":[x+mark_x,y+mark_y,mark.width,mark.height],"opacity":u}


def render_component(spec,*,frame,fps,seed,asset_root,look_profile=None,data_frame=None):
    """Draw a plane with an optional discrete information clock.

    ``data_frame`` is an integer retained update tick for numerals/odometer
    data. It never changes the separately sampled card or camera transform.
    Omitting it preserves the existing smooth/legacy raster evaluation.
    """
    if data_frame is not None and (type(data_frame) is not int or data_frame < 0):
        raise ValueError("Component data_frame must be a nonnegative integer update tick")
    if look_profile is not None:
        spec=skin_component(spec,profile_from(look_profile,asset_root))
    frame=finite(frame,"frame");fps=finite(fps,"fps",positive=True)
    w,h=plane_size(spec);kind=spec.get("component",spec.get("type"))
    if isinstance(kind,str) and kind in COLLAGE_COMPONENTS:
        from .collage_graphics import render_graphic
        return render_graphic(spec,frame=frame,fps=fps,seed=seed,asset_root=asset_root,data_frame=data_frame)
    if not isinstance(kind,str) or kind not in COMPONENTS: raise ValueError(f"Unknown component: {kind}")
    if kind in {"chapter_card","title_sting","end_card"}:
        if not isinstance(spec.get("text"),str) or not spec["text"].strip(): raise ValueError(f"{kind} needs exact nonempty title text")
        for field in ("subtitle","cta","chapter_label"):
            if field in spec and not isinstance(spec[field],str): raise ValueError(f"{field} must be exact string copy")
    fs=spec.get("font_size",36)
    if type(fs) is not int or fs<=0: raise ValueError("font_size must be a positive integer")
    label=spec.get("label_size",max(12,round(fs*.55)))
    if type(label) is not int or label<=0: raise ValueError("label_size must be a positive integer")
    p=finite(spec.get("padding",24),"component padding")
    if p<4 or 2*p>=min(w,h): raise ValueError("Component padding needs drawable space and at least four pixels")
    if type(spec.get("paper",True)) is not bool: raise ValueError("paper must be boolean")
    canvas=(material_plane((w,h),spec,int(seed)) if spec.get("_profile_bound") else texture("paper",(w,h),seed=int(seed),options={"color":spec.get("paper_color",legacy_color("component_paper")),"strength":spec.get("texture_strength",.035)})) if spec.get("paper",True) else Image.new("RGBA",(w,h))
    draw=ImageDraw.Draw(canvas);accent=rgba(spec.get("accent",legacy_color("component_accent")));ink=rgba(spec.get("color",legacy_color("component_ink")))
    accent_text=rgba(spec.get("accent_text",accent));line_width=max(1,round(spec.get("line_width",2)))
    needs_outline=bool(spec.get("_accent_needs_outline",False))
    small_spec=dict(spec,font_size=label)
    if spec.get("label_font"): small_spec.update(font=spec["label_font"])
    small_font,_=load_font(small_spec,asset_root);label_h=sum(small_font.getmetrics())+8
    main_font,_=load_font(dict(spec,font_size=fs),asset_root);main_h=sum(main_font.getmetrics())+8
    u=progress(spec,frame,fps); inner_w=w-2*p;inner_h=h-2*p
    def text(value,box,**kw): _text(canvas,spec,value,box,frame=frame,fps=fps,asset_root=asset_root,**kw)
    if kind=="document_callout":
        title=spec.get("title","");source=spec.get("source","")
        y=p
        if title: text(title,(p,y,inner_w,label_h),size=label,color=accent_text);y+=label_h+8
        available=h-p-y-(label_h+8 if source else 0)
        draw.rectangle([p-9,y,p-5,y+available],fill=accent)
        extra={key:spec[key] for key in ("words","highlight","reveal_words") if key in spec}
        text(spec.get("text",""),(p,y,inner_w,available),extra=extra)
        if source: text(source,(p,h-p-label_h,inner_w,label_h),size=label)
    elif kind=="newspaper_headline":
        masthead=spec.get("masthead","FICTIONAL NEWS");date=spec.get("date","")
        text(masthead,(p,p,inner_w,label_h),size=label,align="center")
        y=p+label_h+8;draw.line((p,y,w-p,y),fill=accent if spec.get("_profile_bound") else ink,width=line_width);y+=12
        deck=spec.get("deck","");footer=(label_h+8 if date else 0)+(main_h if deck else 0)
        text(spec.get("text",""),(p,y,inner_w,h-p-y-footer),align="center")
        if deck: text(deck,(p,h-p-footer,inner_w,main_h),size=label)
        if date: text(date,(p,h-p-label_h,inner_w,label_h),size=label,align="right")
    elif kind=="quote_card":
        attr=spec.get("attribution","");footer=label_h+16 if attr else 0
        draw.rectangle([p-10,p,p-5,h-p-footer],fill=accent)
        text(spec.get("text",""),(p,p,inner_w,inner_h-footer))
        if attr: text(attr,(p,h-p-label_h,inner_w,label_h),size=label,color=accent_text)
    elif kind=="counter":
        start=finite(spec.get("from",spec.get("start_value",spec.get("start",0))),"counter from")
        end=finite(spec.get("to",spec.get("end_value",spec.get("end",100))),"counter to")
        # A numeral is a discrete information state. Blending different
        # numbers across the shutter creates superimposed, unreadable digits.
        # Retain the profile's count curve, but evaluate its displayed value
        # at this output frame's centre. The card/camera still move at every
        # fractional geometry sample; legacy nonprofile scenes stay unchanged.
        numeral_frame=word_cue_clock(spec,frame) if data_frame is None else data_frame
        numeral_progress=progress(spec,numeral_frame,fps)
        value=start+(end-start)*numeral_progress
        visible=str(spec.get("prefix",""))+number_text(value,spec)+str(spec.get("suffix",""))
        text(visible,(p,p,inner_w,inner_h-(label_h+12 if spec.get("label") else 0)),align="center")
        if spec.get("label"): text(spec["label"],(p,h-p-label_h,inner_w,label_h),size=label,align="center")
        if spec.get("_profile_bound"): draw.line((p,p,w-p,p),fill=accent,width=line_width)
        canvas.info.update(value=value,display_text=visible,numeral_frame=numeral_frame,
                           numeral_progress=numeral_progress)
        if data_frame is not None:
            canvas.info["discrete_data_frame"]=data_frame
    elif kind=="map_route":
        title_h=label_h+8 if spec.get("title") else 0
        if title_h: text(spec["title"],(p,p,inner_w,label_h),size=label)
        paths,source=route_paths(spec,(p+10,p+title_h+10,inner_w-20,inner_h-title_h-20))
        stroke=max(1,round(finite(spec.get("stroke_width",6),"route stroke",positive=True)))
        for path in paths: draw.line(path,fill=(*ink[:3],65),width=max(1,stroke//3),joint="curve")
        visible=partial_route(paths,u)
        for path in visible:
            if needs_outline: draw.line(path,fill=ink,width=stroke+2*line_width,joint="curve")
            draw.line(path,fill=accent,width=stroke,joint="curve")
        if visible:
            x,y=visible[-1][-1];r=stroke*1.15
            if needs_outline: draw.ellipse([x-r-line_width,y-r-line_width,x+r+line_width,y+r+line_width],outline=ink,width=line_width)
            draw.ellipse([x-r,y-r,x+r,y+r],fill=accent if spec.get("icon_style","solid")=="solid" else None,outline=accent,width=line_width)
        canvas.info.update(route_source=source,route_progress=u,visible_paths=visible)
    elif kind=="timeline_bar":
        events=spec.get("events")
        if not isinstance(events,list) or not events: raise ValueError("Timeline needs event objects")
        low=finite(spec.get("min",0),"timeline min");high=finite(spec.get("max",1),"timeline max")
        if high<=low: raise ValueError("Timeline max must exceed min")
        y=p+inner_h*.37;draw.line((p,y,w-p,y),fill=ink,width=line_width)
        active_width=max(1,round(line_width*3.5))
        if needs_outline: draw.line((p,y,p+inner_w*u,y),fill=ink,width=active_width+2*line_width)
        draw.line((p,y,p+inner_w*u,y),fill=accent,width=active_width)
        positions=[]
        for event in events:
            if not isinstance(event,dict) or not isinstance(event.get("label"),str): raise ValueError("Timeline events need labels")
            at=finite(event.get("position",(finite(event.get("value",0),"event value")-low)/(high-low)),"event position")
            if not 0<=at<=1: raise ValueError("Timeline event lies outside its declared scale")
            positions.append(at)
        for i,(event,at) in enumerate(zip(events,positions)):
            x=p+inner_w*at;point_color=accent if at<=u else ink
            if needs_outline and at<=u: draw.ellipse([x-5-line_width,y-5-line_width,x+5+line_width,y+5+line_width],outline=ink,width=line_width)
            draw.ellipse([x-5,y-5,x+5,y+5],fill=point_color if spec.get("icon_style","solid")=="solid" else None,outline=point_color,width=line_width)
            band=inner_w/max(1,len(events));left=min(w-p-band,max(p,x-band/2))
            text(event["label"],(left,y+15,band,h-p-y-15),size=label,align="center")
        canvas.info["event_positions"]=positions
    elif kind=="comparison_split":
        half=(inner_w-24)/2;draw.line((w/2,p,w/2,h-p),fill=accent,width=line_width)
        for name,x in (("left",p),("right",p+half+24)):
            item=spec.get(name)
            if not isinstance(item,dict) or not isinstance(item.get("label"),str): raise ValueError("Comparison sides need label objects")
            text(item["label"],(x,p,half,label_h),size=label,color=accent_text)
            value=item.get("text")
            if value is None: value=number_text(item.get("value",0),spec)+str(spec.get("units",""))
            text(value,(x,p+label_h+12,half,inner_h-label_h-12),align="center")
    elif kind=="lower_third":
        subtitle=spec.get("subtitle","");footer=label_h+8 if subtitle else 0
        draw.rectangle((p-12,p,p-6,h-p),fill=accent)
        text(spec.get("text",""),(p,p,inner_w,inner_h-footer))
        if subtitle: text(subtitle,(p,h-p-label_h,inner_w,label_h),size=label,color=accent_text)
    elif kind=="data_chart":
        data=spec.get("data")
        if not isinstance(data,list) or not data: raise ValueError("Chart needs nonempty data")
        values=[]
        for item in data:
            if not isinstance(item,dict) or not isinstance(item.get("label"),str): raise ValueError("Chart items need a label and value")
            value=finite(item.get("value"),"chart value")
            if value<0: raise ValueError("This bar component supports a zero-baseline nonnegative scale only")
            values.append(value)
        ceiling=finite(spec.get("max",max(values) or 1),"chart maximum",positive=True)
        if ceiling<max(values): raise ValueError("Chart maximum cannot crop values")
        title_h=label_h+8 if spec.get("title") else 0
        if title_h: text(spec["title"],(p,p,inner_w,label_h),size=label)
        chart_top=p+title_h+label_h;baseline=h-p-label_h-8;available=baseline-chart_top
        if available<=0: raise ValueError("Chart plane is too short for its labels")
        draw.line((p,baseline,w-p,baseline),fill=ink,width=line_width)
        band=inner_w/len(data)
        for i,(item,value) in enumerate(zip(data,values)):
            x=p+i*band+band*.15;bar_w=band*.7;top=baseline-available*(value/ceiling)*u
            if top<baseline: draw.rectangle([x,top,x+bar_w,baseline],fill=accent,outline=ink if needs_outline else None,width=line_width)
            # Documentary values identify the final data, not the animation
            # fraction. Keep their glyphs anchored above the final bar while
            # the bar retains its eased, temporally sampled growth. Moving
            # final-value labels through a reading hold causes shutter ghosts.
            value_top = baseline-available*(value/ceiling) if spec.get("_profile_bound") else top
            text(number_text(value,spec)+str(spec.get("units","")),(p+i*band,max(p+title_h,value_top-label_h),band,label_h),size=label,align="center")
            text(item["label"],(p+i*band,baseline+8,band,label_h),size=label,align="center")
        canvas.info.update(values=values,baseline=0,maximum=ceiling)
    elif kind=="chapter_card":
        number=spec.get("chapter_number")
        if not ((type(number)is int and number>0) or (isinstance(number,str) and number.strip())):
            raise ValueError("chapter_card requires an exact chapter_number string or positive integer")
        number_font=spec.get("numeral_font",spec.get("font",spec.get("fontpath")))
        number_size=max(fs,round(fs*1.25));number_spec={"font":number_font,"font_size":number_size,"font_index":spec.get("font_index",0)}
        number_metrics,_=load_font(number_spec,asset_root);header_h=sum(number_metrics.getmetrics())+8
        number_w=max(fs*2.4,inner_w*.18)
        text(spec.get("chapter_label","CHAPTER"),(p,p,inner_w-number_w-12,header_h),size=label)
        text(str(number),(w-p-number_w,p,number_w,header_h),size=number_size,align="right",extra={"font":number_font})
        rule_y=p+header_h+8
        if needs_outline: draw.line((p,rule_y,p+inner_w*u,rule_y),fill=ink,width=line_width*3)
        draw.line((p,rule_y,p+inner_w*u,rule_y),fill=accent,width=line_width)
        subtitle=spec.get("subtitle","");footer=label_h+8 if subtitle else 0
        text(spec.get("text",""),(p,rule_y+12,inner_w,h-p-rule_y-12-footer))
        if subtitle: text(subtitle,(p,h-p-label_h,inner_w,label_h),size=label)
        canvas.info["chapter_number"]=number
    elif kind in {"title_sting","end_card"}:
        require_logo=spec.get("require_logo",False)
        if type(require_logo)is not bool: raise ValueError("require_logo must be boolean")
        logo=spec.get("_profile_logo")
        if require_logo and not logo: raise ValueError("This title requires an exact licensed logo in look_profile.json")
        subtitle=spec.get("subtitle","");cta=spec.get("cta","") if kind=="end_card" else ""
        footer=(label_h+8 if subtitle else 0)+(label_h+12 if cta else 0)
        left=p;content_w=inner_w
        if logo:
            side=max(1,round(min(inner_h*.8,inner_w*.29)))
            evidence=_logo_panel(canvas,spec,(p,p+(inner_h-side)/2,side,side),u,seed)
            left=p+side+max(18,p*.75);content_w=w-p-left
            canvas.info["logo_source"]=evidence
        title_h=inner_h-footer-18
        extra={key:spec[key] for key in ("words","highlight","reveal_words") if key in spec}
        text(spec.get("text",""),(left,p,content_w,title_h),extra=extra)
        rule_y=p+title_h+8
        if needs_outline: draw.line((left,rule_y,left+content_w*u,rule_y),fill=ink,width=line_width*3)
        draw.line((left,rule_y,left+content_w*u,rule_y),fill=accent,width=line_width)
        if subtitle: text(subtitle,(left,rule_y+10,content_w,label_h),size=label)
        if cta: text(cta,(left,h-p-label_h,content_w,label_h),size=label,color=accent_text)
        canvas.info["title_system"]={"kind":kind,"exact_logo_present":bool(logo),"logo_policy":"Exact profile vector, unchanged RGB; material, placement and opacity are procedural. No mark is reconstructed from text."}
    if spec.get("_profile_bound"):
        apply_card_edge(canvas,spec,int(seed))
        canvas.info["profile_skin"]={key:spec[key] for key in ("paper_color","color","accent","font","label_font","numeral_font","paper_kind","surface","edge","grain_character","line_width","corner_radius","icon_style")}
        canvas.info["profile_motion"]=spec["_profile_motion"]
        canvas.info["profile_sound"]=spec["_profile_sound"]
        canvas.info["sound_scope"]="Sound identity for this component's placement-map cues; PCM is rendered by the shared sound pipeline."
        canvas.info["graphic_contrast"]={"accent_preserved":spec["accent"],"ink_casing":needs_outline,"threshold":3,"casing_color":spec["color"] if needs_outline else None}
    canvas.info.update(component=kind,progress=u)
    canvas.info["sound_event"]="graphic."+kind
    return canvas
