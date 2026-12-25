# Error log summary

Service technicians download appliance logs and want to see which error codes
occur most often.

## Interface

```python
def summarize_errors(lines, top=None) -> list[tuple[str, int]]: ...
```

## Requirements

- **R1** An error code is the letter `E` followed by exactly three digits, written inside square brackets, for example `[E042]`. Codes outside brackets, lower-case codes, or codes with more or fewer digits (`[E42]`, `[E0421]`) do not count.
- **R2** Count every occurrence; one line can contain several codes. Return `(code, count)` tuples, where the code is written without brackets (`"E042"`).
- **R3** Sort by count, highest first; equal counts are sorted by code in ascending order.
- **R4** When `top` is given, return only the first `top` entries after sorting. `top` must be an `int` of at least 1 (not a boolean): a value below 1 raises `ValueError`, any other type `TypeError`.
- **R5** `lines` is an iterable of strings; a non-string line raises `TypeError`. No codes means an empty list.

## Examples

| call | result |
|---|---|
| `summarize_errors(["12:00 [E042] pump blocked", "12:05 [E042] pump blocked"])` | `[("E042", 2)]` |
| `summarize_errors(["[INFO] door closed"])` | `[]` |
| `summarize_errors(["[E001]"], top=0)` | raises `ValueError` |
