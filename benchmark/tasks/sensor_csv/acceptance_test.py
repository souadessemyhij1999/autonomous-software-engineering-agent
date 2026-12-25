import pytest
from solution import validate_sensor_csv

HEADER = "timestamp,sensor_id,value"


def csv(*lines):
    return "\n".join((HEADER,) + lines)


@pytest.mark.parametrize("text", ["", "time,id,value", "timestamp,sensor_id", "value,sensor_id,timestamp\nt,T1,1"])
def test_r1_bad_header_is_the_only_error(text):
    assert validate_sensor_csv(text) == ["line 1: bad_header"]


def test_r1_header_whitespace_is_ignored():
    assert validate_sensor_csv("  " + HEADER + "  \nt1,T1,20") == []


def test_r2_blank_lines_are_skipped_but_counted():
    assert validate_sensor_csv(csv("t1,T1,20", "", "   ", "t2,T1,abc")) == ["line 5: bad_value"]


@pytest.mark.parametrize(
    "line,code",
    [
        ("t1,T1", "field_count"),
        ("t1,T1,20,extra", "field_count"),
        ("t1,,20", "missing_sensor_id"),
        ("t1,  ,abc", "missing_sensor_id"),
        ("t1,T1,abc", "bad_value"),
        ("t1,T1,", "bad_value"),
        ("t1,T1,1e", "bad_value"),
        ("t1,T1,151", "out_of_range"),
        ("t1,T1,-50.5", "out_of_range"),
    ],
)
def test_r3_error_codes(line, code):
    assert validate_sensor_csv(csv(line)) == [f"line 2: {code}"]


@pytest.mark.parametrize("value", ["-50", "150", "0", "21.5", "-3"])
def test_r3_boundary_values_are_valid(value):
    assert validate_sensor_csv(csv(f"t1,T1,{value}")) == []


def test_r3_duplicate_pair():
    text = csv("t1,T1,20", "t1,T2,20", "t1,T1,21")
    assert validate_sensor_csv(text) == ["line 4: duplicate"]


def test_r3_line_with_error_does_not_count_for_duplicates():
    text = csv("t1,T1,999", "t1,T1,20")
    assert validate_sensor_csv(text) == ["line 2: out_of_range"]


def test_r4_errors_in_line_order_and_clean_file():
    text = csv("t1,T1,abc", "t2,,1", "t3,T1,200")
    assert validate_sensor_csv(text) == ["line 2: bad_value", "line 3: missing_sensor_id", "line 4: out_of_range"]
    assert validate_sensor_csv(csv("t1,T1,1", "t2,T1,2")) == []


@pytest.mark.parametrize("bad", [None, 42, ["timestamp,sensor_id,value"]])
def test_r5_non_string_raises_type_error(bad):
    with pytest.raises(TypeError):
        validate_sensor_csv(bad)
