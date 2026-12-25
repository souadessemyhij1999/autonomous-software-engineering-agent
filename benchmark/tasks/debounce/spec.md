# Door sensor debouncing

A door contact chatters when it opens or closes. Filter the raw samples so the
reported state only changes once the new value is stable.

## Interface

```python
def debounce(samples, stable_count) -> list[bool]: ...
```

## Requirements

- **R1** Return one output per input sample. The first output equals the first sample.
- **R2** After that, the output switches to a new value only once the raw input has shown that value for `stable_count` consecutive samples (counting the current one); until then it keeps its previous value.
- **R3** With `stable_count == 1` the output equals the input. An empty list of samples returns `[]`.
- **R4** Each sample must be a `bool`; anything else, including `0` and `1`, raises `TypeError`.
- **R5** `stable_count` must be an `int` (not a boolean), otherwise `TypeError`; a value below 1 raises `ValueError`.

## Examples

| call | result |
|---|---|
| `debounce([False, True, True, True], 3)` | `[False, False, False, True]` |
| `debounce([True, False, True], 2)` | `[True, True, True]` |
| `debounce([1, 0], 2)` | raises `TypeError` |
