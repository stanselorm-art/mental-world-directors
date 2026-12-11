"""A pocket radio explains a pause. The schematic transcript labels pitched test bursts."""
from fractions import Fraction
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess as sp
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageColor

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"skills/direct-mental-world-motion/scripts"))
from build_look_profile import build_profile
from plan_timing import equation_values
from presenter import edit, graphics, verify
from presenter.lint_overlays import write_plan
from presenter.media import FF, RATE, audio, frames, index_clip, meter, save, wav

FPS, W, H = 30, 1280, 720
LINES = ["Hear the gap", "between two notes", "The pause matters",
         "Keep the breath", "Trim empty space", "Try it yourself"]
LANDMARKS = [(967,135),(967,295),(967,422),(967,505)]


def profile(out):
    catalog = ROOT/"assets/fonts"
    records = json.loads((catalog/"collage-catalog.json").read_text(encoding="utf8"))["fonts"]
    brand = {"schema":"documentary-brand-kit/1","name":"Interval Radio","fictional":True,
        "archetypes":["Hero"], "worlds":["Sci-Fi"],
        "palette":{"base":"#10262D","ink":"#FFF5D6","primary_accent":"#FF8655",
                   "secondary_accent":"#79DED3","warning":"#F0C652","paper":"#FFF5D6",
                   "paper_ink":"#10262D","accent_ink":"#10262D"},"fonts":{}}
    for role,id_ in [("display","barlow-condensed-bold"),("text","dm-mono-regular"),
                     ("numerals","dm-mono-regular")]:
        record = dict(records[id_])
        for key in ("path","license_path"):
            shutil.copyfile(catalog/record[key],out/Path(record[key]).name)
            record[key] = Path(record[key]).name
        brand["fonts"][role] = record
    save(out/"kit.json",brand)
    build_profile(kit=out/"kit.json",output=out/"look_profile.json")
    return json.loads((out/"look_profile.json").read_text(encoding="utf8"))


