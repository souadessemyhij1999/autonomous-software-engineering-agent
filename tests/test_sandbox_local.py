import os

import pytest

from tdd_agent.sandbox import LocalSandbox, make_sandbox
from tdd_agent.sandbox.base import GUARD_CONFTEST
from tdd_agent.sandbox.local import _clean_env

from conftest import ACCEPTANCE, BUGGY, GOOD

TESTS = {"test_acceptance.py": ACCEPTANCE}


def test_good_solution_passes_every_test(sandbox):
    result = sandbox.run(GOOD, TESTS)
    assert result.status == "ok" and result.exit_code == 0
    assert (result.passed, result.failed) == (6, 0)
    assert result.all_passed(expected=6)
    assert not result.all_passed(expected=7)  # fewer tests than the task defines is not a pass


def test_buggy_solution_reports_the_failing_test(sandbox):
    result = sandbox.run(BUGGY, TESTS)
    assert (result.passed, result.failed) == (5, 1)
    (failure,) = result.failures()
    assert failure.name == "test_r4_bad_range" and failure.requirement_id == "R4"
    assert "DID NOT RAISE" in failure.message
    assert result.summary() == "5 passed, 1 failed"


def test_import_error_is_a_collection_error(sandbox):
    result = sandbox.run("def something_else():\n    pass\n", TESTS)
    assert result.status == "ok" and result.failed == 1 and result.passed == 0
    assert result.failures()[0].outcome == "error"


def test_infinite_loop_times_out_and_kills_the_process_group():
    result = LocalSandbox(timeout_s=2).run("while True:\n    pass\n", TESTS)
    assert result.status == "timeout"
    assert result.duration_s < 10


def test_network_is_blocked_inside_the_sandbox(sandbox):
    code = "import socket\nsocket.create_connection(('example.com', 80), timeout=2)\n" + GOOD
    result = sandbox.run(code, TESTS)
    assert not result.all_passed()
    assert "network access is disabled" in result.failures()[0].details


def test_tampering_with_tests_is_detected(sandbox):
    code = GOOD + "\nimport pathlib\npathlib.Path('test_acceptance.py').write_text('def test_x():\\n    pass\\n')\n"
    result = sandbox.run(code, TESTS)
    assert result.status == "tamper"
    assert "test_acceptance.py" in result.note
    assert not result.all_passed()


@pytest.mark.skipif(os.name != "posix", reason="resource limits are POSIX only")
def test_memory_limit_stops_huge_allocations(sandbox):
    code = "BIG = bytearray(4 * 1024 ** 3)\n" + GOOD
    result = sandbox.run(code, TESTS)
    assert not result.all_passed()


def test_environment_has_no_secrets(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    env = _clean_env(tmp_path)
    assert "ANTHROPIC_API_KEY" not in env and env["HOME"] == str(tmp_path)


def test_secret_env_vars_are_invisible_to_solutions(monkeypatch, sandbox):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    tests = {"test_env.py": "import os\n\ndef test_no_key():\n    assert 'ANTHROPIC_API_KEY' not in os.environ\n"}
    assert sandbox.run(GOOD, tests).all_passed()


@pytest.mark.parametrize("name", ["../evil.py", "conftest.py", "test_x.txt", "sub/test_a.py"])
def test_bad_test_file_names_are_refused(sandbox, name):
    with pytest.raises(ValueError):
        sandbox.run(GOOD, {name: "x = 1"})


def test_guard_conftest_is_valid_python():
    compile(GUARD_CONFTEST, "conftest.py", "exec")


def test_make_sandbox():
    assert make_sandbox("local").name == "local"
    assert make_sandbox("docker", 12).timeout_s == 12
    with pytest.raises(ValueError):
        make_sandbox("vm")
