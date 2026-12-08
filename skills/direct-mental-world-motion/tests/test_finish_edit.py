"""Exercise actual local cuts, captions and delivery evidence on generated media.

The fixtures contain numbered colour states, black caption backgrounds and
quiet synthetic tones. They are technical tests, not a film/listening review.
"""
from __future__ import annotations

import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import finish_edit as edit

FFMPEG = shutil.which("ffmpeg")
SIZE = (320, 180)
FPS = 10
FONT = ROOT / "scripts/compositor/examples/assets/DejaVuSans.ttf"
OTHER_FONT = ROOT / "scripts/compositor/examples/assets/DejaVuSerif-Bold.ttf"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ffmpeg(arguments, *, data=None):
    return subprocess.run(
        [FFMPEG, "-hide_banner", "-nostdin", "-loglevel", "error",
         *map(str, arguments)],
        input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        check=True, timeout=45,
    )


def make_source(path, frames, *, audio=None):
    args = ["-f", "rawvideo", "-pixel_format", "rgb24", "-video_size",
            f"{SIZE[0]}x{SIZE[1]}", "-framerate", str(FPS), "-i", "pipe:0"]
    if audio:
        args += ["-i", audio]
    args += ["-map", "0:v:0", "-c:v", "ffv1", "-level", "3",
             "-pix_fmt", "gbrp", "-threads", "1"]
    if audio:
        args += ["-map", "1:a:0", "-c:a", "pcm_s16le", "-shortest"]
    else:
        args += ["-an"]
    ffmpeg([*args, path], data=frames.tobytes())


def decoded_rgb(path):
    result = ffmpeg(["-protocol_whitelist", "file,pipe", "-i", path,
                     "-map", "0:v:0", "-an", "-sn", "-dn",
                     "-fps_mode", "passthrough", "-pix_fmt", "rgb24",
                     "-threads", "1", "-f", "rawvideo", "pipe:1"])
    stride = SIZE[0] * SIZE[1] * 3
    if len(result.stdout) % stride:
        raise AssertionError("Decoded output ends inside a frame")
    return np.frombuffer(result.stdout, dtype=np.uint8).reshape(
        -1, SIZE[1], SIZE[0], 3).copy()


def ass_text(font_name="MW Demo Sans", caption="CAPTION"):
    return (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 320\nPlayResY: 180\n"
        "WrapStyle: 0\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{font_name},32,&H00FFFFFF,&H00FFFFFF,&H00000000,"
        "&H00000000,0,0,0,0,100,100,0,0,1,0,0,2,10,10,10,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text\n"
        f"Dialogue: 0,0:00:00.20,0:00:00.60,Default,,0,0,0,,{caption}\n"
    )


