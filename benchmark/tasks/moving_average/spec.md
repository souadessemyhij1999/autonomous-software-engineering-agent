# Trailing moving average

Smooth a series of power readings with a simple trailing moving average.

## Interface

```python
def moving_average(values, window) -> list[float]: ...
```

## Requirements

- **R1** Return one average per full window: for `n` values and window `w` the result has `n - w + 1` entries, the first being the mean of `values[0:w]`.
- **R2** If the window is longer than the series, or the series is empty, return an empty list.
- **R3** `window` must be an `int` (not a boolean), otherwise raise `TypeError`; a window smaller than 1 raises `ValueError`.
- **R4** Every value must be an `int` or `float` (not a boolean), otherwise raise `TypeError`.
- **R5** The input sequence is not modified, and any sequence (list or tuple) is accepted.

## Examples

| call | result |
|---|---|
| `moving_average([1, 2, 3, 4], 2)` | `[1.5, 2.5, 3.5]` |
| `moving_average([5], 3)` | `[]` |
| `moving_average([1, 2], 0)` | raises `ValueError` |
