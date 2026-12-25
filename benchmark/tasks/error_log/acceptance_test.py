import pytest
from solution import summarize_errors

LOG = [
    "2026-01-03 12:00:01 [E042] Pump blocked",
    "2026-01-03 12:00:09 [INFO] Retrying",
    "2026-01-03 12:01:00 [E042] Pump blocked",
    "2026-01-03 12:02:00 [E107] Heater fault [E042] follow-up",
    "2026-01-03 12:03:00 [E107] Heater fault",
    "2026-01-03 12:04:00 [E003] Door sensor",
]


@pytest.mark.parametrize(
    "line",
    ["E042 without brackets", "[e042] lower case", "[E42] short", "[E0421] long", "[EE42]", "[E04a]", "(E042)", "[ E042 ]"],
)
def test_r1_only_bracketed_e_plus_three_digits(line):
    assert summarize_errors([line]) == []


def test_r1_code_at_start_and_end_of_line():
    assert summarize_errors(["[E001]", "boot [E001]"]) == [("E001", 2)]


def test_r2_counts_every_occurrence():
    assert summarize_errors(["[E010][E010] twice", "[E010] [E020]"]) == [("E010", 3), ("E020", 1)]


def test_r3_sorted_by_count_then_code():
    assert summarize_errors(LOG) == [("E042", 3), ("E107", 2), ("E003", 1)]
    assert summarize_errors(["[E200]", "[E100]", "[E300]", "[E100]"]) == [("E100", 2), ("E200", 1), ("E300", 1)]
    assert summarize_errors(["[E900] [E500]", "[E700]"]) == [("E500", 1), ("E700", 1), ("E900", 1)]


@pytest.mark.parametrize("top,expected", [(1, [("E042", 3)]), (2, [("E042", 3), ("E107", 2)]), (10, None)])
def test_r4_top(top, expected):
    full = summarize_errors(LOG)
    assert summarize_errors(LOG, top=top) == (full if expected is None else expected)


@pytest.mark.parametrize("top", [0, -1])
def test_r4_top_value_error(top):
    with pytest.raises(ValueError):
        summarize_errors(LOG, top=top)


@pytest.mark.parametrize("top", [1.0, "2", True])
def test_r4_top_type_error(top):
    with pytest.raises(TypeError):
        summarize_errors(LOG, top=top)


def test_r5_iterable_and_empty():
    assert summarize_errors(iter(["[E001]"])) == [("E001", 1)]
    assert summarize_errors([]) == []
    assert summarize_errors(("[INFO] ok",)) == []


@pytest.mark.parametrize("lines", [["[E001]", None], [42]])
def test_r5_non_string_line(lines):
    with pytest.raises(TypeError):
        summarize_errors(lines)
