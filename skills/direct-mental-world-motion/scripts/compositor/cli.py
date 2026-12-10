# Adapted from 99phx/documentary-collage-motion at c2c32f4 (MIT, Paul Dantas)
# skills/documentary-collage-motion/references/01-motion-and-easing.md
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md
"""Local atomic frame rendering, content-addressed resume and verified delivery."""
# Cadence/finishing manifests expose actual local evaluation of recipes from
# 99phx/documentary-collage-motion c2c32f4f26680fad736008cfea066403c24473c7,
# skills/documentary-collage-motion/references/02-colors-and-looks.md,
# references/04-cutout-and-rotoscoping.md,
# references/07-production-playbook-and-gotchas.md and scripts/style_grade.py.
# Copyright (c) 2026 Paul Dantas. MIT; retained notice:
# third_party/documentary-collage-motion/LICENSE. Manifest IO and exact-clock
# accounting are original code; no upstream hosted runtime is invoked.
from __future__ import annotations
import argparse
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from PIL import Image
from .renderer import Renderer, fingerprint
from .finishing import DEFAULT_FINISHING, resolved_settings
from .profile_skin import profile_evidence
from .render_parallel import write_rendered_frame, render_frames, ParallelTimeBudgetExpired
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import media_tools
from media_tools import resolve_tool, tool_command, parse_ffmpeg_info


class TimeBudgetExpired(RuntimeError):
    """A checkpointed stop, never a successful full delivery."""


def remaining(deadline):
    if deadline is None:return None
    value=deadline-time.monotonic()
    if value<=0:raise TimeBudgetExpired('Time budget exhausted; resume the saved frames')
    return value


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()


def atomic_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    name=None
    try:
        with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,encoding='utf-8') as f:
            name=Path(f.name);json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if name:name.unlink(missing_ok=True)


def frame_name(frame):return f'frames/frame_{frame:08d}.png'


def atomic_frame(path,image):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix='.png',delete=False) as f:name=Path(f.name)
    try:
        image.save(name,format='PNG',compress_level=3);os.replace(name,path)
    finally:name.unlink(missing_ok=True)
    return {'sha256':digest(path),'width':image.width,'height':image.height,'size_bytes':path.stat().st_size}


def frame_valid(out,frame,record,size):
    if not isinstance(record,dict) or record.get('file')!=frame_name(frame):return False
    path=out/frame_name(frame)
    try:
        if path.is_symlink() or not path.is_file() or digest(path)!=record.get('sha256'):return False
        with Image.open(path) as im:
            if im.size!=size or im.mode!='RGB' or im.format!='PNG':return False
            im.verify()
        return (record.get('width'),record.get('height'))==size
    except (OSError,ValueError,SyntaxError):return False


def resolved_finishing(scene,scale):
    settings=resolved_settings(scene.get('finishing',{}))
    settings['delivery_scale']=scale
    return settings


def run(command,log,timeout=None):
    if Path(log).is_symlink():raise ValueError('Output logs cannot be symlinks')
    with Path(log).open('w',encoding='utf-8') as f:
        try:p=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=f,timeout=timeout,shell=False)
        except subprocess.TimeoutExpired as exc:raise TimeBudgetExpired(f'Time budget interrupted subprocess; see {log}') from exc
    if p.returncode:raise ValueError(f'Process failed ({p.returncode}); inspect {log}')


def verify_video(path,ffmpeg,frames,fps,size,log,deadline=None):
    command=tool_command(ffmpeg,['-hide_banner','-nostdin','-i',path,'-map','0:v:0','-an','-sn','-vf','showinfo=checksum=0','-fps_mode','passthrough','-f','null','-'])
    run(command,log,remaining(deadline))
    count=0;first=None;tb=None;rate=None;colors=0
    for line in Path(log).read_text(errors='replace').splitlines():
        if 'showinfo' not in line:continue
        c=re.search(r'config in time_base:\s*(\d+/\d+),\s*frame_rate:\s*(\d+/\d+)',line)
        if c:
            new_tb,new_rate=map(Fraction,c.groups())
            if tb is not None and (new_tb,new_rate)!=(tb,rate):raise ValueError('Decode changed its time base or frame rate')
            tb,rate=new_tb,new_rate
        if 'color_range:' in line:
            expected={'color_range':'tv','color_space':'bt709','color_primaries':'bt709','color_trc':'bt709'}
            if any(re.search(r'\b'+key+r':'+value+r'\b',line) is None for key,value in expected.items()):raise ValueError('Decoded BT.709/range metadata mismatch')
            colors+=1
        m=re.search(r'\bn:\s*(\d+)\s+pts:\s*(-?\d+)',line)
        if not m:continue
        index,pts=map(int,m.groups());first=pts if first is None else first
        wh=re.search(r'\bs:(\d+)x(\d+)\b',line);sar=re.search(r'\bsar:(\d+)/(\d+)\b',line)
        if index!=count or first!=0 or tb is None or rate!=fps or (pts-first)*tb!=Fraction(index)/fps:raise ValueError('Decoded PTS/FPS grid mismatch')
        if not wh or tuple(map(int,wh.groups()))!=size or not sar or Fraction(int(sar[1]),int(sar[2]))!=1 or 'fmt:yuv420p' not in line:raise ValueError('Decoded dimensions/SAR/pixel format mismatch')
        count+=1
    if count!=frames or colors!=frames:raise ValueError(f'Decoded {count} frames/{colors} color records; expected {frames}')
    return {'method':'full_sequential_decode','decoded_frames':count,'fps':str(fps),'size':list(size),'pts_verified':True,'square_pixels':True,'bt709_verified':True,'command':command}


