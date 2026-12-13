from datetime import time

from sqlalchemy import delete, insert, select

import db
from scheduler import Settings

DEFAULTS = Settings()


def load() -> Settings:
    with db.engine.connect() as conn:
        stored = dict(conn.execute(select(db.settings.c.key, db.settings.c.value)).all())
    return Settings(
        work_start=time.fromisoformat(stored.get("work_start", DEFAULTS.work_start.isoformat())),
        work_end=time.fromisoformat(stored.get("work_end", DEFAULTS.work_end.isoformat())),
        buffer_min=int(stored.get("buffer_min", DEFAULTS.buffer_min)),
    )


def save(values: dict) -> Settings:
    rows = [{"key": key, "value": value.isoformat() if isinstance(value, time) else str(value)}
            for key, value in values.items()]
    with db.engine.begin() as conn:
        conn.execute(delete(db.settings).where(db.settings.c.key.in_(list(values))))
        conn.execute(insert(db.settings), rows)
    return load()
