from decimal import ROUND_HALF_UP, Decimal


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    return Decimal(str(value))


def final_price(price, percentage) -> float:
    p = _number(price, "price")
    pct = _number(percentage, "percentage")
    if p < 0 or not 0 <= pct <= 100:
        raise ValueError("price must be >= 0 and percentage in [0, 100]")
    value = p * (100 - pct) / 100
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
