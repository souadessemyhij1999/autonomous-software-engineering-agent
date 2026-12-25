# Sensor CSV validation

A test bench exports sensor logs as CSV text. Before import, every data line
is checked and problems are reported by line number.

## Interface

```python
def validate_sensor_csv(text) -> list[str]: ...
```

## Requirements

- **R1** Line 1 must be exactly `timestamp,sensor_id,value` (surrounding whitespace ignored). If it is not, including when the text is empty, return only `["line 1: bad_header"]`.
- **R2** Data lines are reported as `"line N: <code>"`, where N is the 1-based physical line number in the text. Blank lines (empty or whitespace only) are skipped but still counted.
- **R3** Each data line gets at most one error, the first that applies in this order: `field_count` (not exactly 3 comma-separated fields), `missing_sensor_id` (sensor_id empty after stripping), `bad_value` (value is not a decimal number such as `21.5` or `-3`), `out_of_range` (value below -50 or above 150), `duplicate` (the same timestamp and sensor_id pair was already seen on an earlier line without any error).
- **R4** Errors are returned in line order; a file with no problems returns `[]`.
- **R5** A non-string argument raises `TypeError`.

## Examples

| call | result |
|---|---|
| `validate_sensor_csv("timestamp,sensor_id,value\n2026-01-01T00:00,T1,21.5")` | `[]` |
| `validate_sensor_csv("time,id,value\n")` | `["line 1: bad_header"]` |
| `validate_sensor_csv("timestamp,sensor_id,value\nt1,T1,abc")` | `["line 2: bad_value"]` |
