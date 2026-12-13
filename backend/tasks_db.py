from datetime import date, datetime

from sqlalchemy import delete, insert, select, update

import db
from db import tasks
from recurrence import catch_up, next_due


def to_out(row) -> dict:
    out = dict(row)
    out["weekdays"] = [int(d) for d in out["weekdays"].split(",")] if out["weekdays"] else []
    return out


def to_row(fields: dict) -> dict:
    return {**fields, "weekdays": ",".join(str(d) for d in sorted(fields["weekdays"]))}


def list_tasks(include_done: bool = False) -> list[dict]:
    query = select(tasks).order_by(tasks.c.due_date.is_(None), tasks.c.due_date, tasks.c.due_time, tasks.c.id)
    if not include_done:
        query = query.where(tasks.c.done.is_(False))
    with db.engine.connect() as conn:
        return [to_out(r) for r in conn.execute(query).mappings()]


def get_task(task_id: int) -> dict | None:
    with db.engine.connect() as conn:
        row = conn.execute(select(tasks).where(tasks.c.id == task_id)).mappings().first()
    return to_out(row) if row else None


def add_task(fields: dict) -> dict:
    with db.engine.begin() as conn:
        new_id = conn.execute(insert(tasks).values(**to_row(fields)).returning(tasks.c.id)).scalar_one()
    return get_task(new_id)


def update_task(task_id: int, fields: dict) -> dict | None:
    with db.engine.begin() as conn:
        result = conn.execute(update(tasks).where(tasks.c.id == task_id).values(**to_row(fields)))
    return get_task(task_id) if result.rowcount else None


def delete_task(task_id: int) -> bool:
    with db.engine.begin() as conn:
        result = conn.execute(delete(tasks).where(tasks.c.id == task_id))
    return result.rowcount > 0


def complete_task(task_id: int, now: datetime) -> dict | None:
    task = get_task(task_id)
    if task is None:
        return None
    following = next_due(task["due_date"], task["repeat"], task["weekdays"], now.date()) if task["due_date"] else None
    values = {"due_date": following} if following else {"done": True, "done_at": now}
    with db.engine.begin() as conn:
        conn.execute(update(tasks).where(tasks.c.id == task_id).values(**values))
    return get_task(task_id)


def reopen_task(task_id: int) -> dict | None:
    with db.engine.begin() as conn:
        result = conn.execute(update(tasks).where(tasks.c.id == task_id).values(done=False, done_at=None))
    return get_task(task_id) if result.rowcount else None


def roll_missed_routines(today: date) -> int:
    query = select(tasks).where(tasks.c.done.is_(False), tasks.c.repeat != "none", tasks.c.due_date < today)
    with db.engine.begin() as conn:
        missed = [to_out(r) for r in conn.execute(query).mappings()]
        for task in missed:
            new_due = catch_up(task["due_date"], task["repeat"], task["weekdays"], today)
            conn.execute(update(tasks).where(tasks.c.id == task["id"]).values(due_date=new_due))
    return len(missed)
