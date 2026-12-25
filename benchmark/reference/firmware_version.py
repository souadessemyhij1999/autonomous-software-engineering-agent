import re

_PART = re.compile(r"0|[1-9]\d*")


def parse_version(text) -> tuple[int, int, int]:
    if not isinstance(text, str):
        raise TypeError("version must be a string")
    body = text.strip()
    if body.startswith("v"):
        body = body[1:]
    parts = body.split(".")
    if len(parts) not in (2, 3) or not all(_PART.fullmatch(p) for p in parts):
        raise ValueError(f"invalid version: {text!r}")
    numbers = [int(p) for p in parts] + [0] * (3 - len(parts))
    return tuple(numbers)


def is_upgrade(current, candidate) -> bool:
    return parse_version(candidate) > parse_version(current)
