#!/usr/bin/env python3
"""Render a complete local brand-board proof from look_profile.json.

The board is an approval artifact, not approval itself. It includes original
and numeric-graded palette patches, actual licensed font specimens, all twelve
native information/title components, a material strip, motion/sound settings and a
thumbnail mock. No service, network, system-font fallback or downloaded asset
is used. All rendered style is resolved from the same profile as a film.
"""
# Optional recipe/era proof concepts adapted from Paul Dantas (2026), MIT,
# c2c32f4f26680fad736008cfea066403c24473c7, skills/documentary-collage-motion/
# references/02-colors-and-looks.md and scripts/style_grade.py.
# Full notice: third_party/documentary-collage-motion/LICENSE; SOURCE_NOTES.md.
# The opt-in role specimens use the same source's 05-typography-and-modules.md
# guidance with actual locally licensed brand faces; no example font is copied.
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageColor, ImageDraw

from compositor.components import COMPONENTS, render_component
from compositor.finishing import brand_drift, finish_frame, numeric_grade
from compositor.profile_skin import (apply_card_edge, material_plane, profile_evidence,
                                     profile_from, skin_component, skin_type)
from compositor.typography import render_type


def brand_name(profile):
    value = profile["brand"]
    return value.get("name", value.get("id", "")) if isinstance(value, dict) else str(value)


def fitted_text(canvas, profile, text, box, *, size, role="text", color="ink", align="left", typography_usage=None):
    """Fit full exact copy to its measured box; never truncate brand names."""
    x, y, width, height = map(round, box)
    for pixels in range(round(size), 10, -1):
        source = {"text": str(text), "font_size": pixels, "size": [width, height],
                  "padding": 3, "vertical_align": "middle", "align": align}
        if typography_usage is not None:
            source.update(master_size=list(canvas.size), typography_usage=typography_usage, wrap=False)
        spec = skin_type(source, profile, font_role=role, color_role=color)
        try:
            image = render_type(spec, frame=0, fps=30, asset_root=profile["_runtime"]["root"])
        except ValueError as exc:
            if "overflow" not in str(exc): raise
            continue
        canvas.alpha_composite(image, (x, y))
        record = {"text": str(text), "box": [x,y,width,height], "font_path": image.info["font_path"], "font_size": pixels}
        if typography_usage is not None:
            record.update(role=role, typography_usage=typography_usage, tracking=spec["tracking"],
                          line_spacing=spec["line_spacing"], typography_role_evidence=spec["typography_role_evidence"],
                          words=image.info["words"])
        return record
    raise ValueError(f"Board copy does not fit without unreadably small type: {text!r}")


def component_samples():
    """Fictional sample data, deliberately identical for every company's look."""
    return [
        {"component":"document_callout","title":"FIELD NOTE / 01","text":"Small actions build a shared future.","source":"Fictional demonstration"},
        {"component":"newspaper_headline","masthead":"THE LOCAL RECORD","text":"A future\nbuilt together","date":"FICTIONAL EDITION"},
        {"component":"quote_card","text":"Progress begins with what we notice.","attribution":"A fictional participant"},
        {"component":"map_route","title":"CENTRE TO RIVER","path":"M 0 60 L 25 60 C 60 60 30 0 70 10 L 100 35"},
        {"component":"counter","from":0,"to":42,"label":"shared actions","font_size":84},
        {"component":"timeline_bar","min":0,"max":12,"events":[{"value":0,"label":"START"},{"value":6,"label":"BUILD"},{"value":12,"label":"SHARE"}]},
        {"component":"comparison_split","left":{"label":"BEFORE","value":12},"right":{"label":"AFTER","value":42},"font_size":56},
        {"component":"lower_third","text":"Alex Morgan","subtitle":"Fictional project coordinator"},
        {"component":"data_chart","title":"SHARED OUTPUT / INDEX","data":[{"label":"A","value":12},{"label":"B","value":28},{"label":"C","value":42}],"max":50},
        {"component":"chapter_card","chapter_number":"02","text":"Turning point","subtitle":"One decision. A wider effect."},
        {"component":"title_sting","text":"A shared future","subtitle":"An original fictional film."},
        {"component":"end_card","text":"Keep the future open","cta":"Explore the project"},
    ]


