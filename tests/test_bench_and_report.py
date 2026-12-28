import json

import pytest

from tdd_agent.bench import load_records, run_benchmark
from tdd_agent.llm import MockBackend
from tdd_agent.metrics import summarize
from tdd_agent.report import html_report, load_run, markdown_report, write_reports
from tdd_agent.tasks import IntegrityError, load_tasks, write_lock
from tdd_agent.workflows import get_workflows


@pytest.fixture
def locked(mini_benchmark):
    write_lock(mini_benchmark, {"clamp": 6})
    return mini_benchmark


def bench(root, sandbox, out, **kwargs):
    tasks = load_tasks(root)
    mock = MockBackend(script_dir=root / "mock")
    return run_benchmark(
        tasks, get_workflows(kwargs.pop("workflows", "A,B,C")), mock, sandbox, out, benchmark_dir=root, **kwargs
    )


def test_benchmark_writes_raw_records_and_meta(locked, sandbox, tmp_path):
    out = tmp_path / "run"
    progress = []
    records = bench(locked, sandbox, out, on_progress=progress.append, pricing=(1.0, 2.0))
    assert [(r["workflow"], r["success"], len(r["attempts"])) for r in records] == [
        ("A", False, 1),
        ("B", True, 2),
        ("C", True, 2),
    ]
    meta = json.loads((out / "meta.json").read_text())
    assert meta["model"]["backend"] == "mock" and meta["prompt_version"] and meta["machine"]["python"]
    assert meta["pricing_usd_per_million_tokens"] == {"input": 1.0, "output": 2.0}
    assert len(load_records(out)) == 3 and sum(1 for p in progress if p.get("done")) == 3
    c = records[2]
    assert c["generated_test_check"]["test_examples.py"] == {"passed": 3, "total": 3, "status": "ok"}


def test_benchmark_resumes_and_survives_a_cut_off_line(locked, sandbox, tmp_path):
    out = tmp_path / "run"
    bench(locked, sandbox, out, workflows="A")
    with (out / "raw.jsonl").open("a") as fh:
        fh.write('{"task_id": "clamp", "workfl')  # interrupted write
    assert bench(locked, sandbox, out, workflows="A") == []
    assert len(bench(locked, sandbox, out, workflows="A,B")) == 1
    assert len(load_records(out)) == 2


def test_benchmark_refuses_a_changed_task(locked, sandbox, tmp_path):
    spec = locked / "tasks" / "clamp" / "spec.md"
    spec.write_text(spec.read_text() + "\nsneaky edit\n")
    with pytest.raises(IntegrityError):
        bench(locked, sandbox, tmp_path / "run")


def test_repeats(locked, sandbox, tmp_path):
    records = bench(locked, sandbox, tmp_path / "run", workflows="B", repeats=2)
    assert [r["repeat"] for r in records] == [1, 2]
    summary = summarize(records)["workflows"]["B"]
    assert summary["success_rate_by_repeat"] == [100.0, 100.0] and summary["success_rate_stdev"] == 0.0


def test_summary_metrics(locked, sandbox, tmp_path):
    records = bench(locked, sandbox, tmp_path / "run", pricing=(1.0, 2.0))
    wf = summarize(records, pricing=(1_000_000.0, 0.0))["workflows"]
    assert wf["A"]["success_rate"] == 0.0 and wf["A"]["final_failures"] == {"missing_exception": 1}
    assert wf["B"]["success_rate"] == 100.0 and wf["B"]["first_attempt_rate"] == 0.0
    assert wf["B"]["mean_attempts"] == 2.0 and wf["B"]["mean_repairs_when_solved"] == 1.0
    assert wf["B"]["repaired_successes"] == 1 and wf["B"]["repair_attempts"] == 1 and wf["B"]["regression_rate"] == 0.0
    assert wf["C"]["mean_llm_calls"] == 4.0 and wf["A"]["tokens_per_success"] is None
    assert wf["B"]["cost_per_success_usd"] == wf["B"]["estimated_cost_usd"] > 0
    assert wf["A"]["cost_per_success_usd"] is None and wf["B"]["tokens_estimated"]


def test_heldout_records_are_grouped_separately(locked, sandbox, tmp_path):
    tasks = load_tasks(locked)
    mock = MockBackend(script_dir=locked / "mock")
    records = run_benchmark(
        tasks,
        get_workflows("B") + get_workflows("B", feedback="heldout"),
        mock,
        sandbox,
        tmp_path / "run",
        benchmark_dir=locked,
    )
    assert set(summarize(records)["workflows"]) == {"B", "B*"}


