"""Regenerate analyze/repairs.patch: the exact diff from the submitted LAB3 source to project/.

baseline.py applies this patch in reverse to reconstruct the pre-fix source, so it must
contain every repaired file. Run it after any change to project/src, then re-run the tools.
"""

import difflib
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "project"
LAB3 = Path(__file__).resolve().parents[3] / "LAB3" / "实验3_241820122_商世雄" / "code" / "src"


def lf(path):
    return path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8").splitlines(keepends=True)


def main():
    pieces = []
    for current in sorted((PROJECT / "src" / "stay").glob("*.py")):
        original = LAB3 / "stay" / current.name
        old, new = lf(original), lf(current)
        if old == new:
            continue
        diff = difflib.unified_diff(
            old, new, f"a/src/stay/{current.name}", f"b/src/stay/{current.name}", n=3
        )
        pieces.append("".join(diff))
    text = "".join(pieces)
    (HERE / "repairs.patch").write_bytes(text.encode("utf-8"))
    print("files in patch:", [p.split("\n", 1)[0][6:] for p in text.split("--- ")[1:]])

    with tempfile.TemporaryDirectory(prefix="patch-check-") as directory:
        work = Path(directory)
        for name in {Path(line[6:]).name for line in text.splitlines() if line.startswith("--- a/")}:
            target = work / "src" / "stay" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((LAB3 / "stay" / name).read_bytes().replace(b"\r\n", b"\n"))
        forward = subprocess.run(["git", "apply", "--check", "-"], input=text.encode("utf-8"),
                                 cwd=work, capture_output=True, check=False)
        print("applies to submitted LAB3 source:", forward.returncode == 0)
        return forward.returncode


if __name__ == "__main__":
    sys.exit(main())
