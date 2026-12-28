import pytest

from tdd_agent.engine import Engine
from tdd_agent.graph import END, Graph, GraphError
from tdd_agent.workflows import WORKFLOWS, get_workflows

from conftest import ACCEPTANCE, BUGGY, GOOD, ScriptedBackend, fenced

A, B, C = WORKFLOWS["A"], WORKFLOWS["B"], WORKFLOWS["C"]
NOT_RAISING_TESTS = fenced("from solution import clamp\n\ndef test_r3_middle():\n    assert clamp(4, 0, 10) == 4\n")


def solve(backend, sandbox, spec, workflow, expected=6, events=None):
    handler = (lambda kind, data: events.append((kind, data))) if events is not None else None
    return Engine(backend, sandbox, on_event=handler).solve(spec, "clamp", ACCEPTANCE, workflow, expected)


def test_single_pass_reports_failure_without_repair(spec, sandbox):
    backend = ScriptedBackend(code=[fenced(BUGGY), fenced(GOOD)])
    result = solve(backend, sandbox, spec, A)
    assert not result.success and len(result.attempts) == 1
    assert result.final_category == "missing_exception" and not result.first_attempt_success
    assert result.path == ["generate", "check", "execute", "analyse"]


def test_repair_loop_fixes_the_bug_and_sends_feedback(spec, sandbox):
    backend = ScriptedBackend(code=[fenced(BUGGY), fenced(GOOD)])
    result = solve(backend, sandbox, spec, B)
    assert result.success and len(result.attempts) == 2
    assert [a.category for a in result.attempts] == ["missing_exception", None]
    repair_prompt = backend.calls[1][1][1].content
    assert "Requirement R4" in repair_prompt and "attempt 2 of 4" in repair_prompt
    assert BUGGY.strip() in repair_prompt
    assert result.prompt_tokens == 200 and result.completion_tokens == 40 and result.llm_calls == 2


def test_retry_limit_is_respected(spec, sandbox):
    backend = ScriptedBackend(code=[fenced(BUGGY)])
    result = solve(backend, sandbox, spec, B)
    assert not result.success and len(result.attempts) == B.max_attempts == 4
    custom = get_workflows("B", max_repairs=1)[0]
    assert len(solve(backend, sandbox, spec, custom).attempts) == 2


def test_specialised_workflow_plans_designs_tests_and_codes(spec, sandbox):
    backend = ScriptedBackend(code=[fenced(GOOD)], tests=NOT_RAISING_TESTS)
    events = []
    result = solve(backend, sandbox, spec, C, events=events)
    assert result.success and result.first_attempt_success
    assert result.path[:2] == ["plan", "design_tests"]
    assert result.plan["functions"] == ["clamp"] and result.generated_tests == 1
    assert [p for p, _ in backend.calls] == ["plan", "tests", "code"]
    coder_prompt = backend.calls[2][1][1].content
    assert "R4: low > high" in coder_prompt and "def test_r3_middle" in coder_prompt
    assert {k for k, _ in events} >= {"node", "plan", "tests", "code", "result", "analysis"}
    assert result.attempts[0].supplemental.passed == 4  # 3 example tests + 1 generated


def test_policy_violation_counts_as_an_attempt_and_is_explained(spec, sandbox):
    evil = fenced("import os\n" + GOOD)
    backend = ScriptedBackend(code=[evil, fenced(GOOD)])
    result = solve(backend, sandbox, spec, B)
    first = result.attempts[0]
    assert first.category == "policy_violation" and first.acceptance is None
    assert "module 'os' is not allowed" in first.feedback
    assert result.success and len(result.attempts) == 2


def test_reply_without_code(spec, sandbox):
    backend = ScriptedBackend(code=["I cannot do that.", fenced(GOOD)])
    result = solve(backend, sandbox, spec, B)
    assert result.attempts[0].category == "no_code" and "No Python code" in result.attempts[0].feedback
    assert result.success


def test_regression_is_recorded(spec, sandbox):
    worse = "def clamp(value, low, high):\n    if low > high:\n        raise ValueError\n    return value\n"
    almost = "def clamp(value, low, high):\n    return max(low, min(high, value))\n"
    backend = ScriptedBackend(code=[fenced(almost), fenced(worse), fenced(GOOD)])
    result = solve(backend, sandbox, spec, B)
    assert result.attempts[1].regressions == ["test_acceptance::test_r1_below", "test_acceptance::test_r2_above"]
    assert result.success


