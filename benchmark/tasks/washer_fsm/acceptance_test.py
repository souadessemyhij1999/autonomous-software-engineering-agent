import pytest
from solution import run_cycle

FULL = ["start", "water_ok", "wash_done", "spin_done", "reset"]


def test_r1_one_state_per_event():
    assert len(run_cycle(["start", "reset", "start"])) == 3


def test_r2_full_programme():
    assert run_cycle(FULL) == ["filling", "washing", "spinning", "done", "idle"]


def test_r2_two_programmes_back_to_back():
    assert run_cycle(FULL + ["start"]) == ["filling", "washing", "spinning", "done", "idle", "filling"]


@pytest.mark.parametrize(
    "prefix,state",
    [(["start"], "filling"), (["start", "water_ok"], "washing"), (["start", "water_ok", "wash_done"], "spinning")],
)
def test_r3_pause_and_resume(prefix, state):
    result = run_cycle(prefix + ["door_open", "door_close"])
    assert result[-2:] == ["paused", state]


def test_r3_events_ignored_while_paused():
    result = run_cycle(["start", "water_ok", "door_open", "wash_done", "start", "door_close", "wash_done"])
    assert result == ["filling", "washing", "paused", "paused", "paused", "washing", "spinning"]


@pytest.mark.parametrize("events", [["door_open"], ["start", "water_ok", "wash_done", "spin_done", "door_open"]])
def test_r3_door_open_ignored_outside_running_states(events):
    assert run_cycle(events)[-1] != "paused"


@pytest.mark.parametrize(
    "prefix", [[], ["start"], ["start", "water_ok"], ["start", "door_open"], FULL[:4]]
)
def test_r4_fault_from_any_state(prefix):
    assert run_cycle(prefix + ["fault"])[-1] == "error"


def test_r4_error_needs_reset():
    result = run_cycle(["start", "fault", "start", "door_close", "fault", "reset", "start"])
    assert result == ["filling", "error", "error", "error", "error", "idle", "filling"]


@pytest.mark.parametrize(
    "events,expected",
    [
        (["water_ok"], ["idle"]),
        (["reset"], ["idle"]),
        (["start", "start"], ["filling", "filling"]),
        (["start", "spin_done"], ["filling", "filling"]),
        (["door_close"], ["idle"]),
        (["start", "reset"], ["filling", "filling"]),
    ],
)
def test_r5_disallowed_events_are_ignored(events, expected):
    assert run_cycle(events) == expected


def test_r6_unknown_event_value_error():
    with pytest.raises(ValueError):
        run_cycle(["start", "explode"])


@pytest.mark.parametrize("events", [[1], ["start", None]])
def test_r6_non_string_event_type_error(events):
    with pytest.raises(TypeError):
        run_cycle(events)


def test_r6_empty_list():
    assert run_cycle([]) == []