def thumbnail_mock(profile, size=(640,360), seed=17):
    """A real native mock demonstrating the profile's packaging roles."""
    width,height=size; palette=profile["palette"]; skin=profile["component_skin"]
    canvas=Image.new("RGBA",size,palette[profile["thumbnail"]["background_role"]])
    draw=ImageDraw.Draw(canvas)
    accent=palette[profile["thumbnail"]["accent_role"]]
    line=max(1,round(skin["line_width"]*width/640))
    draw.line((width*.06,height*.12,width*.42,height*.12),fill=accent,width=line)
    fitted_text(canvas,profile,"A SHARED\nFUTURE",(width*.055,height*.24,width*.52,height*.57),size=round(width*.071),role="display",color=profile["thumbnail"]["text_role"])
    pw,ph=round(width*.31),round(height*.68)
    spec=skin_component({"component":"document_callout","size":[pw,ph]},profile)
    treatment=profile["thumbnail"]["hero_treatment"]
    if treatment=="metal_object": spec.update(surface="metal")
    hero=material_plane((pw,ph),spec,seed)
    apply_card_edge(hero,spec,seed)
    hd=ImageDraw.Draw(hero)
    if treatment=="cutout":
        mask=Image.new("L",hero.size)
        ImageDraw.Draw(mask).ellipse((0,0,pw-1,ph-1),fill=255)
        hero.putalpha(mask)
    else:
        hd.line((pw*.15,ph*.18,pw*.85,ph*.18),fill=palette["primary_accent"],width=line*2)
        for n,length in enumerate((.7,.57,.63,.43)):
            hd.line((pw*.15,ph*(.36+n*.1),pw*length,ph*(.36+n*.1)),fill=palette["paper_ink"],width=line)
    fitted_text(hero,profile,"42",(pw*.15,ph*.71,pw*.7,ph*.2),size=round(width*.07),role="numerals",color="paper_ink")
    hero=hero.rotate(-9 if treatment=="paper_object" else 6,resample=Image.Resampling.BICUBIC,expand=True)
    canvas.alpha_composite(hero,(round(width*.79-hero.width/2),round(height*.53-hero.height/2)))
    return finish_frame(canvas.convert("RGB"),profile["finishing"],frame=0,seed=seed,profile=profile)