@unittest.skipUnless(FFMPEG, "A local FFmpeg executable is required for edit execution tests.")
class FinishEditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="finish-edit-tests-")
        cls.root = Path(cls.temporary.name)
        cls.frames = np.zeros((30, SIZE[1], SIZE[0], 3), np.uint8)
        for index, frame in enumerate(cls.frames):
            # Flat interior values identify every retained frame after lossy
            # encoding; separated binary blocks also expose an off-by-one cut.
            frame[:] = (24 + 5 * index, 30 + 3 * index, 40 + 4 * index)
            for bit in range(5):
                frame[12:28, 12 + 24 * bit:28 + 24 * bit] = (
                    (220, 220, 220) if index & (1 << bit) else (10, 10, 10))
        cls.source = cls.root / "source with spaces.mkv"
        make_source(cls.source, cls.frames)
        cls.source_hash = sha(cls.source)
        cls.black = cls.root / "black.mkv"
        make_source(cls.black, np.zeros_like(cls.frames))
        cls.fonts = cls.root / "caption fonts"
        cls.fonts.mkdir()
        shutil.copyfile(FONT, cls.fonts / "approved.ttf")
        cls.captions = cls.root / "supplied captions.ass"
        cls.captions.write_text(ass_text(), encoding="utf-8")
        cls.cut = edit.create_contract(
            cls.source, start_frame=7, end_frame=21, fps=str(FPS))
        cls.cut_out = cls.root / "exact cut"
        cls.cut_report = edit.execute(cls.cut, cls.cut_out, ffmpeg=FFMPEG)
        cls.caption_contract = edit.create_contract(
            cls.black, start_frame=10, end_frame=20, fps=str(FPS),
            captions=cls.captions, fonts_dir=cls.fonts)
        cls.caption_out = cls.root / "caption cut"
        cls.caption_report = edit.execute(
            cls.caption_contract, cls.caption_out, ffmpeg=FFMPEG)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def work(self, name):
        path = self.root / self._testMethodName / name
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def test_every_retained_frame_and_both_cut_boundaries_match(self):
        frames = decoded_rgb(self.cut_out / "film.mp4")
        self.assertEqual(len(frames), 14)
        # Compare each frame's stable interior, independently of the script's
        # saved frame-count flag and first/last-image generation.
        expected = self.frames[7:21, 50:150, 140:300].astype(float).mean((1, 2))
        observed = frames[:, 50:150, 140:300].astype(float).mean((1, 2))
        self.assertLess(float(np.max(np.abs(expected - observed))), 5)
        for frame, index in zip(frames, range(7, 21)):
            decoded_index = sum(
                int(frame[15:25, 15 + 24 * bit:25 + 24 * bit].mean() > 100) << bit
                for bit in range(5))
            self.assertEqual(decoded_index, index)
        self.assertEqual(sha(self.source), self.source_hash)

    def test_output_clock_starts_at_zero_and_has_constant_cadence(self):
        process = subprocess.run(
            [FFMPEG, "-hide_banner", "-nostdin", "-protocol_whitelist", "file,pipe",
             "-i", str(self.cut_out / "film.mp4"), "-map", "0:v:0",
             "-an", "-vf", "showinfo", "-fps_mode", "passthrough",
             "-f", "null", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            check=True, timeout=30)
        times = [float(x) for x in re.findall(
            r"\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:([-+0-9.e]+)",
            process.stderr)]
        self.assertEqual(len(times), 14)
        for index, timestamp in enumerate(times):
            self.assertAlmostEqual(timestamp, index / FPS, places=5)
        self.assertEqual(self.cut_report["output_decode"]["fps"], str(FPS))
        self.assertTrue(self.cut_report["output_decode"]["constant_cadence"])

    def test_native_endpoint_pngs_and_offline_review_are_real(self):
        for index, source_index in ((0, 7), (1, 20)):
            with Image.open(self.cut_out / f"endpoint_{index}.png") as opened:
                self.assertEqual(opened.size, SIZE)
                np.testing.assert_array_equal(np.asarray(opened.convert("RGB")),
                                              self.frames[source_index])
        movie = decoded_rgb(self.cut_out / "film.mp4")
        for index, source_index in ((2, 0), (3, -1)):
            with Image.open(self.cut_out / f"endpoint_{index}.png") as opened:
                np.testing.assert_array_equal(np.asarray(opened.convert("RGB")),
                                              movie[source_index])
        review = (self.cut_out / "review.html").read_text()
        self.assertEqual(review.count("data:image/png;base64,"), 4)
        self.assertNotRegex(review, r'<(?:script|link|iframe)[^>]+(?:src|href)=["\']https?://')
        report = json.loads((self.cut_out / "verification.json").read_text())
        self.assertEqual(report["output"]["sha256"], sha(self.cut_out / "film.mp4"))
        self.assertIsNone(report["quality_pass"])
        self.assertEqual(report["visual_review"], "unverified")
        self.assertEqual(report["listening_review"], "unverified")

    def test_caption_uses_actual_font_and_output_relative_times(self):
        frames = decoded_rgb(self.caption_out / "film.mp4")
        self.assertEqual(len(frames), 10)
        bright_pixels = np.count_nonzero(frames[:, 90:, :, :].mean(axis=3) > 150,
                                        axis=(1, 2))
        for index in (0, 1, 6, 7, 8, 9):
            self.assertEqual(int(bright_pixels[index]), 0)
        for index in (2, 3, 4, 5):
            self.assertGreater(int(bright_pixels[index]), 100)
        log = (self.caption_out / "encode.log").read_text()
        self.assertIn("MW Demo Sans", log)
        self.assertIn("font_0.ttf", log)
        self.assertEqual(sha(self.caption_out / "fonts/font_0.ttf"), sha(FONT))
        self.assertTrue(self.caption_report["captions"]["burned"])
        self.assertEqual(self.caption_report["captions"]["glyph_safe_area_and_timing_review"],
                         "unverified")

    def test_source_and_caption_asset_changes_are_rejected_before_writes(self):
        for kind in ("source", "captions", "font"):
            with self.subTest(kind=kind):
                source = self.work(kind + ".mkv")
                shutil.copyfile(self.source, source)
                fonts = self.work(kind + "-fonts")
                fonts.mkdir()
                font = fonts / "approved.ttf"
                shutil.copyfile(FONT, font)
                captions = self.work(kind + ".ass")
                captions.write_text(ass_text())
                contract = edit.create_contract(
                    source, start_frame=1, end_frame=10, fps=str(FPS),
                    captions=captions, fonts_dir=fonts)
                changed = {"source": source, "captions": captions, "font": font}[kind]
                changed.write_bytes(changed.read_bytes() + b"tampered")
                output = self.work(kind + "-out")
                with self.assertRaisesRegex(ValueError, "changed after planning"):
                    edit.execute(contract, output, ffmpeg=FFMPEG)
                self.assertFalse(output.exists())

    def test_tampered_caption_font_list_cannot_enable_system_fallback(self):
        wrong_font = self.work("unrelated.ttf")
        shutil.copyfile(OTHER_FONT, wrong_font)
        for fonts in ([], [edit.identity(wrong_font)]):
            with self.subTest(fonts=fonts):
                contract = copy.deepcopy(self.caption_contract)
                contract["captions"]["fonts"] = fonts
                output = self.work("empty" if not fonts else "wrong-family")
                with self.assertRaises(ValueError):
                    edit.execute(contract, output, ffmpeg=FFMPEG)
                self.assertFalse(output.exists())

    def test_mismatched_style_and_inline_override_font_are_rejected(self):
        for name, text in (
            ("style", ass_text("Nonexistent Caption Family")),
            ("inline", ass_text(caption=r"{\fnNonexistent Caption Family}CAPTION")),
        ):
            with self.subTest(name=name):
                captions = self.work(name + ".ass")
                captions.write_text(text)
                with self.assertRaisesRegex(ValueError, "font family"):
                    edit.create_contract(
                        self.black, start_frame=0, end_frame=10, fps=str(FPS),
                        captions=captions, fonts_dir=self.fonts)

    def test_contract_policy_and_noninteger_bounds_cannot_be_weakened(self):
        changes = [
            lambda c: c["encode"].update(crf=35),
            lambda c: c["cut"].update(end_exclusive=False),
            lambda c: c["cut"].update(start_frame=True),
            lambda c: c["cut"].update(end_frame=7),
            lambda c: c.update(fps="0"),
        ]
        for change in changes:
            contract = copy.deepcopy(self.cut)
            change(contract)
            with self.subTest(contract=contract), self.assertRaises(ValueError):
                edit.checked_contract(contract)

    def test_existing_output_and_symlink_are_preserved(self):
        existing = self.work("existing")
        existing.mkdir()
        marker = existing / "keep.txt"
        marker.write_text("existing work")
        for output in (existing, self.source, self.source.parent):
            with self.subTest(output=output), self.assertRaises(ValueError):
                edit.execute(self.cut, output, ffmpeg=FFMPEG)
        link = self.work("link")
        link.symlink_to(existing, target_is_directory=True)
        with self.assertRaises(ValueError):
            edit.execute(self.cut, link, ffmpeg=FFMPEG)
        self.assertEqual(marker.read_text(), "existing work")
        self.assertEqual(sha(self.source), self.source_hash)

    def test_wrong_fps_and_out_of_range_cut_leave_failure_evidence(self):
        for name, fps, end in (("wrong-fps", "12", 21),
                               ("outside-source", str(FPS), 31)):
            with self.subTest(name=name):
                contract = edit.create_contract(
                    self.source, start_frame=7, end_frame=end, fps=fps)
                output = self.work(name)
                with self.assertRaises(ValueError):
                    edit.execute(contract, output, ffmpeg=FFMPEG)
                self.assertEqual(json.loads((output / "FAILED.json").read_text())["status"],
                                 "failed")
                self.assertFalse((output / "verification.json").exists())
                self.assertFalse((output / "film.mp4").exists())

    def test_nonconstant_timestamps_and_nonzero_origin_are_rejected(self):
        for name, expression in (
            ("gap", "if(gte(N,10),(N+1)/10/TB,N/10/TB)"),
            ("late-origin", "PTS+0.3/TB"),
        ):
            with self.subTest(name=name):
                source = self.work(name + ".mkv")
                ffmpeg(["-i", self.source, "-vf", f"setpts='{expression}'",
                        "-fps_mode", "passthrough", "-c:v", "ffv1",
                        "-pix_fmt", "gbrp", "-threads", "1", source])
                contract = edit.create_contract(
                    source, start_frame=0, end_frame=20, fps=str(FPS))
                output = self.work(name + "-out")
                with self.assertRaises(ValueError):
                    edit.execute(contract, output, ffmpeg=FFMPEG)
                self.assertTrue((output / "FAILED.json").is_file())
                self.assertFalse((output / "film.mp4").exists())

    def test_encoded_audio_is_measured_and_bad_loudness_warns(self):
        sound = self.work("quiet-tone.wav")
        rate = 48000
        time = np.arange(rate * 3) / rate
        pcm = np.rint(0.015 * np.sin(2 * np.pi * 440 * time) * 32767).astype("<i2")
        with wave.open(str(sound), "wb") as output:
            output.setparams((1, 2, rate, len(pcm), "NONE", "NONE"))
            output.writeframes(pcm.tobytes())
        source = self.work("audio-source.mkv")
        make_source(source, self.frames, audio=sound)
        contract = edit.create_contract(
            source, start_frame=5, end_frame=25, fps=str(FPS))
        output = self.work("audio-cut")
        report = edit.execute(contract, output, ffmpeg=FFMPEG)
        self.assertLess(report["encoded_loudness"]["integrated_lufs"], -25)
        self.assertFalse(report["encoded_loudness"]["target_met"])
        self.assertTrue(any("delivery target" in warning for warning in report["warnings"]))
        # Run an independent measurement of the delivered AAC, not the fixture
        # WAV or the report-generating parser.
        process = subprocess.run(
            [FFMPEG, "-hide_banner", "-nostdin", "-i", str(output / "film.mp4"),
             "-map", "0:a:0", "-vn", "-af", "ebur128=peak=true",
             "-f", "null", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            check=True, timeout=30)
        summary = process.stderr.rsplit("Summary:", 1)[-1]
        measured = float(re.search(r"\bI:\s*([-+0-9.]+)\s+LUFS", summary).group(1))
        self.assertEqual(measured, report["encoded_loudness"]["integrated_lufs"])
        self.assertIn("film.mp4", (output / "encoded_audio.log").read_text())
        self.assertIsNone(report["quality_pass"])

    def test_cli_rejects_zero_denominator_without_traceback(self):
        target = self.work("invalid-contract.json")
        process = subprocess.run(
            [sys.executable, str(ROOT / "scripts/finish_edit.py"), "plan",
             str(self.source), "--out", str(target), "--start-frame", "0",
             "--end-frame", "10", "--fps", "1/0"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        self.assertEqual(process.returncode, 2, process.stderr)
        self.assertEqual(json.loads(process.stderr)["status"], "error")
        self.assertNotIn("Traceback", process.stderr)
        self.assertFalse(target.exists())

    def test_plan_never_overwrites_an_existing_file(self):
        target = self.work("keep.json")
        target.write_text("keep this")
        process = subprocess.run(
            [sys.executable, str(ROOT / "scripts/finish_edit.py"), "plan",
             str(self.source), "--out", str(target), "--start-frame", "0",
             "--end-frame", "10", "--fps", str(FPS)],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        self.assertEqual(process.returncode, 2)
        self.assertEqual(target.read_text(), "keep this")


if __name__ == "__main__":
    unittest.main()
