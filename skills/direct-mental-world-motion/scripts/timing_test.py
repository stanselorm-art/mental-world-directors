#!/usr/bin/env python3
"""Exercise the bounded-v2 timing contract. Optional --audio is a 24-second fixture."""
from __future__ import annotations
import argparse
import copy
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import mock
import wave
from media_tools import MediaProbeError, tool_command
from plan_timing import TimingError, build_plan, equation_values, estimated_duration, measure_audio
from validate_timeline import validate_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audio', help='Optional real24-second narration fixture to measure and hash.')
    parser.add_argument('--output', help='JSON results path.')
    args = parser.parse_args()
    results = []

    def check(name, fn):
        try:
            fn()
            results.append({'check': name, 'status': 'passed'})
        except Exception as exc:
            results.append({'check': name, 'status': 'FAILED', 'error': str(exc)})

    def require(condition, detail='Assertion failed'):
        assert condition, detail

    def expected_error(fn, code=None):
        try:
            fn()
        except TimingError as exc:
            if code:
                require(exc.code == code, (exc.code, code))
            return
        raise AssertionError('Expected TimingError')

    for seconds, count in [(6,5),(10,8),(15,12),(24,20),(30,25),(60,50),(120,98),(180,104),(300,118),(600,160),(1800,436),(5400,1308),(7200,1744),(10800,2616)]:
        check(f'Approved140BPM case {seconds}s -> {count} shots', lambda seconds=seconds, count=count: require(equation_values(seconds,140)['rounded_shots'] == count))
    check('Zero duration pure equation returns0', lambda: require(equation_values(0,140)['rounded_shots'] == 0))
    check('Sub1.2s uses one shorter shot and explicit exception', lambda: require(equation_values('0.5')['rounded_shots'] == 1 and equation_values('0.5')['subminimum_duration_exception']))
    check('Exact decimal count boundary 24/1.2 stays20', lambda: require(Decimal(equation_values(24)['raw_value_full_precision']) == Decimal(20)))
    check('Just below24 seconds floors19, without arbitrary epsilon', lambda: require(equation_values('23.9999999999999999999999999999')['rounded_shots'] == 19))
    check('BPM120/140/180 yields116/118/120 shots at300s', lambda: require([equation_values(300,b)['rounded_shots'] for b in [120,140,180]] == [116,118,120]))
    check('BPM floor caps24s at20 shots for120/140/180', lambda: require([equation_values(24,b)['rounded_shots'] for b in [120,140,180]] == [20,20,20]))
    check('BPM120/140/180 yields1724/1744/1784 at7200s', lambda: require([equation_values(7200,b)['rounded_shots'] for b in [120,140,180]] == [1724,1744,1784]))
    check('Large duration no longer overflows production equation', lambda: require(equation_values(1_000_000)['rounded_shots'] > 0 and equation_values(1_000_000)['original_exponential_comparison']['raw_value'] is None))
    check('Extremely high BPM is safely clamped', lambda: require(equation_values(24,'1e308')['rounded_shots'] == 20))
    for invalid in [0,-1,'nan','inf','-inf',True]:
        check(f'Reject invalidBPM {invalid}', lambda invalid=invalid: expected_error(lambda: equation_values(24,invalid)))
    for invalid in [-1,'nan','inf','-inf',True]:
        check(f'Reject invalidduration {invalid}', lambda invalid=invalid: expected_error(lambda: equation_values(invalid,140)))
    check('Zero length is not a production scaffold', lambda: expected_error(lambda: estimated_duration(0)))

    plan = build_plan(estimated_duration(24), '24')
    check('24FPS produces20 actual shots and576frames', lambda: require(len(plan['shots']) == 20 and sum(s['frames'] for s in plan['shots']) == 576 and validate_manifest(plan)['status'] == 'valid'))
    plan30 = build_plan(estimated_duration(24), '30')
    check('30FPS produces20 actual shots and720frames', lambda: require(len(plan30['shots']) == 20 and sum(s['frames'] for s in plan30['shots']) == 720 and validate_manifest(plan30)['status'] == 'valid'))
    rational = build_plan(estimated_duration(24), '30000/1001', bpm_value='120.5')
    check('FractionalFPS covers the final audio fraction and retains exact BPM', lambda: require(rational['timing']['frame_count'] == 720 and rational['grid']['beat_fraction'] == '120/241' and validate_manifest(rational)['status'] == 'valid'))
    fractional_audio = build_plan(estimated_duration('3.001'), '30')
    check('Final subframe audio is covered without changing formula duration', lambda: require(fractional_audio['timing']['frame_count'] == 91 and fractional_audio['equation']['duration_seconds'] == 3.001 and validate_manifest(fractional_audio)['status'] == 'valid'))
    parametric = build_plan(estimated_duration(24), bpm_value='1e9')
    check('Very dense music grid is parametric without excessive allocation', lambda: require(parametric['grid']['events_materialized'] is False and validate_manifest(parametric)['status'] == 'valid'))
    check('Reject tempo with unrepresentable beat duration', lambda: expected_error(lambda: build_plan(estimated_duration(24), bpm_value='1e-320'), 'infeasible_tempo_grid'))
    check('Reject insufficient frame capacity', lambda: expected_error(lambda: build_plan(estimated_duration(24), '0.5'), 'infeasible_frame_capacity'))
    check('Reject large materialization without exponential overflow', lambda: expected_error(lambda: build_plan(estimated_duration(1_000_000)), 'infeasible_materialization_limit'))
    check('Reject override lacking approved reason', lambda: expected_error(lambda: build_plan(estimated_duration(24), shots_override=7), 'override_reason_required'))
    override = build_plan(estimated_duration(24), shots_override=7, override_reason='Test fixture: explicit approval.')
    check('Override preserves bounded20count and historical comparison', lambda: require(override['equation']['rounded_shots'] == 20 and len(override['shots']) == 7 and validate_manifest(override)['status'] == 'valid'))

    sections = [{'text':'An idea begins.','start_seconds':0,'end_seconds':8,'timing_basis':'authored_visual_window'}, {'text':'The idea moves.','start_seconds':8,'end_seconds':24,'timing_basis':'authored_visual_window'}]
    directed = build_plan(estimated_duration(24),'24',sections)
    allowed = ['fade','dissolve','foreground_match_cut','wipe','iris','passing']
    for i, shot in enumerate(directed['shots'][:-1]):
        shot['transition_to_next'] = {'id':allowed[i%6], 'duration_frames':min(2, shot['frames'],directed['shots'][i+1]['frames'])}
    check('20shot authored-window directed structure accepts all six operations', lambda: require(validate_manifest(directed,require_directed=True)['status'] == 'valid'))
    check('Pending transition is rejected in directed mode', lambda: require(validate_manifest(plan,require_directed=True)['status'] == 'invalid'))
    check('Reject overlapping supplied sections', lambda: expected_error(lambda: build_plan(estimated_duration(24),segments=[{'text':'A','start_seconds':0,'end_seconds':10},{'text':'B','start_seconds':9,'end_seconds':24}]),'overlapping_segments'))
    check('Reject invalid claimed timing basis', lambda: expected_error(lambda: build_plan(estimated_duration(24),segments=[{'text':'A','start_seconds':0,'end_seconds':24,'timing_basis':'invented_from_waveform'}]),'invalid_timing_basis'))
    approximate = build_plan(estimated_duration(24), segments=[{'text':'Estimated words.', 'start_seconds':0, 'end_seconds':24, 'timing_basis':'approximate_alignment'}])
    check('Approximate alignment stays explicitly approximate', lambda: require(approximate['sections'][0]['timing_basis'] == 'approximate_alignment' and validate_manifest(approximate)['status'] == 'valid'))
    check('Approximate alignment reports acoustic accuracy limitation', lambda: require(any('does not establish word recognition' in warning for warning in validate_manifest(approximate)['warnings'])))
    manual = build_plan(estimated_duration(24), segments=[{'text':'Manually aligned words.', 'start_seconds':0, 'end_seconds':24, 'timing_basis':'audio_alignment'}])
    check('Existing caller-supplied manual alignment remains accepted without claiming an imported artifact', lambda: require(validate_manifest(manual)['status'] == 'valid' and 'alignment' not in manual and 'Caller-supplied' in manual['sections'][0]['timing_provenance']))

    def mutation(name, fn, source=directed):
        def run():
            broken=copy.deepcopy(source)
            fn(broken)
            require(validate_manifest(broken,require_directed=source is directed)['status'] == 'invalid')
        check(name,run)

    mutation('Detect missing shot', lambda p:p['shots'].pop())
    mutation('Detect duplicate ID', lambda p:p['shots'][1].update(id=p['shots'][0]['id']))
    mutation('Detect frame gap', lambda p:p['shots'][1].update(start_frame=p['shots'][1]['start_frame']+1))
    mutation('Detect zero-frame shot', lambda p:p['shots'][0].update(frames=0))
    mutation('Reject event masquerading as shot', lambda p:p['shots'][0].update(kind='cue'))
    mutation('Reject unsupported transition', lambda p:p['shots'][0].update(transition_to_next='zoom'))
    mutation('Reject old formula version', lambda p:p['equation'].update(version='original-exponential'))
    mutation('Reject old89shot count', lambda p:p['equation'].update(rounded_shots=89,chosen_shots=89))
    mutation('Reject mismatched BPM metadata', lambda p:p['equation'].update(bpm=150))
    mutation('Reject mismatched music grid BPM', lambda p:p['grid'].update(bpm=120))
    mutation('Reject altered exact formula value', lambda p:p['equation'].update(raw_value_full_precision='21'))
    mutation('Reject changed source text', lambda p:p['shots'][0].update(script_text='Invented words'))
    mutation('Reject corrupt beat event', lambda p:p['grid']['beat_events'][1].update(seconds=0.7))
    mutation('Reject corrupt parametric eventcount', lambda p:p['grid'].update(beat_event_count=1),parametric)

    def exact_wav_without_any_media_executable():
        # One sample below 24 seconds changes the approved count from 20 to 19.
        # This regression catches rounded header parsing and accidental padding.
        with tempfile.TemporaryDirectory(prefix='timing no probe ') as directory:
            source = Path(directory) / 'voice master.wav'
            with wave.open(str(source), 'wb') as handle:
                handle.setparams((1, 2, 48000, 0, 'NONE', 'not compressed'))
                handle.writeframes(b'\0\0' * (24 * 48000 - 1))
            with mock.patch('media_tools.resolve_tool', return_value=None):
                actual = measure_audio(source)
                result = build_plan(actual, '24')
                require(actual['measurement']['tool'] == 'python.wave')
                require(actual['measurement']['sample_count'] == 1151999)
                require(result['equation']['rounded_shots'] == 19)
                require(result['timing']['frame_count'] == 576)
                require(validate_manifest(result, verify_audio=True)['status'] == 'valid')
    check('Exact WAV fallback preserves the one-sample formula boundary with no tools', exact_wav_without_any_media_executable)

    def windows_native_argv():
        executable = r'C:\Program Files\Media Tools\ffmpeg.exe'
        source = r'C:\Users\Editor\Film & Sound\voice master.wav'
        require(tool_command(executable, ['-i', source]) == [executable, '-i', source])
        try:
            tool_command(r'C:\Program Files\Media Tools\ffmpeg.CMD', ['-i', source])
        except MediaProbeError as exc:
            require(exc.code == 'batch_shim_unsupported')
        else:
            raise AssertionError('Shell-only Windows shim accepted')
    check('Native Windows paths remain literal argv while shell shims fail', windows_native_argv)

    if args.audio:
        audio = measure_audio(args.audio)
        measured = build_plan(audio, '24')
        check('Real24second source measures20shots576frames',lambda:require(audio['duration_seconds'] == 24 and len(measured['shots']) == 20 and measured['timing']['frame_count'] == 576))
        check('Audio SHA256 and measured duration rechecked',lambda:require(validate_manifest(measured,verify_audio=True)['status']=='valid'))
        bad = copy.deepcopy(measured)
        bad['narration']['sha256']='f'*64
        check('Changed audio hash is rejected',lambda:require(validate_manifest(bad,verify_audio=True)['status']=='invalid'))
        command=[sys.executable,str(Path(__file__).with_name('plan_timing.py')),'--audio',args.audio,'--fps','24','--bpm','140']
        completed=subprocess.run(command,capture_output=True,text=True)
        check('CLI measuredaudio output round-trip validates',lambda:require(completed.returncode==0 and validate_manifest(json.loads(completed.stdout),verify_audio=True)['status']=='valid'))

    report={'formula_version':'bounded-v2','total':len(results),'passed':sum(x['status']=='passed' for x in results),'results':results}
    payload=json.dumps(report,indent=2)+'\n'
    if args.output:
        target=Path(args.output);target.parent.mkdir(parents=True,exist_ok=True);target.write_text(payload)
    print(payload)
    return 0 if report['passed']==report['total'] else 1


if __name__=='__main__':
    raise SystemExit(main())
