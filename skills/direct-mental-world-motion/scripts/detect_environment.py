#!/usr/bin/env python3
"""Report local production capabilities without installing or downloading anything."""
from __future__ import annotations

import argparse
import glob
import json
import math
import ntpath
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from typing import Any, Mapping

# Also support importlib-based callers outside this scripts directory.
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from media_tools import MediaProbeError, resolve_tool, tool_command
from image_provider import detect_providers

SCHEMA = "mental-world-environment/1"
PROBE_TIMEOUT_SECONDS = 5
TIER_NAMES = {"A": "Studio", "B": "Sandbox", "C": "Plan-only"}


def run_probe(executable: str, args: list[str], *, cwd: Path | None = None) -> dict:
    """Use argument arrays and a bounded process; never run installers or a shell."""
    try:
        result = subprocess.run(tool_command(executable, args), cwd=cwd,
                                capture_output=True, text=True, errors="replace",
                                timeout=PROBE_TIMEOUT_SECONDS, check=False)
        return {"ok": result.returncode == 0, "returncode": result.returncode,
                "stdout": result.stdout, "stderr": result.stderr,
                "error": None if result.returncode == 0 else f"Exited with code {result.returncode}"}
    except (OSError, subprocess.TimeoutExpired, MediaProbeError) as exc:
        return {"ok": False, "returncode": None, "stdout": "", "stderr": "",
                "error": str(exc)}


def module_status(module: str) -> dict:
    # Import in a subprocess so a broken native extension cannot terminate this report.
    code = ("import importlib,json; m=importlib.import_module(" + repr(module) + "); "
            "print(json.dumps({'version':getattr(m,'__version__',None)}))")
    probe = run_probe(sys.executable, ["-c", code])
    if probe["ok"]:
        try:
            data = json.loads(probe["stdout"])
            return {"available": True, "version": data.get("version"), "error": None}
        except (ValueError, AttributeError):
            pass
    return {"available": False, "version": None,
            "error": probe["error"] or probe["stderr"].strip()[-500:] or "Import probe did not return JSON"}


def optional_accelerators() -> dict:
    """Inspect optional local modules without importing a model or downloading it."""
    code = ("import importlib.util,json; names=['rembg','onnxruntime','cv2','mediapipe','scipy','skimage']; "
            "print(json.dumps({name:importlib.util.find_spec(name) is not None for name in names}))")
    probe = run_probe(sys.executable, ["-c", code])
    try:
        found = json.loads(probe["stdout"]) if probe["ok"] else {}
        if not isinstance(found, dict):
            found = {}
    except ValueError:
        found = {}
    return {name: {"installed": found.get(name) is True, "required": False,
                   "runtime_verified": False, "model_verified": False,
                   "fallback": "Python/Pillow/NumPy/FFmpeg",
                   "scope": "Module discovery only; no import, model session or network call"}
            for name in ("rembg", "onnxruntime", "cv2", "mediapipe", "scipy", "skimage")}


