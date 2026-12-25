import json

_KEYS = ("device", "program", "max_temp_c", "child_lock")
RULES = {
    "oven": ((50, 275), {"bake", "grill", "fan"}),
    "dishwasher": ((40, 75), {"eco", "intensive", "quick"}),
}


def _type_ok(key, value):
    if key in ("device", "program"):
        return isinstance(value, str)
    if key == "max_temp_c":
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, bool)


def check_config(text) -> list[str]:
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    try:
        data = json.loads(text)
    except ValueError:
        return ["invalid_json"]
    if not isinstance(data, dict):
        return ["not_object"]
    errors = []
    valid = {}
    for key in _KEYS:
        if key not in data:
            errors.append(f"missing:{key}")
        elif not _type_ok(key, data[key]):
            errors.append(f"type:{key}")
        else:
            valid[key] = data[key]
    errors += [f"unknown_key:{k}" for k in data if k not in _KEYS]
    if "device" in valid:
        rule = RULES.get(valid["device"])
        if rule is None:
            errors.append("unknown_device")
        else:
            (low, high), programs = rule
            if "max_temp_c" in valid and not low <= valid["max_temp_c"] <= high:
                errors.append("range:max_temp_c")
            if "program" in valid and valid["program"] not in programs:
                errors.append("program_not_supported")
    return sorted(errors)
