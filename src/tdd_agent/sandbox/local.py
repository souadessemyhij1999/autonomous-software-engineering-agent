"""Run pytest in a throwaway folder with resource limits.

Good enough for development and CI on trusted tasks. It is not real isolation:
the child process runs as the same user and can see the same filesystem. Use
:class:`DockerSandbox` for anything you would not run on your own laptop.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from .base import MAX_OUTPUT_CHARS, Sandbox, pytest_args
from .results import RunResult, parse_junit

try:  # POSIX only
    import resource
except ImportError:  # pragma: no cover - Windows
    resource = None  # type: ignore[assignment]

MEMORY_LIMIT_BYTES = 1024 * 1024 * 1024
FILE_SIZE_LIMIT_BYTES = 8 * 1024 * 1024


def _clean_env(work: Path) -> dict[str, str]:
    """A minimal environment: no API keys, tokens or proxies leak into model code."""
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(work),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONIOENCODING": "utf-8",
        "NO_COLOR": "1",
    }
    if os.name == "nt":  # pragma: no cover
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    return env


class LocalSandbox(Sandbox):
    name = "local"

    def __init__(self, timeout_s: float = 20.0, cpu_seconds: int = 15):
        super().__init__(timeout_s)
        self.cpu_seconds = cpu_seconds

    def _limits(self) -> None:  # runs in the child between fork and exec
        if resource is None:  # pragma: no cover
            return
        cpu = self.cpu_seconds
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES))
        try:
            resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
        except (ValueError, OSError):  # pragma: no cover - macOS does not support RLIMIT_AS
            pass
        if hasattr(resource, "RLIMIT_NPROC"):
            try:
                resource.setrlimit(resource.RLIMIT_NPROC, (256, 256))
            except (ValueError, OSError):  # pragma: no cover
                pass

    def _execute(self, work: Path, out: Path, test_files: list[str]) -> RunResult:
        junit = out / "junit.xml"
        cmd = [sys.executable, "-I", *pytest_args(test_files, str(junit))]
        start = time.monotonic()
        posix = os.name == "posix"
        proc = subprocess.Popen(
            cmd,
            cwd=work,
            env=_clean_env(work),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=posix,
            preexec_fn=self._limits if posix else None,
        )
        try:
            raw, _ = proc.communicate(timeout=self.timeout_s)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            raw, _ = proc.communicate()
            return RunResult(
                status="timeout",
                exit_code=None,
                duration_s=time.monotonic() - start,
                output=_tail(raw),
                note=f"tests did not finish within {self.timeout_s:g} s",
            )
        duration = time.monotonic() - start
        _kill_tree(proc)  # pytest is done; anything it forked must not outlive the run
        output = _tail(raw)
        if proc.returncode is not None and proc.returncode < 0:
            sig = -proc.returncode
            name = signal.Signals(sig).name if sig in signal.Signals._value2member_map_ else str(sig)
            status = "timeout" if sig in (getattr(signal, "SIGXCPU", -1), signal.SIGKILL) else "runner_error"
            return RunResult(status, proc.returncode, duration, output=output, note=f"pytest killed by {name}")
        try:
            tests = parse_junit(junit)
        except (ValueError, Exception) as exc:  # noqa: BLE001 - malformed XML from inside the sandbox
            return RunResult("tamper", proc.returncode, duration, output=output, note=f"unreadable junit report: {exc}")
        if not tests and (proc.returncode not in (0, 1) or not junit.exists()):
            return RunResult(
                "runner_error", proc.returncode, duration, output=output, note="pytest produced no results"
            )
        return RunResult("ok", proc.returncode, duration, tests=tests, output=output)


def _kill_tree(proc: subprocess.Popen) -> None:
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL)
        else:  # pragma: no cover
            proc.kill()
    except (ProcessLookupError, PermissionError):
        pass


def _tail(raw: bytes | None) -> str:
    text = (raw or b"").decode("utf-8", errors="replace")
    return text[-MAX_OUTPUT_CHARS:]
