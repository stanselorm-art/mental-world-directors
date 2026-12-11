"""Exact-file typography with global, half-open word cues and explicit overflow.

No fonts, words, timings or abbreviated copy are inferred. ``render_type``
returns an RGBA plane; ``image.info`` carries actual word boxes and font data.
Word indices refer to whitespace-delimited tokens with original punctuation.
"""
from __future__ import annotations

from functools import lru_cache
import math
from pathlib import Path
import re
import unicodedata

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageFilter
from .profile_skin import legacy_color, profile_from, skin_type


def finite(value, name, *, positive=False):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number) or (positive and number <= 0):
        raise ValueError(f"{name} must be {'positive and ' if positive else ''}finite")
    return number


def plane_size(spec):
    size = spec.get("size")
    if not isinstance(size, (list, tuple)) or len(size) != 2 or any(type(v) is not int or v <= 0 for v in size):
        raise ValueError("size must contain two positive integer dimensions")
    if size[0] * size[1] > 64_000_000:
        raise ValueError("Text/component plane exceeds 64 million pixels")
    return tuple(size)


def rgba(value, default=None):
    value = (default if default is not None else legacy_color("text_ink")) if value is None else value
    if isinstance(value, str):
        try:
            return ImageColor.getcolor(value, "RGBA")
        except ValueError as exc:
            raise ValueError(f"Invalid color: {value}") from exc
    if isinstance(value, (list, tuple)) and len(value) in (3, 4) and all(type(v) is int and 0 <= v <= 255 for v in value):
        return tuple(value) + ((255,) if len(value) == 3 else ())
    raise ValueError("Color needs a Pillow color string or integer RGB/RGBA channels")


@lru_cache(maxsize=64)
def _font(path, pixels, index, modified_ns, count):
    del modified_ns, count
    return ImageFont.truetype(path, pixels, index=index)


def load_font(spec, asset_root):
    selected = spec.get("font", spec.get("fontpath"))
    if not isinstance(selected, str) or not selected.strip():
        raise ValueError("An explicit local font file is required; fonts are never substituted")
    if "font" in spec and "fontpath" in spec and spec["font"] != spec["fontpath"]:
        raise ValueError("font and fontpath disagree")
    path = Path(selected).expanduser()
    path = path if path.is_absolute() else Path(asset_root) / path
    if not path.is_file():
        raise ValueError(f"Exact font file does not exist: {path}")
    size, index = spec.get("font_size", 48), spec.get("font_index", 0)
    if type(size) is not int or size <= 0 or type(index) is not int or index < 0:
        raise ValueError("font_size must be a positive integer and font_index nonnegative")
    path = path.resolve(); stat = path.stat()
    try:
        return _font(str(path), size, index, stat.st_mtime_ns, stat.st_size), str(path)
    except (ValueError, OSError) as exc:
        raise ValueError(f"Cannot load exact font file: {path}") from exc


def clusters(text):
    """Keep combining marks, variation selectors and joined sequences together."""
    result, joined = [], False
    for char in text:
        continuation = bool(unicodedata.combining(char)) or char in ("\ufe0e", "\ufe0f", "\u200d") or joined
        if result and continuation:
            result[-1] += char
        else:
            result.append(char)
        joined = char == "\u200d"
    return result


def text_width(text, font, tracking=0):
    if not text:
        return 0.
    if tracking == 0:
        return float(font.getlength(text))
    letters = clusters(text)
    return sum(float(font.getlength(letter)) for letter in letters) + tracking * (len(letters)-1)


def draw_text(draw, xy, text, font, fill, tracking=0):
    if tracking == 0:
        draw.text(xy, text, font=font, fill=fill, anchor="ls")
        return
    x, y = xy
    for letter in clusters(text):
        draw.text((x, y), letter, font=font, fill=fill, anchor="ls")
        x += float(font.getlength(letter)) + tracking


def _ink_bounds(text, font, tracking):
    if tracking == 0:
        return tuple(map(float, font.getbbox(text, anchor="ls")))
    boxes=[];x=0.
    for letter in clusters(text):
        a,b,c,d=font.getbbox(letter,anchor="ls")
        boxes.append((x+a,b,x+c,d));x+=float(font.getlength(letter))+tracking
    return (min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)) if boxes else (0.,0.,0.,0.)


