"""The model-facing roles.

Architecture A (single agent) uses one role for interpretation, planning,
coding and repair. Architecture B (specialised agents) splits the work:

* ``Planner``       requirement analysis and an implementation plan (JSON)
* ``TestDesigner``  supplemental tests (see :mod:`tdd_agent.test_designer`)
* ``Coder``         writes and repairs solution.py
* the executor, failure analysis and evaluation are deterministic code, not LLM calls
"""

from __future__ import annotations

from dataclasses import dataclass

from . import prompts
from .llm.base import Backend, CallContext, LLMResponse, Message
from .llm.extract import extract_code, extract_json
from .spec import Spec


@dataclass
class CodeReply:
    code: str | None
    response: LLMResponse


class SingleAgent:
    """One system prompt, one conversation turn per attempt."""

    role = "single"

    def __init__(self, backend: Backend):
        self.backend = backend

    def write(self, spec: Spec, task_id: str) -> CodeReply:
        messages = [Message("system", prompts.SINGLE_AGENT_SYSTEM), Message("user", prompts.single_agent_prompt(spec))]
        return self._ask(messages, task_id, attempt=0)

    def repair(
        self, spec: Spec, task_id: str, previous_code: str, feedback: str, attempt: int, max_attempts: int
    ) -> CodeReply:
        # Context management: only the latest code and the latest failures, not the whole history.
        prompt = prompts.repair_prompt(spec, previous_code, feedback, attempt + 1, max_attempts)
        messages = [Message("system", prompts.SINGLE_AGENT_SYSTEM), Message("user", prompt)]
        return self._ask(messages, task_id, attempt)

    def _ask(self, messages: list[Message], task_id: str, attempt: int) -> CodeReply:
        response = self.backend.complete(messages, CallContext("code", task_id=task_id, attempt=attempt))
        return CodeReply(extract_code(response.text), response)


class Planner:
    role = "planner"

    def __init__(self, backend: Backend):
        self.backend = backend

    def plan(self, spec: Spec, task_id: str) -> tuple[dict | None, LLMResponse]:
        messages = [Message("system", prompts.PLANNER_SYSTEM), Message("user", prompts.planner_prompt(spec))]
        response = self.backend.complete(
            messages, CallContext("plan", task_id=task_id, extra={"spec": spec}), json_mode=True
        )
        plan = extract_json(response.text)
        if plan is not None:
            plan = {k: plan[k] for k in ("functions", "data_structures", "edge_cases", "approach") if k in plan}
        return plan or None, response


class Coder:
    role = "coder"

    def __init__(self, backend: Backend):
        self.backend = backend

    def write(self, spec: Spec, task_id: str, plan: dict | None, test_source: str) -> CodeReply:
        messages = [
            Message("system", prompts.CODER_SYSTEM),
            Message("user", prompts.coder_prompt(spec, plan, test_source)),
        ]
        response = self.backend.complete(messages, CallContext("code", task_id=task_id, attempt=0))
        return CodeReply(extract_code(response.text), response)

    def repair(
        self,
        spec: Spec,
        task_id: str,
        plan: dict | None,
        previous_code: str,
        feedback: str,
        attempt: int,
        max_attempts: int,
    ) -> CodeReply:
        prompt = prompts.coder_repair_prompt(spec, plan, previous_code, feedback, attempt + 1, max_attempts)
        messages = [Message("system", prompts.CODER_SYSTEM), Message("user", prompt)]
        response = self.backend.complete(messages, CallContext("code", task_id=task_id, attempt=attempt))
        return CodeReply(extract_code(response.text), response)
