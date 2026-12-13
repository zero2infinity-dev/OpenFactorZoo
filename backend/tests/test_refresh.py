import subprocess
import sys

import pandas as pd
import pytest

from app import refresh
from app.db import connect
from tests.fixtures.made_up_source import AFTER, DOC_FILE, RETURNS_FILE


def stored() -> dict[str, list[tuple]]:
    with connect() as conn:
        return {
            table: [tuple(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY 1, 2, 3")]
            for table in ("factors", "returns", "results")
        }


def refresh_count() -> int:
    with connect() as conn:
        return conn.execute("SELECT count(*) FROM refreshes").fetchone()[0]


def test_ac4_refresh_gives_every_factor_returns_and_a_verdict(client, source):
    refresh.main()
    with connect() as conn:
        rows = conn.execute("SELECT slug, verdict, before_avg, after_avg FROM results").fetchall()
        months = conn.execute(
            "SELECT count(*), min(month), max(month) FROM returns WHERE source = 'ready_made' "
            "GROUP BY slug"
        ).fetchall()
        last = conn.execute("SELECT data_release, data_through FROM refreshes").fetchone()
    order = {slug: i for i, slug in enumerate(pd.read_csv(source / DOC_FILE)["Acronym"])}
    assert len(rows) == 50
    for row in rows:
        i = order[row["slug"]]
        average, _, expected = AFTER[i % 5]
        assert row["verdict"] == expected, row["slug"]
        assert row["before_avg"] == pytest.approx(1.0)
        assert row["after_avg"] == pytest.approx(average - i / 1000)
    # The source has no figures for 1987, so each factor has 23 years of months.
    assert [tuple(m) for m in months] == [(23 * 12, "1988-01", "2010-12")] * 50
    assert tuple(last) == ("Data-Release-2026.10", "2010-12")


def test_ac4_refreshing_twice_changes_nothing(client, source):
    refresh.main()
    first = stored()
    refresh.main()
    assert stored() == first
    assert refresh_count() == 2


def drop_from_returns(source):
    path = source / RETURNS_FILE
    pd.read_parquet(path).drop(columns="Mom12m").to_parquet(path)


def drop_from_doc(source):
    path = source / DOC_FILE
    doc = pd.read_csv(path)
    doc[doc["Acronym"] != "Mom12m"].to_csv(path, index=False)


def empty_after_publication(source):
    path = source / RETURNS_FILE
    wide = pd.read_parquet(path)
    wide.loc[[d.year > 2000 for d in wide["date"]], "Mom12m"] = None
    wide.to_parquet(path)


@pytest.mark.parametrize(
    ("break_source", "named"),
    [
        (lambda s: (s / RETURNS_FILE).unlink(), "PredictorLSretWide.parquet"),
        (lambda s: (s / DOC_FILE).unlink(), "SignalDoc.csv"),
        (
            lambda s: (s / RETURNS_FILE).write_text("<html>Busy</html>"),
            "PredictorLSretWide.parquet",
        ),
        (lambda s: (s / DOC_FILE).write_text("<html>Busy</html>"), "SignalDoc.csv"),
        (drop_from_returns, "Mom12m"),
        (drop_from_doc, "Mom12m"),
        (empty_after_publication, "Mom12m"),
    ],
)
def test_ac5_a_bad_source_stops_the_refresh_and_keeps_old_results(
    client, source, break_source, named
):
    refresh.main()
    before = stored()
    break_source(source)
    with pytest.raises(SystemExit) as stopped:
        refresh.main()
    assert named in str(stopped.value)
    assert stored() == before
    assert refresh_count() == 1


def test_the_web_app_never_loads_the_data_libraries():
    """The container is built without them (ADR-003)."""
    code = "import sys, app.main; sys.exit(int('pandas' in sys.modules))"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
