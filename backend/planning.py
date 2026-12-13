from datetime import date, datetime, timedelta

import events_db
import settings_store
import tasks_db
from scheduler import DayPlan, PlanTask, plan_days

MAX_DAYS_AHEAD = 14


def busy_by_day(events: list[dict]) -> dict:
    busy = {}
    for e in events:
        if not e["all_day"]:
            span = (datetime.combine(e["date"], e["start_time"]), datetime.combine(e["date"], e["end_time"]))
            busy.setdefault(e["date"], []).append(span)
    return busy


def locked_minutes(events: list[dict]) -> dict[int, int]:
    totals = {}
    for e in events:
        if e.get("task_id") and not e["all_day"]:
            start = datetime.combine(e["date"], e["start_time"])
            end = datetime.combine(e["date"], e["end_time"])
            totals[e["task_id"]] = totals.get(e["task_id"], 0) + int((end - start).total_seconds() // 60)
    return totals


def plan_for(day: date, now: datetime) -> DayPlan | None:
    today = now.date()
    if day < today or (day - today).days > MAX_DAYS_AHEAD:
        return None
    events = events_db.list_events(today, day)
    locked = locked_minutes(events_db.list_events(today, today + timedelta(days=MAX_DAYS_AHEAD)))
    tasks = [
        PlanTask(
            id=t["id"],
            title=t["title"],
            priority=t["priority"],
            remaining_min=max(0, t["duration_min"] - locked.get(t["id"], 0)),
            due=datetime.combine(t["due_date"], t["due_time"]) if t["due_date"] else None,
        )
        for t in tasks_db.list_tasks()
    ]
    days = [today + timedelta(days=i) for i in range((day - today).days + 1)]
    return plan_days(days, busy_by_day(events), tasks, settings_store.load(), now)[-1]
