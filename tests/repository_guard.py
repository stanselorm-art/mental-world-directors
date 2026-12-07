"""File enumeration shared by publication guards; no production dependencies.

In a checkout, inspect tracked files and new nonignored files that can enter the
next commit. In an exported source tree, inspect every file except Git's control
directory. Documentation, fixtures, generated evidence and binary payloads have
no blanket content exemption. Symlinks are refused instead of following an
unreviewed file outside the inspected source tree.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess


def repository_files(root):
    root = Path(root).resolve()
    try:
        result = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                                capture_output=True, timeout=30, check=False)
    except FileNotFoundError:
        result = None
    if result is not None and result.returncode == 0:
        paths = [root / item.decode("utf-8") for item in result.stdout.split(b"\0") if item]
    else:
        paths = [path for path in root.rglob("*") if path.is_file() and path.relative_to(root).parts[0] != ".git"]
    for path in sorted(set(paths)):
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent != root and root in parent.parents):
            raise ValueError(f"Publication guard refuses a repository symlink: {path.relative_to(root)}")
        if not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Publication file is missing or outside its root: {path}")
        yield path


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
