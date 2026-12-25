import pytest

from tdd_agent.policy import check_code
from tdd_agent.tasks import load_tasks
from tdd_agent.test_designer import design_tests, example_tests, sanitize_model_tests

from conftest import BUGGY, GOOD, ScriptedBackend, fenced

MODEL_TESTS = """\
import pytest
from solution import clamp

CASES = [(11, 10), (100, 10)]


def test_r2_far_above():
    assert clamp(100, 0, 10) == 10


@pytest.mark.parametrize("v,out", CASES)
def test_r2_param(v, out):
    assert clamp(v, 0, 10) == out


def test_r4_equal_bounds_ok():
    assert clamp(3, 3, 3) == 3
"""


def test_example_tests_are_valid_and_policy_clean(spec):
    source = example_tests(spec)
    assert source.count("def test_example_") == 3
    assert "with pytest.raises(ValueError):" in source and "assert clamp(5, 0, 10) == 5" in source
    assert check_code(source, kind="test") == []


def test_example_tests_catch_the_buggy_version(spec, sandbox):
    files = {"test_examples.py": example_tests(spec)}
    assert sandbox.run(GOOD, files).all_passed()
    assert not sandbox.run(BUGGY, files).all_passed()


def test_example_tests_without_examples(spec):
    from dataclasses import replace

    source = example_tests(replace(spec, examples=()))
    assert "def test_interface_exists" in source


def test_example_tests_for_every_benchmark_task_parse():
    for task in load_tasks():
        compile(example_tests(task.spec), task.id, "exec")


def test_sanitize_keeps_tests_imports_and_constants(spec):
    clean, names, rejected = sanitize_model_tests(MODEL_TESTS, spec, set())
    assert names == ["test_r2_far_above", "test_r2_param", "test_r4_equal_bounds_ok"]
    assert rejected == [] and "CASES = " in clean


@pytest.mark.parametrize(
    "source,reason",
    [
        ("import os\nfrom solution import clamp\n\ndef test_a():\n    assert os.getcwd()\n", "not allowed"),
        ("from solution import clamp\n\ndef test_a():\n    open('x')\n", "open"),
        ("from solution import clamp\n\ndef test_a(tmp_path):\n    assert tmp_path\n", "fixtures"),
        (
            "from solution import clamp\n\ndef helper():\n    return 1\n\ndef test_a():\n    assert clamp(1, 0, 2) == 1\n",
            "non-test",
        ),
        ("def test_a(:\n", "do not parse"),
        ("from solution import clamp\n", "no test functions"),
    ],
)
def test_sanitize_rejects_unsafe_or_broken_tests(spec, source, reason):
    _, _, rejected = sanitize_model_tests(source, spec, set())
    assert any(reason in r for r in rejected), rejected


def test_sanitize_drops_duplicate_names(spec):
    source = "from solution import clamp\n\ndef test_example_1():\n    pass\n\ndef test_new():\n    assert clamp(1, 0, 2) == 1\n"
    _, names, rejected = sanitize_model_tests(source, spec, {"test_example_1"})
    assert names == ["test_new"] and "duplicate" in rejected[0]


def test_sanitize_adds_missing_solution_import(spec):
    clean, names, _ = sanitize_model_tests("def test_a():\n    assert clamp(1, 0, 2) == 1\n", spec, set())
    assert names == ["test_a"] and "from solution import clamp" in clean


def test_design_tests_with_a_model(spec, sandbox):
    backend = ScriptedBackend(tests=fenced(MODEL_TESTS) + "\ntest_r2_far_above checks a value far above the range.")
    suite = design_tests(spec, backend, "clamp")
    assert suite.model_test_names == ["test_r2_far_above", "test_r2_param", "test_r4_equal_bounds_ok"]
    assert "far above" in suite.explanation
    assert set(suite.files()) == {"test_examples.py", "test_generated.py"}
    assert sandbox.run(GOOD, suite.files()).all_passed()
    purpose, messages = backend.calls[0]
    assert purpose == "tests" and "test_example_1" in messages[1].content


def test_design_tests_without_model_or_with_failures(spec):
    assert design_tests(spec).model_source == ""
    assert (
        design_tests(spec, ScriptedBackend(tests="I would rather not.")).explanation == "The model returned no tests."
    )
    failing = design_tests(spec, ScriptedBackend(fail_on="tests"))
    assert failing.model_source == "" and "unavailable" in failing.rejected[0]
