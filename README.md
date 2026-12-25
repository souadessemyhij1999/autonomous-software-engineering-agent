# Requirements-to-Code Agent with Test-Driven Validation

**Educational, independent project. Not affiliated with or built for BSH.**

## Why this matches the job
Converts written requirements into Python implementations, executes independent acceptance tests, feeds test errors back into an agent, and records task success, retries and elapsed time. Includes deterministic mock mode and optional local Ollama LLM mode.

## Prerequisites
- Python 3.12+ and Docker Desktop/Engine running.
- No API key for mock mode.

## Setup
From the project directory:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q tests
docker build -f Dockerfile.runner -t bsh-tdd-pytest:local .
python -m agent.pipeline --backend mock
```

Expected: all project unit tests pass; both benchmark tasks fail on the first attempt and pass on the second. `reports/results.json` contains their attempt-level feedback.

## Optional local AI instead of demonstration backend
Install Ollama from its official website. Download a local coding model (sufficient RAM/disk required) and start the Ollama service. Example:

```bash
ollama pull qwen2.5-coder:7b
python -m agent.pipeline --backend ollama --model qwen2.5-coder:7b
```

Model downloads and hardware requirements vary; local runs are not guaranteed to solve all tasks. Model output is **not** executed on the host. Docker runs with network disabled, a read-only filesystem, a non-root user, resource limits and a time limit. Docker isolation mitigates but does not eliminate the risks of untrusted code; use a disposable machine or VM for higher assurance.

## Learning progression
1. Open a spec in `benchmark/tasks/*/requirements.md` and explain the required behavior.
2. Open `test_solution.py` and identify boundary cases and failure conditions.
3. Run mock baseline (`--attempts 1`): see failures and inspect `reports/results.json`.
4. Run mock agent (`--attempts 3`): verify repair succeeds.
5. Run Ollama model. Compare success rate, number of attempts and runtime; repeat across more tasks and seeds.
6. Add 10–20 **new** benchmark tasks with independent acceptance tests and realistic edge cases.
7. Introduce structured planning and a model that generates *additional* tests without editing the acceptance tests.
8. Record model, version, prompt, hardware, experiment date and limitations.

## Benchmarks
- Task success rate = tasks passing independent acceptance tests / all tasks.
- First-pass success = tasks passing on attempt 1 / all tasks.
- Mean attempts = attempts / task.
- Runtime = elapsed wall time per task.
- Token and API cost metrics require provider usage metadata and are intentionally not invented here.

## Security limitations
- Never run untrusted generated code directly on the host.
- The independent test files are mounted read-only. The agent cannot modify them through its workspace.
- The local runner uses a locked-down Docker container; do not enable privileged mode or network access.
- AI coding assistants may still modify other repository files if granted broad access. Keep the experiment in a disposable copy.

## Interview explanation
Requirement -> Python implementation -> isolated acceptance-test run -> error feedback -> corrected code -> benchmark report. Explain the baseline, the repair strategy, the containment strategy, what was measured and what failed.
