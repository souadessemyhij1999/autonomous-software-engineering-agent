"""Benchmark tasks on disk and the lock file that freezes them.

Layout per task::

    benchmark/tasks/<id>/spec.md            what the agent is allowed to read
    benchmark/tasks/<id>/acceptance_test.py independent tests, never shown to the agent
    benchmark/tasks/<id>/task.json          category and difficulty
    benchmark/reference/<id>.py             hidden reference, only for validating the task

``benchmark/benchmark.lock.json`` stores a SHA-256 of every spec and
acceptance test. The runner refuses to start if anything changed, which is how
"do not edit the benchmark after seeing model results" is enforced rather than
just promised.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .spec import Spec, load_spec

REPO_ROOT = Path(__file__).resolve().parents[2]


def default_benchmark_dir() -> Path:
    return Path(os.environ.get("TDD_AGENT_BENCHMARK", REPO_ROOT / "benchmark"))


class IntegrityError(RuntimeError):
    """A spec or acceptance test no longer matches the lock file."""


@dataclass(frozen=True)
class Task:
    id: str
    dir: Path
    spec: Spec
    category: str = "general"
    difficulty: str = "medium"

    @property
    def spec_path(self) -> Path:
        return self.dir / "spec.md"

    @property
    def acceptance_path(self) -> Path:
        return self.dir / "acceptance_test.py"

    def acceptance_source(self) -> str:
        return self.acceptance_path.read_text(encoding="utf-8")

    def reference_path(self) -> Path:
        return self.dir.parent.parent / "reference" / f"{self.id}.py"


def load_task(task_dir: str | Path) -> Task:
    task_dir = Path(task_dir)
    meta_path = task_dir / "task.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    return Task(
        id=meta.get("id", task_dir.name),
        dir=task_dir,
        spec=load_spec(task_dir / "spec.md"),
        category=meta.get("category", "general"),
        difficulty=meta.get("difficulty", "medium"),
    )


def load_tasks(benchmark_dir: str | Path | None = None, ids: list[str] | None = None) -> list[Task]:
    root = Path(benchmark_dir) if benchmark_dir else default_benchmark_dir()
    tasks_dir = root / "tasks"
    available = sorted(p.name for p in tasks_dir.iterdir() if (p / "spec.md").exists())
    if ids:
        unknown = sorted(set(ids) - set(available))
        if unknown:
            raise KeyError(f"unknown task id(s): {', '.join(unknown)}")
        available = [i for i in available if i in ids]
    return [load_task(tasks_dir / i) for i in available]


def file_digest(path: Path) -> str:
    """SHA-256 over the text with newlines normalised, so a Windows checkout hashes the same."""
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def compute_lock(benchmark_dir: str | Path | None = None, counts: dict[str, int] | None = None) -> dict:
    """Digests of every spec and acceptance test, plus how many acceptance tests each task has.

    The count matters: a solution that makes pytest skip or never collect some
    tests must not be able to pass with fewer tests than the task defines.
    """
    tasks = load_tasks(benchmark_dir)
    counts = counts or {}
    return {
        "locked_on": date.today().isoformat(),
        "tasks": {
            t.id: {
                "spec": file_digest(t.spec_path),
                "acceptance_test": file_digest(t.acceptance_path),
                "acceptance_count": counts.get(t.id),
            }
            for t in tasks
        },
    }


def expected_counts(benchmark_dir: str | Path | None = None) -> dict[str, int]:
    path = lock_path(benchmark_dir)
    if not path.exists():
        return {}
    locked = json.loads(path.read_text(encoding="utf-8"))["tasks"]
    return {k: v["acceptance_count"] for k, v in locked.items() if v.get("acceptance_count")}


def lock_path(benchmark_dir: str | Path | None = None) -> Path:
    root = Path(benchmark_dir) if benchmark_dir else default_benchmark_dir()
    return root / "benchmark.lock.json"


def write_lock(benchmark_dir: str | Path | None = None, counts: dict[str, int] | None = None) -> Path:
    path = lock_path(benchmark_dir)
    path.write_text(json.dumps(compute_lock(benchmark_dir, counts), indent=2) + "\n", encoding="utf-8")
    return path


def verify_lock(benchmark_dir: str | Path | None = None, ids: list[str] | None = None) -> None:
    """Raise IntegrityError listing every task whose files drifted from the lock."""
    path = lock_path(benchmark_dir)
    if not path.exists():
        raise IntegrityError(f"no lock file at {path}; run 'tdd-agent lock' once the tasks are final")
    locked = json.loads(path.read_text(encoding="utf-8"))["tasks"]
    problems = []
    for task in load_tasks(benchmark_dir, ids):
        entry = locked.get(task.id)
        if entry is None:
            problems.append(f"{task.id}: not in the lock file")
            continue
        if file_digest(task.spec_path) != entry["spec"]:
            problems.append(f"{task.id}: spec.md changed")
        if file_digest(task.acceptance_path) != entry["acceptance_test"]:
            problems.append(f"{task.id}: acceptance_test.py changed")
    if problems:
        raise IntegrityError("benchmark files differ from the lock:\n  " + "\n  ".join(problems))
