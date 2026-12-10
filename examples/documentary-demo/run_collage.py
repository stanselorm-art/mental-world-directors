"""Render and inspect the 30 fps collage edition of Aster Relay, one stage at a time."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import time

from collage_images import CHOICES, accept, accept_sheet, paths, plan_images, prepare_profile, session, summary
import collage_proof as proof
from collage_meter import movie_report
from media_tools import resolve_tool
from collage_story import FPS, build_story, render_frame
from demo_audio import build_sound, prepare_voice


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def encode(root, plan, scenes, audio):
    movie = root / "film.mp4"
    if movie.exists():
        raise FileExistsError(movie)
    partial = root / "film.building.mp4"
    command = [resolve_tool("ffmpeg", required=True),"-nostdin","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24",
        "-video_size","1920x1080","-framerate",str(FPS),"-i","pipe:0","-i",str(audio),
        "-map","0:v","-map","1:a","-c:v","libx264","-threads","2","-preset","veryfast",
        "-crf","16","-pix_fmt","yuv420p","-vf","scale=out_color_matrix=bt709",
        "-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
        "-c:a","copy","-movflags","+faststart",str(partial)]
    last = None
    start = time.monotonic()
    clock = scenes["cadence_clock"]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        try:
            for index in range(plan["total_frames"]):
                key = clock.source_frame(index)
                if key != last:
                    image = render_frame(scenes,index)
                    if image.size != (1920,1080) or image.mode != "RGB":
                        raise ValueError("The renderer must supply native RGB")
                    frame = image.tobytes()
                    last = key
                process.stdin.write(frame)
                if index % 100 == 0:
                    print(index, round(time.monotonic()-start,2), flush=True)
        finally:
            process.stdin.close()
        if process.wait():
            raise RuntimeError("FFmpeg did not finish")
    report = movie_report(partial,plan["total_frames"])
    report["images"] = summary(read(root / "image_plan.json"))
    partial.replace(movie)
    dump(root / "export.json",report)
    return report


def check_evidence(root, gate):
    """Stop if an image or source has changed since preflight."""
    directory = root / gate
    manifest = read(directory / "evidence.json")
    if manifest["gate"] != gate or manifest["status"] != "generated_review_required":
        raise ValueError("Unexpected preflight evidence")
    if not manifest["images"] or not manifest["sources"]:
        raise ValueError("A gate cannot use empty evidence")
    for item in manifest["sources"]:
        proof.checked_hash(directory / item["path"],item["sha256"])
    for image in manifest["images"]:
        proof.checked_hash(directory / image["file"],image["sha256"])


def prepare(root, profile, inputs):
    image_plan, bound, _ = proof.inputs(root)
    if bound["_runtime"]["sha256"] != profile["_runtime"]["sha256"]:
        raise ValueError("Image preparation and film use different look profiles")
    files = paths(image_plan)
    if not (root / "gate1").is_dir():
        raise ValueError("Produce and inspect Gate 1 before animation")
    check_evidence(root,"gate1")
    voice_file = root / "voice/source-report.json"
    voice = read(voice_file) if voice_file.exists() else prepare_voice(root / "voice",fps=FPS)
    plan, ledger, scenes = build_story(profile,files,voice)
    dump(root / "Shot_Design.json",ledger)
    dump(root / "timeline.json",plan)
    return plan,scenes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["plan","images","accept","gate1","gate2","film","gate3","report"])
    parser.add_argument("directory",type=Path)
    parser.add_argument("brand",choices=list(CHOICES))
    parser.add_argument("--inputs",type=Path,help="Mixed mode. Omit for offline procedural mode.")
    parser.add_argument("--sheets", action="store_true", help="Plan groups of nine generated cutouts")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--id")
    target.add_argument("--sheet", type=int, help="Accept one planned sheet by its one-based index")
    parser.add_argument("--image",type=Path)
    parser.add_argument("--refusal",help="Exact observed reason for a fallback")
    args = parser.parse_args()
    if args.sheets and args.stage != "plan":
        parser.error("--sheets is a plan option")
    if args.sheet is not None and args.stage != "accept":
        parser.error("--sheet is an accept option")
    inputs = args.inputs.resolve() if args.inputs else None
    root = args.directory.resolve()/args.brand/("mixed" if inputs else "procedural")
    profile = prepare_profile(args.directory,args.brand)
    step = args.stage
    if step == "plan":
        plan = plan_images(root,profile,inputs,sheets=args.sheets)
        print(json.dumps(summary(plan)))
        for row in plan["images"]:
            spec = row["request"]["procedural_recipe"].get("sheet")
            note = f"sheet {spec['index']} cell {spec['cell']}" if spec else ""
            print(row["id"],row["chosen_provider"],note,row["request"]["procedural_recipe"]["description"])
            if not spec or spec["cell"] == 0:
                print(row["request"]["prompt_used"])
        return
    if step == "images":
        saved = read(root / "image_plan.json")
        if saved["status"] == "complete":
            saved, _, _ = proof.inputs(root)
            print(summary(saved))
        else:
            print(summary(session(root,inputs).run_plan(look_profile=profile)))
    elif step == "accept":
        if not inputs or bool(args.image)==bool(args.refusal):
            parser.error("Select mixed inputs and either an actual --image or --refusal")
        if args.sheet is not None:
            if args.sheet < 1 or not args.image:
                parser.error("Supply a positive sheet number and --image, or record a refusal by --id")
            accept_sheet(root,profile,inputs,args.sheet,args.image)
        elif args.id:
            accept(root,profile,inputs,args.id,args.image,args.refusal)
        else:
            parser.error("Select --id or --sheet")
        print(summary(session(root,inputs).run_plan(look_profile=profile)))
    elif step == "gate1":
        proof.gate1(root)
    elif step == "gate3":
        proof.gate3(root)
    elif step == "report":
        print(proof.report(root))
    else:
        plan, scenes = prepare(root,profile,inputs)
        if step == "gate2":
            proof.gate2(root,plan,scenes)
            return
        if not (root / "gate2/scene.json").exists():
            raise ValueError("Generate and inspect Gate 2 before the master")
        check_evidence(root,"gate2")
        if read(root / "gate2/scene.json") != json.loads(json.dumps(proof.ledger(plan,scenes))):
            raise ValueError("The edit no longer matches the preflight scene")
        sound_path = root / "sound/sound-report.json"
        sound = read(sound_path) if sound_path.exists() else build_sound(
            plan,profile["_runtime"]["profile_path"],root/"sound",cadence=scenes["cadence_clock"])
        print(encode(root,plan,scenes,sound["aac_path"]))


if __name__ == "__main__":
    main()