def test_backend_error_ends_the_run_cleanly(spec, sandbox):
    result = solve(ScriptedBackend(fail_on="code"), sandbox, spec, B)
    assert not result.success and result.error == "model went away" and result.final_category == "model_error"
    planless = solve(ScriptedBackend(fail_on="plan"), sandbox, spec, C)
    assert planless.final_category == "model_error" and planless.path == ["plan"]


def test_invalid_plan_json_is_tolerated(spec, sandbox):
    result = solve(ScriptedBackend(code=[fenced(GOOD)], plan="no json here"), sandbox, spec, C)
    assert result.plan is None and result.success


def test_heldout_mode_never_shows_acceptance_failures(spec, sandbox):
    # Passes the spec examples but fails a hidden acceptance test (R2).
    sneaky = "def clamp(value, low, high):\n    if low > high:\n        raise ValueError\n    return max(low, value)\n"
    backend = ScriptedBackend(code=[fenced(sneaky), fenced(GOOD)])
    result = solve(backend, sandbox, spec, B.with_feedback("heldout"))
    assert len(result.attempts) == 1 and not result.success  # it stops: its own checks pass
    assert "Acceptance" not in result.attempts[0].feedback
    assert result.attempts[0].supplemental.passed == 3


def test_heldout_repairs_from_example_failures_only(spec, sandbox):
    backend = ScriptedBackend(code=[fenced(BUGGY), fenced(GOOD)])
    result = solve(backend, sandbox, spec, B.with_feedback("heldout"))
    assert result.success and len(result.attempts) == 2
    feedback = result.attempts[0].feedback
    assert feedback.startswith("Specification example tests") and "Acceptance" not in feedback


def test_to_dict_can_drop_code(spec, sandbox):
    result = solve(ScriptedBackend(code=[fenced(GOOD)]), sandbox, spec, C)
    full, slim = result.to_dict(), result.to_dict(include_code=False)
    assert "code" in full["attempts"][0] and "code" not in slim["attempts"][0] and "test_files" not in slim
    assert full["final_category"] is None and full["first_attempt_success"] is True


def test_graph_guards():
    g = Graph(start="a").add("a", lambda s: "b")
    with pytest.raises(GraphError, match="unknown node"):
        g.run(None)
    with pytest.raises(GraphError, match="duplicate"):
        g.add("a", lambda s: END)
    loop = Graph(start="x", max_steps=5).add("x", lambda s: "x")
    with pytest.raises(GraphError, match="did not finish"):
        loop.run(None)
    seen = []
    assert Graph(start="x").add("x", lambda s: END).run(None, on_step=seen.append) == ["x"] == seen


def test_workflow_selection():
    assert [w.key for w in get_workflows("a, c")] == ["A", "C"]
    assert get_workflows(["B"], feedback="heldout")[0].label() == "B: single agent + 3 repairs (held-out)"
    assert get_workflows("A,B", max_repairs=5)[0].max_attempts == 1
    assert get_workflows("A,B", max_repairs=5)[1].max_attempts == 6
    for bad in ("D", "A,Z"):
        with pytest.raises(ValueError):
            get_workflows(bad)
    with pytest.raises(ValueError):
        get_workflows("B", max_repairs=11)
    with pytest.raises(ValueError):
        WORKFLOWS["B"].with_feedback("peek")


def test_heldout_out_of_attempts_is_judged_by_the_acceptance_tests(spec, sandbox):
    """Regression: a correct solution held back by a wrong generated test used to be recorded as failed."""
    wrong_test = fenced("from solution import clamp\n\ndef test_r3_wrong():\n    assert clamp(4, 0, 10) == 5\n")
    backend = ScriptedBackend(code=[fenced(GOOD)], tests=wrong_test)
    result = solve(backend, sandbox, spec, C.with_feedback("heldout"))
    assert len(result.attempts) == C.max_attempts  # its own (wrong) test never passes, so it keeps trying
    assert all(a.category is None for a in result.attempts)
    assert result.success and result.final_category is None
