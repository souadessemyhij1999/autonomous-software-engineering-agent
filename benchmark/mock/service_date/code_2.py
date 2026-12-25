from datetime import date, datetime, timedelta


def next_service_date(last_service, interval_days, skip_weekends=False, holidays=()) -> date:
    if isinstance(last_service, datetime) or not isinstance(last_service, date):
        raise TypeError("last_service must be a date")
    if isinstance(interval_days, bool) or not isinstance(interval_days, int):
        raise TypeError("interval_days must be an int")
    if interval_days < 1:
        raise ValueError("interval_days must be at least 1")
    blocked = set(holidays)
    due = last_service + timedelta(days=interval_days)
    while due in blocked or (skip_weekends and due.weekday() >= 5):
        due += timedelta(days=1)
    return due
