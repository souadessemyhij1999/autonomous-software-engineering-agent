def moving_average(values, window) -> list[float]:
    if isinstance(window, bool) or not isinstance(window, int):
        raise TypeError("window must be an int")
    if window < 1:
        raise ValueError("window must be at least 1")
    values = list(values)
    for v in values:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise TypeError("values must be numbers")
    if window > len(values):
        return []
    return [sum(values[i:i + window]) / window for i in range(len(values) - window + 1)]
