EVENTS = {"start", "water_ok", "wash_done", "spin_done", "reset", "door_open", "door_close", "fault"}
NORMAL = {
    ("idle", "start"): "filling",
    ("filling", "water_ok"): "washing",
    ("washing", "wash_done"): "spinning",
    ("spinning", "spin_done"): "done",
    ("done", "reset"): "idle",
    ("error", "reset"): "idle",
}
RUNNING = {"filling", "washing", "spinning"}


def run_cycle(events) -> list[str]:
    state, remembered = "idle", None
    history = []
    for event in events:
        if not isinstance(event, str):
            raise TypeError("events must be strings")
        if event not in EVENTS:
            raise ValueError(f"unknown event: {event}")
        if event == "fault" and state != "error":
            state = "error"
        elif event == "door_open" and state in RUNNING:
            state, remembered = "paused", state
        elif event == "door_close" and state == "paused":
            state = remembered
        else:
            state = NORMAL.get((state, event), state)
        history.append(state)
    return history
