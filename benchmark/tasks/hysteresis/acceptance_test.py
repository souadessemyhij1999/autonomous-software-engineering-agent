import math

import pytest
from solution import heater_commands


def test_r1_one_command_per_reading():
    assert len(heater_commands([50, 50, 50, 50], 45, 55)) == 4


@pytest.mark.parametrize(
    "temps,expected",
    [
        ([50, 44, 47, 56, 52], [False, True, True, False, False]),
        ([45, 55], [False, False]),
        ([44.9, 55, 55.1], [True, True, False]),
        ([30, 60, 30, 60], [True, False, True, False]),
    ],
)
def test_r2_switching_thresholds(temps, expected):
    assert heater_commands(temps, 45, 55) == expected


def test_r2_boundaries_keep_state_when_on():
    assert heater_commands([40, 45, 55, 55.0001], 45, 55) == [True, True, True, False]


@pytest.mark.parametrize("initial,expected", [(True, [True, True]), (False, [False, False])])
def test_r3_initial_state(initial, expected):
    assert heater_commands([50, 52], 45, 55, initially_on=initial) == expected


@pytest.mark.parametrize("low,high", [(55, 45), (50, 50)])
def test_r4_low_must_be_below_high(low, high):
    with pytest.raises(ValueError):
        heater_commands([50], low, high)


@pytest.mark.parametrize("args", [([math.nan], 45, 55), ([50], math.nan, 55), ([50], 45, math.nan)])
def test_r4_nan_rejected(args):
    with pytest.raises(ValueError):
        heater_commands(*args)


@pytest.mark.parametrize("args", [(["50"], 45, 55), ([True], 45, 55), ([50], "45", 55), ([50], 45, None)])
def test_r5_type_errors(args):
    with pytest.raises(TypeError):
        heater_commands(*args)


def test_r5_empty():
    assert heater_commands([], 45, 55) == []
