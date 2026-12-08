"""System-Python launcher for the demo's optional original Blender 3D plates.

The complete Tier B workflow never calls this module. It prepares a local paper
texture with Pillow/NumPy before launching Blender, validates generated RGBA
files, and retains original .blend sources plus hash-bound resume records.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'skills/direct-mental-world-motion/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from compositor.textures import texture
from detect_environment import discover_blender, tool_status
from media_tools import tool_command

SCHEMA = 'mental-world-demo-3d-plates/1'
MOTIFS = ('clock', 'exploded_system', 'intake_workshop', 'desk_packet',
          'workshop_destination', 'missing_note_slot', 'conveyor_stop',
          'converging_record', 'shared_record', 'direct_route',
          'ownership_stamp', 'open_portal')


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def guard(path):
    """Reject links at the artifact or any parent before a local read/write."""
    path = Path(path).absolute()
    if any(item.is_symlink() for item in (path, *path.parents)):
        raise ValueError('Symlink is not an owned 3D artifact path: ' + str(path))
    return path


def save(path, data):
    path = Path(path)
    guard(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                prefix='.' + path.name + '.', suffix='.tmp', dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, indent=2, allow_nan=False)
            handle.write('\n'); handle.flush(); os.fsync(handle.fileno())
        guard(path)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def expected_artifacts(directory, sid):
    return [directory / (sid + suffix) for suffix in
            ('.png', '.blend', '-crop.png', '-render.json', '-input.json', '-blender.log')]


def check_plate(out, directory, hero, row):
    """A cached success needs every canonical image, source and worker record."""
    required = {'shot_id', 'motif', 'path', 'sha256', 'size', 'bbox', 'anchor', 'artifacts', 'command'}
    if not isinstance(row, dict) or set(row) != required:
        raise ValueError('Malformed completed 3D plate record')
    sid = hero['shot_id']; files = expected_artifacts(directory, sid)
    if any(row.get(key) != hero.get(key) for key in ('shot_id', 'motif', 'size', 'bbox', 'anchor')):
        raise ValueError('Completed plate geometry disagrees with the authored hero')
    if row['path'] != str(files[0].relative_to(out)):
        raise ValueError('Completed plate path is not its canonical project file')
    expected = [str(path.relative_to(out)) for path in files]
    records = row['artifacts']
    if (not isinstance(records, list) or len(records) != len(expected) or
            any(not isinstance(item, dict) or set(item) != {'path', 'sha256'} for item in records) or
            [item['path'] for item in records] != expected):
        raise ValueError('Completed plate has a missing or substituted artifact inventory')
    for path, record in zip(files, records):
        guard(path)
        if not path.is_file() or not re.fullmatch(r'[a-f0-9]{64}', str(record['sha256'])) or digest(path) != record['sha256']:
            raise ValueError('Completed 3D artifact missing or changed: ' + str(path))
    if row['sha256'] != records[0]['sha256']:
        raise ValueError('Completed hero image hash disagrees with its artifact hash')
    x0, y0, x1, y1 = hero['bbox']
    with Image.open(files[0]) as full, Image.open(files[2]) as cropped:
        full.load(); cropped.load()
        if full.mode != 'RGBA' or full.size != (1920, 1080) or cropped.mode != 'RGBA' or cropped.size != (x1 - x0, y1 - y0):
            raise ValueError('Completed 3D image geometry changed')
        expected_image = Image.new('RGBA', (1920, 1080)); expected_image.alpha_composite(cropped, (x0, y0))
        if full.tobytes() != expected_image.tobytes() or full.getchannel('A').getextrema()[1] == 0:
            raise ValueError('Completed hero no longer matches its actual cropped plate')
    with files[1].open('rb') as handle:
        if handle.read(7) != b'BLENDER':
            raise ValueError('Missing uncompressed editable Blender source header')
    config = json.loads(files[4].read_text())
    report = json.loads(files[3].read_text())
    if (config.get('motif') != hero['motif'] or config.get('bbox') != hero['bbox'] or
            config.get('size') != [x1 - x0, y1 - y0] or
            report.get('motif') != hero['motif'] or report.get('size') != config['size'] or
            report.get('engine') != 'CYCLES' or report.get('device') != 'CPU' or
            not isinstance(row['command'], list) or len(row['command']) < 6):
        raise ValueError('Completed Blender render record does not match its requested plate')


def safe_box(value):
    if (not isinstance(value, list) or len(value) != 4 or
            any(isinstance(item, bool) or not isinstance(item, int) for item in value)):
        raise ValueError('Each hero bbox must contain four integer canvas coordinates')
    x0, y0, x1, y1 = value
    if (not -1920 <= x0 < x1 <= 3840 or not -1080 <= y0 < y1 <= 2160 or
            x1 <= 0 or y1 <= 0 or x0 >= 1920 or y0 >= 1080 or
            (x1 - x0) * (y1 - y0) > 16777216):
        raise ValueError('Hero bbox must be bounded, positive and intersect the 1920x1080 canvas; deliberate overscan is allowed')
    return value


def _metadata(out, data):
    if data is None:
        data = out / 'art-metadata.json'
    if isinstance(data, (str, Path)):
        data = json.loads(Path(data).read_text(encoding='utf-8'))
    if not isinstance(data, dict) or not isinstance(data.get('heroes'), list):
        raise ValueError('Art metadata must provide heroes with exact source bboxes')
    records = data['heroes']
    if len(records) != 12:
        raise ValueError('This authored 3D example supports exactly the twelve demo heroes')
    seen = set()
    for ordinal, record in enumerate(records):
        sid = record.get('shot_id')
        if not isinstance(sid, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', sid) or sid in seen:
            raise ValueError('Hero shot IDs must be unique safe filenames')
        seen.add(sid)
        if record.get('motif') != MOTIFS[ordinal]:
            raise ValueError('Hero motifs/order differ from the authored Blender geometry')
        if record.get('size') != [1920, 1080]:
            raise ValueError('The demo uses exact full-frame 1920x1080 transparent hero planes')
        safe_box(record.get('bbox'))
    return records


def build_plates(out, plan, *, blender=None, art_metadata=None):
    """Return a plate manifest; `path` points to its saved completion record.

    out is the already prepared project root, never an arbitrary asset folder.
    The art metadata is generated by demo_art before this function is called.
    A repeated invocation resumes only matching source/geometry records.
    """
    import platform
    out = Path(out).resolve()
    if not out.is_dir():
        raise ValueError('Prepare the demo project/art before generating 3D plates')
    heroes = _metadata(out, art_metadata)
    if [row.get('id') for row in plan.get('shots', [])] != [row['shot_id'] for row in heroes]:
        raise ValueError('Plate metadata does not match the exact demo shot plan')
    candidates = discover_blender(blender, os.environ, platform.system())
    status = next((item for path in candidates if (item := tool_status('blender', path)).get('available')
                   and tuple(item.get('version_tuple') or ()) >= (4, 2, 0)), None)
    if status is None:
        raise ValueError('No compatible existing native Blender 4.2+ executable; use Tier B')
    worker = Path(__file__).with_name('blender_scene.py')
    inputs = {'heroes': heroes, 'plan': plan, 'blender': status,
              'launcher_sha256': digest(__file__), 'worker_sha256': digest(worker),
              'textures_sha256': digest(SCRIPTS / 'compositor/textures.py')}
    fingerprint = hashlib.sha256(json.dumps(inputs, sort_keys=True, allow_nan=False).encode()).hexdigest()
    directory = out / 'assets' / 'plates-3d'
    if not directory.parent.resolve().is_relative_to(out):
        raise ValueError('The prepared asset directory must stay inside the project')
    checkpoint = directory / 'checkpoint.json'
    guard(directory); guard(checkpoint)
    if directory.exists():
        if directory.is_symlink() or not checkpoint.is_file():
            raise ValueError('Existing 3D plate directory has no owned compatible checkpoint')
        progress = json.loads(checkpoint.read_text())
        if progress.get('fingerprint') != fingerprint:
            raise ValueError('3D plate inputs changed; prepare a new project/output')
        if progress.get('schema') != SCHEMA or progress.get('inputs') != inputs or not isinstance(progress.get('plates'), list):
            raise ValueError('Malformed 3D plate checkpoint')
    else:
        directory.mkdir(parents=True, exist_ok=False)
        progress = {'schema': SCHEMA, 'fingerprint': fingerprint, 'inputs': inputs, 'plates': []}
        save(checkpoint, progress)
    texture_path = directory / 'prepared-paper.png'
    guard(texture_path)
    expected_texture = texture('paper', (512, 512), seed=81932, options={'color': '#ece2d0', 'strength': .05})
    if texture_path.exists():
        with Image.open(texture_path) as existing:
            if existing.convert('RGBA').tobytes() != expected_texture.tobytes():
                raise ValueError('Prepared Blender texture changed after checkpoint')
    else:
        expected_texture.save(texture_path)
    texture_hash = digest(texture_path)
    if 'texture_sha256' in progress and progress['texture_sha256'] != texture_hash:
        raise ValueError('Prepared texture bytes changed after the checkpoint')
    progress['texture_sha256'] = texture_hash
    save(checkpoint, progress)
    if any(not isinstance(row, dict) or row.get('shot_id') != hero['shot_id']
           for row, hero in zip(progress['plates'], heroes)) or len(progress['plates']) > len(heroes):
        raise ValueError('Completed plate records must be the exact ordered hero prefix')
    recorded = {row['shot_id']: row for row in progress['plates']}
    def check_sources():
        for path, expected in ((Path(__file__), inputs['launcher_sha256']), (worker, inputs['worker_sha256']),
                               (SCRIPTS / 'compositor/textures.py', inputs['textures_sha256']), (texture_path, texture_hash)):
            guard(path)
            if digest(path) != expected:
                raise ValueError('3D source or prepared texture changed during rendering: ' + str(path))
    for hero in heroes:
        sid = hero['shot_id']
        check_sources()
        if sid in recorded:
            check_plate(out, directory, hero, recorded[sid])
            continue
        for path in expected_artifacts(directory, sid):
            guard(path)
        x0, y0, x1, y1 = hero['bbox']
        config = {'motif': hero['motif'], 'size': [x1 - x0, y1 - y0], 'bbox': hero['bbox'],
                  'texture': str(texture_path), 'samples': 48, 'threads': 2,
                  'output': str(directory / (sid + '-crop.png')),
                  'blend': str(directory / (sid + '.blend')),
                  'report': str(directory / (sid + '-render.json'))}
        config_path = directory / (sid + '-input.json'); save(config_path, config)
        command = tool_command(status['path'], ['--background', '--factory-startup', '--disable-autoexec', '--python-exit-code', '2',
                                                '--python', worker, '--', config_path])
        log = directory / (sid + '-blender.log')
        with log.open('wb') as handle:
            result = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT, timeout=300, check=False, shell=False)
        if result.returncode:
            raise RuntimeError(f'Blender failed for {sid}; inspect {log}')
        check_sources()
        for path in expected_artifacts(directory, sid):
            guard(path)
        with Image.open(config['output']) as cropped:
            cropped.load()
            if cropped.size != tuple(config['size']) or cropped.mode != 'RGBA':
                raise ValueError('Blender output is not the requested native RGBA plate')
            if cropped.getchannel('A').getextrema()[1] == 0:
                raise ValueError('Blender returned an empty hero plate')
            canvas = Image.new('RGBA', (1920, 1080))
            canvas.alpha_composite(cropped, (x0, y0))
        final = directory / (sid + '.png'); canvas.save(final)
        artifacts = []
        for path in (final, Path(config['blend']), Path(config['output']), Path(config['report']), config_path, log):
            artifacts.append({'path': str(path.relative_to(out)), 'sha256': digest(path)})
        row = {'shot_id': sid, 'motif': hero['motif'], 'path': str(final.relative_to(out)),
               'sha256': digest(final), 'size': [1920, 1080], 'bbox': hero['bbox'],
               'anchor': hero.get('anchor'), 'artifacts': artifacts, 'command': command}
        check_plate(out, directory, hero, row)
        progress['plates'].append(row); save(checkpoint, progress)
    check_sources()
    for hero, row in zip(heroes, progress['plates']):
        check_plate(out, directory, hero, row)
    result = {**progress, 'project_root': str(out), 'status': 'rendered_review_required', 'quality_pass': None,
              'tier': 'A', 'plate_kind': 'original_static_3d_geometry',
              'texture': {'path': str(texture_path.relative_to(out)), 'sha256': texture_hash},
              'motion_scope': 'Independent animated 2.5D layers and temporal supersampling move these static 3D plates.',
              'lighting_review': 'Area lights follow the per-hero target. Inspect every actual shot; metadata is not a lighting pass.'}
    manifest = directory / 'plates.json'; save(manifest, result)
    return {**result, 'path': str(manifest)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='Existing prepared demo project')
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--art-metadata', type=Path)
    parser.add_argument('--blender', help='Existing native Blender executable')
    args = parser.parse_args()
    try:
        result = build_plates(args.out, json.loads(args.plan.read_text()), blender=args.blender, art_metadata=args.art_metadata)
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(2, str(exc) + '\n')
    print(json.dumps({'status': result['status'], 'path': result['path'], 'plates': len(result['plates'])}))


if __name__ == '__main__':
    main()
