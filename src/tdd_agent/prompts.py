"""Every prompt in one place, versioned, so a benchmark run can record exactly what the model saw."""

from __future__ import annotations

import json

from .spec import Spec

PROMPT_VERSION = "2026-12-a"

CODE_RULES = """\
Rules for solution.py:
- Implement exactly the interface below with the same names and parameters.
- Use only the Python standard library (math, re, json, csv, datetime, decimal, collections, itertools, ...).
  Do not use os, sys, subprocess, socket, pathlib, io, open(), eval(), exec() or getattr().
- No input(), no printing, no network or file access, no top-level code besides imports and definitions.
- Return the complete file in one ```python block. Do not write tests."""

SINGLE_AGENT_SYSTEM = """\
You are a careful Python engineer working alone. For each request you interpret the
requirements, think through the edge cases, write the code and, when tests fail,
analyse the failures and fix the code. Follow the specification literally; it is
the contract the hidden acceptance tests check."""

PLANNER_SYSTEM = """\
You are the planning agent in a small software team. You do not write code. You read a
specification and produce an implementation plan that a separate coding agent will follow."""

TEST_DESIGNER_SYSTEM = """\
You are a software test engineer. You write deterministic pytest tests from a specification.
You never change the requirements and you never guess behaviour the specification does not state."""

CODER_SYSTEM = """\
You are the coding agent in a small software team. A planner gives you a plan and a test
engineer gives you tests. You write solution.py so that it satisfies the specification.
When you receive failure reports, fix the root cause instead of special-casing a test."""


def spec_block(spec: Spec) -> str:
    """The spec as the model sees it. Built only from spec.md, never from the acceptance tests."""
    return spec.raw.strip()


def single_agent_prompt(spec: Spec) -> str:
    return f"""Implement solution.py for this specification.

{spec_block(spec)}

{CODE_RULES}"""


def repair_prompt(spec: Spec, previous_code: str, feedback: str, attempt: int, max_attempts: int) -> str:
    return f"""Your previous solution.py failed. This is attempt {attempt} of {max_attempts}.

Specification:
{spec_block(spec)}

Previous solution.py:
```python
{previous_code.rstrip()}
```

Failure report:
{feedback}

First explain in two or three sentences which requirement the code breaks and why.
Then return the corrected complete solution.py. Keep what already works.

{CODE_RULES}"""


def planner_prompt(spec: Spec) -> str:
    return f"""Read this specification and plan the implementation.

{spec_block(spec)}

Reply with one JSON object with these keys:
- "functions": list of function names to implement
- "data_structures": list of short strings
- "edge_cases": list of short strings, one per boundary or error case, each naming its requirement id
- "approach": two or three sentences on how to implement it

Only use facts stated in the specification."""


def test_designer_prompt(spec: Spec, existing_test_names: list[str]) -> str:
    names = ", ".join(existing_test_names) or "none"
    return f"""Analyse the following software requirements.

Your tasks:
1. Identify expected functionality.
2. Identify boundary conditions.
3. Identify invalid inputs.
4. Generate pytest test cases.
5. Use deterministic assertions.
6. Do not modify the original requirements.
7. Avoid assumptions not supported by the specification.

Rules for the test file:
- Import the code under test with `from solution import ...` and nothing else from the project.
- Allowed imports: pytest, math, datetime, decimal and other standard library modules for building inputs.
- Name each test `test_r<N>_<what>` after the requirement it checks, e.g. test_r2_boundary_at_forty.
- Only assert values you can derive with certainty from the requirements. Skip anything ambiguous.
- Tests that already exist (do not repeat): {names}
- Return the test file in one ```python block, then one line per test explaining it.

REQUIREMENTS:
{spec_block(spec)}"""


def coder_prompt(spec: Spec, plan: dict | None, test_source: str) -> str:
    plan_text = json.dumps(plan, indent=2) if plan else "(no plan available, work from the specification)"
    return f"""Implement solution.py.

Specification:
{spec_block(spec)}

Implementation plan from the planner:
{plan_text}

Tests from the test engineer (your code should pass them, but the specification wins if they disagree):
```python
{test_source.rstrip()}
```

{CODE_RULES}"""


def coder_repair_prompt(
    spec: Spec, plan: dict | None, previous_code: str, feedback: str, attempt: int, max_attempts: int
) -> str:
    plan_text = json.dumps(plan, indent=2) if plan else "(no plan)"
    return f"""Your previous solution.py failed. This is attempt {attempt} of {max_attempts}.

Specification:
{spec_block(spec)}

Plan:
{plan_text}

Previous solution.py:
```python
{previous_code.rstrip()}
```

Failure analysis:
{feedback}

Fix the root cause. If one of the test engineer's tests contradicts the specification,
follow the specification and say so in one sentence. Return the complete corrected solution.py.

{CODE_RULES}"""
