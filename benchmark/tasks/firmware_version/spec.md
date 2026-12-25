# Firmware version parsing

An update service decides whether a firmware package is newer than the
version installed on a device.

## Interface

```python
def parse_version(text) -> tuple[int, int, int]: ...
def is_upgrade(current, candidate) -> bool: ...
```

## Requirements

- **R1** `parse_version` turns `"MAJOR.MINOR.PATCH"` into a tuple of three ints. A two-part version such as `"1.4"` means patch 0.
- **R2** An optional lower-case `v` prefix is allowed (`"v2.0.1"`), and surrounding whitespace is ignored.
- **R3** Each part is a non-negative integer written without leading zeros (`"0"` is fine, `"01"` is not). Anything else raises `ValueError`: empty parts, signs, letters, an upper-case `V`, a single part, or more than three parts.
- **R4** `parse_version` raises `TypeError` for a non-string argument.
- **R5** `is_upgrade(current, candidate)` parses both strings and returns `True` only if the candidate is strictly newer, comparing major, then minor, then patch numerically. Parse errors propagate unchanged.

## Examples

| call | result |
|---|---|
| `parse_version("1.4.2")` | `(1, 4, 2)` |
| `parse_version("v1.4")` | `(1, 4, 0)` |
| `parse_version("01.2.3")` | raises `ValueError` |
| `is_upgrade("1.9.0", "1.10.0")` | `True` |
