"""Make a temporary copy with three deliberately planted, non-production defects."""

from pathlib import Path
from shutil import copytree

ROOT = Path(__file__).resolve().parents[1]

MUTATIONS = (
    ("P1", "domain.py", "    return [(first + timedelta(days=offset)).isoformat()",
     "    if length == 366:\n        return [first.isoformat()][1]\n"
     "    return [(first + timedelta(days=offset)).isoformat()"),
    ("P2", "domain.py", 'return f"{value / 100:.2f}"', 'return f"{amount_in_cents / 100:.2f}"'),
    ("P3", "inventory.py", '"AND (?<=0 OR sold_out=0)"', '"AND (?=?)"'),
)


def create_injected(source, destination):
    copytree(source, destination, ignore=lambda _p, names: {"__pycache__"} & set(names))
    for label, name, original, planted in MUTATIONS:
        path = destination / "stay" / name
        text = path.read_text(encoding="utf-8")
        if text.count(original) != 1:
            raise ValueError(f"{label}: expected exactly one source match")
        if label == "P3":
            call = "(delta, *key, delta, delta),"
            if text.count(call) != 1:
                raise ValueError(f"{label}: parameter tuple changed")
            text = text.replace(call, "(delta, *key, delta, delta, delta),")
        path.write_text(text.replace(original, planted), encoding="utf-8")
