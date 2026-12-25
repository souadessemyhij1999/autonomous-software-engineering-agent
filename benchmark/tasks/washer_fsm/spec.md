# Washing machine state machine

Simulate the programme controller of a washing machine as a finite-state
machine and report the state after every event.

## Interface

```python
def run_cycle(events) -> list[str]: ...
```

## Requirements

- **R1** The machine starts in `idle`. `run_cycle` processes the events in order and returns the state after each event, so the result has one entry per event.
- **R2** Normal programme: `idle` + `start` → `filling`; `filling` + `water_ok` → `washing`; `washing` + `wash_done` → `spinning`; `spinning` + `spin_done` → `done`; `done` + `reset` → `idle`.
- **R3** `door_open` in `filling`, `washing` or `spinning` moves to `paused` and remembers that state. `door_close` in `paused` returns to the remembered state.
- **R4** `fault` in any state except `error` moves to `error`. `reset` in `error` moves to `idle`.
- **R5** A known event that is not allowed in the current state is ignored: the state stays the same. The known events are `start`, `water_ok`, `wash_done`, `spin_done`, `reset`, `door_open`, `door_close` and `fault`.
- **R6** An unknown event string raises `ValueError`; an event that is not a string raises `TypeError`. An empty event list returns `[]`.

## Examples

| call | result |
|---|---|
| `run_cycle(["start", "water_ok"])` | `["filling", "washing"]` |
| `run_cycle(["water_ok"])` | `["idle"]` |
| `run_cycle(["start", "explode"])` | raises `ValueError` |
