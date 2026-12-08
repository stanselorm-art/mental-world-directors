#!/usr/bin/env python3
"""Derive an explicitly labelled Git navigation folder from immutable full proof.

This copies existing bytes only; it never renders or converts an image, modifies
the full proof, changes a rubric, or uploads/commits anything. The saved full ZIP
must match every original file and its Library identity. Use --write only after
the actual final films, previews, inspection notes and saved downloads exist.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tempfile
from urllib.parse import parse_qs, urlparse
import zipfile

from PIL import Image

SOURCE = '7a5a4ffb29e61f1f4b4cb60330bd17248b05f0ef'
BRANDS = ('northvale', 'voltcrate')
FRAMES = (20, 204, 240, 638, 810, 1000, 1427)
NOTICE = ('JPEG previews are lossy display derivatives for navigation. Original native '
          'images and unchanged full evidence are in the linked proof ZIP. Technical '
          'verification and sampled still inspection do not establish continuous '
          'playback, listening, factual accuracy or full-film artistic acceptance.')

def require(value, message):
    if not value: raise ValueError(message)

def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def regular(path):
    path=Path(path).absolute()
    require(not any(p.is_symlink() for p in (path,*path.parents)),'Symlink input refused: '+str(path))
    require(path.is_file(),'Missing regular file: '+str(path))
    return path

def record(path, name=None):
    path=regular(path)
    return {'path':name or str(path),'sha256':digest(path),'size_bytes':path.stat().st_size}

def relative(value):
    path=PurePosixPath(value)
    require(isinstance(value,str) and value and not path.is_absolute() and '..' not in path.parts
            and value==path.as_posix() and '\\' not in value and ':' not in value
            and not any(ord(c)<32 for c in value),'Unsafe relative name: '+str(value))
    return value

def read(path): return json.loads(regular(path).read_text())

def checked(root, row):
    path=regular(root/relative(row['path'])); actual=record(path,row['path'])
    require(all(actual[k]==row[k] for k in ('path','sha256','size_bytes')),'Evidence bytes differ: '+str(path))
    return path

def json_bytes(value): return (json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()

def library_id(url):
    parts=urlparse(url); query=parse_qs(parts.query,strict_parsing=True)
    require(parts.scheme=='https' and parts.netloc=='chatgpt.com' and parts.path=='/library'
            and not parts.fragment and set(query)=={'file_id','account_id'}
            and query['account_id']==['personal'] and len(query['file_id'])==1
            and re.fullmatch(r'libfile_[A-Za-z0-9_-]+',query['file_id'][0]),'An actual ChatGPT Library file URL is required')
    return query['file_id'][0]

def full_inventory(root):
    manifest_path=regular(root/'publication-files.json'); manifest=read(manifest_path)
    require(manifest.get('schema')=='documentary-compact-publication-files/1','Unexpected full-proof inventory schema')
    rows={}
    for row in manifest['files']:
        name=relative(row['path']); require(name not in rows,'Duplicate full-proof path'); checked(root,row); rows[name]=row
    actual=set()
    for path in root.rglob('*'):
        require(not path.is_symlink(),'Full proof contains a symlink')
        if path.is_file(): actual.add(path.relative_to(root).as_posix())
    require(actual==set(rows)|{'publication-files.json'},'Full proof has missing or unlisted files')
    rows['publication-files.json']=record(manifest_path,'publication-files.json')
    return rows

def verify_bundle(args, originals):
    path=regular(args.full_bundle_zip); identity=library_id(args.full_bundle_url); row=record(path)
    require(row['sha256']==args.full_bundle_sha256 and row['size_bytes']==args.full_bundle_bytes,'Saved full-proof ZIP differs from supplied hash/size')
    require(os.getxattr(path,'user.library-file-id').decode()==identity,'Saved ZIP Library identity does not match its supplied URL')
    with zipfile.ZipFile(path) as archive:
        infos=[i for i in archive.infolist() if not i.is_dir()]
        names=[relative(i.filename) for i in infos]; require(len(set(names))==len(names),'ZIP repeats a member')
        matches=[name for name in names if name=='publication-files.json' or name.endswith('/publication-files.json')]
        require(len(matches)==1,'ZIP needs one full-proof publication inventory')
        prefix=matches[0][:-len('publication-files.json')]
        require(set(names)=={prefix+name for name in originals},'Saved ZIP does not contain exactly the full publication')
        for info in infos:
            expected=originals[info.filename[len(prefix):]]
            require(info.file_size==expected['size_bytes'],'ZIP member size differs: '+info.filename)
            with archive.open(info) as stream:
                require(hashlib.file_digest(stream,'sha256').hexdigest()==expected['sha256'],'ZIP member bytes differ: '+info.filename)
    require(digest(path)==row['sha256'],'Saved ZIP changed while verifying')
    return {**row,'library_url':args.full_bundle_url,'library_file_id':identity,
            'member_prefix':prefix,'file_count':len(originals),'verified':'Every original member reread against exact full-proof inventory'}

def image_info(path):
    with Image.open(path) as image:
        result={'dimensions':list(image.size),'format':image.format,'mode':image.mode}; image.verify(); return result

def add_copy(files, name, source, origin='exact_full_publication_bytes', extra=None):
    relative(name); require(name not in files,'Repeated compact output: '+name)
    files[name]={'source':regular(source),'record':record(source,name),'origin':origin,**(extra or {})}

def add_json(files, name, value):
    require(name not in files,'Repeated compact output: '+name)
    payload=json_bytes(value);files[name]={'data':payload,'origin':'explicit_derived_summary',
        'record':{'path':name,'sha256':hashlib.sha256(payload).hexdigest(),'size_bytes':len(payload)}}

def add_previews(args, originals, files, bundle):
    maps=[]; seen=set(); manifests=[]
    for brand,path in [('northvale',args.northvale_previews),('voltcrate',args.voltcrate_previews),('comparison',args.comparison_previews)]:
        path=regular(path); data=read(path)
        require(data.get('schema')=='documentary-navigation-previews/1' and data.get('source_commit')==SOURCE,'Unexpected preview source/schema')
        require(data.get('size_limit_bytes')==150000,'Unexpected preview byte bound')
        if brand in BRANDS: require(data.get('brand')==brand,'Preview manifest has the wrong brand')
        require(len(data['images'])==(9 if brand in BRANDS else 1),'Incorrect preview count')
        destination=f'{brand}/navigation-preview-manifest.json' if brand in BRANDS else 'comparison-preview-manifest.json'
        add_copy(files,destination,path,'exact_preview_manifest_bytes'); manifests.append(record(path,destination))
        for field in ('spec','helper'):
            provenance=regular(data[field]['path']);require(digest(provenance)==data[field]['sha256'],'Preview provenance changed')
            name=f'preview-provenance/{brand}-spec.json' if field=='spec' else 'preview-provenance/build_navigation_previews.py'
            if name in files: require(files[name]['record']['sha256']==data[field]['sha256'],'Preview helpers differ')
            else: add_copy(files,name,provenance,'exact_preview_provenance_bytes')
        for item in data['images']:
            kind=item['kind']; source=item['source']; preview=item['preview']; name=Path(preview['path']).name
            if kind=='frame':
                match=re.fullmatch(r'frame-([0-9]{6})-preview\.jpg',name)
                require(brand in BRANDS and match is not None and int(match[1]) in FRAMES,'Unexpected frame preview')
                native=f'{brand}/frames/frame_{int(match[1]):06d}.png'; output=f'{brand}/frames/{name}'
            elif kind in ('thumbnail','flyer'):
                require(brand in BRANDS and name==kind+'-preview.jpg','Unexpected packaging preview')
                native=f'{brand}/'+('thumbnail.png' if kind=='thumbnail' else 'flyer-4x5.png');output=f'{brand}/{name}'
            else:
                require(kind=='comparison' and brand=='comparison' and re.fullmatch(r'[a-z0-9-]+-preview\.jpg',name),'Unexpected comparison preview')
                native='brand_comparison.jpg';output='brand-comparison-preview.jpg'
            require(native not in seen and native in originals,'Repeated or missing native asset');seen.add(native)
            require(all(source[k]==originals[native][k] for k in ('sha256','size_bytes')),'Preview belongs to different original bytes: '+native)
            native_info=image_info(args.full/ native)
            require(all(source[k]==native_info[k] for k in ('dimensions','format','mode')),'Native image metadata differs')
            preview_path=regular(preview['path']);require(preview_path.parent==path.parent,'Preview leaves its manifest folder')
            actual=record(preview_path); info=image_info(preview_path)
            require(all(actual[k]==preview[k] for k in ('sha256','size_bytes')) and actual['size_bytes']<=150000,'Preview bytes differ/exceed bound')
            require(info['format']=='JPEG' and all(info[k]==preview[k] for k in ('dimensions','format','mode')),'Preview image metadata differs')
            if kind=='flyer': require(info['dimensions'][0]*5==info['dimensions'][1]*4,'Flyer preview lost 4:5 aspect')
            add_copy(files,output,preview_path,'lossy_JPEG_display_derivative',{'native_source':native,'conversion_manifest':destination})
            maps.append({'brand':brand if brand in BRANDS else None,'kind':kind,
                         'original':{**{k:originals[native][k] for k in ('path','sha256','size_bytes')},**native_info,
                                     'zip_member':bundle['member_prefix']+native},
                         'display_preview':{**record(preview_path,output),**info},'conversion_manifest':destination})
    expected={'brand_comparison.jpg'}|{f'{brand}/{name}' for brand in BRANDS for name in
        ['thumbnail.png','flyer-4x5.png',*[f'frames/frame_{frame:06d}.png' for frame in FRAMES]]}
    require(seen==expected,'Preview set does not cover exactly all nineteen substituted originals')
    return maps,manifests

def readme(results,bundle,inspections,tests):
    lines=[f'# Latest documentary films — main `{SOURCE[:7]}`','',
        f'Both complete films were rendered from [source commit `{SOURCE}`](https://github.com/stanselorm-art/mental-world-directors/commit/{SOURCE}). They share the same fictional story and narration. Northvale and Voltcrate each completed all 15 pipeline stages with their own look profile.','',
        f'**[Download the full native proof ZIP]({bundle["library_url"]})** — {bundle["size_bytes"]:,} bytes. This contains the proof packet’s original showcase and packaging PNGs, the original full-size `brand_comparison.jpg`, both original brand boards, native frame indices and all unchanged full-publication records. The complete native-review sets are provided in separate archive downloads below, alongside the movies, audio and editable projects.','',
        f'ZIP SHA-256: `{bundle["sha256"]}`.','',
        '**This Git folder is a compact navigation edition.** Files ending in `-preview.jpg` are lossy JPEG display derivatives. The two `brand_board.png` files and actual 168 × 94 thumbnail PNGs remain exact originals. Full profile asset bundles, source records, measurements and rubrics also retain their original bytes.','',
        '`native-assets.json` maps every substituted image to its original path, hash, size and exact ZIP member. `full-publication-files.json` is the unchanged inventory of the full proof ZIP; `publication-files.json` inventories this compact folder. Native image paths in copied reports and frame indices refer to the full proof ZIP, not to replacement JPEGs.','',
        '## Films and measurements','',
        '| Brand | Film and editable downloads | Native picture | Integrated loudness | True peak | Loudness range |','|---|---|---|---|---|---|']
    for brand in BRANDS:
        row=results['brands'][brand]; loud=row['loudness']
        lines.append(f'| {row["brand"]} | [Download catalogue]({brand}/DOWNLOADS.md) | {row["size"][0]} × {row["size"][1]}, {row["frames"]:,} frames at {row["fps"]} fps | {loud["integrated_lufs"]:.1f} LUFS | {loud["true_peak_dbtp"]:.1f} dBTP | {loud["loudness_range_lu"]:.1f} LU |')
    lines+=['','The measurements are from each finished encoded movie. The exact loudness JSON, meter log and encode/decode report are copied below. Standalone catalogues contain the movie, audio parts, editable project and complete native-review archives with real saved-file links.','',
        '## Matched comparison preview','','![Lossy navigation preview of seven matched frame pairs](brand-comparison-preview.jpg)','',
        'The original full-size comparison is `brand_comparison.jpg` inside the full proof ZIP. Its unchanged [original comparison record](brand_comparison.json) still identifies the original image, not this JPEG display derivative.','']
    for brand in BRANDS:
        row=results['brands'][brand]; inspection=inspections[brand]
        lines += [f'## {row["brand"]}','',f'![Exact original {row["brand"]} brand board]({brand}/brand_board.png)','',
            f'[Look profile and complete assets]({brand}/look_profile.json) · [Board evidence]({brand}/brand_board.json) · [Original packaging report]({brand}/packaging-report.json)','',
            f'![Lossy {row["brand"]} thumbnail preview]({brand}/thumbnail-preview.jpg)','',
            f'![Exact original {row["brand"]} 168 × 94 thumbnail]({brand}/thumbnail-168x94.png)','',
            f'![Lossy {row["brand"]} 4:5 flyer preview]({brand}/flyer-preview.jpg)','',
            f'The native thumbnail and 4:5 flyer are `{brand}/thumbnail.png` and `{brand}/flyer-4x5.png` in the full proof ZIP.','',
            '### Seven frame previews','',
            f'[Unchanged index of the original external PNGs]({brand}/frames/index.json). The files below are display derivatives; the native 1920 × 1080 PNGs are in the full proof ZIP.','',
            '| Frame | JPEG navigation preview | Native PNG inside full proof ZIP |','|---:|---|---|']
        lines += [f'| {frame} | ![Lossy frame {frame} preview]({brand}/frames/frame-{frame:06d}-preview.jpg) | `{brand}/frames/frame_{frame:06d}.png` |' for frame in FRAMES]
        lines += ['',f'[Encoded media verification]({brand}/encode.json) · [Loudness measurement]({brand}/loudness.json) · [Raw meter log]({brand}/loudness.log) · [Actual self-score rubric]({brand}/self-score.json) · [Stage summary]({brand}/project-summary.json)','',
            f'Movie SHA-256: `{row["movie_sha256"]}`.','',
            f'**Recorded sampled-still inspection:** {len(inspection["data"]["images"])} images; status `{inspection["data"]["status"]}`. [Exact inspection note]({inspection["path"]}). {inspection["data"]["scope"]}','']
    lines+=['## Self-score rubrics','',
        'Scores and review states below are copied from the actual movie-bound rubrics. A completed render and sampled still inspection do not create an artistic score.','',
        '| Category | Northvale score / state | Voltcrate score / state |','|---|---|---|']
    rubrics={brand:results['brands'][brand]['rubric']['categories'] for brand in BRANDS}
    require([r['category'] for r in rubrics['northvale']]==[r['category'] for r in rubrics['voltcrate']],'Rubric categories differ')
    for left,right in zip(rubrics['northvale'],rubrics['voltcrate']):
        cells=[('Unscored' if row.get('score') is None else str(row['score'])+'/5')+' / '+str(row.get('review_status','unrecorded')) for row in (left,right)]
        lines.append(f'| {left["category"]} | {cells[0]} | {cells[1]} |')
    lines += ['','## Tests, execution and provenance','',
        f'The retained current regression record contains **{tests["tests"]} passing tests in {tests["suites"]} focused suites, with {tests["skipped"]} skipped**. Counts from historical reports are not added. See [test summary](test-summary.json), [source inventory](source-inventory.json), [frozen source record](source-revision.json), and [unchanged full-publication results](results.json).','',
        'Each `offline/` folder retains the actual original invocation receipts, including checkpointed and interrupted attempts. Earlier unfinished receipts remain unfinished. Successful final delivery receipts establish completed pipeline execution; source hashes, full sequential decode, exact frame timestamps, packaging checks and measured loudness establish their stated technical scope. Kernel network-denial evidence applies to the existing sandbox. It is not evidence of a fresh workstation or an independent install.','',
        'The `execution/` notes preserve recorded recovery, storage/thread/worker changes and any inactive-attempt relocation. These operational notes are not artistic approvals. The original full states and editable/native-review archives remain identified in [external-artifacts.json](external-artifacts.json) and the two saved download catalogues.','',
        '[SOURCE_NOTES.md](SOURCE_NOTES.md) retains the full proof’s original source and licence record. All included font/logo notices remain present; JPEG previews introduce no new external artwork. Their conversion settings and original-image identities are retained in the three navigation manifests and `preview-provenance/`.','',
        '## Review limits','',NOTICE,'',
        'All earlier repository evidence remains historical. No previous film’s score, review count or artistic acceptance is transferred to these movie bytes.','']
    return '\n'.join(lines)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('full','full-bundle-zip','northvale-previews','voltcrate-previews','comparison-previews','northvale-catalogue','voltcrate-catalogue','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--full-bundle-url',required=True);parser.add_argument('--full-bundle-sha256',required=True)
    parser.add_argument('--full-bundle-bytes',type=int,required=True);parser.add_argument('--write',action='store_true')
    args=parser.parse_args();args.full=args.full.absolute();args.out=args.out.absolute()
    require(not args.out.exists() and not args.out.is_relative_to(args.full),'Use a fresh output outside full proof')
    originals=full_inventory(args.full);bundle=verify_bundle(args,originals)
    results=read(args.full/'results.json')
    require(results.get('schema')=='documentary-fresh-render-publication/1' and results.get('source_commit')==SOURCE
            and results.get('status')=='both_full_films_rendered_verified_perceptual_review_not_asserted','Full proof does not identify completed current films')
    reports=read(args.full/'test-summary.json')['reports']
    require(len(reports)==1 and reports[0].get('recognized_summary')=={'tests':63,'skipped':0,'suites':5},'Current test evidence differs from the recorded 63-test scope')
    tests=reports[0]['recognized_summary']; files={}; maps,manifests=add_previews(args,originals,files,bundle)
    excluded={m['original']['path'] for m in maps}|{'README.md','publication-files.json'}
    for name,row in originals.items():
        if name in excluded:continue
        if Path(name).suffix.lower() in ('.png','.jpg','.jpeg','.webp') and not name.endswith('/brand_board.png'):
            require(row['size_bytes']<=150000,'Unexpected remaining large image: '+name)
        add_copy(files,name,args.full/name)
    add_copy(files,'full-publication-files.json',args.full/'publication-files.json')
    inspections={}
    for name in originals:
        if name.startswith('execution/') and name.endswith('.json'):
            data=read(args.full/name)
            if data.get('schema')=='documentary-sampled-still-inspection/1':
                brand=data.get('brand');require(brand in BRANDS and brand not in inspections,'Unexpected/duplicate still inspection')
                require(data.get('source_commit')==SOURCE and data.get('movie_sha256')==results['brands'][brand]['movie_sha256']
                        and isinstance(data.get('images'),list) and data.get('status') and data.get('scope'),'Still inspection binding/scope is incomplete')
                inspections[brand]={'path':name,'data':data}
    require(set(inspections)==set(BRANDS),'Both actual still-inspection notes are required')
    for brand in BRANDS:
        catalogue=regular(getattr(args,brand+'_catalogue')); text=catalogue.read_text()
        require(SOURCE in text and results['brands'][brand]['movie_sha256'] in text and '.mp4' in text,'Download catalogue belongs to another source/movie')
        urls=re.findall(r'https://chatgpt\.com/library\?[^\s)]+',text);require(len(urls)>=2,'Catalogue lacks actual saved-file links')
        for url in urls:library_id(url)
        add_copy(files,f'{brand}/DOWNLOADS.md',catalogue,'exact_saved_download_catalogue_bytes')
        summary=read(args.full/f'{brand}/project-summary.json')
        require(summary['status']=='complete' and len(summary['stages'])==15 and all(s['status']=='complete' for s in summary['stages']),'Project is not fully complete')
        require((args.full/f'{brand}/look_profile.assets').is_dir(),'Complete profile asset bundle is required')
    add_json(files,'native-assets.json',{'schema':'documentary-compact-native-assets/1','source_commit':SOURCE,
             'full_proof_bundle':bundle,'images':maps,'scope':NOTICE,
             'native_record_context':'Unchanged native image paths in copied comparison reports and frame indices refer to full_proof_bundle ZIP members. They do not identify JPEG preview bytes.'})
    add_json(files,'compact-edition.json',{'schema':'documentary-compact-navigation-edition/1','source_commit':SOURCE,
             'created_utc':datetime.now(timezone.utc).isoformat(),'full_proof_bundle':bundle,
             'full_inventory':record(args.full/'publication-files.json','full-publication-files.json'),
             'preview_manifests':manifests,'helper':record(Path(__file__).absolute()),
             'exact_original_images_retained':['northvale/brand_board.png','voltcrate/brand_board.png','northvale/thumbnail-168x94.png','voltcrate/thumbnail-168x94.png'],
             'substituted_native_images':len(maps),'scope':NOTICE})
    add_copy(files,'preview-provenance/build_compact_publication.py',Path(__file__).absolute(),'exact_compact_assembly_source_bytes')
    payload=readme(results,bundle,inspections,tests).encode()
    files['README.md']={'data':payload,'origin':'explicit_derived_summary','record':{'path':'README.md','sha256':hashlib.sha256(payload).hexdigest(),'size_bytes':len(payload)}}
    output={'status':'verified_ready_to_write','source_commit':SOURCE,'files':len(files)+1,'bytes_before_inventory':sum(row['record']['size_bytes'] for row in files.values()),'out':str(args.out),'scope':NOTICE}
    if args.write:
        args.out.parent.mkdir(parents=True,exist_ok=True);temporary=Path(tempfile.mkdtemp(prefix='.'+args.out.name+'-',dir=args.out.parent))
        try:
            inventory=[]
            for name,item in sorted(files.items()):
                target=temporary/relative(name);target.parent.mkdir(parents=True,exist_ok=True)
                if 'source' in item:shutil.copyfile(item['source'],target)
                else:target.write_bytes(item['data'])
                actual=record(target,name);require(actual==item['record'],'Compact copy differs: '+name)
                inventory.append({**actual,'origin':item['origin'],**{k:item[k] for k in ('native_source','conversion_manifest') if k in item}})
            manifest={'schema':'documentary-compact-navigation-files/1','source_commit':SOURCE,'files':inventory,
                      'scope':'Every file in this compact edition except this inventory. Exact copies, lossy display derivatives and explicit summaries are distinguished.','notice':NOTICE}
            (temporary/'publication-files.json').write_bytes(json_bytes(manifest))
            require(full_inventory(args.full)==originals,'Immutable full proof changed during assembly')
            require(not args.out.exists(),'Destination appeared during assembly');temporary.rename(args.out)
        except BaseException:
            shutil.rmtree(temporary);raise
        output.update(status='compact_navigation_edition_written',inventory=record(args.out/'publication-files.json'))
    print(json.dumps(output,indent=2))

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:
        print(json.dumps({'status':'refused','error':str(exc)}),file=sys.stderr);raise SystemExit(2)
