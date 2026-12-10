"""Retain the exact small encoded fixture from the current real-tear test."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
sys.dont_write_bytecode=True
repo,out=map(lambda value:Path(value).resolve(),sys.argv[1:3]);out.mkdir(parents=True,exist_ok=False)
scripts=repo/'skills/direct-mental-world-motion/scripts';tests=scripts.parent/'tests'
sys.path[:0]=[str(tests),str(scripts)]
from PIL import Image,ImageDraw
from test_collage_gate3 import Gate3Tests
from extract_review_evidence import face
from audit_motion import audit_motion
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
watched=set(scripts.glob('*.py'))|set((scripts/'compositor').glob('*.py'))|set((scripts/'compositor').glob('*.json'))
watched|={tests/'test_collage_gate3.py',tests/'test_collage_transitions.py'}
before={str(path.relative_to(repo)):digest(path) for path in sorted(watched)}
started=datetime.now(timezone.utc).isoformat()
case=Gate3Tests('test_real_posterized_tear_strip_contains_decoded_in_progress_halves');case.root=out
case.test_real_posterized_tear_strip_contains_decoded_in_progress_halves()
fixture=out/'real-tear';evidence=json.loads((fixture/'evidence/evidence.json').read_text())
frames=evidence['coverage']['showpieces'][0]['frames']
rows={row['frames'][0]:row for row in evidence['images'] if row['scope']=='native'}
canvas=Image.new('RGB',(640,142),'#f3f1ed');draw=ImageDraw.Draw(canvas);font=face(12)
draw.text((8,5),'Synthetic tear mechanism | actual encoded MP4 | native pixels',font=font,fill='#242126')
cells=[]
for column,frame in enumerate(frames):
    row=rows[frame];path=fixture/'evidence'/row['file']
    with Image.open(path) as image:
        assert image.size==(160,90)
        canvas.paste(image.convert('RGB'),(column*160,46))
    draw.text((column*160+8,26),f'f{frame}',font=font,fill='#242126')
    cells.append({'frame':frame,'file':str(path.relative_to(out)),'sha256':digest(path),'box':[column*160,46,(column+1)*160,136]})
strip=out/'tear_proof_native_strip.png';canvas.save(strip)
audit=audit_motion(fixture/'render/film.mp4',out/'actual-movie-audit',scene=fixture/'scene.json',plan=fixture/'plan.json')
copied=out/'recipe-source';copied.mkdir()
for path in (tests/'test_collage_gate3.py',tests/'test_collage_transitions.py'):
    shutil.copyfile(path,copied/path.name)
after={str(path.relative_to(repo)):digest(path) for path in sorted(watched)}
assert before==after
report={'schema':'documentary-collage-mechanism-proof/1','status':'technical_assertions_passed',
        'started_at_utc':started,'completed_at_utc':datetime.now(timezone.utc).isoformat(),
        'scope':'Small synthetic mechanism fixture, not a film acceptance. The actual posterize_10/native renderer output was encoded to H.264, decoded, and two selected in-progress frames were independently compared against the previous sheet and clean incoming world. No listening/playback or aesthetic pass.',
        'recipe_function':'test_collage_gate3.Gate3Tests.test_real_posterized_tear_strip_contains_decoded_in_progress_halves',
        'recipe_files':{p.name:digest(p) for p in sorted(copied.iterdir())},
        'scene':{'file':'real-tear/scene.json','sha256':digest(fixture/'scene.json')},
        'plan':{'file':'real-tear/plan.json','sha256':digest(fixture/'plan.json')},
        'profile':{'file':'real-tear/look_profile.json','sha256':digest(fixture/'look_profile.json')},
        'movie':{'file':'real-tear/render/film.mp4','sha256':digest(fixture/'render/film.mp4')},
        'gate3':{'file':'real-tear/evidence/evidence.json','sha256':digest(fixture/'evidence/evidence.json')},
        'strip':{'file':strip.name,'sha256':digest(strip),'cells':cells,'placement':'Original160x90 decoded RGB PNGs placed without scaling/cropping; labels outside picture cells'},
        'motion_audit':{'file':'actual-movie-audit/audit.json','sha256':digest(out/'actual-movie-audit/audit.json'),
                        'status':audit['status'],'technical_status':audit['technical_status'],'cadence_status':audit['cadence']['status'],
                        'phase_violations':audit['cadence']['phase_violations'],
                        'warning_kinds':[row['kind'] for row in audit['warnings']]},
        'source_files_before':before,'source_files_after':after,'source_unchanged':True,'runner_sha256':digest(__file__)}
(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'status':report['status'],'strip':str(strip),'receipt':str(out/'receipt.json'),
                  'audit_cadence':audit['cadence']['status'],'phase_violations':audit['cadence']['phase_violations']}))
