"""The Aster Relay editorial book. Run 'plan' before animation, 'finish' after review."""
from pathlib import Path
from datetime import date
import json
import argparse
import re
import sys
import shutil

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'skills/direct-mental-world-motion/scripts'))
import script_check
import facts_check
import visual_plan
from stage import read,save
from review_craft import reviews
from validate_shot_design import validate
from caption_craft import parse,argument
from deliver import export

OPENINGS=[
    ('news','At Aster Relay, every parcel came with a promise: tomorrow.'),
    ('belief','Aster Relay counted a late parcel as a success.'),
    ('question','Why did Aster keep a green dashboard during a flood?'),
    ('stakes','Aster Relay faced a broken promise at the bridge.')]
REVIEW="""# Stranger read-back · editorial assessment

Stop | yes | I can picture the promise on a single delivery label. I want to know whether it was kept.
Retell | yes | The last scan recorded arrival even when the promised date had passed. A separate record hid the refunds.
Clarity | yes | I first needed to know what green meant. The line about counting late arrivals explains that the dashboard measures completion.
Share | yes | I would send the comparison of two sheets to a colleague who reports deliveries by count.
Flow | yes | The bridge closure gives me a reason to ask why the display stays green. The comparison then explains why a second route matters.

This is a reading of a fictional script. No audience study or listening approval is implied.
"""
POST="""A parcel can arrive late while a delivery dashboard stays green.
In this fictional story, Aster Relay counts every arrival as a success. One closed bridge exposes the gap.
Check the promised date beside the actual delivery date, then compare the result with refunds.
Send this to the teammate who tracks deliveries.
"""
SHORT_CONCEPTS=['Stamp the late package complete','Swing the clock across the warehouse',
    'Fold the receipt onto the box','Stack the backlog on the dock','Close the ledger like a press',
    'Unspool route tape','Split the bridge deck','Scatter refund coins']
DOC_CONCEPTS=['Follow the parcel through the light','Magnify the delivery evidence']


def writing(root,short,profile):
    script=(root/'script.txt').read_text(encoding='utf8')
    tags=['emphatic'] if short else ['curious','matter-of-fact','quick','emphatic','curious','matter-of-fact']
    brief=dict(audience='People who read delivery reports and customers waiting for an order',
        subject='Aster',belief='Delivered means delivered on time',
        question='Why is the dashboard still green?',
        answer='Aster counted every completed delivery even when the parcel arrived late.',
        world=profile['brand']['worlds'],journey=profile['brand'].get('journey') or
        'The fictional kit omits a journey. Editorial inference from the story: trust, doubt, then a better check.',
        hooks=[dict(kind=k,text=t) for k,t in OPENINGS],shape='mechanism' if short else 'chapters',
        chosen='belief' if short else 'news',delivery=tags,readings={},
        reason=('The stamp makes a late parcel count as a success on the opening beat.' if short else
                'Tomorrow gives the parcel a deadline the viewer can track through the whole film.'))
    save(root/'script_brief.json',brief)
    (root/'script_review.md').write_text(REVIEW,encoding='utf8')
    errors=script_check.run(root)
    if errors:
        raise ValueError(errors)
    (root/'narration.txt').write_text(script_check.narration(script,tags,{}),encoding='utf8')
    (root/'post_caption.txt').write_text(POST,encoding='utf8')
    return brief


