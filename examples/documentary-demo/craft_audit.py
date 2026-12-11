"""Measure only decoded delivery copies and bind the report to those bytes."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'skills/direct-mental-world-motion/scripts'))
from motion_qa import audit,detect_speech
from caption_craft import parse


def check(root):
    def read(name):
        return json.loads((root/(name+'.json')).read_text(encoding='utf8'))
    shots=read('shots')
    vertical=root.name=='Shorts'
    n=shots[-1]['end_frame']
    w,h=(1080,1920) if vertical else (1920,1080)
    plan=dict(width=w,height=h,fps=30,frame_count=n,shot_count=len(shots),
              mode='shorts' if vertical else 'documentary',duration=n/30,words=read('words'),
              speech=detect_speech(root/'voice.wav'),type=read('type'),tracks=read('tracks'),
              captions=parse((root/'captions.txt').read_text(encoding='utf8')) if vertical else [],
              boundaries=[dict(frame=s['start_frame'],reason=s['boundary_reason']) for s in shots[1:]],
              measure_frames=[0,n//6,n//2,n*3//4,n-10])
    (root/'motion_plan.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
    report=audit(root/'film.mp4',plan,root/'qa')
    print(root.name,report['passed'],report['errors'][:5],flush=True)
    if not report['passed']:
        raise ValueError(report['errors'])


if __name__=='__main__':
    for name in sys.argv[1:]:
        check(Path(name))
