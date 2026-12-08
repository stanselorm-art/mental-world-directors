#!/usr/bin/env python3
"""Local word timing with explicit recognition evidence or marked approximation.

Whisper timestamps are recognition timestamps, not arbitrary-script forced
alignment. Only a complete normalized match against the supplied script may
use audio_alignment. The dependency-light fallback measures energy regions
and apportions their time by syllable weights; it never infers words or stress.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
import wave
import numpy as np
from media_tools import probe_audio, resolve_tool, tool_command

SCHEMA = "mental-world-word-alignment/1"
METHODS = {"approximate":"energy_phrase_syllable_distribution", "faster-whisper":"faster_whisper_recognition_matched_script", "whisper-cpp":"whisper_cpp_recognition_matched_script"}
ENERGY_SETTINGS = {"window_ms":20,"merge_gap_seconds":.18,"padding_windows":1,"dc_removed_per_window":True,"syllable_rule":"English vowel-group heuristic; non-Latin tokens use character weights"}


def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1048576),b""):h.update(block)
    return h.hexdigest()


def _finite(value,label):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):raise ValueError(f"{label} must be a finite number")
    return float(value)


def normalize_word(text):
    text=unicodedata.normalize("NFKC",text).casefold().replace("’","'").replace("‘","'").replace("‐","-").replace("‑","-")
    result=[]
    for index,char in enumerate(text):
        inside=0<index<len(text)-1
        if char.isalnum() or inside and char in {"'","-"} and text[index-1].isalnum() and text[index+1].isalnum():result.append(char)
        elif inside and char in {".",","} and text[index-1].isdigit() and text[index+1].isdigit():result.append(char)
    return "".join(result)


def script_words(text):
    words=[w for w in re.findall(r"\S+",text) if normalize_word(w)]
    if not words or len(words)>100000:raise ValueError("Script needs 1–100000 spoken whitespace-delimited words")
    return words


def syllables(word):
    value=normalize_word(word)
    if not re.search("[a-z]",value):return max(1,sum(c.isalnum() for c in value))
    groups=len(re.findall("[aeiouy]+",value))
    if value.endswith("e") and not value.endswith(("le","ye")) and groups>1:groups-=1
    return max(1,groups)


def _pcm_values(data,width,channels):
    if len(data)%(width*channels):raise ValueError("PCM payload ends inside an audio sample frame")
    if width==1:a=(np.frombuffer(data,np.uint8).astype(np.float32)-128)/128
    elif width==2:a=np.frombuffer(data,"<i2").astype(np.float32)/32768
    elif width==3:
        b=np.frombuffer(data,np.uint8).reshape(-1,3).astype(np.int32)
        a=b[:,0]|(b[:,1]<<8)|(b[:,2]<<16);a=(a ^ 0x800000)-0x800000;a=a.astype(np.float32)/8388608
    elif width==4:a=np.frombuffer(data,"<i4").astype(np.float32)/2147483648
    else:raise ValueError("Supported PCM sample widths are 8/16/24/32 bits")
    return a.reshape(-1,channels)


def _rms(values):
    if not np.all(np.isfinite(values)):raise ValueError("Audio contains nonfinite samples")
    centered=values-values.mean(axis=0,keepdims=True)
    return float(np.sqrt(np.mean(centered*centered,dtype=np.float64)))


def pcm_energy(path):
    """Stream bounded 20 ms PCM windows; memory scales with duration, not PCM bytes."""
    with Path(path).open("rb") as f:header=f.read(12)
    if header[:4]!=b"RIFF" or header[8:12]!=b"WAVE":return None
    try:audio=wave.open(str(path),"rb")
    except EOFError as exc:raise ValueError("Malformed or truncated WAV header") from exc
    except wave.Error as exc:
        if "unknown format" in str(exc):return None
        raise ValueError("Malformed WAV input") from exc
    with audio:
        rate,channels,width,frames=audio.getframerate(),audio.getnchannels(),audio.getsampwidth(),audio.getnframes()
        if rate<=0 or channels<=0 or frames<=0 or audio.getcomptype()!="NONE":raise ValueError("PCM WAV must contain uncompressed audio")
        window=max(1,round(rate*.02));rms=[];count=0
        while True:
            data=audio.readframes(window)
            if not data:break
            values=_pcm_values(data,width,channels);count+=len(values);rms.append(_rms(values))
        if count!=frames:raise ValueError("WAV header and readable PCM frame count disagree")
    return {"sample_rate":rate,"sample_frames":count,"channels":channels,"sample_width_bytes":width,"window_samples":window,
            "duration_seconds":count/rate,"rms":np.asarray(rms,np.float32),"route":"python.wave PCM stream"}


def _run(command,*,env=None,timeout=300):
    result=subprocess.run(command,shell=False,stdin=subprocess.DEVNULL,capture_output=True,text=True,env=env,timeout=timeout,check=False)
    if result.returncode:raise ValueError("Local audio command failed: "+result.stderr[-1800:])
    return result


def audio_energy(path,*,ffmpeg=None):
    direct=pcm_energy(path)
    if direct is not None:return direct
    executable=resolve_tool("ffmpeg",ffmpeg,required=True)
    with tempfile.TemporaryDirectory(prefix="mental-world-energy-") as d:
        decoded=Path(d)/"decoded.f32"
        _run(tool_command(executable,["-hide_banner","-nostdin","-loglevel","error","-i",path,"-map","0:a:0","-vn","-ac","1","-ar","48000","-f","f32le",decoded]))
        if decoded.stat().st_size%4:raise ValueError("Decoded audio ends inside a float sample")
        count=decoded.stat().st_size//4;rms=[];window=960
        if count==0:raise ValueError("Decoded audio is empty")
        with decoded.open("rb") as f:
            for block in iter(lambda:f.read(window*4),b""):rms.append(_rms(np.frombuffer(block,"<f4").reshape(-1,1)))
    return {"sample_rate":48000,"sample_frames":count,"channels":1,"sample_width_bytes":4,"window_samples":window,
            "duration_seconds":count/48000,"rms":np.asarray(rms,np.float32),"route":"FFmpeg decoded float32 stream","ffmpeg":executable}


def measure_audio(path,*,ffmpeg=None,ffprobe=None):
    path=Path(path).expanduser().resolve()
    if not path.is_file():raise ValueError("Narration file does not exist")
    duration,measurement=probe_audio(path,ffmpeg=ffmpeg,ffprobe=ffprobe)
    return {"mode":"measured_audio","path":str(path),"sha256":file_hash(path),"size_bytes":path.stat().st_size,
            "duration_seconds":float(duration),"duration_fraction":{"numerator":duration.numerator,"denominator":duration.denominator},
            "measurement":measurement,"unit":"seconds"}


def energy_phrases(analysis,duration):
    rms=analysis["rms"];rate,step=analysis["sample_rate"],analysis["window_samples"]
    peak=float(rms.max()) if rms.size else 0
    if not math.isfinite(peak) or peak<1e-6:raise ValueError("Narration is silent or has no measurable changing signal")
    threshold=max(1e-5,min(peak*.2,max(peak*.06,float(np.quantile(rms,.2))*2)))
    active=np.flatnonzero(rms>=threshold);regions=[]
    if not len(active):raise ValueError("No usable energy regions were detected")
    start=previous=int(active[0]);max_gap=math.ceil(.18*rate/step)
    for item in active[1:]:
        item=int(item)
        if item-previous-1>max_gap:
            regions.append([max(0,(start-1)*step),min(analysis["sample_frames"],(previous+2)*step)])
            start=item
        previous=item
    regions.append([max(0,(start-1)*step),min(analysis["sample_frames"],(previous+2)*step)])
    # A decoder's padding never extends the narration master used by the formula.
    limit=min(analysis["sample_frames"],math.floor(duration*rate+1e-6))
    regions=[[a,min(b,limit)] for a,b in regions if a<limit and min(b,limit)>a]
    if not regions:raise ValueError("No signal lies within the measured narration endpoint")
    evidence={**{k:v for k,v in analysis.items() if k!="rms"},"settings":ENERGY_SETTINGS,"threshold_rms":threshold,"peak_rms":peak,
              "rms_sha256":hashlib.sha256(rms.astype("<f4").tobytes()).hexdigest(),"analysis_limit_samples":limit,
              "detected_regions_samples":regions}
    return regions,evidence


def approximate_words(tokens,analysis,duration):
    regions,evidence=energy_phrases(analysis,duration);rate=analysis["sample_rate"]
    if len(regions)>len(tokens):
        old=regions;regions=[[old[i*len(old)//len(tokens)][0],old[(i+1)*len(old)//len(tokens)-1][1]] for i in range(len(tokens))]
        evidence["merged_region_count"]=len(old)-len(regions)
    lengths=[b-a for a,b in regions];remaining=len(tokens)-len(regions)
    quotas=[remaining*n/sum(lengths) for n in lengths];counts=[1+math.floor(n) for n in quotas]
    for index in sorted(range(len(counts)),key=lambda i:(-(quotas[i]-math.floor(quotas[i])),i))[:len(tokens)-sum(counts)]:counts[index]+=1
    words,phrases,cursor=[],[],0
    for region_index,((start,end),count) in enumerate(zip(regions,counts)):
        chosen=tokens[cursor:cursor+count];weights=[syllables(word) for word in chosen];weight_sum=sum(weights);offset=0
        for text,weight in zip(chosen,weights):
            first=Fraction(start*weight_sum+(end-start)*offset,weight_sum*rate);offset+=weight
            last=Fraction(start*weight_sum+(end-start)*offset,weight_sum*rate)
            words.append({"text":text,"start":float(first),"end":float(last)})
        phrases.append({"index":region_index,"text":" ".join(chosen),"start_seconds":start/rate,"end_seconds":end/rate,
                        "word_indexes":list(range(cursor,cursor+count)),"start_sample":start,"end_sample":end})
        cursor+=count
    return words,phrases,evidence


def _network_guard():
    def deny(event,args):
        if event.startswith("socket.") or event=="urllib.Request":raise RuntimeError("Network disabled for local transcription")
    sys.addaudithook(deny)


def _faster_worker(audio,model):
    _network_guard()
    from faster_whisper import WhisperModel
    engine=WhisperModel(str(model),device="cpu",compute_type="int8",cpu_threads=1,num_workers=1,local_files_only=True)
    segments,info=engine.transcribe(str(audio),word_timestamps=True,beam_size=5,temperature=0,condition_on_previous_text=False,vad_filter=False)
    words=[]
    for segment in segments:
        for word in segment.words or []:words.append({"text":word.word,"start":word.start,"end":word.end})
    return {"words":words,"language":getattr(info,"language",None),"engine":"faster-whisper","initial_prompt_used":False}


def model_evidence(engine,model_path,model_license):
    if not model_path or not model_license:raise ValueError("Optional local recognition requires an existing model and --model-license evidence")
    path,notice=Path(model_path).expanduser().resolve(),Path(model_license).expanduser().resolve()
    if not notice.is_file() or not notice.read_bytes().strip():raise ValueError("Model license evidence must be a nonempty local file")
    if engine=="faster-whisper":
        required=[path/name for name in ("model.bin","config.json","tokenizer.json")]
        if not path.is_dir() or any(not f.is_file() for f in required):raise ValueError("Local faster-whisper directory requires model.bin, config.json and tokenizer.json; no file is downloaded")
        files=required+[path/name for name in ("preprocessor_config.json","vocabulary.json","vocabulary.txt") if (path/name).is_file()]
    else:
        if not path.is_file() or path.suffix.lower()!=".bin":raise ValueError("whisper.cpp requires an existing local .bin model")
        files=[path]
    return {"engine":engine,"path":str(path),"files":[{"path":str(f),"sha256":file_hash(f),"size_bytes":f.stat().st_size} for f in files],
            "license":{"path":str(notice),"sha256":file_hash(notice)},"local_only":True}


def parse_cpp_words(data):
    rows=data.get("transcription")
    if not isinstance(rows,list):raise ValueError("whisper.cpp JSON has no transcription rows")
    words=[]
    for row in rows:
        text=row.get("text","").strip()
        if not normalize_word(text):continue
        if len(script_words(text))!=1:raise ValueError("whisper.cpp output is not split into words; use -ml 1 -sow -ojf")
        offsets=row.get("offsets",{})
        if "from" not in offsets or "to" not in offsets:raise ValueError("whisper.cpp word has no millisecond offsets")
        words.append({"text":text,"start":_finite(offsets["from"],"word start")/1000,"end":_finite(offsets["to"],"word end")/1000})
    return words


def recognize(audio,engine,model,*,whisper_cpp=None,ffmpeg=None):
    env=dict(os.environ,HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_DATASETS_OFFLINE="1",OMP_NUM_THREADS="1")
    if engine=="faster-whisper":
        if importlib.util.find_spec("faster_whisper") is None:raise ValueError("Optional faster-whisper is not installed")
        command=[sys.executable,str(Path(__file__).resolve()),"--_faster-worker",str(audio),model["path"]]
        result=_run(command,env=env);raw=json.loads(result.stdout)
        return raw["words"],{"command":command,"runtime":raw,"initial_prompt_used":False}
    executable=resolve_tool("whisper-cli",whisper_cpp,required=True)
    ffmpeg=resolve_tool("ffmpeg",ffmpeg,required=True)
    with tempfile.TemporaryDirectory(prefix="mental-world-whisper-") as d:
        wav,base=Path(d)/"voice16k.wav",Path(d)/"recognized"
        _run(tool_command(ffmpeg,["-hide_banner","-nostdin","-loglevel","error","-i",audio,"-map","0:a:0","-ac","1","-ar","16000","-c:a","pcm_s16le",wav]))
        command=tool_command(executable,["-m",model["path"],"-f",wav,"-ml","1","-sow","-ojf","-of",base,"-ng","-t","1","-l","auto","-nf","-tp","0"])
        _run(command,env=env)
        output=base.with_suffix(".json")
        if not output.is_file():raise ValueError("whisper.cpp did not produce its full JSON evidence")
        raw=json.loads(output.read_text(encoding="utf-8"))
        words=parse_cpp_words(raw)
    return words,{"command":command,"runtime":{"engine":"whisper-cpp","executable_sha256":file_hash(executable)},"raw_output":raw,"initial_prompt_used":False}


def matched_words(tokens,raw,duration):
    if not isinstance(raw,list):raise ValueError("Recognition evidence needs a word list")
    selected=[]
    for row in raw:
        if not isinstance(row,dict) or not isinstance(row.get("text"),str):raise ValueError("Malformed recognized word")
        if not normalize_word(row["text"]):continue
        if len(script_words(row["text"]))!=1:raise ValueError("Recognition timestamps must identify individual words")
        start,end=_finite(row.get("start"),"word start"),_finite(row.get("end"),"word end")
        if start<0 or end<=start or end>duration+1e-9 or selected and start<selected[-1]["end"]-1e-9:raise ValueError("Recognized word times overlap or exceed the measured narration")
        selected.append({"text":row["text"].strip(),"start":start,"end":end})
    if [normalize_word(w) for w in tokens]!=[normalize_word(w["text"]) for w in selected]:raise ValueError("Recognized words do not completely match the known script; no forced alignment is claimed")
    return [{"text":text,"start":row["start"],"end":row["end"]} for text,row in zip(tokens,selected)]


def recognized_phrases(words):
    groups=[];start=0
    for i,word in enumerate(words):
        if i==len(words)-1 or words[i+1]["start"]-word["end"]>.18 or word["text"].endswith((".","!","?")):
            chosen=words[start:i+1];groups.append({"index":len(groups),"text":" ".join(w["text"] for w in chosen),"start_seconds":chosen[0]["start"],"end_seconds":chosen[-1]["end"],"word_indexes":list(range(start,i+1))});start=i+1
    return groups


def _frame(seconds,fps):
    n=Fraction(str(seconds))*fps
    return (2*n.numerator+n.denominator)//(2*n.denominator)


def decorate(words,phrases,fps,basis):
    converted=[];conflicts=[]
    for i,word in enumerate(words):
        first,last=_frame(word["start"],fps),_frame(word["end"],fps)
        converted.append({"index":i,**word,"start_seconds":word["start"],"end_seconds":word["end"],"start_frame":first,"end_frame":last,"timing_basis":basis})
        if last<=first:conflicts.append({"type":"subframe_word","word_indexes":[i],"start_frame":first,"end_frame":last})
        if i and first==converted[i-1]["start_frame"]:conflicts.append({"type":"shared_start_frame","word_indexes":[i-1,i],"frame":first})
    phr=[{**p,"importance":1,"timing_basis":basis} for p in phrases]
    seg=[{k:p[k] for k in ("text","start_seconds","end_seconds","importance","timing_basis")} for p in phr]
    return converted,phr,seg,conflicts


def _save_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",dir=path.parent,encoding="utf-8",delete=False) as f:
        temp=Path(f.name);json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False);f.write("\n")
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)


def _guard_outputs(output_path,audio_path,script_path,model_path=None,model_license=None):
    if output_path is None:return
    target=Path(output_path).expanduser().resolve();side=target.with_name(target.stem+".recognition.json")
    sources=[Path(value).expanduser().resolve() for value in (audio_path,script_path,model_path,model_license) if value is not None]
    for output in (target,side):
        for source in sources:
            if output==source or source.is_dir() and output.is_relative_to(source):
                raise ValueError("Alignment output or recognition sidecar aliases a source audio/script/model/license path")


def align_audio(audio_path,script_path,*,output_path=None,fps="30",engine="auto",model_path=None,model_license=None,whisper_cpp=None,ffmpeg=None,ffprobe=None):
    if engine not in {"auto",*METHODS}:raise ValueError("Unknown alignment engine")
    fps=Fraction(str(fps))
    if fps<=0:raise ValueError("FPS must be positive")
    _guard_outputs(output_path,audio_path,script_path,model_path,model_license)
    script_path=Path(script_path).resolve();script_bytes=script_path.read_bytes();text=script_bytes.decode("utf-8");tokens=script_words(text)
    audio=measure_audio(audio_path,ffmpeg=ffmpeg,ffprobe=ffprobe);duration=audio["duration_seconds"]
    analysis=audio_energy(audio_path,ffmpeg=ffmpeg);energy_phrases(analysis,duration) # Reject silence before optional ASR.
    chosen=engine;notes=[];proof=None
    if chosen=="auto":chosen=("faster-whisper" if Path(model_path).is_dir() else "whisper-cpp") if model_path else "approximate"
    if chosen!="approximate":
        try:
            if output_path is None:raise ValueError("Recognition alignment requires output_path to retain its raw evidence sidecar")
            model=model_evidence(chosen,model_path,model_license)
            raw,runtime=recognize(Path(audio_path).resolve(),chosen,model,whisper_cpp=whisper_cpp,ffmpeg=ffmpeg)
            words=matched_words(tokens,raw,duration);phrases=recognized_phrases(words)
            proof={"schema":"mental-world-recognition-evidence/1","engine":chosen,"audio_sha256":audio["sha256"],"script_sha256":hashlib.sha256(script_bytes).hexdigest(),"recognized_words":raw,"model":model,**runtime}
        except (ValueError,OSError,ImportError,subprocess.SubprocessError,json.JSONDecodeError) as exc:
            if engine!="auto":raise ValueError(str(exc)) from exc
            notes.append("Local recognition was not accepted; approximate fallback: "+str(exc));chosen="approximate"
    if chosen=="approximate":
        words,phrases,energy=approximate_words(tokens,analysis,duration);basis="approximate_alignment"
    else:energy=None;basis="audio_alignment"
    words,phrases,segments,conflicts=decorate(words,phrases,fps,basis)
    report={"schema":SCHEMA,"audio":audio,"script":{"path":str(script_path),"text":text,"sha256":hashlib.sha256(script_bytes).hexdigest()},"fps":str(fps),
            "timing_basis":basis,"method":METHODS[chosen],"words":words,"phrases":phrases,"segments":segments,"frame_conflicts":conflicts,
            "energy":energy,"evidence":None,"notes":notes,"limitations":["Energy timing estimates syllable positions and does not infer semantic emphasis." if chosen=="approximate" else "Matched ASR word timestamps are recognition evidence, not arbitrary-script forced alignment or independent proof of speech accuracy.","Subframe conflicts remain explicit; no timing is stretched to fabricate display frames."]}
    if file_hash(audio_path)!=audio["sha256"] or script_path.read_bytes()!=script_bytes:raise ValueError("Narration or script changed during alignment")
    if proof is not None:
        destination=Path(output_path).resolve();side=destination.with_name(destination.stem+".recognition.json");_save_json(side,proof)
        report["evidence"]={"path":side.name,"sha256":file_hash(side)}
    if output_path is not None:_save_json(Path(output_path).resolve(),report)
    return report


def _resolve_record_path(value,base_dir):
    if not isinstance(value,str) or not value or "://" in value:raise ValueError("Evidence needs a local path")
    path=Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (Path(base_dir or ".")/path).resolve()


def validate_alignment(data,*,audio_path,script_path=None,base_dir=None,ffmpeg=None,ffprobe=None):
    if not isinstance(data,dict) or data.get("schema")!=SCHEMA:raise ValueError("Unsupported word alignment schema")
    json.dumps(data,allow_nan=False)
    script=data.get("script",{});text=script.get("text")
    if not isinstance(text,str) or hashlib.sha256(text.encode("utf-8")).hexdigest()!=script.get("sha256"):raise ValueError("Exact script text/hash disagree")
    if script_path is not None and Path(script_path).read_bytes()!=text.encode("utf-8"):raise ValueError("Alignment script differs from the supplied exact script")
    tokens=script_words(text);audio=measure_audio(audio_path,ffmpeg=ffmpeg,ffprobe=ffprobe)
    if data.get("audio",{}).get("sha256")!=audio["sha256"] or data["audio"].get("duration_fraction")!=audio["duration_fraction"]:raise ValueError("Alignment narration hash/duration differs from the actual audio")
    try:fps=Fraction(str(data["fps"]))
    except (KeyError,ValueError,ZeroDivisionError) as exc:raise ValueError("Alignment FPS is invalid") from exc
    if fps<=0:raise ValueError("Alignment FPS must be positive")
    basis,method=data.get("timing_basis"),data.get("method")
    if basis=="approximate_alignment" and method==METHODS["approximate"]:
        words,phrases,energy=approximate_words(tokens,audio_energy(audio_path,ffmpeg=ffmpeg),audio["duration_seconds"])
        if data.get("energy")!=energy or data.get("evidence") is not None:raise ValueError("Approximate timing evidence differs from the measured energy fallback")
    elif basis=="audio_alignment" and method in {METHODS["faster-whisper"],METHODS["whisper-cpp"]}:
        evidence=data.get("evidence")
        if not isinstance(evidence,dict):raise ValueError("Recognition alignment requires raw timestamp evidence")
        side=_resolve_record_path(evidence.get("path"),base_dir)
        if file_hash(side)!=evidence.get("sha256"):raise ValueError("Raw recognition evidence hash changed")
        proof=json.loads(side.read_text(encoding="utf-8"));engine=proof.get("engine")
        if proof.get("schema")!="mental-world-recognition-evidence/1" or engine not in {"faster-whisper","whisper-cpp"} or METHODS[engine]!=method or proof.get("audio_sha256")!=audio["sha256"] or proof.get("script_sha256")!=script["sha256"] or proof.get("initial_prompt_used") is not False:raise ValueError("Recognition evidence is not bound to this audio/script/method")
        model=proof.get("model",{})
        if model.get("local_only") is not True or model.get("engine")!=engine or not isinstance(model.get("files"),list) or not model["files"]:raise ValueError("Recognition evidence lacks local model provenance")
        for item in [*model["files"],model.get("license",{})]:
            if file_hash(_resolve_record_path(item.get("path"),base_dir))!=item.get("sha256"):raise ValueError("Local model/license evidence changed")
        words=matched_words(tokens,proof.get("recognized_words"),audio["duration_seconds"]);phrases=recognized_phrases(words)
    else:raise ValueError("Timing basis and method cannot be relabeled or promoted")
    actual=decorate(words,phrases,fps,basis)
    for name,expected in zip(("words","phrases","segments","frame_conflicts"),actual):
        if data.get(name)!=expected:raise ValueError(f"Alignment {name} differs from its measured evidence")
    return data


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if argv and argv[0]=="--_faster-worker":
        if len(argv)!=3:raise ValueError("Internal worker needs audio and model paths")
        print(json.dumps(_faster_worker(*argv[1:]),allow_nan=False));return 0
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--audio",required=True);p.add_argument("--script",required=True);p.add_argument("--output",required=True);p.add_argument("--fps",default="30")
    p.add_argument("--engine",choices=["auto",*METHODS],default="auto");p.add_argument("--model",dest="model_path");p.add_argument("--model-license");p.add_argument("--whisper-cpp");p.add_argument("--ffmpeg");p.add_argument("--ffprobe")
    args=vars(p.parse_args(argv));audio,script,output=args.pop("audio"),args.pop("script"),args.pop("output")
    report=align_audio(audio,script,output_path=output,**args)
    print(json.dumps({"status":"aligned","timing_basis":report["timing_basis"],"method":report["method"],"words":len(report["words"]),"frame_conflicts":len(report["frame_conflicts"]),"output":str(Path(output).resolve())},indent=2));return 0


if __name__=="__main__":
    try:raise SystemExit(main())
    except (ValueError,OSError,UnicodeError,subprocess.SubprocessError) as exc:
        print(json.dumps({"status":"error","message":str(exc)}),file=sys.stderr);raise SystemExit(2)
