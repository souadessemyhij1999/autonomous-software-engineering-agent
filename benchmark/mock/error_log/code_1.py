import re
from collections import Counter

_CODE = re.compile(r"\[(E[0-9]{3})\]")


def summarize_errors(lines, top=None) -> list[tuple[str, int]]:
    if top is not None:
        if isinstance(top, bool) or not isinstance(top, int):
            raise TypeError("top must be an int")
        if top < 1:
            raise ValueError("top must be at least 1")
    counts: Counter[str] = Counter()
    for line in lines:
        if not isinstance(line, str):
            raise TypeError("lines must be strings")
        counts.update(_CODE.findall(line))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ranked if top is None else ranked[:top]
