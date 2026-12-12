"""Fuzz the local date-range function, then replay the discovered input."""

import json
import runpy
import sys
import tempfile
from datetime import date, timedelta
from importlib.metadata import version
from pathlib import Path

from hypothesis import Phase, find, settings, strategies as st
from hypothesis.errors import NoSuchExample

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analyze"))

from inject import create_injected  # noqa: E402

SOURCE = ROOT / "project" / "src"
DATES = st.dates(min_value=date(2000, 1, 1), max_value=date(2030, 12, 31))
RANGES = st.tuples(DATES, st.one_of(st.integers(-2, 369), st.integers(360, 370))).map(
    lambda item: (item[0].isoformat(), (item[0] + timedelta(days=item[1])).isoformat())
)
MALFORMED = st.tuples(st.text(max_size=24).map(lambda value: "#" + value), DATES.map(date.isoformat))
INPUTS = st.one_of(RANGES, MALFORMED)
SETTINGS = settings(
    max_examples=1000,
    derandomize=True,
    database=None,
    deadline=None,
    phases=(Phase.generate, Phase.shrink),
)


def expected(start, end):
    try:
        left, right = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        return {"result": "invalid-date"}
    days = (right - left).days
    if not 1 <= days <= 366:
        return {"result": "invalid-date"}
    return {
        "result": "accepted",
        "count": days,
        "first": start,
        "last": (right - timedelta(days=1)).isoformat(),
        "consecutive": True,
    }


def observed(module, start, end):
    try:
        values = module["nights"](start, end)
        if not isinstance(values, list) or not values:
            return {"result": "invalid-return"}
        return {
            "result": "accepted",
            "count": len(values),
            "first": values[0],
            "last": values[-1],
            "consecutive": all(
                date.fromisoformat(right) - date.fromisoformat(left) == timedelta(days=1)
                for left, right in zip(values, values[1:], strict=False)
            ),
        }
    except module["BusinessError"] as error:
        return {"result": "invalid-date" if error.code == "INVALID_DATE" else error.code}
    except Exception as error:  # Unexpected Python exceptions are fuzz findings.
        return {"result": "uncaught-exception", "type": type(error).__name__, "message": str(error)}


def search(module):
    count = 0

    def unexpected(pair):
        nonlocal count
        count += 1
        return observed(module, *pair) != expected(*pair)

    try:
        failure = find(INPUTS, unexpected, settings=SETTINGS)
    except NoSuchExample:
        failure = None
    return failure, count


def main():
    fixed = runpy.run_path(str(SOURCE / "stay" / "domain.py"))
    with tempfile.TemporaryDirectory(prefix="stay-lab4-fuzz-") as directory:
        variant = Path(directory) / "src"
        create_injected(SOURCE, variant)
        injected = runpy.run_path(str(variant / "stay" / "domain.py"))
        case, injected_calls = search(injected)
        remaining, fixed_calls = search(fixed)
        assert case is not None, "The implanted date fault was not found"
        expected_result = expected(*case)
        first = observed(injected, *case)
        replay = observed(injected, *case)
        repaired = observed(fixed, *case)
        assert first == replay and replay.get("type") == "IndexError"
        assert repaired == expected_result and remaining is None
    data = {
        "tool": "Hypothesis", "version": version("hypothesis"),
        "command": "python test/run_fuzz.py", "target": "project/src/stay/domain.py::nights",
        "max_examples_per_search": SETTINGS.max_examples,
        "injected_predicate_calls_including_shrinking": injected_calls,
        "fixed_predicate_calls": fixed_calls,
        "case": {"start": case[0], "end": case[1]},
        "expected": expected_result, "injected_first": first, "injected_replay": replay,
        "fixed_replay": repaired, "unexpected_on_fixed_search": remaining,
    }
    (ROOT / "test" / "fuzz-result.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
