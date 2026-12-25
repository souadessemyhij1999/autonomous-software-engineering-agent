"""The three workflows compared in the benchmark."""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Workflow:
    key: str
    name: str
    architecture: str  # single | specialised
    max_repairs: int
    feedback: str = "acceptance"  # acceptance | heldout

    @property
    def max_attempts(self) -> int:
        return 1 + self.max_repairs

    def with_feedback(self, feedback: str) -> Workflow:
        if feedback not in ("acceptance", "heldout"):
            raise ValueError(f"unknown feedback mode: {feedback}")
        return replace(self, feedback=feedback)

    def label(self) -> str:
        suffix = " (held-out)" if self.feedback == "heldout" else ""
        return f"{self.key}: {self.name}{suffix}"


WORKFLOWS = {
    "A": Workflow("A", "single pass", "single", max_repairs=0),
    "B": Workflow("B", "single agent + 3 repairs", "single", max_repairs=3),
    "C": Workflow("C", "specialised agents + tests + 3 repairs", "specialised", max_repairs=3),
}


def get_workflows(
    keys: str | list[str], feedback: str = "acceptance", max_repairs: int | None = None
) -> list[Workflow]:
    if isinstance(keys, str):
        keys = [k.strip().upper() for k in keys.split(",") if k.strip()]
    unknown = [k for k in keys if k not in WORKFLOWS]
    if unknown:
        raise ValueError(f"unknown workflow(s): {', '.join(unknown)} (choose from A, B, C)")
    chosen = [WORKFLOWS[k].with_feedback(feedback) for k in keys]
    if max_repairs is not None:
        if not 0 <= max_repairs <= 10:
            raise ValueError("max repairs must be between 0 and 10")
        chosen = [w if w.key == "A" else replace(w, max_repairs=max_repairs) for w in chosen]
    return chosen
