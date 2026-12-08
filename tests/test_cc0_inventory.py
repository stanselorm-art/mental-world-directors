"""Verify the exact vendored CC0 payload and its local provenance inventory.

The upstream notice is evidence only. Operational selection never imports its
nonbundled source list. These checks use no network or optional dependencies.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "assets" / "sfx" / "cc0"
UPSTREAM_COMMIT = "3d83d987d658601d8a1269eb691622bdcd427335"
NOTICE_SHA256 = "6706cb0639d1ea8c57708c3f3771bd3e9ed0fde6bc9b9152f609774493317ab7"
ROOT_LICENSE_SHA256 = "40a5f89f85b8345b3af943b0e2d28dc7199ff83ddf9d905cded0abcc38431672"


def blob_sha(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes([0]) + raw).hexdigest()


class CC0InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (BUNDLE / "inventory.json").read_text(encoding="utf-8")
        cls.inventory = json.loads(cls.text)
        cls.assets = cls.inventory["assets"]

    def test_all_vendored_audio_has_pinned_bytes_and_license_evidence(self):
        inventory = self.inventory
        self.assertEqual(inventory["schema"], "mental-world-cc0-sfx/1")
        self.assertEqual(inventory["upstream"]["commit"], UPSTREAM_COMMIT)
        self.assertEqual(inventory["upstream"]["repository"], "Barty-Bart/motion-graphics")
        self.assertEqual(len(self.assets), 109)
        self.assertEqual(inventory["file_count"], len(self.assets))
        paths = [asset["path"] for asset in self.assets]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertEqual(len({asset["id"] for asset in self.assets}), len(self.assets))
        actual = {p.relative_to(BUNDLE).as_posix() for p in BUNDLE.rglob("*") if p.is_file()}
        self.assertEqual(actual, set(paths) | {"LICENSES.md", "inventory.json"})
        notice = (BUNDLE / "LICENSES.md").read_bytes()
        self.assertEqual(hashlib.sha256(notice).hexdigest(), NOTICE_SHA256)
        self.assertEqual(blob_sha(notice), "a0088cdeddcb1b90bb65fb199cd308e752fdefd3")
        total = 0
        for asset in self.assets:
            with self.subTest(path=asset["path"]):
                relative = PurePosixPath(asset["path"])
                self.assertFalse(relative.is_absolute())
                self.assertNotIn("..", relative.parts)
                self.assertNotIn(chr(92), str(relative))
                path = BUNDLE.joinpath(*relative.parts)
                self.assertTrue(path.resolve().is_relative_to(BUNDLE.resolve()))
                self.assertFalse(path.is_symlink())
                raw = path.read_bytes()
                self.assertTrue(raw.startswith(b"OggS"))
                self.assertEqual(asset["size_bytes"], len(raw))
                self.assertEqual(asset["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(asset["git_blob_sha"], blob_sha(raw))
                self.assertEqual(asset["rights"]["status"], "public_domain")
                self.assertEqual(asset["rights"]["license"], "CC0 1.0")
                self.assertEqual(asset["rights"]["spdx_id"], "CC0-1.0")
                self.assertIs(asset["rights"]["allows_derivatives"], True)
                self.assertIs(asset["rights"]["allows_commercial"], True)
                self.assertEqual(asset["rights"]["evidence_path"], "LICENSES.md")
                self.assertEqual(asset["rights"]["evidence_sha256"], NOTICE_SHA256)
                self.assertIn("| " + asset["path"] + " |", notice.decode("utf-8"))
                total += len(raw)
        self.assertEqual(total, 2381752)
        self.assertEqual(inventory["total_bytes"], total)

    def test_operational_inventory_contains_local_audio_and_no_excluded_sources(self):
        self.assertNotIn("mixkit", self.text.lower())
        self.assertNotIn("runtime_url", self.text)
        for asset in self.assets:
            with self.subTest(path=asset["path"]):
                self.assertEqual(asset["kind"], "sfx")
                self.assertTrue(asset["path"].endswith(".ogg"))
                self.assertNotIn("://", asset["path"])
                source = asset["source"]
                self.assertEqual(source["upstream_commit"], UPSTREAM_COMMIT)
                self.assertEqual(source["upstream_path"], "skills/sound-effects/sfx/" + asset["path"])
                self.assertTrue(source["creator"])
                self.assertTrue(source["original_source_url"].startswith(("https://freesound.org/", "https://kenney.nl/")))
                self.assertEqual(
                    source["repository_file_url"],
                    "https://github.com/Barty-Bart/motion-graphics/blob/"
                    + UPSTREAM_COMMIT + "/" + source["upstream_path"],
                )
                self.assertEqual(asset["audio"]["codec"], "vorbis")
                self.assertEqual(asset["audio"]["sample_rate"], 48000)
                self.assertIn(asset["audio"]["channels"], (1, 2))
                self.assertGreater(asset["audio"]["duration_ts"], 0)
        license_path = ROOT / "third_party" / "licenses" / "Barty-Bart-motion-graphics-LICENSE.txt"
        self.assertEqual(hashlib.sha256(license_path.read_bytes()).hexdigest(), ROOT_LICENSE_SHA256)

    def test_core_categories_are_present_and_paper_fallback_is_explicit(self):
        categories = {asset["category"] for asset in self.assets}
        self.assertTrue({"whoosh", "impact", "riser", "click"} <= categories)
        self.assertEqual(self.inventory["family_aliases"]["mechanical_click"], ["click", "tick"])
        self.assertTrue({"paper_rustle", "page_turn"} <= set(self.inventory["procedural_fallback_families"]))
        self.assertNotIn("paper", categories)
        paths = {asset["path"] for asset in self.assets}
        self.assertTrue(set(self.inventory["upstream_default_kit"]) <= paths)
        self.assertEqual(len(self.inventory["upstream_default_kit"]), 6)


if __name__ == "__main__":
    unittest.main()
