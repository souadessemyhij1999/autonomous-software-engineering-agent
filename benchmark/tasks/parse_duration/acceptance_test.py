import pytest
from solution import parse_duration


@pytest.mark.parametrize(
    "text,expected",
    [("1h30m", 5400), ("45s", 45), ("2h", 7200), ("0s", 0), ("1h0m1s", 3601), ("10m5s", 605)],
)
def test_r1_sums_parts_in_seconds(text, expected):
    result = parse_duration(text)
    assert result == expected
    assert type(result) is int


@pytest.mark.parametrize("text,expected", [("90m", 5400), ("100s", 100), ("1h75m", 8100)])
def test_r2_values_are_not_capped(text, expected):
    assert parse_duration(text) == expected


@pytest.mark.parametrize("text,expected", [("1h 5m 10s", 3910), ("  2m  ", 120), ("1h   1s", 3601)])
def test_r3_spaces_are_allowed(text, expected):
    assert parse_duration(text) == expected


@pytest.mark.parametrize(
    "text",
    ["", "   ", "1.5h", "-5m", "+5m", "10", "5x", "1H", "5m1h", "1h1h", "1m 2m", "h", "1 h", "1h30", "5s1m"],
)
def test_r4_invalid_text_raises_value_error(text):
    with pytest.raises(ValueError):
        parse_duration(text)


@pytest.mark.parametrize("bad", [None, 90, 1.5, b"1h"])
def test_r5_non_string_raises_type_error(bad):
    with pytest.raises(TypeError):
        parse_duration(bad)
