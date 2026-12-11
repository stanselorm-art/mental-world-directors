"""Validate a script folder and prepare a recording copy without altering the script."""
from pathlib import Path
import argparse
import json
import re

KINDS = {'feat', 'belief', 'news', 'stakes', 'question'}
SHAPES = {'mechanism', 'news', 'concept', 'objections', 'chapters'}
TAGS = {'curious', 'emphatic', 'quick', 'impressed', 'matter-of-fact'}
QUESTIONS = ('Stop', 'Retell', 'Clarity', 'Share', 'Flow')


def hook_errors(text, subject):
    words = re.findall(r"[\w'-]+", text.casefold())
    first = ' '.join(words[:3])
    errors = []
    if not subject or not re.search(r'\b' + re.escape(subject.casefold()) + r'\b', first):
        errors.append('Name the subject in the opening three words')
    if re.search(r'have you ever wondered', ' '.join(words)):
        errors.append('Remove the stock opener')
    if (re.search(r'\b(and also|as well as|plus|meanwhile|also|and then)\b|[;]|[.!?]\s+\w', text, re.I)
            or text.count(',') > 1 or re.search(r'\band\b',text,re.I)):
        errors.append('Keep one idea, without a list')
    if len(re.findall(r'\d+(?:\.\d+)?\s*(?:%|[a-z]+)?', text, re.I)) >= 2:
        errors.append('Replace the specification list with the physical outcome')
    return errors


def readback(text):
    errors = []
    for topic in QUESTIONS:
        match = re.search(r'^'+topic+r'\s*[|:]\s*yes\s*[|:]\s*(.+)$',text,re.M|re.I)
        if not match or not match[1].strip() or re.search(r'\b(?:unsure|confused|unresolved|unclear)\b', match[1],re.I):
            errors.append('Resolve read-back item '+topic)
    return errors


def check(brief, script, review, original=None):
    errors = readback(review)
    for key in ('audience','answer','world','journey','subject','reason'):
        if not str(brief.get(key,'')).strip():
            errors.append('Missing '+key)
    if not (brief.get('belief') or brief.get('question')):
        errors.append('Name the mistaken belief or open question')
    hooks = brief.get('hooks', [])
    if not 3 <= len(hooks) <= 4 or len({h.get('kind') for h in hooks} & KINDS) != len(hooks):
        errors.append('Write three or four different hook kinds')
    for h in hooks:
        errors.extend(hook_errors(h.get('text',''),brief.get('subject','')))
    if brief.get('shape') not in SHAPES:
        errors.append('Choose a body shape')
    if brief.get('chosen') not in [h.get('kind') for h in hooks]:
        errors.append('Select a drafted hook')
    elif not script.lstrip().startswith(next(h['text'] for h in hooks if h['kind']==brief['chosen'])):
        errors.append('Selected opening differs from script')
    if re.search(r"—|\bstep one\b|\bhere['’]s the thing\b",script,re.I):
        errors.append('Remove filler or em dash')
    if original is not None and original != script:
        errors.append('Restore the supplied script verbatim')
    if brief.get('supplied') and original is None:
        errors.append('Supply the original for comparison')
    return errors


def narration(script, tags, readings, tagged=True):
    """Explicit readings disambiguate years, initialisms, currency and units."""
    paragraphs = re.split(r'\n\s*\n',script.strip())
    if len(tags)!=len(paragraphs) or not set(tags)<=TAGS:
        raise ValueError('Choose one delivery direction per paragraph')
    out = []
    for tag, paragraph in zip(tags,paragraphs):
        if readings:
            keys = '|'.join(re.escape(k) for k in sorted(readings,key=len,reverse=True))
            paragraph = re.sub(r'(?<!\w)(?:'+keys+r')(?!\w)',lambda m:readings[m[0]],paragraph)
        if re.search(r'\d|[%$+#=@&€/£]|\b[A-Z]{2,}\b',paragraph):
            raise ValueError('Write a spoken reading for '+paragraph)
        out.append((f'[{tag}] ' if tagged else '')+paragraph)
    return '\n\n'.join(out)+'\n'


def run(root, approved=False, tagged=True):
    def read(name):
        return (root/name).read_bytes().decode('utf-8')
    b=json.loads(read('script_brief.json'))
    script=read('script.txt')
    errors=check(b,script,read('script_review.md'),
                 read('original.txt') if (root/'original.txt').exists() else None)
    if not errors and approved:
        rendered=narration(script,b['delivery'],b.get('readings',{}),tagged)
        (root/'narration.txt').write_text(rendered,encoding='utf-8')
    return errors


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--approved',action='store_true')
    p.add_argument('--plain',action='store_true')
    a=p.parse_args()
    issues=run(a.folder,a.approved,not a.plain)
    if issues:
        raise SystemExit('\n'.join(issues))
