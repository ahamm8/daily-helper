import os
from datetime import date
from pathlib import Path

from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Integer, MetaData, String, Table, Text, Time,
    create_engine, delete, insert, inspect, select, text, update,
)

from picker import Item

DEFAULT_URL = f"sqlite:///{Path(__file__).parent / 'daily_helper.db'}"

metadata = MetaData()

items = Table(
    "items",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(60), nullable=False),
    Column("type", String(10), nullable=False),
    Column("color", String(10), nullable=False),
    Column("warmth", Integer, nullable=False),
    Column("formality", Integer, nullable=False),
    Column("rain_ok", Boolean, nullable=False, default=False),
    Column("last_worn", Date),
    Column("clean", Boolean, nullable=False, default=True),
    Column("photo_path", String(255)),
    CheckConstraint("type IN ('top', 'bottom', 'outerwear', 'shoes')", name="items_type_valid"),
    CheckConstraint("warmth BETWEEN 1 AND 5", name="items_warmth_range"),
    CheckConstraint("formality BETWEEN 1 AND 5", name="items_formality_range"),
)

event_series = Table(
    "event_series",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("repeat", String(10), nullable=False),
    Column("weekdays", String(20), nullable=False, default=""),
    Column("start_date", Date, nullable=False),
    Column("until", Date),
    Column("google_id", String(255)),
)

events = Table(
    "events",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("series_id", Integer, ForeignKey("event_series.id")),
    Column("date", Date, nullable=False, index=True),
    Column("all_day", Boolean, nullable=False, default=False),
    Column("start_time", Time),
    Column("end_time", Time),
    Column("title", String(100), nullable=False),
    Column("category", String(30), nullable=False, default=""),
    Column("notes", Text, nullable=False, default=""),
    Column("google_id", String(255), index=True),
    Column("google_series_id", String(255)),
    Column("task_id", Integer),
)

tasks = Table(
    "tasks",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("title", String(100), nullable=False),
    Column("due_date", Date),
    Column("due_time", Time),
    Column("duration_min", Integer, nullable=False, default=30),
    Column("priority", Integer, nullable=False, default=2),
    Column("category", String(30), nullable=False, default=""),
    Column("notes", Text, nullable=False, default=""),
    Column("repeat", String(10), nullable=False, default="none"),
    Column("weekdays", String(20), nullable=False, default=""),
    Column("done", Boolean, nullable=False, default=False),
    Column("done_at", DateTime),
    CheckConstraint("priority BETWEEN 1 AND 3", name="tasks_priority_range"),
    CheckConstraint("duration_min > 0", name="tasks_duration_positive"),
)

google_auth = Table(
    "google_auth",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("refresh_token", Text),
    Column("oauth_state", String(64)),
    Column("state_expires_at", DateTime),
    Column("last_sync_at", DateTime),
    Column("sync_error", Text),
)

settings = Table(
    "settings",
    metadata,
    Column("key", String(40), primary_key=True),
    Column("value", String(100), nullable=False),
)

schema_version = Table("schema_version", metadata, Column("version", Integer, nullable=False))

MIGRATIONS = [
    ("all", "ALTER TABLE events ADD COLUMN google_id VARCHAR(255)"),
    ("all", "ALTER TABLE events ADD COLUMN google_series_id VARCHAR(255)"),
    ("all", "CREATE INDEX ix_events_google_id ON events (google_id)"),
    ("all", "ALTER TABLE event_series ADD COLUMN google_id VARCHAR(255)"),
    ("postgresql", "ALTER TABLE event_series ALTER COLUMN until DROP NOT NULL"),
    ("all", "ALTER TABLE events ADD COLUMN task_id INTEGER"),
    ("all", "ALTER TABLE items ADD COLUMN photo_path VARCHAR(255)"),
]

engine = None


def database_url() -> str:
    url = os.environ.get("DATABASE_URL", DEFAULT_URL)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def init_db():
    global engine
    engine = create_engine(database_url(), pool_pre_ping=True)
    existing_database = inspect(engine).has_table("items")
    metadata.create_all(engine)
    run_migrations(existing_database)


def run_migrations(existing_database: bool):
    with engine.begin() as conn:
        version = conn.execute(select(schema_version.c.version)).scalar()
        if version is None:
            version = 0 if existing_database else len(MIGRATIONS)
            conn.execute(insert(schema_version).values(version=version))
        for dialect, sql in MIGRATIONS[version:]:
            if dialect in ("all", engine.dialect.name):
                conn.execute(text(sql))
        conn.execute(update(schema_version).values(version=len(MIGRATIONS)))


def ping():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def list_items() -> list[Item]:
    query = select(items).order_by(items.c.type, items.c.name)
    with engine.connect() as conn:
        return [Item(**row) for row in conn.execute(query).mappings()]


def get_item(item_id: int) -> Item | None:
    with engine.connect() as conn:
        row = conn.execute(select(items).where(items.c.id == item_id)).mappings().first()
    return Item(**row) if row else None


def add_item(fields: dict) -> Item:
    with engine.begin() as conn:
        new_id = conn.execute(insert(items).values(**fields).returning(items.c.id)).scalar_one()
    return get_item(new_id)


def update_item(item_id: int, fields: dict) -> Item | None:
    with engine.begin() as conn:
        result = conn.execute(update(items).where(items.c.id == item_id).values(**fields))
    return get_item(item_id) if result.rowcount else None


def delete_item(item_id: int) -> bool:
    with engine.begin() as conn:
        result = conn.execute(delete(items).where(items.c.id == item_id))
    return result.rowcount > 0


def set_photo(item_id: int, path: str | None) -> None:
    with engine.begin() as conn:
        conn.execute(update(items).where(items.c.id == item_id).values(photo_path=path))


def mark_worn(item_ids: list[int], today: date, laundry_types: set[str]) -> int:
    chosen = items.c.id.in_(item_ids)
    with engine.begin() as conn:
        result = conn.execute(update(items).where(chosen).values(last_worn=today))
        conn.execute(update(items).where(chosen, items.c.type.in_(laundry_types)).values(clean=False))
    return result.rowcount


def do_laundry() -> int:
    with engine.begin() as conn:
        result = conn.execute(update(items).where(items.c.clean.is_(False)).values(clean=True))
    return result.rowcount
