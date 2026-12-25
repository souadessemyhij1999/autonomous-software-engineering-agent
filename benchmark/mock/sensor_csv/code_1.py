import re

HEADER = "timestamp,sensor_id,value"
_NUMBER = re.compile(r"-?\d+(\.\d+)?")


def validate_sensor_csv(text) -> list[str]:
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    lines = text.split("\n")
    if lines[0].strip() != HEADER:
        return ["line 1: bad_header"]
    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    for number, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        code = _check(line, seen)
        if code:
            errors.append(f"line {number}: {code}")
    return errors


def _check(line, seen):
    fields = line.split(",")
    if len(fields) != 3:
        return "field_count"
    timestamp, sensor_id, value = (f.strip() for f in fields)
    key = (timestamp, sensor_id)
    duplicate = key in seen
    seen.add(key)
    if not sensor_id:
        return "missing_sensor_id"
    if not _NUMBER.fullmatch(value):
        return "bad_value"
    if not -50 <= float(value) <= 150:
        return "out_of_range"
    if duplicate:
        return "duplicate"
    return None
