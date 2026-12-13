from datetime import date, datetime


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