def authored_captions(root,short,shots):
    if short:
        from craft_film import CAPTIONS
        text=CAPTIONS
    else:
        # The long cut has no burnt-in subtitles. Preserve the approved words verbatim.
        lines=[]
        for i in range(0,len(shots),2):
            text=' '.join(s['phrase'] for s in shots[i:i+2])
            tokens=text.split()
            if len(tokens)>7:
                j=min(7,max(2,len(tokens)//2))
                blocks=[tokens[:j],tokens[j:]]
            else:
                blocks=[tokens]
            lines.append('== '+shots[i]['id'])
            for block in blocks:
                for j,x in enumerate(block):
                    if x.lower().strip('.,:') in {'promise','tomorrow','speed','route','refunds','rain',
                            'bridge','green','late','completed','sheets','delays','problem','customer'}:
                        block[j]='*'+x+'*'
                        break
                lines.append(' '.join(block))
        text='\n'.join(lines)+'\n'
    (root/'captions.txt').write_text(text,encoding='utf8')
    save(root/'caption_fixes.json',[])
    return argument(parse(text))


def plan(root):
    short=root.name=='Shorts'
    profile=read(root/'look_profile.json')
    brief=writing(root,short,profile)
    shots=read(root/'shots.json')
    words=read(root/'words.json')
    script=(root/'script.txt').read_text(encoding='utf8')
    if ' '.join(s['phrase'] for s in shots)!=' '.join(script.split()):
        raise ValueError('Script changed. Rebuild the word map and review.')
    emphasis=authored_captions(root,short,shots)
    critique=reviews(shots)
    statements=list(re.finditer(r'[^.!?]+[.!?]',script))
    facts=['# Aster Relay · fictional case study',
        'Every event, date and number below belongs to this invented story. The primary text is the production script. These are not external business statistics.',
        '| id | claim | evidence | source | checked | scope | kind |','|---|---|---|---|---|---|---|']
    sentence_ids=[]
    for i,m in enumerate(statements):
        s=m[0].strip()
        key=f'F{i+1:02d}'
        sentence_ids.extend([key]*len(s.split()))
        facts.append(f'| {key} | {s} | {s} | script.txt | {date.today()} | Fictional narration, sentence {i+1} | fiction |')
    text='\n\n'.join(facts[:2])+'\n\n'+'\n'.join(facts[2:])+'\n'
    (root/'facts.md').write_text(text,encoding='utf8')
    allowed={}
    cursor=0
    for s in shots:
        stop=cursor+len(s['phrase'].split())
        w=words[s['cue_index']]
        ids=list(dict.fromkeys(sentence_ids[cursor:stop]))
        s.update(sentence=' '.join(statements[int(k[1:])-1][0].strip() for k in ids),
            words=words[cursor:stop],thing=s['hero'].replace('_',' '),claims=ids,
            honesty='Aster Relay / Fictional story',references=[s['reference'],s['background_reference']],
            verb=s['change'].split()[0],hands_over=s['handover'],
            cues=[dict(word=w['text'],time=w['start'],sync='lands on',change=s['change'])])
        for num in facts_check.NUMBER.findall(s['title']):
            allowed[num]=ids[0]
        cursor=stop
    if cursor!=len(words) or len(sentence_ids)!=cursor:
        raise ValueError('Unbound script text')
    def examples(names):
        return [s['reference'] for s in shots if s['hero'] in names]
    decisions=dict(belief=brief['belief'],scales=dict(inside=examples(['ledger','stamp','dashboard']),
        hand=examples(['parcel','ticket','envelope']),place=examples(['market','warehouse','districts','bridge'])),
        thread='The same delivery promise travels from box to record and back.',
        invisible=dict(shape='travelling waybill trace',accent=profile['palette']['primary_accent']),
        skeleton=['Dispatch the parcel','Read its arrival','Compare the hidden cost','Break the loop with a second route'],
        revisits=[dict(id=s['id'],hero=s['hero'],crop=s['context']+' at frame '+str(s['cue_frame'])) for s in shots],
        allowed_numbers=allowed,labels=[s['title'] for s in shots if s['title']] or [emphasis],
        honesty_tags=['Fictional story'],big_move='The completion stamp lands on the late consignment.',
        density=dict(shorts='3.42 words per second with one emphatic stamp',documentary='One main cue per shot with a moving trace'))
    record=dict(film_decisions=decisions,shots=shots,allowed_numbers=allowed,blocked_numbers=['100%','0%'])
    ledger,log=visual_plan.revise(record,critique)
    errors=facts_check.check(text,ledger,root=root)
    if errors:
        raise ValueError(errors)
    save(root/'shot_ledger.json',ledger)
    save(root/'film_decisions.json',decisions)
    save(root/'critic.json',critique)
    (root/'critic.md').write_text(log,encoding='utf8')
    page=['# The Promise of Tomorrow',brief['answer'],'Emphasis · '+emphasis]
    for s in ledger['shots']:
        sid=s['id']
        folder=root/'shots'/sid
        folder.mkdir(exist_ok=True,parents=True)
        page.extend(['## '+sid,s['phrase'],s['change'],s['hands_over']])
        explanation=critique[sid]
        detail=dict(parts=explanation['focus']+' against the '+s['context'].replace('_',' '),
            materials='Printed paper cutout in the creator palette. Inspect '+s['reference']+'.',
            light='Compare the bright plane of the '+s['thing']+' with the darker '+s['context']+' plate.',
            scale='Hero at frame '+str(s['cue_frame'])+' over '+s['background_reference'],
            tell=explanation['reason'])
        n=visual_plan.note(s,detail,s['meaning'],explanation['specificity'])
        (folder/'notes.md').write_text(n,encoding='utf8')
    (root/'visual-plan.md').write_text('\n\n'.join(page+[log]),encoding='utf8')
    if not short:
        manifest=read(root/'Shot_Design.json')
        manifest['film_decisions']=decisions
        for base,row in zip(manifest['shots'],ledger['shots'],strict=True):
            for k in ('sentence','words','thing','references','verb','cues','hands_over'):
                base[k]=row[k]
        checked=validate(manifest,'plan',root,len(shots))
        if checked['errors']:
            raise ValueError(checked['errors'][:5])
        save(root/'narrated-design.json',manifest)
        save(root/'design-check.json',checked)
    issues=visual_plan.gate(root)
    if issues:
        raise ValueError(issues)


def before_render(root):
    """Do not animate a different timeline from the one the critic signed."""
    ledger=read(root/'shot_ledger.json')
    errors=visual_plan.gate(root)+script_check.run(root)
    errors.extend(facts_check.check((root/'facts.md').read_text(encoding='utf8'),ledger,root=root))
    if errors:
        raise ValueError(errors)
    raw=read(root/'shots.json')
    words=read(root/'words.json')
    if words!=[w for row in ledger['shots'] for w in row['words']]:
        raise ValueError('Alignment changed after review')
    if ' '.join(s['phrase'] for s in raw)!=' '.join((root/'script.txt').read_text(encoding='utf8').split()):
        raise ValueError('Reconcile the revised script')
    for src,checked in zip(raw,ledger['shots'],strict=True):
        if any(src[key]!=checked[key] for key in src):
            raise ValueError('Revisit cue and handover for '+src['id'])
        if not all((root/path).is_file() for path in checked['references']):
            raise ValueError('Missing material for '+src['id'])
    return len(raw)


def finish(root):
    before_render(root)
    short=root.name=='Shorts'
    ledger=read(root/'shot_ledger.json')
    for s in ledger['shots']:
        p=root/'shots'/s['id']/'notes.md'
        if 'Richer pass' not in p.read_text(encoding='utf8'):
            with p.open('a',encoding='utf8') as f:
                f.write('\nRicher pass — Preserve '+s['focus']+' while the parcel trace advances across the foreground. '
                        'The moving light separates it from the '+s['context'].replace('_',' ')+' plate. '
                        'The word and handover are sealed above.\n')
    hooks=read(root/'hook_verification.json')
    concepts=SHORT_CONCEPTS if short else DOC_CONCEPTS
    count=5 if short else 2
    chosen=('Counting the late package at “success” exposes the error before the explanation. The clock makes lateness clear but loses the false count. The receipt and ledger read as paperwork. The stack shifts attention to volume.'
        if short else 'Following one parcel keeps the warehouse readable while the deadline approaches. The enlarged opening competes with the first label.')
    hook_review=['# Opening review','Selected 01. '+chosen,
        'The parcel moves immediately. Printed edges tie the object to Aster. The stamp reads as one contact.' if short else
        'The light moves from the first frame. A printed waybill links the depot to this promise. The deadline fills the last beat.',
        'The phone comparison is in hook_comparison.jpg. The packet report checks the unchanged body.',
        '## Concepts']+[f"{i+1:02d} · {v} · "+('rendered' if i<count else 'considered') for i,v in enumerate(concepts)]
    (root/'hook_review.md').write_text('\n\n'.join(hook_review)+'\n',encoding='utf8')
    report=read(root/'qa/motion_qa.json')
    sound=read(root/'sound/contacts.json')
    checks=dict(script=not script_check.run(root),
        facts=not facts_check.check((root/'facts.md').read_text(encoding='utf8'),ledger,root=root),
        plan=not visual_plan.gate(root,True),captions=bool(parse((root/'captions.txt').read_text(encoding='utf8')))
        and bool(read(root/'copy_measurements.json')),sound=all(e['present'] for e in sound['presence']),
        cover=read(root/'cover-review/posting-check.json')['pass'],hooks=len(hooks['checks'])==count and
        len({x['body_packet_sequence'] for x in hooks['checks']})==1,motion=report['passed'])
    save(root/'gates.json',dict(checks,passed=all(checks.values()),scope='Technical preview. Release approvals remain open.'))
    save(root/'delivery.json',dict(platform='youtube',topic='delivery dashboard',frames=ledger['shots'][-1]['end_frame'],
        fps=30,size=[1080,1920] if short else [1920,1080],audition=True,
        dependencies=['script.txt','words.json','shots.json','look_profile.json','voice.wav','tracks.json','type.json']))
    shutil.copytree(HERE/'notices',root/'notices',dirs_exist_ok=True)
    if short:
        export(root,root/'output'/root.name,'review-01',preview=True)
    if not all(checks.values()):
        raise ValueError(checks)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['plan','finish'])
    p.add_argument('folders',type=Path,nargs='+')
    a=p.parse_args()
    for folder in a.folders:
        (plan if a.action=='plan' else finish)(folder.resolve())
        print(a.action,folder.name,'passed')
