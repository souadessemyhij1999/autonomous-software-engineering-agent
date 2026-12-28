"""Run workflows over the benchmark and store every raw result.

Results go to ``<out>/raw.jsonl`` (one line per task, workflow and repeat) and
``<out>/meta.json`` (model, versions, prompts, machine, settings). Runs are
resumable: if the process is interrupted, starting it again with the same
output folder skips everything already recorded. That matters on a laptop
where a full local-model run can take an hour or more.
"""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .engine import Engine, EventHandler
from .llm.base import Backend
from .prompts import PROMPT_VERSION
from .sandbox.base import Sandbox
from .tasks import REPO_ROOT, Task, expected_counts, verify_lock
from .workflows import Workflow

ProgressHandler = Callable[[dict], None]


def _git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=5
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def machine_info() -> dict:
    info = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or "unknown",
        "python": sys.version.split()[0],
    }
    try:
        import os

        info["cpu_count"] = os.cpu_count()
    except Exception:  # noqa: BLE001  # pragma: no cover
        pass
    return info


def _key(task_id: str, workflow: str, feedback: str, repeat: int) -> str:
    return f"{task_id}|{workflow}|{feedback}|{repeat}"


def load_records(out_dir: Path) -> list[dict]:
    """Every recorded run; when a run was retried after an error, only its latest record counts."""
    raw = out_dir / "raw.jsonl"
    if not raw.exists():
        return []
    latest: dict[str, dict] = {}
    for line in raw.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue  # a line cut off by an interrupted run
        key = _key(
            record["task_id"], record["workflow"], record.get("feedback_mode", "acceptance"), record.get("repeat", 1)
        )
        latest.pop(key, None)  # keep file order of the newest record
        latest[key] = record
    return list(latest.values())


def evaluate_generated_tests(suite_source_files: dict[str, str], reference: str, sandbox: Sandbox) -> dict:
    """After a run, check the agent's own tests against the hidden reference. Evaluation only: never fed back."""
    out = {}
    for name, source in suite_source_files.items():
        result = sandbox.run(reference, {name: source})
        out[name] = {"passed": result.passed, "total": result.passed + result.failed, "status": result.status}
    return out


def run_benchmark(
    tasks: list[Task],
    workflows: list[Workflow],
    backend: Backend,
    sandbox: Sandbox,
    out_dir: str | Path,
    repeats: int = 1,
    on_progress: ProgressHandler | None = None,
    on_event: EventHandler | None = None,
    benchmark_dir: str | Path | None = None,
    check_lock: bool = True,
    pricing: tuple[float, float] = (0.0, 0.0),
) -> list[dict]:
    """Run every (task, workflow, repeat) combination not yet in ``out_dir/raw.jsonl``."""
    if check_lock:
        verify_lock(benchmark_dir, [t.id for t in tasks])
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    counts = expected_counts(benchmark_dir)
    # A run that ended in a model error (timeout, Ollama down) is not done: retry it on resume.
    done = {
        _key(r["task_id"], r["workflow"], r["feedback_mode"], r["repeat"])
        for r in load_records(out)
        if not r.get("error")
    }
    meta_path = out / "meta.json"
    if not meta_path.exists():
        meta = {
            "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tool_version": __version__,
            "git_commit": _git_commit(),
            "prompt_version": PROMPT_VERSION,
            "model": backend.describe(),
            "sandbox": {"kind": sandbox.name, "timeout_s": sandbox.timeout_s},
            "workflows": [w.label() for w in workflows],
            "max_repairs": {w.key: w.max_repairs for w in workflows},
            "repeats": repeats,
            "tasks": [t.id for t in tasks],
            "machine": machine_info(),
            "pricing_usd_per_million_tokens": {"input": pricing[0], "output": pricing[1]},
        }
        meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    engine = Engine(backend, sandbox, on_event=on_event)
    total = len(tasks) * len(workflows) * repeats
    new_records: list[dict] = []
    index = 0
    raw_path = out / "raw.jsonl"
    if raw_path.exists() and raw_path.stat().st_size and not raw_path.read_bytes().endswith(b"\n"):
        with raw_path.open("a", encoding="utf-8") as fh:  # an interrupted run left half a line
            fh.write("\n")
    with raw_path.open("a", encoding="utf-8") as raw:
        for repeat in range(1, repeats + 1):
            for task in tasks:
                for wf in workflows:
                    index += 1
                    key = _key(task.id, wf.key, wf.feedback, repeat)
                    if key in done:
                        continue
                    if on_progress:
                        on_progress(
                            {"index": index, "total": total, "task": task.id, "workflow": wf.key, "repeat": repeat}
                        )
                    result = engine.solve(task.spec, task.id, task.acceptance_source(), wf, counts.get(task.id))
                    record = result.to_dict(include_code=True)
                    record.update(
                        repeat=repeat,
                        category=task.category,
                        difficulty=task.difficulty,
                        finished=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    )
                    if result.test_files and task.reference_path().exists():
                        reference = task.reference_path().read_text(encoding="utf-8")
                        record["generated_test_check"] = evaluate_generated_tests(result.test_files, reference, sandbox)
                    raw.write(json.dumps(record) + "\n")
                    raw.flush()
                    new_records.append(record)
                    if on_progress:
                        on_progress(
                            {
                                "index": index,
                                "total": total,
                                "task": task.id,
                                "workflow": wf.key,
                                "repeat": repeat,
                                "done": True,
                                "success": result.success,
                                "attempts": len(result.attempts),
                            }
                        )
    return new_records


__all__ = ["load_records", "machine_info", "run_benchmark"]
