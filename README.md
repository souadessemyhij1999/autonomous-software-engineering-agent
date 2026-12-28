# Autonomous Software Engineering Agent

[![CI](https://github.com/souadessemyhij1999/autonomous-software-engineering-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/souadessemyhij1999/autonomous-software-engineering-agent/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20to%203.13-257de0)
![Tests](https://img.shields.io/badge/tests-209%20passing-0aac23)
![Coverage](https://img.shields.io/badge/branch%20coverage-95%25-0aac23)

A coding agent that reads a Markdown spec, writes Python, runs hidden acceptance tests in a sandbox and repairs its own code from the failures. It comes with a 15-task benchmark that compares a single LLM call, a single agent with repairs, and a team of specialised agents, on the same tasks and the same tests.

**Souad Essemyhij**, MSc Robotics and Autonomous Systems, Universität zu Lübeck · [LinkedIn](https://www.linkedin.com/in/souad-essemyhi-742a9520b/)

> Independent learning project. It is not affiliated with, endorsed by or built for any company, and it reconstructs no internal system.

![The agent solving a task: two failed attempts, a regression, then a pass](assets/demo.gif)

*Workflow C solving the CSV task in the Docker sandbox. The model here is the offline scripted mock; the sandbox, tests and failure analysis are real.*

---

## The problem

Getting an LLM to write code that *looks* right is easy. Knowing whether it *is* right, and doing that safely, is the hard part. I wanted to build the loop properly, the way I would want it if I were trusting it with real work:

- The model never grades its own homework. Pass or fail is decided by independent acceptance tests the agent never sees.
- The tests can't quietly change after results come in. Every spec and test is hashed in a lock file, and the runner refuses to start if anything drifted.
- Model-written code is treated as hostile. It goes through a static policy, then a locked-down Docker container. I attacked my own sandbox with twelve payloads to check it holds.
- Claims come with numbers. Every run is stored raw, with the model, prompts, machine and settings, so the comparison can be repeated.

## How it works

![Architecture: spec, planner, Test Designer, coder, safety layers, failure analysis, evaluator](assets/architecture.png)

```mermaid
flowchart LR
    S[spec.md] --> P[Planner<br/>LLM]
    P --> T[Test Designer<br/>examples + LLM tests]
    T --> C[Coder<br/>LLM]
    C --> G{Static policy}
    G -- rejected --> F
    G -- ok --> X[Sandbox<br/>Docker or local]
    H[(hidden acceptance tests)] --> X
    X --> F[Failure analysis<br/>no LLM]
    F -- failed, repairs left --> C
    F -- passed or out of repairs --> E[Evaluator<br/>JSONL, Markdown, HTML]
```

The loop is a small explicit state graph (`src/tdd_agent/graph.py`, LangGraph-style without the dependency), so every run records the path it took: `plan > design_tests > generate > check > execute > analyse > generate > ...`.

| Role | Model? | What it does |
|---|---|---|
| Planner | yes | Turns the spec into JSON: functions, one edge case per requirement, an approach |
| Test Designer | partly | Builds tests from the spec's examples table (always correct), then asks the model for boundary tests, which are parsed, policy-checked and stripped of anything that isn't a test |
| Coder | yes | Writes `solution.py`, then repairs it from the failure analysis |
| Static policy | no | Rejects `os`, `sys`, sockets, `open`, `eval`, `getattr`, dunder tricks before anything runs |
| Sandbox | no | Runs pytest with no network, a read-only root, no capabilities, a non-root user and CPU, memory, process and time limits; checks the test files weren't touched and that the right number of tests ran |
| Failure analysis | no | Classifies the failure, keeps the first few distinct assertions, the innermost source lines and **the text of the requirement each failing test belongs to** |
| Evaluator | no | Records success, attempts, tokens, cost, regressions and failure categories |

### The three workflows

| | Architecture | Model calls | Repairs |
|---|---|---|---|
| **A** single pass | one agent | 1 | none |
| **B** single agent + repairs | one agent does everything | 1 to 4 | up to 3 |
| **C** specialised agents | planner, Test Designer, coder | 3 to 6 | up to 3 |

Each can also run **held out** (`--feedback heldout`). Then the agent never sees an acceptance-test failure, only its own tests (the Test Designer's for C, the spec examples for B), and it has to decide on its own when it's done. That is closer to real life, and it is where the quality of the generated tests actually matters.

## The benchmark

15 tasks covering the categories I wanted to see an agent handle, from easy to genuinely fiddly:

| Task | Category | Difficulty | Tests | What usually goes wrong |
|---|---|---|---:|---|
| temperature | classification | easy | 19 | `True` is an `int` in Python |
| discount | numerical | medium | 19 | `round(5.025, 2)` gives 5.02; half-up needs `Decimal` |
| moving_average | numerical | easy | 18 | window longer than the series |
| parse_duration | text parsing | medium | 31 | `"1H"`, `"1 h"`, out-of-order units |
| sensor_csv | CSV validation | hard | 26 | error priority, duplicates after a bad line |
| appliance_config | JSON checking | hard | 29 | skip range checks when a field has the wrong type |
| service_date | dates | medium | 19 | `datetime` is a subclass of `date` |
| firmware_version | error handling | medium | 33 | leading zeros, `"V1.2"` |
| energy_report | data transformation | medium | 22 | peak hour is per summed hour, not per reading |
| washer_fsm | state machine | hard | 25 | resume the right state after the door closes |
| debounce | signal processing | medium | 20 | off-by-one on the stable count |
| hysteresis | control logic | easy | 18 | strict vs inclusive thresholds |
| run_length | text encoding | medium | 31 | `"0a"`, `"03a"`, trailing digits |
| cheapest_start | optimisation | medium | 25 | `0.1 + 0.2 != 0.3` decides ties |
| error_log | regex parsing | easy | 22 | `[E0421]` is not a code, alphabetical ties |

Every task has:

- `spec.md`: what the agent may read. Interface, numbered requirements (`R1`, `R2`, ...) and an examples table.
- `acceptance_test.py`: 357 tests in total. Every test is named after its requirement (`test_r3_...`) and every requirement has at least one test. `tdd-agent check-tasks` enforces both.
- a hidden reference solution in `benchmark/reference/`, used only to check that the task is solvable and that the spec's examples agree with the tests.
- scripted mock replies with realistic first-attempt bugs, so the whole pipeline runs offline and in CI.

**Data and licensing.** I wrote every task, test and reference myself; no external datasets or company data. Everything is MIT licensed. The starter skeleton this grew from (a small three-file pipeline and two sample tasks) is kept as the first commit.

**Was the benchmark itself any good?** I graded the test suites with mutation testing: 230 single-change mutants of the references (flipped comparisons, nudged constants, deleted `raise` statements). The first pass found four real gaps, among them a dishwasher temperature bound nobody tested and alphabetical tie order in the error log. I closed them *before any model run* and then locked the benchmark. The 5 mutants that still survive are equivalent: they change nothing observable.

## Results

### A real model on the benchmark

`qwen2.5-coder:7b` (7.6B parameters, Q4_K_M) through Ollama 0.40.26 at temperature 0, on a Windows laptop CPU (Intel, 8 threads), local sandbox, one repeat. 161 model calls, 209,199 tokens, 7.4 hours, $0. Raw runs, reports and metadata are in [`results/runs/ollama-qwen2.5-coder-7b/`](results/runs/ollama-qwen2.5-coder-7b/).

| Metric | A: single pass | B: single agent + repairs | C: specialised agents |
|---|---:|---:|---:|
| Tasks fully solved | 2 of 15 (13.3 %) | 1 of 15 (6.7 %) | 0 of 15 |
| **Acceptance tests passed** (final attempts) | 66.4 % | 78.2 % | **80.7 %** |
| Mean model calls per task | 1.0 | 3.8 | 5.9 |
| Median runtime per task | 99 s | 528 s | 861 s |
| Tokens per task | 780 | 4,830 | 8,336 |
| Repairs that resent identical code | n/a | 25 of 42 | 37 of 45 |
| Regression rate (repairs that broke a passing test) | n/a | 4.8 % | 6.7 % |
| Test Designer tests that were actually correct | n/a | n/a | 46.7 % (49 of 105) |

![Tasks solved per workflow](assets/workflow_results.png)

What I take from it:

- **Full solves are rare, near misses are common.** The spec traps (`True` is an `int`, half-up rounding, `datetime` being a `date`) catch a 7B model almost every time. But by tests passed, repairs and specialised agents clearly help: 66 % for a single pass, 78 % with repairs, 81 % with specialised agents. Under B, 9 of the 14 unsolved tasks ended within 4 failing tests of a pass.
- **The repair loop mostly didn't repair.** 62 of 87 repair attempts sent back byte-identical code, even though the feedback quoted the failing assertion and the requirement it belongs to. At temperature 0 this model just repeats itself. When it did change its code, it usually improved (11 of 25 changes passed more tests, only 2 passed fewer), but across both runs exactly one repair turned a failing task into a passing one.
- **Specialised agents score the most tests but solve nothing.** Fewer than half of the Test Designer's tests were correct, so the coder was partly optimising against wrong tests. `temperature` is the clearest case: A and B passed it first time, C never did.
- **Even greedy decoding isn't reproducible.** A and B send the same first prompt, yet `sensor_csv` passed under A and failed under B. One repeat is enough to see big effects, not small ones.

![What the repairs actually did](assets/repair_outcomes.png)

<details>
<summary>Per task: acceptance tests passed by the final attempt (✓ = solved)</summary>

| Task | A | B | C |
|---|---:|---:|---:|
| appliance_config | 23/29 | 27/29 | 27/29 |
| cheapest_start | 12/25 | 12/25 | 19/25 |
| debounce | 17/20 | 17/20 | 17/20 |
| discount | 3/19 | 15/19 | 15/19 |
| energy_report | 6/22 | 16/22 | 16/22 |
| error_log | 18/22 | 18/22 | 18/22 |
| firmware_version | 22/33 | 32/33 | 27/33 |
| hysteresis | 16/18 | 16/18 | 14/18 |
| moving_average | 16/18 | 16/18 | 16/18 |
| parse_duration | 27/31 | 27/31 | 25/31 |
| run_length | 14/31 | 18/31 | 25/31 |
| sensor_csv | ✓ 26/26 | 25/26 | 25/26 |
| service_date | 14/19 | 14/19 | 14/19 |
| temperature | ✓ 19/19 | ✓ 19/19 | 17/19 |
| washer_fsm | 4/25 | 7/25 | 13/25 |

</details>

**Held out** (5-task run in [`results/runs/ollama-qwen2.5-coder-7b-quick/`](results/runs/ollama-qwen2.5-coder-7b-quick/)): with no acceptance-test feedback at all, B and C each solved 1 of 5 tasks (with feedback on the same 5: B solved 1, C none). The one success that came from a repair was here: specialised agents fixed `temperature` on their fourth attempt. One held-out run hit an old 5-minute model timeout and counts as 0.

### Is the benchmark itself any good?

| Measured | Result |
|---|---|
| Acceptance tests catch broken references | **97.8 %** (225 of 230 mutants, the other 5 are equivalent) |
| Spec-example tests catch broken references | **61.3 %** (141 of 230) |
| Model's final answers reproduce on Linux | 45 of 45 give the same test results as on the Windows laptop |
| Hostile solutions stopped by the full pipeline | **24 of 24** runs (12 payloads, local and Docker) |
| Hostile solutions stopped by the local sandbox alone | 9 of 12 |
| Hostile solutions stopped by the Docker sandbox alone | 12 of 12 |
| Unit and integration tests | 209 passing, 95 % branch coverage, Python 3.10 to 3.13 |

![Mutation scores per task: spec examples vs acceptance tests](assets/mutation_kill.png)

The gap between 61 % and 98 % is the argument for a Test Designer: tests built only from the visible examples miss over a third of realistic bugs. With this 7B model, though, only 47 % of the model-written tests were correct, so on a small model the Test Designer adds noise as well as coverage.

![Security matrix: twelve payloads against each layer](assets/security_matrix.png)

No single layer is enough. The static policy can't stop a memory bomb or an infinite loop, because those are ordinary Python. The local sandbox can't stop a direct file write, the raw `_socket` module or a walk through object internals to `os.system`, because it isn't real isolation. Together they stop everything, and Docker on its own contains all twelve.

<details>
<summary>The mock run (plumbing check, not a result)</summary>

![HTML report of the mock run](assets/html_report.png)

`results/runs/mock-demo/` holds a full run with the scripted mock. The replies are fixed files, so these numbers only prove the pipeline works: B and C score the same because the mock doesn't read prompts. The report says so in a banner, and the figure script refuses to chart a mock run.
</details>

## Install and run

```bash
git clone https://github.com/souadessemyhij1999/autonomous-software-engineering-agent
cd autonomous-software-engineering-agent
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"

python -m pytest -q -m "not docker"                    # 205 tests, about a minute
tdd-agent check-tasks                                  # every task traced, valid and locked
tdd-agent solve benchmark/tasks/sensor_csv             # watch the loop, offline
tdd-agent bench --out results/runs/try                 # all 15 tasks, A/B/C, writes report.html
```

For real isolation, build the runner image once and add `--sandbox docker` to any command:

```bash
docker build -f Dockerfile.runner -t tdd-agent-runner:local .
tdd-agent solve benchmark/tasks/washer_fsm --sandbox docker
python -m pytest -q -m docker && tdd-agent redteam --docker
```

| Command | What it does |
|---|---|
| `tdd-agent solve <task or spec.md>` | One task with live output; `--workflow A/B/C`, `--feedback heldout`, `--save DIR` |
| `tdd-agent bench` | Workflows over the benchmark; resumable (runs that hit a model error are retried), `--repeats N`, `--llm-timeout`, `--price-in/--price-out` |
| `tdd-agent report <run>` | Rebuilds `report.md`, `report.html` and `summary.json` |
| `tdd-agent design-tests <spec.md>` | Prints the Test Designer's tests |
| `tdd-agent eval-tests` | Mutation-grades the Test Designer (with `--backend ollama` for model tests) |
| `tdd-agent redteam [--docker]` | Runs the twelve hostile payloads against every layer |
| `tdd-agent check-tasks` / `lock` | Validates the benchmark / freezes it |
| `tdd-agent doctor` | Checks Ollama, the model, Docker and the lock before a long run |

You can also point it at your own spec: `tdd-agent solve my_spec.md --tests my_tests.py --backend ollama`.

### Running the real-model benchmark

```bash
ollama pull qwen2.5-coder:7b
./scripts/run_live_benchmark.sh                        # macOS / Linux
.\scripts\run_live_benchmark.ps1                       # Windows
```

The script checks the setup, runs A, B and C, runs B and C held out, grades the model's tests with mutants, and bundles everything into one zip. It's resumable: stop it with Ctrl+C and start it again, and runs that hit a model timeout are redone. On a laptop CPU the full A/B/C run took 7.4 hours, so `QUICK=1` is worth trying first. `QUICK=1` (or `-Quick`) runs five tasks. Claude also works: set `ANTHROPIC_API_KEY` and pass `--backend anthropic --model <model id>`.

## Design decisions

- **Acceptance tests decide, nothing else.** The model's claims, the Test Designer's tests and the spec examples are all advisory. A run counts as passed only with exit code 0, nothing failed or skipped, untouched test files and exactly the number of tests the lock file records.
- **Requirement-linked feedback.** Failing tests are named after requirements, so the repair prompt can quote the requirement itself, not just a stack trace. This is cheap and, in my experience, the single most useful thing to show a model.
- **Context management.** Repair prompts carry the spec, the latest code and a compact failure report (counts, up to six distinct failures, innermost source lines, capped at 3,500 characters), not the whole history.
- **Regressions are tracked.** A repair that breaks a previously passing test is recorded, because "fixed one thing, broke two" is the classic failure of naive repair loops.
- **Mutation testing for the tests.** Measuring the benchmark with the same rigour as the agent caught real gaps that test counts alone would have hidden.
- **Standard library only** at runtime (plus pytest). The Ollama and Anthropic clients are about 60 lines each with `urllib`, which keeps the attack surface and the install small.

## Evaluation metrics

Defined in `src/tdd_agent/metrics.py`, computed per workflow over every task and repeat:

- **Final success rate**: runs passing every acceptance test / runs × 100
- **First-attempt success**: runs passing on attempt 1 / runs × 100
- **Mean attempts** and **repairs when solved**
- **Runtime** per run (model calls and sandboxed tests included)
- **Tokens** as reported by the backend (Ollama's `prompt_eval_count`/`eval_count`, Anthropic's usage); estimated tokens are flagged
- **Cost per solved task**: total cost / solved runs, with prices you pass in (a local model costs $0)
- **Regression rate**: repairs that broke a passing test / all repairs × 100
- **Failure categories**: no code, policy violation, syntax error, timeout, tamper, no results, import error, incomplete, missing exception, unexpected exception, wrong output
- **Generated-test precision**: share of the Test Designer's tests that pass on the hidden reference (evaluation only, never fed back)
- **Variability**: success rate per repeat and its standard deviation

## Claude Code integration

The repo is set up for working on it with Claude Code without weakening the benchmark:

- `CLAUDE.md` with the rules (what never changes, how to run untrusted code, how to report results).
- A **PreToolUse hook** (`scripts/hooks/protect_benchmark.py`) that blocks edits to specs, acceptance tests, references and the lock file, including through shell commands like `sed -i` or `>`.
- **Subagents** (`.claude/agents/`) for the planner, test designer and coder roles, mirroring workflow C.
- A **skill** (`.claude/skills/add-benchmark-task/`) explaining how to add a task without making the benchmark easier.

## Limitations and failure cases

- **One small model, one repeat, a laptop CPU.** The comparison shows big effects for a 7B model; it says little about larger models, where a more accurate Test Designer could change the picture for workflow C.
- **The model-written tests were not mutation-graded.** Their correctness was measured (47 %), but the step that grades how many broken references they catch (`tdd-agent eval-tests --backend ollama`) wasn't run.
- **One model, small benchmark.** 15 tasks is enough to compare workflows on one model, not to make general claims. Repeats help with noise, and the report shows the spread.
- **Feeding acceptance failures back is a kind of leakage.** That's why held-out mode exists, and its numbers are reported separately (labelled held-out).
- **The local sandbox is not isolation.** It lets a solution write files on the host, use the raw `_socket` module, or reach `os.system` through object internals. The static policy catches those first, but for anything untrusted, use Docker.
- **The static policy is not a security boundary.** Python is too dynamic; the policy exists to fail fast with a clear message. Docker is the boundary.
- **A same-process attacker could, in theory, forge a test report.** The forged-report payload is caught by the test-count check and the policy, but a very determined solution that reproduced every test name could get further. The real fix would be an out-of-process oracle; it's on the list below.
- **Mock numbers mean nothing.** They exist so CI can exercise every code path; the report and charts say so loudly.
- **Function-level tasks only.** No multi-file projects, no existing codebases to modify.

## What I'd do next

1. Make repairs actually repair: detect resent code and retry at a higher temperature, or show the model its previous attempts so it can't loop.
2. Filter the Test Designer's tests before the coder sees them, e.g. drop tests that contradict the spec examples or each other.
3. Run 3 repeats with a larger model (14B locally, or Claude through `--backend anthropic`) to see whether specialised agents pay off once the Test Designer is accurate.
4. An out-of-process test oracle, so a solution can never touch the process that writes the report.
5. Tasks that modify an existing multi-file codebase, which is much closer to real engineering work.
6. Optional Project 04 from my plan: the same loop for embedded C++ controllers with GoogleTest.

## Project layout

```
src/tdd_agent/      spec parser, policy, sandboxes, backends, Test Designer, agents, engine, bench, metrics, reports, CLI
benchmark/          tasks (spec + acceptance tests), hidden references, mock replies, lock file
tests/              209 tests, including a fake Ollama server and Docker-marked sandbox tests
scripts/            laptop benchmark scripts, figures, demo GIF, Claude Code hook
results/            mutation and security results, the labelled mock demo run
assets/             figures used in this README
```
