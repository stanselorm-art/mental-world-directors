"""Disk-derived production status, scoped revisions and hash-sealed approvals."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib
import argparse
import json
import os
import re
import subprocess

STAGES=[
    ('brief and brand',['script_brief.json','look_profile.json']),
    ('script',['script.txt','script_review.md','locks/script.json']),
    ('facts',['facts.md']),
    ('voice and alignment',['voice.wav','words.json']),
    ('plan and critic',['shot_ledger.json','critic.md','locks/plan.json']),
    ('style frame',['style.png','locks/style.json']),
    ('build',['film.mp4','dry.mp4']),
    ('review gates',['qa/motion_qa.json','gates.json']),
    ('deliver',['finished-copy.json']),
    ('notes round',[])]
ALLOWED={'font','delivery','object','palette','score','cadence','caption_position','layout'}


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.pending')
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    os.replace(tmp,path)


def local(root,name):
    p=(root/name).resolve()
    if root.resolve() not in p.parents:
        raise ValueError('Outside project')
    return p


def stamp():
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')


def approve(root,layer,files,quote):
    if not files or not quote.strip() or not re.fullmatch(r'[\w-]+',layer):
        raise ValueError('Name the files, layer and actual approval')
    lock=root/'locks'/(layer+'.json')
    if lock.exists():
        raise ValueError('Explicit unlock required')
    folder=root/'snapshots'/stamp()
    folder.mkdir(parents=True)
    records={}
    for name in files:
        src=local(root,name)
        target=local(folder,name)
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(src.read_bytes())
        records[name]=sha(target)
    save(lock,dict(quote=quote,hashes=records,snapshot=str(folder.relative_to(root))))


def unlock(root,layer,quote):
    path=local(root/'locks',layer+'.json')
    if not quote.strip():
        raise ValueError('Quote the unlock request')
    old=read(path)
    save(root/'history'/(stamp()+'.json'),dict(layer=layer,unlock=quote,previous=old))
    path.unlink()


def locks(root,required=()):
    errors=[]
    active={p.stem:p for p in (root/'locks').glob('*.json')}
    for name in set(required)-active.keys():
        errors.append('Missing '+name+' approval')
    for layer,path in active.items():
        record=read(path)
        if not record.get('quote','').strip() or not record.get('hashes'):
            errors.append('Empty approval '+layer)
        for key,expected in record['hashes'].items():
            for base in (root,local(root,record['snapshot'])):
                p=local(base,key)
                if not p.is_file() or sha(p)!=expected:
                    errors.append(layer+' changed '+key)
    return errors


def status(root):
    issues=locks(root)
    for i,(stage,files) in enumerate(STAGES):
        missing=[name for name in files if not (root/name).is_file() or not (root/name).stat().st_size]
        for name in {'gates.json','qa/motion_qa.json'}.intersection(set(files)-set(missing)):
            if read(root/name).get('passed') is not True:
                missing.append(name+' failed')
        if missing or issues or i==len(STAGES)-1:
            state=dict(stage='approval repair' if issues else stage,open=issues or missing,
                       next=stage if issues else STAGES[min(i+1,len(STAGES)-1)][0])
            save(root/'project_state.json',state)
            return state


def affected(before,after,allowed,properties=None):
    def events(rows):
        result={r['id']:r for r in rows}
        if len(result)!=len(rows):
            raise ValueError('Duplicate event ID')
        return result
    a,b=events(before),events(after)
    sentinel=object()
    changes={}
    for k in a.keys()|b.keys():
        x,y=a.get(k,{}),b.get(k,{})
        fields=sorted(f for f in x.keys()|y.keys() if x.get(f,sentinel)!=y.get(f,sentinel))
        if fields:
            changes[k]=fields
    if changes.keys()-set(allowed) or (properties is not None and any(set(v)-set(properties) for v in changes.values())):
        raise ValueError('Edit exceeds the note. Stop before rendering '+json.dumps(changes))
    return changes


def timed_note(shots,seconds):
    return min(shots,key=lambda s:min(max(0,w['start']-seconds,seconds-w['end']) for w in s['words']))


def preference(root,key,value,scope,goal,reason,origin,evidence,*,fault=False,ambiguous=False):
    if (key not in ALLOWED or fault or not all((goal,reason,origin,evidence)) or
            origin not in {'said','interpreted','delegated'} or scope not in {'project','brand','default'}):
        raise ValueError('Preferences describe a creative choice, never a check or our own fault')
    record=dict(key=key,value=value,scope=scope,goal=goal,reason=reason,origin=origin,evidence=evidence)
    if ambiguous:
        return {'tentative':record}
    save(root/'preferences'/scope/(key+'.json'),record)
    return record


def claim(root,shot):
    if not re.fullmatch(r'[\w-]+',shot):
        raise ValueError('Bad shot ID')
    path=root/'queue'/(shot+'.lock')
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x') as f:
        f.write(str(os.getpid()))
    return path


def queue(root,before,after,allowed,properties=None):
    blocked=locks(root,('script','plan','style'))
    if blocked:
        raise ValueError(blocked)
    changes=affected(before,after,allowed,properties)
    save(root/'queue/jobs.json',changes)
    return changes


def compare_looks(root,first,second,plan_a,plan_b):
    if plan_a!=plan_b:
        raise ValueError('Match the words and shot sequence before comparing')
    root.mkdir(parents=True,exist_ok=True)
    for name,movie in [('default',first),('candidate',second)]:
        subprocess.run(['ffmpeg','-v','error','-n','-i',str(movie),'-t','9','-c:v','libx264',
                        '-c:a','aac',str(root/(name+'.mp4'))],check=True)
        review_stills(root/name,root/(name+'.mp4'))


def review_stills(out,movie):
    out.mkdir(parents=True,exist_ok=True)
    subprocess.run(['ffmpeg','-v','error','-n','-i',str(movie),'-vf','fps=5/2:start_time=0',
                    str(out/'review-%06d.png')],check=True)
    if not any(out.glob('review-*.png')):
        raise ValueError('No review frames')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project',type=Path)
    p.add_argument('--approve')
    p.add_argument('--unlock')
    p.add_argument('--quote',default='')
    p.add_argument('--files',nargs='+')
    args=p.parse_args()
    if args.unlock:
        unlock(args.project,args.unlock,args.quote)
    if args.approve:
        approve(args.project,args.approve,args.files,args.quote)
    result=status(args.project)
    print('Inspected project files and approval snapshots.')
    print('Open now —',result['stage'],', '.join(result['open']))
    print('Next —',result['next'])
