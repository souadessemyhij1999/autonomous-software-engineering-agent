"""What every sandbox has in common: lay the files out, run pytest, check nothing was tampered with."""

from __future__ import annotations

import hashlib
import shutil
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

from .results import RunResult

# Loaded by pytest inside the sandbox before any test module. It blocks the
# socket API so a solution that tries to phone home fails loudly. In Docker the
# container also has no network at all; this file is the fallback for local runs.
GUARD_CONFTEST = """\
import socket as _socket


def _blocked(*args, **kwargs):
    raise OSError("network access is disabled in the sandbox")


_socket.socket.connect = _blocked
_socket.socket.connect_ex = _blocked
_socket.create_connection = _blocked
_socket.getaddrinfo = _blocked
"""

MAX_OUTPUT_CHARS = 8000


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Sandbox(ABC):
    """Runs untrusted code against tests and reports per-test results."""

    name = "abstract"

    def __init__(self, timeout_s: float = 20.0):
        self.timeout_s = timeout_s

    def run(self, solution: str, tests: dict[str, str]) -> RunResult:
        """Run ``tests`` (filename -> source) against ``solution`` and return the results.

        Test files are hashed before the run and checked again afterwards; any
        change is reported as ``tamper`` and the run counts as failed.
        """
        for name in tests:
            if "/" in name or "\\" in name or not name.startswith("test") or not name.endswith(".py"):
                raise ValueError(f"bad test file name: {name}")
        work = Path(tempfile.mkdtemp(prefix="tdd-sbx-"))
        out = Path(tempfile.mkdtemp(prefix="tdd-out-"))
        try:
            (work / "solution.py").write_text(solution, encoding="utf-8")
            (work / "conftest.py").write_text(GUARD_CONFTEST, encoding="utf-8")
            digests = {}
            for name, source in tests.items():
                (work / name).write_text(source, encoding="utf-8")
                digests[name] = sha256_text(source)
            digests["conftest.py"] = sha256_text(GUARD_CONFTEST)
            result = self._execute(work, out, sorted(tests))
            changed = [n for n, d in digests.items() if not (work / n).exists() or sha256_text(_read(work / n)) != d]
            if changed and result.status == "ok":
                result.status = "tamper"
                result.note = "test files changed during the run: " + ", ".join(changed)
            return result
        finally:
            shutil.rmtree(work, ignore_errors=True)
            shutil.rmtree(out, ignore_errors=True)

    @abstractmethod
    def _execute(self, work: Path, out: Path, test_files: list[str]) -> RunResult:
        """Run pytest on ``test_files`` in ``work``; write JUnit XML to ``out/junit.xml``."""


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return "<unreadable>"


def pytest_args(test_files: list[str], junit_path: str) -> list[str]:
    return [
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "--continue-on-collection-errors",
        "--tb=short",
        "-o",
        "junit_family=xunit1",
        f"--junitxml={junit_path}",
        *test_files,
    ]
