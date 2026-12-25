import pytest
from solution import debounce

F, T = False, True


def test_r1_length_and_first_sample():
    assert debounce([T], 3) == [T]
    assert len(debounce([F, T, F, T, T], 2)) == 5


@pytest.mark.parametrize(
    "samples,n,expected",
    [
        ([F, T, T, T], 3, [F, F, F, T]),
        ([T, F, T], 2, [T, T, T]),
        ([F, T, F, T, T, F], 2, [F, F, F, F, T, T]),
        ([F, T, T, F, F, F, T], 3, [F, F, F, F, F, F, F]),
        ([T, F, F, T, T], 2, [T, T, F, F, T]),
        ([F, F, T, T], 2, [F, F, F, T]),
    ],
)
def test_r2_switches_only_after_stable_run(samples, n, expected):
    assert debounce(samples, n) == expected


def test_r2_long_chatter_then_stable():
    samples = [F, T, F, T, F, T, T, T, T]
    assert debounce(samples, 4) == [F] * 8 + [T]


@pytest.mark.parametrize("samples", [[F, T, F, F, T], [T, T, F]])
def test_r3_count_one_is_identity(samples):
    assert debounce(samples, 1) == samples


def test_r3_empty():
    assert debounce([], 3) == []


@pytest.mark.parametrize("samples", [[1, 0], [T, 0], [None], ["True"]])
def test_r4_non_bool_samples(samples):
    with pytest.raises(TypeError):
        debounce(samples, 2)


@pytest.mark.parametrize("n", [2.0, "2", True])
def test_r5_count_type_error(n):
    with pytest.raises(TypeError):
        debounce([T, F], n)


@pytest.mark.parametrize("n", [0, -2])
def test_r5_count_value_error(n):
    with pytest.raises(ValueError):
        debounce([T, F], n)
