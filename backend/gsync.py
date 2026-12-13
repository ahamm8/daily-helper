import os
import threading
from datetime import date, datetime, time, timedelta

import httpx
from sqlalchemy import delete, exists, insert, select, update

import clock
import db
import events_db
import google_api
import google_store
from db import event_series, events
from gcal_convert import from_google, start_date_of, to_google
from google_client import GoogleAuthExpired, GoogleCalendar, GoogleError
from rrule import from_rrule, with_until

PAST_DAYS = 30
FUTURE_DAYS = 400
SYNC_EVERY = timedelta(minutes=5)
UNREACHABLE = "Couldn't reach Google Calendar. Showing your last synced events."

sync_lock = threading.Lock()
cached = {"calendar": None}


class SyncRuleError(ValueError):
    pass


def calendar() -> GoogleCalendar | None:
    token = google_store.refresh_token()
    if token is None:
        return None
    current = cached["calendar"]
    if current is None or current.refresh_token != token:
        current = GoogleCalendar(
            google_api.http_client(), os.environ["GOOGLE_CLIENT_ID"], os.environ["GOOGLE_CLIENT_SECRET"], token
        )
        cached["calendar"] = current
    return current


def window(today: date) -> tuple[date, date]:
    return today - timedelta(days=PAST_DAYS), today + timedelta(days=FUTURE_DAYS)


def rfc3339(day: date) -> str:
    return datetime.combine(day, time.min, tzinfo=clock.LOCAL_TZ).isoformat()


def upsert_series(conn, google_id: str, parent: dict) -> int:
    start = start_date_of(parent)
    repeat, weekdays, until = from_rrule(parent.get("recurrence", []), start)
    values = {
        "repeat": repeat,
        "weekdays": ",".join(str(d) for d in weekdays),
        "start_date": start,
        "until": until,
        "google_id": google_id,
    }
    existing = conn.execute(select(event_series.c.id).where(event_series.c.google_id == google_id)).scalar()
    if existing:
        conn.execute(update(event_series).where(event_series.c.id == existing).values(**values))
        return existing
    return conn.execute(insert(event_series).values(**values).returning(event_series.c.id)).scalar_one()


def pull(cal: GoogleCalendar, today: date) -> None:
    start, end = window(today)
    instances = cal.list_instances(rfc3339(start), rfc3339(end + timedelta(days=1)))
    parents = {}
    for instance in instances:
        parent_id = instance.get("recurringEventId")
        if parent_id and parent_id not in parents:
            parents[parent_id] = cal.get(parent_id)
    rows = [row for instance in instances for row in from_google(instance) if start <= row["date"] <= end]

    with db.engine.begin() as conn:
        series_ids = {gid: upsert_series(conn, gid, parent) for gid, parent in parents.items()}
        local_query = select(events.c.id, events.c.google_id, events.c.date).where(
            events.c.google_id.is_not(None), events.c.date.between(start, end)
        )
        local = {(r.google_id, r.date): r.id for r in conn.execute(local_query)}
        seen = set()
        for row in rows:
            key = (row["google_id"], row["date"])
            values = {**row, "series_id": series_ids.get(row["google_series_id"])}
            if key in local:
                conn.execute(update(events).where(events.c.id == local[key]).values(**values))
            elif key not in seen:
                conn.execute(insert(events).values(**values))
            seen.add(key)
        stale = [event_id for key, event_id in local.items() if key not in seen]
        if stale:
            conn.execute(delete(events).where(events.c.id.in_(stale)))
        has_events = exists(select(events.c.id).where(events.c.series_id == event_series.c.id))
        conn.execute(delete(event_series).where(event_series.c.google_id.is_not(None), ~has_events))


def upload_local_events(cal: GoogleCalendar) -> None:
    with db.engine.connect() as conn:
        local_series = conn.execute(select(event_series).where(event_series.c.google_id.is_(None))).mappings().all()
    for series in local_series:
        with db.engine.connect() as conn:
            first = conn.execute(
                select(events).where(events.c.series_id == series["id"]).order_by(events.c.date)
            ).mappings().first()
        if first is not None:
            weekdays = [int(d) for d in series["weekdays"].split(",")] if series["weekdays"] else []
            cal.insert(to_google({**first, "repeat": series["repeat"], "weekdays": weekdays, "until": series["until"]}))
        with db.engine.begin() as conn:
            events_db.delete_series(conn, series["id"])

    with db.engine.connect() as conn:
        singles = conn.execute(
            select(events).where(events.c.series_id.is_(None), events.c.google_id.is_(None))
        ).mappings().all()
    for event in singles:
        cal.insert(to_google({**event, "repeat": "none", "weekdays": [], "until": None}))
        with db.engine.begin() as conn:
            conn.execute(delete(events).where(events.c.id == event["id"]))


def run_sync(cal: GoogleCalendar, first_time: bool) -> None:
    now = clock.now()
    try:
        if first_time:
            upload_local_events(cal)
        pull(cal, now.date())
        google_store.record_sync(now, None)
    except GoogleAuthExpired as e:
        google_store.record_sync(now, str(e))
    except (GoogleError, httpx.HTTPError):
        google_store.record_sync(now, UNREACHABLE)


def sync_if_due(force: bool = False) -> None:
    cal = calendar()
    if cal is None:
        return
    with sync_lock:
        row = google_store.get_row() or {}
        last = row.get("last_sync_at")
        if force or last is None or clock.now() - last >= SYNC_EVERY:
            run_sync(cal, first_time=last is None)


def shorten_series(cal: GoogleCalendar, parent_id: str, day: date, all_day: bool) -> None:
    parent = cal.get(parent_id)
    new_until = day - timedelta(days=1)
    if new_until < start_date_of(parent):
        cal.delete(parent_id)
    else:
        cal.patch(parent_id, {"recurrence": with_until(parent["recurrence"], new_until, all_day)})


def starts_series(current: dict) -> bool:
    return current["series_start"] is None or current["date"] <= current["series_start"]


def create_event(cal: GoogleCalendar, fields: dict) -> str:
    return cal.insert(to_google(fields))["id"]


def update_event(cal: GoogleCalendar, current: dict, fields: dict, scope: str) -> None:
    google_id, parent_id = current["google_id"], current["google_series_id"]
    if parent_id is None:
        cal.patch(google_id, to_google(fields))
    elif scope == "this":
        cal.patch(google_id, to_google(fields, include_recurrence=False))
    elif scope == "following" and not starts_series(current):
        if current["repeat"] == "custom":
            raise SyncRuleError("Change the repeat pattern of this event in Google Calendar")
        shorten_series(cal, parent_id, current["date"], current["all_day"])
        cal.insert(to_google(fields))
    elif fields["repeat"] == "none":
        cal.delete(parent_id)
        cal.insert(to_google(fields))
    else:
        start = current["series_start"] or current["date"]
        cal.patch(parent_id, to_google({**fields, "date": start}))


def delete_event(cal: GoogleCalendar, current: dict, scope: str) -> None:
    google_id, parent_id = current["google_id"], current["google_series_id"]
    if parent_id is None:
        cal.delete(google_id)
    elif scope == "this":
        cal.cancel_instance(google_id)
    elif scope == "following" and not starts_series(current):
        shorten_series(cal, parent_id, current["date"], current["all_day"])
    else:
        cal.delete(parent_id)


def refresh_after_write(cal: GoogleCalendar) -> None:
    with sync_lock:
        pull(cal, clock.today())
        google_store.record_sync(clock.now(), None)
