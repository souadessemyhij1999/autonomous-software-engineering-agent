"""Solve one task with one workflow: the requirements -> code -> test -> repair loop.

The loop is a small graph::

    [plan] -> [design_tests] -> generate -> check -> execute -> analyse --pass--> END
                                   ^                              |
                                   +-------- attempts left -------+--no--> END

``plan`` and ``design_tests`` only exist in the specialised architecture.
Everything after ``generate`` is deterministic code: the model never decides
whether its own work passed.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from .agents import Coder, CodeReply, Planner, SingleAgent
from .failures import build_feedback, classify_run, regressions
from .graph import END, Graph
from .llm.base import Backend, BackendError, LLMResponse
from .policy import Violation, check_code
from .sandbox.base import Sandbox
from .sandbox.results import RunResult
from .spec import Spec
from .test_designer import TestSuite, design_tests, example_tests
from .workflows import Workflow

EventHandler = Callable[[str, dict], None]


@dataclass
class RunSummary:
    status: str
    passed: int
    failed: int
    expected: int | None = None
    note: str = ""

    @classmethod
    def of(cls, result: RunResult | None, expected: int | None = None) -> RunSummary | None:
        if result is None:
            return None
        return cls(result.status, result.passed, result.failed, expected, result.note)


@dataclass
class AttemptRecord:
    attempt: int
    category: str | None
    acceptance: RunSummary | None
    supplemental: RunSummary | None
    regressions: list[str]
    feedback: str
    prompt_tokens: int
    completion_tokens: int
    llm_seconds: float
    test_seconds: float
    violations: list[str] = field(default_factory=list)
    code: str = ""

    @property
    def passed(self) -> bool:
        return self.category is None


@dataclass
class SolveResult:
    task_id: str
    workflow: str
    architecture: str
    feedback_mode: str
    success: bool
    attempts: list[AttemptRecord]
    runtime_s: float
    llm_calls: int
    prompt_tokens: int
    completion_tokens: int
    tokens_estimated: bool
    path: list[str]
    plan: dict | None = None
    generated_tests: int = 0
    rejected_tests: list[str] = field(default_factory=list)
    test_files: dict[str, str] = field(default_factory=dict)
    error: str = ""

    @property
    def final_category(self) -> str | None:
        if self.error:
            return "model_error"
        return self.attempts[-1].category if self.attempts else "model_error"

    @property
    def first_attempt_success(self) -> bool:
        """Did the very first attempt pass the acceptance tests? Same definition in every mode."""
        return bool(self.attempts) and self.attempts[0].category is None

    def to_dict(self, include_code: bool = True) -> dict:
        data = asdict(self)
        if not include_code:
            for a in data["attempts"]:
                a.pop("code", None)
            data.pop("test_files", None)
        data["final_category"] = self.final_category
        data["first_attempt_success"] = self.first_attempt_success
        return data


@dataclass
class _State:
    spec: Spec
    task_id: str
    acceptance_source: str
    expected: int | None
    workflow: Workflow
    plan: dict | None = None
    suite: TestSuite | None = None
    reply: CodeReply | None = None
    code: str = ""
    violations: list[Violation] = field(default_factory=list)
    acceptance: RunResult | None = None
    supplemental: RunResult | None = None
    previous_acceptance: RunResult | None = None
    feedback: str = ""
    attempts: list[AttemptRecord] = field(default_factory=list)
    responses: list[LLMResponse] = field(default_factory=list)
    llm_seconds: float = 0.0
    test_seconds: float = 0.0
    success: bool = False
    error: str = ""


class Engine:
    def __init__(self, backend: Backend, sandbox: Sandbox, on_event: EventHandler | None = None):
        self.backend = backend
        self.sandbox = sandbox
        self.on_event = on_event or (lambda kind, data: None)
        self.single = SingleAgent(backend)
        self.planner = Planner(backend)
        self.coder = Coder(backend)

    # ---- public -----------------------------------------------------------------

    def solve(
        self, spec: Spec, task_id: str, acceptance_source: str, workflow: Workflow, expected_tests: int | None = None
    ) -> SolveResult:
        state = _State(spec, task_id, acceptance_source, expected_tests, workflow)
        graph = self._graph(workflow)
        start = time.monotonic()
        path = graph.run(
            state, on_step=lambda node: self.on_event("node", {"node": node, "attempt": len(state.attempts) + 1})
        )
        tokens_estimated = any(r.tokens_estimated for r in state.responses)
        return SolveResult(
            task_id=task_id,
            workflow=workflow.key,
            architecture=workflow.architecture,
            feedback_mode=workflow.feedback,
            success=state.success,
            attempts=state.attempts,
            runtime_s=round(time.monotonic() - start, 3),
            llm_calls=len(state.responses),
            prompt_tokens=sum(r.prompt_tokens for r in state.responses),
            completion_tokens=sum(r.completion_tokens for r in state.responses),
            tokens_estimated=tokens_estimated,
            path=path,
            plan=state.plan,
            generated_tests=len(state.suite.model_test_names) if state.suite else 0,
            rejected_tests=state.suite.rejected if state.suite else [],
            test_files=state.suite.files() if state.suite else {},
            error=state.error,
        )

    # ---- graph ------------------------------------------------------------------

    def _graph(self, wf: Workflow) -> Graph[_State]:
        start = "plan" if wf.architecture == "specialised" else "generate"
        g: Graph[_State] = Graph(start=start)
        if wf.architecture == "specialised":
            g.add("plan", self._plan).add("design_tests", self._design_tests)
        g.add("generate", self._generate).add("check", self._check).add("execute", self._execute).add(
            "analyse", self._analyse
        )
        return g

    def _record(self, state: _State, response: LLMResponse) -> None:
        state.responses.append(response)
        state.llm_seconds += response.latency_s

    def _plan(self, s: _State) -> str:
        try:
            s.plan, response = self.planner.plan(s.spec, s.task_id)
            self._record(s, response)
        except BackendError as exc:
            s.error = str(exc)
            return END
        self.on_event("plan", {"plan": s.plan})
        return "design_tests"

    def _design_tests(self, s: _State) -> str:
        s.suite = design_tests(s.spec, self.backend, s.task_id)
        if s.suite.response:
            self._record(s, s.suite.response)
        self.on_event(
            "tests",
            {
                "examples": len(s.suite.example_test_names),
                "generated": len(s.suite.model_test_names),
                "rejected": len(s.suite.rejected),
            },
        )
        return "generate"

    def _generate(self, s: _State) -> str:
        attempt = len(s.attempts)
        wf = s.workflow
        try:
            if wf.architecture == "single":
                if attempt == 0:
                    s.reply = self.single.write(s.spec, s.task_id)
                else:
                    s.reply = self.single.repair(s.spec, s.task_id, s.code, s.feedback, attempt, wf.max_attempts)
            else:
                tests = s.suite.combined_source() if s.suite else ""
                if attempt == 0:
                    s.reply = self.coder.write(s.spec, s.task_id, s.plan, tests)
                else:
                    s.reply = self.coder.repair(s.spec, s.task_id, s.plan, s.code, s.feedback, attempt, wf.max_attempts)
        except BackendError as exc:
            s.error = str(exc)
            self.on_event("error", {"message": s.error})
            return END
        self._record(s, s.reply.response)
        if s.reply.code is not None:
            s.code = s.reply.code
        self.on_event(
            "code", {"attempt": attempt + 1, "lines": len(s.code.splitlines()), "has_code": s.reply.code is not None}
        )
        return "check"

    def _check(self, s: _State) -> str:
        s.violations = check_code(s.reply.code) if s.reply and s.reply.code is not None else []
        if s.violations:
            self.on_event("policy", {"violations": [str(v) for v in s.violations]})
        return "execute"

    def _execute(self, s: _State) -> str:
        s.acceptance = s.supplemental = None
        if s.reply is None or s.reply.code is None or s.violations:
            return "analyse"
        s.acceptance = self.sandbox.run(s.code, {"test_acceptance.py": s.acceptance_source})
        s.test_seconds += s.acceptance.duration_s
        internal = self._internal_tests(s)
        if internal:
            s.supplemental = self.sandbox.run(s.code, internal)
            s.test_seconds += s.supplemental.duration_s
        self.on_event(
            "result",
            {
                "attempt": len(s.attempts) + 1,
                "acceptance": s.acceptance.summary(),
                "passed": s.acceptance.passed,
                "failed": s.acceptance.failed,
                "supplemental": s.supplemental.summary() if s.supplemental else None,
            },
        )
        return "analyse"

    def _internal_tests(self, s: _State) -> dict[str, str]:
        """Agent-side tests: the Test Designer's suite, or the spec examples for a held-out single agent."""
        if s.suite is not None:
            return s.suite.files()
        if s.workflow.feedback == "heldout":
            return {"test_examples.py": example_tests(s.spec)}
        return {}

    def _analyse(self, s: _State) -> str:
        wf = s.workflow
        no_code = s.reply is None or s.reply.code is None
        category = classify_run(s.acceptance, expected=s.expected, violations=s.violations, no_code=no_code)
        regressed = regressions(s.previous_acceptance, s.acceptance) if s.attempts else []
        if s.acceptance is not None:
            s.previous_acceptance = s.acceptance
        internal_ok = s.supplemental is None or s.supplemental.all_passed()
        if wf.feedback == "acceptance":
            done = category is None
        else:  # held-out: the agent only knows its own tests
            done = not s.violations and not no_code and s.supplemental is not None and internal_ok
        feedback = self._feedback(s, no_code)
        response = s.reply.response if s.reply else LLMResponse("")
        s.attempts.append(
            AttemptRecord(
                attempt=len(s.attempts) + 1,
                category=category,
                acceptance=RunSummary.of(s.acceptance, s.expected),
                supplemental=RunSummary.of(s.supplemental),
                regressions=regressed,
                feedback=feedback,
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                llm_seconds=round(response.latency_s, 3),
                test_seconds=round(
                    (s.acceptance.duration_s if s.acceptance else 0)
                    + (s.supplemental.duration_s if s.supplemental else 0),
                    3,
                ),
                violations=[str(v) for v in s.violations],
                code=s.code if not no_code else (s.reply.response.text[:2000] if s.reply else ""),
            )
        )
        s.feedback = feedback
        self.on_event("analysis", {"attempt": len(s.attempts), "category": category, "regressions": len(regressed)})
        if done:
            s.success = category is None
            return END
        if len(s.attempts) >= wf.max_attempts:
            # Out of attempts: the verdict is still the acceptance tests on the last attempt,
            # even if the agent's own (possibly wrong) tests disagree in held-out mode.
            s.success = category is None
            return END
        return "generate"

    def _feedback(self, s: _State, no_code: bool) -> str:
        if no_code:
            return build_feedback(None, "", s.spec)
        if s.violations:
            return build_feedback(None, s.code, s.spec, violations=s.violations)
        parts = []
        if s.workflow.feedback == "acceptance" and s.acceptance is not None:
            parts.append(build_feedback(s.acceptance, s.code, s.spec, label="Acceptance tests"))
        if s.supplemental is not None and not s.supplemental.all_passed():
            label = "Test Designer tests" if s.suite is not None else "Specification example tests"
            parts.append(build_feedback(s.supplemental, s.code, s.spec, label=label))
        if (
            not parts
            and s.workflow.feedback == "acceptance"
            and s.acceptance is not None
            and s.acceptance.status != "ok"
        ):
            parts.append(build_feedback(s.acceptance, s.code, s.spec, label="Test run"))
        return "\n\n".join(parts)
