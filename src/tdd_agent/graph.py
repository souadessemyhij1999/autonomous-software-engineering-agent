"""A tiny explicit state graph, in the spirit of LangGraph but with no dependency.

Nodes are functions that take the shared state and return the name of the next
node. Keeping the transitions explicit makes the agent easy to trace: every run
records the path it took, which ends up in the report and in the live CLI.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Generic, TypeVar

S = TypeVar("S")
END = "END"


class GraphError(RuntimeError):
    pass


@dataclass
class Graph(Generic[S]):
    start: str
    nodes: dict[str, Callable[[S], str]] = field(default_factory=dict)
    max_steps: int = 100

    def add(self, name: str, fn: Callable[[S], str]) -> Graph[S]:
        if name == END or name in self.nodes:
            raise GraphError(f"bad or duplicate node name: {name}")
        self.nodes[name] = fn
        return self

    def run(self, state: S, on_step: Callable[[str], None] | None = None) -> list[str]:
        """Walk the graph from ``start`` until a node returns END. Returns the visited path."""
        path: list[str] = []
        current = self.start
        while current != END:
            if current not in self.nodes:
                raise GraphError(f"transition to unknown node: {current}")
            if len(path) >= self.max_steps:
                raise GraphError(f"graph did not finish within {self.max_steps} steps: {' > '.join(path[-6:])}")
            path.append(current)
            if on_step:
                on_step(current)
            current = self.nodes[current](state)
        return path
