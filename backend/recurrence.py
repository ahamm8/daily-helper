from datetime import date, timedelta

REPEATS = ("none", "daily", "weekdays", "weekly", "monthly")
MAX_SPAN_DAYS = 366


def matches(day: date, anchor: date, repeat: str, weekdays: list[int]) -> bool:
    if repeat == "daily":
        return True
    if repeat == "weekdays":
        return day.weekday() < 5
    if repeat == "weekly":
        return day.weekday() in weekdays
    if repeat == "monthly":
        return day.day == anchor.day
    raise ValueError(f"unknown repeat: {repeat}")


def check_series(start: date, repeat: str, until: date | None, weekdays: list[int]) -> None:
    if repeat not in REPEATS:
        raise ValueError(f"repeat must be one of {REPEATS}")
    if repeat == "none":
        return
    if until is None:
        raise ValueError("a repeating event needs an end date")
    if until < start:
        raise ValueError("end date is before the start date")
    if (until - start).days > MAX_SPAN_DAYS:
        raise ValueError("end date must be within a year of the start date")
    if repeat == "weekly" and not weekdays:
        raise ValueError("pick at least one day of the week")


def occurrence_dates(start: date, repeat: str, until: date | None, weekdays: list[int] = ()) -> list[date]:
    check_series(start, repeat, until, weekdays)
    if repeat == "none":
        return [start]
    dates = []
    day = start
    while day <= until:
        if matches(day, start, repeat, weekdays):
            dates.append(day)
        day += timedelta(days=1)
    return dates


def next_due(due: date, repeat: str, weekdays: list[int], completed_on: date) -> date | None:
    if repeat == "none":
        return None
    day = max(due, completed_on) + timedelta(days=1)
    for _ in range(MAX_SPAN_DAYS):
        if matches(day, due, repeat, weekdays):
            return day
        day += timedelta(days=1)
    raise ValueError("no next date found")


def first_occurrence(start: date, repeat: str, weekdays: list[int]) -> date:
    day = start
    for _ in range(7):
        if repeat in ("none", "monthly", "daily") or matches(day, start, repeat, weekdays):
            return day
        day += timedelta(days=1)
    return start


def catch_up(due: date, repeat: str, weekdays: list[int], today: date) -> date:
    if repeat == "none" or due >= today:
        return due
    return next_due(due, repeat, weekdays, completed_on=today - timedelta(days=1))