def board_image(profile, *, seed=0):
    profile=profile_from(profile)
    source_profile=profile
    chapters=profile.get("era_split",{}).get("chapters",[]) if profile.get("look_preset")=="era_split" else []
    if chapters:
        from compositor.collage_looks import profile_at_frame
        profile=profile_at_frame(profile,0)
    samples=component_samples(); extra_rows=max(0,(len(samples)+2)//3-3); extra_height=extra_rows*343
    look_panel=180+((len(chapters)+1)//2)*430 if source_profile.get("look_preset") or "cadence" in source_profile else 0
    type_panel=655 if source_profile.get("collage_typography",{}).get("enabled") else 0
    width,height=1800,2700+extra_height+look_panel+type_panel; margin=84; gap=26; usable=width-2*margin
    palette=profile["palette"]; skin=profile["component_skin"]
    canvas=Image.new("RGBA",(width,height),palette["base"]); draw=ImageDraw.Draw(canvas)
    regions=[]
    def label(text,box,size=25,role="text",color="ink",align="left"):
        regions.append(fitted_text(canvas,profile,text,box,size=size,role=role,color=color,align=align))
    def divider(y): draw.line((margin,y,width-margin,y),fill=palette["primary_accent"],width=max(1,round(skin["line_width"])))

    label("DOCUMENTARY GRADE  /  BRAND LOOK STUDY",(margin,64,usable,45),23)
    label(brand_name(profile),(margin,124,usable,138),104,"display")
    label("One craft standard. A complete visual and sonic identity from this brand.",(margin,270,usable,55),28)
    divider(349)
    label("01   PALETTE / BEFORE + AFTER GRADE",(margin,370,usable,55),29,"display")
    roles=list(palette); sw=round((usable-gap*(len(roles)-1))/len(roles))
    swatches=[]
    for index,role in enumerate(roles):
        x=margin+index*(sw+gap)
        label(role.replace("primary_accent","accent 01").replace("secondary_accent","accent 02").replace("_"," "),(x,435,sw,44),19)
        original=ImageColor.getrgb(palette[role]); graded=tuple(np.uint8(np.rint(numeric_grade(np.asarray(original)/255,profile["grade"]["parameters"])*255)))
        draw.rectangle((x,486,x+sw,555),fill=original,outline=palette["ink"],width=1)
        draw.rectangle((x,563,x+sw,632),fill=graded,outline=palette["ink"],width=1)
        label(palette[role].upper(),(x,642,sw,40),18,"numerals")
        swatches.append({"role":role,"before":list(original),"after":list(map(int,graded)),"box":[x,486,sw,146]})
    drift=brand_drift(profile["brand_colors"],profile["grade"]["parameters"])
    label(f"Top: original  ·  Bottom: numeric grade  ·  Original brand colours: max ΔE76 {drift['maximum_delta_e']:.2f} / limit 6",(margin,695,usable,45),22)
    label("02   EXACT LOCAL TYPOGRAPHY",(margin,765,usable,52),29,"display")
    tw=round((usable-2*gap)/3)
    type_samples={"display":"Aa. Story takes shape.","text":"Details make the story.","numerals":"0123456789"}
    for index,role in enumerate(("display","text","numerals")):
        x=margin+index*(tw+gap); font=profile["fonts"][role]
        label(role.upper()+" / "+font.get("family",Path(font["path"]).stem),(x,835,tw,45),20)
        label(type_samples[role],(x,887,tw,85),48,role)
        label(font["license"]+" · actual supplied font file",(x,979,tw,38),18)
    divider(1044)
    label("03   INFORMATION COMPONENTS / SAME CONTENT, BRAND SKIN",(margin,1068,usable,55),29,"display")
    cards=[]; cell_w=round((usable-gap*2)/3); cell_h=277
    for index,item in enumerate(samples):
        row,col=divmod(index,3); x=margin+col*(cell_w+gap); y=1143+row*343
        label(f"{index+1:02d}  "+item["component"].replace("_"," ").upper(),(x,y,cell_w,40),18)
        spec={"size":[cell_w,cell_h],"font_size":32,"label_size":18,"start_frame":0,"end_frame":61,**item}
        part=render_component(spec,frame=60,fps=30,seed=seed+index,asset_root=profile["_runtime"]["root"],look_profile=profile)
        back=Image.new("RGBA",part.size,palette["base"]);back.alpha_composite(part)
        finished=finish_frame(back.convert("RGB"),profile["finishing"],frame=60,seed=seed+index,profile=profile)
        canvas.alpha_composite(finished.convert("RGBA"),(x,y+48))
        cards.append({"component":item["component"],"box":[x,y+48,cell_w,cell_h],"sha256":hashlib.sha256(finished.tobytes()).hexdigest(),"source_metadata":part.info})
    label("04   MATERIAL + PACKAGING",(margin,2188+extra_height,usable,55),29,"display")
    material_spec=skin_component({"component":"document_callout","size":[760,120]},profile)
    material=material_plane((760,120),material_spec,seed+40)
    apply_card_edge(material,material_spec,seed+40)
    canvas.alpha_composite(material,(margin,2260+extra_height))
    label(profile["textures"]["paper_kind"]+" / "+profile["textures"]["surface"]+" / "+profile["textures"]["edge"]+" edge / "+profile["textures"]["grain_character"]+" grain",(margin,2393+extra_height,760,44),22)
    motion=profile["motion"]; sound=profile["sound"]
    easing="custom Bézier" if isinstance(motion["easing"],list) else motion["easing"].replace("ease_","").replace("_"," ")
    label(f"MOTION  {easing} · speed {motion['speed']:g} · overshoot {motion['overshoot']:g}",(margin,2450+extra_height,780,55),20)
    sound_summary=(f"{sound['genre']} / {sound['timbre']} / {sound['reverb_space']} / {sound['bpm']:g} BPM" if "genre" in sound else sound.get("identity","Profile-defined local sound"))
    if isinstance(sound_summary,(dict,list)): sound_summary=json.dumps(sound_summary,ensure_ascii=False)
    label("SOUND  "+str(sound_summary),(margin,2507+extra_height,780,55),20)
    thumb=thumbnail_mock(profile,(640,360),seed+50)
    canvas.alpha_composite(thumb.convert("RGBA"),(width-margin-640,2250+extra_height))
    label("THUMBNAIL MOCK / THREE WORDS",(width-margin-640,2614+extra_height,640,34),18)
    label("Review the look before production. This board does not certify editorial quality or human approval.",(margin,2635+extra_height,920,44),18)
    metadata={"schema":"documentary-brand-board/1","size":[width,height],"brand":profile["brand"],"profile":profile_evidence(profile),"swatches":swatches,"grade_measurement":drift,"components":cards,"type_regions":regions,"thumbnail_sha256":hashlib.sha256(thumb.tobytes()).hexdigest(),"approval":"pending_human_review","scope":"Components and thumbnail use the real profile finishing stack. Swatch comparison isolates numeric grade. The board is not an approval record."}
    if look_panel:
        top=2700+extra_height
        divider(top)
        label("05   OPTIONAL LOOK + CADENCE",(margin,top+15,usable,45),29,"display")
        choice=source_profile.get("look_preset","legacy material")
        label(f"{choice} / {source_profile.get('cadence','smooth')} / master-frame phase {source_profile.get('cadence_phase',0)}",(margin,top+65,usable,42),24)
        label("Static proof only. Cadence requires moving-picture review; era changes require real shot/cut binding.",(margin,top+110,usable,45),21)
        metadata["optional_look"]={"look_preset":source_profile.get("look_preset"),"cadence":source_profile.get("cadence","smooth"),"cadence_phase":source_profile.get("cadence_phase",0),"preset_calibration":source_profile.get("preset_calibration"),"active_component_chapter":profile.get("_active_chapter"),"chapters":[]}
        for index,chapter in enumerate(chapters):
            from compositor.collage_looks import profile_for_chapter
            active=profile_for_chapter(source_profile,chapter["id"])
            x=margin+(index%2)*(usable//2+gap//2); y=top+180+(index//2)*430
            proof=thumbnail_mock(active,(640,360),seed+70+index)
            canvas.alpha_composite(proof.convert("RGBA"),(x,y+45))
            label(f"{chapter['id']} / frame {chapter['start_frame']} / {chapter['preset']}",(x,y,usable//2-gap,40),21)
            metadata["optional_look"]["chapters"].append({"id":chapter["id"],"start_frame":chapter["start_frame"],"preset":chapter["preset"],"boundary":chapter["boundary"],"preset_calibration":chapter["preset_calibration"],"lut_sha256":chapter["grade"]["lut_sha256"],"asset_pregrade":chapter["grade"]["asset_pregrade"],"proof_sha256":hashlib.sha256(proof.tobytes()).hexdigest(),"proof_box":[x,y+45,640,360]})
    if type_panel:
        top=2700+extra_height+look_panel
        divider(top)
        label(("06" if look_panel else "05")+"   COLLAGE TYPE / LICENSED ROLE SPECIMENS",(margin,top+14,usable,48),29,"display")
        label("Exact bundled faces. Review glyphs and fit at delivery size before approving the look.",
              (margin,top+65,usable,42),21)
        specimens=[]
        examples=(("editorial_serif_italic","flash_callout","An archive.",90),
                  ("headline_sans","headline","A NEW RECORD",72),
                  ("condensed_impact_caps","stamp","FOUND",132),
                  ("typewriter_mono","archival","FILE 007 / 1948",66))
        cell_w=(usable-gap)//2
        for number,(role,usage,text,pixels) in enumerate(examples):
            x=margin+(number%2)*(cell_w+gap);y=top+125+(number//2)*255
            font=profile["fonts"][role]
            resolution=profile["source_resolution"]["collage_font_resolution"][role]
            label(role.replace("_"," ").upper()+" / "+font["family"]+" "+font["style"],(x,y,cell_w,40),19)
            specimen=fitted_text(canvas,profile,text,(x,y+36,cell_w,162),size=pixels,role=role,typography_usage=usage)
            regions.append(specimen)
            label(font["license"]+" / "+resolution["method"].replace("_"," "),(x,y+203,cell_w,40),18)
            specimens.append({**specimen,"font_sha256":font["sha256"],"license_sha256":font["license_sha256"],
                              "selection_method":resolution["method"],"selection_reason":resolution["reason"]})
        metadata["collage_typography"]={"specimens":specimens,"review_status":"pending_human_review",
            "scope":"Actual local role specimens at board dimensions; delivery fitting, script glyph coverage and approval remain separate"}
    return canvas.convert("RGB"),metadata


def render_brand_board(profile_path,output,*,seed=0):
    profile=profile_from(profile_path); output=Path(output).resolve()
    if output.suffix.lower() not in {".png",".jpg",".jpeg"}: raise ValueError("Brand board output must be PNG or JPEG")
    sources=set(profile_evidence(profile)["assets"])
    if str(output) in sources or output.is_symlink(): raise ValueError("Board output cannot replace an input or follow a symlink")
    image,metadata=board_image(profile,seed=seed)
    output.parent.mkdir(parents=True,exist_ok=True)
    image.save(output,**({"quality":95,"subsampling":0} if output.suffix.lower()!=".png" else {}))
    metadata.update(output=str(output),sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    sidecar=output.with_suffix(".json")
    if str(sidecar) in sources or sidecar.is_symlink(): raise ValueError("Board evidence cannot replace an input or follow a symlink")
    sidecar.write_text(json.dumps(metadata,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    return metadata


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",type=Path);parser.add_argument("--out",required=True,type=Path);parser.add_argument("--seed",type=int,default=0)
    args=parser.parse_args(argv)
    try:
        report=render_brand_board(args.profile,args.out,seed=args.seed)
    except (OSError,ValueError,KeyError) as exc:
        parser.exit(2,f"Brand board failed: {exc}\n")
    print(json.dumps({"output":report["output"],"sha256":report["sha256"],"approval":report["approval"]},indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
