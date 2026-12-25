import pytest
from solution import moving_average


@pytest.mark.parametrize(
    "values,window,expected",
    [
        ([1, 2, 3, 4], 2, [1.5, 2.5, 3.5]),
        ([2, 4, 6], 3, [4.0]),
        ([1, 2, 3], 1, [1.0, 2.0, 3.0]),
        ([0.1, 0.2, 0.3, 0.4], 2, [0.15, 0.25, 0.35]),
        ([10, -10, 10, -10, 10], 2, [0.0, 0.0, 0.0, 0.0]),
    ],
)
def test_r1_one_average_per_full_window(values, window, expected):
    assert moving_average(values, window) == pytest.approx(expected)


@pytest.mark.parametrize("values,window", [([5], 3), ([], 1), ([], 4)])
def test_r2_short_series_gives_empty_list(values, window):
    assert moving_average(values, window) == []


@pytest.mark.parametrize("window", [2.0, "2", True, None])
def test_r3_window_type_error(window):
    with pytest.raises(TypeError):
        moving_average([1, 2, 3], window)


@pytest.mark.parametrize("window", [0, -1])
def test_r3_window_value_error(window):
    with pytest.raises(ValueError):
        moving_average([1, 2, 3], window)


@pytest.mark.parametrize("values", [[1, "2", 3], [1, True, 3], [None]])
def test_r4_bad_values_raise_type_error(values):
    with pytest.raises(TypeError):
        moving_average(values, 1)


def test_r5_input_not_modified_and_tuple_accepted():
    data = [3, 1, 2]
    moving_average(data, 2)
    assert data == [3, 1, 2]
    assert moving_average((3, 1, 2), 2) == pytest.approx([2.0, 1.5])
