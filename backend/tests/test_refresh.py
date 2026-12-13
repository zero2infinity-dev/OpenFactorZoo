import subprocess
import sys

import pandas as pd
import pytest

from app import rebuild, refresh
from app.db import connect
from app.sources import SourceError
from tests.fixtures.made_up_source import (
    AFTER,
    DOC_FILE,
    MISSING_PCT,
    RETURNS_FILE,
    rebuild_factors,
)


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


def verdicts() -> list[tuple]:
    with connect() as conn:
        rows = conn.execute("SELECT slug, verdict, kept, after_avg FROM results ORDER BY slug")
        return [tuple(r) for r in rows]


def test_ac22_a_rebuild_never_changes_a_verdict(client, source, monkeypatch):
    monkeypatch.setattr(rebuild, "rebuild_factors", lambda *_: rebuild.Rebuild())
    refresh.main()
    without = verdicts()

    monkeypatch.setattr(rebuild, "rebuild_factors", rebuild_factors)
    refresh.main()
    assert verdicts() == without

    def opposite(doc, last_month):
        months = rebuild_factors(doc, last_month).returns["Mom6m"]
        return rebuild.Rebuild(
            {slug: {m: -9 * r for m, r in months.items()} for slug in ("BMdec", "Mom6m")}
        )

    monkeypatch.setattr(rebuild, "rebuild_factors", opposite)
    refresh.main()
    assert verdicts() == without
    # Factors that are no longer rebuilt lose their old rebuild.
    with connect() as conn:
        slugs = conn.execute("SELECT DISTINCT slug FROM returns WHERE source = 'rebuild'")
        assert {r["slug"] for r in slugs} == {"BMdec", "Mom6m"}


def rebuilt_rows() -> list[tuple]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM returns WHERE source = 'rebuild' ORDER BY slug, month")
        return [tuple(r) for r in rows]


def test_ac23_a_failed_rebuild_keeps_the_last_one_and_saves_the_rest(client, source, monkeypatch):
    refresh.main()
    old_rebuild, old_verdicts = rebuilt_rows(), verdicts()

    path = source / RETURNS_FILE
    wide = pd.read_parquet(path)
    wide["BMdec"] = 1.0  # so its "after" average becomes 1.00
    wide.to_parquet(path)

    def failed(*_):
        return rebuild.Rebuild(error=SourceError("no prices from Yahoo: Too many requests"))

    monkeypatch.setattr(rebuild, "rebuild_factors", failed)
    with pytest.raises(SystemExit) as stopped:
        refresh.main()
    assert "Too many requests" in str(stopped.value)
    assert rebuilt_rows() == old_rebuild
    assert verdicts() != old_verdicts
    assert client.get("/api/factors/BMdec").json()["after_avg"] == pytest.approx(1.0)
    assert client.get("/api/factors/Mom6m").json()["reliability"] == "high"


def test_ac27_a_failed_accounts_rebuild_keeps_its_last_one_and_updates_the_others(
    client, source, monkeypatch
):
    refresh.main()
    size = client.get("/api/factors/Size").json()

    def prices_only(doc, last_month):
        months = rebuild_factors(doc, last_month).returns["Mom6m"]
        return rebuild.Rebuild(
            {"Mom6m": {m: -r for m, r in months.items()}},
            error=SourceError("set SEC_USER_AGENT to a name and contact email"),
        )

    monkeypatch.setattr(rebuild, "rebuild_factors", prices_only)
    with pytest.raises(SystemExit) as stopped:
        refresh.main()
    assert "set SEC_USER_AGENT" in str(stopped.value)
    assert client.get("/api/factors/Size").json() == size
    assert size["missing_pct"] == MISSING_PCT
    assert client.get("/api/factors/Mom6m").json()["rebuild"]["corr"] == pytest.approx(-1)


def test_ac23_the_scoreboard_works_if_the_first_rebuild_fails(client, source, monkeypatch):
    def failed(*_):
        return rebuild.Rebuild(error=SourceError("no prices"))

    monkeypatch.setattr(rebuild, "rebuild_factors", failed)
    with pytest.raises(SystemExit):
        refresh.main()
    body = client.get("/api/factors").json()
    assert body["data_through"] == "2010-12"
    assert len(body["factors"]) == 50


def test_the_web_app_never_loads_the_data_libraries():
    """The container is built without them (ADR-003)."""
    code = "import sys, app.main; sys.exit(len({'pandas', 'yfinance'} & set(sys.modules)))"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
