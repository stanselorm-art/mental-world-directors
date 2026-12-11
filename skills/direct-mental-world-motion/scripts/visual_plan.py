"""Gate 0. Validate a narrated plan, record an independent edit and freeze its timing."""
from pathlib import Path
from datetime import date
from copy import deepcopy
import argparse
import json
import hashlib
import re

CRITERIA=('repeat','shown','entrance','focus','cause','opening','story','specificity')
DECISIONS=('belief','scales','thread','invisible','skeleton','revisits','labels',
           'honesty_tags','big_move','density')


NEVER={'dot_badge','dot_pill','step_card','duplicate_headline','bar_rows','dashed_link',
       'frosted_content','four_cards','fake_artifact','mannequin','dim_mechanism','gradient_subject'}


def taste(shot):
    errors=sorted(NEVER.intersection(shot.get('treatments',())))
    if shot.get('card_count',0)>=4:
        errors.append('Split the simultaneous cards')
    title=str(shot.get('title','')).strip().casefold()
    if title and title==str(shot.get('caption','')).strip().casefold():
        errors.append('Headline repeats caption')
    if any(abs(a-b)<.5 for a in shot.get('label_times',[]) for b in shot.get('number_times',[])):
        errors.append('Separate the label and number')
    return errors


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def validate_plan(plan):
    d=plan.get('film_decisions',{})
    errors=['Missing '+k for k in DECISIONS if not d.get(k)]
    scales=d.get('scales',{})
    if any(not scales.get(k) for k in ('inside','hand','place')):
        errors.append('Missing scale reference')
    if 'allowed_numbers' not in d or not all(d.get('invisible',{}).get(k) for k in ('shape','accent')):
        errors.append('Record number rights and hidden-force appearance')
    if not plan.get('shots'):
        errors.append('Missing shots')
    seen=set()
    for shot in plan.get('shots',[]):
        sid=shot.get('id',shot.get('shot_id',''))
        if not re.fullmatch(r'[\w-]+',sid) or sid in seen:
            errors.append('Invalid shot identity')
        seen.add(sid)
        errors.extend(sid+" "+error for error in taste(shot))
        for name in ('sentence','words','thing','references','verb','cues','hands_over'):
            if not shot.get(name) or not str(shot[name]).strip():
                errors.append(f'{sid} lacks {name}')
        for c in shot.get('cues',[]):
            if (c.get('sync') not in ('lands on','ends on') or not c.get('change')
                    or not any((w['text'],w['start'])==(c.get('word'),c.get('time')) for w in shot.get('words',[]))):
                errors.append(f'{sid} cue not bound to spoken word')
    return errors


def revise(plan,reviews):
    """Review input contains observations and explicit replacement fields only."""
    edited=deepcopy(plan)
    log=[]
    for shot in edited['shots']:
        sid=shot['id']
        review=reviews[sid]
        if not all(review.get(k) for k in CRITERIA):
            raise ValueError('Incomplete critic review '+sid)
        for field,value in review.get('edits',{}).items():
            if field not in {'thing','references','verb','cues','hands_over','entrance','focus','crop'}:
                raise ValueError('Review cannot move locked timing or rewrite narration')
            if shot.get(field)!=value:
                log.append(f"- {sid} / {field} / {shot.get(field)} → {value} / {review['reason']}")
                shot[field]=value
    errors=validate_plan(edited)
    if errors:
        raise ValueError(errors)
    header=f"## Critic pass {date.today().isoformat()}\n\nPlan {digest(edited)}\n"
    return edited,header+'\n'.join(log or ['All shots reviewed. No changes requested.'])+'\n'


def note(shot,detail,understanding,specific):
    if not all(detail.get(k) for k in ('parts','materials','light','scale','tell')):
        raise ValueError('Reference inspection incomplete')
    lines=['# '+shot['id'], 'Sources — '+', '.join(shot['references'])]
    lines += [f'{key.title()} — {value}' for key,value in detail.items()]
    lines += [f"{cue['time']:.3f} s · {cue['sync']} {cue['word']} → {cue['change']}" for cue in shot['cues']]
    lines += ['Hands over — '+shot['hands_over'],'Sound-off test — '+understanding,
              'Could this belong to any other film? No. '+specific,
              'Timing seal '+digest([shot['cues'],shot['hands_over']])]
    return '\n\n'.join(lines)+'\n'


def gate(root,final=False):
    def read(name):
        return (root/name).read_text(encoding='utf-8')
    plan=json.loads(read('shot_ledger.json'))
    errors=validate_plan(plan)
    if plan['film_decisions']!=json.loads(read('film_decisions.json')):
        errors.append('Decisions changed after planning')
    log=read('critic.md')
    stamp=re.search(r'## Critic pass (\d{4}-\d\d-\d\d)',log)
    if not stamp or date.fromisoformat(stamp[1])>date.today() or digest(plan) not in log:
        errors.append('Missing, stale or undated critic review')
    if errors:
        return errors
    for s in plan['shots']:
        n=read('shots/'+s['id']+'/notes.md')
        required=['Sound-off test','any other film? No.',digest([s['cues'],s['hands_over']])]
        if final:
            required.append('Richer pass')
        if not all(token in n for token in required):
            errors.append('Incomplete or retimed builder notes '+s['id'])
    return errors


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--final',action='store_true')
    a=p.parse_args()
    errors=gate(a.root,a.final)
    if errors:
        raise SystemExit('\n'.join(errors))
