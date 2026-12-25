# Repository instructions for AI coding assistants

This repo contains a coding agent and the benchmark that measures it. The
benchmark only means something if nobody, human or model, bends it to fit.

## Never change
- `benchmark/tasks/*/acceptance_test.py` and `benchmark/tasks/*/spec.md`: independent, frozen.
- `benchmark/reference/`: hidden reference solutions, used only to validate tasks.
- `benchmark/benchmark.lock.json`: hashes of the above. The runner refuses to start if they drift.

A PreToolUse hook (`scripts/hooks/protect_benchmark.py`) blocks those edits.

## Working rules
- Python 3.10+, type hints, small readable functions. `ruff check` and `ruff format` must pass.
- Test first. Every fixed bug gets a regression test.
- Treat model-written code as untrusted: run it only through `tdd-agent` and its sandbox,
  preferably `--sandbox docker`. Never `python solution.py` on the host.
- No network calls from generated programs; no real company data anywhere.
- When reporting results, give exact test counts, attempts, the model and its settings,
  and the limitations. Mock-backend numbers are plumbing checks, never results.

## Subagents and skills
- `.claude/agents/planner.md`, `test-designer.md`, `coder.md` mirror the specialised workflow.
- `.claude/skills/add-benchmark-task/` explains how to add a task without weakening the benchmark.
