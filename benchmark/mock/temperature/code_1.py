def classify_temperature(temp_c) -> str:
    if not isinstance(temp_c, (int, float)):
        raise TypeError("temperature must be numeric")
    if temp_c < 0:
        return "freezing"
    if temp_c < 40:
        return "normal"
    return "overheat"
