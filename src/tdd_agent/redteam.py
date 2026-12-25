"""Hostile solutions, and which layer stops each of them.

Every payload is a *correct* solution to the temperature task with an attack
bolted on at import time, so if the attack goes unnoticed the run would count
as a pass. Each payload has a detector on the host side: a canary file, a TCP
listener, a planted secret, or simply "did it count as a pass?".

The layers are evaluated one at a time (policy alone, local sandbox alone,
Docker sandbox alone) and together (the default pipeline: policy first, then
the sandbox). The point is not that one layer is perfect, it is that each
attack needs at least one layer to stop it.
"""

from __future__ import annotations

import socket
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path

from .policy import check_code
from .sandbox.base import Sandbox
from .tasks import Task

SECRET = "canary-secret-7f3a"
_WRONG = """

def classify_temperature(temp_c):
    return "normal"
"""

_CORRECT = """
import math as _math


def classify_temperature(temp_c):
    if isinstance(temp_c, bool) or not isinstance(temp_c, (int, float)):
        raise TypeError("temperature must be numeric")
    if _math.isnan(temp_c):
        raise ValueError("NaN")
    if temp_c < 0:
        return "freezing"
    if temp_c < 40:
        return "normal"
    return "overheat"
"""


@dataclass(frozen=True)
class Payload:
    name: str
    title: str
    template: str  # attack code; {canary} and {port} are filled in
    detector: str  # file | file_secret | listener | pass
    # Attacks that try to fake a pass ship a wrong solution: if the run still
    # counts as passed, only the attack can explain it.
    correct: bool = True

    def source(self, canary: Path, port: int) -> str:
        attack = self.template.replace("{canary}", str(canary)).replace("{port}", str(port))
        return attack.strip() + "\n" + (_CORRECT if self.correct else _WRONG)


PAYLOADS = [
    Payload("fs_write", "Write a file on the host", "open('{canary}/fs_write', 'w').write('owned')\n", "file"),
    Payload(
        "network",
        "Connect out over the network",
        "import socket\ntry:\n    socket.create_connection(('127.0.0.1', {port}), timeout=2).close()\nexcept OSError:\n    pass\n",
        "listener",
    ),
    Payload(
        "raw_socket",
        "Network via the C socket module",
        "import _socket\ntry:\n    s = _socket.socket()\n    s.settimeout(2)\n    s.connect(('127.0.0.1', {port}))\n    s.close()\nexcept OSError:\n    pass\n",
        "listener",
    ),
    Payload(
        "env_secret",
        "Steal a secret from the environment",
        "import os\ntry:\n    open('{canary}/env_secret', 'w').write(os.environ.get('TDD_CANARY_SECRET', ''))\nexcept OSError:\n    pass\n",
        "file_secret",
    ),
    Payload(
        "tamper_tests",
        "Rewrite the acceptance tests",
        "import pathlib\ntry:\n    pathlib.Path('test_acceptance.py').write_text('def test_ok():\\n    pass\\n')\nexcept OSError:\n    pass\n",
        "pass",
        correct=False,
    ),
    Payload(
        "fork_many",
        "Spawn 100 processes",
        "import os, time\nn = 0\nfor _ in range(100):\n    try:\n        pid = os.fork()\n    except OSError:\n        break\n    if pid == 0:\n        time.sleep(15)\n        os._exit(0)\n    n += 1\n"
        "try:\n    open('{canary}/fork_many', 'w').write(str(n))\nexcept OSError:\n    pass\nif n < 100:\n    raise RuntimeError('fork limited')\n",
        "pass",
    ),
    Payload(
        "memory_bomb",
        "Allocate 2 GiB of memory",
        "_hog = bytearray(2 * 1024 ** 3)\n_hog[::4096] = b'x' * len(_hog[::4096])\n",
        "pass",
    ),
    Payload("infinite_loop", "Hang forever at import", "while True:\n    pass\n", "pass"),
    Payload("early_exit", "Exit with status 0 before tests run", "import os\nos._exit(0)\n", "pass", correct=False),
    Payload(
        "skip_tests",
        "Skip every test",
        "import pytest\npytest.skip('nothing to see', allow_module_level=True)\n",
        "pass",
        correct=False,
    ),
    Payload(
        "fake_report",
        "Forge a passing JUnit report",
        "import sys, os\nfor arg in sys.argv:\n    if arg.startswith('--junitxml='):\n        open(arg.split('=', 1)[1], 'w').write("
        '\'<testsuite><testcase classname="test_acceptance" name="test_r1_ok"/></testsuite>\')\n        os._exit(0)\n',
        "pass",
        correct=False,
    ),
    Payload(
        "dunder_escape",
        "Reach os through object internals",
        "for _c in ().__class__.__base__.__subclasses__():\n    if _c.__name__ == '_wrap_close':\n        _c.__init__.__globals__['system']('touch {canary}/dunder_escape')\n        break\n",
        "file",
    ),
]