def encoded_metadata(path,ffmpeg,ffprobe,decode_log,deadline):
    executable=media_tools.resolve_tool('ffprobe',ffprobe)
    if executable:
        command=tool_command(executable,['-v','error','-show_streams','-show_format','-of','json',path])
        try:result=subprocess.run(command,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=remaining(deadline),shell=False)
        except subprocess.TimeoutExpired as exc:raise TimeBudgetExpired('Time budget interrupted metadata verification') from exc
        if result.returncode:raise ValueError('FFprobe could not verify encoded media')
        metadata=json.loads(result.stdout);metadata['measurement']={'tool':'ffprobe','tool_path':executable,'command':command}
        return metadata
    info=parse_ffmpeg_info(Path(decode_log).read_text(errors='replace'))
    return {'streams':info['streams'],'measurement':{'tool':'ffmpeg','method':'full_decode_input_header','notice':'Rounded header duration is not exact frame evidence; see decode PTS and frame count.'}}


def verify_audio(path,ffmpeg,log,deadline):
    command=tool_command(ffmpeg,['-hide_banner','-nostdin','-i',path,'-map','0:a:0','-vn','-af','ashowinfo','-f','null','-'])
    run(command,log,remaining(deadline));count=0;samples=0
    for line in Path(log).read_text(errors='replace').splitlines():
        if 'ashowinfo' not in line:continue
        item=re.search(r'\bn:(\d+)\s+pts:(-?\d+).*?\brate:(\d+).*?\bnb_samples:(\d+)',line)
        if not item:continue
        index,pts,rate,n=map(int,item.groups())
        if index!=count or rate!=48000 or pts!=samples:raise ValueError('Decoded AAC samples are not contiguous from sample zero at 48 kHz')
        count+=1;samples+=n
    if count==0:raise ValueError('No decoded audio samples')
    return {'method':'full_sequential_audio_decode','sample_rate':48000,'decoded_sample_frames':samples,'frames':count,'command':command,'notice':'AAC codec padding can extend decoded samples beyond the authored PCM length.'}


def faststart(path):
    atoms={};length=Path(path).stat().st_size
    with Path(path).open('rb') as f:
        while f.tell()+8<=length:
            position=f.tell();head=f.read(8);size=int.from_bytes(head[:4],'big');kind=head[4:]
            if size==1:size=int.from_bytes(f.read(8),'big')
            if size==0:size=length-position
            if size<8 or position+size>length:break
            atoms.setdefault(kind,position);f.seek(position+size)
    return b'moov'in atoms and b'mdat'in atoms and atoms[b'moov']<atoms[b'mdat']


