"""Retain raw Pylint results and Z3 properties on clean and injected code."""

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from baseline import reconstruct
from inject import create_injected

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "project"


def write_json(path, result):
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def pylint(source, name):
    command = [sys.executable, "-m", "pylint", "--output-format=json",
               "--max-parents=7", "--rcfile", str(PROJECT / "pyproject.toml"), "stay"]
    run = subprocess.run(command, cwd=source, capture_output=True, text=True, encoding="utf-8",
                         env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=False)
    response = json.loads(run.stdout)
    # Absolute paths in Pylint vary between temporary directories and machines.
    for item in response:
        item.pop("abspath", None)
    output = HERE / "Pylint"
    output.mkdir(exist_ok=True)
    write_json(output / f"scan-{name}.json", {
        "command": "python -m pylint --output-format=json --max-parents=7 "
                   "--rcfile PROJECT/pyproject.toml stay",
        "exit_code": run.returncode, "stderr": run.stderr, "messages": response,
    })
    print(f"Pylint {name}: {len(response)} reports", flush=True)


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--baseline", type=Path, help="Optional original LAB3 code directory")
    options = args.parse_args()
    verify_path = HERE / "Z3/verify_inventory.py"
    spec = importlib.util.spec_from_file_location("verify_inventory", verify_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory(prefix="stay-lab4-analysis-") as temp:
        baseline = (
            options.baseline.resolve() / "src" if options.baseline
            else reconstruct(Path(temp) / "baseline")
        )
        variant = Path(temp) / "src"
        create_injected(baseline, variant)
        for name, source in [("baseline", baseline), ("injected", variant),
                             ("fixed", PROJECT / "src")]:
            pylint(source, name)
            row = module.verify(source / "stay/inventory.py")
            write_json(HERE / "Z3" / f"proof-{name}.json", row)
            print(f"Z3 {name}: " + ", ".join(
                r["violation_satisfiability"] for r in row["properties"].values()), flush=True)


if __name__ == "__main__":
    main()
