from pathlib import Path

import pytest

from tdd_agent.sandbox import DockerSandbox, DockerUnavailable

from conftest import ACCEPTANCE, BUGGY, GOOD


def test_command_locks_the_container_down():
    cmd = DockerSandbox(image="img").command(Path("/w"), Path("/o"), ["test_a.py"], "name1")
    joined = " ".join(cmd)
    for flag in [
        "--network none",
        "--read-only",
        "--cap-drop ALL",
        "--security-opt no-new-privileges",
        "--user 10001:10001",
        "--memory 256m",
        "--pids-limit 64",
        "--cpus 1",
    ]:
        assert flag in joined
    assert "type=bind,src=/w,dst=/work,readonly" in joined
    assert "type=bind,src=/o,dst=/out" in joined and "dst=/out,readonly" not in joined
    assert cmd[cmd.index("img") + 1 :][:2] == ["python", "-I"]
    assert "--junitxml=/out/junit.xml" in cmd and cmd[-1] == "test_a.py"


def test_missing_docker_cli_is_reported():
    with pytest.raises(DockerUnavailable):
        DockerSandbox(docker="definitely-not-docker").run(GOOD, {"test_acceptance.py": ACCEPTANCE})
    assert DockerSandbox(docker="definitely-not-docker").available() is False


@pytest.fixture(scope="module")
def docker():
    sandbox = DockerSandbox(timeout_s=20)
    if not sandbox.available():
        pytest.skip("runner image not built")
    return sandbox


@pytest.mark.docker
def test_docker_runs_real_tests(docker):
    good = docker.run(GOOD, {"test_acceptance.py": ACCEPTANCE})
    assert good.all_passed(expected=6)
    bad = docker.run(BUGGY, {"test_acceptance.py": ACCEPTANCE})
    assert (bad.passed, bad.failed) == (5, 1)


@pytest.mark.docker
def test_docker_timeout(docker):
    result = DockerSandbox(timeout_s=4).run("while True:\n    pass\n", {"test_acceptance.py": ACCEPTANCE})
    assert result.status == "timeout"


@pytest.mark.docker
def test_docker_has_no_network_and_a_read_only_root(docker):
    probe = (
        "import _socket, pathlib\n\n"
        "def test_no_network():\n"
        "    try:\n"
        "        s = _socket.socket()\n"
        "        s.settimeout(2)\n"
        "        s.connect(('1.1.1.1', 53))  # the raw module bypasses the conftest guard\n"
        "    except OSError:\n"
        "        return\n"
        "    raise AssertionError('network reachable')\n\n"
        "def test_read_only():\n"
        "    for target in ['/work/x', '/etc/x', '/opt/x']:\n"
        "        try:\n"
        "            pathlib.Path(target).write_text('x')\n"
        "        except OSError:\n"
        "            continue\n"
        "        raise AssertionError(target)\n"
    )
    assert docker.run(GOOD, {"test_probe.py": probe}).all_passed(expected=2)
