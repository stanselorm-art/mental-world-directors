"""Rebuild the Northvale Tier A review selection from its exact delivered movie.

A pass establishes byte and frame identity only. Nothing here can approve the
creative treatment or turn a sample contact sheet into a native review.
"""
from argparse import ArgumentParser
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image

REPO = Path(__file__).resolve().parents[4]
REFERENCE = REPO / 'examples/documentary-demo/completion/northvale-tier-a'
sys.path.insert(0, str(REPO / 'skills/direct-mental-world-motion/scripts'))
import extract_review_evidence as evidence
from media_tools import resolve_tool, tool_command


def reference():
    """The original reviewer recorded the two independent identities."""
    spot = json.loads((REFERENCE / 'native-spot-review.json').read_text(encoding='utf-8'))
    index = REFERENCE / 'native-index.json'
    if evidence.digest(index) != spot['index_sha256']:
        raise ValueError('Wrong Tier A native index')
    data = json.loads(index.read_text(encoding='utf-8'))
    if data['source']['video_sha256'] != spot['movie_sha256']:
        raise ValueError('Spot review and index identify different renders')
    return data, spot


def decode_batch(ffmpeg, movie, work, source, rows):
    size = source['width'], source['height']
    total = source['total_frames']
    requests = [row['frame'] for row in rows]
    selection = evidence.select_expression(requests)
    filters = (f"showinfo@decoded=checksum=0,select='{selection}',"
               f"showinfo@selected=checksum=0,scale={size[0]}:{size[1]}:flags=lanczos,setsar=1")
    command = tool_command(ffmpeg, [
        '-nostdin', '-hide_banner', '-nostats', '-loglevel', 'info', '-xerror',
        '-err_detect', 'explode', '-threads', '1', '-filter_threads', '1',
        '-copyts', '-noautorotate', '-i', movie, '-map', '0:v:0', '-an', '-sn', '-dn',
        '-vf', filters, '-fps_mode', 'passthrough', '-c:v', 'png', '-pix_fmt', 'rgb24',
        '-threads', '1', '-start_number', '0', '-f', 'image2', work / '%06d.png'])
    decoded, selected, base, rate = evidence.decode_and_extract(command, work / 'decode.log', total, size)
    evidence.validate_decode(decoded, selected, requests, total, Fraction(source['fps']), base, rate)
    if len(list(work.glob('*.png'))) != len(rows):
        raise ValueError('Unexpected PNG count')
    for i, row in enumerate(rows):
        path = work / f'{i:06d}.png'
        if (row['pts'] != decoded[row['frame']]['pts'] or row['bytes'] != path.stat().st_size
                or row['sha256'] != evidence.digest(path)):
            raise ValueError(f"Frame {row['frame']} differs from the historical record")
        with Image.open(path) as picture:
            picture.load()
            if picture.format != 'PNG' or picture.mode != 'RGB' or picture.size != size:
                raise ValueError('Malformed native frame')
        yield row, path


def verify(movie, out, *, keep=False, batch=96):
    index, spot = reference()
    source, rows = index['source'], index['frames']
    if batch < 1:
        raise ValueError('Batch size must be positive')
    if evidence.digest(movie) != source['video_sha256']:
        raise ValueError('Wrong movie. Use the Northvale Tier A master named in the recorded index.')
    ffmpeg = resolve_tool('ffmpeg', required=True)
    version = subprocess.run(tool_command(ffmpeg, ['-version']), check=True,
                             capture_output=True, text=True).stdout.splitlines()[0]
    out.mkdir(parents=True, exist_ok=False)
    if keep:
        (out / 'frames').mkdir()
    identity = hashlib.sha256()
    verified = set()
    for first in range(0, len(rows), batch):
        with TemporaryDirectory(dir=out) as folder:
            for row, path in decode_batch(ffmpeg, movie, Path(folder), source, rows[first:first+batch]):
                n = row['frame']
                if n in verified:
                    raise ValueError('Repeated frame')
                verified.add(n)
                identity.update(f"{n} {row['pts']} {row['sha256']}\n".encode('ascii'))
                if keep:
                    path.rename(out / 'frames' / f'frame_{n:06d}.png')
    required = {state['frame'] for shot in index['shots'] for state in shot['states']}
    for boundary in index['boundaries']:
        start, end = boundary['extracted_inclusive_range']
        required.update(range(start, end+1))
    if required != verified or evidence.digest(movie) != source['video_sha256']:
        raise ValueError('Incomplete coverage or changed movie')
    if keep:
        (out / 'index.json').write_bytes((REFERENCE / 'native-index.json').read_bytes())
    result = {
        'scope': 'Sequential decode, timestamp validation and native PNG identity only',
        'movie_sha256': source['video_sha256'], 'native_index_sha256': spot['index_sha256'],
        'ffmpeg': version, 'decoded_frames_per_pass': source['total_frames'],
        'passes': (len(rows)+batch-1)//batch, 'fps': source['fps'],
        'dimensions': [source['width'], source['height']], 'shots': len(index['shots']),
        'complete_boundary_windows': len(index['boundaries']), 'verified_pngs': len(verified),
        'matched_png_bytes': sum(row['bytes'] for row in rows),
        'frame_pts_sha256_lines_digest': identity.hexdigest(),
        'perceptual_approval': None,
    }
    (out / 'recovery.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('movie', type=Path)
    parser.add_argument('output', type=Path, help='A new directory outside the repository')
    parser.add_argument('--keep', action='store_true', help='Keep all native PNGs and the original index')
    parser.add_argument('--batch', type=int, default=96, help='Number of PNGs to decode per pass')
    args = parser.parse_args()
    print(json.dumps(verify(args.movie.resolve(), args.output.resolve(), keep=args.keep, batch=args.batch)))
