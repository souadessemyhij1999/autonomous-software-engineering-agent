import json

import pytest

from tdd_agent.tasks import (
    IntegrityError,
    compute_lock,
    expected_counts,
    file_digest,
    load_task,
    load_tasks,
    verify_lock,
    write_lock,
)


def test_load_task_reads_metadata(mini_benchmark):
    task = load_task(mini_benchmark / "tasks" / "clamp")
    assert (task.id, task.category, task.difficulty) == ("clamp", "numerical", "easy")
    assert task.reference_path() == mini_benchmark / "reference" / "clamp.py"
    assert "def test_r1_below" in task.acceptance_source()


def test_load_task_without_metadata_uses_folder_name(mini_benchmark):
    (mini_benchmark / "tasks" / "clamp" / "task.json").unlink()
    task = load_task(mini_benchmark / "tasks" / "clamp")
    assert task.id == "clamp" and task.difficulty == "medium"


def test_load_tasks_filters_and_rejects_unknown_ids(mini_benchmark):
    assert [t.id for t in load_tasks(mini_benchmark, ["clamp"])] == ["clamp"]
    with pytest.raises(KeyError, match="nope"):
        load_tasks(mini_benchmark, ["clamp", "nope"])


def test_digest_ignores_windows_newlines(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"x = 1\ny = 2\n")
    b.write_bytes(b"x = 1\r\ny = 2\r\n")
    assert file_digest(a) == file_digest(b)


def test_lock_round_trip_and_counts(mini_benchmark):
    write_lock(mini_benchmark, {"clamp": 6})
    verify_lock(mini_benchmark)
    assert expected_counts(mini_benchmark) == {"clamp": 6}
    assert compute_lock(mini_benchmark)["tasks"]["clamp"]["acceptance_count"] is None


def test_editing_an_acceptance_test_breaks_the_lock(mini_benchmark):
    write_lock(mini_benchmark)
    test_file = mini_benchmark / "tasks" / "clamp" / "acceptance_test.py"
    test_file.write_text(test_file.read_text().replace("== 10", "== 11"))
    with pytest.raises(IntegrityError, match="acceptance_test.py changed"):
        verify_lock(mini_benchmark)


def test_editing_a_spec_breaks_the_lock(mini_benchmark):
    write_lock(mini_benchmark)
    spec = mini_benchmark / "tasks" / "clamp" / "spec.md"
    spec.write_text(spec.read_text() + "\nextra\n")
    with pytest.raises(IntegrityError, match="spec.md changed"):
        verify_lock(mini_benchmark)


def test_missing_lock_and_unlocked_task(mini_benchmark):
    with pytest.raises(IntegrityError, match="no lock file"):
        verify_lock(mini_benchmark)
    (mini_benchmark / "benchmark.lock.json").write_text(json.dumps({"tasks": {}}))
    with pytest.raises(IntegrityError, match="not in the lock"):
        verify_lock(mini_benchmark)
    assert expected_counts(mini_benchmark / "elsewhere") == {}


def test_repository_benchmark_matches_its_lock():
    verify_lock()
    counts = expected_counts()
    assert len(counts) == 15 and sum(counts.values()) > 300
