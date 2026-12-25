import math

import pytest
from solution import classify_temperature


@pytest.mark.parametrize("temp", [-10, -0.1, -273.15])
def test_r1_below_zero_is_freezing(temp):
    assert classify_temperature(temp) == "freezing"


@pytest.mark.parametrize("temp", [0, 0.0, 25, 39.99])
def test_r2_zero_up_to_forty_is_normal(temp):
    assert classify_temperature(temp) == "normal"


@pytest.mark.parametrize("temp", [40, 40.0, 99, 1000])
def test_r3_forty_and_above_is_overheat(temp):
    assert classify_temperature(temp) == "overheat"


def test_r4_int_and_float_give_the_same_label():
    assert classify_temperature(12) == classify_temperature(12.0) == "normal"


@pytest.mark.parametrize("bad", [None, "20", True, False, [20], 20j])
def test_r5_non_numeric_raises_type_error(bad):
    with pytest.raises(TypeError):
        classify_temperature(bad)


def test_r6_nan_raises_value_error():
    with pytest.raises(ValueError):
        classify_temperature(math.nan)
