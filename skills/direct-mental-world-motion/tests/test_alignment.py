"""Measured PCM timing, honest approximation and optional-recognizer contracts."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch
import wave
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import align_words as align


def pcm(path,width=2,channels=1,rate=8000,seconds=2,silent=False):
    time=np.arange(round(seconds*rate))/rate
    audio=np.zeros_like(time) if silent else .45*np.sin(time*2*np.pi*220)*(((time>=.1)&(time<.8))|((time>=1.1)&(time<1.9)))
    a=np.repeat(audio[:,None],channels,axis=1)
    if channels==2:a[:,1]*=-1 # Energy must not disappear through channel cancellation.
    if width==1:data=np.uint8(np.rint(a*127+128)).tobytes()
    elif width==2:data=np.int16(np.rint(a*32767)).astype("<i2").tobytes()
    elif width==3:
        values=np.int32(np.rint(a*8388607)).reshape(-1)
        data=np.stack((values&255,(values>>8)&255,(values>>16)&255),axis=1).astype(np.uint8).tobytes()
    else:data=np.int32(np.rint(a*2147483647)).astype("<i4").tobytes()
    with wave.open(str(path),"wb") as f:f.setparams((channels,width,rate,0,"NONE","not compressed"));f.writeframes(data)


class AlignmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.audio=self.root/"narration.wav";self.script=self.root/"script.txt";self.output=self.root/"alignment.json"
        pcm(self.audio);self.script.write_text("One clear idea. Another clear idea.\n",encoding="utf-8")

    def tearDown(self):self.tmp.cleanup()

    def result(self,**kwargs):return align.align_audio(self.audio,self.script,output_path=self.output,**kwargs)

    def local_model(self):
        root=self.root/"model";root.mkdir()
        for name,data in (("model.bin",b"mock model bytes"),("config.json",b"{}"),("tokenizer.json",b"{}")):(root/name).write_bytes(data)
        notice=self.root/"model-license.txt";notice.write_text("Mock model fixture license evidence")
        return root,notice

    def recognized(self):
        return [{"text":text,"start":i*.25,"end":i*.25+.2} for i,text in enumerate(self.script.read_text().split())]

    def test_stream_pcm_supports_all_integer_widths_and_stereo_without_cancellation(self):
        for width in (1,2,3,4):
            with self.subTest(width=width):
                pcm(self.audio,width=width,channels=2)
                measured=align.pcm_energy(self.audio)
                self.assertEqual(measured["sample_frames"],16000);self.assertEqual(measured["channels"],2)
                self.assertGreater(float(measured["rms"].max()),.25)
                self.assertEqual(len(measured["rms"]),100)

    def test_default_without_model_is_explicit_approximation(self):
        with patch.object(align,"recognize") as recognize:result=self.result()
        recognize.assert_not_called();self.assertEqual(result["timing_basis"],"approximate_alignment")
        self.assertEqual(result["method"],"energy_phrase_syllable_distribution")
        self.assertEqual([w["text"] for w in result["words"]],self.script.read_text().split())
        self.assertEqual(result["script"]["sha256"],hashlib.sha256(self.script.read_bytes()).hexdigest())
        self.assertIsNone(result["evidence"])

    def test_approximate_words_remain_in_measured_energy_regions(self):
        result=self.result(engine="approximate")
        self.assertEqual(len(result["phrases"]),2)
        for phrase in result["phrases"]:
            words=[result["words"][i] for i in phrase["word_indexes"]]
            self.assertAlmostEqual(words[0]["start"],phrase["start_seconds"])
            self.assertAlmostEqual(words[-1]["end"],phrase["end_seconds"])
            self.assertTrue(all(phrase["start_seconds"]<=w["start"]<w["end"]<=phrase["end_seconds"] for w in words))
        self.assertLess(result["phrases"][0]["end_seconds"],result["phrases"][1]["start_seconds"])

    def test_syllable_weights_allocate_more_time_to_multisyllable_words(self):
        self.script.write_text("small complicated",encoding="utf-8")
        # One continuous tone region isolates proportional word duration.
        data=np.int16(np.sin(np.arange(16000)/8000*2*np.pi*220)*18000)
        with wave.open(str(self.audio),"wb") as f:f.setparams((1,2,8000,0,"NONE","not compressed"));f.writeframes(data.tobytes())
        words=self.result()["words"]
        self.assertGreater(words[1]["end"]-words[1]["start"],words[0]["end"]-words[0]["start"])

    def test_silence_constant_dc_empty_and_malformed_audio_are_rejected(self):
        pcm(self.audio,silent=True)
        with self.assertRaisesRegex(ValueError,"silent"):self.result()
        with wave.open(str(self.audio),"wb") as f:f.setparams((1,2,8000,0,"NONE","not compressed"));f.writeframes(np.full(16000,1000,np.int16).tobytes())
        with self.assertRaisesRegex(ValueError,"silent"):self.result()
        self.audio.write_bytes(b"RIFF"+struct.pack("<I",20)+b"WAVEfmt ")
        with self.assertRaises(ValueError):align.pcm_energy(self.audio)

    def test_truncated_pcm_payload_is_not_accepted(self):
        raw=self.audio.read_bytes();self.audio.write_bytes(raw[:-8])
        with self.assertRaisesRegex(ValueError,"frame count"):align.pcm_energy(self.audio)

    def test_nonfinite_samples_and_empty_script_are_rejected(self):
        with self.assertRaisesRegex(ValueError,"nonfinite"):align._rms(np.array([[np.nan],[0]],np.float32))
        self.script.write_text("... ---",encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"spoken"):self.result()

    def test_subframe_cues_are_reported_without_fabricated_duration(self):
        result=self.result(fps="1")
        self.assertTrue(result["frame_conflicts"])
        self.assertTrue(any(w["start_frame"]==w["end_frame"] for w in result["words"]))
        self.assertTrue(all(w["start"]<w["end"] for w in result["words"]))

    def test_saved_artifact_revalidates_but_word_edits_and_basis_promotion_fail(self):
        result=self.result();align.validate_alignment(result,audio_path=self.audio,script_path=self.script,base_dir=self.root)
        for key,delta in (("start",.1),("start_frame",1)):
            mutated=deepcopy(result);mutated["words"][0][key]+=delta
            with self.assertRaises(ValueError):align.validate_alignment(mutated,audio_path=self.audio,base_dir=self.root)
        result["timing_basis"]="audio_alignment"
        with self.assertRaisesRegex(ValueError,"relabeled"):align.validate_alignment(result,audio_path=self.audio,base_dir=self.root)

    def test_whole_normalized_transcript_match_is_required(self):
        tokens=["We’ll","make","one."]
        raw=[{"text":"We'll","start":0,"end":.2},{"text":"make","start":.2,"end":.4},{"text":"one","start":.4,"end":.6}]
        self.assertEqual([w["text"] for w in align.matched_words(tokens,raw,1)],tokens)
        raw[0]["text"]="Well"
        with self.assertRaisesRegex(ValueError,"completely match"):align.matched_words(tokens,raw,1)
        for expected,recognized in (("re-sign","resign"),("1.2","12")):
            with self.assertRaisesRegex(ValueError,"completely match"):
                align.matched_words([expected],[{"text":recognized,"start":0,"end":.2}],1)

    def test_recognized_times_must_be_finite_positive_monotonic_and_in_bounds(self):
        for raw in ([{"text":"one","start":0,"end":0}],[{"text":"one","start":float("nan"),"end":1}],
                    [{"text":"one","start":0,"end":2}], [{"text":"one","start":-.1,"end":.1}]):
            with self.assertRaises(ValueError):align.matched_words(["one"],raw,1)

    def test_explicit_script_mismatch_fails_and_auto_fallback_is_recorded(self):
        model,notice=self.local_model()
        with patch.object(align,"recognize",return_value=([{"text":"wrong","start":0,"end":.5}],{"initial_prompt_used":False})):
            with self.assertRaisesRegex(ValueError,"completely match"):self.result(engine="faster-whisper",model_path=model,model_license=notice)
            result=self.result(engine="auto",model_path=model,model_license=notice)
        self.assertEqual(result["timing_basis"],"approximate_alignment");self.assertIn("not accepted",result["notes"][0])

    def test_matched_mock_recognition_has_bound_raw_sidecar_and_model_hashes(self):
        model,notice=self.local_model()
        with patch.object(align,"recognize",return_value=(self.recognized(),{"initial_prompt_used":False,"runtime":{"verification":"mocked adapter, not actual inference"}})):
            result=self.result(engine="faster-whisper",model_path=model,model_license=notice)
        self.assertEqual(result["timing_basis"],"audio_alignment")
        side=self.root/result["evidence"]["path"];self.assertTrue(side.exists())
        align.validate_alignment(result,audio_path=self.audio,base_dir=self.root)
        (model/"model.bin").write_bytes(b"changed model")
        with self.assertRaisesRegex(ValueError,"model/license"):align.validate_alignment(result,audio_path=self.audio,base_dir=self.root)

    def test_sidecar_tampering_fails_even_when_script_still_matches(self):
        model,notice=self.local_model()
        with patch.object(align,"recognize",return_value=(self.recognized(),{"initial_prompt_used":False})):
            result=self.result(engine="faster-whisper",model_path=model,model_license=notice)
        side=self.root/result["evidence"]["path"];side.write_text(side.read_text()+" ")
        with self.assertRaisesRegex(ValueError,"evidence hash"):align.validate_alignment(result,audio_path=self.audio,base_dir=self.root)

    def test_local_model_requires_tokenizer_and_license_before_optional_execution(self):
        model,notice=self.local_model();(model/"tokenizer.json").unlink()
        with patch.object(align,"recognize") as recognition:
            with self.assertRaisesRegex(ValueError,"tokenizer"):self.result(engine="faster-whisper",model_path=model,model_license=notice)
        recognition.assert_not_called()
        with self.assertRaisesRegex(ValueError,"model-license"):align.model_evidence("faster-whisper",model,None)

    def test_faster_worker_uses_local_only_cpu_and_no_initial_prompt(self):
        calls={};module=ModuleType("faster_whisper")
        class Model:
            def __init__(self,path,**kwargs):calls.update(path=path,constructor=kwargs)
            def transcribe(self,path,**kwargs):
                calls["transcribe"]=kwargs
                return iter([SimpleNamespace(words=[SimpleNamespace(word="One",start=0,end=.3)])]),SimpleNamespace(language="en")
        module.WhisperModel=Model
        with patch.dict(sys.modules,{"faster_whisper":module}),patch.object(align,"_network_guard"):
            result=align._faster_worker(self.audio,self.root/"model")
        self.assertIs(calls["constructor"]["local_files_only"],True);self.assertEqual(calls["constructor"]["device"],"cpu")
        self.assertNotIn("initial_prompt",calls["transcribe"]);self.assertIs(result["initial_prompt_used"],False)

    def test_cpp_word_json_parser_requires_single_words_and_offsets(self):
        parsed=align.parse_cpp_words({"transcription":[{"text":" One,","offsets":{"from":100,"to":300}}]})
        self.assertEqual(parsed,[{"text":"One,","start":.1,"end":.3}])
        with self.assertRaisesRegex(ValueError,"split into words"):align.parse_cpp_words({"transcription":[{"text":"two words","offsets":{"from":0,"to":500}}]})

    def test_output_and_sidecar_cannot_replace_input_or_model_files(self):
        before=self.script.read_bytes()
        for target in (self.audio,self.script):
            with self.assertRaisesRegex(ValueError,"aliases"):align.align_audio(self.audio,self.script,output_path=target)
        self.assertEqual(self.script.read_bytes(),before)
        side_source=self.root/"result.recognition.json";side_source.write_text("One word")
        with self.assertRaisesRegex(ValueError,"aliases"):align.align_audio(self.audio,side_source,output_path=self.root/"result.json")
        alias=self.root/"alias.json";alias.symlink_to(self.script)
        with self.assertRaisesRegex(ValueError,"aliases"):align.align_audio(self.audio,self.script,output_path=alias)
        model,notice=self.local_model()
        with self.assertRaisesRegex(ValueError,"aliases"):align.align_audio(self.audio,self.script,output_path=model/"config.json",model_path=model,model_license=notice)

    def test_cpp_command_uses_local_model_word_json_cpu_and_no_script_prompt(self):
        model=self.root/"voice model.bin";model.write_bytes(b"mock model")
        binary=self.root/"whisper-cli";binary.write_bytes(b"mock executable")
        commands=[]
        def run(command,**kwargs):
            commands.append(command)
            if command[0]==str(binary):
                base=Path(command[command.index("-of")+1])
                base.with_suffix(".json").write_text(json.dumps({"transcription":[{"text":"One","offsets":{"from":0,"to":300}}]}))
            return subprocess.CompletedProcess(command,0,"","")
        with patch.object(align,"resolve_tool",side_effect=lambda name,*a,**kw:str(binary) if name=="whisper-cli" else "/local/ffmpeg"),patch.object(align,"_run",side_effect=run):
            words,evidence=align.recognize(self.audio,"whisper-cpp",{"path":str(model)})
        command=commands[-1]
        for flag in ("-sow","-ojf","-ng","-nf"):self.assertIn(flag,command)
        self.assertEqual(command[command.index("-ml")+1],"1");self.assertEqual(command[command.index("-t")+1],"1")
        self.assertEqual(command[command.index("-m")+1],str(model));self.assertNotIn("--prompt",command)
        self.assertEqual(words,[{"text":"One","start":0.,"end":.3}]);self.assertFalse(evidence["initial_prompt_used"])

    def test_real_cli_generates_readable_approximation(self):
        result=subprocess.run([sys.executable,str(Path(align.__file__)),"--audio",str(self.audio),"--script",str(self.script),"--output",str(self.output),"--engine","approximate"],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr);summary=json.loads(result.stdout)
        self.assertEqual(summary["timing_basis"],"approximate_alignment");self.assertTrue(self.output.exists())


if __name__=="__main__":unittest.main()
