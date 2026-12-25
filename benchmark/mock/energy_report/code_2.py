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
    for reading in readings:
        if not _valid(reading):
            continue
        hours = per_device.setdefault(reading["device"], {})
        hours[reading["hour"]] = hours.get(reading["hour"], 0) + reading["kwh"]
        counts[reading["device"]] = counts.get(reading["device"], 0) + 1
    report = {}
    for device in sorted(per_device):
        hours = per_device[device]
        best = max(hours.values())
        report[device] = {
            "total_kwh": round(sum(hours.values()), 3),
            "peak_hour": min(h for h, v in hours.items() if v == best),
            "count": counts[device],
        }
    return report
