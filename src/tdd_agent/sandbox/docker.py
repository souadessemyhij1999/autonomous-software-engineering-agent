"""Run pytest inside a locked-down container. This is the real isolation boundary.

The container has no network, a read-only root filesystem, no Linux
capabilities, a non-root user, memory, CPU and process limits, and a time
limit. The code and tests are mounted read-only; the only writable mount is
the folder pytest writes its JUnit report into.
"""

from __future__ import annotations

import os
import subprocess
import time
import uuid
from pathlib import Path

from .base import MAX_OUTPUT_CHARS, Sandbox, pytest_args
from .results import RunResult, parse_junit

DEFAULT_IMAGE = "tdd-agent-runner:local"


class DockerUnavailable(RuntimeError):
    pass


class DockerSandbox(Sandbox):
    name = "docker"

    def __init__(self, timeout_s: float = 30.0, image: str = DEFAULT_IMAGE, docker: str = "docker"):
        super().__init__(timeout_s)
        self.image = image
        self.docker = docker

    def command(self, work: Path, out: Path, test_files: list[str], container_name: str) -> list[str]:
        return [
            self.docker,
            "run",
            "--rm",
            "--name",
            container_name,
            "--network",
            "none",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--user",
            "10001:10001",
            "--memory",
            "256m",
            "--memory-swap",
            "256m",
            "--cpus",
            "1",
            "--pids-limit",
            "64",
            "--ulimit",
            "fsize=8388608",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=16m",
            "--mount",
            f"type=bind,src={work},dst=/work,readonly",
            "--mount",
            f"type=bind,src={out},dst=/out",
            "-w",
            "/work",
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "-e",
            "PYTHONHASHSEED=0",
            "-e",
            "HOME=/tmp",
            self.image,
            "python",
            "-I",
            *pytest_args(test_files, "/out/junit.xml"),
        ]

    def _execute(self, work: Path, out: Path, test_files: list[str]) -> RunResult:
        os.chmod(out, 0o777)  # the container user (uid 10001) must be able to write the report
        for path in work.iterdir():
            os.chmod(path, 0o644)
        os.chmod(work, 0o755)
        name = f"tdd-sbx-{uuid.uuid4().hex[:12]}"
        start = time.monotonic()
        try:
            proc = subprocess.run(
                self.command(work, out, test_files, name),
                capture_output=True,
                timeout=self.timeout_s,
                check=False,
            )
        except FileNotFoundError as exc:
            raise DockerUnavailable("docker CLI not found; install Docker or use --sandbox local") from exc
        except subprocess.TimeoutExpired:
            subprocess.run([self.docker, "kill", name], capture_output=True, check=False)
            return RunResult("timeout", None, time.monotonic() - start, note=f"container exceeded {self.timeout_s:g} s")
        duration = time.monotonic() - start
        output = (proc.stdout + proc.stderr).decode("utf-8", errors="replace")[-MAX_OUTPUT_CHARS:]
        if (
            proc.returncode == 125
            or "Unable to find image" in output
            or "Cannot connect to the Docker daemon" in output
        ):
            raise DockerUnavailable(output.strip()[-400:] or "docker run failed")
        if proc.returncode == 137:
            return RunResult("timeout", 137, duration, output=output, note="container killed (memory or time limit)")
        try:
            tests = parse_junit(out / "junit.xml")
        except Exception as exc:  # noqa: BLE001
            return RunResult("tamper", proc.returncode, duration, output=output, note=f"unreadable junit report: {exc}")
        if not tests and proc.returncode not in (0, 1):
            return RunResult(
                "runner_error", proc.returncode, duration, output=output, note="pytest produced no results"
            )
        return RunResult("ok", proc.returncode, duration, tests=tests, output=output)

    def available(self) -> bool:
        try:
            probe = subprocess.run([self.docker, "image", "inspect", self.image], capture_output=True, timeout=15)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
        return probe.returncode == 0
