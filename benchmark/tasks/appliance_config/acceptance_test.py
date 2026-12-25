import json

import pytest
from solution import check_config


def cfg(**overrides):
    base = {"device": "oven", "program": "bake", "max_temp_c": 200, "child_lock": False}
    base.update(overrides)
    return json.dumps({k: v for k, v in base.items() if v is not ...})


@pytest.mark.parametrize("text", ["{", "", "{'device': 'oven'}", "nope"])
def test_r1_invalid_json(text):
    assert check_config(text) == ["invalid_json"]


@pytest.mark.parametrize("text", ["[1, 2]", "42", '"oven"', "null"])
def test_r1_not_object(text):
    assert check_config(text) == ["not_object"]


def test_r2_missing_keys():
    assert check_config("{}") == ["missing:child_lock", "missing:device", "missing:max_temp_c", "missing:program"]


def test_r2_unknown_key():
    text = json.dumps({"device": "oven", "program": "bake", "max_temp_c": 200, "child_lock": False, "colour": "red"})
    assert check_config(text) == ["unknown_key:colour"]


@pytest.mark.parametrize(
    "overrides,code",
    [
        ({"max_temp_c": True}, "type:max_temp_c"),
        ({"max_temp_c": 200.0}, "type:max_temp_c"),
        ({"max_temp_c": "200"}, "type:max_temp_c"),
        ({"child_lock": 1}, "type:child_lock"),
        ({"program": 3}, "type:program"),
        ({"device": None}, "type:device"),
    ],
)
def test_r3_wrong_types(overrides, code):
    assert check_config(cfg(**overrides)) == [code]


def test_r4_unknown_device_skips_range_and_program():
    assert check_config(cfg(device="toaster", max_temp_c=9999, program="x")) == ["unknown_device"]


@pytest.mark.parametrize("temp", [50, 275])
def test_r5_oven_range_bounds_are_valid(temp):
    assert check_config(cfg(max_temp_c=temp)) == []


@pytest.mark.parametrize("temp", [49, 276])
def test_r5_oven_out_of_range(temp):
    assert check_config(cfg(max_temp_c=temp)) == ["range:max_temp_c"]


def test_r5_dishwasher_rules():
    assert check_config(cfg(device="dishwasher", program="eco", max_temp_c=75)) == []
    assert check_config(cfg(device="dishwasher", program="bake", max_temp_c=76)) == [
        "program_not_supported",
        "range:max_temp_c",
    ]


@pytest.mark.parametrize("temp,expected", [(40, []), (39, ["range:max_temp_c"])])
def test_r5_dishwasher_lower_bound(temp, expected):
    assert check_config(cfg(device="dishwasher", program="quick", max_temp_c=temp)) == expected


def test_r5_checks_skipped_for_missing_or_wrong_type():
    assert check_config(cfg(max_temp_c=...)) == ["missing:max_temp_c"]
    assert check_config(cfg(program=7, max_temp_c="hot")) == ["type:max_temp_c", "type:program"]


def test_r6_codes_are_sorted():
    text = json.dumps({"device": "dishwasher", "program": "grill", "max_temp_c": 10, "zzz": 1})
    assert check_config(text) == ["missing:child_lock", "program_not_supported", "range:max_temp_c", "unknown_key:zzz"]


@pytest.mark.parametrize("bad", [None, {"device": "oven"}, 1])
def test_r7_non_string_raises_type_error(bad):
    with pytest.raises(TypeError):
        check_config(bad)
