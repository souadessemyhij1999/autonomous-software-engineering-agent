"""Static checks on model-written code before it is allowed anywhere near a sandbox.

This is the first of three layers (policy, sandbox limits, tamper check). It is
not a security boundary by itself: Python is too dynamic for that. Its job is
to reject the obvious things early and cheaply, and to give the model a clear
reason it can act on ("module 'os' is not allowed") instead of a confusing
crash from deep inside the sandbox.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

SOLUTION_MODULES = frozenset(
    {
        "math",
        "cmath",
        "re",
        "json",
        "csv",
        "datetime",
        "decimal",
        "fractions",
        "statistics",
        "collections",
        "itertools",
        "functools",
        "dataclasses",
        "enum",
        "typing",
        "string",
        "bisect",
        "heapq",
        "numbers",
        "__future__",
    }
)
TEST_MODULES = SOLUTION_MODULES | {"pytest", "solution"}

BANNED_CALLS = frozenset(
    {
        "open",
        "eval",
        "exec",
        "compile",
        "__import__",
        "input",
        "breakpoint",
        "globals",
        "locals",
        "vars",
        "getattr",
        "setattr",
        "delattr",
        "memoryview",
        "exit",
        "quit",
        "help",
    }
)
# Dunder names that are harmless and common in ordinary code.
ALLOWED_DUNDERS = frozenset(
    {"__init__", "__name__", "__repr__", "__str__", "__eq__", "__lt__", "__hash__", "__post_init__"}
)


@dataclass(frozen=True)
class Violation:
    line: int
    rule: str
    detail: str

    def __str__(self) -> str:
        return f"line {self.line}: {self.detail}"


def _is_dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__") and name not in ALLOWED_DUNDERS


def check_code(source: str, kind: str = "solution") -> list[Violation]:
    """Return policy violations; an empty list means the code may be executed in a sandbox."""
    if kind not in ("solution", "test"):
        raise ValueError(f"unknown code kind: {kind}")
    allowed = SOLUTION_MODULES if kind == "solution" else TEST_MODULES
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [Violation(exc.lineno or 0, "syntax", f"syntax error: {exc.msg}")]
    found: list[Violation] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root not in allowed:
                    found.append(Violation(line, "import", f"module '{alias.name}' is not allowed"))
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if node.level or root not in allowed:
                found.append(Violation(line, "import", f"module '{node.module or '.'}' is not allowed"))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in BANNED_CALLS:
            found.append(Violation(line, "call", f"call to '{node.func.id}()' is not allowed"))
        elif isinstance(node, ast.Attribute) and _is_dunder(node.attr):
            found.append(Violation(line, "dunder", f"access to '{node.attr}' is not allowed"))
        elif isinstance(node, ast.Name) and (_is_dunder(node.id) or node.id in {"__builtins__"}):
            found.append(Violation(line, "dunder", f"name '{node.id}' is not allowed"))
        elif isinstance(node, (ast.Global, ast.Nonlocal)) and kind == "test":
            found.append(Violation(line, "scope", "global state in tests is not allowed"))
    # Dedupe while keeping order (ast.walk can reach the same pattern twice).
    seen: set[tuple[int, str]] = set()
    unique = []
    for v in sorted(found, key=lambda v: v.line):
        if (v.line, v.detail) not in seen:
            seen.add((v.line, v.detail))
            unique.append(v)
    return unique
