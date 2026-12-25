from __future__ import annotations

import json
import textwrap
from pathlib import Path

import pytest

from tdd_agent.llm.base import Backend, BackendError, CallContext, LLMResponse, Message
from tdd_agent.sandbox import LocalSandbox
from tdd_agent.spec import parse_spec

REPO = Path(__file__).resolve().parents[1]

SPEC = textwrap.dedent("""\
    # Clamp

    Keep a value inside a range.

    ## Interface

    ```python
    def clamp(value, low, high) -> int: ...
    ```

    ## Requirements

    - **R1** Values below `low` return `low`.
    - **R2** Values above `high` return `high`.
    - **R3** Values inside the range are returned unchanged.
    - **R4** `low > high` raises `ValueError`.

    ## Examples

    | call | result |
    |---|---|
    | `clamp(5, 0, 10)` | `5` |
    | `clamp(-1, 0, 10)` | `0` |
    | `clamp(1, 5, 2)` | raises `ValueError` |
    """)

ACCEPTANCE = textwrap.dedent("""\
    import pytest
    from solution import clamp


    def test_r1_below():
        assert clamp(-5, 0, 10) == 0


    def test_r2_above():
        assert clamp(50, 0, 10) == 10


    @pytest.mark.parametrize("v", [0, 3, 10])
    def test_r3_inside(v):
        assert clamp(v, 0, 10) == v


    def test_r4_bad_range():
        with pytest.raises(ValueError):
            clamp(1, 5, 2)
    """)

GOOD = textwrap.dedent("""\
    def clamp(value, low, high):
        if low > high:
            raise ValueError("low > high")
        return max(low, min(high, value))
    """)

BUGGY = textwrap.dedent("""\
    def clamp(value, low, high):
        return max(low, min(high, value))
    """)


@pytest.fixture
def spec():
    return parse_spec(SPEC)


@pytest.fixture(scope="session")
def sandbox():
    return LocalSandbox(timeout_s=20)


@pytest.fixture
def mini_benchmark(tmp_path: Path) -> Path:
    """A one-task benchmark folder with a reference and a scripted mock."""
    root = tmp_path / "benchmark"
    task = root / "tasks" / "clamp"
    task.mkdir(parents=True)
    (task / "spec.md").write_text(SPEC)
    (task / "acceptance_test.py").write_text(ACCEPTANCE)
    (task / "task.json").write_text(json.dumps({"id": "clamp", "category": "numerical", "difficulty": "easy"}))
    (root / "reference").mkdir()
    (root / "reference" / "clamp.py").write_text(GOOD)
    mock = root / "mock" / "clamp"
    mock.mkdir(parents=True)
    (mock / "code_1.py").write_text(BUGGY)
    (mock / "code_2.py").write_text(GOOD)
    return root


class ScriptedBackend(Backend):
    """Returns queued replies per purpose and records every call."""

    name = "scripted-test"

    def __init__(
        self,
        code=(),
        plan='{"functions": ["clamp"], "edge_cases": ["R4: low > high"], "approach": "x"}',
        tests="no tests",
        fail_on: str | None = None,
    ):
        super().__init__(model="fake")
        self.code = list(code)
        self.plan = plan
        self.tests = tests
        self.fail_on = fail_on
        self.calls: list[tuple[str, list[Message]]] = []

    def complete(self, messages, ctx: CallContext, *, json_mode=False):
        self.calls.append((ctx.purpose, messages))
        if self.fail_on == ctx.purpose:
            raise BackendError("model went away")
        if ctx.purpose == "plan":
            text = self.plan
        elif ctx.purpose == "tests":
            text = self.tests
        else:
            text = self.code[min(ctx.attempt, len(self.code) - 1)] if self.code else ""
        return LLMResponse(text=text, prompt_tokens=100, completion_tokens=20, latency_s=0.01, model="fake")


@pytest.fixture
def scripted():
    return ScriptedBackend


def fenced(code: str) -> str:
    return f"Here you go:\n```python\n{code}```\nDone."
