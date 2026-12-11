"""Aster Relay. Render real 16:9 story and recompose its records for 9:16."""
from __future__ import annotations

import argparse
import hashlib
from collections import defaultdict
from functools import lru_cache
import json
import math
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import wave

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from collage_images import (HERE, CHOICES, build_profile, load_profile, paths, plan_images, session)
from collage_story import BLUEPRINTS, FPS, build_story, _Edit, _at, _ink, _node, motion
import plan_timing as timing
from demo_audio import prepare_voice
import collage_proof as proof
from run_collage import check_evidence

ROOT = HERE.parents[1]
SHORT_SCRIPT = (
    "Aster Relay counted a late parcel as a success. "
    "The dashboard only asked if the parcel arrived. "
    "Heavy rain closed the bridge. "
    "Parcels piled up. "
    "The dashboard stayed green. "
    "A dispatcher lined up two sheets. "
    "Twelve districts shared one crossing. "
    "Aster added a second route and paid the refunds. "
    "Send this to the friend who tracks deliveries."
)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def bind_profile(out, name):
    """Bind existing OFL families in a fresh project. The source brand kit stays immutable."""
    src = HERE / "brands" / name
    target = out / "look_profile.json"
    if not target.exists():
        source = out / "creator"
        source.mkdir(exist_ok=True, parents=True)
        for f in ("logo.svg", "NOTICE.txt"):
            shutil.copy2(src / f, source / f)
        from caption_craft import default_budget
        spec = read(src / "brand_kit.json")
        spec["copy_budget"] = default_budget()
        spec["sound_palette"] = []
        if name == "voltcrate":
            # Keep the condensed display role using an OFL face already in this repo.
            directory = ROOT / "assets/fonts"
            font = read(directory / "collage-catalog.json")["fonts"]["barlow-condensed-bold"]
            for key in ("path", "license_path"):
                shutil.copy2(directory / font[key], source / Path(font[key]).name)
                font[key] = Path(font[key]).name
            spec["fonts"].update(display=font, numerals=font)
        write(source / "brand_kit.json", spec)
        preset, cadence = CHOICES[name]
        build_profile(str(source / "brand_kit.json"), output=target, look_preset=preset,
                      cadence=cadence, project_bpm=spec["sound"]["bpm"])
    return load_profile(target)


def prepare_art(out):
    profile = bind_profile(out, out.name.lower())
    inventory = out / "image_plan.json"
    if not inventory.exists():
        plan_images(out, profile)
    if read(inventory)["status"] != "complete":
        session(out).run_plan(look_profile=profile)
    if not (out / "gate1").exists():
        proof.gate1(out)
    check_evidence(out, "gate1")


# One action word inside each immutable authored demonstration window.
CUE = (1, 4, 9, 11, 17, 23, 25, 28, 32, 34, 37, 42, 45, 50, 54, 57, 59, 62, 68, 72,
       73, 76, 78, 80, 82, 83, 87, 90, 93, 96, 101, 103, 105, 108, 112, 115, 119, 123,
       126, 128, 134, 139, 142, 146, 149, 151, 157, 160, 163, 168)
# First spoken word, emphasis, object in the long edition and short-specific blocking.
VERTICAL = (
    (0, 2, 1, "A parcel clears the loading dock as the first record is punched."),
    (4, 8, 25, "The completion stamp lands on a waybill even though the parcel is late."),
    (9, 10, 24, "The dial eclipses the parcels that it is supposed to measure."),
    (13, 16, 32, "A completed ticket passes the clock without consulting it."),
    (17, 19, 29, "The bridge disappears into a sweeping curtain of rain."),
    (22, 23, 22, "A stack of waiting parcels pushes the district plan into the background."),
    (25, 28, 31, "The reporting dial stays steady over the blocked crossing."),
    (29, 33, 35, "A dispatcher lifts the two separate records from the ledger."),
    (35, 36, 37, "A grid of twelve districts fans out above the book."),
    (38, 39, 38, "The bridge narrows twelve routes to a single crossing."),
    (40, 43, 42, "A new route opens over the broken crossing."),
    (45, 46, 44, "A stack of coins slides out of a refund envelope."),
    (49, 55, 50, "The parcel returns to the route with a visible tracking trail."),
)


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", *map(str, args)], check=True)


