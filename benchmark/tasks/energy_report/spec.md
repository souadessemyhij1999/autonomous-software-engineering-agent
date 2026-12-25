# Energy report

Smart plugs send hourly energy readings. Summarise them per device for a
daily report.

## Interface

```python
def energy_report(readings) -> dict[str, dict]: ...
```

## Requirements

- **R1** `readings` is a list of dicts with keys `device` (non-empty string), `kwh` (non-negative `int` or `float`, not a boolean) and `hour` (`int` from 0 to 23, not a boolean).
- **R2** Return a dict keyed by device name. Each value is `{"total_kwh": ..., "peak_hour": ..., "count": ...}` where `total_kwh` is the sum rounded to 3 decimals, `count` is the number of valid readings, and `peak_hour` is the hour whose summed kWh is highest for that device.
- **R3** If several hours share the highest sum, `peak_hour` is the earliest of them.
- **R4** Invalid readings (not a dict, missing keys, or values breaking R1) are ignored. A device that only has invalid readings does not appear.
- **R5** Devices appear in the result in alphabetical order. An empty list returns `{}`.
- **R6** A `readings` argument that is not a list raises `TypeError`. The input is not modified.

## Examples

| call | result |
|---|---|
| `energy_report([])` | `{}` |
| `energy_report([{"device": "oven", "kwh": 1.5, "hour": 18}])` | `{"oven": {"total_kwh": 1.5, "peak_hour": 18, "count": 1}}` |
| `energy_report("oven")` | raises `TypeError` |
