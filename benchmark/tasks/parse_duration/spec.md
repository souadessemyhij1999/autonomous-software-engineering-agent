# Duration parsing

Programme durations arrive from a configuration UI as short strings such as
`"1h30m"`. Convert them to whole seconds.

## Interface

```python
def parse_duration(text) -> int: ...
```

## Requirements

- **R1** A duration is one or more parts, each a non-negative whole number followed by a unit: `h` (hours), `m` (minutes) or `s` (seconds). Return the total in seconds as an `int`.
- **R2** Units appear at most once and in the order `h`, `m`, `s`; any part may be left out. Values are not capped, so `"90m"` is valid.
- **R3** Parts may be separated by single or multiple spaces, and leading or trailing whitespace is ignored.
- **R4** Anything else raises `ValueError`: an empty or blank string, unknown or upper-case units, decimals, signs, a number without a unit, repeated or out-of-order units.
- **R5** A non-string argument raises `TypeError`.

## Examples

| call | result |
|---|---|
| `parse_duration("1h30m")` | `5400` |
| `parse_duration("45s")` | `45` |
| `parse_duration("1h 5m 10s")` | `3910` |
| `parse_duration("1.5h")` | raises `ValueError` |
