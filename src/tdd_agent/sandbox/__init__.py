from .base import Sandbox
from .docker import DockerSandbox, DockerUnavailable
from .local import LocalSandbox
from .results import RunResult, TestCaseResult


def make_sandbox(kind: str, timeout_s: float | None = None) -> Sandbox:
    if kind == "local":
        return LocalSandbox(timeout_s=timeout_s or 20.0)
    if kind == "docker":
        return DockerSandbox(timeout_s=timeout_s or 30.0)
    raise ValueError(f"unknown sandbox: {kind} (choose local or docker)")


__all__ = [
    "DockerSandbox",
    "DockerUnavailable",
    "LocalSandbox",
    "RunResult",
    "Sandbox",
    "TestCaseResult",
    "make_sandbox",
]
