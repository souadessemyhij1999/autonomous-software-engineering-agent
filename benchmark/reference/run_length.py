import re

_TOKEN = re.compile(r"([1-9][0-9]*)([^0-9])")


def rle_encode(text) -> str:
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if any(ch.isdecimal() for ch in text):
        raise ValueError("digits cannot be encoded")
    out = []
    i = 0
    while i < len(text):
        j = i
        while j < len(text) and text[j] == text[i]:
            j += 1
        out.append(f"{j - i}{text[i]}")
        i = j
    return "".join(out)


def rle_decode(code) -> str:
    if not isinstance(code, str):
        raise TypeError("code must be a string")
    out = []
    pos = 0
    while pos < len(code):
        match = _TOKEN.match(code, pos)
        if match is None:
            raise ValueError(f"malformed code at position {pos}")
        out.append(match.group(2) * int(match.group(1)))
        pos = match.end()
    return "".join(out)
