def debounce(samples, stable_count) -> list[bool]:
    if isinstance(stable_count, bool) or not isinstance(stable_count, int):
        raise TypeError("stable_count must be an int")
    if stable_count < 1:
        raise ValueError("stable_count must be at least 1")
    samples = list(samples)
    if any(not isinstance(s, bool) for s in samples):
        raise TypeError("samples must be booleans")
    output: list[bool] = []
    run_value, run_length = None, 0
    for sample in samples:
        if sample == run_value:
            run_length += 1
        else:
            run_value, run_length = sample, 1
        if not output:
            output.append(sample)
        elif run_length >= stable_count:
            output.append(sample)
        else:
            output.append(output[-1])
    return output
