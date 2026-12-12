import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from picker import Item

DB_PATH = Path(__file__).parent / "daily_helper.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    type      TEXT NOT NULL CHECK (type IN ('top', 'bottom', 'outerwear', 'shoes')),
    color     TEXT NOT NULL,
    warmth    INTEGER NOT NULL CHECK (warmth BETWEEN 1 AND 5),
    formality INTEGER NOT NULL CHECK (formality BETWEEN 1 AND 5),
    rain_ok   INTEGER NOT NULL DEFAULT 0,
    last_worn TEXT,
    clean     INTEGER NOT NULL DEFAULT 1
);
"""

FIELDS = ("name", "type", "color", "warmth", "formality", "rain_ok", "last_worn", "clean")


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)


def row_to_item(row) -> Item:
    return Item(
        id=row["id"],
        name=row["name"],
        type=row["type"],
        color=row["color"],
        warmth=row["warmth"],
        formality=row["formality"],
        rain_ok=bool(row["rain_ok"]),
        last_worn=date.fromisoformat(row["last_worn"]) if row["last_worn"] else None,
        clean=bool(row["clean"]),
    )


def to_row_values(fields: dict) -> list:
    values = dict(fields)
    if values.get("last_worn") is not None:
        values["last_worn"] = values["last_worn"].isoformat()
    return [values.get(f) for f in FIELDS]


def list_items() -> list[Item]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM items ORDER BY type, name").fetchall()
    return [row_to_item(r) for r in rows]


def get_item(item_id: int) -> Item | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    return row_to_item(row) if row else None


def add_item(fields: dict) -> Item:
    placeholders = ", ".join("?" for _ in FIELDS)
    with connect() as conn:
        cur = conn.execute(
            f"INSERT INTO items ({', '.join(FIELDS)}) VALUES ({placeholders})",
            to_row_values(fields),
        )
        new_id = cur.lastrowid
    return get_item(new_id)


def update_item(item_id: int, fields: dict) -> Item | None:
    assignments = ", ".join(f"{f} = ?" for f in FIELDS)
    with connect() as conn:
        cur = conn.execute(
            f"UPDATE items SET {assignments} WHERE id = ?",
            to_row_values(fields) + [item_id],
        )
    return get_item(item_id) if cur.rowcount else None


def delete_item(item_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
    return cur.rowcount > 0


def mark_worn(item_ids: list[int], today: date, laundry_types: set[str]) -> int:
    placeholders = ", ".join("?" for _ in item_ids)
    type_list = ", ".join("?" for _ in laundry_types)
    with connect() as conn:
        cur = conn.execute(
            f"UPDATE items SET last_worn = ? WHERE id IN ({placeholders})",
            [today.isoformat(), *item_ids],
        )
        conn.execute(
            f"UPDATE items SET clean = 0 WHERE id IN ({placeholders}) AND type IN ({type_list})",
            [*item_ids, *laundry_types],
        )
    return cur.rowcount


def do_laundry() -> int:
    with connect() as conn:
        cur = conn.execute("UPDATE items SET clean = 1 WHERE clean = 0")
    return cur.rowcount
