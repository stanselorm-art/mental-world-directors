import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/direct-mental-world-motion/scripts'))
from stage import save,approve,sha
import deliver
from post_caption_check import check


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        p=Path(cls.temp.name)
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=96x54:r=10:d=1',
                        '-threads','1',str(p/'movie.mp4')],check=True)
        cls.movie=(p/'movie.mp4').read_bytes()

    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        r=self.root=Path(d.name)
        self.base=r/'out'
        (r/'input').write_text('locked')
        os.utime(r/'input',(100,100))
        for layer in deliver.APPROVALS:
            approve(r,layer,['input'],'Approve fixture')
        for name in ['dry.mp4','film.mp4']:
            (r/name).write_bytes(self.movie)
        for name in ['facts.md','CREDITS.md']:
            (r/name).write_text('Original test')
        save(r/'delivery.json',dict(platform='youtube',topic='rain',dependencies=['input'],frames=10,fps=10,size=[96,54]))
        save(r/'gates.json',dict.fromkeys('passed script facts plan captions sound cover hooks motion gate1 gate2 gate3 listening'.split(),True))
        (r/'post_caption.txt').write_text('Rain fills the barrel.\nThe pipe feeds it.\nSave this.')
        (r/'qa').mkdir()
        im=deliver.read_still(r/'film.mp4',2)
        im.save(r/'cover.jpg')
        im.save(r/'qa/image.png')
        save(r/'qa/motion_qa.json',dict(passed=True,sha256=sha(r/'film.mp4'),
             stills=[dict(frame=2,path='image.png',sha256=sha(r/'qa/image.png'))]))

    def refuse(self):
        with self.assertRaises(ValueError):
            deliver.export(self.root,self.base,'v1')
        self.assertFalse((self.base/'v1/finished-copy.json').exists())

    def test_lock(self):
        (self.root/'input').write_text('changed')
        self.refuse()
    def test_gate(self):
        save(self.root/'gates.json',dict(passed=True))
        self.refuse()
    def test_age(self):
        os.utime(self.root/'film.mp4',(50,50))
        self.refuse()
    def test_unique(self):
        path=deliver.export(self.root,self.base,'v1')
        self.assertTrue((path/'finished-copy.json').exists())
        for version in ('v1','v2'):
            with self.assertRaises(ValueError):
                deliver.export(self.root,self.base,version)
    def test_still(self):
        new=deliver.read_still(self.root/'film.mp4',8)
        new.save(self.root/'qa/image.png')
        r=deliver.read(self.root/'qa/motion_qa.json')
        r['stills'][0]['sha256']=sha(self.root/'qa/image.png')
        save(self.root/'qa/motion_qa.json',r)
        self.refuse()
    def test_length(self):
        s=deliver.read(self.root/'delivery.json')
        save(self.root/'delivery.json',dict(s,frames=12))
        self.refuse()
    def test_preview(self):
        path=deliver.export(self.root,self.base,'draft',preview=True)
        self.assertFalse((path/'finished-copy.json').exists())
    def test_caption(self):
        self.assertTrue(check('A #title\nComment below\nSave','rain','instagram'))
