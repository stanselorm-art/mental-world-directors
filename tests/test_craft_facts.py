from pathlib import Path
import unittest,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/direct-mental-world-motion/scripts'))
from facts_check import check


class Claims(unittest.TestCase):
    text="""| id | claim | evidence | source | checked | scope | kind |
|---|---|---|---|---|---|---|
| A | Fare | fare 3 | fares.txt | 2026-12-11 | bus | price |"""
    def verify(self,text=None,claims=('A',),screen='3'):
        return check(text or self.text,dict(shots=[dict(id='S',claims=claims,screen=screen)],
                                           allowed_numbers={'3':'A'}),'2026-12-11')

    def test_supported(self):
        self.assertFalse(self.verify())
    def test_missing(self):
        self.assertTrue(self.verify(claims=['X']))
        self.assertTrue(self.verify(claims=[]))
    def test_empty(self):
        self.assertTrue(self.verify(self.text.replace('fare 3','')))
    def test_stale(self):
        self.assertTrue(self.verify(self.text.replace('12-11','12-10')))
    def test_unlicensed_number(self):
        self.assertTrue(self.verify(screen='32%'))