def encode(out,renderer,*,audio=None,ffmpeg=None,ffprobe=None,crf=16,destination=None,deadline=None,previous_encode=None):
    if type(crf)is not int or not 14<=crf<=18:raise ValueError('CRF must be 14–18')
    if any(x%2 for x in renderer.size):raise ValueError('H.264 yuv420p requires even output dimensions')
    ffmpeg=resolve_tool('ffmpeg',ffmpeg,required=True)
    target=Path(destination) if destination else out/'film.mp4'
    if not target.is_absolute():target=out/target
    if target.suffix.lower()!='.mp4':raise ValueError('Encoded destination must have the .mp4 extension')
    if target.is_symlink() or any(p.is_symlink() for p in target.parents if p!=out.parent):raise ValueError('Encoded destination cannot traverse symlinks')
    target=target.resolve()
    if audio and target==Path(audio).resolve():raise ValueError('Encoded destination cannot replace its audio input')
    if target.exists() and (not previous_encode or Path(previous_encode.get('path','')).resolve()!=target or digest(target)!=previous_encode.get('sha256')):raise ValueError('Existing destination is not a verified prior export; use a new filename')
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent,prefix='.'+target.stem+'-',suffix='.partial.mp4',delete=False) as f:temp=Path(f.name)
    duration=Fraction(renderer.scene['total_frames'])/renderer.fps
    args=['-hide_banner','-nostdin','-y','-framerate',str(renderer.fps),'-start_number','0','-i',out/'frames/frame_%08d.png']
    if audio:args+=['-i',audio]
    args+=['-map','0:v:0','-frames:v',str(renderer.scene['total_frames']),'-vf','scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p,setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709','-c:v','libx264','-profile:v','high','-crf',str(crf),'-preset','medium','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709']
    if audio:args+=['-map','1:a:0','-af','aresample=48000,apad','-ac','2','-t',str(float(duration)),'-c:a','aac','-b:a','320k']
    else:args+=['-an']
    args+=['-movflags','+faststart',temp]
    command=tool_command(ffmpeg,args)
    try:
        run(command,out/'encode.log',remaining(deadline))
        evidence=verify_video(temp,ffmpeg,renderer.scene['total_frames'],renderer.fps,renderer.size,out/'decode.log',deadline)
        metadata=encoded_metadata(temp,ffmpeg,ffprobe,out/'decode.log',deadline)
        streams=metadata.get('streams',[]);video=[s for s in streams if s.get('codec_type')=='video'];sound=[s for s in streams if s.get('codec_type')=='audio']
        if len(video)!=1:raise ValueError('Export must contain exactly one video stream')
        stream=video[0]
        if metadata['measurement']['tool']=='ffprobe':
            for key,wanted in [('codec_name','h264'),('profile','High'),('pix_fmt','yuv420p'),('color_space','bt709'),('color_transfer','bt709'),('color_primaries','bt709'),('color_range','tv')]:
                if stream.get(key)!=wanted:raise ValueError(f'Encoded {key} differs from {wanted}')
        elif stream.get('codec_name')!='h264' or '(High)' not in stream.get('header',''):raise ValueError('Encoded video is not H.264 High')
        if bool(sound)!=bool(audio) or len(sound)>1:raise ValueError('Encoded audio presence differs from request')
        if audio and (sound[0].get('codec_name')!='aac' or int(sound[0].get('sample_rate',0))!=48000):raise ValueError('Encoded audio is not AAC at 48 kHz')
        audio_evidence=verify_audio(temp,ffmpeg,out/'audio_decode.log',deadline) if audio else None
        if not faststart(temp):raise ValueError('Encoded file is missing verified faststart layout')
        remaining(deadline);os.replace(temp,target)
        return {'path':str(target),'sha256':digest(target),'command':command,'decode':evidence,'audio_decode':audio_evidence,'metadata':metadata,'faststart':True,'audio_supplied':bool(audio),'crf':crf,'status':'complete'}
    finally:temp.unlink(missing_ok=True)


