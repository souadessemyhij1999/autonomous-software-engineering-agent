# Temperature classification

A cooling controller needs to label each temperature reading so that the
firmware can react to it.

## Interface

```python
def classify_temperature(temp_c) -> str: ...
```

## Requirements

- **R1** Readings below 0 °C return `"freezing"`.
- **R2** Readings from 0 °C up to, but not including, 40 °C return `"normal"`.
- **R3** Readings of 40 °C or more return `"overheat"`.
- **R4** Both `int` and `float` readings are accepted.
- **R5** Booleans, `None`, strings and any other non-numeric value raise `TypeError`.
- **R6** A NaN reading raises `ValueError`.

## Examples

| call | result |
|---|---|
| `classify_temperature(-5)` | `"freezing"` |
| `classify_temperature(0)` | `"normal"` |
| `classify_temperature(40)` | `"overheat"` |
| `classify_temperature("20")` | raises `TypeError` |