def common_blender_candidates(system: str, environ: Mapping[str, str]) -> list[str]:
    if system == "Windows":
        roots = [environ.get("ProgramFiles", r"C:\Program Files"),
                 environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
        candidates = []
        for root in dict.fromkeys(roots):
            candidates.extend(sorted(glob.glob(ntpath.join(root, "Blender Foundation", "*", "blender.exe"))))
        return candidates
    if system == "Darwin":
        return ["/Applications/Blender.app/Contents/MacOS/Blender"]
    return ["/usr/bin/blender", "/usr/local/bin/blender", "/snap/bin/blender"]


def discover_blender(explicit: str | None, environ: Mapping[str, str], system: str) -> list[str]:
    selected = resolve_tool("blender", explicit, environ=environ)
    override = explicit or environ.get("BLENDER_PATH") or environ.get("BLENDER")
    if override:
        return [selected] if selected else []
    candidates = ([selected] if selected else []) + common_blender_candidates(system, environ)
    return list(dict.fromkeys(path for path in candidates if path and Path(path).is_file()))


def tool_status(name: str, executable: str | None) -> dict:
    result: dict[str, Any] = {"available": False, "path": executable, "version": None,
                              "version_tuple": None, "error": None}
    if not executable:
        return result
    probe = run_probe(executable, ["-version" if name in {"ffmpeg", "ffprobe"} else "--version"])
    patterns = {"ffmpeg": r"ffmpeg version\s+(\S+)", "ffprobe": r"ffprobe version\s+(\S+)",
                "blender": r"Blender\s+(\d+\.\d+(?:\.\d+)?)", "node": r"^v(\d+\.\d+\.\d+)"}
    output = probe["stdout"] + "\n" + probe["stderr"]
    match = re.search(patterns[name], output, re.MULTILINE | re.IGNORECASE)
    if probe["ok"] and match:
        version = match.group(1)
        digits = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?", version)
        result.update(available=True, version=version,
                      version_tuple=[int(value or 0) for value in digits.groups()] if digits else None)
    else:
        result["error"] = probe["error"] or f"Not a recognizable {name} version response"
    return result


def browser_candidates(project_dir: Path, system: str, environ: Mapping[str, str]) -> list[str]:
    candidates = [shutil.which(name, path=environ.get("PATH")) for name in
                  ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome", "chrome-headless-shell")]
    if system == "Windows":
        for root in (environ.get("ProgramFiles", r"C:\Program Files"),
                     environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), environ.get("LOCALAPPDATA")):
            if root:
                candidates.extend([ntpath.join(root, "Google", "Chrome", "Application", "chrome.exe"),
                                   ntpath.join(root, "Microsoft", "Edge", "Application", "msedge.exe")])
    elif system == "Darwin":
        candidates.extend(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           "/Applications/Chromium.app/Contents/MacOS/Chromium"])
    # Existing Remotion/Playwright caches only. No browser acquisition is attempted.
    for base in (project_dir, *project_dir.parents):
        cache = base / "node_modules" / ".remotion"
        if cache.is_dir():
            for pattern in ("**/chrome-headless-shell", "**/chrome-headless-shell.exe", "**/chrome.exe", "**/chrome"):
                candidates.extend(str(path) for path in cache.glob(pattern) if path.is_file())
    cache_home = Path(environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache")))
    for pattern in ("ms-playwright/chromium-*/chrome-linux/chrome", "ms-playwright/chromium-*/chrome-linux64/chrome",
                    "ms-playwright/chromium_headless_shell-*/chrome-linux/headless_shell"):
        candidates.extend(str(path) for path in cache_home.glob(pattern) if path.is_file())
    return list(dict.fromkeys(path for path in candidates if path and Path(path).is_file()))


REMOTION_QUERY = r"""
const fs = require('fs'), path = require('path');
const project = process.argv[1];
const names = ['remotion', '@remotion/renderer', '@remotion/cli', 'three'];
const packages = {};
for (const name of names) {
  try {
    const entry = require.resolve(name, {paths:[project]});
    let dir = path.dirname(entry), found = null;
    while (true) {
      const file = path.join(dir, 'package.json');
      if (fs.existsSync(file)) {
        const data = JSON.parse(fs.readFileSync(file,'utf8'));
        if (data.name === name) { found = {available:true,version:data.version,path:dir}; break; }
      }
      const parent = path.dirname(dir); if (parent === dir) break; dir = parent;
    }
    packages[name] = found || {available:false,version:null,path:null};
  } catch (error) {
    packages[name] = {available:false,version:null,path:null,error:String(error.message).slice(0,400)};
  }
}
process.stdout.write(JSON.stringify(packages));
"""


def inspect_remotion(node: dict, project_dir: Path, browser: str | None,
                     environ: Mapping[str, str], system: str) -> dict:
    result = {"available": False, "packages": {}, "browser": {"available": False, "path": None, "version": None},
              "version_consistent": False, "local_only": True,
              "verification": "local_package_and_browser_preflight; render_not_tested", "error": None}
    override = browser or environ.get("REMOTION_BROWSER_EXECUTABLE") or environ.get("CHROME_EXECUTABLE")
    chosen_browser = resolve_tool("chrome", override, environ={"PATH": environ.get("PATH", "")}) if override else None
    if not node["available"]:
        result["error"] = "Node is unavailable; no Remotion probe was run"
        return result
    query = run_probe(node["path"], ["-e", REMOTION_QUERY, str(project_dir)], cwd=project_dir)
    try:
        packages = json.loads(query["stdout"]) if query["ok"] else None
        if not isinstance(packages, dict) or not all(isinstance(packages.get(name), dict) for name in ("remotion", "@remotion/renderer", "@remotion/cli")):
            raise ValueError("Incomplete local package query")
        result["packages"] = packages
    except ValueError as exc:
        result["error"] = query["error"] or str(exc)
        return result
    core = packages["remotion"]
    engines = [packages[name] for name in ("@remotion/renderer", "@remotion/cli") if packages[name].get("available")]
    result["version_consistent"] = bool(core.get("available") and isinstance(core.get("version"), str) and core["version"].strip() and engines and
                                         all(item.get("version") == core.get("version") for item in engines))
    candidates = [chosen_browser] if chosen_browser else browser_candidates(project_dir, system, environ)
    for path in candidates:
        probe = run_probe(path, ["--version"])
        version = (probe["stdout"] or probe["stderr"]).strip().splitlines()
        if probe["ok"] and version and re.search(r"Chrome|Chromium|Edge|Headless", version[0], re.IGNORECASE):
            result["browser"] = {"available": True, "path": path, "version": version[0]}
            break
    result["available"] = bool(result["version_consistent"] and result["browser"]["available"])
    if not result["available"]:
        result["error"] = "Need matching local Remotion core and renderer/CLI versions, plus an existing working Chromium browser"
    return result


def _read_windows_memory() -> dict:
    try:
        import ctypes
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                        ("total_physical", ctypes.c_uint64), ("available_physical", ctypes.c_uint64),
                        ("total_pagefile", ctypes.c_uint64), ("available_pagefile", ctypes.c_uint64),
                        ("total_virtual", ctypes.c_uint64), ("available_virtual", ctypes.c_uint64),
                        ("available_extended_virtual", ctypes.c_uint64)]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return {"MemTotal": status.total_physical, "MemAvailable": status.available_physical,
                    "source": "GlobalMemoryStatusEx"}
    except (AttributeError, OSError):
        pass
    return {}


