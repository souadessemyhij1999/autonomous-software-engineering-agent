# Cheapest start hour

A dishwasher with a delayed start picks the hour at which its programme costs
the least, given an hourly electricity price forecast.

## Interface

```python
def cheapest_start(prices, duration, earliest=0, latest=None) -> int: ...
```

## Requirements

- **R1** `prices[h]` is the price for hour `h`. A programme starting at hour `h` runs for `duration` whole hours and costs `sum(prices[h:h + duration])`. Return the start hour with the lowest cost.
- **R2** The programme must finish inside the forecast (`h + duration <= len(prices)`) and start between `earliest` and `latest` inclusive. `latest` defaults to the last start hour that still fits.
- **R3** If several start hours have the same lowest cost, return the earliest. Two costs count as equal when they differ by less than 1e-9.
- **R4** Raise `ValueError` if `duration` is below 1 or longer than the forecast, if `earliest` is negative, if `earliest > latest`, or if no allowed start hour fits in the forecast.
- **R5** `duration`, `earliest` and `latest` (when given) must be `int` and not booleans; prices must be `int` or `float` and not booleans. Anything else raises `TypeError`.

## Examples

| call | result |
|---|---|
| `cheapest_start([5, 3, 1, 4], 2)` | `1` |
| `cheapest_start([1, 1, 1], 1)` | `0` |
| `cheapest_start([5, 3, 1, 4], 2, earliest=3)` | raises `ValueError` |
