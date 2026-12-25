# Heater hysteresis control

A water heater uses a two-point (hysteresis) controller so that the relay does
not switch on and off around a single set point.

## Interface

```python
def heater_commands(temps, low, high, initially_on=False) -> list[bool]: ...
```

## Requirements

- **R1** Return one heater command (`True` = on) per temperature reading, in order.
- **R2** The heater switches on when a reading is strictly below `low` and off when a reading is strictly above `high`. Readings from `low` to `high` inclusive keep the previous command.
- **R3** Before the first reading the heater is in the state given by `initially_on`.
- **R4** `low` must be strictly less than `high`, otherwise raise `ValueError`. A NaN reading or threshold raises `ValueError`.
- **R5** Readings and thresholds must be `int` or `float` (not booleans), otherwise `TypeError`. An empty list returns `[]`.

## Examples

| call | result |
|---|---|
| `heater_commands([50, 44, 47, 56, 52], 45, 55)` | `[False, True, True, False, False]` |
| `heater_commands([50], 45, 55, initially_on=True)` | `[True]` |
| `heater_commands([50], 55, 45)` | raises `ValueError` |
