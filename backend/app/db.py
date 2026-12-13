import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

SCHEMA = """
-- Add tables here. Keep it idempotent (IF NOT EXISTS).
"""


def db_path() -> str:
    return os.environ.get("DB_PATH", "data/app.db")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    if path != ":memory:":
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
