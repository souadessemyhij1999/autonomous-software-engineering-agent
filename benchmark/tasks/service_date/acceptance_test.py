from datetime import date, datetime

import pytest
from solution import next_service_date

MONDAY = date(2026, 3, 2)


@pytest.mark.parametrize(
    "last,days,expected",
    [(MONDAY, 30, date(2026, 4, 1)), (date(2026, 12, 20), 14, date(2027, 1, 3)), (date(2028, 2, 28), 1, date(2028, 2, 29))],
)
def test_r1_adds_interval(last, days, expected):
    assert next_service_date(last, days) == expected


def test_r1_weekend_kept_when_not_skipping():
    assert next_service_date(MONDAY, 5) == date(2026, 3, 7)


@pytest.mark.parametrize("days,expected", [(5, date(2026, 3, 9)), (6, date(2026, 3, 9)), (4, date(2026, 3, 6))])
def test_r2_skips_weekends(days, expected):
    assert next_service_date(MONDAY, days, skip_weekends=True) == expected


def test_r3_holiday_moves_forward():
    assert next_service_date(MONDAY, 1, holidays={date(2026, 3, 3)}) == date(2026, 3, 4)


def test_r3_holiday_chain_and_weekend():
    holidays = [date(2026, 3, 6), date(2026, 3, 9)]
    assert next_service_date(MONDAY, 4, skip_weekends=True, holidays=holidays) == date(2026, 3, 10)


def test_r3_holiday_onto_weekend_without_skipping():
    assert next_service_date(MONDAY, 4, holidays=(date(2026, 3, 6),)) == date(2026, 3, 7)


@pytest.mark.parametrize("bad", [datetime(2026, 3, 2, 8, 0), "2026-03-02", None])
def test_r4_last_service_must_be_date(bad):
    with pytest.raises(TypeError):
        next_service_date(bad, 10)


@pytest.mark.parametrize("bad", [1.0, "7", True])
def test_r5_interval_type_error(bad):
    with pytest.raises(TypeError):
        next_service_date(MONDAY, bad)


@pytest.mark.parametrize("bad", [0, -3])
def test_r5_interval_value_error(bad):
    with pytest.raises(ValueError):
        next_service_date(MONDAY, bad)


def test_r6_returns_plain_date_and_keeps_holidays():
    holidays = {date(2026, 3, 3)}
    result = next_service_date(MONDAY, 1, holidays=holidays)
    assert type(result) is date
    assert holidays == {date(2026, 3, 3)}
