"""Deliberately broken versions of the reference solutions, for grading test suites.

Each mutant changes exactly one thing: a comparison operator, an arithmetic
operator, a constant, a boolean operator, a ``not``, or a ``raise`` that is
replaced by ``pass``. A good test suite should fail on (kill) most of them.
Some mutants are equivalent to the original, so even a perfect suite stays
below 100 %; the score is most useful for comparing suites on the same mutants.
"""

from __future__ import annotations

import ast
import copy
import json
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

from .llm.base import Backend
from .sandbox.base import Sandbox
from .tasks import Task
from .test_designer import design_tests

_CMP_SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
_BIN_SWAP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}


@dataclass(frozen=True)
class Mutant:
    task_id: str
    index: int
    line: int
    description: str
    source: str


def _sites(tree: ast.AST) -> Iterator[tuple[int, str]]:
    """Yield (node position in ast.walk order, operator kind) for every mutable spot."""
    for pos, node in enumerate(ast.walk(tree)):
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                if type(op) in _CMP_SWAP:
                    yield pos, f"cmp:{i}"
        elif isinstance(node, ast.BinOp) and type(node.op) in _BIN_SWAP:
            yield pos, "bin"
        elif isinstance(node, ast.BoolOp):
            yield pos, "bool"
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            yield pos, "not"
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float) and not isinstance(node.value, bool):
            yield pos, "const"
        elif isinstance(node, ast.Raise):
            yield pos, "raise"


class _Apply(ast.NodeTransformer):
    def __init__(self, target: int, kind: str):
        self.target, self.kind = target, kind
        self.description = ""
        self.positions = {}

    def mutate(self, tree: ast.AST) -> ast.AST:
        self.positions = {id(n): p for p, n in enumerate(ast.walk(tree))}
        return self.visit(tree)

    def generic_visit(self, node):
        if self.positions.get(id(node)) != self.target:
            return super().generic_visit(node)
        line = getattr(node, "lineno", 0)
        if self.kind.startswith("cmp:"):
            i = int(self.kind.split(":")[1])
            old = type(node.ops[i])
            node.ops[i] = _CMP_SWAP[old]()
            self.description = f"line {line}: {old.__name__} -> {type(node.ops[i]).__name__}"
        elif self.kind == "bin":
            old = type(node.op)
            node.op = _BIN_SWAP[old]()
            self.description = f"line {line}: {old.__name__} -> {type(node.op).__name__}"
        elif self.kind == "bool":
            old = type(node.op)
            node.op = ast.Or() if old is ast.And else ast.And()
            self.description = f"line {line}: {old.__name__} -> {type(node.op).__name__}"
        elif self.kind == "not":
            self.description = f"line {line}: removed 'not'"
            return node.operand
        elif self.kind == "const":
            old = node.value
            node.value = old + 1
            self.description = f"line {line}: constant {old!r} -> {node.value!r}"
        elif self.kind == "raise":
            self.description = f"line {line}: raise replaced by pass"
            return ast.copy_location(ast.Pass(), node)
        return node


def make_mutants(task_id: str, source: str, limit: int = 40) -> list[Mutant]:
    """Every single-change mutant of ``source`` (deterministically thinned to ``limit``)."""
    tree = ast.parse(source)
    sites = list(_sites(tree))
    if len(sites) > limit:
        step = len(sites) / limit
        sites = [sites[int(i * step)] for i in range(limit)]
    mutants = []
    seen = {ast.unparse(tree)}
    for pos, kind in sites:
        changer = _Apply(pos, kind)
        mutated = changer.mutate(copy.deepcopy(tree))
        ast.fix_missing_locations(mutated)
        text = ast.unparse(mutated)
        if text in seen:
            continue
        seen.add(text)
        line = int(changer.description.split(":")[0].split()[1]) if changer.description else 0
        mutants.append(Mutant(task_id, len(mutants), line, changer.description, text + "\n"))
    return mutants


@dataclass
class SuiteScore:
    task_id: str
    suite: str
    tests: int
    valid: bool  # passes on the reference
    killed: int
    mutants: int

    @property
    def kill_rate(self) -> float:
        return round(100.0 * self.killed / self.mutants, 1) if self.mutants else 0.0


def score_suite(
    task: Task, suite_name: str, files: dict[str, str], mutants: list[Mutant], sandbox: Sandbox
) -> SuiteScore:
    reference = task.reference_path().read_text(encoding="utf-8")
    base = sandbox.run(reference, files)
    killed = 0
    for mutant in mutants:
        if not sandbox.run(mutant.source, files).all_passed():
            killed += 1
    return SuiteScore(task.id, suite_name, base.passed + base.failed, base.all_passed(), killed, len(mutants))


def evaluate_test_designer(
    tasks: list[Task],
    sandbox: Sandbox,
    backend: Backend | None = None,
    limit: int = 40,
    out_path: str | Path | None = None,
    on_task=None,
) -> dict:
    """Kill rates of the spec-example tests, the model's tests (if a backend is given) and the acceptance tests."""
    rows: list[dict] = []
    for task in tasks:
        reference = task.reference_path().read_text(encoding="utf-8")
        mutants = make_mutants(task.id, reference, limit)
        suite = design_tests(task.spec, backend, task.id)
        suites = {"spec examples": {"test_examples.py": suite.example_source}}
        if suite.model_source:
            suites["model tests"] = {"test_generated.py": suite.model_source}
            suites["examples + model"] = suite.files()
        suites["acceptance"] = {"test_acceptance.py": task.acceptance_source()}
        for name, files in suites.items():
            score = score_suite(task, name, files, mutants, sandbox)
            rows.append(
                asdict(score)
                | {"kill_rate": score.kill_rate, "rejected": len(suite.rejected) if name == "model tests" else 0}
            )
        if on_task:
            on_task(task.id, [r for r in rows if r["task_id"] == task.id])
    totals: dict[str, dict] = {}
    for r in rows:
        t = totals.setdefault(r["suite"], {"killed": 0, "mutants": 0, "tests": 0, "valid_suites": 0, "suites": 0})
        t["killed"] += r["killed"]
        t["mutants"] += r["mutants"]
        t["tests"] += r["tests"]
        t["valid_suites"] += int(r["valid"])
        t["suites"] += 1
    for t in totals.values():
        t["kill_rate"] = round(100.0 * t["killed"] / t["mutants"], 1) if t["mutants"] else 0.0
    result = {
        "model": backend.describe() if backend else None,
        "mutants_per_task_limit": limit,
        "rows": rows,
        "totals": totals,
    }
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result
