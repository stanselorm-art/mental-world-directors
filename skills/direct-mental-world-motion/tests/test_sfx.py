"""Offline SFX synthesis, actual cue placement and rights-bound asset tests."""
from __future__ import annotations

import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import wave

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import sfx_kit


def read24(path):
    with wave.open(str(path), "rb") as audio:
        rate, channels, width, frames = audio.getframerate(), audio.getnchannels(), audio.getsampwidth(), audio.getnframes()
        payload = audio.readframes(frames + 1)
    if width != 3 or len(payload) != frames * channels * 3:
        raise AssertionError("Expected a complete PCM24 payload")
    octets = np.frombuffer(payload, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
    integers = octets[:, 0] | octets[:, 1] << 8 | octets[:, 2] << 16
    values = ((integers ^ 0x800000) - 0x800000) / 2 ** 23
    return rate, values.reshape(frames, channels)


class SynthesisTests(unittest.TestCase):
    def test_every_family_is_finite_seeded_and_bounded(self):
        self.assertEqual(len(sfx_kit.CATEGORIES), 12)
        for category in sfx_kit.CATEGORIES:
            with self.subTest(category=category):
                first = sfx_kit.generate_sound(category, "1/7", seed=17)
                again = sfx_kit.generate_sound(category, "1/7", seed=17)
                different = sfx_kit.generate_sound(category, "1/7", seed=18)
                self.assertEqual(first.dtype, np.dtype("float32"))
                self.assertEqual(first.shape, (6857,))
                self.assertTrue(np.array_equal(first, again))
                self.assertFalse(np.array_equal(first, different))
                self.assertTrue(np.isfinite(first).all())
                self.assertGreater(float(np.max(np.abs(first))), .01)
                self.assertLess(float(np.max(np.abs(first))), 1)
                self.assertEqual(float(first[0]), 0)
                self.assertEqual(float(first[-1]), 0)

    def test_parameters_change_the_sound_and_unknown_values_fail(self):
        original = sfx_kit.generate_sound("whoosh", .2, seed=2)
        changed = sfx_kit.generate_sound("whoosh", .2, seed=2, frequency_end=1800)
        self.assertFalse(np.array_equal(original, changed))
        quiet = sfx_kit.generate_sound("whoosh", .2, seed=2, peak_db=-20)
        self.assertAlmostEqual(float(np.max(np.abs(quiet))), .1, places=6)
        bad = [lambda: sfx_kit.generate_sound("unknown", .2),
               lambda: sfx_kit.generate_sound("whoosh", .2, made_up=3),
               lambda: sfx_kit.generate_sound("whoosh", .2, noise_mix=2),
               lambda: sfx_kit.generate_sound("whoosh", .2, frequency_end=float("nan")),
               lambda: sfx_kit.generate_sound("glitch", .2, bits=0),
               lambda: sfx_kit.generate_sound("ratchet", .2, clicks=1.5),
               lambda: sfx_kit.generate_sound("impact", .2, seed=-1),
               lambda: sfx_kit.generate_sound("impact", .2, sample_rate=True)]
        for index, call in enumerate(bad):
            with self.subTest(index=index), self.assertRaises(ValueError):
                call()

    def test_duration_bounds_prevent_unbounded_allocations(self):
        for duration in [0, -.2, ".004", 61, "nan", "inf", True]:
            with self.subTest(duration=duration), self.assertRaises(ValueError):
                sfx_kit.generate_sound("room_tone", duration)

    def test_placement_map_covers_existing_camera_transition_and_component_ids(self):
        cameras = {"parallax_push", "lateral_drift", "rack_focus", "whip_pan", "snap_zoom", "orbit_reveal", "tilt_reveal", "map_flyover", "document_slide", "photo_flip", "push_through_layer"}
        transitions = {"fade", "dissolve", "foreground_match_cut", "wipe", "iris", "passing"}
        graphics = {"document_callout", "newspaper_headline", "quote_card", "map_route", "counter", "timeline_bar", "comparison_split", "lower_third", "data_chart", "chapter_card", "title_sting", "end_card"}
        expected = {"camera." + value for value in cameras} | {"transition." + value for value in transitions} | {"graphic." + value for value in graphics} | {"type.pop"}
        self.assertEqual(set(sfx_kit.DEFAULT_PLACEMENTS), expected)
        self.assertEqual(sfx_kit.DEFAULT_PLACEMENTS["camera.whip_pan"]["offset_frames"], -2)
        self.assertEqual(sfx_kit.DEFAULT_PLACEMENTS["camera.snap_zoom"]["anchor"], "peak")


class EventRendererTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="sfx-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def event(self, **kwargs):
        return {"id": "E1", "category": "whoosh", "visual_id": "SH001.camera", "start_seconds": 0,
                "duration": .4, "gain_db": -12, "seed": 9, **kwargs}

    def document(self, events, **kwargs):
        return {"schema": sfx_kit.SCHEMA, "fps": "30", "total_frames": 90, "sample_rate": 48000, "seed": 4, "events": events, **kwargs}

    def render(self, document, name="buses", **kwargs):
        return sfx_kit.render_events(document, self.root / name, **kwargs)

    def licensed_manifest(self, category="paper_rustle", status="licensed", ids=("paper-owned",), stereo=False):
        audio = self.root / "supplied.wav"
        count, rate = 19200, 48000
        t = np.arange(count) / rate
        signal = .2 * np.sin(2 * np.pi * 55 * t) + .12 * np.sin(2 * np.pi * 1400 * t)
        if stereo:
            signal = np.column_stack((signal, signal * .5))
        with wave.open(str(audio), "wb") as output:
            output.setnchannels(2 if stereo else 1)
            output.setsampwidth(2)
            output.setframerate(rate)
            output.writeframes(np.rint(signal * 32767).astype("<i2").tobytes())
        proof = self.root / "permission.txt"
        proof.write_text("Test fixture: author permits commercial derivative use of this synthetic recording.\n")
        rights = {"status": status, "license": "Test permission", "allows_derivatives": True,
                  "allows_commercial": True, "attribution": "Test author", "evidence_path": proof.name,
                  "evidence_sha256": hashlib.sha256(proof.read_bytes()).hexdigest()}
        records = [{"id": name, "path": audio.name, "kind": "sfx", "category": category,
                    "sha256": hashlib.sha256(audio.read_bytes()).hexdigest(),
                    "source": {"kind": "generated_test_fixture", "creator": "Test author", "locator": "local test generation"},
                    "rights": rights} for name in ids]
        manifest = self.root / "assets.json"
        manifest.write_text(json.dumps({"schema": "mental-world-assets/1", "project_use": "commercial", "assets": records}))
        return manifest, audio, proof

    def test_real_peak_is_aligned_two_frames_before_whip_cut(self):
        event = self.event(visual_type="camera.whip_pan", cue_frame=45)
        del event["start_seconds"]
        report = self.render(self.document([event], fps="30000/1001"))
        expected = int(Fraction(43 * 1001 * 48000, 30000) + Fraction(1, 2))
        cue = report["events"][0]
        self.assertEqual(cue["target_sample"], expected)
        self.assertEqual(cue["retained_peak_sample"], expected)
        self.assertEqual(cue["peak_target_error_samples"], 0)
        rate, samples = read24(self.root / "buses" / "sfx.wav")
        self.assertEqual(rate, 48000)
        measured_peak = int(np.argmax(np.max(np.abs(samples), axis=1)))
        self.assertLessEqual(abs(measured_peak - expected), 1)
        self.assertEqual(report["sample_count"], 144144)

    def test_fractional_picture_endpoint_is_ceiled_but_internal_cue_is_half_up(self):
        event = self.event(duration=".005")
        report = self.render(self.document([event], fps="29", total_frames=1))
        self.assertEqual(report["sample_count"], 1656)
        for name in ["sfx", "sub", "ambience"]:
            _, samples = read24(self.root / "buses" / (name + ".wav"))
            self.assertEqual(samples.shape, (1656, 2))

    def test_partial_preroll_and_tail_are_reported_without_padding(self):
        early = self.event(id="early", cue_frame=0, visual_type="camera.whip_pan")
        del early["start_seconds"]
        late = self.event(id="late", start_seconds="2.95", category="mechanical_click", duration=.2)
        report = self.render(self.document([early, late]))
        first, last = report["events"]
        self.assertGreater(first["clipped_preroll_samples"], 0)
        self.assertGreater(first["peak_target_error_samples"], 0)
        self.assertGreater(last["clipped_tail_samples"], 0)
        self.assertEqual(report["sample_count"], 144000)
        self.assertEqual(last["end_sample_exclusive"], 144000)

    def test_impact_has_separate_real_sub_weight_and_peak_on_cut(self):
        event = self.event(category="impact", cue_frame=30, duration=.5, gain_db=-6)
        del event["start_seconds"]
        report = self.render(self.document([event]))
        self.assertEqual(report["events"][0]["retained_peak_sample"], 48000)
        _, sfx = read24(self.root / "buses" / "sfx.wav")
        _, sub = read24(self.root / "buses" / "sub.wav")
        _, ambience = read24(self.root / "buses" / "ambience.wav")
        self.assertGreater(float(np.max(np.abs(sfx))), .001)
        self.assertGreater(float(np.max(np.abs(sub))), .001)
        self.assertEqual(float(np.max(np.abs(ambience))), 0)
        spectrum = np.abs(np.fft.rfft(sub[:, 0])) ** 2
        frequency = np.fft.rfftfreq(len(sub), 1 / 48000)
        self.assertGreater(float(spectrum[frequency < 120].sum()), float(spectrum[frequency > 500].sum()) * 10)
        self.assertLessEqual(abs(int(np.argmax(np.max(np.abs(sfx + sub), axis=1))) - 48000), 1)

    def test_sub_hit_and_room_tone_route_to_correct_auxiliary_buses(self):
        events = [self.event(category="sub_hit", gain_db=-10), self.event(id="world", category="room_tone", start_seconds=1, duration=1, gain_db=-25)]
        report = self.render(self.document(events))
        self.assertEqual(report["events"][0]["buses"], ["sub"])
        self.assertEqual(report["events"][1]["buses"], ["ambience"])
        _, sfx = read24(self.root / "buses" / "sfx.wav")
        self.assertFalse(np.any(sfx))

    def test_seeded_render_is_byte_reproducible_and_pan_is_respected(self):
        document = self.document([self.event(pan=-1)])
        first = self.render(document, "first")
        second = self.render(document, "second")
        for name in ["sfx", "sub", "ambience"]:
            self.assertEqual(first["files"][name]["sha256"], second["files"][name]["sha256"])
        _, samples = read24(self.root / "first" / "sfx.wav")
        self.assertFalse(np.any(samples[:, 1]))

    def test_licensed_category_preference_and_explicit_selection(self):
        manifest, _, _ = self.licensed_manifest(ids=("z-last", "a-first"))
        document = self.document([self.event(category="paper_rustle")])
        first = self.render(document, "automatic", asset_manifest=manifest)
        self.assertEqual(first["events"][0]["provenance"]["asset_id"], "a-first")
        self.assertEqual(first["events"][0]["provenance"]["source"], "supplied_local_asset")
        document["events"][0]["asset_id"] = "z-last"
        explicit = self.render(document, "explicit", asset_manifest=manifest)
        self.assertEqual(explicit["events"][0]["provenance"]["asset_id"], "z-last")

    def test_licensed_stereo_impact_is_split_without_discarding_its_high_layer(self):
        manifest, _, _ = self.licensed_manifest(category="impact", stereo=True)
        report = self.render(self.document([self.event(category="impact")]), asset_manifest=manifest)
        self.assertEqual(report["events"][0]["provenance"]["sub_split_hz"], 120)
        _, high = read24(self.root / "buses" / "sfx.wav")
        _, low = read24(self.root / "buses" / "sub.wav")
        self.assertGreater(float(np.max(np.abs(high))), .001)
        self.assertGreater(float(np.max(np.abs(low))), .001)
        self.assertGreater(float(np.max(np.abs(high + low))), float(np.max(np.abs(low))))

    def test_unknown_rights_and_tampered_asset_do_not_fallback(self):
        manifest, audio, _ = self.licensed_manifest(status="unknown")
        document = self.document([self.event(category="paper_rustle")])
        with self.assertRaisesRegex(ValueError, "rights"):
            self.render(document, "unknown", asset_manifest=manifest)
        manifest, audio, _ = self.licensed_manifest()
        audio.write_bytes(audio.read_bytes() + b"tampered")
        with self.assertRaisesRegex(ValueError, "hash changed"):
            self.render(document, "changed", asset_manifest=manifest)

    def test_asset_changed_after_decode_is_rechecked_before_publication(self):
        manifest, audio, _ = self.licensed_manifest()
        actual = sfx_kit._asset_samples
        def changed(path, **kwargs):
            result = actual(path, **kwargs)
            audio.write_bytes(audio.read_bytes() + b"changed after decoding")
            return result
        with mock.patch.object(sfx_kit, "_asset_samples", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "hash changed"):
                self.render(self.document([self.event(category="paper_rustle")]), asset_manifest=manifest)
        self.assertFalse((self.root / "buses" / "cues.json").exists())
        self.assertFalse((self.root / "buses" / "sfx.wav").exists())

    def test_invalid_gain_and_overload_are_not_published(self):
        for index, gain in enumerate([float("nan"), 13, 12]):
            with self.subTest(gain=gain), self.assertRaises(ValueError):
                self.render(self.document([self.event(gain_db=gain)]), f"bad{index}")
            self.assertFalse((self.root / f"bad{index}" / "cues.json").exists())
            self.assertFalse((self.root / f"bad{index}" / "sfx.wav").exists())

    def test_invalid_cue_or_unknown_fields_fail_and_existing_outputs_survive(self):
        variants = [self.event(start_seconds=4), self.event(pan=2), self.event(gaim_db=-10), self.event(visual_id=""), self.event(cue_frame=1)]
        for index, event in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.render(self.document([event]), f"invalid{index}")
        self.render(self.document([self.event()]))
        existing = (self.root / "buses" / "sfx.wav").read_bytes()
        with self.assertRaisesRegex(ValueError, "existing"):
            self.render(self.document([self.event()]))
        self.assertEqual((self.root / "buses" / "sfx.wav").read_bytes(), existing)

    def test_disk_budget_fails_before_accumulator_allocation(self):
        with mock.patch.object(sfx_kit.shutil, "disk_usage", return_value=shutil._ntuple_diskusage(100, 99, 1)):
            with self.assertRaisesRegex(ValueError, "Insufficient local disk"):
                self.render(self.document([self.event()]))
        self.assertEqual(list((self.root / "buses").iterdir()), [])

    @unittest.skipUnless(shutil.which("ffmpeg"), "A native FFmpeg is needed for the decoder restriction check")
    def test_local_playlist_cannot_fetch_remote_media(self):
        playlist = self.root / "remote.m3u8"
        playlist.write_text("#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nhttps://example.invalid/not-authorized.ts\n#EXT-X-ENDLIST\n")
        with self.assertRaisesRegex(ValueError, "decode failed"):
            sfx_kit._asset_samples(playlist, duration=.1)
        command = []
        actual = sfx_kit.subprocess.run
        def record(argv, **kwargs):
            command.extend(argv)
            return actual(argv, **kwargs)
        with mock.patch.object(sfx_kit.subprocess, "run", side_effect=record):
            with self.assertRaises(ValueError):
                sfx_kit._asset_samples(playlist, duration=.1)
        index = command.index("-protocol_whitelist")
        self.assertEqual(command[index + 1], "file,pipe")
        self.assertLess(index, command.index("-i"))

    def test_both_cli_modes_run_and_keep_explicit_provenance(self):
        single = self.root / "paper.wav"
        parameters = self.root / "parameters.json"
        parameters.write_text(json.dumps({"brightness": .8, "crinkles": 4}))
        command = [sys.executable, str(SCRIPTS / "sfx_kit.py"), "sound", "paper_rustle", "--duration", ".2", "--seed", "5", "--parameters", str(parameters), "--output", str(single)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(single.with_suffix(".sound.json").read_text())["parameters"]["crinkles"], 4)
        event_file = self.root / "events.json"
        event_file.write_text(json.dumps(self.document([self.event()])))
        result = subprocess.run([sys.executable, str(SCRIPTS / "sfx_kit.py"), "events", str(event_file), "--output-dir", str(self.root / "cli-buses")], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((self.root / "cli-buses" / "cues.json").read_text())
        self.assertEqual(report["event_document"]["sha256"], hashlib.sha256(event_file.read_bytes()).hexdigest())
        self.assertEqual(report["listening_review"], "not_performed")


if __name__ == "__main__":
    unittest.main()
