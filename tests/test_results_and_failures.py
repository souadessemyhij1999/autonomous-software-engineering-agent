import pytest
from conftest import ACCEPTANCE, BUGGY, GOOD

from tdd_agent.failures import FeedbackConfig, build_feedback, classify_run, classify_test, regressions
from tdd_agent.policy import Violation
from tdd_agent.sandbox.results import RunResult, TestCaseResult, parse_junit


def case(name="test_r1_x", outcome="failed", message="", details=""):
    return TestCaseResult("test_acceptance", name, outcome, message, details)


def run(*cases, status="ok", exit_code=1):
    return RunResult(status=status, exit_code=exit_code, duration_s=0.1, tests=list(cases))


@pytest.mark.parametrize(
    "message,outcome,expected",
    [
        ("Failed: DID NOT RAISE <class 'TypeError'>", "failed", "missing_exception"),
        ("AssertionError: assert 1 == 2", "failed", "wrong_output"),
        ("assert 1 == 2", "failed", "wrong_output"),
        ("ValueError: bad", "failed", "unexpected_exception"),
        ("TypeError: unsupported operand", "failed", "unexpected_exception"),
        ("collection failure", "error", "import_error"),
        ("ImportError: cannot import name 'f'", "failed", "import_error"),
    ],
)
def test_classify_test(message, outcome, expected):
    assert classify_test(case(outcome=outcome, message=message)) == expected


def test_syntax_error_during_collection():
    assert (
        classify_test(case(outcome="error", message="collection failure", details="E   SyntaxError: invalid"))
        == "syntax_error"
    )


def test_classify_run_priorities():
    assert classify_run(None, no_code=True) == "no_code"
    assert classify_run(None, violations=[Violation(1, "import", "x")]) == "policy_violation"
    assert classify_run(None, violations=[Violation(1, "syntax", "x")]) == "syntax_error"
    assert classify_run(run(status="timeout")) == "timeout"
    assert classify_run(run(status="tamper")) == "tamper"
    assert classify_run(run(status="runner_error")) == "import_error"
    passing = run(case(outcome="passed"), exit_code=0)
    assert classify_run(passing) is None
    assert classify_run(passing, expected=2) == "incomplete"
    assert classify_run(run(case(outcome="skipped"), exit_code=0)) == "incomplete"


def test_classify_run_picks_the_most_common_failure():
    r = run(
        case("test_r1_a", message="assert 1 == 2"),
        case("test_r2_b", message="Failed: DID NOT RAISE"),
        case("test_r2_c", message="Failed: DID NOT RAISE"),
    )
    assert classify_run(r) == "missing_exception"
    assert (
        classify_run(run(case(outcome="error", message="collection failure"), case(message="assert 0")))
        == "import_error"
    )


def test_parse_junit_from_a_real_run(sandbox):
    result = sandbox.run(BUGGY, {"test_acceptance.py": ACCEPTANCE})
    names = [t.name for t in result.tests]
    assert "test_r3_inside[3]" in names and all(t.file == "test_acceptance" for t in result.tests)


def test_parse_junit_edge_cases(tmp_path):
    assert parse_junit(tmp_path / "missing.xml") == []
    (tmp_path / "empty.xml").write_text("")
    assert parse_junit(tmp_path / "empty.xml") == []
    big = tmp_path / "big.xml"
    big.write_bytes(b"<a>" + b"x" * 2_100_000 + b"</a>")
    with pytest.raises(ValueError):
        parse_junit(big)
    skipped = tmp_path / "s.xml"
    skipped.write_text('<testsuite><testcase classname="m" name="t"><skipped message="why"/></testcase></testsuite>')
    (t,) = parse_junit(skipped)
    assert t.outcome == "skipped" and t.message == "why"


def test_feedback_names_the_requirement_and_shows_code(spec, sandbox):
    code = "def clamp(value, low, high):\n    if value < low:\n        return low\n    return 1 / 0\n"
    result = sandbox.run(code, {"test_acceptance.py": ACCEPTANCE})
    text = build_feedback(result, code, spec)
    assert text.startswith("Acceptance tests: 1 passed, 5 failed.")
    assert "Requirement R2: Values above `high` return `high`." in text
    assert ">   4 |     return 1 / 0" in text
    assert "more failing tests" in text


def test_feedback_for_special_cases(spec):
    assert "No Python code" in build_feedback(None, "", spec)
    assert "rejected before running" in build_feedback(
        None, "", spec, violations=[Violation(1, "import", "module 'os' is not allowed")]
    )
    assert "timed out" in build_feedback(run(status="timeout"), "", spec)
    assert "not trusted" in build_feedback(run(status="tamper"), "", spec)


def test_feedback_respects_the_character_budget(spec):
    cases = [case(f"test_r1_{i}", message=f"assert {i} == {'x' * 300}") for i in range(20)]
    text = build_feedback(run(*cases), "", spec, config=FeedbackConfig(max_chars=500))
    assert len(text) <= 500 and text.endswith("[truncated]")


def test_regressions():
    before = run(case("test_r1_a", "passed"), case("test_r1_b", "passed"), case("test_r1_c", "failed"))
    after = run(case("test_r1_a", "passed"), case("test_r1_b", "failed"), case("test_r1_c", "passed"))
    assert regressions(before, after) == ["test_acceptance::test_r1_b"]
    assert regressions(before, None) == ["test_acceptance::test_r1_a", "test_acceptance::test_r1_b"]
    assert regressions(before, run(status="timeout")) == ["test_acceptance::test_r1_a", "test_acceptance::test_r1_b"]
    assert regressions(None, after) == [] and regressions(run(status="timeout"), after) == []


def test_good_solution_has_no_category(sandbox):
    assert classify_run(sandbox.run(GOOD, {"test_acceptance.py": ACCEPTANCE}), expected=6) is None
