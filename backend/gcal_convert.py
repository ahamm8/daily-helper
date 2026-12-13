from datetime import date, datetime, time, timedelta

from clock import LOCAL_TZ
from recurrence import first_occurrence
from rrule import to_rrule

TZ_NAME = "America/New_York"
END_OF_DAY = time(23, 59)


def to_google(fields: dict, include_recurrence: bool = True) -> dict:
    repeating = include_recurrence and fields["repeat"] not in ("none", "custom")
    day = first_occurrence(fields["date"], fields["repeat"], fields["weekdays"]) if repeating else fields["date"]
    private = {"category": fields["category"]}
    if fields.get("task_id"):
        private["task_id"] = str(fields["task_id"])
    body = {
        "summary": fields["title"],
        "description": fields["notes"],
        "extendedProperties": {"private": private},
    }
    if fields["all_day"]:
        body["start"] = {"date": day.isoformat()}
        body["end"] = {"date": (day + timedelta(days=1)).isoformat()}
    else:
        body["start"] = {"dateTime": datetime.combine(day, fields["start_time"]).isoformat(), "timeZone": TZ_NAME}
        body["end"] = {"dateTime": datetime.combine(day, fields["end_time"]).isoformat(), "timeZone": TZ_NAME}
    if repeating:
        body["recurrence"] = to_rrule(fields["repeat"], fields["weekdays"], fields["until"], fields["all_day"])
    return body


def local_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(LOCAL_TZ).replace(tzinfo=None)


def from_google(event: dict) -> list[dict]:
    if event.get("status") == "cancelled":
        return []
    private = event.get("extendedProperties", {}).get("private", {})
    task_id = private.get("task_id", "")
    common = {
        "title": event.get("summary") or "(No title)",
        "notes": event.get("description") or "",
        "category": private.get("category", ""),
        "task_id": int(task_id) if task_id.isdigit() else None,
        "google_id": event["id"],
        "google_series_id": event.get("recurringEventId"),
    }
    start, end = event["start"], event["end"]
    if "date" in start:
        first = date.fromisoformat(start["date"])
        last = max(first, date.fromisoformat(end["date"]) - timedelta(days=1))
        days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
        return [{**common, "date": d, "all_day": True, "start_time": None, "end_time": None} for d in days]
    starts, ends = local_datetime(start["dateTime"]), local_datetime(end["dateTime"])
    return [{
        **common,
        "date": starts.date(),
        "all_day": False,
        "start_time": starts.time().replace(second=0, microsecond=0),
        "end_time": ends.time().replace(second=0, microsecond=0) if ends.date() == starts.date() else END_OF_DAY,
    }]


def start_date_of(event: dict) -> date:
    start = event["start"]
    return date.fromisoformat(start["date"]) if "date" in start else local_datetime(start["dateTime"]).date()
