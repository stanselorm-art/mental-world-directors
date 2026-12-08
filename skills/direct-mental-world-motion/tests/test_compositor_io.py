import copy,json,sys,tempfile,unittest,wave,subprocess
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from compositor.cli import render_project, frame_name, digest, TimeBudgetExpired, run
from compositor.renderer import Renderer

def scene():
    return {'schema':'mental-world-compositor/1','width':64,'height':48,'fps':24,'total_frames':6,'seed':17,'motion_blur':{'subframes':3,'shutter':.5},'shots':[{'id':'S1','start_frame':0,'end_frame':6,'camera':{'keyframes':[{'frame':0,'x':-2},{'frame':5,'x':2}]},'layers':[{'id':role,'role':role,'kind':'shape','size':[24,24],'shape':'ellipse','fill':color,'x':32,'y':24,'z':z} for role,color,z in [('background','#234553',1800),('midground','#aabbcc',0),('foreground','#d6a15f',-600),('atmosphere','#ffffff20',-700)]]}],'transitions':[]}

class IOTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/'scene.json';self.path.write_text(json.dumps(scene()))
    def tearDown(self):self.tmp.cleanup()
    def test_chunks_equal_full_and_repair(self):
        a=render_project(self.path,self.root/'a');b=render_project(self.path,self.root/'b',end=2)
        self.assertEqual(b['status'],'incomplete')
        b=render_project(self.path,self.root/'b',start=2,resume=True)
        self.assertEqual(a['frames'],b['frames'])
        (self.root/'b'/frame_name(3)).write_bytes(b'corrupt');(self.root/'b'/frame_name(4)).unlink()
        b=render_project(self.path,self.root/'b',resume=True)
        self.assertEqual(a['frames'],b['frames'])
    def test_stale_inputs_preserved(self):
        out=self.root/'a';render_project(self.path,out,end=1);original=(out/'checkpoint.json').read_bytes()
        s=scene();s['seed']=99;self.path.write_text(json.dumps(s))
        with self.assertRaisesRegex(ValueError,'Inputs changed'):render_project(self.path,out,resume=True)
        self.assertEqual((out/'checkpoint.json').read_bytes(),original)
    def test_preview_dimensions_and_separate_manifest(self):
        r=render_project(self.path,self.root/'p',preview=True)
        self.assertEqual(r['actual_size'],[16,12]);self.assertTrue((self.root/'p'/'preview_manifest.json').exists())
        finish=json.loads((self.root/'p'/'finishing.json').read_text());self.assertEqual(finish['settings']['delivery_scale'],.25)
    def test_budget_is_incomplete_and_resumable(self):
        r=render_project(self.path,self.root/'a',time_limit_seconds=.000000001)
        self.assertEqual(r['stop_reason'],'time_budget');self.assertEqual(r['status'],'incomplete')
        self.assertEqual(render_project(self.path,self.root/'a',resume=True)['status'],'complete')
    def test_encoding_missing_frames_refused(self):
        with self.assertRaisesRegex(ValueError,'every master frame'):render_project(self.path,self.root/'a',end=2,encode_video=True)
    def test_unsafe_output_and_checkpoint(self):
        (self.root/'target').mkdir();(self.root/'link').symlink_to(self.root/'target',target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'symlink'):render_project(self.path,self.root/'link')
        out=self.root/'a';render_project(self.path,out,end=1)
        d=json.loads((out/'checkpoint.json').read_text());d['frames']['../outside']=d['frames']['0'];(out/'checkpoint.json').write_text(json.dumps(d))
        with self.assertRaisesRegex(ValueError,'index'):render_project(self.path,out,resume=True)
    def test_actual_encode_with_audio_and_without_probe(self):
        voice=self.root/'voice.wav'
        with wave.open(str(voice),'wb') as f:f.setparams((1,2,48000,0,'NONE','not compressed'));f.writeframes(bytes(12000*2))
        r=render_project(self.path,self.root/'encoded',audio=voice,encode_video=True)
        self.assertEqual(r['encode']['decode']['decoded_frames'],6);self.assertTrue(r['encode']['faststart'])
        self.assertTrue(r['encode']['decode']['square_pixels']);self.assertTrue(r['encode']['decode']['bt709_verified'])
        self.assertGreaterEqual(r['encode']['audio_decode']['decoded_sample_frames'],12000)
        self.assertEqual(r['encode']['audio_decode']['sample_rate'],48000)
        from media_tools import resolve_tool as actual
        def selection(name,explicit=None,**kwargs):return None if name=='ffprobe' else actual(name,explicit,**kwargs)
        with patch('media_tools.resolve_tool',side_effect=selection):
            r=render_project(self.path,self.root/'fallback',audio=voice,encode_video=True)
        self.assertEqual(r['encode']['metadata']['measurement']['tool'],'ffmpeg')
        self.assertTrue(r['encode']['decode']['bt709_verified'])
        self.assertIsNotNone(r['encode']['audio_decode'])
    def test_metadata_and_frames_symlinks_are_refused_before_read(self):
        out=self.root/'a';render_project(self.path,out,end=1)
        original=(out/'checkpoint.json').read_bytes();(self.root/'outside.json').write_bytes(original)
        (out/'checkpoint.json').unlink();(out/'checkpoint.json').symlink_to(self.root/'outside.json')
        with self.assertRaisesRegex(ValueError,'symlink'):render_project(self.path,out,resume=True)
        self.assertEqual((self.root/'outside.json').read_bytes(),original)
        other=self.root/'b';other.mkdir();(other/'frames').symlink_to(out/'frames',target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'symlink'):render_project(self.path,other)
    def test_audio_changes_invalidate_resume(self):
        audio=self.root/'voice.wav'
        with wave.open(str(audio),'wb') as f:f.setparams((1,2,48000,0,'NONE','not compressed'));f.writeframes(bytes(12000*2))
        render_project(self.path,self.root/'a',end=1,audio=audio)
        audio.write_bytes(audio.read_bytes()+b'changed')
        with self.assertRaisesRegex(ValueError,'Inputs changed'):render_project(self.path,self.root/'a',audio=audio,resume=True)
    def test_export_cannot_replace_unrelated_file_or_metadata(self):
        existing=self.root/'user-film.mp4';existing.write_bytes(b'existing user file')
        with self.assertRaisesRegex(ValueError,'Existing destination'):render_project(self.path,self.root/'a',encode_video=str(existing))
        self.assertEqual(existing.read_bytes(),b'existing user file')
        with self.assertRaisesRegex(ValueError,'.mp4 extension'):render_project(self.path,self.root/'b',encode_video='checkpoint.json')
    def test_verified_existing_export_can_be_reencoded(self):
        first=render_project(self.path,self.root/'a',encode_video=True)
        second=render_project(self.path,self.root/'a',encode_video=True,resume=True)
        self.assertEqual(second['status'],'complete');self.assertEqual(first['frames'],second['frames'])
        self.assertTrue(Path(second['encode']['path']).is_file())
    def test_encode_budget_stop_preserves_frames_and_is_resumable(self):
        with patch('compositor.cli.encode',side_effect=TimeBudgetExpired('test encode budget')):
            result=render_project(self.path,self.root/'a',encode_video=True,time_limit_seconds=10)
        self.assertEqual(result['completed_frame_count'],6);self.assertEqual(result['stop_reason'],'time_budget');self.assertEqual(result['status'],'incomplete')
        self.assertEqual(render_project(self.path,self.root/'a',encode_video=True,resume=True)['status'],'complete')
        with patch('compositor.cli.subprocess.run',side_effect=subprocess.TimeoutExpired(['ffmpeg'],.001)):
            with self.assertRaises(TimeBudgetExpired):run(['ffmpeg'],self.root/'budget.log',timeout=.001)
    def test_input_change_during_encode_is_not_certified(self):
        import compositor.cli as cli
        original=cli.encode
        def changed(*args,**kwargs):
            result=original(*args,**kwargs)
            value=json.loads(self.path.read_text());value['seed']=99;self.path.write_text(json.dumps(value))
            return result
        with patch('compositor.cli.encode',side_effect=changed):
            with self.assertRaisesRegex(ValueError,'during encoding'):render_project(self.path,self.root/'a',encode_video=True)
        saved=json.loads((self.root/'a'/'checkpoint.json').read_text());self.assertEqual(saved['status'],'incomplete')

if __name__=='__main__':unittest.main()
