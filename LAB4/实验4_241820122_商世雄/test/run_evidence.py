"""Run the Lab 4 tests and save reproducible evidence next to the runner."""

import argparse
import json
import os
import platform
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "project"
sys.path.insert(0, str(HERE.parent / "analyze"))

from baseline import reconstruct  # noqa: E402


def run(name, arguments, *, baseline_src=None):
    environment = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    if baseline_src is not None:
        environment["PYTHONPATH"] = str(baseline_src)
        arguments = [*arguments, "-o", "pythonpath="]
    process = subprocess.run(
        [sys.executable, *arguments],
        cwd=PROJECT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    (HERE / f"{name}.txt").write_text(
        f"python {' '.join(map(str, arguments))}\n\n"
        f"{process.stdout}{process.stderr}\nExit code: {process.returncode}\n",
        encoding="utf-8",
    )
    print(f"{name}: {process.returncode}", flush=True)
    return process.returncode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("before", "after"))
    args = parser.parse_args()
    regression = ["-m", "pytest", "-p", "no:cacheprovider", "-q", "--tb=short",
                  "tests/test_lab4_regression.py"]
    if args.phase == "before":
        with tempfile.TemporaryDirectory(prefix="stay-lab4-before-") as directory:
            baseline_src = reconstruct(Path(directory))
            return run("regression-before", regression, baseline_src=baseline_src)
    target = HERE / "unit-coverage.json"
    results = {
        "regression-after": run("regression-after", regression),
        "unit": run("unit", ["-m", "pytest", "-q", "tests/test_lab4_unit.py", "--cov=stay.domain",
                             "--cov-branch", f"--cov-report=json:{target}"]),
        "integration": run("integration", ["-m", "pytest", "-q",
                                           "tests/test_lab4_integration.py"]),
        "suite": run("suite", ["-m", "pytest", "-q"]),
    }
    data = json.loads(target.read_text(encoding="utf-8"))
    file_data = next(value for key, value in data["files"].items() if key.endswith("domain.py"))
    summary = file_data["functions"]["cents"]["summary"]
    artifact = {
        "python": platform.python_version(), "platform": platform.platform(),
        "sqlite": sqlite3.sqlite_version, "exit_codes": results,
        "unit_function": {"name": "cents", **summary},
    }
    (HERE / "summary.json").write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    return int(any(results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