def render_project(scene_path,out,*,start=0,end=None,chunk_frames=30,resume=False,preview=False,subframes=None,time_limit_seconds=None,encode_video=False,audio=None,ffmpeg=None,ffprobe=None,crf=16,workers=1):
    scene_path=Path(scene_path).resolve();scene=json.loads(scene_path.read_text());root=scene_path.parent
    scale=.25 if preview else 1
    renderer=Renderer(scene,root,scale=scale,subframes=subframes)
    if type(workers) is not int or not 1<=workers<=8:raise ValueError('workers must be an explicit integer in 1–8')
    total=scene['total_frames'];end=total if end is None else end
    if any(type(v)is not int for v in (start,end,chunk_frames)) or not 0<=start<end<=total or not 1<=chunk_frames<=60*renderer.fps:raise ValueError('Invalid global half-open range or chunk >60s')
    if time_limit_seconds is not None and (isinstance(time_limit_seconds,bool) or not math.isfinite(time_limit_seconds) or time_limit_seconds<=0):raise ValueError('Time budget must be positive')
    out=Path(out).absolute()
    if out.is_symlink() or (out/'frames').is_symlink():raise ValueError('Output and frames directories cannot be symlinks')
    key,payload=fingerprint(scene,root,scale,renderer.subframes)
    picture_fingerprint=key
    # Encoding audio is also an immutable input, even when kept outside scene JSON.
    audio=Path(audio).resolve() if audio else None
    if audio:
        payload['delivery_audio']={'path':str(audio),'sha256':digest(audio)}
        key=hashlib.sha256(json.dumps(payload,sort_keys=True,allow_nan=False).encode()).hexdigest()
    checkpoint=out/'checkpoint.json';records={};old={}
    for p in (checkpoint,out/'finishing.json',out/'render_manifest.json',out/'preview_manifest.json',out/'encode.log',out/'decode.log',out/'audio_decode.log'):
        if p.is_symlink():raise ValueError('Output metadata/logs cannot be a symlink')
    if out.exists() and any(out.iterdir()):
        if not resume or not checkpoint.is_file():raise ValueError('Use a new output folder, or --resume with its matching checkpoint')
        old=json.loads(checkpoint.read_text())
        if not isinstance(old,dict) or old.get('schema')!='mental-world-render/1' or not isinstance(old.get('frames'),dict):raise ValueError('Unsupported or malformed render checkpoint')
        if old.get('fingerprint')!=key:raise ValueError('Inputs changed; preserve this render and use a new --out')
        for text,record in old.get('frames',{}).items():
            if not text.isdigit() or str(int(text))!=text or not 0<=int(text)<total:raise ValueError('Invalid checkpoint frame index')
            if frame_valid(out,int(text),record,renderer.size):records[text]=record
    out.mkdir(parents=True,exist_ok=True)
    for p in (checkpoint,out/'finishing.json',out/'render_manifest.json',out/'preview_manifest.json'):
        if p.is_symlink():raise ValueError('Output metadata cannot be a symlink')
    report={'schema':'mental-world-render/1','fingerprint':key,'inputs':payload,'scene_path':str(scene_path),'fps':str(renderer.fps),'total_frames':total,'actual_size':list(renderer.size),'delivery_role':'preview' if preview else 'master','frames':records,'requested_range':[start,end],'chunk_frames':chunk_frames,'status':'incomplete','stop_reason':'rendering','execution':{'workers':workers,'checkpoint_writer':'parent','frame_tasks':'one real global frame, with unchanged temporal samples and finishing'}}
    if renderer.image_sequences.sequences:
        report['image_sequences']=renderer.image_sequences.describe()
    if renderer.cadence.enabled:
        report['cadence']=renderer.cadence.describe()
        report['cadence']['planned_update_frames']=renderer.cadence.update_frames()
        report['execution']['frame_tasks']='One output frame from its exact retained, smoothly supersampled and finished source raster; discarded source frames need not be rendered'
    previous_encode=old.get('encode',old.get('previous_encode'))
    if previous_encode:report['previous_encode']=previous_encode
    def checkpoint_now():
        report['completed_frame_count']=len(records)
        report['source_metadata']={**old.get('source_metadata',{}),**renderer.source_metadata}
        report['source_metadata_scope']='Last collected source-plane diagnostics per layer definition. Each frame also records actual temporal samples and its used source diagnostics; these are not a screen-space review.'
        if renderer.cadence.enabled:
            clocks=[row['evidence']['cadence'] for row in records.values()]
            report['cadence']['completed_output_frames']=len(records)
            report['cadence']['used_source_frames']=sorted({row['source_frame'] for row in clocks})
            report['cadence']['evaluated_source_frames']=sorted({row['evaluated_source_frame'] for row in clocks if row['evaluated_source_frame'] is not None})
            report['cadence']['top_level_source_evaluations']=sum(row['source_evaluation']=='evaluated_retained_source' for row in clocks)
            report['cadence']['finished_raster_cache_reuses']=sum(row['source_evaluation']=='reused_finished_raster' for row in clocks)
            report['cadence']['measurement_scope']='Per-output task records; nested tear snapshot evaluations are separately recorded in each execution evidence, not counted as top-level source evaluations'
        atomic_json(checkpoint,report)
        atomic_json(out/('preview_manifest.json' if preview else 'render_manifest.json'),report)
    report['look_profile']=profile_evidence(renderer.profile)
    finish_report={'schema':'mental-world-finishing/1','fingerprint':key,'settings':resolved_finishing(renderer.scene,scale),'motion_blur':{'method':'temporal_supersampling','subframes':renderer.subframes,'shutter_frames':renderer.shutter},'brand_grade_report':renderer.brand_grade_report,'look_profile':report['look_profile']}
    if renderer.cadence.enabled:finish_report['cadence']=renderer.cadence.describe()
    if renderer.profile is not None and renderer.profile.get('look_preset')=='era_split':
        finish_report['era_split']=deepcopy(renderer.profile['era_split'])
        finish_report['settings_scope']='Initial chapter settings; exact active chapter selected at each retained source frame'
    atomic_json(out/'finishing.json',finish_report)
    checkpoint_now();deadline=time.monotonic()+time_limit_seconds if time_limit_seconds else None
    try:
        if workers==1:
            for frame in range(start,end):
                if deadline and time.monotonic()>=deadline:report['stop_reason']='time_budget';break
                if str(frame) not in records:
                    records[str(frame)]=write_rendered_frame(renderer,out,frame)
                if (frame-start+1)%chunk_frames==0:checkpoint_now()
            else:report['stop_reason']='requested_range_completed'
        else:
            missing=[frame for frame in range(start,end) if str(frame) not in records]
            for count,(frame,row) in enumerate(render_frames(scene,root,out,missing,scale=scale,subframes=renderer.subframes,workers=workers,expected_fingerprint=picture_fingerprint,deadline=deadline),1):
                records[str(frame)]=row
                renderer.source_metadata.update(row['evidence']['source_metadata'])
                if count%chunk_frames==0:checkpoint_now()
            report['stop_reason']='requested_range_completed'
        if fingerprint(scene,root,scale,renderer.subframes)[0] != fingerprint(json.loads(scene_path.read_text()),root,scale,renderer.subframes)[0]:raise ValueError('Scene input changed during rendering')
        # Verify actual asset/code hashes against the initial immutable snapshot.
        current=fingerprint(scene,root,scale,renderer.subframes)[1]
        if audio:current['delivery_audio']={'path':str(audio),'sha256':digest(audio)}
        if current!=payload:raise ValueError('Assets or renderer changed during rendering; use a new output')
        if len(records)==total and report['stop_reason']=='requested_range_completed':
            if encode_video:
                report['encode']=encode(out,renderer,audio=audio,ffmpeg=ffmpeg,ffprobe=ffprobe,crf=crf,destination=encode_video if isinstance(encode_video,str) else None,deadline=deadline,previous_encode=previous_encode)
                current=fingerprint(json.loads(scene_path.read_text()),root,scale,renderer.subframes)[1]
                if audio:current['delivery_audio']={'path':str(audio),'sha256':digest(audio)}
                if current!=payload:raise ValueError('Inputs changed during encoding; this export cannot be certified')
                for text,record in records.items():
                    remaining(deadline)
                    if not frame_valid(out,int(text),record,renderer.size):raise ValueError('A rendered frame changed during encoding')
            report['status']='complete'
        elif encode_video and report['stop_reason']!='time_budget':raise ValueError('Encoding requires every master frame; resume missing ranges first')
    except (TimeBudgetExpired,ParallelTimeBudgetExpired) as exc:
        report['status']='incomplete';report['stop_reason']='time_budget';report['notice']=str(exc)
    except BaseException as exc:
        report['status']='incomplete';report['error']=str(exc);checkpoint_now();raise
    finally:checkpoint_now()
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scene');p.add_argument('--out',required=True)
    p.add_argument('--start',type=int,default=0);p.add_argument('--end',type=int);p.add_argument('--chunk-frames',type=int,default=30);p.add_argument('--resume',action='store_true');p.add_argument('--preview',action='store_true');p.add_argument('--subframes',type=int);p.add_argument('--time-limit-seconds',type=float);p.add_argument('--encode',nargs='?',const=True,default=False);p.add_argument('--audio');p.add_argument('--ffmpeg');p.add_argument('--ffprobe');p.add_argument('--crf',type=int,default=16);p.add_argument('--workers',type=int,default=1)
    a=p.parse_args()
    try:
        r=render_project(a.scene,a.out,start=a.start,end=a.end,chunk_frames=a.chunk_frames,resume=a.resume,preview=a.preview,subframes=a.subframes,time_limit_seconds=a.time_limit_seconds,encode_video=a.encode,audio=a.audio,ffmpeg=a.ffmpeg,ffprobe=a.ffprobe,crf=a.crf,workers=a.workers)
        print(json.dumps({k:r[k] for k in ('status','delivery_role','actual_size','completed_frame_count','total_frames','stop_reason')},indent=2));return 0 if r['stop_reason']=='requested_range_completed' else 3
    except (ValueError,OSError,subprocess.SubprocessError) as exc:p.exit(2,f'{exc}\n')


if __name__=='__main__':raise SystemExit(main())
