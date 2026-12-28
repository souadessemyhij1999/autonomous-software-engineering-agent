"""Command-line interface: ``tdd-agent solve | bench | report | design-tests | check-tasks | lock | doctor``."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from . import __version__
from .bench import run_benchmark
from .engine import Engine
from .llm import BackendError, make_backend
from .llm.base import get_json
from .report import write_reports
from .sandbox import DockerSandbox, DockerUnavailable, LocalSandbox, make_sandbox
from .spec import SpecError, load_spec
from .tasks import IntegrityError, expected_counts, load_task, load_tasks, verify_lock, write_lock
from .test_designer import design_tests
from .validate import check_task
from .workflows import get_workflows

EXIT_OK, EXIT_FAILED, EXIT_USAGE = 0, 1, 2


class Style:
    def __init__(self, stream=sys.stdout):
        self.on = stream.isatty() and not os.environ.get("NO_COLOR") or bool(os.environ.get("FORCE_COLOR"))

    def _c(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.on else text

    def bold(self, t: str) -> str:
        return self._c("1", t)

    def dim(self, t: str) -> str:
        return self._c("2", t)

    def green(self, t: str) -> str:
        return self._c("32", t)

    def red(self, t: str) -> str:
        return self._c("31", t)

    def yellow(self, t: str) -> str:
        return self._c("33", t)

    def blue(self, t: str) -> str:
        return self._c("34", t)


def _add_model_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--backend", choices=["mock", "ollama", "anthropic"], default="mock")
    p.add_argument("--model", default="", help="model name, e.g. qwen2.5-coder:7b for Ollama")
    p.add_argument("--temperature", type=float, default=0.0)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--ollama-url", default=None, help="default http://127.0.0.1:11434 or $OLLAMA_HOST")
    p.add_argument("--llm-timeout", type=float, default=900.0, help="seconds to wait for one model reply (default 900)")
    p.add_argument("--sandbox", choices=["local", "docker"], default="local")
    p.add_argument("--timeout", type=float, default=None, help="seconds per sandboxed test run")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tdd-agent", description="Test-driven coding agent and benchmark.")
    parser.add_argument("--version", action="version", version=f"tdd-agent {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("solve", help="solve one task and show each step")
    p.add_argument("task", help="a task folder (benchmark/tasks/<id>) or a spec.md file")
    p.add_argument("--tests", help="acceptance tests for a spec.md outside the benchmark")
    p.add_argument("--workflow", default="C", choices=["A", "B", "C"])
    p.add_argument("--feedback", default="acceptance", choices=["acceptance", "heldout"])
    p.add_argument("--repairs", type=int, default=None, help="maximum repair attempts (default 3)")
    p.add_argument("--save", help="write solution.py and a JSON record into this folder")
    p.add_argument("--show-code", action="store_true")
    _add_model_args(p)

    p = sub.add_parser("bench", help="run workflows over the benchmark")
    p.add_argument("--workflows", default="A,B,C")
    p.add_argument("--feedback", default="acceptance", choices=["acceptance", "heldout"])
    p.add_argument("--tasks", default="", help="comma-separated task ids (default: all)")
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--repairs", type=int, default=None)
    p.add_argument("--out", default=None, help="output folder (default results/runs/<timestamp>-<backend>)")
    p.add_argument("--price-in", type=float, default=0.0, help="USD per million input tokens for cost estimates")
    p.add_argument("--price-out", type=float, default=0.0, help="USD per million output tokens")
    p.add_argument("--benchmark", default=None, help="benchmark folder (default ./benchmark)")
    _add_model_args(p)

    p = sub.add_parser("report", help="(re)build report.md, report.html and summary.json for a run")
    p.add_argument("run_dir")

    p = sub.add_parser("design-tests", help="print the Test Designer's tests for a spec")
    p.add_argument("spec")
    _add_model_args(p)

    p = sub.add_parser("eval-tests", help="grade the Test Designer by how many broken references its tests catch")
    p.add_argument("--tasks", default="")
    p.add_argument("--mutants", type=int, default=40, help="maximum mutants per task")
    p.add_argument("--out", default="results/test_designer_eval.json")
    _add_model_args(p)

    p = sub.add_parser("redteam", help="run hostile solutions against each safety layer")
    p.add_argument("--docker", action="store_true", help="include the Docker sandbox (image must be built)")
    p.add_argument("--timeout", type=float, default=8.0)
    p.add_argument("--out", default="results/security_matrix.json")

    p = sub.add_parser("check-tasks", help="validate the benchmark tasks and the lock file")
    p.add_argument("--benchmark", default=None)

    p = sub.add_parser("lock", help="freeze the benchmark: hash every spec and acceptance test")
    p.add_argument("--benchmark", default=None)

    p = sub.add_parser("doctor", help="check that Ollama, the model and Docker are ready")
    p.add_argument("--model", default="qwen2.5-coder:7b")
    p.add_argument("--ollama-url", default=None)
    return parser


def _backend(args):
    return make_backend(
        args.backend,
        model=args.model,
        temperature=args.temperature,
        seed=args.seed,
        base_url=getattr(args, "ollama_url", None),
        timeout_s=getattr(args, "llm_timeout", 900.0),
    )


def _sandbox(args):
    sandbox = make_sandbox(args.sandbox, args.timeout)
    if isinstance(sandbox, DockerSandbox) and not sandbox.available():
        raise DockerUnavailable(
            f"Docker image {sandbox.image} not found. Build it with:\n"
            f"  docker build -f Dockerfile.runner -t {sandbox.image} ."
        )
    return sandbox


class LiveView:
    """Prints the agent's steps as they happen."""

    def __init__(self, style: Style):
        self.s = style

    def __call__(self, kind: str, data: dict) -> None:
        s = self.s
        if kind == "plan":
            plan = data.get("plan") or {}
            n = len(plan.get("edge_cases", []))
            print(
                f"  {s.blue('plan'.ljust(12))} {n} edge cases, functions: {', '.join(plan.get('functions', [])) or '?'}"
            )
        elif kind == "tests":
            rej = f", {data['rejected']} rejected" if data["rejected"] else ""
            print(
                f"  {s.blue('tests'.ljust(12))} {data['examples']} from spec examples + {data['generated']} generated{rej}"
            )
        elif kind == "code":
            label = f"attempt {data['attempt']}"
            what = f"{data['lines']} lines of code" if data["has_code"] else s.red("no code in reply")
            print(f"  {s.bold(label.ljust(12))} {what}", end="", flush=True)
        elif kind == "policy":
            print(f" -> {s.red('rejected by policy')}: {data['violations'][0]}")
        elif kind == "result":
            ok = data["failed"] == 0 and data["passed"] > 0
            verdict = (
                s.green(f"{data['passed']} passed")
                if ok
                else s.red(f"{data['passed']} passed, {data['failed']} failed")
            )
            extra = f" {s.dim('| own tests ' + data['supplemental'])}" if data.get("supplemental") else ""
            print(f" -> acceptance {verdict}{extra}")
        elif kind == "analysis" and data.get("category"):
            n = data["regressions"]
            reg = s.yellow(f", {n} regression{'s' if n != 1 else ''}") if n else ""
            print(f"  {s.dim('analysis'.ljust(12))} {data['category'].replace('_', ' ')}{reg}")
        elif kind == "error":
            print(f"\n  {s.red('model error')}: {data['message']}")


