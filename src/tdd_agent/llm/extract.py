"""Pull Python code and JSON out of chatty model replies."""

from __future__ import annotations

import ast
import json
import re

_FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_+-]*)[ \t]*\n(.*?)(?:```|\Z)", re.S)


def extract_code(text: str) -> str | None:
    """Return the most plausible Python program in ``text``, or None.

    Preference order: fenced blocks tagged python/py, then any fenced block,
    then the whole reply. Among candidates the longest one that parses wins,
    because small models often put a usage example in a second block.
    """
    if not text or not text.strip():
        return None
    blocks = [(lang.lower(), body.strip()) for lang, body in _FENCE.findall(text)]
    tagged = [b for lang, b in blocks if lang in ("python", "py", "python3")]
    untagged = [b for lang, b in blocks if lang not in ("python", "py", "python3")]
    for group in (tagged, untagged, [text.strip()]):
        parsing = [b for b in group if b and _parses(b)]
        if parsing:
            return max(parsing, key=len) + "\n"
    return None


def _parses(code: str) -> bool:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    return any(not isinstance(n, ast.Expr) for n in tree.body)


def extract_json(text: str) -> dict | None:
    """Find the first JSON object in ``text`` (fenced or bare)."""
    if not text:
        return None
    candidates = [body for _, body in _FENCE.findall(text)] + [text]
    for candidate in candidates:
        start = candidate.find("{")
        while start != -1:
            depth = 0
            in_str = False
            escape = False
            for i in range(start, len(candidate)):
                ch = candidate[i]
                if in_str:
                    if escape:
                        escape = False
                    elif ch == "\\":
                        escape = True
                    elif ch == '"':
                        in_str = False
                elif ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            value = json.loads(candidate[start : i + 1])
                        except json.JSONDecodeError:
                            break
                        if isinstance(value, dict):
                            return value
                        break
            start = candidate.find("{", start + 1)
    return None
