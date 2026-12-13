from datetime import datetime

from sqlalchemy import insert, select, update

import db
import token_crypto
from db import google_auth


def get_row() -> dict | None:
    with db.engine.connect() as conn:
        row = conn.execute(select(google_auth).where(google_auth.c.id == 1)).mappings().first()
    return dict(row) if row else None


def save(**values):
    with db.engine.begin() as conn:
        exists = conn.execute(select(google_auth.c.id).where(google_auth.c.id == 1)).first()
        if exists:
            conn.execute(update(google_auth).where(google_auth.c.id == 1).values(**values))
        else:
            conn.execute(insert(google_auth).values(id=1, **values))


def save_state(state: str, expires_at: datetime):
    save(oauth_state=state, state_expires_at=expires_at)


def consume_state(state: str, now: datetime) -> bool:
    row = get_row()
    valid = bool(row and row["oauth_state"] and row["oauth_state"] == state and now < row["state_expires_at"])
    save(oauth_state=None, state_expires_at=None)
    return valid


def save_refresh_token(token: str):
    save(refresh_token=token_crypto.encrypt(token), sync_error=None)


def refresh_token() -> str | None:
    row = get_row()
    return token_crypto.decrypt(row["refresh_token"]) if row and row["refresh_token"] else None


def clear():
    save(refresh_token=None, oauth_state=None, state_expires_at=None, last_sync_at=None, sync_error=None)


def record_sync(when: datetime, error: str | None):
    values = {"sync_error": error}
    if error is None:
        values["last_sync_at"] = when
    save(**values)
