import pytest
from solution import final_price


@pytest.mark.parametrize(
    "price,pct,expected",
    [(100, 0, 100), (100, 20, 80), (100, 100, 0), (0, 50, 0), (250, 12.5, 218.75)],
)
def test_r1_applies_percentage(price, pct, expected):
    assert final_price(price, pct) == expected


@pytest.mark.parametrize(
    "price,pct,expected",
    [(19.99, 10, 17.99), (10.05, 50, 5.03), (2.675, 0, 2.68), (1.005, 0, 1.01), (0.01, 50, 0.01)],
)
def test_r2_rounds_half_up_to_cents(price, pct, expected):
    assert final_price(price, pct) == expected


@pytest.mark.parametrize("price,pct", [(-1, 20), (10, -1), (10, 101), (-0.01, 0)])
def test_r3_out_of_range_raises_value_error(price, pct):
    with pytest.raises(ValueError):
        final_price(price, pct)


@pytest.mark.parametrize("price,pct", [("100", 20), (100, "20"), (True, 20), (100, False), (None, 10)])
def test_r4_wrong_types_raise_type_error(price, pct):
    with pytest.raises(TypeError):
        final_price(price, pct)