def _read_proc_memory() -> dict:
    if os.name == "nt":
        return _read_windows_memory()
    values = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            match = re.match(r"(MemTotal|MemAvailable):\s+(\d+)\s+kB", line)
            if match:
                values[match.group(1)] = int(match.group(2)) * 1024
                values["source"] = "/proc/meminfo"
    except OSError:
        pass
    if not values:
        try:
            page = os.sysconf("SC_PAGE_SIZE")
            for key, config in (("MemTotal", "SC_PHYS_PAGES"), ("MemAvailable", "SC_AVPHYS_PAGES")):
                count = os.sysconf(config)
                if count > 0:
                    values[key] = count * page
                    values["source"] = "os.sysconf"
        except (AttributeError, OSError, ValueError):
            pass
    return values


def _read_cgroup_memory() -> tuple[int | None, int | None]:
    for limit_path, current_path in (("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current"),
                                     ("/sys/fs/cgroup/memory/memory.limit_in_bytes", "/sys/fs/cgroup/memory/memory.usage_in_bytes")):
        try:
            limit = int(Path(limit_path).read_text().strip())
            current = int(Path(current_path).read_text().strip())
            if 0 < limit < 2 ** 60:
                return limit, max(0, limit - current)
        except (OSError, ValueError):
            pass
    return None, None


def _read_rlimits() -> tuple[int | None, float | None]:
    try:
        import resource
        address = resource.getrlimit(resource.RLIMIT_AS)[0]
        cpu = resource.getrlimit(resource.RLIMIT_CPU)[0]
        return (address if 0 < address < 2 ** 60 else None,
                float(cpu) if 0 < cpu < 2 ** 60 else None)
    except (ImportError, AttributeError, OSError, ValueError):
        return None, None


