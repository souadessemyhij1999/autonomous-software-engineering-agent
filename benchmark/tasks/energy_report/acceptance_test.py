import copy

import pytest
from solution import energy_report


def r(device, kwh, hour):
    return {"device": device, "kwh": kwh, "hour": hour}


def test_r1_r2_single_device_summary():
    readings = [r("oven", 1.0, 18), r("oven", 0.5, 19), r("oven", 1.25, 18)]
    assert energy_report(readings) == {"oven": {"total_kwh": 2.75, "peak_hour": 18, "count": 3}}


def test_r2_total_rounded_to_three_decimals():
    readings = [r("fridge", 0.1, h) for h in range(3)] + [r("fridge", 0.0004, 5)]
    result = energy_report(readings)["fridge"]
    assert result["total_kwh"] == 0.3
    assert result["count"] == 4


def test_r2_peak_uses_summed_hour_not_single_reading():
    readings = [r("washer", 2.0, 7), r("washer", 1.5, 9), r("washer", 1.5, 9)]
    assert energy_report(readings)["washer"]["peak_hour"] == 9


def test_r3_tie_goes_to_earliest_hour():
    readings = [r("dryer", 1, 22), r("dryer", 1, 3), r("dryer", 1, 15)]
    assert energy_report(readings)["dryer"]["peak_hour"] == 3


@pytest.mark.parametrize(
    "bad",
    [
        "not a dict",
        {"device": "oven", "kwh": 1},
        r("", 1, 1),
        r(3, 1, 1),
        r("oven", -0.1, 1),
        r("oven", True, 1),
        r("oven", "1", 1),
        r("oven", 1, 24),
        r("oven", 1, -1),
        r("oven", 1, 1.0),
        r("oven", 1, False),
    ],
)
def test_r4_invalid_readings_are_ignored(bad):
    assert energy_report([bad, r("fridge", 1, 1)]) == {"fridge": {"total_kwh": 1, "peak_hour": 1, "count": 1}}


def test_r1_hour_bounds_are_valid():
    result = energy_report([r("heater", 1, 0), r("heater", 2, 23)])
    assert result == {"heater": {"total_kwh": 3, "peak_hour": 23, "count": 2}}


def test_r4_zero_kwh_is_valid():
    assert energy_report([r("lamp", 0, 4)]) == {"lamp": {"total_kwh": 0, "peak_hour": 4, "count": 1}}


def test_r5_alphabetical_order_and_empty():
    result = energy_report([r("washer", 1, 1), r("dishwasher", 1, 1), r("oven", 1, 1)])
    assert list(result) == ["dishwasher", "oven", "washer"]
    assert energy_report([]) == {}


@pytest.mark.parametrize("bad", ["oven", None, (r("oven", 1, 1),)])
def test_r6_non_list_type_error(bad):
    with pytest.raises(TypeError):
        energy_report(bad)


def test_r6_input_not_modified():
    readings = [r("oven", 1, 1), r("oven", 2, 2)]
    before = copy.deepcopy(readings)
    energy_report(readings)
    assert readings == before
