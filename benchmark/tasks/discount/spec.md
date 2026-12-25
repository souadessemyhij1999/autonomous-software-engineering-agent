# Discount calculation

The spare-parts shop applies a percentage discount to a list price and shows
the result in euros and cents.

## Interface

```python
def final_price(price, percentage) -> float: ...
```

## Requirements

- **R1** Return the price after a percentage discount: `price * (100 - percentage) / 100`.
- **R2** The result is rounded half up to the nearest cent, so an exact value of 5.025 becomes 5.03. Do the rounding on the decimal value of the inputs, not on the binary float.
- **R3** `price` must be a non-negative number and `percentage` must lie in the closed range [0, 100]; anything outside raises `ValueError`.
- **R4** If `price` or `percentage` is not an `int` or `float`, or is a boolean, raise `TypeError`.

## Examples

| call | result |
|---|---|
| `final_price(100, 20)` | `80.0` |
| `final_price(19.99, 10)` | `17.99` |
| `final_price(100, 101)` | raises `ValueError` |
| `final_price("100", 20)` | raises `TypeError` |