def prepare_reading(out):
    """One synthetic take. The short uses a single global tempo and common clock transform."""
    vertical = out.name == "Shorts"
    script = out / "script.txt"
    if vertical:
        from author_voice_fixture import bake
        bind_profile(out, "voltcrate")
        script.write_text(SHORT_SCRIPT + "\n", encoding="utf8")
        src = out / "fixture"
        if not src.exists():
            bake(script, src, HERE / "notices/FLITE-DEBIAN-COPYRIGHT.txt")
    else:
        shutil.copy2(HERE / "script.txt", script)
        src = HERE / "assets/voice"
    data = read(src / "timing.json")
    if data["voice_sha256"] != sha256(src / "narration.flac"):
        raise ValueError("Narration hashes differ between timing and actual media")
    if data["script"] != script.read_text(encoding="utf8"):
        raise ValueError("The supplied fixture was measured against a different script")
    words = data["words"]
    length = data["duration_seconds"]
    tempo = length * 3.45 / len(words) if vertical else 1.
    voice = out / "voice.wav"
    ffmpeg("-i", src / "narration.flac", "-af", f"atempo={tempo}" if vertical else "anull",
           "-ar", 48000, "-ac", 1, "-c:a", "pcm_s16le", voice)
    with wave.open(str(voice), "rb") as stream:
        actual = stream.getnframes() / stream.getframerate()
    for w in words:
        for k in ("start", "end"):
            w[k] *= actual / length
    timing_length = actual
    if vertical:
        # Inspect the article boundary on the pre- and post-tempo clocks. This is
        # a short unstressed vowel with continuous energy, not a duplicate token.
        article, noun = words[29:31]
        if (article["normalized_text"], noun["normalized_text"]) != ("a", "dispatcher"):
            raise ValueError("Recheck alignment suspects in the new reading")
        noun["resolution"] = (f"Stock synthesis boundaries for unstressed A and dispatcher differ by "
            f"{1000*(noun['start']-article['start'])*length/actual:.2f} ms before the global tempo change. "
            "The scaled short article is audible in the energy trace. Preserve both word IDs.")
        # Hold the final caption through a complete 24-frame exposure after its onset.
        tail = max(0, round(words[-1]["start"]*FPS)+25 - actual*FPS)
        if tail:
            with wave.open(str(voice), "rb") as stream:
                params = stream.getparams()
                samples = stream.readframes(params.nframes)
            silence = round(tail*48000/FPS)
            with wave.open(str(voice), "wb") as stream:
                stream.setparams(params)
                stream.writeframes(samples+bytes(silence*2))
            actual = (params.nframes+silence)/48000
    write(out / "words.json", words)
    write(out / "voice_clock.json", dict(engine=data["engine"], timing=data["timing_method"],
          tempo=tempo, duration=actual, original=length, clock_scale=timing_length/length, tail=actual-timing_length,
          words_per_second=len(words)/actual, speech="Stock local synthetic test voice"))
    return words, actual


def describe(out, profile, words, seconds, images, *, plan=None, scene=None):
    from word_clock import WordClock
    clock = WordClock(words, FPS)
    count = math.ceil(round(seconds * 48000) * FPS / 48000)
    shots = []
    if plan is None:
        formula = timing.equation_values(seconds, profile["sound"]["bpm"])
        if formula["rounded_shots"] != len(VERTICAL):
            raise ValueError("Reauthor the vertical story for the measured shot count")
        write(out / "formula.json", formula)
        cuts = [0] + [clock.snap(clock.cue(i)) for i, *_ in VERTICAL[1:]] + [count]
    else:
        write(out / "formula.json", plan["formula"])
        cuts = [s["start_frame"] for s in plan["shots"]] + [count]
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        sid = f"S{i+1:02d}"
        if plan is None:
            first, cue, n, meaning = VERTICAL[i]
            last = VERTICAL[i+1][0] if i+1 < len(VERTICAL) else len(words)
            title = ""
            transition = "dissolve" if b < count else "end"
            handover = f"Carry the illuminated parcel trace at ({round(126+814*b/count)}, 1550) into the next composition."
            if b == count:
                handover = "Hold the parcel and resolved tracking line through the final frame."
            phrase = " ".join(w["text"] for w in words[first:last])
            action = "Pull the focus onto the illuminated centre of the " + BLUEPRINTS[n-1][1]
        else:
            n, cue = i+1, CUE[i]
            authored, frame = plan["shots"][i], scene["shots"][i]
            phrase = authored["phrase"]
            title = frame["label"]
            meaning = scene["ledger"]["shots"][i]["design"]["meaning"]
            edge = scene["ledger"]["boundaries"][i] if b < count else None
            transition = edge["operation"] if edge else "end"
            if edge:
                state = edge["handoff"]["out_state"]
                handover = (f'{edge["handoff"]["outgoing_anchor"]} at '
                            f'({round(state["x"]*1920)}, {round(state["y"]*1080)}). {edge["motion_path"]}')
            else:
                handover = "Leave the returned parcel above the completed waybill line."
            action = "Bring the " + BLUEPRINTS[n-1][1] + " forward under a moving pool of light"
        if not a <= clock.cue(cue) < b:
            raise ValueError(f"Spoken cue escaped {sid}")
        _, hero, context, _, _ = BLUEPRINTS[n-1]
        shots.append(dict(id=sid, start_frame=a, end_frame=b, hero=hero, context=context,
                          phrase=phrase, meaning=meaning, title=title, source_shot=n,
                          reference=str(images[n, "hero"].relative_to(out)),
                          background_reference=str(images[n, "context"].relative_to(out)),
                          cue_index=cue, cue_frame=clock.cue(cue), cue_word=words[cue]["text"],
                          change=action + ". " + meaning, handover=handover, transition=transition,
                          boundary_reason=("Start of take" if a == 0 else "Measured speech pause"
                              if any(x <= a <= y for x,y in clock.pauses)
                              else "Authored proposition edge on " + phrase.split()[0] +
                                   " with no free pause in the half-second search window.")))
    write(out / "shots.json", shots)
    return shots


