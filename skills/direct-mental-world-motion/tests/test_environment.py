"""Local capability selection, safe discovery and honest resource reporting."""
import importlib.util
import ctypes
import json
from pathlib import Path
import subprocess
import tempfile
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[1] / "scripts" / "detect_environment.py"
SPEC = importlib.util.spec_from_file_location("environment_detector", MODULE)
detector = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(detector)


def installed(version=None):
    return {"available": True, "path": "/native/tool", "version": version,
            "version_tuple": [int(value) for value in version.split(".")] if version else None, "error": None}


def absent():
    return {"available": False, "path": None, "version": None, "version_tuple": None, "error": None}


def capabilities():
    return ({"ffmpeg": installed(), "ffprobe": absent(), "node": absent(), "blender": absent()},
            {"pillow": {"available": True}, "numpy": {"available": True}}, {"available": False})


def probe_result(stdout="", ok=True):
    return {"ok": ok, "stdout": stdout, "stderr": "", "error": None if ok else "probe failed"}


class EnvironmentTests(unittest.TestCase):
    def test_python_ffmpeg_without_node_or_ffprobe_is_tier_b(self):
        tools, modules, remotion = capabilities()
        tier, caps, _ = detector.select_tier(tools, modules, remotion)
        self.assertEqual(tier, "B")
        self.assertTrue(caps["brand_engine_recalculation"])
        self.assertTrue(caps["python_brand_engine"])
        self.assertTrue(caps["pcm_wav_probe"])

    def test_node_alone_does_not_promote_tier(self):
        tools, modules, remotion = capabilities()
        tools["node"] = installed("22.0.0")
        self.assertEqual(detector.select_tier(tools, modules, remotion)[0], "B")

    def test_blender_requires_42_and_a_2d_compositor(self):
        tools, modules, remotion = capabilities()
        tools["blender"] = installed("4.1.9")
        self.assertEqual(detector.select_tier(tools, modules, remotion)[0], "B")
        tools["blender"] = installed("4.2.0")
        self.assertEqual(detector.select_tier(tools, modules, remotion)[0], "A")
        modules["numpy"]["available"] = False
        self.assertEqual(detector.select_tier(tools, modules, remotion)[0], "C")

    def test_remotion_picture_path_can_use_tier_a_without_blender(self):
        tools, modules, remotion = capabilities()
        tools["node"] = installed("22.0.0")
        remotion["available"] = True
        self.assertEqual(detector.select_tier(tools, modules, remotion)[0], "A")

    def test_no_ffmpeg_is_plan_only(self):
        tools, modules, remotion = capabilities()
        tools["ffmpeg"] = absent()
        tools["blender"] = installed("4.2.0")
        remotion["available"] = True
        self.assertEqual(detector.select_tier(tools, modules, remotion)[0], "C")

    def test_windows_blender_program_files_glob_preserves_spaces(self):
        executable = r"D:\Program Files\Blender Foundation\Blender 4.3\blender.exe"
        with patch.object(detector.glob, "glob", return_value=[executable]) as search:
            result = detector.common_blender_candidates("Windows", {"ProgramFiles": r"D:\Program Files"})
        self.assertIn(executable, result)
        self.assertEqual(search.call_args_list[0].args[0], r"D:\Program Files\Blender Foundation\*\blender.exe")

    def test_explicit_blender_does_not_search_unrelated_installations(self):
        path = "/specific/blender"
        with patch.object(detector, "resolve_tool", return_value=path), patch.object(detector, "common_blender_candidates") as common:
            self.assertEqual(detector.discover_blender(path, {}, "Windows"), [path])
        common.assert_not_called()

    def test_version_probes_are_bounded_argument_arrays(self):
        response = subprocess.CompletedProcess([], 0, "Blender 4.2.3\n", "")
        with patch.object(detector.subprocess, "run", return_value=response) as run:
            state = detector.tool_status("blender", "/app with spaces/blender")
        self.assertTrue(state["available"])
        self.assertEqual(state["version_tuple"], [4, 2, 3])
        self.assertEqual(run.call_args.args[0], ["/app with spaces/blender", "--version"])
        self.assertEqual(run.call_args.kwargs["timeout"], detector.PROBE_TIMEOUT_SECONDS)
        self.assertNotIn("shell", run.call_args.kwargs)

    def test_failed_or_unrecognizable_executable_is_not_available(self):
        with patch.object(detector, "run_probe", return_value=probe_result("not blender")):
            state = detector.tool_status("blender", "/path/blender")
        self.assertFalse(state["available"])
        self.assertIn("recognizable", state["error"])

    def test_probe_timeout_degrades_capability_instead_of_hanging(self):
        with patch.object(detector.subprocess, "run", side_effect=subprocess.TimeoutExpired(["node"], 5)):
            result = detector.run_probe("node", ["--version"])
        self.assertFalse(result["ok"])
        self.assertIn("timed out", result["error"])

    def test_local_remotion_requires_existing_browser_and_matching_versions(self):
        packages = {name: {"available": True, "version": "4.0.300", "path": "/local/node_modules/" + name}
                    for name in ("remotion", "@remotion/renderer", "@remotion/cli")}
        with tempfile.TemporaryDirectory(prefix="npx-install-project-") as directory:
            project = Path(directory)
            with patch.object(detector, "run_probe", return_value=probe_result(json.dumps(packages))), patch.object(detector, "browser_candidates", return_value=[]):
                missing = detector.inspect_remotion(installed("22.0.0"), project, None, {}, "Linux")
            self.assertFalse(missing["available"])
            with patch.object(detector, "run_probe", side_effect=[probe_result(json.dumps(packages)), probe_result("Chromium 130.0")]) as probe, patch.object(detector, "browser_candidates", return_value=["/local/chrome"]):
                ready = detector.inspect_remotion(installed("22.0.0"), project, None, {}, "Linux")
            self.assertTrue(ready["available"])
            # Check every actual command, without treating a project path as executable code.
            self.assertEqual([call.args for call in probe.call_args_list], [
                (installed("22.0.0")["path"], ["-e", detector.REMOTION_QUERY, str(project)]),
                ("/local/chrome", ["--version"]),
            ])
            self.assertNotRegex(detector.REMOTION_QUERY, r"\b(?:npx|install|child_process)\b")
            self.assertIn("require.resolve", probe.call_args_list[0].args[1][1])
            packages["@remotion/renderer"]["version"] = "4.0.200"
            with patch.object(detector, "run_probe", side_effect=[probe_result(json.dumps(packages)), probe_result("Chromium 130.0")]), patch.object(detector, "browser_candidates", return_value=["/local/chrome"]):
                mismatch = detector.inspect_remotion(installed("22.0.0"), project, None, {}, "Linux")
            self.assertFalse(mismatch["available"])

    def test_absent_remotion_version_is_not_a_matching_installation(self):
        packages = {name: {"available": True, "version": None, "path": "/local/" + name}
                    for name in ("remotion", "@remotion/renderer", "@remotion/cli")}
        with tempfile.TemporaryDirectory() as directory, patch.object(detector, "run_probe", side_effect=[probe_result(json.dumps(packages)), probe_result("Chromium 130.0")]), patch.object(detector, "browser_candidates", return_value=["/local/chrome"]):
            result = detector.inspect_remotion(installed("22.0.0"), Path(directory), None, {}, "Linux")
        self.assertFalse(result["available"])
        self.assertFalse(result["version_consistent"])

    def test_missing_node_never_runs_remotion_query(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(detector, "run_probe") as probe:
            result = detector.inspect_remotion(absent(), Path(directory), None, {}, "Linux")
        self.assertFalse(result["available"])
        probe.assert_not_called()

    def test_unknown_limits_remain_null(self):
        with patch.object(detector, "_read_proc_memory", return_value={}), patch.object(detector, "_read_cgroup_memory", return_value=(None, None)), patch.object(detector, "_read_rlimits", return_value=(None, None)):
            result = detector.resource_limits({})
        for key in ("physical_ram_bytes", "available_ram_bytes", "memory_limit_bytes", "wall_time_limit_seconds", "cpu_time_limit_seconds"):
            self.assertIsNone(result[key])

    def test_container_ram_and_cpu_limits_are_not_host_wall_time(self):
        with patch.object(detector, "_read_proc_memory", return_value={"MemTotal": 64000, "MemAvailable": 32000}), patch.object(detector, "_read_cgroup_memory", return_value=(8000, 3000)), patch.object(detector, "_read_rlimits", return_value=(10000, 20)):
            result = detector.resource_limits({})
        self.assertEqual(result["available_ram_bytes"], 3000)
        self.assertEqual(result["memory_limit_bytes"], 8000)
        self.assertEqual(result["cpu_time_limit_seconds"], 20)
        self.assertIsNone(result["wall_time_limit_seconds"])

    def test_windows_memory_query_reports_observed_bytes_and_source(self):
        def memory_status(pointer):
            pointer._obj.total_physical = 16 * 1024 ** 3
            pointer._obj.available_physical = 7 * 1024 ** 3
            return 1
        api = SimpleNamespace(kernel32=SimpleNamespace(GlobalMemoryStatusEx=memory_status))
        with patch.object(ctypes, "windll", api, create=True):
            result = detector._read_windows_memory()
        self.assertEqual(result["MemTotal"], 16 * 1024 ** 3)
        self.assertEqual(result["MemAvailable"], 7 * 1024 ** 3)
        self.assertEqual(result["source"], "GlobalMemoryStatusEx")

    def test_known_wall_limit_argument_precedes_environment(self):
        result = detector.resource_limits({"MENTAL_WORLD_TIME_LIMIT_SECONDS": "60"}, 15)
        self.assertEqual(result["wall_time_limit_seconds"], 15)
        self.assertEqual(result["wall_time_limit_source"], "argument")
        for value in ("bad", "0", "-2", "nan", "inf"):
            with self.subTest(value=value), self.assertRaises(detector.MediaProbeError):
                detector.resource_limits({"MENTAL_WORLD_TIME_LIMIT_SECONDS": value})

    def test_report_defaults_and_node_path_is_not_an_executable_override(self):
        tools, modules, remotion = capabilities()
        def fake_status(name, path):
            return tools[name]
        with tempfile.TemporaryDirectory() as directory, patch.object(detector, "resolve_tool", return_value=None) as resolve, patch.object(detector, "discover_blender", return_value=[]), patch.object(detector, "tool_status", side_effect=fake_status), patch.object(detector, "module_status", return_value={"available": True, "version": "test", "error": None}), patch.object(detector, "inspect_remotion", return_value=remotion):
            result = detector.detect_environment(project_dir=directory, environ={"NODE_PATH": "/modules/not/node", "NODE_BINARY": "/native/node"}, time_limit=10, orientation="portrait")
        self.assertEqual(result["recommended_tier"], "B")
        self.assertEqual(result["render_defaults"]["width"], 1080)
        self.assertEqual(result["render_defaults"]["height"], 1920)
        self.assertEqual(result["render_defaults"]["frames_per_chunk"], 5)
        self.assertLessEqual(result["render_defaults"]["max_pass_seconds"], 60)
        self.assertTrue(result["render_defaults"]["resume_required"])
        node_call = [call for call in resolve.call_args_list if call.args[0] == "node"][0]
        self.assertEqual(node_call.args[1], "/native/node")
        self.assertNotIn("NODE_PATH", node_call.kwargs["environ"])
        self.assertFalse(any("recalculation is unavailable" in item for item in result["warnings"]))
        self.assertTrue(result["brand_engine"]["available"])

    def test_invalid_python_sources_and_absent_node_do_not_claim_brand_resolution(self):
        tools, modules, remotion = capabilities()
        tier, caps, _ = detector.select_tier(
            tools, modules, remotion,
            brand_engine={"available": False, "error": "source mismatch"})
        self.assertEqual(tier, "B")
        self.assertFalse(caps["python_brand_engine"])
        self.assertFalse(caps["brand_engine_recalculation"])

    def test_image_capabilities_are_explicit_and_never_guessed_from_a_tool_name(self):
        self.assertEqual([row["id"] for row in detector.detect_providers()["providers"]], ["procedural"])
        supplied = {"schema": "documentary-image-capabilities/1", "providers": [
            {"id": "host-stills", "kind": "host", "name": "Observed built-in image tool",
             "available": True, "observed_in_session": True, "evidence": "Current session tool declaration",
             "mode": "handoff", "paid": False}]}
        report = detector.detect_providers(supplied)
        self.assertTrue(report["providers"][0]["available"])
        supplied["providers"][0]["observed_in_session"] = False
        self.assertFalse(detector.detect_providers(supplied)["providers"][0]["available"])

    def test_optional_accelerators_only_discover_modules_without_importing_them(self):
        with patch.object(detector, "run_probe", return_value=probe_result(json.dumps({"scipy": True}))) as probe:
            report = detector.optional_accelerators()
        self.assertTrue(report["scipy"]["installed"])
        self.assertFalse(report["rembg"]["installed"])
        self.assertTrue(all(not row["required"] and not row["runtime_verified"] for row in report.values()))
        code = probe.call_args.args[1][1]
        self.assertIn("find_spec", code)
        self.assertNotIn("import_module", code)
        self.assertNotIn("new_session", code)

    def test_provider_preflight_imports_with_no_site_packages(self):
        code = ("import sys; sys.path.insert(0," + repr(str(MODULE.parent)) + "); "
                "import detect_environment as d; "
                "assert d.detect_providers()['providers'][-1]['available'] is True; "
                "assert 'PIL' not in sys.modules and 'numpy' not in sys.modules")
        process = subprocess.run([sys.executable, "-S", "-c", code], capture_output=True, text=True, timeout=15)
        self.assertEqual(process.returncode, 0, process.stderr)

    def test_invalid_explicit_tool_path_is_reported_as_json_error(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "environment.json"
            status = detector.main(["--ffmpeg", str(Path(directory) / "absent-ffmpeg"), "--output", str(output)])
            result = json.loads(output.read_text())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "error")
        self.assertTrue(result["errors"])


if __name__ == "__main__":
    unittest.main()
