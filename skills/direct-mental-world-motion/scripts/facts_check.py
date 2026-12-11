"""Join a dated primary evidence table to shot claims and printed numbers."""
import argparse
import datetime as dt
import json
from pathlib import Path
import re

COLUMNS = ['id','claim','evidence','source','checked','scope','kind']
KINDS = {'primary','price','repository','quote','fiction','illustration'}
NUMBER = re.compile(r'(?<!\w)[+-]?\d+(?:[.,]\d+)*%?')


def table(text):
    rows=[re.split(r'(?<!\\)\|',line.strip().strip('|')) for line in text.splitlines()
          if line.lstrip().startswith('|')]
    if len(rows)<3 or [c.strip().lower() for c in rows[0]]!=COLUMNS:
        raise ValueError('Required table columns '+', '.join(COLUMNS))
    if any(len(row)!=len(COLUMNS) for row in rows):
        raise ValueError('Malformed evidence table')
    return [dict(zip(COLUMNS,[v.strip().replace(r'\|','|') for v in row])) for row in rows[2:]]


def check(text, ledger, build=None, root=None):
    today=dt.date.fromisoformat(build) if build else dt.date.today()
    index={}
    errors=[]
    for row in table(text):
        key=row['id']
        if key in index or not all(row.values()) or row['kind'] not in KINDS:
            errors.append(f'{key} duplicate, incomplete or unclassified evidence')
        index[key]=row
        try:
            day=dt.date.fromisoformat(row['checked'])
            if day>today or (row['kind'] in {'price','repository','quote'} and day!=today):
                errors.append(key+' requires a current check')
        except ValueError:
            errors.append(key+' has an invalid date')
        if row['kind']=='repository' and any(w not in row['evidence'].lower()
                                             for w in ('stars','push','licen','archived')):
            errors.append(key+' incomplete repository record')
        if root:
            source=row['source']
            if source.startswith('https://'):
                source=ledger.get('captures',{}).get(key,'')
            path=(root/source).resolve()
            if (root.resolve() not in path.parents or not path.is_file()
                    or row['evidence'] not in path.read_text(encoding='utf-8')):
                errors.append(key+' missing primary excerpt or exact quote')
    allowed=ledger['allowed_numbers']
    for token, key in allowed.items():
        if key not in index or token in ledger.get('blocked_numbers',[]):
            errors.append('Forbidden or unbound number '+token)
    if not ledger['shots']:
        errors.append('No shot inventory')
    for shot in ledger['shots']:
        sid=shot['id']
        links=shot.get('claims',[])
        if not links and (shot.get('sentence') or shot.get('screen') or shot.get('title')):
            errors.append(sid+' missing claim list')
        for key in links:
            if key not in index:
                errors.append(sid+' missing claim '+key)
            elif index[key]['kind'] in {'illustration','fiction'} and not shot.get('honesty'):
                errors.append(sid+' requires a disclosure')
        for key in ('screen','title','labels','numbers','lower_third','caption'):
            for token in NUMBER.findall(str(shot.get(key,''))):
                if token not in allowed or allowed[token] not in links:
                    errors.append(sid+' unsupported number '+token)
    return errors


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project',type=Path)
    p.add_argument('--date')
    args=p.parse_args()
    errors=check((args.project/'facts.md').read_text(encoding='utf-8'),
                 json.loads((args.project/'shot_ledger.json').read_text(encoding='utf-8')),
                 args.date,args.project)
    if errors:
        raise SystemExit('\n'.join(errors))
