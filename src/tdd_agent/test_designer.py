"""The Test Designer: turns a spec into supplemental pytest tests.

Two sources, kept apart on purpose:

* **Example tests** are generated deterministically from the spec's examples
  table. They are always correct as long as the spec is, and they cost nothing.
* **Model tests** are written by an LLM to probe boundaries and invalid input.
  They are useful but can be wrong, so they are syntax-checked, policy-checked
  and stripped of anything that is not a test before they are allowed to run.

Neither kind ever replaces the independent acceptance tests. Those live outside
the agent's workspace and are the only thing that decides pass or fail.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from .llm.base import Backend, BackendError, CallContext, LLMResponse, Message
from .llm.extract import extract_code
from .policy import check_code
from .prompts import TEST_DESIGNER_SYSTEM, test_designer_prompt
from .spec import Spec


@dataclass
class TestSuite:
    __test__ = False

    example_source: str
    model_source: str = ""
    model_test_names: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    explanation: str = ""
    response: LLMResponse | None = None

    @property
    def example_test_names(self) -> list[str]:
        return _test_names(self.example_source)

    def files(self) -> dict[str, str]:
        files = {"test_examples.py": self.example_source}
        if self.model_source:
            files["test_generated.py"] = self.model_source
        return files

    def combined_source(self) -> str:
        return self.example_source + ("\n\n" + self.model_source if self.model_source else "")


def _test_names(source: str) -> list[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    return [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]


def example_tests(spec: Spec) -> str:
    """Deterministic tests, one per row of the spec's examples table."""
    header = [*spec.imports]
    if any(e.raises for e in spec.examples):
        header.insert(0, "import pytest")
    header.append(f"from solution import {', '.join(spec.functions)}")
    lines = ['"""Generated from the examples table in spec.md."""', *header, ""]
    for i, ex in enumerate(spec.examples, start=1):
        lines.append("")
        lines.append(f"def test_example_{i}():")
        if ex.raises:
            lines.append(f"    with pytest.raises({ex.raises}):")
            lines.append(f"        {ex.call}")
        else:
            lines.append(f"    assert {ex.call} == {ex.expected}")
    if not spec.examples:
        lines += ["", "def test_interface_exists():", f"    assert callable({spec.functions[0]})"]
    return "\n".join(lines) + "\n"


def sanitize_model_tests(source: str, spec: Spec, taken: set[str]) -> tuple[str, list[str], list[str]]:
    """Keep only imports and test functions; drop anything unsafe, duplicated or broken.

    Returns (clean_source, kept_test_names, rejection_reasons).
    """
    rejected: list[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return "", [], [f"generated tests do not parse: {exc.msg}"]
    keep: list[ast.stmt] = []
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            keep.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
            if node.name in taken or node.name in names:
                rejected.append(f"{node.name}: duplicate name")
                continue
            if node.args.args and not _uses_parametrize(node):
                rejected.append(f"{node.name}: takes fixtures that do not exist here")
                continue
            single = ast.Module(body=[node], type_ignores=[])
            problems = [v for v in check_code(ast.unparse(single), kind="test") if v.rule != "syntax"]
            if problems:
                rejected.append(f"{node.name}: {problems[0].detail}")
                continue
            keep.append(node)
            names.append(node.name)
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) and t.id.isupper() for t in node.targets):
            keep.append(node)  # module-level constants such as CASES = [...]
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue  # docstring
        else:
            rejected.append(f"line {getattr(node, 'lineno', '?')}: dropped non-test statement")
    imports_ok = [
        v
        for v in check_code(
            ast.unparse(
                ast.Module(body=[n for n in keep if isinstance(n, (ast.Import, ast.ImportFrom))], type_ignores=[])
            ),
            kind="test",
        )
    ]
    if imports_ok:
        return "", [], [f"generated tests rejected: {imports_ok[0].detail}"]
    if not names:
        return "", [], rejected or ["no test functions in the reply"]
    module = ast.Module(body=keep, type_ignores=[])
    text = '"""Supplemental tests written by the Test Designer model."""\n' + ast.unparse(module) + "\n"
    if "from solution import" not in text:
        text = f"from solution import {', '.join(spec.functions)}\n" + text
    return text, names, rejected


def _uses_parametrize(node: ast.FunctionDef) -> bool:
    return any("parametrize" in ast.unparse(d) for d in node.decorator_list)


def design_tests(spec: Spec, backend: Backend | None = None, task_id: str = "") -> TestSuite:
    """Build the supplemental suite. Without a backend only example tests are produced."""
    suite = TestSuite(example_source=example_tests(spec))
    if backend is None:
        return suite
    messages = [
        Message("system", TEST_DESIGNER_SYSTEM),
        Message("user", test_designer_prompt(spec, suite.example_test_names)),
    ]
    try:
        response = backend.complete(messages, CallContext("tests", task_id=task_id, extra={"spec": spec}))
    except BackendError as exc:
        suite.rejected.append(f"model unavailable: {exc}")
        return suite
    suite.response = response
    code = extract_code(response.text)
    if code is None:
        suite.explanation = "The model returned no tests."
        return suite
    clean, names, rejected = sanitize_model_tests(code, spec, set(suite.example_test_names))
    suite.model_source, suite.model_test_names, suite.rejected = clean, names, rejected
    after = response.text.split("```")[-1].strip()
    suite.explanation = after[:1500]
    return suite
