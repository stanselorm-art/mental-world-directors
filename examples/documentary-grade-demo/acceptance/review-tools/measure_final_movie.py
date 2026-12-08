#!/usr/bin/env python3
"""Record complete decode and signal measurements of a finished local movie."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('movie', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--motion-scripts', type=Path, required=True)
    parser.add_argument('--ffmpeg', default=shutil.which('ffmpeg'))
    args = parser.parse_args()
    movie, output = args.movie.resolve(strict=True), args.output.absolute()
    if output.exists():
        parser.error('Preserve earlier evidence; use a new output directory')
    ffmpeg = Path(args.ffmpeg).resolve(strict=True)
    scripts = args.motion_scripts.resolve(strict=True)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(scripts))
    from mix_audio import parse_ebur128

    output.mkdir(parents=True)
    movie_sha = sha(movie)
    commands = {
        'full_decode': [str(ffmpeg), '-hide_banner', '-nostdin', '-v', 'error',
                        '-xerror', '-i', str(movie), '-map', '0:v:0', '-map', '0:a:0',
                        '-f', 'null', '-'],
        'audio_ebur128': [str(ffmpeg), '-hide_banner', '-nostdin', '-i', str(movie),
                         '-map', '0:a:0', '-vn', '-sn', '-dn', '-af',
                         'ebur128=peak=true:framelog=verbose', '-f', 'null', '-'],
    }
    execution = {}
    for name, command in commands.items():
        process = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
        log = output / (name + '.log')
        log.write_text(process.stdout + process.stderr, encoding='utf-8')
        execution[name] = {'argv': command, 'exit_code': process.returncode,
                           'log': log.name, 'log_sha256': sha(log)}
        if process.returncode:
            raise RuntimeError(f'{name} failed; inspect {log}')
    measured = parse_ebur128((output / 'audio_ebur128.log').read_text())
    passed = abs(measured['integrated_lufs'] + 14) <= 1 and measured['true_peak_upper_bound_dbtp'] <= -1
    if sha(movie) != movie_sha:
        raise RuntimeError('Movie bytes changed during measurement')
    report = {
        'schema': 'mental-world-final-movie-measurement/1',
        'movie': {'path': str(movie), 'sha256': movie_sha, 'bytes': movie.stat().st_size},
        'ffmpeg': {'path': str(ffmpeg), 'sha256': sha(ffmpeg)},
        'commands': execution,
        'full_decode': 'passed',
        'audio_measurement': measured,
        'loudness_target_lufs': -14,
        'loudness_tolerance_lu': 1,
        'true_peak_ceiling_dbtp': -1,
        'audio_signal_targets_passed': passed,
        'measurement_source': 'Actual final MP4 audio stream, not the prepared WAV or a separate test encode',
        'scope': 'Complete FFmpeg video/audio decode and technical signal measurement; normal-speed visual playback and listening are unverified',
    }
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'movie_sha256': movie_sha, 'full_decode': 'passed',
                      'measurement': measured, 'signal_targets_passed': passed}))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
