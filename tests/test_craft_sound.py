import sys,unittest,tempfile,wave
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/direct-mental-world-motion/scripts'))
from sfx_kit import event_bus,sound_entry,write_pair,presence,pace_take,voice_chain


class Sound(unittest.TestCase):
    def test_levels(self):
        for name,level in [('whoosh',-15),('stamp_slam',-9.5),('typewriter_click',-12)]:
            entry,data=sound_entry(name)
            self.assertEqual(np.argmax(abs(data)),entry['offset_samples'])
            self.assertAlmostEqual(20*np.log10(max(abs(data))),level,places=4)

    def test_contact(self):
        events=[dict(frame=30,id='stamp_slam',meaning='contact')]
        profile={'sound':{}}
        with self.assertRaises(ValueError):
            event_bus(480000,events,profile,'documentary',30)
        profile['sound_palette']=['stamp_slam']
        bus,marks=event_bus(480000,events,profile,'documentary',30)
        self.assertEqual(int(np.argmax(abs(bus))),48000)
        voice=np.full(len(bus),.05)
        self.assertTrue(presence(voice+bus,voice,marks)[0]['present'])
        self.assertFalse(presence(voice,voice,marks)[0]['present'])
        with tempfile.TemporaryDirectory() as d:
            write_pair(d,voice,bus)
            for path in ['dry.wav','designed.wav']:
                with wave.open(str(Path(d)/path)) as stream:
                    self.assertEqual(stream.getnframes(),len(voice))

    def test_take(self):
        voice=np.zeros(48000)
        words=[dict(start=.5,end=.85)]
        with self.assertRaises(ValueError):
            pace_take(voice,words,1.1,'presenter')
        with self.assertRaises(ValueError):
            pace_take(voice,words,1,'shorts',retakes=['']*4)
        audio,changed=pace_take(voice,words,1,'shorts')
        self.assertAlmostEqual(changed[0]['start'],.38)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(len(audio),len(voice_chain(audio,changed,d,0,True)))
            self.assertEqual(len(list(Path(d).glob('*-AB.wav'))),3)
