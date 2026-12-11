"""Rebuild brand packages and check actual film record relationships offline."""
from pathlib import Path
import sys
import json
import unittest
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'examples/documentary-demo'))
from craft_film import bind_profile, CAPTIONS, SHORT_SCRIPT
from craft_editor import writing
from caption_craft import parse
from post_caption_check import check


class Examples(unittest.TestCase):
    def test_brands(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ('northvale','voltcrate'):
                p=Path(d)/name
                look=bind_profile(p,name)
                self.assertEqual(look['sound_palette'],[])
                for role in ('display','text','numerals'):
                    self.assertEqual(look['fonts'][role]['license'],'OFL-1.1')
                self.assertEqual(look['copy_budget']['lines']['caption'],2)
                script=(ROOT/'examples/documentary-demo/script.txt').read_text(encoding='utf8')
                (p/'script.txt').write_text(script,encoding='utf8')
                b=writing(p,False,look)
                self.assertEqual(b['chosen'],'news')
                self.assertFalse(check((p/'post_caption.txt').read_text(encoding='utf8'),'delivery dashboard','youtube'))

    def test_short(self):
        self.assertEqual(' '.join(' '.join(row['text'].split()) for row in parse(CAPTIONS)),SHORT_SCRIPT)

    def test_review_scope(self):
        films=json.loads((ROOT/'validation/editorial/review.json').read_text())
        self.assertEqual(len(set(f['film'] for f in films.values())),4)
        for name in ('Northvale','Voltcrate','Shorts'):
            row=films[name]
            self.assertTrue(row['passed'])
            self.assertGreaterEqual(row['coverage'],.97)
            self.assertNotEqual(row['film'],row['dry'])
            self.assertFalse(row['approved_for_release'])
            self.assertEqual(row['hook_count'],5 if name=='Shorts' else 2)
        self.assertTrue(all(films['Presenter']['cut'].values()))
        self.assertGreater(films['Presenter']['untouched'],40)
