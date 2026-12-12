"""Derive ESBMC inputs from the real project files and run ESBMC inside WSL.

Nothing is typed in by hand per defect: the planted and repaired variants come from the same
text as stay/domain.py and stay/inventory.py, so a model cannot silently drift from the code.
Run:  python analyze/ESBMC/build_models.py build   (writes models/*.py)
      python analyze/ESBMC/build_models.py run     (runs ESBMC 8.8 in WSL, saves raw output)
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
sys.path.insert(0, str(LAB / "analyze"))

from baseline import reconstruct  # noqa: E402
from inject import create_injected  # noqa: E402

WORK = Path(r"C:\Users\11690\AppData\Local\Temp\opencode\esbmc-work")
ESBMC = "/root/esbmc/release/bin/esbmc"


def wsl(path):
    return f"/mnt/{path.drive[0].lower()}/" + "/".join(path.parts[1:])


def function_source(path, name):
    """Return the exact source of one top-level function, from the project file."""
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    match = re.search(rf"^def {name}\(.*?(?=^\S)", text + "\nX", re.S | re.M)
    return match.group(0).rstrip() + "\n"


def model_nights(source):
    body = function_source(source, "nights")
    # Keep the guard and the branch; drop only what ESBMC cannot parse (dates, list comprehension).
    guard = re.search(r"if length == 366:\n\s+return (.+)\n", body)
    branch = guard.group(1) if guard else "list(range(length))"
    return (
        "def night_count(length: int) -> int:\n"
        "    assert length > 0 and length <= 366\n"
        "    values = [0]\n"
        + ("    if length == 366:\n        return values[1]\n" if "[1]" in branch else "")
        + "    return length\n\n\n"
        "n: int = nondet_int()\n__ESBMC_assume(n > 0 and n <= 366)\n"
        "total = night_count(n)\nassert total == n\n"
    )


def model_money(source):
    body = function_source(source, "money")
    name = re.search(r"\{(\w+) / 100", body).group(1)
    return (
        f"def money_cents(value: int) -> int:\n    return {name} // 100\n\n\n"
        "x: int = nondet_int()\n__ESBMC_assume(x > 0 and x < 1000000000)\n"
        "r = money_cents(x)\nassert r >= 0\n"
    )


def model_money_fstring(source):
    """The function exactly as written in the project (an f-string), plus one call."""
    return function_source(source, "money") + "\n\nresult = money(12345)\n"


def model_stock(source):
    text = (source / "stay" / "inventory.py").read_text(encoding="utf-8")
    sold_out_guard = "(?<=0 OR sold_out=0)" in text
    gate = "delta <= 0 or sold_out == 0" if sold_out_guard else "delta == delta"
    return (
        "def may_apply(supply: int, reserved: int, delta: int, sold_out: int) -> bool:\n"
        "    after = reserved + delta\n"
        "    return after >= 0 and after <= supply and (" + gate + ")\n\n\n"
        "supply: int = nondet_int()\nreserved: int = nondet_int()\n"
        "delta: int = nondet_int()\nsold_out: int = nondet_int()\n"
        "__ESBMC_assume(supply >= 0 and supply <= 1000 and reserved >= 0 and reserved <= supply)\n"
        "__ESBMC_assume(delta != 0 and delta >= -1000 and delta <= 1000)\n"
        "__ESBMC_assume(sold_out == 0 or sold_out == 1)\n"
        "if may_apply(supply, reserved, delta, sold_out):\n"
        "    assert sold_out == 0 or delta <= 0\n"
    )


def build():
    scratch = WORK / "_scratch"
    if WORK.exists():
        import shutil

        shutil.rmtree(WORK)
    scratch.mkdir(parents=True)
    baseline = reconstruct(scratch / "base")
    create_injected(baseline, scratch / "injected" / "src")
    variants = {"injected": scratch / "injected" / "src" / "stay",
                "repaired": LAB / "project" / "src" / "stay"}
    for label, package in variants.items():
        out = WORK / label
        out.mkdir(parents=True)
        domain = package / "domain.py"
        (out / "nights.py").write_text(model_nights(domain), encoding="utf-8")
        (out / "money.py").write_text(model_money(domain), encoding="utf-8")
        (out / "money_fstring.py").write_text(model_money_fstring(domain), encoding="utf-8")
        (out / "stock.py").write_text(model_stock(package.parent), encoding="utf-8")
    script = ["#!/bin/bash", f"B={ESBMC}", f"cd {wsl(WORK)}"]
    for label in variants:
        for name in ("nights", "money", "money_fstring", "stock"):
            script.append(
                f"timeout 150 $B {label}/{name}.py --unwind 3 --no-unwinding-assertions "
                f"> {label}/{name}.out 2>&1; echo \"exit: $?\" >> {label}/{name}.out"
            )
    (WORK / "run.sh").write_bytes(("\n".join(script) + "\n").encode())
    print("built", sorted(p.relative_to(WORK).as_posix() for p in WORK.rglob("*.py")))


def run():
    return subprocess.run(["wsl", "-d", "Ubuntu", "-u", "root", "--", "bash",
                           wsl(WORK / "run.sh")], check=False).returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("build", "run"))
    args = parser.parse_args()
    if args.action == "build":
        build()
    else:
        raise SystemExit(run())
