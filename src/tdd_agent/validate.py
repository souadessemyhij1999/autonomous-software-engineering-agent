"""Checks that keep the benchmark itself trustworthy.

A coding benchmark is only as good as its tasks. For every task we check that:

1. the spec parses and its examples call declared functions,
2. every acceptance test is named after a requirement (``test_r3_...``) that exists,
3. every requirement is covered by at least one acceptance test,
4. the hidden reference passes all acceptance tests,
5. the reference also passes the tests generated from the spec's examples
   (so the visible examples never contradict the hidden tests).
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from .sandbox.base import Sandbox
from .sandbox.local import LocalSandbox
from .tasks import Task
from .test_designer import example_tests

_TEST_REQ = re.compile(r"^test_(r\d+)_", re.I)


@dataclass
class TaskCheck:
    task_id: str
    acceptance_tests: int = 0
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def traced_requirements(acceptance_source: str) -> tuple[set[str], list[str]]:
    """Return (requirement ids referenced by test names, names of untraced tests)."""
    tree = ast.parse(acceptance_source)
    reqs: set[str] = set()
    untraced: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
            ids = [m.upper() for m in re.findall(r"(?<=_)(r\d+)(?=_)", node.name, re.I)]
            if not _TEST_REQ.match(node.name):
                untraced.append(node.name)
            reqs.update(ids)
    return reqs, untraced


def check_task(task: Task, sandbox: Sandbox | None = None) -> TaskCheck:
    sandbox = sandbox or LocalSandbox()
    check = TaskCheck(task.id)
    source = task.acceptance_source()
    declared = {r.id for r in task.spec.requirements}
    traced, untraced = traced_requirements(source)
    for name in untraced:
        check.problems.append(f"acceptance test {name} is not named after a requirement")
    for req in sorted(traced - declared):
        check.problems.append(f"tests reference {req}, which the spec does not define")
    for req in sorted(declared - traced, key=lambda r: int(r[1:])):
        check.problems.append(f"requirement {req} has no acceptance test")
    ref_path = task.reference_path()
    if not ref_path.exists():
        check.problems.append("no reference solution")
        return check
    reference = ref_path.read_text(encoding="utf-8")
    result = sandbox.run(reference, {"test_acceptance.py": source})
    check.acceptance_tests = result.passed + result.failed
    if not result.all_passed():
        check.problems.append(f"reference fails its acceptance tests ({result.summary()})")
    examples = sandbox.run(reference, {"test_examples.py": example_tests(task.spec)})
    if not examples.all_passed():
        names = ", ".join(t.name for t in examples.failures()[:3])
        check.problems.append(f"spec examples disagree with the reference ({examples.summary()}: {names})")
    return check
