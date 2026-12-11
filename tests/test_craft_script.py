from pathlib import Path
import unittest,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/direct-mental-world-motion/scripts'))
import script_check as sc


class Writing(unittest.TestCase):
    def test_opening(self):
        for text in ['Have you ever wondered about rain?', 'A gentle steady rain falls.', 'Rain falls and wind rises.', 'Rain. Birds flee.']:
            self.assertTrue(sc.hook_errors(text,'rain'))
        self.assertFalse(sc.hook_errors('Why does rain smell?','rain'))

    def test_supplied(self):
        b={'supplied':True}
        self.assertIn('Restore the supplied script verbatim',sc.check(b,'A','', 'B'))
        self.assertIn('Remove filler or em dash',sc.check(b,'A—B',''))

    def test_review(self):
        self.assertEqual(5,len(sc.readback('')))
        with self.assertRaises(FileNotFoundError),tempfile.TemporaryDirectory() as d:
            for name,v in [('script_brief.json','{}'),('script.txt','Rain falls.')]:
                (Path(d)/name).write_text(v)
            sc.run(Path(d))
        self.assertFalse(sc.readback('\n'.join(k+' | yes | A clear cause.' for k in sc.QUESTIONS)))

    def test_recording(self):
        with self.assertRaises(ValueError):
            sc.narration('Use 5.',['quick'],{})
        self.assertEqual('Use five.\n',sc.narration('Use 5.',['quick'],{'5':'five'},False))
