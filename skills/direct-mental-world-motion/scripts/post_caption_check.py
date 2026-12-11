"""Check a complete post against the intended platform and brand."""
import argparse
from pathlib import Path
import re

LIMITS={'instagram':2200,'tiktok':4000,'youtube':5000,'linkedin':3000,'x':280}


def check(text,topic,platform,hashtags=False,automation=False):
    lines=text.strip().splitlines()
    if not lines or not topic.strip():
        return ['Write the promise and declare a topic']
    errors=[]
    if len(lines[0])>=125:
        errors.append('Shorten the promise')
    if len(text)>LIMITS[platform]:
        errors.append('Over platform limit')
    if topic.casefold() not in ' '.join(re.split(r'[.?!]+',text)[:2]).casefold():
        errors.append('Missing searchable topic')
    if len([x for x in lines if x.strip()])<3 or re.search(r'watch to find out|link in bio for the answer',text,re.I):
        errors.append('Give the explanation in the post')
    if not re.search(r'\b(save|send .+ to|share .+ with|visit|book|subscribe|download|join|try|order)\b',lines[-1],re.I):
        errors.append('Name the closing action')
    if not hashtags and re.search(r'#\w',text):
        errors.append('Hashtags disabled')
    if '—' in text or len(re.findall(r'[\U0001F000-\U0001FAFF\u2600-\u27bf]',text))>1:
        errors.append('Check punctuation and emoji')
    if not automation and re.search(r'\b(comment|reply|drop a comment|type below)\b',text,re.I):
        errors.append('Comment routing unavailable')
    return errors


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file',type=Path)
    p.add_argument('topic')
    p.add_argument('platform',choices=LIMITS)
    p.add_argument('--hashtags',action='store_true')
    p.add_argument('--automation',action='store_true')
    a=p.parse_args()
    errors=check(a.file.read_text(encoding='utf8'),a.topic,a.platform,a.hashtags,a.automation)
    if errors:
        raise SystemExit('\n'.join(errors))
