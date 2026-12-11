"""Make local Aster Relay listening previews and a voice-only control."""
from pathlib import Path
import sys
import json
import subprocess
import tempfile
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'skills/direct-mental-world-motion/scripts'))
from sfx_kit import event_bus,presence,voice_chain,write_pair
from word_clock import WordClock

RATE=48000


def run(*args):
    return subprocess.run(['ffmpeg','-nostdin','-hide_banner','-nostats','-threads','2',*map(str,args)],
                          capture_output=True,check=True)


def metered(source,af=''):
    log=run('-i',source,'-vn','-af',af+'loudnorm=I=-14:TP=-2:LRA=11:print_format=json','-f','null','-')
    return json.loads(log.stderr[log.stderr.rfind(b'{'):log.stderr.rfind(b'}')+1])


def master(source,destination):
    m=metered(source)
    chain=('loudnorm=I=-14:TP=-2:LRA=11:linear=true:'
           f'measured_I={m["input_i"]}:measured_TP={m["input_tp"]}:measured_LRA={m["input_lra"]}:'
           f'measured_thresh={m["input_thresh"]}:offset={m["target_offset"]}')
    run('-i',source,'-af',chain,'-ar','48000','-ac','2','-c:a','aac','-b:a','192k','-y',destination)


def underscore(sound,voice):
    """Soft four-note local motif with a speech-controlled envelope."""
    beat=60/sound['bpm']
    step=round(2*beat*RATE)
    notes=sound['sting_notes']
    bed=np.zeros_like(voice)
    t=np.arange(step*2)/RATE
    for i,a in enumerate(range(0,len(bed),step)):
        f=164.81*2**(notes[i%len(notes)]/12)
        phase=2*np.pi*f*t
        synth=np.sin(phase)+(.24 if sound['timbre']=='organic' else .42)*np.sin(2*phase)
        synth*=np.minimum(1,t/.03)*np.exp(-t/beat)*np.minimum(1,(t[-1]-t)/.1)
        bed[a:a+len(t)]+=synth[:len(bed)-a]
    levels=np.max(abs(np.pad(voice,(0,-len(voice)%2400)).reshape(-1,2400)),axis=1)
    envelope=np.interp(np.arange(len(voice))/2400,np.arange(len(levels)),np.clip(1-levels*4,.24,1))
    bed[-RATE:]*=np.linspace(1,0,RATE)
    return .022*bed*envelope


def mix(root):
    def read(name):
        return json.loads((root/name).read_text(encoding='utf8'))
    short=root.name=='Shorts'
    profile=read('look_profile.json')
    words=read('words.json')
    clock=WordClock(words,30)
    indices=[8,19,33,43,46] if short else [9,57,82,96,115,139,146]
    kinds=['stamp_slam','low_thud','page_flip','mechanical_click','coin'] if short else [
        'mechanical_click','typewriter_click','stamp_slam','low_thud','page_flip','mechanical_click','coin']
    events=[dict(frame=clock.cue(i),word=words[i]['text'],meaning='contact',id=kind)
            for i,kind in zip(indices,kinds)]
    raw=np.frombuffer(run('-i',root/'voice.wav','-ac',1,'-ar',RATE,'-f','f32le','-').stdout,'<f4')
    size=read('shots.json')[-1]['end_frame']*(RATE//30)
    raw=np.pad(raw,(0,max(0,size-len(raw))))[:size]
    mode='shorts' if short else 'documentary'
    bus,marks=event_bus(len(raw),events,profile,mode,30,audition=True)
    out=root/'sound'
    out.mkdir()
    # Compare processing on the densest four seconds of dialogue.
    start=max((w['start'] for w in words if w['start']+4<len(raw)/RATE),
              key=lambda t:sum(t<=w['start']<t+4 for w in words))
    voice=voice_chain(raw,words,out,start)
    if not short:
        bus+=underscore(profile['sound'],voice)
    scale=write_pair(out,voice,bus)
    report=presence((voice+bus)*scale,voice*scale,marks)
    if not all(e['present'] for e in report):
        raise ValueError(report)
    (out/'contacts.json').write_text(json.dumps(dict(events=marks,presence=report,ab_start=start,
             common_headroom_scale=scale,approval='Audition only. No listening approval recorded.'),indent=2))
    for name in ('designed','dry'):
        master(out/(name+'.wav'),out/(name+'.m4a'))
    (root/'SOUND.md').write_text('# Listening copy\n\nThe voice is the stock synthetic SLT test voice from local Flite. '
        'The effects and musical notes are original mathematical synthesis. Each event and its peak appear in sound/contacts.json. '
        'The recording comparison contains the input, a short gap and then the processed excerpt. '
        'These are auditions. No client approval or voice-performance rating is implied.\n',encoding='utf8')


def mux(root):
    meters={}
    for name,track in [('film','designed'),('dry','dry')]:
        movie=root/(name+'.mp4')
        run('-i',root/'film_silent.mp4','-i',root/'sound'/(track+'.m4a'),'-map','0:v:0','-map','1:a:0',
            '-c','copy','-movflags','+faststart','-y',movie)
        meters[name]=metered(movie)
    for p in (root/'hooks').glob('??.mp4'):
        run('-i',p,'-i',root/'sound/designed.m4a','-t','4','-map','0:v:0','-map','1:a:0','-c','copy',
            '-movflags','+faststart','-y',p.with_name('preview-'+p.name))
    (root/'loudness.json').write_text(json.dumps(meters,indent=2))
    print(root.name,meters['film']['input_i'],meters['film']['input_tp'],flush=True)


if __name__=='__main__':
    for arg in sys.argv[1:]:
        folder=Path(arg)
        if not (folder/'sound/designed.m4a').exists():
            mix(folder)
        if (folder/'film_silent.mp4').exists():
            mux(folder)
