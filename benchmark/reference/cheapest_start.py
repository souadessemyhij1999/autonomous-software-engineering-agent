def _int(value, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int")
    return value


def cheapest_start(prices, duration, earliest=0, latest=None) -> int:
    prices = list(prices)
    for p in prices:
        if isinstance(p, bool) or not isinstance(p, (int, float)):
            raise TypeError("prices must be numbers")
    _int(duration, "duration")
    _int(earliest, "earliest")
    if latest is not None:
        _int(latest, "latest")
    if duration < 1 or duration > len(prices):
        raise ValueError("duration out of range")
    last_fit = len(prices) - duration
    if latest is None:
        latest = last_fit
    if earliest < 0 or earliest > latest:
        raise ValueError("invalid start window")
    end = min(latest, last_fit)
    if earliest > end:
        raise ValueError("no start hour fits")
    best_hour, best_cost = None, None
    for hour in range(earliest, end + 1):
        cost = sum(prices[hour:hour + duration])
        if best_cost is None or cost < best_cost - 1e-9:
            best_hour, best_cost = hour, cost
    return best_hour
