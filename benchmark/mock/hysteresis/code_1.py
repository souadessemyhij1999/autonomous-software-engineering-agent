import math


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("expected an int or float")
    if math.isnan(value):
        raise ValueError("NaN is not allowed")
    return value


def heater_commands(temps, low, high, initially_on=False) -> list[bool]:
    low, high = _number(low), _number(high)
    if low >= high:
        raise ValueError("low must be below high")
    state = bool(initially_on)
    commands = []
    for temp in temps:
        temp = _number(temp)
        if temp <= low:
            state = True
        elif temp > high:
            state = False
        commands.append(state)
    return commands
