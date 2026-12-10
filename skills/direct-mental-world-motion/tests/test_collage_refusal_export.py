"""Exercise a mid-project image refusal through the complete Aster Relay film.

The normal test encodes a 320 x 180 preview on the real 1,804-frame clock.
For the production encoder, measurements and retained 1080p evidence, run

    python skills/direct-mental-world-motion/tests/test_collage_refusal_export.py --native-output outputs/refusal

Use a fresh destination. Every source is a local drawing. The simulated
provider never generates a real host request or makes a network call.
"""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

DEMO = Path(__file__).resolve().parents[3] / "examples/documentary-demo"
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
# Other demos have sibling files with the same module names. Keep their
# imports private even when discovery runs every test in one interpreter.
names = ("demo_plan", "demo_art", "demo_audio", "collage_story", "collage_images",
         "collage_props", "run_collage")
saved = {name: sys.modules.pop(name) for name in names if name in sys.modules}
with patch.object(sys, "path", [str(DEMO), *sys.path]):
    import run_collage as demo
    import collage_images as images
    from image_provider import CAPABILITY_SCHEMA, ImageSession, ProviderRefused
for name in names:
    sys.modules.pop(name, None)
sys.modules.update(saved)

SIMULATED = "simulated-local-callback"
REFUSAL = "Injected halfway rate limit in offline film export regression"
PREVIEW = (320, 180)
NATIVE_OUTPUT = None