def prep_short(out):
    words, seconds = prepare_reading(out)
    profile = load_profile(out / "look_profile.json")
    src = out.parent / "Voltcrate"
    keep = {n for _,_,n,_ in VERTICAL}
    files = paths(read(src / "image_plan.json"))
    images = {}
    (out / "images").mkdir(exist_ok=True)
    for (n, role), file in files.items():
        if n in keep or not n:
            images[n, role] = out / "images" / file.name
            shutil.copy2(file, images[n, role])
    shutil.copy2(src / "CREDITS.md", out / "CREDITS.md")
    describe(out, profile, words, seconds, images)
    write(out / "plates.json", [dict(n=n, role=role, file=str(f.relative_to(out))) for
           (n, role), f in images.items()])


def prep_story(out):
    profile = load_profile(out / "look_profile.json")
    voice_file = out / "voice/source-report.json"
    voice = read(voice_file) if voice_file.exists() else prepare_voice(out / "voice", fps=FPS)
    files = paths(read(out / "image_plan.json"))
    return build_story(profile, files, voice)


def prep_doc(out):
    words, seconds = prepare_reading(out)
    plan, ledger, scene = prep_story(out)
    write(out / "Shot_Design.json", ledger)
    write(out / "timeline.json", plan)
    describe(out, scene["profile"], words, seconds, paths(read(out / "image_plan.json")), plan=plan, scene=scene)


def policy_sheet(out):
    """Keep editorial options beside the immutable Gate 1 evidence."""
    from caption_craft import default_budget
    from datetime import date
    write(out / "editorial_profile.json", dict(date=date.today().isoformat(),
        source="look_profile.json", copy_budget=read(out / "look_profile.json").get("copy_budget",default_budget()), sound_palette=[],
        approval="Preview only. No new sound has been approved for this creator."))


def tune(scene, shots):
    """Limit entrance acceleration at the actual print cadence and retain exact cue frames."""
    from dataclasses import replace
    clock = scene["cadence_clock"]
    events = list(clock.events)
    for item, note in zip(scene["shots"], shots):
        hero = item["layers"][1]
        entry = hero["_physical_motion"]
        if entry["preset"] in ("rise_snap", "heavy_drop"):
            entry["parameters"]["offset_y"] = 152 if entry["preset"] == "rise_snap" else -200
        if item["number"] == 25:
            entry["parameters"]["offset_y"] = -52
        events.append((note["cue_frame"], "word_light", "physical_layer", item["id"]+":hero"))
    scene["cadence_clock"] = replace(clock, events=tuple(events))


