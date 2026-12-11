"""Publish an immutable local version only after independent verification."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import tempfile
import re
from fractions import Fraction
from PIL import Image
from motion_qa import read_still
from stage import read,locks,save,sha,local
from post_caption_check import check

FILES=('film.mp4','dry.mp4','post_caption.txt','cover.jpg','CREDITS.md','facts.md')
APPROVALS=('script','plan','style')


def probe(path):
    cmd=['ffprobe','-v','error','-select_streams','v:0','-count_frames',
         '-show_entries','stream=nb_read_frames,avg_frame_rate,width,height','-of','json',str(path)]
    row=json.loads(subprocess.check_output(cmd))['streams'][0]
    return int(row['nb_read_frames']),Fraction(row['avg_frame_rate']),row['width'],row['height']


def evidence(root,master,report):
    if not report.get('passed') or report.get('errors') or sha(master)!=report.get('sha256') or not report.get('stills'):
        raise ValueError('Missing or failed encoded review')
    for row in report['stills']:
        path=local(root/'qa',row['path'])
        with Image.open(path) as still:
            actual=read_still(master,row['frame'])
            if sha(path)!=row['sha256'] or still.size!=actual.size or still.convert('RGB').tobytes()!=actual.tobytes():
                raise ValueError('Stills must come from the final movie')


def audit(root,base,version,*,preview=False):
    if not re.fullmatch(r'[\w-]+',version) or (base/version).exists():
        raise ValueError('Use a new version')
    spec=read(root/'delivery.json')
    if not preview:
        issues=locks(root,APPROVALS)
        if issues:
            raise ValueError(issues)
        if spec.get('audition',False):
            raise ValueError('Unapproved sound audition')
    checks=read(root/'gates.json')
    required={'script','facts','plan','captions','sound','cover','hooks','motion'}
    if not preview:
        required.update({'gate1','gate2','gate3','listening'})
    if not checks.get('passed') or any(checks.get(k) is not True for k in required):
        raise ValueError('Open or missing gate')
    movie=root/'film.mp4'
    files=list(FILES)
    if spec.get('platform_music'):
        files.append('sound_card.md')
    if any(not (root/p).is_file() or not (root/p).stat().st_size for p in files):
        raise ValueError('Incomplete posting folder')
    errors=check((root/'post_caption.txt').read_text(encoding='utf8'),spec['topic'],spec['platform'],
                 spec.get('hashtags',False),spec.get('automation',False))
    if errors:
        raise ValueError(errors)
    with Image.open(root/'cover.jpg') as cover:
        cover.verify()
    sources=set(spec['dependencies'])
    if not sources:
        raise ValueError('Missing render inputs')
    sources.update(name for f in (root/'locks').glob('*.json') for name in read(f)['hashes'])
    newest=max(local(root,p).stat().st_mtime_ns for p in sources)
    if min((root/k).stat().st_mtime_ns for k in ['film.mp4','dry.mp4'])<=newest:
        raise ValueError('Render predates a dependency')
    digest=sha(movie)
    if any(sha(p)==digest for p in base.glob('*/film.mp4')):
        raise ValueError('Already delivered these bytes')
    evidence(root,movie,read(root/'qa/motion_qa.json'))
    for name in ['film.mp4','dry.mp4']:
        frames,fps,w,h=probe(root/name)
        if abs(frames-spec['frames'])>1 or fps!=Fraction(str(spec['fps'])) or [w,h]!=spec['size']:
            raise ValueError('Master duration, frame rate or size differs')
    return {p:sha(root/p) for p in files}


def export(root,base,version,*,preview=False):
    hashes=audit(root,base,version,preview=preview)
    base.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as temp:
        folder=Path(temp)/version
        folder.mkdir()
        for name,digest in hashes.items():
            copy=folder/name
            shutil.copy2(root/name,copy)
            if sha(copy)!=digest:
                raise ValueError('File changed during copy')
        if not preview and locks(root,APPROVALS):
            raise ValueError('Approval changed during copy')
        save(folder/('review-copy.json' if preview else 'finished-copy.json'),
             dict(version=version,files=hashes,release=not preview))
        folder.rename(base/version)
    return base/version


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('version')
    p.add_argument('--preview',action='store_true')
    a=p.parse_args()
    print(export(a.project,a.output,a.version,preview=a.preview))
