from pathlib import Path
import sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/direct-mental-world-motion/scripts'))
import stage


class Flow(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)

    def test_disk(self):
        self.assertEqual('brief and brand',stage.status(self.root)['stage'])
        for name in stage.STAGES[0][1]:
            (self.root/name).write_text('{}')
        self.assertEqual('script',stage.status(self.root)['stage'])

    def test_lock(self):
        p=self.root/'script.txt'
        p.write_text('First')
        stage.approve(self.root,'script',[p.name],'Keep the words')
        self.assertFalse(stage.locks(self.root))
        p.write_text('Second')
        self.assertTrue(stage.locks(self.root))
        with self.assertRaises(ValueError):
            stage.unlock(self.root,'script','')
        stage.unlock(self.root,'script','Revise the line')
        self.assertTrue(stage.locks(self.root,['script']))

    def test_scope(self):
        with self.assertRaises(ValueError):
            stage.affected([], [dict(id=str(i)) for i in range(11)],['0'])
        with self.assertRaises(ValueError):
            stage.affected([dict(id='a',x=1)],[dict(id='a',x=2)],['a'],['y'])
        self.assertEqual('s',stage.timed_note([dict(id='s',words=[dict(start=39,end=41)])],40)['id'])

    def test_preference(self):
        with self.assertRaises(ValueError):
            stage.preference(self.root,'min_size',0,'brand','fit','tiny','said','note')
        stage.claim(self.root,'A')
        with self.assertRaises(FileExistsError):
            stage.claim(self.root,'A')
