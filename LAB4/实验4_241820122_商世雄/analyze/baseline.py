"""Reconstruct the exact pre-fix source in a temporary directory."""

import subprocess
from pathlib import Path
from shutil import copytree, ignore_patterns

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "project"


def reconstruct(destination):
    copytree(PROJECT / "src", destination / "src", ignore=ignore_patterns("__pycache__", "*.egg-info"))
    # Git's standalone patch application matches LF context. Normalize temporary files only.
    for path in (destination / "src").rglob("*.py"):
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
    patch = (HERE / "repairs.patch").read_bytes().replace(b"\r\n", b"\n")
    subprocess.run(["git", "apply", "--reverse", "-"], input=patch, cwd=destination, check=True)
    # git apply on Windows writes CRLF; the submitted LAB3 files use LF, so restore it.
    for path in (destination / "src").rglob("*.py"):
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
    return destination / "src"
