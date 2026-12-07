"""Literal publication guard for prohibited credential/service instructions.

The only content exemptions are the root source-notes file and the exact root
README policy section. Patterns use normal regular-expression character classes
so their own source does not contain the prohibited literal. Negative fixtures
assemble the literal at runtime; test files are scanned like every other file.
This is a literal-pattern check, not general network information-flow analysis.
"""
from __future__ import annotations

from pathlib import Path
import re
import tempfile
import unittest

from repository_guard import repository_files

ROOT = Path(__file__).resolve().parents[1]
POLICY_HEADING = "Asset folders and no-connector policy"
RULES = {
    "credential_key": rb"api(?:_|-|[ ])*k[e]y",
    "server_install": rb"mcp\s+a[d]d\b",
    "authorization_token": rb"\bbea[r]er\b",
    "hosted_video_identifier": rb"higgs[f]ield",
    "hosted_voice_identifier": rb"eleven[l]abs",
    "remote_craft_route": rb"iart[.]ai/a[p]i",
    "remote_avatar_route": rb"heygen[.]com/a[p]i",
    "remote_server_host": rb"https?://(?:[a-z0-9-]+\.)*m[c]p[.-][^\s<>\"']+",
    "remote_server_path": rb"https?://[^\s<>\"']*/m[c]p(?:[/?#]|$)",
    "other_generation_endpoint": rb"https?://(?:api[.]replicate[.]com|(?:queue[.]|api[.]|run[.])?fal[.](?:ai|run)|api[.]runwayml[.]com)(?:[/:?#]|$)",
}
COMPILED = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in RULES.items()}


def policy_ranges(payload):
    """Find one actual Markdown section, respecting headings and code fences."""
    text = payload.decode("utf-8")
    ranges, start, level, offset, fence = [], None, None, 0, None
    for line in text.splitlines(keepends=True):
        length = len(line.encode("utf-8"))
        fenced = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fenced:
            marker = fenced.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
            offset += length
            continue
        heading = re.match(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line.rstrip("\r\n")) if fence is None else None
        if heading:
            current = len(heading.group(1))
            if start is not None and current <= level:
                ranges.append((start, offset))
                start, level = None, None
            if heading.group(2) == POLICY_HEADING:
                if current != 3:
                    raise ValueError("README policy must retain its exact level-three heading")
                start, level = offset, current
        offset += length
    if start is not None:
        ranges.append((start, offset))
    if len(ranges) > 1:
        raise ValueError("README must not expand the content exemption with duplicate policy sections")
    return ranges


def scan_payload(relative, payload):
    relative = Path(relative).as_posix()
    if relative == "SOURCE_NOTES.md":
        return []
    exempt = policy_ranges(payload) if relative == "README.md" else []
    failures = []
    # Scan raw bytes, including binary payloads. A NUL byte or unusual extension
    # does not create a content-policy exemption.
    for name, pattern in COMPILED.items():
        for match in pattern.finditer(payload):
            if any(start <= match.start() and match.end() <= end for start, end in exempt):
                continue
            failures.append({"path": relative, "line": payload.count(b"\n", 0, match.start()) + 1,
                             "byte_offset": match.start(), "rule": name})
    return failures


def scan_repository(root):
    return [hit for path in repository_files(root)
            for hit in scan_payload(path.relative_to(root), path.read_bytes())]


class NoConnectorPolicyTests(unittest.TestCase):
    def test_every_publication_file_obeys_the_exact_content_policy(self):
        self.assertEqual(len(policy_ranges((ROOT / "README.md").read_bytes())), 1)
        self.assertEqual(scan_repository(ROOT), [])

    def test_each_required_literal_and_endpoint_family_is_detected(self):
        examples = {
            "credential_key": b"API" + b"_KEY = value",
            "server_install": b"mcp" + b" add local-name",
            "authorization_token": b"Bea" + b"rer value",
            "hosted_video_identifier": b"Higgs" + b"field",
            "hosted_voice_identifier": b"Eleven" + b"Labs",
            "remote_craft_route": b"https://iart.ai/" + b"api/render",
            "remote_avatar_route": b"https://heygen.com/" + b"api/render",
            "remote_server_host": b"https://" + b"mcp.example.invalid/tools",
            "remote_server_path": b"https://example.invalid/" + b"mcp/tools",
            "other_generation_endpoint": b"https://api." + b"replicate.com/v1/models",
        }
        for rule, literal in examples.items():
            with self.subTest(rule=rule):
                self.assertIn(rule, {hit["rule"] for hit in scan_payload("runtime.py", literal)})
        for separator in (b"", b"-", b" "):
            self.assertTrue(scan_payload("config.txt", b"api" + separator + b"key"))

    def test_only_the_root_notes_and_actual_policy_section_are_exempt(self):
        token = b"Eleven" + b"Labs"
        self.assertEqual(scan_payload("SOURCE_NOTES.md", token), [])
        self.assertTrue(scan_payload("nested/SOURCE_NOTES.md", token))
        heading = ("### " + POLICY_HEADING + "\n").encode()
        readme = b"# Repository\n" + token + b"\n" + heading + token + b"\n#### Detail\n" + token + b"\n## Usage\n" + token
        failures = scan_payload("README.md", readme)
        self.assertEqual(len(failures), 2)
        self.assertEqual({hit["line"] for hit in failures}, {2, 8})
        self.assertEqual(len(scan_payload("docs/README.md", readme)), 4)

    def test_quoted_headings_and_duplicate_sections_do_not_expand_exemptions(self):
        token = b"Higgs" + b"field"
        heading = ("### " + POLICY_HEADING + "\n").encode()
        code = b"```markdown\n" + heading + token + b"\n```\n"
        self.assertTrue(scan_payload("README.md", code))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            scan_payload("README.md", heading + token + b"\n## Use\n" + heading + token)

    def test_documentation_fixtures_tests_and_binary_files_have_no_blanket_exception(self):
        token = b"api" + b"_key"
        with tempfile.TemporaryDirectory(prefix="publication-policy-") as temporary:
            root = Path(temporary)
            names = ("guide.md", "fixture.json", "vendor/tool.js", "tests/guard.py", "opaque.bin")
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"\0" + token if name.endswith(".bin") else token)
            self.assertEqual({hit["path"] for hit in scan_repository(root)}, set(names))


if __name__ == "__main__":
    unittest.main()
