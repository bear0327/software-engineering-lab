"""Isolated unit: converting a quoted amount into whole cents."""

import pytest

from stay.domain import BusinessError, cents


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0.01", 1),
        ("1", 100),
        ("2.30", 230),
        ("1.2300", 123),
        (" 19.95 ", 1995),
        ("1E2", 10000),
        ("1000000.00", 100000000),
    ],
    ids=["minimum", "integer", "trailing-zero", "extra-zero", "whitespace", "exponent", "maximum"],
)
def test_convert_amount(value, expected):
    assert cents(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "0",
        "-0.01",
        "1000000.01",
        "1.001",
        "NaN",
        "Infinity",
        "hotel",
        "",
        None,
        True,
    ],
    ids=[
        "zero",
        "negative",
        "over-limit",
        "fractional-cent",
        "nan",
        "infinity",
        "text",
        "empty",
        "none",
        "boolean",
    ],
)
def test_reject_invalid_amount(value):
    with pytest.raises(BusinessError) as caught:
        cents(value)
    assert caught.value.code == "INVALID_INPUT"
