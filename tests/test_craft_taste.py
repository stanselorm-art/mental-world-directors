from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/direct-mental-world-motion/scripts'))
from visual_plan import taste, NEVER


class Taste(unittest.TestCase):
    def test_forbidden(self):
        for treatment in NEVER:
            self.assertTrue(taste({'treatments':[treatment]}))
        for bad in [dict(card_count=4),dict(title='Same',caption='same'),
                    dict(label_times=[1],number_times=[1.49])]:
            self.assertTrue(taste(bad))
        self.assertFalse(taste(dict(label_times=[1],number_times=[1.5])))