def resource_limits(environ: Mapping[str, str], time_limit: float | None = None) -> dict:
    source = "argument" if time_limit is not None else None
    if time_limit is None and environ.get("MENTAL_WORLD_TIME_LIMIT_SECONDS"):
        source = "MENTAL_WORLD_TIME_LIMIT_SECONDS"
        try:
            time_limit = float(environ["MENTAL_WORLD_TIME_LIMIT_SECONDS"])
        except ValueError as exc:
            raise MediaProbeError("invalid_time_limit", "MENTAL_WORLD_TIME_LIMIT_SECONDS must be a positive finite number") from exc
    if time_limit is not None and (isinstance(time_limit, bool) or not math.isfinite(time_limit) or time_limit <= 0):
        raise MediaProbeError("invalid_time_limit", "Time limit must be positive and finite")
    memory = _read_proc_memory()
    cgroup_limit, cgroup_available = _read_cgroup_memory()
    address_limit, cpu_limit = _read_rlimits()
    available = [x for x in (memory.get("MemAvailable"), cgroup_available) if x is not None]
    limits = [x for x in (cgroup_limit, address_limit) if x is not None]
    return {"physical_ram_bytes": memory.get("MemTotal"),
            "available_ram_bytes": min(available) if available else None,
            "ram_observation_source": memory.get("source"),
            "memory_limit_bytes": min(limits) if limits else None,
            "cgroup_memory_limit_bytes": cgroup_limit, "process_address_space_limit_bytes": address_limit,
            "wall_time_limit_seconds": time_limit, "wall_time_limit_source": source,
            "cpu_time_limit_seconds": cpu_limit,
            "note": "Null means unknown or unlimited. CPU limits are not wall-clock limits; no host runtime budget is guessed."}


def brand_engine_status() -> dict:
    """Verify the bundled Python resolver and its exact local catalogue bytes."""
    try:
        from brand_engine import runtime_provenance
        sources = runtime_provenance()
        return {"available": True, "runtime": "python", "source_verification": sources,
                "error": None}
    except (ImportError, OSError, ValueError) as exc:
        return {"available": False, "runtime": "python", "source_verification": None,
                "error": str(exc)}


def select_tier(tools: dict, modules: dict, remotion: dict, *, brand_engine: dict | None = None) -> tuple[str, dict, list[str]]:
    compositor = all(modules[name]["available"] for name in ("pillow", "numpy"))
    blender = tools["blender"]
    modern_blender = bool(blender["available"] and blender["version_tuple"] and tuple(blender["version_tuple"]) >= (4, 2, 0))
    brand_engine = brand_engine_status() if brand_engine is None else brand_engine
    capabilities = {"python_compositor": compositor, "blender_3d": modern_blender,
                    "remotion_render": remotion["available"], "video_encoding": tools["ffmpeg"]["available"],
                    "ffprobe": tools["ffprobe"]["available"], "pcm_wav_probe": True,
                    "python_brand_engine": brand_engine["available"],
                    "brand_engine_recalculation": brand_engine["available"] or tools["node"]["available"],
                    "png_styleboard": modules["pillow"]["available"]}
    if tools["ffmpeg"]["available"] and ((modern_blender and compositor) or remotion["available"]):
        tier, reasons = "A", ["FFmpeg and a Studio picture path are present locally."]
        if modern_blender and compositor:
            reasons.append("Blender 4.2+ can supply 3D plates to the Python compositor.")
        if remotion["available"]:
            reasons.append("Matching local Remotion packages and an existing browser are available.")
    elif tools["ffmpeg"]["available"] and compositor:
        tier, reasons = "B", ["Python, Pillow, NumPy and FFmpeg support the local 2.5D pipeline."]
    else:
        tier, reasons = "C", ["A complete local picture-and-encode path is unavailable; deliver an explicitly labelled render plan/package."]
    return tier, capabilities, reasons