class PaperLight(_Edit):
    """A travelling reflection reveals the material of each prop on its spoken beat."""
    def __init__(self, scene, shots, variant):
        super().__init__(scene, (1920, 1080))
        self.shots, self.variant = shots, variant
        self.centres = {}
        self.fixed_labels = {}
        self.reflector = ImageOps.invert(Image.radial_gradient("L")).resize((720, 580))
        self.reflector = self.reflector.point(lambda p: round(40*(p/255)**2))

    def _planes(self, index):
        plate, cut, (x,y,tilt), label = super()._planes(index)
        if index == 24 and label:
            # Keep the dark completion stamp clear of its verb.
            text, (tx, ty) = label
            label = (text, (tx, max(75, ty-52)))
            cut = ImageOps.contain(cut,(940,650), Image.Resampling.LANCZOS)
            y = 710
        if index == 2:
            cut = ImageOps.contain(cut,(880,565), Image.Resampling.LANCZOS)
            y = 670
        if index == 34:
            # Isolate one dispatcher and the record, away from the customer silhouettes.
            w,h = cut.size
            detail = cut.crop((int(.37*w), int(.025*h), int(.63*w), int(.98*h)))
            cut = ImageOps.contain(detail, (480, 630), Image.Resampling.LANCZOS)
            y = 660
        if index < 3 and self.variant == 2:
            # Move only the glass and physical plate. Never magnify a locked line of type.
            self.fixed_labels[index] = label
            label = None
        self.centres[index] = x,y
        return plate, cut, (x,y,tilt), label

    def centre(self, index, frame):
        if index not in self.centres:
            self.planes(index)
        x,y = self.centres[index]
        shot = self.scene["shots"][index]
        a,b = shot["start_frame"], shot["end_frame"]
        frame = min(b-1, max(a, frame))
        dx,dy = motion.shake_offset(shot.get("camera",{}), frame)
        pose = motion.evaluate_motion(shot["layers"][1], frame)
        return x + dx + pose["x"], y + dy + pose["y"]

    def _world(self, index, frame):
        base = super()._world(index, frame)
        x, y = self.centre(index, frame)
        beat = self.shots[index]["cue_frame"]
        speed = self.profile["motion"]["speed"]
        delta = max(-1, min(1, (frame-beat)*speed/13))
        lum = self.reflector.point(lambda p: round(p*(1-.85*delta*delta)))
        base.paste(self.palette["ink"], (round(x-360+350*delta),round(y-290)), lum)
        if index < 3 and self.variant == 2:
            # A second negative swings the package towards the lens, then loses magnification.
            u = max(0, 1-abs(frame-beat)*speed/18)
            scale = 1+.22*(1-(1-u)**3)
            base = base.transform(self.size, Image.Transform.AFFINE,
                (1/scale, 0, x*(1-1/scale), 0, 1/scale, y*(1-1/scale)), Image.Resampling.BILINEAR)
            shot = self.scene["shots"][index]
            label = self.fixed_labels.get(index)
            if label and shot["copy_start"] <= frame < shot["copy_end"]:
                base.paste(*label,label[0])
        return base

    def sample(self, frame):
        for i,s in enumerate(self.shots):
            if s["start_frame"] == frame+6:
                self.planes(i)
        return self.exposure(self.clock.source_frame(frame))


def chart_doc(out, edit):
    from demo_art import STAGING
    from compositor.profile_skin import motion_progress
    chart = defaultdict(list)
    types = [dict(role="body", px=34, text="Aster Relay / Fictional story")]
    for i, s in enumerate(edit.shots):
        a,b = s["start_frame"], s["end_frame"]
        scene = edit.scene["shots"][i]
        if s["title"]:
            point, limit = (282,1660) if scene["behind"] else ((250,1580) if i+1 in {6,7,29,41,50} else (180,820))
            role = "numerals" if s["title"].isnumeric() else "display"
            font = ImageFont.truetype(edit.fonts[role], point)
            px = math.floor(min(point, point*limit/font.getlength(s["title"])))
            types.append(dict(role="key", px=px, text=s["title"], shot=s["id"]))
        for frame in range(a,b):
            t = edit.clock.source_frame(frame)
            if t >= scene["layers"][1]["_physical_motion"]["start_frame"]:
                x,y = edit.centre(i,t)
                chart[s["id"]+"/hero"].append([frame,round(x,2),round(y,2)])
            dx,dy = motion.shake_offset(scene.get("camera",{}), t)
            drift = motion_progress((t-a)/(b-a),edit.profile["motion"])
            vx,vy = STAGING[i]["context_entry"][:2] if i != 7 else (-76,16)
            bx,by = scene["placement"][5:7]
            chart[s["id"]+"/backdrop"].append([frame, round(bx-vx*.5*(1-drift)+dx,2), round(by-vy*.5*(1-drift)+dy,2)])
            node = _node(t,edit.scene["total_frames"])
            chart["waybill"].append([frame, round(node["x"]*1920),round(node["y"]*1080)])
    write(out / "tracks.json", chart)
    write(out / "type.json", types)


def encode_clip(file, frames, size, sample, source=lambda t:t):
    """Encode independent closed GOPs so joining a new opening never requantizes the body."""
    w,h = size
    command = ["ffmpeg", "-loglevel","error","-nostdin","-y","-f","rawvideo","-pixel_format","rgb24",
               "-video_size", f"{w}x{h}", "-framerate", str(FPS), "-i","pipe:0", "-an",
               "-c:v","libx264","-threads","2","-preset","veryfast","-crf","16",
               "-pix_fmt","yuv420p","-vf","scale=out_color_matrix=bt709",
               "-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
               "-flags","+cgop","-bf","0","-video_track_timescale",str(FPS*512),str(file)]
    previous = None
    with subprocess.Popen(command, stdin=subprocess.PIPE) as pipe:
        try:
            for frame in frames:
                key = source(frame)
                if key != previous:
                    image = sample(frame)
                    if image.mode != "RGB" or image.size != size:
                        raise ValueError("Every sampled exposure must have native RGB dimensions")
                    pixels = image.tobytes()
                    previous = key
                pipe.stdin.write(pixels)
                if not frame % 100:
                    print(file.name, frame, flush=True)
        finally:
            pipe.stdin.close()
        if pipe.wait():
            raise RuntimeError("Encoding failed")


