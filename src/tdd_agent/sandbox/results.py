"""Test results coming back from a sandboxed pytest run."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

MAX_JUNIT_BYTES = 2_000_000
_REQ_IN_NAME = re.compile(r"test_(r\d+)_", re.I)


@dataclass(frozen=True)
class TestCaseResult:
    __test__ = False  # not a pytest test class

    file: str
    name: str
    outcome: str  # passed | failed | error | skipped
    message: str = ""
    details: str = ""

    @property
    def requirement_id(self) -> str | None:
        match = _REQ_IN_NAME.match(self.name)
        return match.group(1).upper() if match else None

    @property
    def key(self) -> str:
        return f"{self.file}::{self.name}"


@dataclass
class RunResult:
    status: str  # ok | timeout | tamper | runner_error | policy
    exit_code: int | None
    duration_s: float
    tests: list[TestCaseResult] = field(default_factory=list)
    output: str = ""
    note: str = ""

    @property
    def passed(self) -> int:
        return sum(t.outcome == "passed" for t in self.tests)

    @property
    def failed(self) -> int:
        return sum(t.outcome in ("failed", "error") for t in self.tests)

    @property
    def skipped(self) -> int:
        return sum(t.outcome == "skipped" for t in self.tests)

    def failures(self) -> list[TestCaseResult]:
        return [t for t in self.tests if t.outcome in ("failed", "error")]

    def passing_keys(self) -> set[str]:
        return {t.key for t in self.tests if t.outcome == "passed"}

    def all_passed(self, expected: int | None = None) -> bool:
        """True only for a clean run: exit code 0, nothing failed or skipped, and the count matches."""
        if self.status != "ok" or self.exit_code != 0 or not self.tests:
            return False
        if self.failed or self.skipped:
            return False
        return expected is None or self.passed == expected

    def summary(self) -> str:
        if self.status != "ok":
            return f"{self.status}: {self.note}".strip(": ")
        return f"{self.passed} passed, {self.failed} failed" + (f", {self.skipped} skipped" if self.skipped else "")


def parse_junit(path: Path) -> list[TestCaseResult]:
    """Read pytest's JUnit XML. The file was written inside the sandbox, so size-check it first."""
    if not path.exists() or path.stat().st_size == 0:
        return []
    if path.stat().st_size > MAX_JUNIT_BYTES:
        raise ValueError("junit report is suspiciously large")
    root = ET.parse(path).getroot()
    cases = []
    for case in root.iter("testcase"):
        classname = case.get("classname", "")
        module = classname.split(".")[-1] if classname else ""
        outcome, message, details = "passed", "", ""
        for tag in ("failure", "error", "skipped"):
            node = case.find(tag)
            if node is not None:
                outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                message = (node.get("message") or "").strip()
                details = (node.text or "").strip()
                break
        cases.append(
            TestCaseResult(file=module, name=case.get("name", "?"), outcome=outcome, message=message, details=details)
        )
    return cases
