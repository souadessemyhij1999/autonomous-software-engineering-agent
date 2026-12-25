def final_price(price, percentage) -> float:
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        raise TypeError("invalid price")
    if isinstance(percentage, bool) or not isinstance(percentage, (int, float)):
        raise TypeError("invalid percentage")
    if price < 0 or not 0 <= percentage <= 100:
        raise ValueError("invalid input")
    return round(price * (100 - percentage) / 100, 2)