def versions(out, split, total, count, size, make_variant, *, selected=1):
    folder = out / "hooks"
    folder.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        first, clock = make_variant(1)
        encode_clip(stage / "body.mp4", range(split,total), size, first, clock)
        for version in range(1,count+1):
            get, source = make_variant(version) if version != 1 else (first, clock)
            encode_clip(stage / "start.mp4", range(split), size, get, source)
            playlist = stage / "edit.txt"
            playlist.write_text(f"file 'start.mp4'\nduration {split/FPS:.12f}\nfile 'body.mp4'\n",encoding="ascii")
            ffmpeg("-f","concat","-safe","1","-i",playlist,"-c","copy","-movflags","+faststart",
                   folder / f"{version:02d}.mp4")
    shutil.copyfile(folder / f"{selected:02d}.mp4",out / "film_silent.mp4")
    write(out / "splice.json",dict(selected=selected, versions=count, split_frame=split,
          total_frames=total, fps=FPS, method="Closed GOP head and shared stream-copy body"))


def doc_render(out):
    check_evidence(out, "gate1")
    plan,ledger,scene = prep_story(out)
    shots = read(out / "shots.json")
    tune(scene,shots)
    edit = PaperLight(scene,shots,1)
    chart_doc(out,edit)
    if not (out / "gate2").exists():
        proof.gate2(out,plan,scene,render=lambda _,f,size:edit.sample(f))
    check_evidence(out,"gate2")
    if read(out / "gate2/scene.json") != json.loads(json.dumps(proof.ledger(plan,scene))):
        raise ValueError("The film changed after preflight")
    def variant(i):
        screen = edit if i == 1 else PaperLight(scene, shots, i)
        return screen.sample, screen.clock.source_frame
    versions(out,shots[3]["start_frame"],plan["total_frames"],2,(1920,1080),variant)


# Alternating caption positions keep finished thoughts readable across quick cuts.
CAPTIONS = """== S01
@top Aster Relay / *counted*
== S02
@bottom a *late* parcel
@top as a *success.*
== S03
@bottom The *dashboard* / only asked
== S04
@top if the parcel / *arrived.*
== S05
@bottom Heavy rain / *closed* the bridge.
== S06
@top Parcels *piled* up.
== S07
@bottom The dashboard / stayed *green.*
== S08
@top A dispatcher
@bottom lined up / *two* sheets.
== S09
@top Twelve districts
== S10
@bottom shared *one* / crossing.
== S11
@top Aster added / a *second* route
== S12
@bottom and *paid* / the refunds.
== S13
@top Send this to / the friend
@bottom who tracks / *deliveries.*
"""


def clamp(x):
    return min(1.,max(0.,x))


