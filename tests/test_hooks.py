import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / "scripts" / "hooks" / "protect_benchmark.py"


def run_hook(event) -> subprocess.CompletedProcess:
    data = event if isinstance(event, str) else json.dumps(event)
    return subprocess.run([sys.executable, str(HOOK)], input=data, capture_output=True, text=True, timeout=20)


@pytest.mark.parametrize(
    "path",
    [
        "/repo/benchmark/tasks/temperature/acceptance_test.py",
        "benchmark/tasks/discount/spec.md",
        "/repo/benchmark/reference/temperature.py",
        "benchmark/benchmark.lock.json",
        "C:\\repo\\benchmark\\tasks\\temperature\\acceptance_test.py",
    ],
)
def test_edits_to_frozen_files_are_blocked(path):
    result = run_hook({"tool_name": "Edit", "tool_input": {"file_path": path, "old_string": "a", "new_string": "b"}})
    assert result.returncode == 2 and "frozen benchmark" in result.stderr


@pytest.mark.parametrize(
    "path",
    [
        "/repo/src/tdd_agent/engine.py",
        "/repo/benchmark/mock/temperature/code_1.py",
        "/repo/benchmark/tasks/x/task.json",
        "/repo/scratch/test_temperature_extra.py",
    ],
)
def test_ordinary_edits_are_allowed(path):
    assert run_hook({"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}}).returncode == 0


@pytest.mark.parametrize(
    "command,blocked",
    [
        ("echo 'def test_x(): pass' > benchmark/tasks/temperature/acceptance_test.py", True),
        ("sed -i 's/40/41/' benchmark/tasks/temperature/spec.md", True),
        ("rm benchmark/reference/temperature.py", True),
        ("git checkout -- benchmark/benchmark.lock.json", True),
        ("cat benchmark/tasks/temperature/spec.md", False),
        ("pytest -q tests", False),
        ("tdd-agent solve benchmark/tasks/temperature > out.txt", False),
    ],
)
def test_shell_commands(command, blocked):
    result = run_hook({"tool_name": "Bash", "tool_input": {"command": command}})
    assert (result.returncode == 2) is blocked


def test_malformed_input_never_blocks():
    assert run_hook("not json").returncode == 0
    assert (
        run_hook({"tool_name": "Read", "tool_input": {"file_path": "benchmark/reference/temperature.py"}}).returncode
        == 0
    )


def test_settings_wire_the_hook():
    settings = json.loads((REPO / ".claude" / "settings.json").read_text())
    (entry,) = settings["hooks"]["PreToolUse"]
    assert "Edit" in entry["matcher"] and "Bash" in entry["matcher"]
    assert "protect_benchmark.py" in entry["hooks"][0]["command"]


def test_subagents_and_skill_have_front_matter():
    for path in [
        *(REPO / ".claude" / "agents").glob("*.md"),
        REPO / ".claude" / "skills" / "add-benchmark-task" / "SKILL.md",
    ]:
        text = path.read_text()
        assert text.startswith("---\nname: ") and "\ndescription: " in text, path
