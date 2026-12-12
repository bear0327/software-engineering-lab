"""Coverage-guided fuzz harness (Atheris/libFuzzer) for stay.domain.nights().

STAY_SRC selects the source tree under test. Any exception other than the application's own
BusinessError, or a violated postcondition, is reported by libFuzzer as a crash.
"""

import os
import sys
from datetime import date, timedelta

import atheris

sys.path.insert(0, os.environ["STAY_SRC"])
with atheris.instrument_imports():
    from stay import domain


def one_input(data: bytes) -> None:
    provider = atheris.FuzzedDataProvider(data)
    if provider.ConsumeIntInRange(0, 4) == 0:
        start, end = provider.ConsumeUnicode(14), provider.ConsumeUnicode(14)
        expected = None
    else:
        first = date(
            provider.ConsumeIntInRange(1900, 2100),
            provider.ConsumeIntInRange(1, 12),
            provider.ConsumeIntInRange(1, 28),
        )
        length = provider.ConsumeIntInRange(-3, 400)
        start, end = first.isoformat(), (first + timedelta(days=length)).isoformat()
        expected = length

    try:
        result = domain.nights(start, end)
    except domain.BusinessError:
        assert expected is None or not 1 <= expected <= 366, (start, end)
        return
    assert expected is not None and len(result) == expected, (start, end, result)
    assert result[0] == start and result[-1] == (date.fromisoformat(end) - timedelta(days=1)).isoformat()


atheris.Setup(sys.argv, one_input)
atheris.Fuzz()
