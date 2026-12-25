# Next service date

Field service plans the next maintenance visit for an appliance from the date
of the last visit.

## Interface

```python
from datetime import date

def next_service_date(last_service, interval_days, skip_weekends=False, holidays=()) -> date: ...
```

## Requirements

- **R1** The due date is `last_service + interval_days` days.
- **R2** When `skip_weekends` is true and the due date is a Saturday or Sunday, move it forward to the next weekday.
- **R3** A due date that is in `holidays` (any iterable of `date` objects) always moves forward one day at a time until it is neither a holiday nor, when `skip_weekends` is true, a weekend day.
- **R4** `last_service` must be a `datetime.date` and not a `datetime.datetime`; otherwise raise `TypeError`.
- **R5** `interval_days` must be an `int` (not a boolean), otherwise `TypeError`; a value below 1 raises `ValueError`.
- **R6** The function returns a `date` (not a `datetime`) and does not modify `holidays`.

## Examples

| call | result |
|---|---|
| `next_service_date(date(2026, 3, 2), 30)` | `date(2026, 4, 1)` |
| `next_service_date(date(2026, 3, 2), 5, skip_weekends=True)` | `date(2026, 3, 9)` |
| `next_service_date(date(2026, 3, 2), 0)` | raises `ValueError` |
