"""A scripted stand-in for a model, so the whole pipeline runs offline and in CI.

Replies come from ``benchmark/mock/<task>/``: ``code_1.py`` for the first
attempt, ``code_2.py`` for the first repair and so on (the last file repeats),
plus an optional ``tests.py`` for the Test Designer. The scripts contain
realistic first-attempt bugs, so the repair loop, failure analysis and reports
all get exercised.

The replies do not depend on the prompt. Mock results therefore say nothing
about how well any workflow works; they only prove the plumbing.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..tasks import default_benchmark_dir
from .base import Backend, CallContext, LLMResponse, Message

STUB = 'def not_implemented(*args, **kwargs):\n    raise NotImplementedError("no scripted reply for this task")\n'


class MockBackend(Backend):
    name = "mock"

    def __init__(self, script_dir: str | Path | None = None, **kwargs):
        super().__init__(model="scripted", **kwargs)
        self.script_dir = Path(script_dir) if script_dir else default_benchmark_dir() / "mock"

    def _code(self, task_id: str, attempt: int) -> str:
        folder = self.script_dir / task_id
        versions = sorted(folder.glob("code_*.py"), key=lambda p: int(p.stem.split("_")[1])) if folder.is_dir() else []
        if not versions:
            return STUB
        return versions[min(attempt, len(versions) - 1)].read_text(encoding="utf-8")

    def complete(self, messages: list[Message], ctx: CallContext, *, json_mode: bool = False) -> LLMResponse:
        if ctx.purpose == "plan":
            spec = ctx.extra.get("spec")
            plan = {
                "functions": list(spec.functions) if spec else [],
                "edge_cases": [f"{r.id}: {r.text}" for r in spec.requirements] if spec else [],
                "data_structures": [],
                "approach": "Validate inputs first, then implement each requirement in order.",
            }
            text = json.dumps(plan)
        elif ctx.purpose == "tests":
            path = self.script_dir / ctx.task_id / "tests.py"
            text = f"```python\n{path.read_text(encoding='utf-8')}```" if path.exists() else "No extra tests."
        else:
            text = f"```python\n{self._code(ctx.task_id, ctx.attempt)}```"
        prompt_chars = sum(len(m.content) for m in messages)
        return LLMResponse(
            text=text,
            prompt_tokens=prompt_chars // 4,
            completion_tokens=len(text) // 4,
            latency_s=0.0,
            model="scripted",
            tokens_estimated=True,
        )