def test_reports(locked, sandbox, tmp_path):
    out = tmp_path / "run"
    bench(locked, sandbox, out, repeats=2, workflows="A,B")
    md, page, js = write_reports(out)
    text = md.read_text()
    assert "Scripted mock backend" in text and "| Final success rate | 0.0 % | 100.0 % |" in text
    assert "| clamp | easy | ✗ 0/2 (1.0) | ✓ 2/2 (2.0) |" in text and "Variability across repeats" in text
    assert "missing exception" in text
    html = page.read_text()
    assert html.startswith("<!DOCTYPE html>") and "Scripted mock backend" in html and "<script" not in html
    assert json.loads(js.read_text())["workflows"]["B"]["solved"] == 2


def test_report_for_a_real_model_and_all_solved():
    meta = {
        "model": {"backend": "ollama", "model": "qwen", "parameter_size": "7B", "temperature": 0},
        "tasks": ["t"],
        "repeats": 1,
    }
    record = {
        "task_id": "t",
        "workflow": "C",
        "architecture": "specialised",
        "feedback_mode": "acceptance",
        "success": True,
        "attempts": [{"category": None, "regressions": []}],
        "runtime_s": 1.0,
        "llm_calls": 3,
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "first_attempt_success": True,
        "final_category": None,
        "repeat": 1,
        "difficulty": "easy",
    }
    summary = summarize([record])
    md = markdown_report(meta, summary)
    assert "Scripted" not in md and "ollama / qwen, parameter size 7B" in md and "Every run was solved." in md
    assert "Every run was solved." in html_report(meta, summary)


def test_load_run_uses_stored_pricing(locked, sandbox, tmp_path):
    out = tmp_path / "run"
    bench(locked, sandbox, out, workflows="B", pricing=(3.0, 15.0))
    _, records, summary = load_run(out)
    expected = (records[0]["prompt_tokens"] * 3 + records[0]["completion_tokens"] * 15) / 1e6
    assert summary["workflows"]["B"]["estimated_cost_usd"] == round(expected, 4)


class FlakyMock(MockBackend):
    """Times out on every call until ``healthy`` is set, like an overloaded laptop."""

    healthy = False

    def complete(self, messages, ctx, *, json_mode=False):
        from tdd_agent.llm import BackendError

        if not self.healthy:
            raise BackendError("cannot reach http://127.0.0.1:11434/api/chat: timed out")
        return super().complete(messages, ctx, json_mode=json_mode)


def test_runs_that_hit_a_model_error_are_retried_on_resume(locked, sandbox, tmp_path):
    out = tmp_path / "run"
    tasks = load_tasks(locked)
    flaky = FlakyMock(script_dir=locked / "mock")
    first = run_benchmark(tasks, get_workflows("B"), flaky, sandbox, out, benchmark_dir=locked)
    assert first[0]["error"] and not first[0]["success"]
    flaky.healthy = True
    second = run_benchmark(tasks, get_workflows("B"), flaky, sandbox, out, benchmark_dir=locked)
    assert len(second) == 1 and second[0]["success"]
    records = load_records(out)
    assert len(records) == 1 and records[0]["success"] and not records[0]["error"]
    assert run_benchmark(tasks, get_workflows("B"), flaky, sandbox, out, benchmark_dir=locked) == []


def test_llm_timeout_reaches_the_backend():
    from tdd_agent.cli import _backend, build_parser
    from tdd_agent.llm import make_backend

    assert make_backend("ollama").timeout_s == 900.0
    args = build_parser().parse_args(["bench", "--backend", "ollama", "--llm-timeout", "1200"])
    assert _backend(args).timeout_s == 1200.0


def test_solved_is_recomputed_from_the_last_attempt():
    from tdd_agent.metrics import solved

    old_record = {"success": False, "error": "", "attempts": [{"category": "wrong_output"}, {"category": None}]}
    assert solved(old_record)
    assert not solved({"success": True, "error": "timed out", "attempts": [{"category": None}]})
    assert not solved({"success": False, "error": "", "attempts": []})


def test_tests_passed_rate_gives_partial_credit():
    def run(passed, failed, expected=None):
        acc = {"status": "ok", "passed": passed, "failed": failed, "expected": expected}
        return {
            "task_id": f"t{passed}",
            "workflow": "B",
            "architecture": "single",
            "feedback_mode": "acceptance",
            "success": failed == 0,
            "error": "",
            "attempts": [{"category": None if not failed else "wrong_output", "regressions": [], "acceptance": acc}],
            "runtime_s": 1,
            "llm_calls": 1,
            "prompt_tokens": 1,
            "completion_tokens": 1,
            "first_attempt_success": failed == 0,
            "final_category": None,
        }

    # 9 of 10 and 2 of 10 tests, plus a run that timed out before answering: 11 of 30
    timeout = run(0, 0)
    timeout["task_id"], timeout["attempts"], timeout["error"] = "t9", [], "timed out"
    wf = summarize([run(9, 1), run(2, 8), timeout])["workflows"]["B"]
    assert wf["tests_passed_rate"] == round(100 * 11 / 30, 1)
