import math

import pytest
from solution import classify_temperature


def test_bool_is_not_a_temperature():
    with pytest.raises(TypeError):
        classify_temperature(True)


def test_nan_rejected():
    with pytest.raises(ValueError):
        classify_temperature(math.nan)


def test_just_below_forty():
    assert classify_temperature(39.999) == "normal"
