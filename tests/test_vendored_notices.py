"""Complete declared vendoring inventory, exact retained notices and copies.

These checks bind audited bytes and recorded permissions. They do not establish
an originating author's ownership independently. New third-party payloads need
an explicit inventory/source-notes update; matching an extension is not a grant.
Original procedural outputs are distinguished from vendored fonts and sounds.
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import tempfile
import unittest

from repository_guard import repository_files, sha

ROOT = Path(__file__).resolve().parents[1]
FONT_ROOT = Path("assets/fonts")
CC0_ROOT = Path("assets/sfx/cc0")
LEGACY_ROOT = Path("skills/direct-mental-world-motion/scripts/compositor/examples/assets")
SNAPSHOT_ROOT = Path("examples/documentary-grade-demo/acceptance/render-sources")
CATALOG_SHA = "294345df92df07cfd1bda518d5fc6936b57c844ff6df88577321eabc173f69b5"
COLLAGE_FONT_CATALOG_SHA = "ecc368c644f48bd910d3492ff1d4314597f06f71a74930fa7aa26702a6537be7"
SOUND_INVENTORY_SHA = "d3b7c056c4d274a1d2c1cb76075c153e603b1322fa2e066f0f0e563696c21f15"
CC0_NOTICE_SHA = "6706cb0639d1ea8c57708c3f3771bd3e9ed0fde6bc9b9152f609774493317ab7"
LEGACY_NOTICE_SHA = "0176ab9956cca76ec646bd86ae18b62a8d10b8a03c9b8669a4c3e7545afb92bb"
VOICE_NOTICE_SHA = "77d13a5e6cbe7277b4721033f9ad15707241c2832baa8c74ec823c9ee5ebf71c"
COLLAGE_ROOT = Path("third_party/documentary-collage-motion")
COLLAGE_NOTICE_SHA = "0bcf897d43559212d099059b3a2fa536644ae4b6c0d3ed0c2974312f54566292"
COLLAGE_SOURCE_COMMIT = "c2c32f4f26680fad736008cfea066403c24473c7"
LEGACY_FONTS = {
    "DejaVuSans.ttf": "d5de6e26f38030920860115764ca92d76451e8de5beed78196f7d641d641c900",
    "DejaVuSerif-Bold.ttf": "bbe9edba304f763c19316fc5ef15fd14d66af4a38876878940340077e5199047",
}
ADOPTION_NOTICES = {
    "Barty-Bart-motion-graphics-LICENSE.txt": ("MIT", "40a5f89f85b8345b3af943b0e2d28dc7199ff83ddf9d905cded0abcc38431672"),
    "CloudAI-X-threejs-skills-LICENSE.txt": ("MIT", "d26f12fa1a0e03fd5aa4d3cbf05262a9f1c684672d0864abac78b3bbb12b268c"),
    "HeyGen-hyperframes-LICENSE.txt": ("Apache-2.0", "4259155fb06f127687ee7b0a8a3682d45132db0f2da26cbc0b7a2d1e796436b8"),
    "iart-data-animation-skills-LICENSE.txt": ("MIT", "33d6cd35a20903b5e968a76a1e584a7aeae2c83e3e58ea58ecc50b889b83e668"),
    "iart-kinetic-typography-skills-LICENSE.txt": ("MIT", "33d6cd35a20903b5e968a76a1e584a7aeae2c83e3e58ea58ecc50b889b83e668"),
    "iart-motion-design-skills-LICENSE.txt": ("MIT", "33d6cd35a20903b5e968a76a1e584a7aeae2c83e3e58ea58ecc50b889b83e668"),
    "iart-motion-skills-LICENSE.txt": ("MIT", "33d6cd35a20903b5e968a76a1e584a7aeae2c83e3e58ea58ecc50b889b83e668"),
    "kajisho5-ffmpeg-skill-LICENSE.txt": ("MIT", "7522b29e4d6e90f2a8fab15f07d224b1064c70692a872be9996ac1a88cf474e9"),
    "openai-whisper-LICENSE.txt": ("MIT", "b5d65a59060e68c4ff940e1eddfa6f94b2d68fdf58ed7f4dd57721c997e35e9d"),
    "vyralcontent-content-skills-LICENSE.txt": ("MIT", "be8811056fcb4e42ffc633e7d6a81d24891b08df063e58178128c5061257265d"),
}


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _bound(root, relative, digest, errors):
    path = Path(root) / relative
    if not path.is_file():
        errors.append("Missing inventoried file: " + Path(relative).as_posix())
    elif path.is_symlink() or sha(path) != digest:
        errors.append("Changed inventoried bytes: " + Path(relative).as_posix())


def audit_fonts(root):
    root = Path(root)
    errors, covered, expected = [], {}, {"catalog.json", "collage-catalog.json", "notices/OpenSans-Debian-copyright.txt"}
    _bound(root, FONT_ROOT / "catalog.json", CATALOG_SHA, errors)
    _bound(root, FONT_ROOT / "collage-catalog.json", COLLAGE_FONT_CATALOG_SHA, errors)
    catalog = _read(root / FONT_ROOT / "catalog.json")
    collage = _read(root / FONT_ROOT / "collage-catalog.json")
    if collage.get("schema") != "documentary-collage-font-catalog/1" or any(
            row.get("license") != "OFL-1.1" for row in collage["fonts"].values()):
        errors.append("The separate collage fallback catalog must contain only audited OFL faces")
    for identity, record in [*catalog["fonts"].items(), *collage["fonts"].items()]:
        for field, digest in (("path", "sha256"), ("license_path", "license_sha256")):
            value = Path(record[field])
            if value.is_absolute() or ".." in value.parts:
                errors.append("Unconfined catalogue path: " + identity)
                continue
            expected.add(value.as_posix())
            _bound(root, FONT_ROOT / value, record[digest], errors)
        if record["license"] not in {"OFL-1.1", "Apache-2.0"} or not record.get("source"):
            errors.append("Font lacks an audited licence/source: " + identity)
        pair = (record["sha256"], FONT_ROOT / record["license_path"], record["license_sha256"])
        key = FONT_ROOT / record["path"]
        if key in covered and covered[key] != pair:
            errors.append("Shared face has inconsistent font/notice identity: " + identity)
        covered[key] = pair
    actual = {p.relative_to(root / FONT_ROOT).as_posix() for p in (root / FONT_ROOT).rglob("*") if p.is_file()}
    if actual != expected:
        errors.append("Unlisted or missing font-directory files: " + str(sorted(actual ^ expected)))
    _bound(root, FONT_ROOT / "notices/OpenSans-Debian-copyright.txt",
           "94d4b78643f99d7cfa872145b38da578299f401405ca5cba66a5c95bf13933b0", errors)
    for directory in (LEGACY_ROOT, SNAPSHOT_ROOT / LEGACY_ROOT):
        for name, digest in LEGACY_FONTS.items():
            _bound(root, directory / name, digest, errors)
            covered[directory / name] = (digest, directory / "DejaVu-LICENSE.txt", LEGACY_NOTICE_SHA)
        _bound(root, directory / "DejaVu-LICENSE.txt", LEGACY_NOTICE_SHA, errors)
    return errors, covered


def audit_sounds(root):
    root = Path(root)
    errors, covered = [], {}
    _bound(root, CC0_ROOT / "inventory.json", SOUND_INVENTORY_SHA, errors)
    _bound(root, CC0_ROOT / "LICENSES.md", CC0_NOTICE_SHA, errors)
    inventory = _read(root / CC0_ROOT / "inventory.json")
    expected = {"inventory.json", "LICENSES.md"}
    notice = (root / CC0_ROOT / "LICENSES.md").read_text(encoding="utf-8")
    if len(inventory["assets"]) != 109:
        errors.append("The audited sound inventory must contain all 109 retained assets")
    for record in inventory["assets"]:
        path = Path(record["path"])
        if path.is_absolute() or ".." in path.parts:
            errors.append("Unconfined sound inventory path")
            continue
        expected.add(path.as_posix())
        _bound(root, CC0_ROOT / path, record["sha256"], errors)
        rights = record["rights"]
        if (rights.get("spdx_id") != "CC0-1.0" or rights.get("evidence_sha256") != CC0_NOTICE_SHA
                or rights.get("evidence_path") != "LICENSES.md"
                or not rights.get("allows_derivatives") or not rights.get("allows_commercial")
                or "| " + path.as_posix() + " |" not in notice):
            errors.append("Sound lacks matching retained licence evidence: " + path.as_posix())
        covered[CC0_ROOT / path] = (record["sha256"], CC0_ROOT / "LICENSES.md", CC0_NOTICE_SHA)
    actual = {p.relative_to(root / CC0_ROOT).as_posix() for p in (root / CC0_ROOT).rglob("*") if p.is_file()}
    if actual != expected:
        errors.append("Unlisted or missing sound-directory files: " + str(sorted(actual ^ expected)))
    return errors, covered


def audit_notices(root):
    root = Path(root)
    errors = []
    notes = (root / "SOURCE_NOTES.md").read_text(encoding="utf-8")
    expected = {Path("third_party/licenses") / name for name in ADOPTION_NOTICES}
    expected.update({COLLAGE_ROOT / "LICENSE", COLLAGE_ROOT / "source_manifest.json"})
    actual = {p.relative_to(root) for p in (root / "third_party").rglob("*") if p.is_file()}
    if actual != expected:
        errors.append("Unlisted or missing third-party notice files: " + str(sorted(str(p) for p in actual ^ expected)))
    for name, (license_id, digest) in ADOPTION_NOTICES.items():
        relative = Path("third_party/licenses") / name
        _bound(root, relative, digest, errors)
        if relative.as_posix() not in notes:
            errors.append("Adoption notice is absent from SOURCE_NOTES.md: " + name)
        if (root / relative).is_file():
            text = (root / relative).read_text(encoding="utf-8")
            required = ("Apache License", "Version 2.0", "END OF TERMS AND CONDITIONS") if license_id == "Apache-2.0" else ("MIT License", "Copyright", "Permission is hereby granted")
            if any(value not in text for value in required):
                errors.append("Retained licence text is incomplete: " + name)
    for reference in ("assets/fonts/catalog.json", "assets/fonts/collage-catalog.json", "assets/sfx/cc0/inventory.json", (LEGACY_ROOT / "DejaVu-LICENSE.txt").as_posix()):
        if reference not in notes:
            errors.append("Inventory is absent from SOURCE_NOTES.md: " + reference)
    _bound(root, COLLAGE_ROOT / "LICENSE", COLLAGE_NOTICE_SHA, errors)
    manifest_path = root / COLLAGE_ROOT / "source_manifest.json"
    if manifest_path.is_file():
        manifest = _read(manifest_path)
        if manifest.get("commit") != COLLAGE_SOURCE_COMMIT or manifest.get("license") != "MIT":
            errors.append("Collage source revision or licence is not the inspected one")
        records = manifest.get("files", [])
        paths = {record.get("path") for record in records}
        if len(records) != 20 or len(paths) != 20:
            errors.append("Collage source review must retain all twenty distinct inspected files")
        for record in records:
            if record.get("path") == "LICENSE" and record.get("sha256") != COLLAGE_NOTICE_SHA:
                errors.append("Collage source licence hash differs from its retained notice")
            if Path(record.get("path", "")).name in {"archive_fetcher.py", "setup_env.sh"} and record.get("disposition") != "excluded":
                errors.append("Excluded upstream downloader or installer must remain excluded")
    if COLLAGE_SOURCE_COMMIT not in notes or (COLLAGE_ROOT / "LICENSE").as_posix() not in notes:
        errors.append("Collage source commit and retained notice must be in SOURCE_NOTES.md")
    return errors


def audit_published_payloads(root, covered):
    """Every shipped font/sound copy needs its own associated local notice."""
    root = Path(root)
    errors, extra = [], {}
    files = list(repository_files(root))
    approved_pairs = {(digest, license_digest) for digest, _, license_digest in covered.values()}
    # Portable demonstration packages may contain identical, locally bundled
    # profile font copies. Verify each association, never merely the filename.
    for path in files:
        if path.name != "look_profile.json":
            continue
        profile = _read(path)
        if profile.get("schema") != "documentary-look-profile/1":
            continue
        for record in profile.get("fonts", {}).values():
            font = (path.parent / record["path"]).resolve()
            notice = (path.parent / record["license_path"]).resolve()
            if not font.is_relative_to(root) or not notice.is_relative_to(root):
                errors.append("Published profile font or notice points outside the source tree")
                continue
            if (record["sha256"], record["license_sha256"]) not in approved_pairs:
                errors.append("Published profile contains a newly unregistered font/notice pair")
            relative = font.relative_to(root)
            extra[relative] = (record["sha256"], notice.relative_to(root), record["license_sha256"])
    all_covered = {**covered, **extra}
    for path in files:
        relative = path.relative_to(root)
        if path.suffix.lower() in {".ttf", ".otf", ".woff", ".woff2", ".ogg"}:
            if relative not in all_covered:
                errors.append("Published font/sound has no local inventory and notice association: " + relative.as_posix())
                continue
            digest, notice, notice_digest = all_covered[relative]
            _bound(root, relative, digest, errors)
            _bound(root, notice, notice_digest, errors)
    return errors


class VendoredNoticeTests(unittest.TestCase):
    def test_all_audited_fonts_and_notices_match_the_recorded_bytes(self):
        errors, covered = audit_fonts(ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(len(covered), 11)  # Seven unique catalog faces + two subsets and their frozen copies.

    def test_all_109_sound_payloads_keep_their_per_file_licence_entries(self):
        errors, covered = audit_sounds(ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(len(covered), 109)

    def test_every_retained_adoption_notice_is_complete_pinned_and_recorded(self):
        self.assertEqual(audit_notices(ROOT), [])

    def test_no_font_or_sound_copy_escapes_the_complete_notice_inventory(self):
        _, fonts = audit_fonts(ROOT)
        _, sounds = audit_sounds(ROOT)
        self.assertEqual(audit_published_payloads(ROOT, {**fonts, **sounds}), [])

    def test_all_baked_voice_sources_keep_synthesis_and_full_component_notices(self):
        voices = [path for path in repository_files(ROOT) if path.suffix.lower() == ".flac"]
        self.assertGreaterEqual(len(voices), 3)
        for path in voices:
            with self.subTest(path=path.relative_to(ROOT)):
                timing = _read(path.with_name("timing.json"))
                self.assertEqual(timing["voice_file"], path.name)
                self.assertEqual(timing["voice_sha256"], sha(path))
                self.assertEqual(timing["timing_basis"], "synthetic_timing")
                notice = path.parents[2] / "notices/FLITE-DEBIAN-COPYRIGHT.txt"
                self.assertEqual(sha(notice), VOICE_NOTICE_SHA)

    def test_unlisted_or_edited_font_payloads_and_notices_are_rejected(self):
        with tempfile.TemporaryDirectory(prefix="font-notice-negative-") as temporary:
            root = Path(temporary)
            for relative in (FONT_ROOT, LEGACY_ROOT, SNAPSHOT_ROOT / LEGACY_ROOT):
                shutil.copytree(ROOT / relative, root / relative)
            self.assertEqual(audit_fonts(root)[0], [])
            rogue = root / FONT_ROOT / "unlisted.ttf"
            rogue.write_bytes((root / FONT_ROOT / "Lato-Bold.ttf").read_bytes())
            self.assertTrue(any("Unlisted" in error for error in audit_fonts(root)[0]))
            rogue.unlink()
            notice = root / FONT_ROOT / "notices/Lato-copyright.txt"
            notice.write_text("Shortened notice")
            self.assertTrue(any("Changed inventoried bytes" in error for error in audit_fonts(root)[0]))
            font = root / FONT_ROOT / "Lato-Bold.ttf"
            font.write_bytes(font.read_bytes() + b"changed")
            self.assertTrue(any("Lato-Bold.ttf" in error for error in audit_fonts(root)[0]))
            collage_notice = root / FONT_ROOT / "notices/DMMono-OFL.txt"
            collage_notice.write_text("Missing actual licence terms")
            self.assertTrue(any("DMMono-OFL.txt" in error for error in audit_fonts(root)[0]))
            collage = root / FONT_ROOT / "collage-catalog.json"
            collage.write_bytes(collage.read_bytes() + b" ")
            self.assertTrue(any("collage-catalog.json" in error for error in audit_fonts(root)[0]))

    def test_an_identical_font_copy_still_needs_an_explicit_notice_association(self):
        with tempfile.TemporaryDirectory(prefix="copied-font-negative-") as temporary:
            root = Path(temporary)
            (root / "copy.ttf").write_bytes((ROOT / FONT_ROOT / "Lato-Bold.ttf").read_bytes())
            self.assertTrue(any("no local inventory" in error for error in audit_published_payloads(root, {})))


if __name__ == "__main__":
    unittest.main()