def fixture():
    samples = np.random.default_rng(14).normal(0,.00025,(56*6)*RATE//FPS)
    words, clips = [], []
    for i,line in enumerate(LINES):
        start = i*56
        clips.append(dict(id=f"T{i+1}",sentence=line,start=max(0,start-4)/FPS,end=(start+42)/FPS,
                          role="hook" if i<2 else "body" if i<5 else "close"))
        for j,(a,b) in enumerate([(0,9),(10,20),(21,36)]):
            first,last = (a+start)*RATE//FPS,(b+start)*RATE//FPS
            x = np.arange(last-first)/RATE
            f = [220,277.18,329.63,440,369.99,293.66][i] * [1,1.25,1.5][j]
            envelope = np.minimum(np.minimum(x,x[-1]-x)*95,1.) * np.exp(-2*x)
            samples[first:last] += .24*envelope*(np.sin(2*np.pi*f*x)+.19*np.sin(4*np.pi*f*x))
            words.append(dict(word=line.split()[j],start=(start+a)/FPS,end=(start+b)/FPS))
    return samples,words,clips


class Radio:
    def __init__(self, out, look):
        self.out, self.look = out, look
        self.p = look["palette"]
        self.fonts = {}
        self.background = self.stage()

    def font(self, size, role="display"):
        if (size,role) not in self.fonts:
            self.fonts[size,role] = ImageFont.truetype(
                str(self.out/self.look["fonts"][role]["path"]),size)
        return self.fonts[size,role]

    def stage(self):
        c = self.p
        im = Image.new("RGB",(W,H),c["base"])
        d = ImageDraw.Draw(im,"RGBA")
        for r in range(503,120,-14):
            d.arc((967-r,324-r,967+r,324+r), -153, 157, c["secondary_accent"]+"34",1)
        for x in range(65,1200,19):
            d.line((x,72,x,72+(24 if (x-65)%95==0 else 10)), c["ink"]+"7D",2)
        d.text((65,47),"INTERVAL RADIO     /     TEST TRANSMISSION",font=self.font(21,"text"),
               fill=c["ink"],anchor="ls")
        d.ellipse((1086,24,1102,40),c["primary_accent"])
        d.text((1210,42),"TONE",font=self.font(23,"text"),fill=c["secondary_accent"],anchor="rs")
        # Radio shell, skids, porcelain tuning screws, speaker grille and iris knobs.
        d.rounded_rectangle((772,458,1162,819),118,c["secondary_accent"])
        d.rounded_rectangle((787,468,1147,812),108,c["base"])
        d.rounded_rectangle((847,426,1087,565),55,c["primary_accent"])
        for k in range(4):
            d.line((868,517+10*k,1066,517+10*k), c["base"],3)
        d.rounded_rectangle((700,222,1234,418),65,c["primary_accent"])
        d.rounded_rectangle((734,135,1200,505),89,c["paper"])
        d.rounded_rectangle((743,145,1191,496),81,outline=c["base"],width=3)
        d.rounded_rectangle((763,168,1171,472),63,c["base"])
        for x in [871,1063]:
            for r,col in [(86,"secondary_accent"),(82,"base"),(70,"paper"),(45,"base"),(26,"primary_accent")]:
                d.ellipse((x-r,295-r,x+r,295+r),c[col])
            d.ellipse((x-20,267,x+1,288),c["ink"])
            for n in range(24):
                th = n*np.pi/12
                d.line([(x+r*math.cos(th),295+r*math.sin(th)) for r in (73,79)],c["ink"],2)
        for x in (781,1153):
            for y in (189,451):
                d.ellipse((x-8,y-8,x+8,y+8), c["primary_accent"])
                d.line((x-4,y-4,x+4,y+4),c["base"],2)
        d.rounded_rectangle((823,590,1111,689),25,c["paper"])
        for x in range(845,1094,9):
            d.line((x,606,x,673),c["base"],4)
        d.text((65,666),"SYNTHETIC PICTURE   /   NO SPEECH",font=self.font(20,"text"),fill=c["secondary_accent"])
        return im

    def source_frame(self, i, level):
        im = self.background.copy()
        d = ImageDraw.Draw(im)
        for j in range(-11,12):
            v = round(3+level*23*(.6+.4*math.sin(1.8*j+i*.35)))
            x = 967+11*j
            d.rounded_rectangle((x-3,422-v,x+3,422+v),3,self.p["primary_accent"])
        return im

    def bridge(self, image, i, phase):
        # Carry the energy peaks through the wipe before the new words land.
        d = ImageDraw.Draw(image)
        rise = phase if i < self.hook["punch"] else 1-phase
        for n in range(43):
            amp = abs(math.sin((n/42)*2*np.pi))**1.7
            height = round((.6+.4*math.sin(n*.78-i*.43))*amp*52)
            x = round(68+12*n+rise*(316+6*(n-21)))
            y = round(545-rise*39)
            d.line((x,y-height,x,y+height),self.p["secondary_accent"],6)

    def layer(self, image, row, i, phase):
        d = ImageDraw.Draw(image)
        c = self.p
        local = i-row["start"]
        if row["job"]=="proof":
            d.text((640,326),row["label"].upper(),font=self.font(171),fill=c["ink"],anchor="mm")
            if local >= row["beat"]-row["start"]:
                # Opposed waveform fronts contract to expose the actual silence between bursts.
                duration = int(FPS*self.look["motion"]["transition_seconds"])
                travel = min(1,(local-row["beat"]+row["start"]+1)/duration)
                delta = round((1-(1-travel)**3)*66)
                for j in range(-36,37):
                    x = 640+13*j
                    if abs(x-640) <= delta:
                        continue
                    h = round(46*abs(math.sin(j*.21))**.5*(.75+.25*math.sin(j+local*.27)))
                    d.line((x,506-h,x,506+h), c["secondary_accent"],6)
                for x in (633-delta,647+delta):
                    d.line((x,436,x,576),c["primary_accent"],3)
        else:
            x,y = 68,self.hook["geometry"]["title_line"]
            if i < self.hook["title_end"]:
                for k,text in enumerate(self.hook["title"].splitlines()):
                    d.text((x,y+(k-.5)*122),text,self.p["ink"] if not k else c["primary_accent"],
                           self.font(138),anchor="lm")
            elif row["job"]=="cta":
                d.text((x,y),row["label"].upper(),c["ink"],self.font(92),anchor="lm")
            elif row["job"]=="teaching":
                d.text((x,y),row["label"].upper(),c["primary_accent"],self.font(83),anchor="lm")
            if row["job"] != "cta":
                for n in range(43):
                    u = n/42
                    amp = max(.05,abs(math.sin(u*2*np.pi))**1.7)
                    h = round((.6+.4*math.sin(n*.78-i*.43))*amp*52)
                    d.line((x+12*n,545-h,x+12*n,545+h), c["secondary_accent"],6)


def source_movie(path, rig, samples):
    wav(path.parent/"tones.wav",samples)
    args = FF + ["-f","rawvideo","-s",f"{W}x{H}","-r",str(FPS),"-pix_fmt","rgb24","-i","-",
        "-i",str(path.parent/"tones.wav"),"-c:a","pcm_s16le","-c:v","libx264","-pix_fmt","yuv420p",
        "-threads","2","-preset","veryfast","-crf","10",str(path)]
    with sp.Popen(args,stdin=sp.PIPE) as p:
        for i, block in enumerate(samples.reshape(-1,RATE//FPS)):
            p.stdin.write(rig.source_frame(i,min(1,block.std()*7)).tobytes())
        p.stdin.close()
        if p.wait():
            raise RuntimeError("Test clip encoding failed")


def build(out):
    out = Path(out).resolve()
    out.mkdir(parents=True,exist_ok=True)
    rig = Radio(out,profile(out))
    src = out/"radio.mkv"
    samples,words,clips = fixture()
    save(out/"recording.json",dict(words=words,clips=clips))
    source_movie(src,rig,samples)
    info = index_clip(src,out/"bin",words,"An illustrated tabletop radio responds to six groups of three tones.")
    curve = np.load(out/"bin"/info["sha256"]/"levels.npy")
    save(out/"retakes.json",edit.select_takes(clips))
    flags = save(out/"flags.json", edit.scan(audio(src),words,out/"flags"))
    if flags:
        raise ValueError("Unexpected sound outside the tone sequence")
    for name in edit.PRESETS:
        timeline = save(out/f"{name}.json",edit.plan(curve,words,clips,FPS,name))
        edit.render(src,timeline,out/f"{name}.mp4")
    t = json.loads((out/"natural.json").read_text(encoding="utf8"))
    end = t["edits"][-1]["stop"]
    count = save(out/"timing.json",equation_values(Fraction(end,FPS)))
    if len(t["edits"]) != count["rounded_shots"]:
        raise ValueError("Replan this fixture using its measured duration")
    master = out/"natural.mp4"
    geom = verify.measure(master,out,points=LANDMARKS,palette=rig.p,font=out/rig.look["fonts"]["text"]["path"])
    result = verify.verify(src,master,t,geom,words[-1]["end"],out,open_reference=rig.background)
    print(json.dumps(result,indent=2),flush=True)
    if not result["pass"]:
        raise ValueError("Inspect verify-cut.json")
    labels = [dict(word=w["word"],start=edit.shift(round(w["start"]*FPS),t),
                   end=edit.shift(round(w["end"]*FPS),t,end=True)) for w in words]
    hook = rig.hook = dict(title="HEAR\nTHE GAP",stack=" ".join(LINES[:2]).split(),
        first_object="Speaker grille and two tuning dials",object_frame=0,title_end=labels[5]["start"],
        punch=labels[6]["start"],geometry=geom)
    graphics.lock_hook(out/"hook.json",hook,geom,rig.font(138),FPS)
    rows = []
    for a,b,label,name,mode,job,turn,action in [
            (0,5,"Hear the gap","Twin waveform","presenter","naming","Invite listening",
             "A second trace answers the first on two."),
            (6,8,"The pause","Silent centre","visual","proof","Isolate the gap",
             "Separate the traces on pause and hold the empty centre."),
            (9,11,"Keep the breath","Breathing trace","presenter","teaching","Restore the source",
             "Rejoin the two halves on keep."),
            (12,14,"Trim empty space","Air between pulses","presenter","teaching","Make an edit",
             "Change the label on trim and sustain both pulses."),
            (15,17,"Try it yourself","Radio with invitation","presenter","cta","Let the viewer try",
             "Clear both traces on try.")]:
        first, last = labels[a],labels[b]
        beat = a+1 if a==6 else a
        rows.append(dict(first=a,last=b,first_word=first["word"],last_word=last["word"],
            first_frame=first["start"],last_frame=last["end"],start=first["start"],
            end=end if job=="cta" else last["end"],beat_word=beat,beat=labels[beat]["start"],
            label=label,object=name,mode=mode,job=job,turn=turn,mechanism=action,
            claim="drawn",media="illustration",clock="beats" if a else "run",evidence="no search needed",
            sound="Original test tones only",approved="Authored synthetic fixture, no client decision"))
    write_plan(out/"visual-plan.md",rows)
    timing = save(out/"overlay-clock.json",dict(words=labels,fps=FPS,length=end,layout="wide",
                                               cta_from=labels[15]["start"]))
    final = graphics.compose(master,out,geom,out/"visual-plan.md",timing,rig.look,rig.layer,bridge=rig.bridge)
    report = save(out/"untouched.json",graphics.untouched(master,out/"graphics.mkv",final))
    print(report, flush=True)
    if not report["pass"]:
        raise ValueError("Check uncovered pixels")
    save(out/"encoded-audio.json",meter(final))
    graphics.package_hook(final,hook,out/"hook")
    for i,img in frames(final,[0,30,hook["punch"],hook["punch"]+26,end-15]).items():
        img.save(out/f"frame-{i:03}.png")
    (out/"CREDITS.md").write_text("# Interval Radio\n\nOriginal drawn radio and mathematical tone bursts. "
        "Every word in the timing file labels a test burst. No person, recording of speech, external effect "
        "or music is used. The natural cut is a technical comparison choice. No speaker preference is recorded."
        "\n\nType uses the existing Barlow Condensed and DM Mono faces. See the adjacent OFL notices.\n",
        encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    build(parser.parse_args().output)
