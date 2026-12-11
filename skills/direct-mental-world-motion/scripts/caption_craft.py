"""Authored, word-aligned caption tracks and font-measured editorial limits."""
from copy import deepcopy
import json
import math
from pathlib import Path
import re
import unicodedata

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageColor

from align_words import normalize_word
from word_clock import WordClock
from motion_qa import minimums


def default_budget():
    return {"characters":{"median":25,"p90":46},
            "lines":{"title":2,"lower_third":2,"label":1,"caption":2,"thumbnail":2},
            "case":"mixed","punctuation":{"used":".,?!'’–-:()/%&","never":"—"},
            "examples":["Delivery is delayed","Watch the route change"],
            "width_factors":{"body":1,"display":1,"caption":1}}


def parse(text):
    """Keep emphasis indexed, so repeated words do not accidentally receive two marks."""
    shot, result = None, []
    for number, raw in enumerate(text.splitlines(),1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("=="):
            if not re.fullmatch(r"==\s+[\w.-]+",line):
                raise ValueError(f"Invalid shot marker on line {number}")
            shot = line.split()[1]
            continue
        if not shot:
            raise ValueError("A block must belong to a shot")
        tokens = line.replace("/", " / ").split()
        slot = [x[1:] for x in tokens if x.startswith("@")]
        if len(slot)>1 or slot and slot[0] not in ("top","bottom"):
            raise ValueError(f"Invalid lane on line {number}")
        rows, words, mark = [[]], [], None
        for token in tokens:
            if token.startswith("@"):
                continue
            if token=="/":
                rows.append([])
                continue
            if "*" in token:
                hit = re.fullmatch(r"\*([^*]+)\*([.,?!:;]*)",token)
                if mark is not None or not hit:
                    raise ValueError(f"Invalid emphasis on line {number}")
                token = "".join(hit.groups())
                mark = len(words)
            if not normalize_word(token):
                raise ValueError(f"Empty word on line {number}")
            rows[-1].append(token)
            words.append(token)
        if len(rows)>2 or not all(rows) or not 2<=len(words)<=7:
            raise ValueError(f"Use two to seven words in one or two lines on line {number}")
        result.append({"shot":shot,"text":"\n".join(" ".join(row) for row in rows),
                       "slot":slot[0] if slot else None,"key_index":mark,
                       "key":words[mark] if mark is not None else None,"rendered_lines":len(rows)})
    if not result:
        raise ValueError("Empty caption track")
    return result


def argument(blocks, expected=None):
    line = " ".join(b["key"] for b in blocks if b["key"])
    if expected is not None and (not line or list(map(normalize_word,line.split())) != list(map(normalize_word,expected.split()))):
        raise ValueError(f"Emphasis differs from the reviewed argument: {line}")
    return line


def correct(words, fixes):
    """Require the original token, index and corrected spelling. Leave all timings intact."""
    rows = deepcopy(words)
    seen = set()
    for fix in fixes:
        i = fix["index"]
        if type(i) is not int or not 0<=i<len(rows) or i in seen:
            raise ValueError(f"Invalid correction at {i}")
        seen.add(i)
        field = "text" if "text" in rows[i] else "word"
        if rows[i][field]!=fix["from"] or len(fix["to"].split())!=1 or not normalize_word(fix["to"]):
            raise ValueError(f"Correction no longer matches at {i}")
        rows[i][field] = fix["to"]
    return rows


def schedule(blocks, words, fps, mode, *, fixes=(), heroes=(), total_frames=None):
    """Author once, resolve with the final take. Hero indices are global and zero-based."""
    words = correct(words,fixes)
    clock = WordClock(words,fps)
    if len(heroes)>2 or len(set(heroes))!=len(heroes) or any(not 0<=i<len(words) for i in heroes):
        raise ValueError("Use at most two distinct presenter hero words")
    if mode!="presenter" and heroes:
        raise ValueError("Presenter hero pages only")
    entries, idx, busy = [], 0, {}
    for n,block in enumerate(blocks):
        tokens = block["text"].split()
        indices = list(range(idx,idx+len(tokens)))
        for i,token in zip(indices,tokens):
            if i>=len(words) or normalize_word(token)!=normalize_word(words[i].get("text",words[i].get("word"))):
                raise ValueError(f"Check transcript word {i} in {block['shot']} or record a caption fix")
        idx += len(tokens)
        if mode=="presenter":
            for i,token in zip(indices,tokens):
                a = clock.reveal(i)
                b = clock.reveal(i+1) if i+1<len(words) else (total_frames or clock.counter_end(i)+1)
                if b<=a or i in heroes and b-a<math.ceil(clock.fps*3/5):
                    raise ValueError(f"Insufficient hold for presenter word {i}")
                entries.append({**block,"text":token,"hero":i in heroes,"key_index":None,
                                "start":a,"end":b,"reveals":[a],"cues":[clock.cue(i)]})
            continue
        slot = block["slot"] or ("top" if n%2 and mode=="shorts" else "bottom")
        if mode=="documentary":
            slot = "bottom"
        cues = [clock.cue(i) for i in indices]
        reveals = [clock.reveal(i) for i in indices]
        # Alternate lanes allow the previous phrase to finish without covering new words.
        a, b = reveals[0], cues[-1]+math.ceil(clock.fps*4/5)
        if busy.get(slot,0)>a and (mode!="documentary" or block.get("burn",False)):
            raise ValueError(f"Caption collision in {block['shot']}. Rebreak or move the block")
        if total_frames is not None and b>total_frames:
            raise ValueError("The final block needs more tail")
        busy[slot] = b
        entries.append({**block,"slot":slot,"start":a,"end":b,"reveals":reveals,"cues":cues})
    if idx!=len(words):
        raise ValueError("Caption track ended before the transcript")
    return entries


def check_copy(text, kind, font, width, budget, *, font_role=None):
    """Measure painted bounds and advance, including side bearings, against the actual slot."""
    lines = text.splitlines()
    if not lines or any(not line.strip() for line in lines) or len(lines)>budget["lines"][kind]:
        raise ValueError(f"Invalid line count for {kind}")
    role = font_role or ("display" if kind in ("title","thumbnail") else "caption" if kind=="caption" else "body")
    factor = budget["width_factors"].get(font.getname()[0],budget["width_factors"][role])
    result = []
    for line in lines:
        if len(line)>budget["characters"]["p90"]:
            raise ValueError(f"Shorten {kind}: {line}")
        style = budget["case"]
        if ((style=="upper" and line!=line.upper()) or (style=="lower" and line!=line.lower())
                or (style=="sentence" and line[0].islower())):
            raise ValueError(f"Check {kind} case: {line}")
        punct = budget["punctuation"]
        if any(c in punct["never"] or (unicodedata.category(c).startswith("P") and c not in punct["used"]) for c in line):
            raise ValueError(f"Undeclared punctuation in {kind}: {line}")
        left,_,right,_ = font.getbbox(line)
        measured = max(right,font.getlength(line))-min(0,left)
        reserved = math.ceil(measured*max(1,factor))
        if reserved>width:
            raise ValueError(f"{kind} requires {reserved} px in a {width} px slot: {line}")
        result.append({"text":line,"width":reserved,"above_median":len(line)>budget["characters"]["median"]})
    return result


def _font(profile,folder,role,px):
    filename = Path(folder)/profile["fonts"][role]["path"]
    return ImageFont.truetype(str(filename),size=px)


def inventory(rows,profile,folder):
    """Check all drawn copy, including alternative thumbnails, before export."""
    if not rows:
        raise ValueError("Empty editorial inventory")
    return [check_copy(r["text"],r["kind"],_font(profile,folder,r["font"],r["px"]),
                       r["width"],profile["copy_budget"]) for r in rows]


def _colour(s):
    return ImageColor.getrgb(s)[:3]


def paint(image, schedule, frame, profile, profile_folder, mode, *, burn=False, baseline=None):
    """Paint only the currently revealed words. The original pixels remain unmodified."""
    if mode=="documentary" and not burn:
        return image.copy()
    visible = [b for b in schedule if b["start"]<=frame<b["end"]]
    if not visible:
        return image.copy()
    if mode=="presenter" and baseline is None:
        raise ValueError("Supply the measured fixed caption baseline")
    width,height = image.size
    style = profile["palette"]
    budget = profile["copy_budget"]
    px = minimums(width,height)["caption"]
    canvas = image.convert("RGBA")
    used = set()
    for block in visible:
        if block["slot"] in used:
            raise ValueError("Overlapping captions in one lane")
        used.add(block["slot"])
        size = px
        face = "display" if block.get("hero") else "text"
        font = _font(profile,profile_folder,face,size)
        if block.get("hero"):
            size = max(px,round(px*(width*2/3)/max(1,font.getlength(block["text"]))))
            font = _font(profile,profile_folder,face,size)
        portrait = height>width
        max_width = int((.7 if portrait else .8)*width)
        check_copy(block["text"],"caption",font,max_width,budget)
        lines = block["text"].splitlines()
        y = (baseline if mode=="presenter" else round(height*(.18 if block["slot"]=="top" else .72 if portrait else .88)))
        active = max((i for i,t in enumerate(block["reveals"]) if t<=frame),default=-1)
        index = 0
        for j,line in enumerate(lines):
            tokens = line.split()
            space = font.getlength(" ")
            widths = [font.getlength(t) for t in tokens]
            length = sum(widths)+(len(tokens)-1)*space
            x = round(width*(.45 if portrait else .5) - length/2)
            line_y = y-round((len(lines)-1-j)*size*1.25)
            for token,advance in zip(tokens,widths):
                if index>active:
                    break
                boxed = (mode=="shorts" and block["key_index"]==index and frame>=block["cues"][index]+5)
                bold = mode=="shorts" and index==active
                colour = style["accent_ink"] if boxed else style["ink"]
                opacity = 190 if mode=="shorts" and index<active and not boxed else 255
                thickness = max(1,round(size*.025)) if bold else 0
                # Work in a small local glyph tile so blur cost is independent of frame size.
                margin = max(3,round(size*.22))
                x0,y0,x1,y1 = font.getbbox(token,anchor="ls",stroke_width=thickness)
                tile = Image.new("RGBA",(x1-x0+2*margin,y1-y0+2*margin))
                pos = (margin-x0,margin-y0)
                draw = ImageDraw.Draw(tile)
                if boxed:
                    pad = round(space*.37)
                    draw.rectangle((margin-pad,margin-pad,tile.width-margin+pad,tile.height-margin+pad),
                                   fill=style["primary_accent"])
                args = dict(anchor="ls",font=font,stroke_width=thickness)
                draw.text(pos,token,fill=(*_colour(colour),opacity),**args)
                at = (round(x)+x0-margin,line_y+y0-margin)
                for softness,alpha in ((.10,.32),(.035,.66)):
                    shadow = Image.new("RGBA",tile.size,style["base"])
                    mask = tile.getchannel("A").filter(ImageFilter.GaussianBlur(size*softness))
                    shadow.putalpha(mask.point(lambda a: round(a*alpha)))
                    canvas.alpha_composite(shadow,(at[0],at[1]+round(size*.04)))
                canvas.alpha_composite(tile,at)
                x += advance+space
                index += 1
            if index>active:
                break
    return canvas.convert(image.mode)


def load_track(directory, words, fps, mode, **options):
    directory = Path(directory)
    blocks = parse((directory/"captions.txt").read_text(encoding="utf8"))
    fixes = json.loads((directory/"caption_fixes.json").read_text(encoding="utf8"))
    return schedule(blocks,words,fps,mode,fixes=fixes,**options)
