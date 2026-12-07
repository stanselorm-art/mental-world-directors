#!/usr/bin/env python3
"""Execute the two-brand fixture with inherited kernel network denial.

Uses the existing local libseccomp test harness; installs nothing and changes
no host settings. The current interpreter, FFmpeg and FFprobe are allowed.
Tier A additionally allows only its explicitly selected existing Blender.
This is an observed capability restriction, not a newly provisioned machine.
"""
from __future__ import annotations

import argparse
from collections import Counter
import errno
import importlib.util
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("offline_harness", ROOT / "tools/run_offline_acceptance.py")
harness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("runner_args", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    forwarded = args.runner_args[1:] if args.runner_args[:1] == ["--"] else args.runner_args
    route = argparse.ArgumentParser(add_help=False)
    route.add_argument("--tier", choices=("A", "B"), default="B")
    route.add_argument("--blender", type=Path)
    selection, _ = route.parse_known_args(forwarded)
    if selection.tier == "A" and selection.blender is None:
        parser.error("Tier A needs its explicit existing --blender path")
    if selection.tier == "B" and selection.blender is not None:
        parser.error("Blender is outside the Tier B executable allowlist")
    if args.evidence.exists():
        parser.error("Use a new evidence path so a prior restricted run remains reviewable")
    executables = [str(Path(sys.executable).resolve())]
    for name in ("ffmpeg", "ffprobe"):
        selected = shutil.which(name)
        if selected: executables.append(str(Path(selected).resolve()))
    if not shutil.which("ffmpeg"):
        parser.error("Existing local FFmpeg is required; no installer is run")
    if selection.tier == "A":
        selected = selection.blender.expanduser().resolve()
        if not selected.is_file():
            parser.error("The selected existing Blender executable was not found")
        executables.append(str(selected))
    report = {"schema": "documentary-demo-offline-execution/1", "status": "starting", "arguments": forwarded, "tier": selection.tier,
              "harness_sha256": harness.digest(__file__), "source_harness_sha256": harness.digest(ROOT / "tools/run_offline_acceptance.py"),
              "allowed_executables": [{"path": path, "sha256": harness.digest(path)} for path in executables],
              "limit": "Fresh project and inherited Linux syscall denial in the existing sandbox; not a new machine or independent workstation test."}
    records, phase, started, exit_code = [], ["self_test"], time.monotonic(), 2
    try:
        report["network_restriction"] = harness.deny_network()
        harness.executable_audit(executables, records, phase)
        try:
            test = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        except OSError as exc:
            if exc.errno != errno.EPERM: raise
        else:
            test.close(); raise RuntimeError("Parent network denial did not take effect")
        child = subprocess.run([sys.executable, "-I", "-c", "import errno,socket\ntry: socket.socket()\nexcept OSError as e: assert e.errno==errno.EPERM\nelse: raise RuntimeError('Child network remains enabled')"], capture_output=True, text=True, timeout=15)
        if child.returncode: raise RuntimeError("Inherited child network-denial test failed: " + child.stderr)
        report["self_test"] = {"parent_socket_errno": errno.EPERM, "child_socket_errno": errno.EPERM, "external_connection_attempted": False}
        report["status"] = "restrictions_verified"
        harness.save(args.evidence, report)
        phase[0] = "documentary_pipeline"
        sys.path.insert(0, str(HERE))
        from run_demo import main as demo_main
        exit_code = demo_main(forwarded)
        report["status"] = "scope_completed" if exit_code == 0 else "checkpointed_incomplete" if exit_code == 75 else "scope_failed"
    except BaseException as exc:
        report.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        report["exit_code"] = exit_code
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        report["process_audit"] = {"allowed_counts": dict(Counter(row["executable"] for row in records if row["allowed"])),
                                   "denied": [row for row in records if not row["allowed"]]}
        harness.save(args.evidence, report)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
