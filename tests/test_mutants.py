import json

from tdd_agent.mutants import evaluate_test_designer, make_mutants, score_suite
from tdd_agent.tasks import load_tasks

from conftest import GOOD, ScriptedBackend, fenced

SOURCE = """\
def grade(score, bonus):
    if not isinstance(score, int):
        raise TypeError("score")
    if score >= 50 and bonus:
        return score + 10
    return score * 1
"""


def test_each_mutant_changes_exactly_one_thing():
    mutants = make_mutants("grade", SOURCE)
    descriptions = [m.description for m in mutants]
    assert "line 4: GtE -> Gt" in descriptions
    assert "line 4: And -> Or" in descriptions
    assert "line 5: Add -> Sub" in descriptions and "line 6: Mult -> Div" in descriptions
    assert "line 2: removed 'not'" in descriptions
    assert "line 3: raise replaced by pass" in descriptions
    assert "line 4: constant 50 -> 51" in descriptions
    assert len({m.source for m in mutants}) == len(mutants)
    for m in mutants:
        compile(m.source, m.description, "exec")


def test_limit_thins_the_mutants_deterministically():
    assert [m.description for m in make_mutants("g", SOURCE, limit=3)] == [
        m.description for m in make_mutants("g", SOURCE, limit=3)
    ]
    assert len(make_mutants("g", SOURCE, limit=3)) == 3


def test_clamp_mutants_and_scores(mini_benchmark, sandbox, spec):
    from tdd_agent.tasks import load_task
    from tdd_agent.test_designer import example_tests

    task = load_task(mini_benchmark / "tasks" / "clamp")
    mutants = make_mutants("clamp", GOOD)
    acceptance = score_suite(task, "acceptance", {"test_acceptance.py": task.acceptance_source()}, mutants, sandbox)
    examples = score_suite(task, "examples", {"test_examples.py": example_tests(spec)}, mutants, sandbox)
    assert acceptance.valid and examples.valid
    assert (
        acceptance.killed >= examples.killed and acceptance.kill_rate >= 50
    )  # low >= high survives: no test for low == high


def test_evaluate_with_a_model_writes_json(mini_benchmark, sandbox, tmp_path):
    tests = fenced("from solution import clamp\n\ndef test_r2_above():\n    assert clamp(11, 0, 10) == 10\n")
    tasks = load_tasks(mini_benchmark)
    seen = []
    out = tmp_path / "eval.json"
    result = evaluate_test_designer(
        tasks,
        sandbox,
        ScriptedBackend(tests=tests),
        limit=10,
        out_path=out,
        on_task=lambda task_id, rows: seen.append(task_id),
    )
    suites = [r["suite"] for r in result["rows"]]
    assert suites == ["spec examples", "model tests", "examples + model", "acceptance"]
    assert seen == ["clamp"] and json.loads(out.read_text())["totals"]["acceptance"]["suites"] == 1
    assert result["model"]["model"] == "fake"


def test_every_reference_yields_mutants():
    for task in load_tasks():
        assert make_mutants(task.id, task.reference_path().read_text()), task.id
