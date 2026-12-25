import pytest
from solution import rle_decode, rle_encode


@pytest.mark.parametrize(
    "text,code",
    [("aaabcc", "3a1b2c"), ("a", "1a"), ("abc", "1a1b1c"), ("x" * 12, "12x"), ("aabbaa", "2a2b2a")],
)
def test_r1_encode(text, code):
    assert rle_encode(text) == code


@pytest.mark.parametrize("text", ["abc1", "7", "a0b"])
def test_r2_digits_rejected(text):
    with pytest.raises(ValueError):
        rle_encode(text)


def test_r2_spaces_and_symbols_are_encoded():
    assert rle_encode("  ##!") == "2 2#1!"


@pytest.mark.parametrize("text", ["aaabcc", "x" * 25 + "y", "  hello  world ", "!?!?", "ÄÄö"])
def test_r3_round_trip(text):
    assert rle_decode(rle_encode(text)) == text


@pytest.mark.parametrize("code,text", [("12x1y", "x" * 12 + "y"), ("3 1a", "   a"), ("10z", "z" * 10)])
def test_r3_decode(code, text):
    assert rle_decode(code) == text


@pytest.mark.parametrize("code", ["a3", "3", "0a", "03a", "2a3", "ab", "2ab"])
def test_r4_malformed_codes(code):
    with pytest.raises(ValueError):
        rle_decode(code)


def test_r5_empty():
    assert rle_encode("") == ""
    assert rle_decode("") == ""


@pytest.mark.parametrize("func", [rle_encode, rle_decode])
@pytest.mark.parametrize("bad", [None, 3, ["a"]])
def test_r5_type_errors(func, bad):
    with pytest.raises(TypeError):
        func(bad)
