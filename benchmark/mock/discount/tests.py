from solution import final_price


def test_half_cent_rounds_up():
    assert final_price(10.05, 50) == 5.03
