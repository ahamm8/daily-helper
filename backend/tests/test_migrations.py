import sqlite3

import pytest
from sqlalchemy import inspect

import db
import token_crypto

OLD_SCHEMA = """
CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT, type TEXT, color TEXT, warmth INT,
    formality INT, rain_ok BOOL, last_worn DATE, clean BOOL);
CREATE TABLE event_series (id INTEGER PRIMARY KEY, repeat TEXT, weekdays TEXT, start_date DATE, until DATE);
CREATE TABLE events (id INTEGER PRIMARY KEY, series_id INT, date DATE, all_day BOOL, start_time TIME,
    end_time TIME, title TEXT, category TEXT, notes TEXT);
INSERT INTO events (date, all_day, title, category, notes) VALUES ('2027-01-12', 1, 'Kept', '', '');
"""


def columns(table):
    return {c["name"] for c in inspect(db.engine).get_columns(table)}


def test_existing_database_gets_new_columns_and_keeps_data(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(OLD_SCHEMA)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    db.init_db()
    assert {"google_id", "google_series_id"} <= columns("events")
    assert "google_id" in columns("event_series")
    with db.engine.connect() as conn:
        assert conn.execute(db.select(db.events.c.title)).scalars().all() == ["Kept"]
        assert conn.execute(db.select(db.schema_version.c.version)).scalar() == len(db.MIGRATIONS)
    db.init_db()


def test_fresh_database_is_marked_current(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'new.db'}")
    db.init_db()
    with db.engine.connect() as conn:
        assert conn.execute(db.select(db.schema_version.c.version)).scalar() == len(db.MIGRATIONS)
    assert "google_auth" in inspect(db.engine).get_table_names()


def test_token_round_trip(monkeypatch):
    monkeypatch.setenv("TOKEN_KEY", "any-secret-string")
    sealed = token_crypto.encrypt("refresh-123")
    assert sealed != "refresh-123"
    assert token_crypto.decrypt(sealed) == "refresh-123"


def test_wrong_key_cannot_decrypt(monkeypatch):
    monkeypatch.setenv("TOKEN_KEY", "key-one")
    sealed = token_crypto.encrypt("refresh-123")
    monkeypatch.setenv("TOKEN_KEY", "key-two")
    with pytest.raises(Exception):
        token_crypto.decrypt(sealed)
