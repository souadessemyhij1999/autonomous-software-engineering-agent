import json

import pytest

from tdd_agent.cli import Style, build_parser, main
from tdd_agent.tasks import write_lock

from conftest import ACCEPTANCE, SPEC


def test_solve_a_benchmark_task_with_the_mock(capsys, tmp_path):
    code = main(["solve", "benchmark/tasks/temperature", "--workflow", "B", "--save", str(tmp_path / "out")])
    out = capsys.readouterr().out
    assert code == 0
    assert "Temperature classification" in out and "attempt 2" in out and "solved in 2 attempts" in out
    assert "missing exception" in out
    record = json.loads((tmp_path / "out" / "record.json").read_text())
    assert record["success"] and (tmp_path / "out" / "solution.py").exists()


def test_solve_unsolved_task_exits_1(capsys):
    assert main(["solve", "benchmark/tasks/washer_fsm", "--workflow", "A", "--show-code"]) == 1
    out = capsys.readouterr().out
    assert "not solved (wrong_output)" in out and "def run_cycle" in out


def test_solve_specialised_shows_plan_and_tests(capsys, tmp_path):
    assert main(["solve", "benchmark/tasks/temperature", "--save", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "plan" in out and "4 from spec examples + 3 generated" in out
    assert (tmp_path / "test_generated.py").exists()


def test_solve_a_bare_spec_needs_tests(capsys, tmp_path):
    spec = tmp_path / "clamp.md"
    spec.write_text(SPEC)
    assert main(["solve", str(spec)]) == 2
    tests = tmp_path / "test_clamp.py"
    tests.write_text(ACCEPTANCE)
    assert main(["solve", str(spec), "--tests", str(tests), "--workflow", "A"]) == 1  # mock has no script for it
    assert "not solved" in capsys.readouterr().out


def test_solve_refuses_a_tampered_task(mini_benchmark, capsys):
    write_lock(mini_benchmark)
    tests = mini_benchmark / "tasks" / "clamp" / "acceptance_test.py"
    tests.write_text(tests.read_text() + "\n# edited\n")
    assert main(["solve", str(mini_benchmark / "tasks" / "clamp")]) == 2
    assert "acceptance_test.py changed" in capsys.readouterr().err


def test_bench_and_report_commands(capsys, tmp_path):
    out = tmp_path / "run"
    assert main(["bench", "--tasks", "temperature,run_length", "--workflows", "A,B", "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "[  4/4]" in printed and "| Final success rate | 50.0 % | 100.0 % |" in printed
    assert main(["report", str(out)]) == 0
    assert "Wrote" in capsys.readouterr().out and (out / "report.html").exists()


def test_bench_input_errors(capsys):
    assert main(["bench", "--tasks", "nope"]) == 2
    assert "unknown task" in capsys.readouterr().err
    assert main(["bench", "--workflows", "Z"]) == 2
    assert main(["bench", "--repeats", "0", "--tasks", "temperature"]) == 2


def test_design_tests_command(capsys):
    assert main(["design-tests", "benchmark/tasks/discount/spec.md"]) == 0
    assert "def test_example_4" in capsys.readouterr().out


def test_check_tasks_and_lock(capsys, mini_benchmark):
    assert main(["check-tasks", "--benchmark", str(mini_benchmark)]) == 1  # no lock yet
    assert main(["lock", "--benchmark", str(mini_benchmark)]) == 0
    assert "6 acceptance tests" in capsys.readouterr().out
    assert main(["check-tasks", "--benchmark", str(mini_benchmark)]) == 0
    (mini_benchmark / "reference" / "clamp.py").write_text("def clamp(v, lo, hi):\n    return v\n")
    assert main(["lock", "--benchmark", str(mini_benchmark)]) == 1
    assert "refusing to lock" in capsys.readouterr().err


def test_doctor_without_ollama(capsys):
    assert main(["doctor", "--ollama-url", "http://127.0.0.1:9"]) == 1
    out = capsys.readouterr().out
    assert "not reachable" in out and "benchmark files match the lock" in out


def test_docker_sandbox_requires_the_image(capsys, monkeypatch):
    from tdd_agent.sandbox import DockerSandbox

    monkeypatch.setattr(DockerSandbox, "available", lambda self: False)
    assert main(["solve", "benchmark/tasks/temperature", "--sandbox", "docker"]) == 2
    assert "docker build" in capsys.readouterr().err


def test_parser_and_style(monkeypatch):
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--version"])
    monkeypatch.setenv("FORCE_COLOR", "1")
    assert Style().green("x") == "\033[32mx\033[0m"
    monkeypatch.delenv("FORCE_COLOR")
    monkeypatch.setenv("NO_COLOR", "1")
    assert Style().red("x") == "x"
