---
name: add-benchmark-task
description: Add a new task to the benchmark the right way (spec, traced acceptance tests, hidden reference, validation, lock). Use when someone asks for a new benchmark task.
---

# Adding a benchmark task

A task is only fair if the spec alone determines the answer and every test
traces back to a written requirement. Follow these steps in order.

1. **Spec**: create `benchmark/tasks/<id>/spec.md` with a `# Title`, a short
   description, `## Interface` (a Python block of signatures), `## Requirements`
   as `- **R1** ...` lines, and `## Examples` as a `| call | result |` table.
   Write requirements so that a careful reader cannot disagree about any test.
2. **Acceptance tests**: `benchmark/tasks/<id>/acceptance_test.py`. Name every
   test `test_r<N>_...` after the requirement it checks; cover every requirement.
   Use `from solution import ...` only.
3. **Metadata**: `benchmark/tasks/<id>/task.json` with id, category, difficulty.
4. **Reference**: `benchmark/reference/<id>.py`, a plain correct solution.
5. **Validate**: `tdd-agent check-tasks`. It fails if a test is untraced, a
   requirement is uncovered, the reference fails, or the examples disagree with
   the reference.
6. **Mutation check**: `tdd-agent eval-tests --tasks <id>`. Look at any mutant
   the acceptance tests miss; add a test unless it is equivalent.
7. **Mock replies** (optional): `benchmark/mock/<id>/code_1.py` (a realistic
   first-attempt bug) and `code_2.py` (the fix), so offline runs cover the task.
8. **Lock**: a maintainer runs `tdd-agent lock`. This must happen before any
   model run that uses the task, never after looking at results.

The protect_benchmark hook blocks AI edits to specs, acceptance tests,
references and the lock, so steps 1, 2, 4 and 8 are done by a human or with
the hook explicitly disabled for that session.
