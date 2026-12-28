"""Aggregate raw run records into the numbers that go into the report.

Definitions (per workflow, over every task and repeat):

* success rate          runs whose final attempt passes all acceptance tests / runs x 100
* first-attempt success runs that pass on attempt 1 / runs x 100
* mean attempts         average number of code generations per run
* repairs when solved   average repairs (attempts - 1) among solved runs
* runtime               wall time per run, model calls and test runs included
* tokens                prompt + completion tokens reported by the backend
* cost per success      total estimated cost / solved runs
* tests passed          acceptance tests passed by each run's final attempt / all acceptance
                        tests x 100 (partial credit: a near miss counts for something)
* regression rate       repair attempts that broke at least one previously passing
                        acceptance test / all repair attempts x 100
* failure categories    final category of every unsolved run
"""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict


def _pct(part: float, whole: float) -> float:
    return round(100.0 * part / whole, 1) if whole else 0.0


def _mean(values: list[float]) -> float:
    return round(statistics.fmean(values), 3) if values else 0.0


def _median(values: list[float]) -> float:
    return round(statistics.median(values), 3) if values else 0.0


def workflow_order(key: str) -> tuple[int, str]:
    return ("ABC".find(key[0]) if key and key[0] in "ABC" else 9, key)


def group_key(record: dict) -> str:
    return record["workflow"] + ("*" if record.get("feedback_mode") == "heldout" else "")


def solved(record: dict) -> bool:
    """A run is solved when its final attempt passes every acceptance test.

    Recomputed from the attempts rather than trusting the stored flag, so records
    written before a held-out bug fix are judged by the same definition.
    """
    if record.get("error") or not record.get("attempts"):
        return False
    return record["attempts"][-1].get("category") is None


def summarize(records: list[dict], pricing: tuple[float, float] = (0.0, 0.0)) -> dict:
    """Return {"workflows": {key: metrics}, "tasks": {task: {key: cell}}}."""
    by_wf: dict[str, list[dict]] = defaultdict(list)
    task_sizes: dict[str, int] = {}
    for r in records:
        by_wf[group_key(r)].append(r)
        for a in r["attempts"]:
            acc = a.get("acceptance")
            if acc:
                size = acc.get("expected") or acc["passed"] + acc["failed"]
                task_sizes[r["task_id"]] = max(task_sizes.get(r["task_id"], 0), size)
    price_in, price_out = pricing
    workflows = {}
    for key in sorted(by_wf, key=workflow_order):
        runs = by_wf[key]
        solved_runs = [r for r in runs if solved(r)]
        attempts = [len(r["attempts"]) for r in runs]
        repairs = [a for r in runs for a in r["attempts"][1:]]
        regressed = [a for a in repairs if a["regressions"]]
        tokens = sum(r["prompt_tokens"] + r["completion_tokens"] for r in runs)
        cost = sum(r["prompt_tokens"] * price_in + r["completion_tokens"] * price_out for r in runs) / 1_000_000
        by_repeat: dict[int, list[bool]] = defaultdict(list)
        for r in runs:
            by_repeat[r.get("repeat", 1)].append(solved(r))
        repeat_rates = [_pct(sum(v), len(v)) for _, v in sorted(by_repeat.items())]
        gen_total = gen_valid = 0
        for r in runs:
            check = (r.get("generated_test_check") or {}).get("test_generated.py")
            if check:
                gen_total += check["total"]
                gen_valid += check["passed"]
        tests_passed = tests_total = 0
        for r in runs:
            acc = r["attempts"][-1].get("acceptance") if r["attempts"] else None
            tests_passed += acc["passed"] if acc else 0
            tests_total += task_sizes.get(r["task_id"], 0)  # a run with no results scores 0 of the task's tests
        attempt_categories = Counter(a["category"] for r in runs for a in r["attempts"] if a["category"])
        workflows[key] = {
            "label": runs[0]["workflow"] + (" (held-out)" if key.endswith("*") else ""),
            "architecture": runs[0]["architecture"],
            "runs": len(runs),
            "tasks": len({r["task_id"] for r in runs}),
            "solved": len(solved_runs),
            "success_rate": _pct(len(solved_runs), len(runs)),
            "tests_passed_rate": _pct(tests_passed, tests_total) if tests_total else None,
            "first_attempt_rate": _pct(sum(r["first_attempt_success"] for r in runs), len(runs)),
            "mean_attempts": _mean(attempts),
            "mean_repairs_when_solved": _mean([len(r["attempts"]) - 1 for r in solved_runs]),
            "repaired_successes": sum(1 for r in solved_runs if len(r["attempts"]) > 1),
            "mean_runtime_s": _mean([r["runtime_s"] for r in runs]),
            "median_runtime_s": _median([r["runtime_s"] for r in runs]),
            "mean_llm_calls": _mean([r["llm_calls"] for r in runs]),
            "total_tokens": tokens,
            "tokens_per_run": round(tokens / len(runs)) if runs else 0,
            "tokens_per_success": round(tokens / len(solved_runs)) if solved_runs else None,
            "tokens_estimated": any(r.get("tokens_estimated") for r in runs),
            "estimated_cost_usd": round(cost, 4),
            "cost_per_success_usd": round(cost / len(solved_runs), 4) if solved_runs else None,
            "repair_attempts": len(repairs),
            "regression_rate": _pct(len(regressed), len(repairs)),
            "final_failures": dict(
                Counter(r["final_category"] or "unknown" for r in runs if not solved(r)).most_common()
            ),
            "attempt_failures": dict(attempt_categories.most_common()),
            "success_rate_by_repeat": repeat_rates,
            "success_rate_stdev": round(statistics.pstdev(repeat_rates), 1) if len(repeat_rates) > 1 else 0.0,
            "generated_tests": gen_total,
            "generated_test_precision": _pct(gen_valid, gen_total) if gen_total else None,
        }
    tasks: dict[str, dict] = defaultdict(dict)
    for key, runs in by_wf.items():
        per_task: dict[str, list[dict]] = defaultdict(list)
        for r in runs:
            per_task[r["task_id"]].append(r)
        for task_id, trs in per_task.items():
            tasks[task_id][key] = {
                "solved": sum(solved(r) for r in trs),
                "runs": len(trs),
                "mean_attempts": _mean([len(r["attempts"]) for r in trs]),
                "difficulty": trs[0].get("difficulty", ""),
                "final": [r["final_category"] for r in trs],
            }
    return {"workflows": workflows, "tasks": dict(sorted(tasks.items()))}
