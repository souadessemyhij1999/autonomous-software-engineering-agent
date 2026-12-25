"""Turn a failed run into a category for the report and a compact message for the model.

Categories (attempt level, first match wins):

==================  ==========================================================
no_code             the model reply contained no usable Python
policy_violation    the static policy rejected the code before it ran
syntax_error        the code does not parse
timeout             tests ran out of wall time or CPU time
tamper              test files changed, or the report could not be trusted
no_results          pytest exited without reporting any test (crash or early exit)
import_error        solution.py could not be imported or lacks a name
incomplete          fewer tests ran than the task defines
missing_exception   a test expected an exception that never came
unexpected_exception the code raised where it should have returned (or raised the wrong type)
wrong_output        an assertion on a returned value failed
==================  ==========================================================
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .policy import Violation
from .sandbox.results import RunResult, TestCaseResult
from .spec import Spec

ATTEMPT_CATEGORIES = (
    "no_code",
    "policy_violation",
    "syntax_error",
    "timeout",
    "tamper",
    "no_results",
    "import_error",
    "incomplete",
    "missing_exception",
    "unexpected_exception",
    "wrong_output",
)
_TEST_LEVEL = ("missing_exception", "unexpected_exception", "wrong_output")
_IMPORT_HINTS = ("ImportError", "ModuleNotFoundError", "cannot import name", "collection failure", "SyntaxError")


def classify_test(case: TestCaseResult) -> str:
    text = f"{case.message}\n{case.details}"
    if "DID NOT RAISE" in text:
        return "missing_exception"
    if case.outcome == "error" or any(h in case.message for h in _IMPORT_HINTS):
        if "SyntaxError" in text:
            return "syntax_error"
        return "import_error"
    first = case.message.split(":", 1)[0].strip()
    if first.startswith("AssertionError") or case.message.startswith("assert "):
        return "wrong_output"
    return "unexpected_exception"


def classify_run(
    result: RunResult | None,
    *,
    expected: int | None = None,
    violations: list[Violation] | None = None,
    no_code: bool = False,
) -> str | None:
    """Return the attempt-level category, or None if the run passed."""
    if no_code:
        return "no_code"
    if violations:
        return "syntax_error" if all(v.rule == "syntax" for v in violations) else "policy_violation"
    assert result is not None
    if result.status == "timeout":
        return "timeout"
    if result.status == "tamper":
        return "tamper"
    if result.status == "runner_error":
        return "no_results"
    if result.all_passed(expected):
        return None
    failures = result.failures()
    if not failures:
        return "incomplete"
    per_test = Counter(classify_test(f) for f in failures)
    for cat in ("syntax_error", "import_error"):
        if per_test.get(cat):
            return cat
    if expected is not None and result.passed + result.failed < expected:
        return "incomplete"
    # Most common test-level failure; ties broken by the order in _TEST_LEVEL.
    return max(_TEST_LEVEL, key=lambda c: (per_test.get(c, 0), -_TEST_LEVEL.index(c)))


@dataclass(frozen=True)
class FeedbackConfig:
    max_chars: int = 3500
    max_failures: int = 6
    context_lines: int = 3


_LINE_IN_SOLUTION = re.compile(r"solution\.py:(\d+)")


def _source_context(code: str, details: str, lines: int) -> str:
    matches = list(_LINE_IN_SOLUTION.finditer(details))
    if not matches:
        return ""
    target = int(matches[-1].group(1))  # the innermost frame
    src = code.splitlines()
    lo, hi = max(1, target - lines), min(len(src), target + lines)
    out = [f"{'>' if n == target else ' '} {n:3d} | {src[n - 1]}" for n in range(lo, hi + 1)]
    return "\n".join(out)


def _short(text: str, limit: int = 400) -> str:
    text = "\n".join(line for line in text.strip().splitlines() if line.strip())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def build_feedback(
    result: RunResult | None,
    code: str,
    spec: Spec,
    *,
    label: str = "Acceptance tests",
    violations: list[Violation] | None = None,
    config: FeedbackConfig | None = None,
) -> str:
    """Compact, structured failure report for the next prompt.

    Context management matters here: dumping all of pytest's output wastes the
    model's context and buries the signal. We keep the counts, the first few
    distinct failures with the assertion and the innermost source lines, and
    the text of the requirement each failing test belongs to.
    """
    cfg = config or FeedbackConfig()
    if violations:
        lines = ["The code was rejected before running:"] + [f"- {v}" for v in violations[:8]]
        lines.append("Use only the Python standard library modules needed for the task and plain functions.")
        return "\n".join(lines)
    if result is None:
        return "No Python code was found in your reply. Return the complete solution.py in one ```python block."
    if result.status == "timeout":
        return f"{label}: the run timed out ({result.note}). Look for infinite loops or very slow code."
    if result.status != "ok":
        return f"{label}: the run was not trusted ({result.note})."
    failures = result.failures()
    parts = [f"{label}: {result.summary()}."]
    shown_reqs: set[str] = set()
    seen_messages: set[str] = set()
    for case in failures:
        if len(seen_messages) >= cfg.max_failures:
            break
        key = case.message.splitlines()[0] if case.message else case.name
        if key in seen_messages:
            continue
        seen_messages.add(key)
        block = [f"FAILED {case.name} ({classify_test(case).replace('_', ' ')})", _short(case.message or case.details)]
        req = case.requirement_id
        if req and req not in shown_reqs and spec.requirement(req):
            shown_reqs.add(req)
            block.append(f"Requirement {req}: {spec.requirement(req).text}")
        context = _source_context(code, case.details, cfg.context_lines)
        if context:
            block.append("Your code around the failure:\n" + context)
        parts.append("\n".join(block))
    hidden = len(failures) - len(seen_messages)
    if hidden > 0:
        parts.append(f"(+{hidden} more failing tests with similar messages)")
    text = "\n\n".join(parts)
    if len(text) > cfg.max_chars:
        text = text[: cfg.max_chars - 20] + "\n...[truncated]"
    return text


def regressions(previous: RunResult | None, current: RunResult | None) -> list[str]:
    """Tests that passed in the previous attempt and do not pass now.

    A repair that breaks the code entirely (policy rejection, syntax error,
    timeout) regresses every test that used to pass.
    """
    if previous is None or previous.status != "ok":
        return []
    before = previous.passing_keys()
    if current is None or current.status != "ok":
        return sorted(before)
    return sorted(before - current.passing_keys())
