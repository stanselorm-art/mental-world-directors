"""Exercise the local recovery guardrails without any production files."""
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from PIL import Image

import restore_native as restore


class NativeRecovery(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.movie = self.root / "movie.mp4"
        self.movie.write_bytes(b"fixture, never decoded")
        self.index = self.root / "index.json"
        self.output = self.root / "output"
        self.digest = restore.evidence.digest(self.movie)
        self.data = {
            "source": {"video_sha256": self.digest, "fps": "30", "total_frames": 1804,
                       "width": 1920, "height": 1080},
            "extraction": {"render_sha256": self.digest, "full_resolution": True},
            "shots": [{"states": [{"frame": 0}]} for _ in range(50)],
            "boundaries": [{"extracted_inclusive_range": [1, 2]} for _ in range(49)],
            "frames": [{"frame": n, "pts": n, "sha256": "0" * 64, "bytes": 1} for n in range(3)],
        }
        self.save_fixture()

    def save_fixture(self):
        self.index.write_text(json.dumps(self.data), encoding="utf-8")
        self.catalogue = [{"movie_sha256": self.digest,
                           "index_sha256": restore.evidence.digest(self.index),
                           "frame_count": len(self.data["frames"])}]
        (self.root / "identities.json").write_text(json.dumps(self.catalogue), encoding="utf-8")

    def match(self):
        return restore.match(self.movie, self.index, self.catalogue)

    def test_movie_splice(self):
        self.movie.write_bytes(b"wrong edition")
        with self.assertRaisesRegex(ValueError, "MP4"):
            self.match()

    def test_index_splice(self):
        self.index.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "index"):
            self.match()

    def test_missing_boundary_frame(self):
        self.data["frames"].pop(1)
        self.save_fixture()
        with self.assertRaisesRegex(ValueError, "transition"):
            self.match()

    def test_duplicate_and_invalid_ids(self):
        for value in (True, 0, -1, 1804, "0", "1;movie"):
            with self.subTest(value=value):
                self.data["frames"][1]["frame"] = value
                self.save_fixture()
                with self.assertRaisesRegex(ValueError, "sequence"):
                    self.match()

    def test_exact_and_partial_selection(self):
        _, rows = self.match()
        self.assertEqual(restore.select(rows, None), rows)
        self.assertEqual([row["frame"] for row in restore.select(rows, [2, 0])], [0, 2])
        for numbers in ([], [0, 0], [5]):
            with self.assertRaises(ValueError):
                restore.select(rows, numbers)

    def test_no_overwrite(self):
        self.output.mkdir()
        with patch.object(restore, "HERE", self.root), self.assertRaises(FileExistsError):
            restore.recover(self.movie, self.index, self.output)

    def test_decoder_failure_retains_reason_without_a_stale_log_path(self):
        def fail(command, log, total, size):
            log.write_text("Decoder failed at frame 42", encoding="utf-8")
            raise RuntimeError(f"FFmpeg exited with status 1; see {log}")

        with patch.object(restore, "HERE", self.root), patch.object(
                restore.evidence, "decode_and_extract", side_effect=fail):
            with self.assertRaisesRegex(ValueError, "Decoder failed at frame 42") as caught:
                restore.recover(self.movie, self.index, self.output, [0])
        self.assertNotIn("decode.log", str(caught.exception))
        self.assertFalse(self.output.exists())

    def test_png_mismatch_is_atomic(self):
        def fake_decode(command, log, total, size):
            self.assertIn("file,pipe", command)
            Image.new("RGB", size).save(log.parent / "selected_00000000.png")
            decoded = [{"n": i, "pts": i} for i in range(total)]
            return decoded, [decoded[0]], Fraction(1, 30), Fraction(30)

        with patch.object(restore, "HERE", self.root), patch.object(
                restore.evidence, "decode_and_extract", side_effect=fake_decode):
            with self.assertRaisesRegex(ValueError, "Frame 0 differs"):
                restore.recover(self.movie, self.index, self.output, [0])
        self.assertFalse(self.output.exists())
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ["identities.json", "index.json", "movie.mp4"])


if __name__ == "__main__":
    main()
