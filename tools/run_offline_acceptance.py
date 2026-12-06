#!/usr/bin/env python3
"""Linux-only Tier B acceptance runner with inherited kernel network denial.

This is a test harness, not the production renderer or an adversarial sandbox.
It leaves rendering unchanged and writes its own execution evidence outside the
project output. Network syscalls are denied in this process and descendants;
an audit hook additionally limits this Python process to the current interpreter
and the selected native FFmpeg executable. No optional packages are installed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import ctypes
import ctypes.util
import errno
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "examples/documentary-grade-demo/run_demo.py"
DENIED_SYSCALLS = (
    "socket", "socketpair", "socketcall", "connect", "bind", "listen",
    "accept", "accept4", "sendto", "recvfrom", "sendmsg", "recvmsg",
    "sendmmsg", "recvmmsg", "getpeername", "getsockname", "setsockopt",
    "getsockopt", "io_uring_setup", "io_uring_enter", "io_uring_register",
)


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def save(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(report, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def deny_network():
    if sys.platform != "linux":
        raise RuntimeError("This acceptance harness requires Linux and an existing libseccomp; it has no permissive fallback.")
    library = ctypes.util.find_library("seccomp")
    if not library:
        raise RuntimeError("An existing libseccomp is required; nothing is installed automatically.")
    lib = ctypes.CDLL(library, use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_rule_add.restype = ctypes.c_int
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_load.restype = ctypes.c_int
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    context = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW; denied calls return EPERM.
    if not context:
        raise RuntimeError("seccomp_init failed")
    installed, absent = [], []
    try:
        for name in DENIED_SYSCALLS:
            number = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
            if number < 0:
                absent.append(name)
                continue
            result = lib.seccomp_rule_add(context, 0x00050000 | errno.EPERM, number, 0)
            if result:
                raise OSError(-result, f"Cannot restrict {name}")
            installed.append(name)
        result = lib.seccomp_load(context)
        if result:
            raise OSError(-result, "Cannot load the network-denial filter")
    finally:
        lib.seccomp_release(context)
    return {"mechanism": "libseccomp native syscall filter", "library": library,
            "denied_syscalls": installed, "unavailable_native_syscalls": absent,
            "errno": "EPERM", "inherited_by_children": True,
            "scope": "This process and descendants only; no host configuration is changed."}


def executable_audit(allowed, records, phase):
    allowed = {str(Path(item).resolve()) for item in allowed}

    def audit(event, arguments):
        if event == "os.system":
            records.append({"phase": phase[0], "event": event, "executable": "shell", "allowed": False})
            raise PermissionError(errno.EPERM, "Offline acceptance forbids shell commands")
        if event not in {"subprocess.Popen", "os.exec", "os.posix_spawn", "os.spawn"}:
            return
        value = arguments[0]
        try:
            value = os.fsdecode(value)
            candidate = shutil.which(value) if not os.path.dirname(value) else value
            selected = str(Path(candidate).resolve()) if candidate else value
        except (TypeError, ValueError):
            selected = repr(value)
        permit = selected in allowed
        records.append({"phase": phase[0], "event": event, "executable": selected, "allowed": permit})
        if not permit:
            raise PermissionError(errno.EPERM, "Offline acceptance permits only the current Python and explicit FFmpeg", selected)

    sys.addaudithook(audit)


def self_test(python):
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    except OSError as exc:
        if exc.errno != errno.EPERM:
            raise RuntimeError("Unexpected parent socket test failure") from exc
    else:
        probe.close()
        raise RuntimeError("Network filter did not deny parent socket creation")
    code = ("import errno,json,socket\n"
            "try:\n s=socket.socket(socket.AF_INET,socket.SOCK_STREAM)\n"
            "except OSError as e:\n"
            " assert e.errno==errno.EPERM\n print(json.dumps({'socket_errno':e.errno}))\n"
            "else:\n s.close();raise RuntimeError('Child network filter missing')\n")
    child = subprocess.run([python, "-I", "-c", code], capture_output=True, text=True, timeout=15, check=True)
    child_result = json.loads(child.stdout)
    for executable in ("/usr/bin/blender", "/usr/bin/node", "/usr/bin/ffprobe"):
        try:
            subprocess.run([executable, "--version"], capture_output=True, timeout=5, check=False)
        except PermissionError as exc:
            if exc.errno != errno.EPERM:
                raise
        else:
            raise RuntimeError(f"Optional executable was not blocked: {executable}")
    return {"parent_socket_errno": errno.EPERM, "child_socket_errno": child_result["socket_errno"],
            "external_connection_attempted": False, "optional_executable_probes_denied": 3}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, help="New JSON evidence path outside the demo output folder")
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg"), help="Existing native FFmpeg executable")
    parser.add_argument("--self-test-only", action="store_true", help="Verify restrictions without running a production scope")
    parser.add_argument("runner_args", nargs=argparse.REMAINDER, help="After --, pass run_demo.py arguments")
    args = parser.parse_args()
    forwarded = args.runner_args[1:] if args.runner_args[:1] == ["--"] else args.runner_args
    if not args.ffmpeg or not Path(args.ffmpeg).is_file():
        parser.error("An existing native FFmpeg executable is required")
    ffmpeg, python = str(Path(args.ffmpeg).resolve()), str(Path(sys.executable).resolve())
    evidence = Path(args.evidence).expanduser().absolute()
    if evidence.exists():
        parser.error("Preserve existing evidence; use a new --evidence path for each invocation")
    for token in forwarded:
        if token.split("=", 1)[0] in {"--ffprobe", "--blender", "--plates", "--motion-skill", "--ffmpeg"}:
            parser.error(f"{token} is outside this fixed Tier B acceptance route")
    tier = next((forwarded[i + 1] for i, value in enumerate(forwarded[:-1]) if value == "--tier"), None)
    if tier not in (None, "B") or any(value.startswith("--tier=") and value != "--tier=B" for value in forwarded):
        parser.error("This harness verifies Tier B only")
    output = next((forwarded[i + 1] for i, value in enumerate(forwarded[:-1]) if value == "--out"), None)
    output = next((value.split("=", 1)[1] for value in forwarded if value.startswith("--out=")), output)
    if not args.self_test_only and not output:
        parser.error("Supply the demo's --out after --")
    if output and evidence.resolve().is_relative_to(Path(output).expanduser().resolve()):
        parser.error("Evidence must be outside --out so preparation can start in a new folder")
    if tier is None and "--tier=B" not in forwarded:
        forwarded.extend(["--tier", "B"])
    forwarded.extend(["--ffmpeg", ffmpeg])
    records, phase, start = [], ["self_test"], time.monotonic()
    report = {"schema": "mental-world-offline-acceptance/1", "status": "starting",
              "tier": "B", "scope": "restriction_self_test" if args.self_test_only else "run_demo",
              "harness": {"path": str(Path(__file__).resolve()), "sha256": digest(__file__)},
              "runner": {"path": str(RUNNER), "sha256": digest(RUNNER), "arguments": forwarded},
              "allowed_executables": [{"path": path, "sha256": digest(path)} for path in (python, ffmpeg)],
              "executable_audit_scope": "Current harness/renderer Python process; kernel network denial also covers all descendants.",
              "limitation": "Linux capability-restriction acceptance run, not a freshly provisioned OS or a general adversarial sandbox."}
    exit_code = 2
    try:
        with tempfile.TemporaryDirectory(prefix="mental-world-tier-b-path-") as path_dir:
            for name, target in (("python", python), ("python3", python), ("ffmpeg", ffmpeg)):
                Path(path_dir, name).symlink_to(target)
            os.environ["PATH"] = path_dir
            cleared = []
            for name in ("FFPROBE", "FFPROBE_PATH", "FFMPEG", "FFMPEG_PATH", "BLENDER", "BLENDER_PATH",
                         "NODE", "NODE_PATH", "REMOTION_BROWSER_EXECUTABLE", "CHROME_EXECUTABLE"):
                if name in os.environ:
                    cleared.append(name)
                    del os.environ[name]
            os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
            sys.dont_write_bytecode = True
            report["path_entries"] = ["python", "python3", "ffmpeg"]
            report["cleared_tool_override_names"] = cleared
            report["network_restriction"] = deny_network()
            executable_audit((python, ffmpeg), records, phase)
            report["self_test"] = self_test(python)
            phase[0] = "runner"
            report["status"] = "restrictions_verified"
            save(evidence, report)
            if args.self_test_only:
                exit_code = 0
            else:
                sys.path.insert(0, str(RUNNER.parent))
                sys.argv = [str(RUNNER), *forwarded]
                try:
                    runpy.run_path(str(RUNNER), run_name="__main__")
                except SystemExit as exc:
                    exit_code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
                else:
                    exit_code = 0
            report["status"] = "scope_completed" if exit_code == 0 else ("checkpointed_incomplete" if exit_code == 75 else "scope_failed")
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as exc:
        report["status"], report["error"] = "failed", str(exc)
        print(str(exc), file=sys.stderr)
    finally:
        report["exit_code"] = exit_code
        report["elapsed_seconds"] = round(time.monotonic() - start, 3)
        report["process_audit"] = {"allowed_counts": dict(Counter(item["executable"] for item in records if item["allowed"])),
                                   "blocked_probe_count": sum(not item["allowed"] for item in records),
                                   "blocked_probes": [item for item in records if not item["allowed"]]}
        save(evidence, report)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
