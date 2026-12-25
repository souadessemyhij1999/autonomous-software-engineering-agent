import pytest
from solution import is_upgrade, parse_version


@pytest.mark.parametrize(
    "text,expected",
    [("1.4.2", (1, 4, 2)), ("0.0.0", (0, 0, 0)), ("10.20.30", (10, 20, 30)), ("1.4", (1, 4, 0)), ("0.1", (0, 1, 0))],
)
def test_r1_parses_parts(text, expected):
    result = parse_version(text)
    assert result == expected
    assert isinstance(result, tuple)


@pytest.mark.parametrize("text,expected", [("v2.0.1", (2, 0, 1)), ("  3.1.4 ", (3, 1, 4)), (" v0.9 ", (0, 9, 0))])
def test_r2_prefix_and_whitespace(text, expected):
    assert parse_version(text) == expected


@pytest.mark.parametrize(
    "text",
    ["", "1", "1.2.3.4", "01.2.3", "1.02.3", "1.2.03", "1..3", "1.2.", "-1.2.3", "+1.2.3", "1.a.3", "V1.2.3", "v", "1.2.3-beta", "1. 2.3"],
)
def test_r3_invalid_versions(text):
    with pytest.raises(ValueError):
        parse_version(text)


@pytest.mark.parametrize("bad", [None, 1.4, (1, 4, 2)])
def test_r4_non_string_type_error(bad):
    with pytest.raises(TypeError):
        parse_version(bad)


@pytest.mark.parametrize(
    "current,candidate,expected",
    [
        ("1.9.0", "1.10.0", True),
        ("1.2.3", "1.2.3", False),
        ("2.0.0", "1.9.9", False),
        ("1.2", "1.2.1", True),
        ("v1.2.0", "1.2", False),
        ("0.9.9", "1.0.0", True),
    ],
)
def test_r5_is_upgrade(current, candidate, expected):
    assert is_upgrade(current, candidate) is expected


def test_r5_parse_errors_propagate():
    with pytest.raises(ValueError):
        is_upgrade("1.2.3", "1.x")
    with pytest.raises(TypeError):
        is_upgrade(None, "1.0.0")
