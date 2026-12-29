import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

SCHEMA = """
-- Add tables here. Keep it idempotent (IF NOT EXISTS).
CREATE TABLE IF NOT EXISTS factors (
    slug TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    group_name TEXT NOT NULL,
    summary TEXT NOT NULL,
    caveat TEXT,
    authors TEXT NOT NULL,
    journal TEXT NOT NULL,
    pub_year INTEGER NOT NULL,
    sample_start_year INTEGER NOT NULL,
    copy_quality TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS returns (
    slug TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('ready_made', 'rebuild')),
    month TEXT NOT NULL,
    ret_pct REAL NOT NULL,
    PRIMARY KEY (slug, source, month)
);
CREATE TABLE IF NOT EXISTS results (
    slug TEXT PRIMARY KEY,
    before_avg REAL NOT NULL,
    after_avg REAL NOT NULL,
    after_low REAL NOT NULL,
    after_high REAL NOT NULL,
    kept REAL NOT NULL,
    before_months INTEGER NOT NULL,
    after_months INTEGER NOT NULL,
    verdict TEXT NOT NULL,
    reliability TEXT NOT NULL,
    rebuild_corr REAL,
    missing_pct REAL
);
CREATE TABLE IF NOT EXISTS refreshes (
    id INTEGER PRIMARY KEY,
    finished_at TEXT NOT NULL,
    data_release TEXT NOT NULL,
    data_through TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS stocks (
    ticker TEXT PRIMARY KEY,
    company TEXT NOT NULL,
    price REAL NOT NULL,
    market_value REAL
);
CREATE TABLE IF NOT EXISTS scores (
    ticker TEXT NOT NULL,
    slug TEXT NOT NULL,
    raw_value REAL NOT NULL,
    score REAL NOT NULL,
    PRIMARY KEY (ticker, slug)
);
CREATE TABLE IF NOT EXISTS score_runs (
    id INTEGER PRIMARY KEY,
    finished_at TEXT NOT NULL,
    price_date TEXT NOT NULL
);
"""


def db_path() -> str:
    return os.environ.get("DB_PATH", "data/app.db")


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """One transaction, so that everything read in it is from the same moment."""
    path = db_path()
    if path != ":memory:":
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("BEGIN")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
