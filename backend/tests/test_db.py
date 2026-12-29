import sqlite3

import pytest

from app.db import connect, db_path


def test_everything_read_together_is_from_the_same_moment(client):
    """A page reads several tables, and a refresh in between must not mix old data with new."""
    count = "SELECT count(*) FROM score_runs"
    add = "INSERT INTO score_runs (finished_at, price_date) VALUES ('2026-12-11', '2026-12-11')"
    writer = sqlite3.connect(db_path(), timeout=0)  # a real one waits a few seconds
    with connect() as conn:
        assert conn.execute(count).fetchone()[0] == 0
        with pytest.raises(sqlite3.OperationalError, match="locked"), writer:
            writer.execute(add)
        assert conn.execute(count).fetchone()[0] == 0
    with writer:
        writer.execute(add)
    writer.close()
    with connect() as conn:
        assert conn.execute(count).fetchone()[0] == 1
