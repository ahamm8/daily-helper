from datetime import date, datetime, timedelta

from recurrence import matches
from scheduler import Settings, free_gaps, minutes


def due_at(task: dict) -> datetime | None:
    if task["due_date"] is None:
        return None
    return datetime.combine(task["due_date"], task["due_time"])


def shows_on(task: dict, day: date, today: date) -> bool:
    if task["due_date"] is None:
        return day == today
    if day == today:
        return task["due_date"] <= today
    return task["due_date"] == day


def task_sort_key(task: dict):
    due = due_at(task)
    return (not task["overdue"], -task["priority"], due is None, due or datetime.max, task["id"])


def build_day(day: date, events: list[dict], tasks: list[dict], now: datetime) -> dict:
    day_events = [e for e in events if e["date"] == day]
    timed = sorted((e for e in day_events if not e["all_day"]), key=lambda e: (e["start_time"], e["id"]))
    day_tasks = []
    for task in tasks:
        if task["done"] or not shows_on(task, day, now.date()):
            continue
        due = due_at(task)
        day_tasks.append({**task, "overdue": due is not None and due < now})
    return {
        "date": day,
        "all_day": [e for e in day_events if e["all_day"]],
        "timed": timed,
        "tasks": sorted(day_tasks, key=task_sort_key),
    }


def previews_on(tasks: list[dict], day: date) -> list[dict]:
    return [
        {**t, "overdue": False, "preview": True}
        for t in tasks
        if not t["done"] and t["repeat"] != "none" and t["due_date"] is not None
        and t["due_date"] < day and matches(day, t["due_date"], t["repeat"], t["weekdays"])
    ]


def free_minutes(day: date, timed: list[dict], settings: Settings, now: datetime) -> int:
    busy = [(datetime.combine(day, e["start_time"]), datetime.combine(day, e["end_time"])) for e in timed]
    return sum(minutes(start, end) for start, end in free_gaps(day, busy, settings, now))


def build_week(monday: date, events: list[dict], tasks: list[dict], settings: Settings, now: datetime) -> dict:
    days = []
    for offset in range(7):
        day = monday + timedelta(days=offset)
        built = build_day(day, events, tasks, now)
        past = day < now.date()
        if past:
            day_tasks = []
        else:
            day_tasks = [{**t, "preview": False} for t in built["tasks"]] + previews_on(tasks, day)
        days.append({
            **built,
            "past": past,
            "tasks": day_tasks,
            "task_min": sum(t["duration_min"] for t in day_tasks),
            "free_min": None if past else free_minutes(day, built["timed"], settings, now),
        })
    return {"start": monday, "days": days}
