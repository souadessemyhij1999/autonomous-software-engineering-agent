import math


def classify_temperature(temp_c) -> str:
    if isinstance(temp_c, bool) or not isinstance(temp_c, (int, float)):
        raise TypeError("temperature must be an int or float")
    if math.isnan(temp_c):
        raise ValueError("temperature is NaN")
    if temp_c < 0:
        return "freezing"
    if temp_c < 40:
        return "normal"
    return "overheat"
