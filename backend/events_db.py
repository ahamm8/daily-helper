from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, insert, select, update

import db
from db import event_series, events
from recurrence import occurrence_dates

EVENT_FIELDS = ("date", "all_day", "start_time", "end_time", "title", "category", "notes", "task_id")

EVENT_QUERY = select(
    events,
    event_series.c.repeat,
    event_series.c.weekdays,
    event_series.c.until,
    event_series.c.start_date.label("series_start"),
).select_from(events.outerjoin(event_series, events.c.series_id == event_series.c.id))


def to_out(row) -> dict:
    out = dict(row)
    out["repeat"] = out["repeat"] or "none"
    out["weekdays"] = [int(d) for d in out["weekdays"].split(",")] if out["weekdays"] else []
    return out


def fetch_one(conn, event_id: int) -> dict | None:
    row = conn.execute(EVENT_QUERY.where(events.c.id == event_id)).mappings().first()
    return to_out(row) if row else None


def create(conn, fields: dict, start: date) -> list[int]:
    dates = occurrence_dates(start, fields["repeat"], fields["until"], fields["weekdays"])
    if not dates:
        raise ValueError("no dates match that repeat rule")
    base = {k: fields[k] for k in EVENT_FIELDS}
    if fields["repeat"] == "none":
        new_id = conn.execute(insert(events).values(**{**base, "date": start}).returning(events.c.id)).scalar_one()
        return [new_id]
    series_id = conn.execute(
        insert(event_series).values(
            repeat=fields["repeat"],
            weekdays=",".join(str(d) for d in sorted(fields["weekdays"])),
            start_date=start,
            until=fields["until"],
        ).returning(event_series.c.id)
    ).scalar_one()
    conn.execute(insert(events), [{**base, "date": d, "series_id": series_id} for d in dates])
    ids = conn.execute(select(events.c.id).where(events.c.series_id == series_id).order_by(events.c.date))
    return list(ids.scalars())


def end_series_before(conn, series_id: int, day: date) -> None:
    conn.execute(delete(events).where(events.c.series_id == series_id, events.c.date >= day))
    remaining = conn.execute(
        select(func.count()).select_from(events).where(events.c.series_id == series_id)
    ).scalar_one()
    if remaining:
        conn.execute(update(event_series).where(event_series.c.id == series_id).values(until=day - timedelta(days=1)))
    else:
        conn.execute(delete(event_series).where(event_series.c.id == series_id))


def delete_series(conn, series_id: int) -> None:
    conn.execute(delete(events).where(events.c.series_id == series_id))
    conn.execute(delete(event_series).where(event_series.c.id == series_id))


def list_events(start: date, end: date) -> list[dict]:
    query = EVENT_QUERY.where(events.c.date.between(start, end)).order_by(
        events.c.date, events.c.all_day.desc(), events.c.start_time
    )
    with db.engine.connect() as conn:
        return [to_out(r) for r in conn.execute(query).mappings()]


def get_event(event_id: int) -> dict | None:
    with db.engine.connect() as conn:
        return fetch_one(conn, event_id)


def add_event(fields: dict) -> list[dict]:
    with db.engine.begin() as conn:
        ids = create(conn, fields, fields["date"])
        return [fetch_one(conn, i) for i in ids]


def update_event(event_id: int, fields: dict, scope: str) -> bool:
    with db.engine.begin() as conn:
        current = fetch_one(conn, event_id)
        if current is None:
            return False
        series_id = current["series_id"]
        one_row = update(events).where(events.c.id == event_id).values(**{k: fields[k] for k in EVENT_FIELDS})

        if series_id is None and fields["repeat"] == "none":
            conn.execute(one_row)
        elif series_id is None:
            conn.execute(delete(events).where(events.c.id == event_id))
            create(conn, fields, fields["date"])
        elif scope == "this":
            conn.execute(one_row)
        elif scope == "following":
            end_series_before(conn, series_id, current["date"])
            create(conn, fields, fields["date"])
        else:
            start = conn.execute(
                select(event_series.c.start_date).where(event_series.c.id == series_id)
            ).scalar_one()
            delete_series(conn, series_id)
            create(conn, fields, start)
        return True


def delete_event(event_id: int, scope: str) -> bool:
    with db.engine.begin() as conn:
        current = fetch_one(conn, event_id)
        if current is None:
            return False
        series_id = current["series_id"]
        if series_id is None:
            conn.execute(delete(events).where(events.c.id == event_id))
        elif scope == "this":
            conn.execute(delete(events).where(events.c.id == event_id))
            remaining = conn.execute(
                select(func.count()).select_from(events).where(events.c.series_id == series_id)
            ).scalar_one()
            if not remaining:
                conn.execute(delete(event_series).where(event_series.c.id == series_id))
        elif scope == "following":
            end_series_before(conn, series_id, current["date"])
        else:
            delete_series(conn, series_id)
        return True


def events_for_google_id(google_id: str) -> list[dict]:
    query = EVENT_QUERY.where((events.c.google_id == google_id) | (events.c.google_series_id == google_id))
    with db.engine.connect() as conn:
        return [to_out(r) for r in conn.execute(query.order_by(events.c.date)).mappings()]


def upcoming_task_blocks(task_id: int, now: datetime) -> list[dict]:
    query = EVENT_QUERY.where(events.c.task_id == task_id, events.c.date >= now.date())
    with db.engine.connect() as conn:
        rows = [to_out(r) for r in conn.execute(query).mappings()]
    return [e for e in rows if e["all_day"] or datetime.combine(e["date"], e["start_time"]) > now]
