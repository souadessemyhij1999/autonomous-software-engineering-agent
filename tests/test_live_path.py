"""End-to-end through the Ollama code path, against a fake server (see fake_ollama.py)."""

import json

import pytest

from tdd_agent.cli import main
from tdd_agent.tasks import default_benchmark_dir

from fake_ollama import MODEL, FakeOllama


@pytest.fixture
def ollama():
    server = FakeOllama(default_benchmark_dir())
    yield server
    server.close()


def test_doctor_with_ollama_running(ollama, capsys):
    assert main(["doctor", "--ollama-url", ollama.url, "--model", MODEL]) == 0
    assert f"model {MODEL} is pulled" in capsys.readouterr().out
    assert main(["doctor", "--ollama-url", ollama.url, "--model", "other:7b"]) == 1
    assert "ollama pull other:7b" in capsys.readouterr().out


def test_bench_with_ollama_records_real_token_counts(ollama, tmp_path, capsys):
    out = tmp_path / "run"
    args = [
        "bench",
        "--backend",
        "ollama",
        "--model",
        MODEL,
        "--ollama-url",
        ollama.url,
        "--tasks",
        "temperature,run_length",
        "--workflows",
        "A,B,C",
        "--out",
        str(out),
    ]
    assert main(args) == 0
    meta = json.loads((out / "meta.json").read_text())
    assert meta["model"]["ollama_version"] == "0.0-fake" and meta["model"]["parameter_size"] == "1B"
    records = [json.loads(line) for line in (out / "raw.jsonl").read_text().splitlines()]
    assert len(records) == 6 and not any(r["tokens_estimated"] for r in records)
    by_key = {(r["task_id"], r["workflow"]): r for r in records}
    assert by_key[("temperature", "B")]["success"] and len(by_key[("temperature", "B")]["attempts"]) == 2
    assert by_key[("temperature", "C")]["generated_tests"] == 3
    assert by_key[("temperature", "C")]["generated_test_check"]["test_generated.py"]["passed"] == 3
    report = (out / "report.md").read_text()
    assert "ollama / fake-coder:1b" in report and "Scripted" not in report
    # temperature: A 1 call, B 2 (one repair), C 4 (plan, tests, code, repair); run_length: A 1, B 1, C 3
    assert ollama.calls == 7 + 5


def test_heldout_run_adds_separate_rows(ollama, tmp_path):
    out = tmp_path / "run"
    base = [
        "bench",
        "--backend",
        "ollama",
        "--model",
        MODEL,
        "--ollama-url",
        ollama.url,
        "--tasks",
        "temperature",
        "--out",
        str(out),
    ]
    assert main(base + ["--workflows", "B"]) == 0
    assert main(base + ["--workflows", "B,C", "--feedback", "heldout"]) == 0
    report = (out / "report.md").read_text()
    assert "B: single agent (held-out)" in report and "C: specialised (held-out)" in report


def test_eval_tests_with_ollama(ollama, tmp_path, capsys):
    out = tmp_path / "eval.json"
    args = [
        "eval-tests",
        "--backend",
        "ollama",
        "--model",
        MODEL,
        "--ollama-url",
        ollama.url,
        "--tasks",
        "temperature",
        "--mutants",
        "8",
        "--out",
        str(out),
    ]
    assert main(args) == 0
    result = json.loads(out.read_text())
    assert set(result["totals"]) == {"spec examples", "model tests", "examples + model", "acceptance"}
    assert "model tests" in capsys.readouterr().out


def test_solve_with_ollama(ollama, capsys):
    args = [
        "solve",
        "benchmark/tasks/hysteresis",
        "--backend",
        "ollama",
        "--model",
        MODEL,
        "--ollama-url",
        ollama.url,
        "--workflow",
        "B",
        "--repairs",
        "1",
    ]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert f"ollama/{MODEL}" in out and "solved in 2 attempts" in out and "~" not in out.split("solved")[1]
