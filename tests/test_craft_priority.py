from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/direct-mental-world-motion/scripts'))
import plan_timing as timing
from motion_qa import LIMITS
from validate_shot_design import OPERATIONS
from word_clock import WordClock


class Foundations(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(float(timing.BPM),140.)
        for duration in (1,16,60,900,1800):
            self.assertEqual(timing.equation_values(duration),timing.equation_values(duration,140))
        self.assertEqual(OPERATIONS,{'dissolve','foreground_match_cut','passing','fade','iris','wipe'})
        self.assertEqual((LIMITS['shorts'],LIMITS['brand'],LIMITS['documentary']),(1.2,2.5,4.0))

    def test_snap_scope(self):
        clock=WordClock([dict(text='first',start=0,end=.3),dict(text='second',start=.6,end=2)],30)
        self.assertEqual(46,clock.snap(46))
        self.assertTrue(9<=clock.snap(13)<=18)
