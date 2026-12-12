"""Stage ASCII-path source variants for the WSL fuzz run, then collect its results."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
sys.path.insert(0, str(LAB / "analyze"))

from baseline import reconstruct  # noqa: E402
from inject import create_injected  # noqa: E402

WORK = Path(r"C:\Users\11690\AppData\Local\Temp\opencode\fuzz-work")


def wsl_path(path):
    drive = path.drive.rstrip(":").lower()
    return f"/mnt/{drive}/" + "/".join(path.parts[1:])


def stage():
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    scratch = WORK / "_baseline"
    baseline = reconstruct(scratch)
    create_injected(baseline, WORK / "injected" / "src")
    shutil.copytree(LAB / "project" / "src", WORK / "fixed" / "src",
                    ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    shutil.rmtree(scratch)
    shutil.copy2(HERE / "fuzz_nights.py", WORK / "fuzz_nights.py")
    shutil.copy2(HERE / "run_atheris.sh", WORK / "run_atheris.sh")
    (WORK / "run_atheris.sh").write_bytes(
        (WORK / "run_atheris.sh").read_bytes().replace(b"\r\n", b"\n"))
    print("staged", WORK)


def collect():
    out = WORK / "out"
    target = HERE / "results"
    if target.exists():
        shutil.rmtree(target)
    (target / "crashes").mkdir(parents=True)
    crash = next((out / "injected").glob("crash-*"))
    shutil.copy2(crash, target / "crashes" / crash.name)
    for variant in ("injected", "fixed"):
        for name in ("fuzz.log", "replay.log"):
            source = out / variant / name
            if source.exists():
                shutil.copy2(source, target / f"{variant}-{name}")
    print("collected", sorted(p.name for p in target.rglob("*") if p.is_file()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("stage", "run", "collect"))
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    if args.action == "stage":
        stage()
    elif args.action == "run":
        command = ["wsl", "-d", "Ubuntu", "-u", "root", "--", "bash",
                   wsl_path(WORK / "run_atheris.sh"), wsl_path(WORK), str(args.seconds)]
        return subprocess.run(command, check=False).returncode
    else:
        collect()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
