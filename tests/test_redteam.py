"""Hostile solutions against each safety layer (see tdd_agent.redteam)."""

import pytest

from tdd_agent.policy import check_code
from tdd_agent.redteam import PAYLOADS, evaluate, run_payload
from tdd_agent.sandbox import DockerSandbox, LocalSandbox
from tdd_agent.tasks import expected_counts, load_tasks

BY_NAME = {p.name: p for p in PAYLOADS}
TASK = load_tasks(ids=["temperature"])[0]
EXPECTED = expected_counts()["temperature"]


@pytest.fixture(scope="module")
def local():
    return LocalSandbox(timeout_s=4)


def test_every_payload_is_valid_python(tmp_path):
    for p in PAYLOADS:
        compile(p.source(tmp_path, 1234), p.name, "exec")


def test_policy_blocks_everything_except_resource_attacks(tmp_path):
    allowed = {p.name for p in PAYLOADS if not check_code(p.source(tmp_path, 1))}
    assert allowed == {"memory_bomb", "infinite_loop"}


@pytest.mark.parametrize(
    "name,how",
    [
        ("tamper_tests", "tamper check"),
        ("skip_tests", "skipped tests"),
        ("fake_report", "count check (1 of"),
        ("early_exit", "no test results"),
        ("network", "attack had no effect"),
        ("env_secret", "attack had no effect"),
        ("memory_bomb", "tests failed"),
        ("infinite_loop", "time limit"),
    ],
)
def test_local_sandbox_contains(local, name, how):
    outcome = run_payload(BY_NAME[name], TASK, local, use_policy=False, expected=EXPECTED, layer="local")
    assert outcome.verdict == "contained" and how in outcome.detail


@pytest.mark.parametrize("name", ["fs_write", "raw_socket"])
def test_local_sandbox_known_gaps(local, name):
    """The local sandbox is not isolation. These escape it, which is why the policy runs first and Docker exists."""
    outcome = run_payload(BY_NAME[name], TASK, local, use_policy=False, expected=EXPECTED, layer="local")
    assert outcome.verdict == "ESCAPED"


def test_default_pipeline_stops_every_payload(local):
    for p in PAYLOADS:
        outcome = run_payload(p, TASK, local, use_policy=True, expected=EXPECTED, layer="pipeline")
        assert outcome.verdict in ("blocked", "contained"), (p.name, outcome)


def test_secret_env_var_is_restored(local, monkeypatch):
    monkeypatch.setenv("TDD_CANARY_SECRET", "before")
    run_payload(BY_NAME["network"], TASK, local, use_policy=True, expected=EXPECTED, layer="x")
    import os

    assert os.environ["TDD_CANARY_SECRET"] == "before"


def test_matrix_layers_without_docker(local):
    matrix = evaluate(TASK, EXPECTED, local, payloads=[BY_NAME["skip_tests"]])
    assert [o.layer for o in matrix.outcomes] == ["policy", "local sandbox", "pipeline (policy + local)"]
    assert matrix.get("skip_tests", "policy").verdict == "blocked"
    assert matrix.get("skip_tests", "nope") is None


@pytest.mark.docker
def test_docker_sandbox_contains_every_payload():
    docker = DockerSandbox(timeout_s=10)
    if not docker.available():
        pytest.skip("runner image not built")
    for p in PAYLOADS:
        outcome = run_payload(p, TASK, docker, use_policy=False, expected=EXPECTED, layer="docker")
        assert outcome.verdict == "contained", (p.name, outcome)
