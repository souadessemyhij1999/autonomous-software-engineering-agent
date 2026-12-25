#!/usr/bin/env python3
"""Claude Code PreToolUse hook: refuse edits to the frozen parts of the benchmark.

Claude Code pipes the pending tool call as JSON on stdin. Exiting with code 2
blocks the call and shows stderr to the model, so it learns why and moves on.
Everything else exits 0.

Protected: acceptance tests, hidden reference solutions, and the lock file.
Specs are protected too, because the agent must not rewrite its own homework.
"""

from __future__ import annotations

import json
import re
import sys

PROTECTED = [
    re.compile(r"(^|/)benchmark/tasks/[^/]+/acceptance_test\.py$"),
    re.compile(r"(^|/)benchmark/tasks/[^/]+/spec\.md$"),
    re.compile(r"(^|/)benchmark/reference/[^/]+\.py$"),
    re.compile(r"(^|/)benchmark/benchmark\.lock\.json$"),
]
# Shell commands that write to a protected path (redirects, sed -i, rm, mv, cp, tee, git checkout).
WRITE_VERBS = re.compile(r"(>|\btee\b|\bsed\s+-i|\brm\b|\bmv\b|\bcp\b|\btruncate\b|\bgit\s+(checkout|restore)\b)")
PATH_HINT = re.compile(r"benchmark/(tasks/[^\s'\"]*(acceptance_test\.py|spec\.md)|reference/|benchmark\.lock\.json)")


def is_protected(path: str) -> bool:
    normalised = path.replace("\\", "/")
    return any(p.search(normalised) for p in PROTECTED)


def check(event: dict) -> str | None:
    """Return a reason to block, or None to allow."""
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = data.get("file_path") or data.get("notebook_path") or ""
        if is_protected(path):
            return f"{path} is part of the frozen benchmark. Acceptance tests, specs and references must not change."
    if tool == "Bash":
        command = data.get("command", "")
        if PATH_HINT.search(command) and WRITE_VERBS.search(command):
            return "this command would modify the frozen benchmark (acceptance tests, specs, references or lock)."
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0  # not our business; never break the session over a malformed event
    reason = check(event)
    if reason:
        print(f"Blocked by protect_benchmark hook: {reason}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
