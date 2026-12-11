import sys, unittest, tempfile, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/direct-mental-world-motion/scripts'))
import visual_plan as v


class Design(unittest.TestCase):
    def setUp(self):
        self.shot=dict(id='S1',sentence='Glass breaks.',thing='pane',verb='break',references=['glass.jpg'],
                       words=[dict(text='breaks',start=1)],hands_over='Shard at centre',
                       cues=[dict(word='breaks',time=1,sync='lands on',change='Glass splits')])
        decisions=dict.fromkeys(v.DECISIONS,'one')
        decisions.update(scales=dict.fromkeys(['inside','hand','place'],['glass.jpg']),
                         invisible=dict(shape='arc',accent='gold'),allowed_numbers={})
        self.plan=dict(film_decisions=decisions,shots=[self.shot])

    def test_cues(self):
        self.assertFalse(v.validate_plan(self.plan))
        for field in ['cues','hands_over']:
            self.assertTrue(v.validate_plan(dict(self.plan,shots=[dict(self.shot,**{field:None})] if field!='cues'
                                                  else [dict(self.shot,cues=[])])))

    def test_review(self):
        review=dict.fromkeys(v.CRITERIA,'visible pane')
        review.update(edits={'verb':'split'},reason='A crack forms before separation')
        plan,log=v.revise(self.plan,{'S1':review})
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            (root/'shot_ledger.json').write_text(json.dumps(plan))
            (root/'film_decisions.json').write_text(json.dumps(plan['film_decisions']))
            (root/'critic.md').write_text(log)
            folder=root/'shots/S1'
            folder.mkdir(parents=True)
            notes=v.note(plan['shots'][0],dict.fromkeys(['parts','materials','light','scale','tell'],'pane'),
                         'The pane splits','Our fracture repeats the map.')
            (folder/'notes.md').write_text(notes)
            self.assertFalse(v.gate(root))
            self.assertTrue(v.gate(root,True))
            (root/'critic.md').write_text(log.replace('Critic pass','Edit'))
            self.assertTrue(v.gate(root))
