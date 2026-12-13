from datetime import time

from sqlalchemy import delete, insert, select

import db
from scheduler import Settings

DEFAULTS = {
    "work_start": time(8, 0),
    "work_end": time(22, 0),
    "buffer_min": 10,
    "notify_on": True,
    "notify_mon_thu": time(6, 0),
    "notify_fri_sun": time(9, 0),
}


def parse(key: str, text: str):
    default = DEFAULTS[key]
    if isinstance(default, bool):
        return text == "True"
    if isinstance(default, int):
        return int(text)
    return time.fromisoformat(text)


def load_all() -> dict:
    with db.engine.connect() as conn:
        stored = dict(conn.execute(select(db.settings.c.key, db.settings.c.value)).all())
    return {key: parse(key, stored[key]) if key in stored else default for key, default in DEFAULTS.items()}


def load() -> Settings:
    values = load_all()
    return Settings(work_start=values["work_start"], work_end=values["work_end"], buffer_min=values["buffer_min"])


def save(values: dict) -> dict:
    rows = [{"key": key, "value": value.isoformat() if isinstance(value, time) else str(value)}
            for key, value in values.items()]
    with db.engine.begin() as conn:
        conn.execute(delete(db.settings).where(db.settings.c.key.in_(list(values))))
        conn.execute(insert(db.settings), rows)
    return load_all()