class Pocket:
    """An upright tabletop. Three physical planes revolve around a tracked parcel."""
    def __init__(self, out, variant):
        from word_clock import WordClock
        from compositor.cadence import Cadence
        from compositor.profile_skin import motion_progress
        from collage_story import _prepare_finish
        from caption_craft import parse, schedule, paint, default_budget
        self.out = out
        self.profile = profile = load_profile(out / "look_profile.json")
        self.profile.setdefault("copy_budget", default_budget())
        self.speed = profile["motion"]["speed"]
        self.curve = lambda u: motion_progress(clamp(u),profile["motion"])
        self.palette = p = profile["palette"]
        self.fonts = profile["_runtime"]["fonts"]
        self.shots = read(out / "shots.json")
        self.total = self.shots[-1]["end_frame"]
        self.variant = variant
        self.clock = WordClock(read(out / "words.json"), FPS)
        self.blocks = parse(CAPTIONS)
        self.subtitles = schedule(self.blocks, read(out / "words.json"), FPS, "shorts", total_frames=self.total)
        self.paint = paint
        events = []
        for w in range(len(self.clock.rows)):
            for f in [self.clock.reveal(w),self.clock.cue(w),self.clock.cue(w)+5]:
                if 0 <= f < self.total:
                    events.append((f,"caption_word","physical_layer",f"word-{w}"))
        self.cadence = Cadence(profile["cadence"],profile["cadence_phase"],FPS,self.total,
            tuple(s["start_frame"] for s in self.shots),tuple(events))
        self.size = 1080,1920
        self.finish = _prepare_finish(profile,self.size)
        with Image.open(out / "images/s00-backdrop.png") as source:
            from compositor.collage_looks import apply_preset_material
            stock = apply_preset_material(source,profile,layer={"role":"background"},frame=0,seed=61027)
            self.page = stock.transpose(Image.Transpose.ROTATE_90).convert("RGB")
        self.ink = self.plate(25,"hero",362,314)
        self.object = lru_cache(6)(self.object)
        self.layout = lru_cache(1)(self.layout)

    def plate(self, n, role, w, h, *, angle=0, darken=1.):
        with Image.open(self.out / "images" / f"s{n:02d}-{role}.png") as source:
            image = source.convert("RGBA")
            if n == 35 and role == "hero":
                from PIL import ImageChops
                mask = Image.new("L",image.size)
                ImageDraw.Draw(mask).polygon([(316,272),(453,272),(453,388),(509,449),
                       (501,525),(458,585),(458,741),(285,741),(285,692),(310,676),
                       (311,563),(283,526),(293,461),(312,419),(353,403)], fill=255)
                image.putalpha(ImageChops.multiply(mask,image.getchannel("A")))
            image = image.crop(image.getbbox())
        image = ImageOps.contain(image,(w,h),Image.Resampling.LANCZOS)
        if n==25 and role=="hero":
            image=ImageOps.expand(image,8,fill=(0,0,0,0))
            outline=Image.new("RGBA",image.size,self.palette["paper"])
            outline.putalpha(image.getchannel("A").filter(ImageFilter.MaxFilter(7)))
            outline.alpha_composite(image)
            image=outline
        if angle:
            image = image.rotate(angle,Image.Resampling.BICUBIC,expand=True)
        if darken < 1:
            image.putalpha(image.getchannel("A").point(lambda a: round(a*darken)))
        return image

    def object(self,i):
        s=self.shots[i]
        n=s["source_shot"]
        hero=self.plate(n,"hero",850,625)
        border=26
        front=Image.new("RGBA",(hero.width+border*2,hero.height+border*2))
        shade=Image.new("RGBA",hero.size,self.palette["base"])
        shade.putalpha(hero.getchannel("A").filter(ImageFilter.GaussianBlur(14)))
        front.alpha_composite(shade,(border+11,border+18))
        front.alpha_composite(hero,(border,border))
        behind=self.plate(n,"context",1170,730,angle=(-1)**i*7,darken=.68)
        return front,behind

    def position(self,i,f):
        s=self.shots[i]
        f=min(s["end_frame"]-1,max(s["start_frame"],f))
        a,b,c=s["start_frame"],s["end_frame"],s["cue_frame"]
        u=(f-a)/(b-a)
        side=1 if i%2 else -1
        push=1-self.curve((f-a)/max(9,c-a))
        x=500+side*(120*push-55*u)
        y=870+56*math.sin(math.pi*u)+25*side
        if i==1:
            # The entire stamp reaches its stop on "success".
            travel=clamp((f-c+12)/12)
            y=650+288*travel**3-22*math.sin(math.pi*clamp((f-c)/6))
            x=512+80*push
        return x,y,540-side*(80-110*u),910+90*(1-u)

    def hook_prop(self,im,f,x,y):
        """Animate a parcel stamp, clock, ticket, backlog or open ledger in the same place."""
        n=self.variant
        u=clamp(f/self.shots[0]["cue_frame"])
        x,y=round(x),round(y)
        if n==1:
            _at(im,self.ink,x+66,y-323+170*math.sin(math.pi*u)**2)
        elif n==2:
            wheel=self.plate(32,"context",400,400,angle=18-155*u)
            _at(im,wheel,x+210*math.cos(u*math.pi),y-249)
        elif n==3:
            folio=self.plate(32,"hero",410,max(55,round(420*(1-u*.85))),angle=25*(1-u))
            _at(im,folio,x,y-255+155*u)
        elif n==4:
            cases=self.plate(22,"hero",520,418,angle=-7)
            _at(im,cases,x-75,y-120-145*self.curve(u))
        elif n==5:
            page=self.plate(35,"context",630,490)
            w,h=page.size
            for shift in (-1,1):
                left=w//2 if shift>0 else 0
                leaf=page.crop((left,0,left+w//2,h))
                _at(im,leaf,x+shift*(w*.25+215*(1-u)),y-55)

    def layout(self,i,f):
        left,top = round(32+26*math.sin(f/100)), round(69+54*math.cos(f/61))
        im=self.page.crop((left,top,left+1080,top+1920))
        front,behind=self.object(i)
        s=self.shots[i]
        x,y,cx,cy=self.position(i,f)
        _at(im,behind,cx,cy)
        c=s["cue_frame"]
        distance=(f-c)*self.speed
        weight=math.exp(-.5*(distance/9)**2)
        scale=1+self.profile["motion"]["overshoot"]*weight
        if i==0:
            scale*=.88
        prop=front.resize((round(front.width*scale),round(front.height*scale)),Image.Resampling.BILINEAR)
        t=(f-s["start_frame"])/(s["end_frame"]-s["start_frame"])
        rotation=((-1)**i*5*(1-t)+4*weight) if i!=1 else 10*(1-clamp((f-c+12)/12))
        prop=prop.rotate(rotation,Image.Resampling.BILINEAR,expand=True)
        # A worn metal gleam runs over the moving silhouette as the word starts.
        stripe=Image.new("L",prop.size)
        z=round(prop.width*(.5+distance/26))
        d=ImageDraw.Draw(stripe)
        d.polygon([(z-60,0),(z+52,0),(z+192,prop.height),(z+66,prop.height)],fill=74)
        from PIL import ImageChops
        light=ImageChops.multiply(stripe.filter(ImageFilter.GaussianBlur(27)),prop.getchannel("A"))
        colour=Image.new("RGBA",prop.size,self.palette["ink"])
        prop.paste(colour,mask=light)
        _at(im,prop,x,y)
        if i==0:
            self.hook_prop(im,f,x,y)
        if i==4:
            # Light caught in the rain travels diagonally over the blocked bridge.
            pen=ImageDraw.Draw(im,"RGBA")
            from PIL import ImageColor
            ink=ImageColor.getrgb(self.palette["ink"])+(110,)
            for j in range(119):
                rx=(47*j-6*f)%1080
                ry=480+((129*j+11*f)%762)
                pen.line((rx,ry,rx-8,ry+16),ink,2)
        return im

    def sample(self,f):
        from bisect import bisect_right
        ix=bisect_right(self.cadence.cuts,f)-1
        if ix+1<len(self.shots) and f+6>=self.cadence.cuts[ix+1]:
            self.object(ix+1)
        a=self.shots[ix]["start_frame"]
        im=self.layout(ix,f).copy()
        if ix and f-a<5:
            prior=self.layout(ix-1,a-1)
            im=Image.blend(prior,im,self.curve((f-a+1)/5))
        p=self.palette
        pen=ImageDraw.Draw(im)
        x=round(126+814*f/self.total)
        pen.line((126,1550,940,1550),p["paper_ink"] if p["paper_ink"]!=p["base"] else p["paper"],4)
        pen.line((126,1550,x,1550),p["primary_accent"],5)
        pen.ellipse((x-11,1539,x+11,1561),p["primary_accent"])
        _ink(im,"ASTER RELAY   /   FICTIONAL STORY",self.fonts["text"],34,(126,151),p["ink"],778,None,"lm")
        im=self.paint(im,self.subtitles,f,self.profile,self.out,"shorts")
        return self.finish(im.convert("RGB"),f)

    def chart(self):
        tracks=defaultdict(list)
        for i,s in enumerate(self.shots):
            for frame in range(s["start_frame"],s["end_frame"]):
                f=self.cadence.source_frame(frame)
                x,y,cx,cy=self.position(i,f)
                for obj,px,py in (("hero",x,y),("context",cx,cy)):
                    tracks[s["id"]+"/"+obj].append([frame,round(px,2),round(py,2)])
                if not i:
                    u=clamp(f/s["cue_frame"])
                    tracks["S01/stamp"].append([frame,round(x)+66,round(y)-323+170*math.sin(math.pi*u)**2])
                tracks["waybill"].append([frame,round(126+814*f/self.total),1550])
        write(self.out / "tracks.json",tracks)
        write(self.out / "blocks.json",self.blocks)
        write(self.out / "caption_schedule.json",self.subtitles)
        write(self.out / "type.json",[dict(role="body",px=34,text="Aster Relay / Fictional story"),
            *[dict(role="caption",px=64,text=b["text"]) for b in self.blocks]])


def short_render(out):
    (out / "captions.txt").write_text(CAPTIONS,encoding="utf8")
    write(out / "caption_fixes.json",[])
    screen=Pocket(out,1)
    screen.chart()
    def variant(i):
        view=screen if i==1 else Pocket(out,i)
        return view.sample,view.cadence.source_frame
    versions(out,screen.shots[2]["start_frame"],screen.total,5,screen.size,variant)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_heads(out):
    """Require unique openings and identical compressed pictures after the split."""
    description = read(out / "splice.json")
    split = description["split_frame"]
    prefixes = set()
    body = None
    checks = []
    for index in range(1,description["versions"]+1):
        path = out / "hooks" / f"{index:02d}.mp4"
        hashes = subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",str(path),
            "-map","0:v:0","-c:v","copy","-f","framehash","-hash","sha256","pipe:1"], text=True)
        rows = [row for row in hashes.splitlines() if row and not row.startswith("#")]
        if len(rows) != description["total_frames"]:
            raise ValueError("Wrong hook duration")
        def fingerprint(lines):
            return hashlib.sha256("\n".join(lines).encode("ascii")).hexdigest()
        head = fingerprint(rows[:split])
        tail = fingerprint(rows[split:])
        if head in prefixes or (body is not None and tail != body):
            raise ValueError("Duplicated hook or altered body packets")
        prefixes.add(head)
        body = tail
        checks.append(dict(variant=index,opening_packet_sequence=head,body_packet_sequence=tail))
    selected = out / "hooks" / f'{description["selected"]:02d}.mp4'
    if sha256(out / "film_silent.mp4") != sha256(selected):
        raise ValueError("The selected picture differs from its reviewed variant")
    write(out / "hook_verification.json",dict(**description,checks=checks,
          scope="SHA-256 of ordered video packets including timing. Audio is verified separately."))


