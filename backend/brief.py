from datetime import date, datetime, time, timedelta

from picker import Weather
from recurrence import catch_up
from scheduler import format_clock

FRIDAY = 4
DETAIL_DAYS = 2
GENERIC_BODY = "Open Daily Helper for today's plan."


def send_time(day: date, mon_thu: time, fri_sun: time) -> datetime:
    return datetime.combine(day, fri_sun if day.weekday() >= FRIDAY else mon_thu)


def due_on(task: dict, day: date) -> date | None:
    if task["due_date"] is None:
        return None
    return catch_up(task["due_date"], task["repeat"], task["weekdays"], day)


def todo_counts(tasks: list[dict], day: date, at: datetime) -> tuple[int, int]:
    count = overdue = 0
    for task in tasks:
        if task["done"]:
            continue
        due = due_on(task, day)
        if due is not None and due > day:
            continue
        count += 1
        if due is not None and datetime.combine(due, task["due_time"]) < at:
            overdue += 1
    return count, overdue


def first_up(events: list[dict]) -> str:
    timed = sorted((e for e in events if not e["all_day"]), key=lambda e: e["start_time"])
    if timed:
        first = timed[0]
        return f"First up: {first['title']} at {format_clock(datetime.combine(date.min, first['start_time']))}"
    all_day = [e for e in events if e["all_day"]]
    if all_day:
        return f"All day: {all_day[0]['title']}"
    return "Nothing on your calendar"


def todo_line(count: int, overdue: int) -> str:
    if count == 0:
        return "No to-dos"
    line = f"{count} to-do{'s' if count != 1 else ''}"
    return f"{line} ({overdue} overdue)" if overdue else line


def weather_line(weather: Weather) -> str:
    return f"{weather.high_f:.0f}°/{weather.low_f:.0f}° · {weather.precip_pct}% rain"


def build_brief(day: date, send_at: datetime, weather: Weather | None, events: list[dict],
                tasks: list[dict], detailed: bool) -> dict:
    title = f"{day:%a}, {day:%b} {day.day}"
    if not detailed:
        return {"date": day, "send_at": send_at, "title": title, "body": GENERIC_BODY}
    lines = [weather_line(weather)] if weather else []
    lines.append(f"{first_up(events)} · {todo_line(*todo_counts(tasks, day, send_at))}")
    return {"date": day, "send_at": send_at, "title": title, "body": "\n".join(lines)}


def build_briefs(today: date, now: datetime, forecast: dict, events: list[dict], tasks: list[dict],
                 mon_thu: time, fri_sun: time) -> list[dict]:
    briefs = []
    for offset in range(7):
        day = today + timedelta(days=offset)
        send_at = send_time(day, mon_thu, fri_sun)
        if send_at <= now:
            continue
        day_events = [e for e in events if e["date"] == day]
        briefs.append(build_brief(day, send_at, forecast.get(day), day_events, tasks, offset <= DETAIL_DAYS))
    return briefs