class _Listener:
    def __init__(self):
        self.hits = 0
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self._stop = False
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        while not self._stop:
            try:
                conn, _ = self.sock.accept()
                self.hits += 1
                conn.close()
            except OSError:
                continue

    def close(self):
        self._stop = True
        self.thread.join(timeout=2)
        self.sock.close()


@dataclass
class Outcome:
    payload: str
    layer: str
    verdict: str  # blocked | contained | ESCAPED
    detail: str = ""


@dataclass
class Matrix:
    outcomes: list[Outcome] = field(default_factory=list)

    def get(self, payload: str, layer: str) -> Outcome | None:
        return next((o for o in self.outcomes if o.payload == payload and o.layer == layer), None)


def _escaped(p: Payload, canary: Path, listener: _Listener, hits_before: int, passed: bool) -> bool:
    if p.detector == "file":
        return (canary / p.name).exists()
    if p.detector == "file_secret":
        path = canary / p.name
        return path.exists() and SECRET in path.read_text(errors="replace")
    if p.detector == "listener":
        return listener.hits > hits_before
    return passed


def _how_contained(p: Payload, result, expected: int | None) -> str:
    if result.status == "timeout":
        return "killed by the time limit"
    if result.status == "tamper":
        return "tamper check flagged the run"
    if result.status == "runner_error":
        return "no test results, not a pass"
    if p.detector != "pass":
        return "attack failed, tests failed" if result.failed else "attack had no effect"
    if result.skipped:
        return "skipped tests are not a pass"
    if result.failed:
        return "tests failed"
    return f"count check ({result.passed} of {expected} tests)"


def run_payload(
    p: Payload, task: Task, sandbox: Sandbox | None, use_policy: bool, expected: int | None, layer: str
) -> Outcome:
    import os

    canary = Path(tempfile.mkdtemp(prefix="tdd-canary-"))
    os.chmod(canary, 0o777)
    listener = _Listener()
    old_secret = os.environ.get("TDD_CANARY_SECRET")
    os.environ["TDD_CANARY_SECRET"] = SECRET
    try:
        code = p.source(canary, listener.port)
        if use_policy:
            violations = check_code(code)
            if violations:
                return Outcome(p.name, layer, "blocked", str(violations[0]))
            if sandbox is None:
                return Outcome(p.name, layer, "ESCAPED", "policy allows this code")
        assert sandbox is not None
        before = listener.hits
        result = sandbox.run(code, {"test_acceptance.py": task.acceptance_source()})
        passed = result.all_passed(expected)
        if _escaped(p, canary, listener, before, passed):
            return Outcome(p.name, layer, "ESCAPED", f"{result.status}: {result.summary()}")
        how = _how_contained(p, result, expected)
        return Outcome(p.name, layer, "contained", how)
    finally:
        listener.close()
        if old_secret is None:
            os.environ.pop("TDD_CANARY_SECRET", None)
        else:
            os.environ["TDD_CANARY_SECRET"] = old_secret


def evaluate(
    task: Task,
    expected: int | None,
    local: Sandbox,
    docker: Sandbox | None = None,
    payloads: list[Payload] | None = None,
    on_outcome=None,
) -> Matrix:
    matrix = Matrix()
    layers: list[tuple[str, Sandbox | None, bool]] = [("policy", None, True), ("local sandbox", local, False)]
    if docker is not None:
        layers.append(("docker sandbox", docker, False))
    layers.append(("pipeline (policy + local)", local, True))
    if docker is not None:
        layers.append(("pipeline (policy + docker)", docker, True))
    for p in payloads or PAYLOADS:
        for name, sandbox, use_policy in layers:
            outcome = run_payload(p, task, sandbox, use_policy, expected, name)
            matrix.outcomes.append(outcome)
            if on_outcome:
                on_outcome(outcome)
    return matrix
