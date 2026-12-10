"""Check publication text, acquisition code and the actual provider contract.

Only historical service names in the root source notes and the exact root
README policy section have a citation exception. Credentials, setup commands
and endpoints have none. The static checks cover common patterns and imports.
Runtime tests exercise detection, refused calls and the complete plan.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from repository_guard import repository_files

ROOT = Path(__file__).resolve().parents[1]
MOTION = "skills/direct-mental-world-motion"
PROVIDER = MOTION + "/scripts/image_provider.py"
ADAPTER_GUIDE = MOTION + "/references/image-sourcing-adapters.md"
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
    "generation_host": rb"https?://(?:api[.](?:openai|suno|stability|luma[l]abs|klingai|udio)[.](?:com|ai|run)|(?:api[.])?eleven[l]abs[.]io|texttospeech[.]googleapis[.]com|(?:api[.])?sunoapi[.]org)\b",
    "generation_route": rb"https?://[^\s<>\"']*?/(?:v\d+/)?(?:(?:audio|music|voice|video|images?)/(?:speech|synthesi[sz]e|create|generat(?:e|ions?)|tts)|text[-_]to[-_](?:speech|music|video)|(?:voices?[:/])?synthesizeSpeech|generate[-_](?:music|voice|video)|tts)\b",
    "package_setup": rb"\b(?:(?:pip(?:x|\d+(?:[.]\d+)?)?|uv|poetry|conda|apt(?:-get)?|brew|winget|choco|scoop|yum|dnf|npm|pnpm|yarn|bun)(?:[ \t]+--?[\w-]+)*[ \t]+(?:install|add)\b|p?npm[ \t]+(?:i|ci)\b|pacman[ \t]+-S\b)",
    "account_setup": rb"\b(?:sign[ -]?up\s+(?:for|at|with|to|on|here)|(?:create|open|register)\s+(?:an?|your)(?:\s+(?:new|free|developer|trial))?\s+account)\b",
    "image_quota": rb"\b(?:(?:at most|no more than|maximum of|only generate|generate only|limit to)\s+\d+\s+(?:generated\s+)?images\b|(?:limit|cap|restrict)\s+(?:the\s+)?(?:number of\s+)?(?:generated\s+)?images\s+(?:to|at)\s+\d+|(?:max_(?:generated_)?images|image_(?:quota|count_limit|limit|cap|budget))[\s\"']*[:=]\s*\d+)",
}
# Fixed substrings avoid repeated costly regex scans of large binary evidence.
# A missing prefilter always falls through to the complete expression.
TRIGGERS = {
    "credential_key": (b"api",), "server_install": (b"mcp",), "authorization_token": (b"bea",),
    "hosted_video_identifier": (b"higgs",), "hosted_voice_identifier": (b"eleven",),
    "remote_craft_route": (b"iart.",), "remote_avatar_route": (b"heygen.",),
    "package_setup": (b"install", b" add", b"\tadd", b"npm ", b"npm\t", b"pacman"),
    "account_setup": (b"sign", b"account"), "image_quota": (b"image",),
}
COMPILED = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in RULES.items()}
IMAGE_DEFS = {"request_image", "detect_providers", "fetch_web_image", "provider_order",
              "register_web_image", "ImageSession", "generate_image", "download_image"}
NETWORK_CLIENTS = {"requests", "urllib3", "httpx", "aiohttp", "http.client", "pycurl",
                   "openai", "replicate", "fal_client", "edge_tts", "diffusers", "huggingface_hub"}


def _image_list(node, local):
    if isinstance(node, ast.Name):
        return node.id in {"image_rows", "planned_images", "required_images", "image_plan"} or (
            local and node.id in {"rows", "images", "prepared"})
    return (isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant)
            and node.slice.value == "images")


def _image_count(node, local):
    return (isinstance(node, ast.Name) and node.id in {"total_images", "image_count"}
            or isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "len" and len(node.args) == 1 and _image_list(node.args[0], local))


def acquisition_violations(relative, source):
    """Allow clients of the shared API, local URL parsing and offline probes."""
    approved = relative in {PROVIDER, ADAPTER_GUIDE}
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        # Partial documentation examples also receive the literal checks.
        return
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not approved and (node.name in IMAGE_DEFS or node.name.endswith("ImageProvider")):
                yield node, "misplaced_image_provider"
        if isinstance(node, (ast.ImportFrom, ast.Import)):
            modules = ([item.name for item in node.names] if isinstance(node, ast.Import)
                       else [node.module or "", *((node.module or "") + "." + item.name for item in node.names)])
            for module in modules:
                if any(module == m or module.startswith(m + ".") for m in NETWORK_CLIENTS):
                    yield node, "unsupported_client"
                    break
                if not approved and module == "urllib.request":
                    yield node, "misplaced_web_fetch"
                    break
        if isinstance(node, ast.Call):
            call = ast.unparse(node.func)
            if call in {"__import__", "import_module", "importlib.import_module"} and node.args:
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and (arg.value in NETWORK_CLIENTS or
                        arg.value == "urllib.request" and not approved):
                    yield node, "unsupported_client"
            if call in {"socket.create_connection", "socket.getaddrinfo"}:
                yield node, "direct_network"
            if not approved and call.split(".")[-1] in {"urlopen", "urlretrieve", "build_opener"}:
                yield node, "misplaced_web_fetch"
            if call.endswith((".images.generate", ".images.create", ".images.edit", ".audio.speech.create")):
                yield node, "embedded_generation_client"
            if call in {"min", "islice", "itertools.islice"} and any(
                    _image_list(arg, approved) or _image_count(arg, approved) for arg in node.args):
                yield node, "image_quota"
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            if _image_list(node.value, approved) and node.slice.lower is None and node.slice.upper is not None:
                yield node, "image_quota"
        if isinstance(node, ast.Compare) and _image_count(node.left, approved):
            if any(isinstance(op, (ast.Gt, ast.GtE)) for op in node.ops):
                yield node, "image_quota"
        if isinstance(node, (ast.List, ast.Tuple)) and node.elts:
            words = [str(item.value) for item in node.elts if isinstance(item, ast.Constant)]
            if words and words[0] in {"curl", "wget"}:
                yield node, "external_fetch"
            if COMPILED["package_setup"].search(" ".join(words).encode()):
                yield node, "package_setup"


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
    exempt = policy_ranges(payload) if relative == "README.md" else []
    failures = []
    # Scan raw bytes, including binary payloads. A NUL byte or unusual extension
    # does not create a content-policy exemption.
    lower = payload.lower()
    for name, pattern in COMPILED.items():
        prefixes = TRIGGERS.get(name, (b"http",) if RULES[name].startswith(b"http") else ())
        if prefixes and not any(key in lower for key in prefixes):
            continue
        for match in pattern.finditer(payload):
            if name in {"hosted_video_identifier", "hosted_voice_identifier"} and (
                    relative == "SOURCE_NOTES.md" or
                    any(start <= match.start() and match.end() <= end for start, end in exempt)):
                continue
            failures.append({"path": relative, "line": payload.count(b"\n", 0, match.start()) + 1,
                             "byte_offset": match.start(), "rule": name})
    suffix = Path(relative).suffix.lower()
    snippets = []
    if suffix in {".py", ".pyw"}:
        snippets = [(0, payload)]
    elif suffix == ".md":
        snippets = [(m.start(1), m[1]) for m in re.finditer(
            rb"(?ims)^\s*(?:~~~|\x60{3})(?:py|python[0-9]*)?\s*\n(.*?)^\s*(?:~~~|\x60{3})", payload)]
    for offset, source in snippets:
        for node, rule in acquisition_violations(relative, source):
            line = payload.count(b"\n", 0, offset) + node.lineno
            failures.append({"path": relative, "line": line, "rule": rule})
    if suffix in {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".md", ".sh", ".ps1"}:
        for match in re.finditer(
                rb"(?im)(?:\bfetch\s*\(|\bnew\s+XMLHttpRequest\b|\b(?:curl|wget|Invoke-WebRequest)\s+"
                rb"|\b(?:https?|axios)\.(?:get|post|request)\s*\(|\b(?:async\s+)?function\s+"
                rb"(?:fetchWebImage|requestImage|detectProviders|generateImage)\s*\()", payload):
            failures.append({"path": relative, "line": payload.count(b"\n", 0, match.start()) + 1,
                             "rule": "external_fetch"})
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

    def test_no_setup_credentials_or_media_endpoints_even_in_the_adapter_or_source_notes(self):
        heading = ("### " + POLICY_HEADING + "\n").encode()
        cases = [b"pip" + b" install a-client", b"npm" + b" i package", b"API" + b"_KEY",
                 b"Sign" + b" up for a trial", b"Create a new" + b" account",
                 b"https://api." + b"suno.ai/generate", b"https://host.invalid/" + b"v1/audio/speech",
                 b"https://host.invalid/" + b"video/generate", b"https://host.invalid/" + b"music/create"]
        for path in ("README.md", "SOURCE_NOTES.md", PROVIDER, ADAPTER_GUIDE, "voice.py"):
            for case in cases:
                with self.subTest(path=path, case=case):
                    self.assertTrue(scan_payload(path, heading + case))

    def test_urllib_image_fetch_is_confined_but_consumers_can_use_the_shared_boundary(self):
        snippet = b"from urllib.request import urlopen as open_image\ndef fetch_web_image(url):\n    return open_image(url)"
        block = b"\x60\x60\x60python\n" + snippet + b"\n\x60\x60\x60\n"
        self.assertFalse(scan_payload(PROVIDER, snippet))
        self.assertFalse(scan_payload(ADAPTER_GUIDE, block))
        self.assertTrue(scan_payload("examples/image_provider.py", snippet))
        self.assertTrue(scan_payload("docs/image-sourcing-adapters.md", block))
        self.assertTrue(scan_payload("extra.py", b"class OtherImageProvider:\n    pass"))
        self.assertTrue(scan_payload("extra.py", b"def request_image():\n    return 1"))
        self.assertTrue(scan_payload("extra.js", b"fetch('https://example.org/photo')"))
        for bad in (b"from httpx import Client", b"import requests as net",
                    b"client.images.generate()", b"subprocess.run(['wget', url])"):
            with self.subTest(bad=bad):
                self.assertTrue(scan_payload(PROVIDER, bad))
        for ok in (b"from urllib.parse import urlparse", b"from image_provider import fetch_web_image",
                   b"from image_provider import detect_providers\nreport = detect_providers()"):
            self.assertFalse(scan_payload("consumer.py", ok))

    def test_distinguish_total_image_rationing_from_batch_and_file_bounds(self):
        for cut in (b"MAX_IMAGES " + b"= 6", b"limit images" + b" to 12", b"plan['images'][:10]",
                    b"min(len(rows), 8)", b"if len(rows) > 50: raise ValueError()"):
            with self.subTest(cut=cut):
                self.assertIn("image_quota", {r["rule"] for r in scan_payload(PROVIDER, cut)})
        for allowed in (b"if len(raw) > byte_budget: raise ValueError()",
                        b"for i in range(0,len(rows),8): process(rows[i:i+8])",
                        b"if len(rows) != expected_count: raise ValueError()"):
            self.assertFalse(scan_payload(PROVIDER, allowed))

    def test_provider_discovery_requires_evidence_and_no_service_access(self):
        with patch.object(sys, "path", [str(ROOT / MOTION / "scripts"), *sys.path]):
            import image_provider as images
        with patch.object(images, "build_opener", side_effect=AssertionError("Unexpected network")):
            live = images.detect_providers()["providers"]
            self.assertEqual([row["kind"] for row in live if row["available"]], ["procedural"])
            adapter = Mock(side_effect=AssertionError("Detection must not invoke an adapter"))
            entry = dict(id="existing", name="fixture", kind="connector", mode="callback",
                         available=True, already_installed=True, enabled=True, observed_in_session=True,
                         evidence="Local fixture", paid=True)
            for missing in (None, "observed_in_session", "evidence", "enabled", "already_installed", "paid"):
                row = {k: v for k, v in entry.items() if k != missing}
                caps = {"schema": images.CAPABILITY_SCHEMA, "providers": [row]}
                detected = images.detect_providers(caps, {"existing": adapter})["providers"][0]
                self.assertEqual(detected["available"], missing is None)
                self.assertFalse(images.detect_providers(caps)["providers"][0]["available"])
            adapter.assert_not_called()

    def test_every_planned_image_survives_refusal_without_a_paid_call(self):
        with patch.object(sys, "path", [str(ROOT / MOTION / "scripts"), *sys.path]):
            import image_provider as images
            from build_look_profile import build_profile
            from look_profile import load_profile
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            profile = root / "look" / "look_profile.json"
            build_profile(output=profile)
            load_profile(profile)
            observed = dict(name="fixture", mode="callback", available=True, already_installed=True,
                            enabled=True, observed_in_session=True, evidence="Local fixture")
            caps = {"schema": images.CAPABILITY_SCHEMA, "providers": [
                dict(observed, id="built_in", kind="host", paid=False),
                dict(observed, id="optional", kind="connector", paid=True)]}
            refused = Mock(side_effect=images.ProviderRefused("fixture rate limit"))
            paid = Mock(side_effect=AssertionError("No paid approval"))
            adapters = {"built_in": refused, "optional": paid}
            rows = [dict(id=f"p{i}", shot_id=f"S{i}", purpose="texture", prompt=f"Fibre study {i}",
                         size=[32, 32], aspect="1:1", subject_kind="illustrative") for i in range(129)]
            full = images.ImageSession(root / "full", caps, adapters)
            plan = full.create_plan(rows, look_profile=profile)
            self.assertEqual(plan["total_images"], len(rows))
            self.assertEqual([r["id"] for r in plan["images"]], [r["id"] for r in rows])
            # Use a separate small plan for real disk writes and refusal recovery.
            short = images.ImageSession(root / "small", caps, adapters)
            short.create_plan(rows[:4], look_profile=profile)
            report = short.run_plan(look_profile=profile)
            self.assertEqual(refused.call_count, 4)
            paid.assert_not_called()
            saved = json.loads(short.plan_path.read_text())
            self.assertEqual(saved["completed_images"], 4)
            self.assertEqual(len(saved["substitutions"]), 4)
            self.assertEqual(report["status"], "complete")
            for row in saved["images"]:
                self.assertEqual(row["result"]["provider"], "procedural")
                self.assertTrue(Path(row["result"]["path"]).is_file())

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
