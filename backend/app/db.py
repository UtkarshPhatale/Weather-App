"""Tiny SQLite data layer. One connection per call keeps things simple and thread-safe."""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

COLUMNS = (
    "id", "location", "latitude", "longitude", "start_date", "end_date",
    "avg_temp_c", "min_temp_c", "max_temp_c", "note", "created_at", "updated_at",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    location TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    avg_temp_c REAL NOT NULL,
    min_temp_c REAL NOT NULL,
    max_temp_c REAL NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""


def db_path() -> str:
    return os.environ.get("WEATHER_DB", "weather.db")


@contextmanager
def connect():
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.execute(SCHEMA)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create(row: dict) -> dict:
    now = _now()
    with connect() as conn:
        cur = conn.execute(
            """INSERT INTO records (location, latitude, longitude, start_date, end_date,
               avg_temp_c, min_temp_c, max_temp_c, note, created_at, updated_at)
               VALUES (:location, :latitude, :longitude, :start_date, :end_date,
               :avg_temp_c, :min_temp_c, :max_temp_c, :note, :now, :now)""",
            {**row, "now": now},
        )
        return get(cur.lastrowid, conn)


def get(record_id: int, conn: sqlite3.Connection | None = None) -> dict | None:
    def _run(c):
        r = c.execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone()
        return dict(r) if r else None

    if conn is not None:
        return _run(conn)
    with connect() as c:
        return _run(c)


def list_all() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM records ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def update(record_id: int, fields: dict) -> dict | None:
    if not fields:
        return get(record_id)
    allowed = {k: v for k, v in fields.items() if k in COLUMNS and k not in ("id", "created_at")}
    allowed["updated_at"] = _now()
    sets = ", ".join(f"{k} = :{k}" for k in allowed)
    with connect() as conn:
        cur = conn.execute(f"UPDATE records SET {sets} WHERE id = :id", {**allowed, "id": record_id})
        if cur.rowcount == 0:
            return None
        return get(record_id, conn)


def delete(record_id: int) -> bool:
    with connect() as conn:
        return conn.execute("DELETE FROM records WHERE id = ?", (record_id,)).rowcount > 0
