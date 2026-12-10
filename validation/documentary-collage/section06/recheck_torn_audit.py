"""Preserve the first audit and classify its small differences without guessing cause."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
repo,proof=map(lambda value:Path(value).resolve(),sys.argv[1:3])
scripts=repo/'skills/direct-mental-world-motion/scripts';sys.path.insert(0,str(scripts))
from audit_motion import audit_motion
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
fixture=proof/'real-tear';out=proof/'material-audit-current'
render_manifest=fixture/'render/render_manifest.json'
watched=set(scripts.glob('*.py'))|set((scripts/'compositor').glob('*.py'))|set((scripts/'compositor').glob('*.json'))
watched|={proof/'receipt.json',proof/'tear_proof_native_strip.png',fixture/'scene.json',fixture/'plan.json',
          fixture/'look_profile.json',fixture/'render/film.mp4',render_manifest}
before={str(path):digest(path) for path in sorted(watched)}
started=datetime.now(timezone.utc).isoformat()
report=audit_motion(fixture/'render/film.mp4',out,scene=fixture/'scene.json',plan=fixture/'plan.json')
render=json.loads(render_manifest.read_text())
assert render['encode']['sha256']==digest(fixture/'render/film.mp4')
for key,row in render['frames'].items():
    assert digest(fixture/'render'/row['file'])==row['sha256']
holds=[]
for row in report['cadence']['frames']:
    if row['updating_frame']:continue
    frame,source=row['output_frame'],row['source_frame']
    a,b=(fixture/'render'/render['frames'][str(index)]['file'] for index in (frame,source))
    equal=a.read_bytes()==b.read_bytes()
    assert equal
    holds.append({'frame':frame,'source_frame':source,'source_pngs_byte_identical':equal,
                  'output_sha256':digest(a),'retained_sha256':digest(b)})
assert not report['cadence']['phase_violations']
assert report['cadence']['ambiguous_hold_frames']
assert report['cadence']['status']=='inconclusive_small_decoded_changes'
after={str(path):digest(path) for path in sorted(watched)}
assert before==after
receipt={'schema':'documentary-motion-reinspection/1','started_at_utc':started,
         'completed_at_utc':datetime.now(timezone.utc).isoformat(),
         'original_proof_receipt':{'path':str(proof/'receipt.json'),'sha256':digest(proof/'receipt.json')},
         'original_audit':{'path':str(proof/'actual-movie-audit/audit.json'),'sha256':digest(proof/'actual-movie-audit/audit.json')},
         'current_audit':{'path':str(out/'audit.json'),'sha256':digest(out/'audit.json')},
         'picture_unchanged':True,'movie_sha256':digest(fixture/'render/film.mp4'),
         'strip_sha256':digest(proof/'tear_proof_native_strip.png'),
         'correction':'Original low-amplitude raw-difference threshold incorrectly labelled uncertain small held-frame differences as material phase violations. All raw deltas and strict pixel-change rate are retained. New material classification reports no material off-grid change and explicitly leaves small changes inconclusive; it does not establish their cause or artistic acceptability.',
         'source_png_hold_scope':'Every actual render PNG is checked against its original render-manifest hash, and each declared held PNG is byte-identical to its retained source. This is separate source evidence, not a claim that decoded small differences are harmless or caused exclusively by the codec.',
         'source_png_holds':holds,'phase_violations':report['cadence']['phase_violations'],
         'ambiguous_hold_frames':report['cadence']['ambiguous_hold_frames'],'cadence_status':report['cadence']['status'],
         'strict_changed_image_fps':report['cadence']['observed_changed_image_fps'],
         'material_change_fps':report['cadence']['observed_material_change_fps'],
         'warnings':[row['kind'] for row in report['warnings']],
         'source_files_before':before,'source_files_after':after,'source_unchanged':True,'runner_sha256':digest(__file__)}
(proof/'audit-correction.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'cadence_status':receipt['cadence_status'],'material_violations':len(receipt['phase_violations']),
                  'ambiguous_holds':len(receipt['ambiguous_hold_frames']),'verified_source_holds':len(holds),
                  'receipt':str(proof/'audit-correction.json')}))