def detect_environment(*, project_dir: Path | str = Path.cwd(), ffmpeg: str | None = None,
                       ffprobe: str | None = None, blender: str | None = None,
                       node: str | None = None, browser: str | None = None,
                       time_limit: float | None = None, orientation: str = "landscape",
                       image_capabilities: dict | Path | str | None = None,
                       environ: Mapping[str, str] | None = None) -> dict:
    env = dict(os.environ if environ is None else environ)
    project = Path(project_dir).expanduser().resolve()
    providers = detect_providers(image_capabilities)
    if not project.is_dir():
        raise MediaProbeError("invalid_project_directory", f"Project directory does not exist: {project}")
    if orientation not in {"landscape", "portrait"}:
        raise MediaProbeError("invalid_orientation", "Orientation must be landscape or portrait")
    system = platform.system()
    tools = {name: tool_status(name, resolve_tool(name, override, environ=env))
             for name, override in (("ffmpeg", ffmpeg), ("ffprobe", ffprobe))}
    # NODE_PATH is Node's package search path, not the executable override.
    node_path = resolve_tool("node", node or env.get("NODE_BINARY"), environ={"PATH": env.get("PATH", "")})
    tools["node"] = tool_status("node", node_path)
    choices = [tool_status("blender", path) for path in discover_blender(blender, env, system)]
    tools["blender"] = max(choices, key=lambda item: (item["available"], item["version_tuple"] or []), default=tool_status("blender", None))
    modules = {"pillow": module_status("PIL.Image"), "numpy": module_status("numpy")}
    remotion = inspect_remotion(tools["node"], project, browser, env, system)
    resources = resource_limits(env, time_limit)
    brand_engine = brand_engine_status()
    tier, capabilities, reasons = select_tier(tools, modules, remotion, brand_engine=brand_engine)
    warnings = []
    if not capabilities["brand_engine_recalculation"]:
        warnings.append("Brand-engine recalculation is unavailable: the bundled Python source verification failed and Node is absent. Preserve confirmed identity and report the source error; do not invent its output.")
    if not capabilities["ffprobe"]:
        warnings.append("ffprobe is unavailable. PCM WAV probing uses Python wave; other formats require the FFmpeg fallback, with its method and precision recorded.")
    if tools["blender"]["available"] and not capabilities["blender_3d"]:
        warnings.append("The discovered Blender version is below 4.2 and does not qualify for Tier A.")
    if tier == "C" and not capabilities["png_styleboard"]:
        warnings.append("Pillow is unavailable: the three PNG style-board frames must be rendered by the packaged commands on a capable machine; do not claim those PNGs already exist.")
    for name, item in tools.items():
        if item["error"]:
            warnings.append(f"{name}: {item['error']}")
    wall = resources["wall_time_limit_seconds"]
    chunk = 30 if wall is None else max(1, min(30, int(wall / 2)))
    width, height = (1920, 1080) if orientation == "landscape" else (1080, 1920)
    return {"schema": SCHEMA, "status": "ok", "project_dir": str(project),
            "recommended_tier": tier, "tier_name": TIER_NAMES[tier], "reasons": reasons,
            "python": {"version": platform.python_version(), "executable": sys.executable, "implementation": platform.python_implementation()},
            "platform": {"system": system, "machine": platform.machine()},
            "modules": modules, "tools": tools, "remotion": remotion, "resources": resources,
            "brand_engine": brand_engine,
            "image_providers": providers, "optional_accelerators": optional_accelerators(),
            "capabilities": capabilities,
            "render_defaults": {"width": width, "height": height, "fps": 30, "max_pass_seconds": 60,
                                "max_pass_frames": 1800, "frames_per_chunk": chunk, "preview_scale": 0.25,
                                "resume_required": True, "checkpoint_each_chunk": True,
                                "chunk_policy": "Conservative initial frame count, not a throughput estimate. Benchmark the preview and reduce chunks to fit the actual runtime budget."},
            "warnings": warnings,
            "limit": "Capability preflight is not a rendered acceptance test or a Documentary Grade quality score. Report the tier actually used after production."}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", type=Path, default=Path.cwd())
    for name in ("ffmpeg", "ffprobe", "blender", "node", "browser"):
        parser.add_argument("--" + name, help="Explicit native executable path; no shell shims or downloads.")
    parser.add_argument("--time-limit-seconds", type=float, help="Known host wall-clock limit; omitted means unknown.")
    parser.add_argument("--orientation", choices=("landscape", "portrait"), default="landscape")
    parser.add_argument("--image-capabilities", type=Path,
                        help="Explicit session-observed still-image capabilities JSON; never inferred from PATH.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        report = detect_environment(project_dir=args.project_dir, ffmpeg=args.ffmpeg, ffprobe=args.ffprobe,
                                    blender=args.blender, node=args.node, browser=args.browser,
                                    time_limit=args.time_limit_seconds, orientation=args.orientation,
                                    image_capabilities=args.image_capabilities)
        code = 0
    except (OSError, MediaProbeError, ValueError) as exc:
        report, code = {"schema": SCHEMA, "status": "error", "errors": [str(exc)]}, 2
    payload = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
