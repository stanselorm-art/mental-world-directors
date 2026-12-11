"""Local CFR input, energy measurements and content-addressed footage bins."""

from fractions import Fraction
from pathlib import Path
import hashlib
import json
import re
import subprocess as sp
import wave

import numpy as np
from PIL import Image
from media_tools import resolve_tool

RATE = 48000
FF = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-filter_threads", "2", "-threads", "2"]


def save(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf8")
    return obj


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def probe(path, *, decoded=False):
    executable = resolve_tool("ffprobe")
    if not executable:
        return ffmpeg_probe(path)
    command = [executable, "-v", "error", "-select_streams", "v:0"]
    if decoded:
        command += ["-count_frames"]
    command += ["-show_streams", "-show_format", "-of", "json", str(path)]
    result = json.loads(sp.check_output(command))
    stream = result["streams"][0]
    rate = Fraction(stream["avg_frame_rate"])
    if rate <= 0 or rate != Fraction(stream["r_frame_rate"]):
        raise ValueError("An aligned constant frame rate master is required")
    key = "nb_read_frames" if decoded else "nb_frames"
    if key not in stream:
        # A rounded Matroska duration cannot tell us the final picture index.
        if decoded:
            return ffmpeg_probe(path)
        return probe(path, decoded=True)
    count = int(stream[key])
    if count < 1:
        raise ValueError("Empty video")
    return dict(width=stream["width"], height=stream["height"], fps=str(rate),
                frames=count, duration=float(count/rate))


def ffmpeg_probe(path):
    """Decode picture timestamps when the optional metadata reader is absent."""
    args = [resolve_tool("ffmpeg", required=True),"-hide_banner","-nostdin","-nostats","-xerror","-threads","2",
            "-i",str(path),"-map","0:v:0","-an","-vf","showinfo=checksum=0",
            "-fps_mode","passthrough","-f","null","-"]
    pattern = re.compile(r"\bn:\s*(\d+)\s+pts:\s*(-?\d+).+?\bs:(\d+)x(\d+)")
    tick = rate = size = None
    n = 0
    with sp.Popen(args,stderr=sp.PIPE,text=True,errors="replace") as p:
        try:
            for line in p.stderr:
                if "Parsed_showinfo_" not in line:
                    continue
                cfg = re.search(r"config in time_base: (\d+/\d+), frame_rate: (\d+/\d+)",line)
                if cfg:
                    tick,rate = map(Fraction,cfg.groups())
                match = pattern.search(line)
                if match:
                    index,pts,w,h = map(int,match.groups())
                    if not (tick and rate and index==n and abs(pts*tick-n/rate) <= tick
                            and (size is None or size==(w,h))):
                        raise ValueError("An aligned constant frame rate master is required")
                    size=(w,h)
                    n+=1
            if p.wait() or not n:
                raise ValueError("No usable video timestamps")
        finally:
            if p.poll() is None:
                p.kill()
    return dict(width=size[0],height=size[1],fps=str(rate),frames=n,duration=float(n/rate))


def audio(path, channels=1):
    data = sp.check_output(FF + ["-i", str(path), "-vn", "-ac", str(channels),
                                 "-ar", str(RATE), "-f", "f32le", "-"])
    pcm = np.frombuffer(data, "<f4")
    if len(pcm) < 48 or not np.all(np.isfinite(pcm)):
        raise ValueError("Missing or invalid presenter audio")
    return pcm if channels == 1 else pcm.reshape(-1, channels)


def wav(path, samples):
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", "PCM"))
        f.writeframes(np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())


def meter(path):
    args = ["ffmpeg", "-nostdin", "-i", str(path), "-vn", "-af",
            "loudnorm=I=-14:TP=-2:LRA=9:print_format=json", "-f", "null", "-"]
    log = sp.run(args, check=True, capture_output=True, text=True).stderr
    r = json.loads(re.findall(r'\{\s*"input_i".*?\}', log, re.S)[-1])
    m = {k: float(v) for k, v in r.items() if k.startswith("input_") or k == "target_offset"}
    if not all(np.isfinite(x) for x in m.values()):
        raise ValueError("Audio is silent or too short to meter")
    return m


def levels(pcm):
    """1 ms RMS curve, retaining the original source clock."""
    return 10 * np.log10(1e-12 + np.mean(pcm[:len(pcm)//48*48].reshape(-1, 48)**2, axis=1))


def gate(curve, words):
    mask = np.ones(len(curve), bool)
    for w in words:
        mask[max(0, int(w["start"]*1000)-20):int(w["end"]*1000)+20] = False
    if mask.sum() < 30:
        raise ValueError("Supply at least 30 ms of unambiguous room tone")
    floor = float(np.percentile(curve[mask], 75))
    return {"noise_floor_db": floor, "gate_db": floor + 8}


def frames(path, indices, scale=None):
    """Decode requested frames once, in ascending order."""
    info = probe(path)
    w, h = scale or (info["width"], info["height"])
    where = "+".join("eq(n\\,%d)" % i for i in sorted(set(indices)))
    data = sp.check_output(FF + ["-i", str(path), "-an", "-vf",
        f"select={where},scale={w}:{h}", "-fps_mode", "passthrough", "-pix_fmt", "rgb24",
        "-f", "rawvideo", "-"])
    images = np.frombuffer(data, np.uint8).reshape(-1, h, w, 3)
    return dict(zip(sorted(set(indices)), map(Image.fromarray, images), strict=True))


def index_clip(source, library, words, note):
    """Cache scans by bytes. Similar pictures and duration nominate, never delete, a retake."""
    if not note.strip():
        raise ValueError("Each take needs an editorial note")
    key = digest(source)
    root = Path(library) / key
    record = root / "index.json"
    signature = hashlib.sha256(json.dumps(words, sort_keys=True).encode()).hexdigest()
    if record.exists():
        entry = json.loads(record.read_text(encoding="utf8"))
        if entry["transcript_sha256"] != signature:
            entry.update(gate(np.load(root/"levels.npy"), words), transcript_sha256=signature)
            save(record, entry)
        return dict(entry, exact_duplicate=True)
    root.mkdir(parents=True, exist_ok=True)
    info = probe(source)
    curve = levels(audio(source))
    np.save(root/"levels.npy", curve)
    ids = np.linspace(0, info["frames"]-1, 9).round().astype(int)
    size = (240, round(240 * info["height"] / info["width"]))
    pictures = frames(source, ids, size)
    sheet = Image.new("RGB", (size[0]*3, size[1]*3))
    for n, i in enumerate(ids):
        sheet.paste(pictures[i], (size[0]*(n % 3), size[1]*(n // 3)))
    sheet.save(root/"contact.jpg", quality=92)
    small = np.array(sheet.convert("L").resize((24, 24)), dtype=int)
    duplicates = []
    for other in Path(library).glob("*/index.json"):
        prior = json.loads(other.read_text(encoding="utf8"))
        if abs(prior["duration"] - info["duration"]) < .12 and np.mean(
                np.abs(np.array(prior["fingerprint"]) - small)) < 4:
            duplicates.append(prior["sha256"])
    return save(record, {**info, **gate(curve, words), "sha256": key, "note": note,
        "transcript_sha256": signature, "integrated_lufs": meter(source)["input_i"],
        "fingerprint": small.tolist(), "exact_duplicate": False, "similar_takes": duplicates})