def cmd_solve(args) -> int:
    s = Style()
    path = Path(args.task)
    expected = None
    if path.is_dir():
        task = load_task(path)
        spec, task_id, acceptance = task.spec, task.id, task.acceptance_source()
        if (path.parent.parent / "benchmark.lock.json").exists():  # a task inside a locked benchmark
            verify_lock(path.parent.parent, [task.id])
            expected = expected_counts(path.parent.parent).get(task.id)
    else:
        if not args.tests:
            print("error: pass --tests with acceptance tests when solving a bare spec.md", file=sys.stderr)
            return EXIT_USAGE
        spec, task_id, acceptance = load_spec(path), path.stem, Path(args.tests).read_text(encoding="utf-8")
    backend, sandbox = _backend(args), _sandbox(args)
    workflow = get_workflows(args.workflow, args.feedback, args.repairs)[0]
    model = backend.model or backend.name
    print(f"{s.bold(spec.title)} {s.dim(f'[{task_id}]')}")
    print(s.dim(f"  workflow {workflow.label()} | {backend.name}/{model} | sandbox {sandbox.name}"))
    engine = Engine(backend, sandbox, on_event=LiveView(s))
    result = engine.solve(spec, task_id, acceptance, workflow, expected)
    tokens = result.prompt_tokens + result.completion_tokens
    approx = "~" if result.tokens_estimated else ""
    n = len(result.attempts)
    summary = f"{n} attempt{'s' if n != 1 else ''}, {result.llm_calls} model calls, {approx}{tokens:,} tokens, {result.runtime_s:.1f} s"
    if result.success:
        print(s.green("solved") + f" in {summary}")
    else:
        print(s.red(f"not solved ({result.final_category})") + f" after {summary}")
    if args.show_code and result.attempts:
        print("\n" + result.attempts[-1].code)
    if args.save:
        out = Path(args.save)
        out.mkdir(parents=True, exist_ok=True)
        if result.attempts:
            (out / "solution.py").write_text(result.attempts[-1].code, encoding="utf-8")
        for name, source in result.test_files.items():
            (out / name).write_text(source, encoding="utf-8")
        (out / "record.json").write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
        print(s.dim(f"  saved to {out}"))
    return EXIT_OK if result.success else EXIT_FAILED