def compare_openings(out):
    """Pull matching frames from the encoded variants, with phone-size crops for the vertical."""
    from motion_qa import read_still
    profile = load_profile(out / "look_profile.json")
    p = profile["palette"]
    portrait = out.name == "Shorts"
    board = read(out / "splice.json")
    marks = (3,16,28,76) if portrait else (11,41,59,105)
    w,h = (270,480) if portrait else (448,252)
    width = 4*w+100
    gap = h+76
    paper = Image.new("RGB",(width,90+board["versions"]*gap),p["base"])
    draw = ImageDraw.Draw(paper)
    display = ImageFont.truetype(profile["_runtime"]["fonts"]["display"],44)
    small = ImageFont.truetype(profile["_runtime"]["fonts"]["text"],24)
    draw.text((24,12),out.name+"   /   ASTER RELAY",p["ink"],font=display)
    names = (["Count the parcel","Swing the clock","Fold the receipt","Stack the backlog","Close the ledger"]
        if portrait else ["Follow the parcel","Magnify the evidence"])
    for i,name in enumerate(names,1):
        path = out / "hooks" / f"{i:02d}.mp4"
        y = 76+(i-1)*gap
        text = f"{i:02d}  {name}" + ("     /     selected" if i==board["selected"] else "")
        draw.text((24,y),text,p["primary_accent"] if i==board["selected"] else p["ink"],font=small)
        for j,f in enumerate(marks):
            im = read_still(path,f)
            paper.paste(im.resize((w,h),Image.Resampling.LANCZOS),(24+j*(w+16),y+40))
    paper.save(out / "hook_comparison.jpg",quality=92,subsampling=0)


