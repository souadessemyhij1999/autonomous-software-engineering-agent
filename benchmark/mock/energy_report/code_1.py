def _valid(reading) -> bool:
    if not isinstance(reading, dict) or not {"device", "kwh", "hour"} <= reading.keys():
        return False
    device, kwh, hour = reading["device"], reading["kwh"], reading["hour"]
    if not isinstance(device, str) or not device:
        return False
    if isinstance(kwh, bool) or not isinstance(kwh, (int, float)) or kwh < 0:
        return False
    return not isinstance(hour, bool) and isinstance(hour, int) and 0 <= hour <= 23


def energy_report(readings) -> dict[str, dict]:
    if not isinstance(readings, list):
        raise TypeError("readings must be a list")
    per_device: dict[str, dict[int, float]] = {}
    counts: dict[str, int] = {}
    peaks: dict[str, int] = {}
    biggest: dict[str, float] = {}
    for reading in readings:
        if not _valid(reading):
            continue
        hours = per_device.setdefault(reading["device"], {})
        hours[reading["hour"]] = hours.get(reading["hour"], 0) + reading["kwh"]
        counts[reading["device"]] = counts.get(reading["device"], 0) + 1
        if reading["kwh"] > biggest.get(reading["device"], -1):
            biggest[reading["device"]] = reading["kwh"]
            peaks[reading["device"]] = reading["hour"]
    report = {}
    for device in sorted(per_device):
        hours = per_device[device]
        best = max(hours.values())
        report[device] = {
            "total_kwh": round(sum(hours.values()), 3),
            "peak_hour": peaks[device],
            "count": counts[device],
        }
    return report