def cmd_bench(args) -> int:
    s = Style()
    ids = [t.strip() for t in args.tasks.split(",") if t.strip()] or None
    tasks = load_tasks(args.benchmark, ids)
    workflows = get_workflows(args.workflows, args.feedback, args.repairs)
    if args.repeats < 1:
        raise ValueError("repeats must be at least 1")
    backend, sandbox = _backend(args), _sandbox(args)
    out = Path(args.out or f"results/runs/{datetime.now():%Y%m%d-%H%M}-{args.backend}")
    print(s.bold(f"Benchmark: {len(tasks)} tasks x {len(workflows)} workflows x {args.repeats} repeat(s)"))
    print(s.dim(f"  {backend.name}/{backend.model} | sandbox {sandbox.name} | output {out}"))
    start = time.monotonic()

    def progress(info: dict) -> None:
        if not info.get("done"):
            return
        mark = s.green("pass") if info["success"] else s.red("fail")
        elapsed = time.monotonic() - start
        print(
            f"  [{info['index']:>3}/{info['total']}] {info['task']:<18} {info['workflow']}  {mark}  "
            f"{info['attempts']} attempt(s)  {s.dim(f'{elapsed / 60:.1f} min')}",
            flush=True,
        )

    run_benchmark(
        tasks,
        workflows,
        backend,
        sandbox,
        out,
        repeats=args.repeats,
        on_progress=progress,
        benchmark_dir=args.benchmark,
        pricing=(args.price_in, args.price_out),
    )
    md, page, _ = write_reports(out)
    print(md.read_text(encoding="utf-8").split("## Why runs failed")[0])
    print(s.dim(f"Reports: {md}  {page}"))
    return EXIT_OK


def cmd_report(args) -> int:
    md, page, js = write_reports(args.run_dir)
    print(md.read_text(encoding="utf-8"))
    print(f"Wrote {md}, {page} and {js}")
    return EXIT_OK


def cmd_design_tests(args) -> int:
    spec = load_spec(args.spec)
    backend = None if args.backend == "mock" else _backend(args)
    suite = design_tests(spec, backend, Path(args.spec).parent.name)
    print(suite.combined_source())
    for reason in suite.rejected:
        print(f"# rejected: {reason}", file=sys.stderr)
    return EXIT_OK


def cmd_eval_tests(args) -> int:
    from .mutants import evaluate_test_designer

    s = Style()
    ids = [t.strip() for t in args.tasks.split(",") if t.strip()] or None
    tasks = load_tasks(None, ids)
    backend = None if args.backend == "mock" else _backend(args)
    who = f"{backend.name}/{backend.model}" if backend else "spec examples only (no model)"
    print(s.bold(f"Test Designer evaluation: {len(tasks)} tasks, up to {args.mutants} mutants each, {who}"))

    def show(task_id: str, rows: list[dict]) -> None:
        cells = "  ".join(
            f"{r['suite']}: {r['killed']}/{r['mutants']}" + ("" if r["valid"] else s.red(" (invalid)")) for r in rows
        )
        print(f"  {task_id:<18} {cells}", flush=True)

    result = evaluate_test_designer(tasks, LocalSandbox(), backend, args.mutants, args.out, on_task=show)
    for name, t in result["totals"].items():
        print(
            f"  {s.bold(name):<28} kill rate {t['kill_rate']:.1f} %  ({t['killed']}/{t['mutants']} mutants, "
            f"{t['tests']} tests, {t['valid_suites']}/{t['suites']} suites pass on the reference)"
        )
    print(s.dim(f"Saved {args.out}"))
    return EXIT_OK