def _padding(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        values = [value]*4
    elif isinstance(value, (list, tuple)) and len(value) in (2, 4):
        values = list(value) * (2 if len(value) == 2 else 1)
    else:
        raise ValueError("padding needs a number, [vertical,horizontal], or [top,right,bottom,left]")
    values = tuple(finite(v, "padding") for v in values)
    if any(v < 0 for v in values):
        raise ValueError("padding cannot be negative")
    return values


def _cues(spec, text):
    words = spec.get("words")
    if words is None:
        if spec.get("reveal_words"):
            raise ValueError("reveal_words requires explicit word times")
        return None
    expected = re.findall(r"\S+", text)
    if not isinstance(words, list) or len(words) != len(expected):
        raise ValueError("words must match every visible whitespace-delimited token")
    previous = -1
    for token, word in zip(expected, words):
        if not isinstance(word, dict) or word.get("text") != token:
            raise ValueError("Word cues must preserve the exact visible spelling and punctuation")
        start, end = word.get("start_frame"), word.get("end_frame")
        if type(start) is not int or type(end) is not int or start < 0 or end <= start or start < previous:
            raise ValueError("Word times must be increasing, nonoverlapping, positive global half-open intervals")
        previous = end
    return words


def word_cue_clock(spec, frame):
    """Resolve discrete documentary cue states at the delivered frame centre.

    A centred shutter must not mix opposite ink/block states from two words:
    that creates grey glyphs even when both individual states meet contrast.
    Only the word's visible/active state uses this clock. Continuous emphasis
    progress, plane/camera transforms and all shutter samples remain live.
    Legacy text without a look profile retains fractional cue evaluation.
    """
    return math.floor(frame + .5) if spec.get("_profile_bound") else frame


def render_type(spec, *, frame, fps, asset_root, look_profile=None):
    if look_profile is not None:
        spec = skin_type(spec, profile_from(look_profile, asset_root))
    if not isinstance(spec, dict):
        raise ValueError("Text spec must be an object")
    frame = finite(frame, "frame"); finite(fps, "fps", positive=True)
    width, height = plane_size(spec)
    font, font_path = load_font(spec, asset_root)
    text = spec.get("text", "")
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if any(unicodedata.category(c) == "Cc" and c != "\n" for c in text):
        raise ValueError("Text contains a control character; use spaces and explicit newlines")
    tracking = finite(spec.get("tracking", 0), "tracking")
    if tracking < -spec.get("font_size", 48) / 4:
        raise ValueError("Negative tracking is too large for legible glyph order")
    top, right, bottom, left = _padding(spec.get("padding", 0))
    inner_w, inner_h = width-left-right, height-top-bottom
    if inner_w <= 0 or inner_h <= 0:
        raise ValueError("Padding leaves no text area")
    align, vertical = spec.get("align", "left"), spec.get("vertical_align", "top")
    if not isinstance(align,str) or not isinstance(vertical,str) or align not in {"left", "center", "right"} or vertical not in {"top", "middle", "bottom"}:
        raise ValueError("Unsupported text alignment")
    wrap = spec.get("wrap", True); reveal = spec.get("reveal_words", False)
    if type(wrap) is not bool or type(reveal) is not bool:
        raise ValueError("wrap and reveal_words must be boolean")
    cues = _cues(spec, text)
    cue_frame = word_cue_clock(spec, frame)
    ascent, descent = font.getmetrics()
    line_h = (ascent+descent) * finite(spec.get("line_spacing", 1.1), "line_spacing", positive=True)
    if line_h < ascent+descent:
        raise ValueError("line_spacing below 1 can overlap lines; recompose explicitly")
    lines, index = [], 0
    for paragraph in text.split("\n"):
        current, used = [], 0.
        for token in re.findall(r"\S+| +", paragraph):
            blank = token.isspace(); amount = text_width(token, font, tracking)
            gap = tracking if current else 0
            if not blank and amount > inner_w+1e-6:
                raise ValueError(f"Text overflow: word {token!r} does not fit")
            if not blank and current and used+gap+amount > inner_w+1e-6 and wrap:
                while current and current[-1]["blank"]:
                    current.pop()
                lines.append(current); current, used, gap = [], 0., 0.
            if blank and not current and wrap:
                continue
            if not wrap and used+gap+amount > inner_w+1e-6:
                raise ValueError("Text overflow: nonwrapping line does not fit")
            current.append({"text": token, "width": amount, "blank": blank, "index": None if blank else index})
            used += gap+amount
            if not blank:
                index += 1
        while current and current[-1]["blank"]:
            current.pop()
        lines.append(current)
    if "_copy_budget" in spec:
        from caption_craft import check_copy
        painted = "\n".join("".join(t["text"] for t in row) for row in lines)
        check_copy(painted, spec.get("copy_kind", "title"), font, inner_w, spec["_copy_budget"])
    required_h = (ascent+descent) + max(0, len(lines)-1)*line_h
    if required_h > inner_h+1e-6:
        raise ValueError(f"Text overflow: {len(lines)} lines need {required_h:.1f}px, available {inner_h:.1f}px")
    y = top + {"top":0, "middle":(inner_h-required_h)/2, "bottom":inner_h-required_h}[vertical] + ascent
    canvas = Image.new("RGBA", (width,height)); draw = ImageDraw.Draw(canvas)
    color = rgba(spec.get("color", legacy_color("text_ink")))
    highlight = spec.get("highlight", {})
    if not isinstance(highlight, dict):
        raise ValueError("highlight must be an object")
    style = highlight.get("style", "underline")
    if not isinstance(style,str) or style not in {"block", "underline", "scale", "glow"}:
        raise ValueError("Highlight style must be block, underline, scale or glow")
    accent = rgba(highlight.get("color", legacy_color("text_highlight")))
    records=[]
    for line in lines:
        length = sum(token["width"] for token in line) + tracking*max(0,len(line)-1)
        x = left + {"left":0, "center":(inner_w-length)/2, "right":inner_w-length}[align]
        for token in line:
            if not token["blank"]:
                word = cues[token["index"]] if cues is not None else None
                visible = not reveal or cue_frame >= word["start_frame"]
                active = bool(word and word["start_frame"] <= cue_frame < word["end_frame"])
                box = [x,y-ascent,x+token["width"],y+descent]
                progress = min(1., max(0., (frame-word["start_frame"])/max(1,word["end_frame"]-word["start_frame"]))) if word else 0.
                records.append({"text":token["text"],"index":token["index"],"box":box,"visible":visible,"highlighted":active,"start_frame":word["start_frame"] if word else None,"end_frame":word["end_frame"] if word else None})
                if visible:
                    ink=_ink_bounds(token["text"],font,tracking)
                    if x+ink[0]<0 or y+ink[1]<0 or x+ink[2]>width or y+ink[3]>height:
                        raise ValueError("Glyph ink overflows the plane; add padding or recompose")
                    if active and style == "block":
                        pad=finite(highlight.get("padding", 3),"highlight padding")
                        if pad<0 or box[0]-pad<0 or box[2]+pad>width:
                            raise ValueError("Highlight block overflows the plane; add padding or recompose")
                        draw.rectangle([box[0]-pad,box[1],box[2]+pad,box[3]],fill=accent)
                    if active and style == "glow":
                        radius=finite(highlight.get("radius",3),"highlight glow radius",positive=True)
                        if radius>24: raise ValueError("Highlight glow radius must not exceed 24 pixels")
                        glow=Image.new("RGBA",canvas.size)
                        draw_text(ImageDraw.Draw(glow),(x,y),token["text"],font,accent,tracking)
                        canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius)))
                    if active and style == "scale":
                        amount=finite(highlight.get("amount",.12),"highlight scale")
                        if not 0 <= amount <= .25:
                            raise ValueError("Scale emphasis amount must lie in 0..0.25")
                        factor=1+amount*(1-progress)**3
                        margin=4; patch=Image.new("RGBA",(math.ceil(token["width"])+margin*2,ascent+descent+margin*2))
                        draw_text(ImageDraw.Draw(patch),(margin,margin+ascent),token["text"],font,color,tracking)
                        patch=patch.resize((round(patch.width*factor),round(patch.height*factor)),Image.Resampling.LANCZOS)
                        pos=(round(x+token["width"]/2-patch.width/2),round(y-ascent+(ascent+descent)/2-patch.height/2))
                        if pos[0]<0 or pos[1]<0 or pos[0]+patch.width>width or pos[1]+patch.height>height:
                            raise ValueError("Scale emphasis overflows the plane; add padding or recompose")
                        canvas.alpha_composite(patch,pos)
                    else:
                        draw_text(draw,(x,y),token["text"],font,rgba(highlight.get("text_color",color)) if active and style=="block" else color,tracking)
                    if active and style == "underline":
                        thickness=finite(highlight.get("width",highlight.get("thickness",3)),"underline width",positive=True)
                        underline_y = y + max(2,descent*.3)
                        if underline_y+thickness>height:
                            raise ValueError("Underline overflows text plane")
                        draw.line((x,underline_y,x+max(2,token["width"]*min(1,.15+progress*3)),underline_y),fill=accent,width=max(1,round(thickness)))
            x += token["width"]+tracking
        y += line_h
    canvas.info.update({"font_path":font_path,"font_size":spec.get("font_size",48),"font_name":font.getname(),"text":text,"words":records,"line_count":len(lines),"read_hold_seconds":.25+.3*len(records)})
    if spec.get("_profile_bound"):
        canvas.info.update(profile_motion=spec["_profile_motion"],profile_sound=spec["_profile_sound"],
                           word_cue_frame=cue_frame)
    return canvas
