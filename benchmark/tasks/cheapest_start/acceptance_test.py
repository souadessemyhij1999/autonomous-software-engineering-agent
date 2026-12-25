import pytest
from solution import cheapest_start


@pytest.mark.parametrize(
    "prices,duration,expected",
    [
        ([5, 3, 1, 4], 2, 1),
        ([5, 3, 1, 4], 1, 2),
        ([9, 1, 9, 1, 1, 9], 2, 3),
        ([4, 4, 4, 0], 4, 0),
        ([30.5, 12.25, 11.0, 40.0, 2.5, 2.5], 3, 3),
    ],
)
def test_r1_lowest_cost_window(prices, duration, expected):
    assert cheapest_start(prices, duration) == expected


def test_r2_window_must_fit_in_forecast():
    assert cheapest_start([5, 5, 5, 1], 2) == 2


@pytest.mark.parametrize("earliest,latest,expected", [(2, None, 3), (0, 1, 1), (4, 4, 4), (0, 0, 0)])
def test_r2_start_window_limits(earliest, latest, expected):
    prices = [10, 1, 8, 2, 7, 9]
    assert cheapest_start(prices, 1, earliest=earliest, latest=latest) == expected


def test_r3_ties_go_to_earliest():
    assert cheapest_start([1, 1, 1], 1) == 0
    assert cheapest_start([2, 1, 1, 2, 1, 1], 2) == 1


def test_r3_float_noise_counts_as_tie():
    # 0.1 + 0.2 == 0.30000000000000004 while 0.15 + 0.15 == 0.3 exactly
    assert cheapest_start([0.1, 0.2, 0.15, 0.15], 2) == 0


@pytest.mark.parametrize(
    "args,kwargs",
    [
        (([1, 2, 3], 0), {}),
        (([1, 2, 3], 4), {}),
        (([1, 2, 3], 1), {"earliest": -1}),
        (([1, 2, 3], 1), {"earliest": 2, "latest": 1}),
        (([5, 3, 1, 4], 2), {"earliest": 3}),
        (([], 1), {}),
        (([1, 2, 3], 2), {"earliest": 2, "latest": 5}),
    ],
)
def test_r4_value_errors(args, kwargs):
    with pytest.raises(ValueError):
        cheapest_start(*args, **kwargs)


@pytest.mark.parametrize(
    "args,kwargs",
    [
        (([1, 2], 1.0), {}),
        (([1, 2], True), {}),
        (([1, 2], 1), {"earliest": "0"}),
        (([1, 2], 1), {"latest": 1.0}),
        (([1, "2"], 1), {}),
        (([1, False], 1), {}),
    ],
)
def test_r5_type_errors(args, kwargs):
    with pytest.raises(TypeError):
        cheapest_start(*args, **kwargs)
