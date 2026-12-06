"""Real subprocess checks for the optional Linux acceptance harness."""
import ctypes.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HARNESS = Path(__file__).with_name("run_offline_acceptance.py")
FFMPEG = shutil.which("ffmpeg")


class OfflineAcceptanceTests(unittest.TestCase):
    def run_harness(self, evidence, *arguments):
        return subprocess.run([sys.executable, str(HARNESS), "--evidence", str(evidence),
                               "--ffmpeg", FFMPEG, *arguments], capture_output=True, text=True,
                              timeout=30, check=False)

    @unittest.skipUnless(sys.platform == "linux" and FFMPEG and ctypes.util.find_library("seccomp"),
                         "Real kernel check needs existing Linux libseccomp and FFmpeg")
    def test_kernel_network_denial_is_inherited_and_optional_processes_are_blocked(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = Path(temporary) / "proof.json"
            result = self.run_harness(evidence, "--self-test-only")
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(evidence.read_text())
            self.assertEqual(report["status"], "scope_completed")
            self.assertEqual(report["self_test"]["parent_socket_errno"], 1)
            self.assertEqual(report["self_test"]["child_socket_errno"], 1)
            self.assertFalse(report["self_test"]["external_connection_attempted"])
            denied = report["network_restriction"]["denied_syscalls"]
            self.assertIn("socket", denied)
            self.assertIn("connect", denied)
            self.assertEqual(report["path_entries"], ["python", "python3", "ffmpeg"])
            blocked = report["process_audit"]["blocked_probes"]
            self.assertEqual({Path(item["executable"]).name for item in blocked}, {"blender", "node", "ffprobe"})
            self.assertTrue(all(not item["allowed"] for item in blocked))

    @unittest.skipUnless(FFMPEG, "Existing FFmpeg needed to validate a real invocation")
    def test_acceptance_does_not_overwrite_existing_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            evidence = Path(temporary) / "proof.json"
            evidence.write_bytes(b"retain this earlier evidence")
            result = self.run_harness(evidence, "--self-test-only")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(evidence.read_bytes(), b"retain this earlier evidence")

    @unittest.skipUnless(FFMPEG, "Existing FFmpeg needed to validate a real invocation")
    def test_forbidden_tier_and_tool_overrides_fail_before_creating_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for arguments in (("--tier", "A"), ("--tier=A",), ("--ffprobe", "/usr/bin/ffprobe"),
                              ("--blender=/usr/bin/blender",), ("--motion-skill", "/elsewhere")):
                with self.subTest(arguments=arguments):
                    result = self.run_harness(root / "proof.json", "--", "--out", str(root / "project"), *arguments)
                    self.assertEqual(result.returncode, 2)
                    self.assertFalse((root / "project").exists())
                    self.assertFalse((root / "proof.json").exists())

    @unittest.skipUnless(FFMPEG, "Existing FFmpeg needed to validate a real invocation")
    def test_evidence_cannot_make_a_fresh_project_nonempty(self):
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary) / "project"
            result = self.run_harness(out / "proof.json", "--", "--out", str(out), "--prepare-only")
            self.assertEqual(result.returncode, 2)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