def encode_preview(root, timeline, scenes, audio):
    """Keep the smaller test movie separate from native delivery verification."""
    ffmpeg = demo.resolve_tool("ffmpeg", required=True)
    command = [ffmpeg, "-nostdin", "-loglevel", "error", "-f", "rawvideo",
               "-pixel_format", "rgb24", "-video_size", "%dx%d" % PREVIEW,
               "-framerate", str(timeline["fps"]), "-i", "pipe:0", "-i", str(audio),
               "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-threads", "2",
               "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "copy", str(root / "film.mp4")]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        try:
            for frame in range(timeline["total_frames"]):
                picture = demo.render_frame(scenes, frame, size=PREVIEW)
                encoder.stdin.write(picture.tobytes())
        finally:
            encoder.stdin.close()
        if encoder.wait():
            raise subprocess.CalledProcessError(encoder.returncode, command)


class CollageRefusalExportTests(unittest.TestCase):
    def test_halfway_refusal_keeps_every_shot_through_ffmpeg_export(self):
        native = NATIVE_OUTPUT is not None
        if native:
            base = NATIVE_OUTPUT.resolve()
            base.mkdir(parents=True, exist_ok=False)
        else:
            temp = tempfile.TemporaryDirectory(prefix="aster-refusal-")
            self.addCleanup(temp.cleanup)
            base = Path(temp.name).resolve()
        root = base / "northvale" / "simulated-refusal"
        profile = images.prepare_profile(base, "northvale")
        inventory = list(images.rows())
        expected_ids = [row["id"] for row in inventory]
        self.assertEqual(len(set(expected_ids)), 101)
        midpoint = len(inventory) // 2
        calls = []
        inputs = base / "local-callback"
        inputs.mkdir()
        drawings = images.drawing_contract()

        def local_callback(request):
            calls.append(request["asset_id"])
            if len(calls) > midpoint:
                raise ProviderRefused(REFUSAL)
            target = inputs / (request["asset_id"] + ".png")
            return {**drawings["render"](request, profile, target),
                    "prompt_used": request["prompt_used"],
                    "disclosure": "Simulated host callback using local Aster Relay drawings."}

        caps = {"schema": CAPABILITY_SCHEMA, "providers": [
            {"id": SIMULATED, "kind": "host", "name": "Offline injection test",
             "observed_in_session": True, "available": True, "paid": False,
             "mode": "callback", "evidence": "Local callback defined by the regression test"}]}
        session = ImageSession(root, capabilities=caps, adapters={SIMULATED: local_callback},
                               procedural_factory=drawings)
        plan = session.create_plan(inventory, look_profile=profile)
        self.assertEqual([row["chosen_provider"] for row in plan["images"]], [SIMULATED] * len(inventory))
        self.assertFalse(calls)
        completed = session.run_plan(look_profile=profile)
        self.assertEqual(calls, expected_ids)
        expected_switches = [{"id": ident, "provider": "procedural", "reasons": [REFUSAL]}
                             for ident in expected_ids[midpoint:]]
        self.assertEqual(completed["substitutions"], expected_switches)
        self.assertEqual(images.summary(completed)["providers"], {SIMULATED: 50, "procedural": 51})
        self.assertEqual(completed["completed_images"], len(inventory))

        # Check the disk records, including the rights journal and original
        # pixels, at each handoff. No automated stage records a review verdict.
        first = demo.proof.gate1(root)
        self.assertEqual([row["id"] for row in first["coverage"]["assets"]], expected_ids)
        timeline, scenes = demo.prepare(root, profile, None)
        self.assertEqual(timeline["formula"]["chosen_shots"], 50)
        self.assertEqual(timeline["total_frames"], 1804)
        self.assertTrue(all(v["status"] == "valid" for v in timeline["validation"].values()))
        if not native:
            scenes["ledger"].update(width=PREVIEW[0], height=PREVIEW[1])
        second = demo.proof.gate2(root, timeline, scenes, render=demo.render_frame)
        self.assertEqual(len(second["coverage"]["timestamp_frames"]), 24)
        demo.check_evidence(root, "gate2")
        sound = demo.build_sound(timeline, profile["_runtime"]["profile_path"],
                                 root / "sound", cadence=scenes["cadence_clock"])
        if native:
            export = demo.encode(root, timeline, scenes, sound["aac_path"])
            self.assertEqual(export["resolution"], [1920, 1080])
            self.assertEqual(export["frames"], timeline["total_frames"])
            self.assertEqual(export, demo.read(root / "export.json"))
            self.assertEqual(export["images"], images.summary(completed))
            self.assertEqual(export["images"]["substitutions"], expected_switches)
        else:
            encode_preview(root, timeline, scenes, sound["aac_path"])
        last = demo.proof.gate3(root, timeline, scenes)
        shots = last["coverage"]["shots"]
        self.assertEqual([row["id"] for row in shots], [f"S{n:02d}" for n in range(1, 51)])
        self.assertEqual(shots[-1]["frames"][-1], 1803)
        motion = demo.read(root / "gate3/motion.json")
        self.assertEqual(motion["video_sha256"], demo.proof.digest(root / "film.mp4"))
        self.assertEqual(motion["frame_count"], timeline["total_frames"])
        self.assertIsNone(demo.read(root / "screening-notes.json")["verdict"])
        persisted = demo.read(root / "image_plan.json")
        self.assertEqual(persisted, completed)
        report = {"simulation": "Offline callback returned local art, then refused every remaining request.",
                  "scope": "Technical export only. Creative review and listening remain separate.",
                  "images": images.summary(persisted), "shots": len(shots),
                  "decoded_frames": motion["frame_count"], "movie_sha256": motion["video_sha256"],
                  "resolution": motion["size"], "plan_sha256": demo.proof.digest(root / "image_plan.json"),
                  "credits_sha256": demo.proof.digest(root / "CREDITS.md")}
        if native:
            report["export"] = {key: value for key, value in export.items() if key != "images"}
            self.assertEqual(report["movie_sha256"], export["sha256"])
        demo.dump(root / "refusal-export.json", report)
        self.assertEqual(demo.read(root / "refusal-export.json")["images"]["substitutions"], expected_switches)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--native-output":
        NATIVE_OUTPUT = Path(sys.argv[2])
        del sys.argv[1:]
    unittest.main()
