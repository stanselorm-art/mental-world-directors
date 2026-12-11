"""Propose takes and cut air on the source recording without changing performance speed."""

from collections import defaultdict
from fractions import Fraction
import math
from pathlib import Path
import re
import subprocess as sp
import tempfile

import numpy as np
from .media import FF, RATE, audio, gate, levels, meter, probe, wav

# lead / tail / material pause / minimum breath, milliseconds
PRESETS = {"tight": (12, 40, 120, 60), "natural": (24, 65, 230, 110),
           "relaxed": (36, 115, 420, 175), "documentary": (72, 245, 950, 420)}


def speed_guard(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if (k in ("speed", "tempo", "playback_rate") and v != 1) or k in (
                    "speed_ramp", "time_remap", "speed_curve"):
                raise ValueError("Presenter playback must stay at source speed")
            speed_guard(v)
    elif isinstance(obj, list):
        for value in obj:
            speed_guard(value)


def select_takes(clips):
    takes, notes = defaultdict(list), {}
    for c in clips:
        if c.get("mic_test") or not c.get("complete", True):
            notes[c["id"]] = "Review excluded microphone test or incomplete phrase"
            continue
        group = c.get("group") or re.sub(r"\W+", " ", c["sentence"].casefold()).strip()
        takes[group].append(c)
    keep = {}
    for candidates in takes.values():
        best = max(candidates, key=lambda c: c["end"])
        keep[best["id"]] = best["role"]
        if len(candidates) > 1:
            notes[best["id"]] = "Last complete reading. Compare delivery against " + ", ".join(
                c["id"] for c in candidates if c is not best)
    return {"roles": keep, "review": notes}


def scan(pcm, words, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    curve = levels(pcm)
    voiced = curve > gate(curve, words)["gate_db"]
    flags = []
    last = ""
    for i, w in enumerate(words):
        text = re.sub(r"\W+", "", w["word"].lower())
        voiced[max(0, int(w["start"]*1000)-35):int(w["end"]*1000)+35] = False
        if text in {"um", "uh", "erm"} or text == last:
            flags.append(dict(reason="repeat" if text == last else "possible filler", word=i,
                              start=w["start"], end=w["end"]))
        last = text
    for a, b in runs(voiced):
        if b-a >= 25:
            flags.append(dict(reason="untranscribed sound", start=a/1000, end=b/1000))
    for i, flag in enumerate(flags):
        flag["excerpt"] = f"listen-{i:03}.wav"
        wav(out/flag["excerpt"], pcm[max(0, round((flag["start"]-.4)*RATE)):round((flag["end"]+.4)*RATE)])
    return flags


def approve_removals(flags, decisions, words, fps):
    """Widen to frames, then check collateral overlap with every protected word."""
    spans, allowed = [], set()
    for flag in flags:
        d = decisions.get(flag["excerpt"], {})
        if d.get("action") not in ("keep", "remove") or not d.get("reason", "").strip():
            raise ValueError("Listen to each flag and explain keep or remove")
        if d["action"] == "remove":
            spans.append([math.floor(flag["start"]*fps), math.ceil(flag["end"]*fps)])
            if "word" in flag:
                allowed.add(flag["word"])
    for a, b in spans:
        for i, w in enumerate(words):
            if i not in allowed and max(a/fps, w["start"]) < min(b/fps, w["end"]):
                raise ValueError(f"Frame-rounded removal would clip protected word {i}")
    return {"source_frames": spans, "word_indices": sorted(allowed)}


def runs(mask):
    return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2).tolist()


def owner(word, clips):
    def overlap(c):
        return min(c["end"], word["end"]) - max(c["start"], word["start"])
    winner = max(clips, key=overlap)
    if overlap(winner) <= 0:
        raise ValueError("Word lies outside all clip windows")
    return winner["id"]


def plan(curve, words, clips, fps, preset="natural", *, selection=None, removals=None):
    speed_guard(clips)
    lead, tail, pause, breath = PRESETS[preset]
    rate = Fraction(str(fps))
    fps = float(rate)
    clips = sorted(clips, key=lambda c: c["start"])
    if not words or not clips or any(c["start"] >= c["end"] or c["start"] < 0 for c in clips):
        raise ValueError("Need word timings and valid source clip windows")
    choices = select_takes(clips)["roles"] if selection is None else selection
    limits = gate(curve, words)
    edits = []
    removals = removals or {"source_frames": [], "word_indices": []}
    owned = [(i, w, owner(w, clips)) for i, w in enumerate(words)]
    for i, c in enumerate(clips):
        if c["id"] not in choices:
            continue
        selected = [(j, w) for j, w, cid in owned if cid == c["id"] and j not in removals["word_indices"]]
        if not selected:
            raise ValueError("No remaining words for " + c["id"])
        # Never borrow syllables from adjacent takes, even those dropped entirely.
        lo = max(c["start"]-.3, clips[i-1]["end"] if i else 0)
        hi = min(c["end"]+.3, clips[i+1]["start"] if i+1 < len(clips) else len(curve)/1000)
        start, end = math.ceil(lo*fps), math.floor(hi*fps)
        a, b = math.ceil(start*1000/fps), math.floor(end*1000/fps)
        local = curve[a:b]
        # Find connected softer shoulders around clear speech. Ignore isolated spikes.
        cores = runs(local > limits["gate_db"])
        intervals = []
        for x, y in cores:
            if y-x < 3:
                continue
            while x > 0 and local[x-1] > limits["noise_floor_db"]+3:
                x -= 1
            while y < len(local) and local[y] > limits["noise_floor_db"]+3:
                y += 1
            x, y = x+a, y+a
            # Never cut inside a retained word, even if it contains a quiet stop.
            if intervals and (x-intervals[-1][1] <= pause or any(
                    w["start"]*1000 < x and w["end"]*1000 > intervals[-1][1] for _, w in selected)):
                intervals[-1][1] = max(y, intervals[-1][1])
            else:
                intervals.append([x, y])
        if not intervals:
            raise ValueError("No voiced material in " + c["id"])
        spans = []
        for j, (x, y) in enumerate(intervals):
            left = max(start, math.floor((x-lead)*fps/1000))
            right = min(end, math.ceil((y+max(tail, breath-lead))*fps/1000))
            if i == max(k for k, t in enumerate(clips) if t["id"] in choices) and j == len(intervals)-1:
                right = min(end, max(right, math.ceil((selected[-1][1]["end"]+.16)*fps)))
            if spans and spans[-1][1] >= left:
                spans[-1][1] = right
            else:
                spans.append([left, right])
        for x, y in removals["source_frames"]:
            spans = [(u, v) for l, r in spans for u, v in [(l, min(r, x)), (max(l, y), r)] if v > u]
        for left, right in spans:
            if edits and edits[-1]["out"] > left:
                raise ValueError("Ambiguous overlapping windows, adjust source clip boundaries")
            offset = edits[-1]["stop"] if edits else 0
            edits.append(dict(clip=c["id"], role=choices[c["id"]], source=left, out=right,
                              offset=offset, stop=offset+right-left))
    for i, w, cid in owned:
        if cid in choices and i not in removals["word_indices"]:
            if not any(e["clip"] == cid and e["source"] <= (w["start"]+w["end"])*fps/2 < e["out"] for e in edits):
                raise ValueError(f"Review quiet or missing word {i}")
    if not edits:
        raise ValueError("Empty edit")
    return dict(fps=str(rate), preset=preset, edits=edits, **limits)


def shift(source_frame, timeline, *, end=False):
    """Source frame to edited frame. Endpoints use the earlier half-open interval."""
    for row in timeline["edits"]:
        if row["source"] <= source_frame-int(end) < row["out"]:
            return source_frame - row["source"] + row["offset"]
    raise ValueError("Anchor removed. Review the affected idea.")


def retime(events, previous, revised, fields=("start", "end", "beat")):
    if previous["fps"] != revised["fps"]:
        raise ValueError("Master frame rate changed")
    shifted = []
    for e in events:
        result = dict(e)
        for k in fields:
            if k not in e:
                continue
            edge = k == "end"
            row = next((r for r in previous["edits"] if r["offset"] <= e[k]-int(edge) < r["stop"]), None)
            if row is None:
                raise ValueError("Anchor outside old cut")
            result[k] = shift(e[k]-row["offset"]+row["source"], revised, end=edge)
        shifted.append(result)
    return shifted


def fade(samples):
    out = samples.copy()
    length = RATE * 3 // 1000
    if len(out) < 2*length:
        raise ValueError("Edit too short for join fades")
    ramp = np.linspace(0, 1, length)
    out[:length] *= ramp
    out[-length:] *= ramp[::-1]
    return out


def render(source, timeline, dest):
    speed_guard(timeline)
    info = probe(source)
    rate = Fraction(info["fps"])
    if rate != Fraction(timeline["fps"]):
        raise ValueError("Cannot conform a presenter to another frame rate")
    samples = audio(source)
    segments, filters = [], []
    expected = 0
    for e in timeline["edits"]:
        if not (e["offset"] == expected and 0 <= e["source"] < e["out"] <= info["frames"]
                and e["stop"] - e["offset"] == e["out"] - e["source"]):
            raise ValueError("Invalid frame mapping or presenter speed")
        if segments and e["source"] < last:
            raise ValueError("Source ranges must be ordered")
        last, expected = e["out"], e["stop"]
        first = round(e["source"]*RATE/rate)
        count = round(e["stop"]*RATE/rate)-round(e["offset"]*RATE/rate)
        part = samples[first:first+count]
        if len(part) != count:
            raise ValueError("Audio does not cover the selected frames")
        segments.append(fade(part))
        filters.append("between(n\\,%d\\,%d)" % (e["source"], e["out"]-1))
    with tempfile.TemporaryDirectory() as d:
        raw = Path(d)/"dry.wav"
        wav(raw, np.concatenate(segments))
        r = meter(raw)
        chain = ("loudnorm=I=-14:TP=-2:LRA=9:linear=true:"
            f"measured_I={r['input_i']}:measured_TP={r['input_tp']}:measured_LRA={r['input_lra']}:"
            f"measured_thresh={r['input_thresh']}:offset={r['target_offset']},"
            "aresample=192000,alimiter=limit=0.79:level=false:latency=true,aresample=48000")
        sp.run(FF + ["-i", str(source), "-i", str(raw), "-map", "0:v:0", "-map", "1:a:0",
            "-vf", "select=" + "+".join(filters) + f",settb=expr=1/({rate}),setpts=N","-r",str(rate),"-fps_mode","cfr",
            "-af", chain, "-c:v", "libx264", "-threads", "2", "-crf", "12", "-preset", "veryfast",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(dest)], check=True)
    if probe(dest)["frames"] != expected:
        raise ValueError("Cut length changed during encoding")