def install_fixture(out, source):
    """Reuse just the short's measured nonhuman narration on a host without Flite."""
    if not source:
        return
    target = out / "fixture"
    if target.exists():
        raise FileExistsError(target)
    files = {"narration.flac":"0a7e0304fe6ab433fc6d0fed7399c3afcff04b26c09888d7f1540fb3b2c62453",
             "timing.json":"d22cd16265222365cecab3e9c0855173f69850705a8af7f20db4073069b37e0d"}
    for name,expected in files.items():
        if sha256(source/name) != expected:
            raise ValueError("Use the original delivery's measured short narration and word map")
    target.mkdir(parents=True)
    for name in files:
        shutil.copy2(source/name,target/name)


def validate_copy(out):
    from caption_craft import inventory
    profile = load_profile(out / "look_profile.json")
    profile.setdefault("copy_budget",read(out / "editorial_profile.json")["copy_budget"])
    rows = []
    for entry in read(out / "type.json"):
        caption = entry["role"]=="caption"
        headline = entry["role"]=="key"
        font = "numerals" if entry["text"].isnumeric() else "display" if headline else "text"
        rows.append(dict(kind="caption" if caption else "title" if headline else "label",
            font=font, text=entry["text"], px=entry["px"],
            width=756 if caption else 1660 if headline else 778 if out.name=="Shorts" else 960))
    write(out / "copy_measurements.json",inventory(rows,profile,out))


def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("prepare","render","review"))
    parser.add_argument("root",type=Path)
    parser.add_argument("--edition",choices=("Northvale","Voltcrate","Shorts","all"),default="all")
    parser.add_argument("--short-fixture",type=Path,help="Measured fixture directory from the companion short")
    args=parser.parse_args()
    base=args.root.resolve()
    names=("Northvale","Voltcrate","Shorts") if args.edition=="all" else (args.edition,)
    for name in names:
        out=base/name
        doc=name!="Shorts"
        if args.stage=="prepare":
            if (out / "film_silent.mp4").exists():
                raise FileExistsError("Use a fresh production directory")
            if doc:
                prepare_art(out)
                prep_doc(out)
            else:
                install_fixture(out,args.short_fixture)
                prep_short(out)
            policy_sheet(out)
        elif args.stage=="render":
            from craft_editor import before_render
            before_render(out)
            if (out / "film_silent.mp4").exists():
                raise FileExistsError("Retain the previous edit in its own version")
            if doc:
                doc_render(out)
            else:
                short_render(out)
            validate_copy(out)
            verify_heads(out)
            compare_openings(out)
        else:
            verify_heads(out)
            validate_copy(out)
            if doc:
                check_evidence(out,"gate1")
                check_evidence(out,"gate2")
                plan,_,scene = prep_story(out)
                tune(scene,read(out / "shots.json"))
                if not (out / "gate3").exists():
                    proof.gate3(out,plan,scene)
                check_evidence(out,"gate3")


if __name__=="__main__":
    run()
