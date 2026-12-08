#!/usr/bin/env python3
"""Create small, explicitly lossy repository navigation images from verified outputs.

This auxiliary export helper never changes a film, native proof image, or renderer.
The JSON spec supplies source paths, expected SHA-256 values, and output names.
Kinds are frame, thumbnail, flyer, or comparison; any brand may use the helper.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import shutil

from PIL import Image, __version__ as PILLOW_VERSION

SCOPE = (
    'Lossy display derivatives for repository navigation only. These previews are '
    'not native originals or native-quality proof. Exact source images remain '
    'unchanged and must be delivered separately with their recorded hashes.'
)
LIMIT = 150000
WIDTHS = {
    'frame': (1280, 960, 800, 640, 480, 320),
    'thumbnail': (1280, 960, 800, 640, 480, 320),
    'flyer': (1080, 960, 864, 800, 720, 640, 512, 400, 320, 256),
    'comparison': (1280, 1120, 960, 800, 640, 480, 320, 240),
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def image_record(path, data):
    with Image.open(io.BytesIO(data)) as image:
        image.load()
        dimensions, mode, image_format = list(image.size), image.mode, image.format
    return {
        'path': str(path), 'sha256': sha256(data), 'size_bytes': len(data),
        'dimensions': dimensions, 'mode': mode, 'format': image_format,
        'git_blob_sha': hashlib.sha1(
            ('blob ' + str(len(data)) + '\0').encode() + data
        ).hexdigest(),
    }


def convert(entry, output):
    source = Path(entry['source']).resolve(strict=True)
    original = source.read_bytes()
    if sha256(original) != entry['source_sha256']:
        raise ValueError(f'Unexpected original hash: {source}')
    kind, name = entry['kind'], entry['filename']
    if kind not in WIDTHS or not re.fullmatch(r'[a-z0-9][a-z0-9-]*-preview\.jpg', name):
        raise ValueError('Unsupported kind or non-preview output filename')
    target = output / name
    if target.exists():
        raise FileExistsError(target)
    source_info = image_record(source, original)
    source_size = tuple(source_info['dimensions'])
    if kind == 'flyer' and source_size[0] * 5 != source_size[1] * 4:
        raise ValueError('Original flyer must be exactly 4:5')
    settings = {
        'library': 'Pillow', 'library_version': PILLOW_VERSION,
        'mode': 'RGB', 'quality': 80, 'optimize': True,
        'progressive': False, 'subsampling': 2, 'resize_filter': 'LANCZOS',
        'maximum_preview_bytes': LIMIT,
    }
    attempts = []
    if entry.get('reuse_preview'):
        reuse = entry['reuse_preview']
        retained = Path(reuse['path']).resolve(strict=True)
        data = retained.read_bytes()
        if sha256(data) != reuse['sha256']:
            raise ValueError('Previously verified preview changed')
        manifest = json.loads(Path(reuse['manifest']).read_text())
        if manifest['source']['sha256'] != source_info['sha256']:
            raise ValueError('Reused preview belongs to another source')
        if manifest['preview']['sha256'] != sha256(data):
            raise ValueError('Reused preview does not match its manifest')
        settings.update(manifest['conversion'])
        attempts = settings.pop('attempts', [])
        settings['operation'] = 'Byte-identical copy of previously verified preview'
        settings['reused_preview_manifest'] = str(Path(reuse['manifest']).resolve())
    else:
        with Image.open(io.BytesIO(original)) as image:
            image.load()
            if 'A' in image.getbands() and image.getchannel('A').getextrema() != (255, 255):
                raise ValueError('Transparent source needs an explicit background; no invented brand colour')
            image = image.convert('RGB')
            divisor = math.gcd(*source_size)
            unit_width, unit_height = source_size[0] // divisor, source_size[1] // divisor
            seen = set()
            for requested in WIDTHS[kind]:
                width = min(requested, source_size[0])
                if unit_width <= width:
                    multiplier = width // unit_width
                    size = (multiplier * unit_width, multiplier * unit_height)
                else:
                    size = (width, max(1, round(width * source_size[1] / source_size[0])))
                if size in seen:
                    continue
                seen.add(size)
                if kind == 'flyer' and size[0] * 5 != size[1] * 4:
                    raise ValueError('Preview flyer aspect changed')
                preview = image if size == source_size else image.resize(size, Image.Resampling.LANCZOS)
                stream = io.BytesIO()
                preview.save(stream, format='JPEG', quality=80, optimize=True,
                             progressive=False, subsampling=2)
                data = stream.getvalue()
                attempts.append({'dimensions': list(size), 'size_bytes': len(data)})
                if len(data) <= LIMIT:
                    break
            else:
                raise ValueError(f'No sufficiently small preview: {source}')
        settings['operation'] = 'JPEG export of exact verified source; no new content'
    if len(data) > LIMIT:
        raise ValueError('Preview exceeds upload bound')
    preview_info = image_record(target, data)
    if preview_info['format'] != 'JPEG':
        raise ValueError('Preview is not a JPEG')
    if kind == 'flyer' and preview_info['dimensions'][0] * 5 != preview_info['dimensions'][1] * 4:
        raise ValueError('Encoded flyer is not 4:5')
    with target.open('xb') as stream:
        stream.write(data)
    if source.read_bytes() != original:
        raise RuntimeError('Original changed during conversion')
    return {
        'kind': kind, 'source': source_info, 'preview': preview_info,
        'conversion': settings, 'attempts': attempts, 'scope': SCOPE,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    spec_bytes = args.spec.read_bytes()
    spec = json.loads(spec_bytes)
    if not re.fullmatch(r'[0-9a-f]{40}', spec['source_commit']):
        raise ValueError('An exact source commit is required')
    args.out.mkdir(parents=True, exist_ok=False)
    rows = [convert(entry, args.out.resolve()) for entry in spec['images']]
    manifest = {
        'schema': 'documentary-navigation-previews/1',
        'source_commit': spec['source_commit'], 'brand': spec.get('brand'),
        'scope': SCOPE, 'size_limit_bytes': LIMIT,
        'spec': {'path': str(args.spec.resolve()), 'sha256': sha256(spec_bytes)},
        'helper': {'path': str(Path(__file__).resolve()), 'sha256': sha256(Path(__file__).read_bytes())},
        'images': rows,
    }
    with (args.out / 'preview-manifest.json').open('x') as stream:
        json.dump(manifest, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'status': 'previews_verified', 'out': str(args.out),
                      'count': len(rows), 'total_bytes': sum(r['preview']['size_bytes'] for r in rows),
                      'previews': [{'filename': Path(r['preview']['path']).name,
                                    'dimensions': r['preview']['dimensions'],
                                    'bytes': r['preview']['size_bytes'],
                                    'git_blob_sha': r['preview']['git_blob_sha']} for r in rows]}, indent=2))


if __name__ == '__main__':
    main()