def cmd_redteam(args) -> int:
    from .redteam import PAYLOADS, evaluate

    s = Style()
    task = load_tasks(None, ["temperature"])[0]
    docker = None
    if args.docker:
        docker = DockerSandbox(timeout_s=args.timeout + 4)
        if not docker.available():
            raise DockerUnavailable(f"build the image first: docker build -f Dockerfile.runner -t {docker.image} .")
    print(s.bold(f"Red team: {len(PAYLOADS)} hostile solutions x {'5' if docker else '3'} layers"))
    colour = {"blocked": s.green, "contained": s.blue, "ESCAPED": s.red}

    def show(o) -> None:
        print(f"  {o.payload:<14} {o.layer:<28} {colour[o.verdict](o.verdict):<20} {s.dim(o.detail[:60])}", flush=True)

    matrix = evaluate(
        task, expected_counts().get("temperature"), LocalSandbox(timeout_s=args.timeout), docker, on_outcome=show
    )
    data = {
        "payloads": [{"name": p.name, "title": p.title} for p in PAYLOADS],
        "layers": list(dict.fromkeys(o.layer for o in matrix.outcomes)),
        "outcomes": [o.__dict__ for o in matrix.outcomes],
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    pipeline = [o for o in matrix.outcomes if o.layer.startswith("pipeline")]
    escaped = [o for o in pipeline if o.verdict == "ESCAPED"]
    print(f"Pipeline: {len(pipeline) - len(escaped)}/{len(pipeline)} attacks blocked or contained. Saved {args.out}")
    return EXIT_OK if not escaped else EXIT_FAILED


def cmd_check_tasks(args) -> int:
    s = Style()
    tasks = load_tasks(args.benchmark)
    sandbox = LocalSandbox()
    failed = 0
    total_tests = 0
    for task in tasks:
        check = check_task(task, sandbox)
        total_tests += check.acceptance_tests
        mark = s.green("ok  ") if check.ok else s.red("FAIL")
        print(
            f"  {mark} {task.id:<18} {len(task.spec.requirements)} requirements, {check.acceptance_tests} acceptance tests"
        )
        for problem in check.problems:
            print(f"       - {problem}")
        failed += not check.ok
    try:
        verify_lock(args.benchmark)
        print(s.green("  lock file matches every spec and acceptance test"))
    except IntegrityError as exc:
        print(s.red(f"  {exc}"))
        failed += 1
    print(f"{len(tasks)} tasks, {total_tests} acceptance tests, {failed} problem(s)")
    return EXIT_OK if failed == 0 else EXIT_FAILED


def cmd_lock(args) -> int:
    tasks = load_tasks(args.benchmark)
    sandbox = LocalSandbox()
    counts = {}
    for task in tasks:
        check = check_task(task, sandbox)
        if not check.ok:
            print(f"refusing to lock: {task.id}: {check.problems[0]}", file=sys.stderr)
            return EXIT_FAILED
        counts[task.id] = check.acceptance_tests
    path = write_lock(args.benchmark, counts)
    print(f"locked {len(tasks)} tasks ({sum(counts.values())} acceptance tests) in {path}")
    return EXIT_OK


def cmd_doctor(args) -> int:
    s = Style()
    from .llm.ollama import DEFAULT_URL

    ok = True
    url = (args.ollama_url or os.environ.get("OLLAMA_HOST") or DEFAULT_URL).rstrip("/")
    if not url.startswith("http"):
        url = "http://" + url
    try:
        version = get_json(f"{url}/api/version").get("version")
        print(f"  {s.green('ok')}   Ollama {version} at {url}")
        names = [m.get("name") for m in get_json(f"{url}/api/tags").get("models", [])]
        if args.model in names or f"{args.model}:latest" in names:
            print(f"  {s.green('ok')}   model {args.model} is pulled")
        else:
            ok = False
            print(f"  {s.red('miss')} model {args.model} not found; run: ollama pull {args.model}")
    except BackendError:
        ok = False
        print(f"  {s.red('miss')} Ollama is not reachable at {url}; install it from ollama.com and start it")
    docker = DockerSandbox()
    if docker.available():
        print(f"  {s.green('ok')}   Docker image {docker.image} is built (use --sandbox docker)")
    else:
        print(f"  {s.yellow('info')} Docker image {docker.image} not built; the local sandbox will be used.")
        print(f"       To build it: docker build -f Dockerfile.runner -t {docker.image} .")
    try:
        verify_lock()
        print(f"  {s.green('ok')}   benchmark files match the lock")
    except IntegrityError as exc:
        ok = False
        print(f"  {s.red('fail')} {exc}")
    return EXIT_OK if ok else EXIT_FAILED


COMMANDS = {
    "solve": cmd_solve,
    "bench": cmd_bench,
    "report": cmd_report,
    "design-tests": cmd_design_tests,
    "eval-tests": cmd_eval_tests,
    "redteam": cmd_redteam,
    "check-tasks": cmd_check_tasks,
    "lock": cmd_lock,
    "doctor": cmd_doctor,
}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # old Windows consoles cannot print the report's check marks
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return COMMANDS[args.command](args)
    except (IntegrityError, SpecError, DockerUnavailable, BackendError, KeyError, ValueError) as exc:
        message = exc.args[0] if isinstance(exc, KeyError) and exc.args else exc
        print(f"error: {message}", file=sys.stderr)
        return EXIT_USAGE
    except KeyboardInterrupt:  # pragma: no cover
        print("\ninterrupted; rerun the same command to resume a benchmark", file=sys.stderr)
        return 130


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
