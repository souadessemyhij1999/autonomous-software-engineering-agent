# Run-length encoding

Status logs from a display controller are compressed with a simple run-length
code before they are sent over a slow bus.

## Interface

```python
def rle_encode(text) -> str: ...
def rle_decode(code) -> str: ...
```

## Requirements

- **R1** `rle_encode` writes each run of identical characters as the run length followed by the character, so `"aaabcc"` becomes `"3a1b2c"`. Runs longer than 9 use multi-digit counts (`"12x"`).
- **R2** `rle_encode` raises `ValueError` if the text contains any decimal digit, since digits cannot be encoded unambiguously. Spaces and other characters are encoded like letters.
- **R3** `rle_decode` reverses the encoding, so `rle_decode(rle_encode(s)) == s` for every valid `s`.
- **R4** `rle_decode` raises `ValueError` for malformed codes: a character without a count, a count of zero or with a leading zero, or a count at the end without a character.
- **R5** The empty string encodes and decodes to the empty string. Non-string arguments raise `TypeError` in both functions.

## Examples

| call | result |
|---|---|
| `rle_encode("aaabcc")` | `"3a1b2c"` |
| `rle_decode("12x1y")` | `"xxxxxxxxxxxxy"` |
| `rle_decode("a3")` | raises `ValueError` |
