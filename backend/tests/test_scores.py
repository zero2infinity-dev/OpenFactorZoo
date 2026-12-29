"""`make scores` on ten made-up stocks, checked against answers worked out by hand."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from app import rebuild, scores
from app.accounts import months_before
from app.db import connect
from tests.fixtures.made_up_market import (
    PRICE_DATE,
    TICKERS,
    flat_prices,
    save_factors,
    use_market,
    write_market,
)

GROUPS = {
    "BMdec": "Value",
    "SP": "Value",
    "Mom12m": "Momentum",
    "Mom6m": "Momentum",
    "STreversal": "Reversal and season",
    "RealizedVol": "Low risk",
    "MaxRet": "Low risk",
    "Size": "Size and trading",
    "GP": "Quality",
    "roaq": "Quality",
    "AssetGrowth": "Investment",
    "Accruals": "Accruals",
    "ShareIss1Y": "Share and debt issuance",
}
ALL_USABLE = {slug: (group, "alive", "medium", 0.8, True) for slug, group in GROUPS.items()}


@pytest.fixture
def run(client, tmp_path, monkeypatch):
    """Run `make scores` on made-up prices and accounts, and give every raw value and score."""
    monkeypatch.setenv("SEC_USER_AGENT", "Made-up tests test@example.com")
    save_factors(ALL_USABLE)

    def run_once(close=None, **market) -> dict[str, dict[str, tuple[float, float]]]:
        for copy in (tmp_path / "sec").glob("*"):  # ours, which would otherwise last a week
            copy.unlink()
        write_market(tmp_path, **market)
        prices = flat_prices(market.get("tickers", TICKERS)) if close is None else close
        use_market(tmp_path, prices, monkeypatch.setattr)
        scores.main()
        return stored()

    return run_once


def stored() -> dict[str, dict[str, tuple[float, float]]]:
    result: dict = {}
    with connect() as conn:
        for row in conn.execute("SELECT * FROM scores"):
            by_stock = result.setdefault(row["slug"], {})
            by_stock[row["ticker"]] = (row["raw_value"], row["score"])
    return result


def rows(table: str) -> list[tuple]:
    with connect() as conn:
        return [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")]


def moved(**moves: dict[str, float]) -> pd.DataFrame:
    """Prices that change by these percentages on these days, then stay there."""
    close = flat_prices()
    for stock, by_day in moves.items():
        for day, percent in by_day.items():
            close.loc[day:, stock] *= 1 + percent / 100
    return close


def test_ac28_only_alive_rebuilt_reliable_factors_are_scored(run):
    save_factors(
        ALL_USABLE
        | {
            "BMdec": ("Value", "weakened", "medium", 0.4, True),
            "Size": ("Size and trading", "dead", "high", 0.1, True),
            "Mom12m": ("Momentum", "unclear", "high", 0.8, True),
            "SP": ("Value", "alive", "low", 0.8, True),
            "GP": ("Quality", "alive", "medium", 0.8, False),
            "roaq": ("Quality", "alive", "high", 0.9, True),
        }
    )
    expected = ALL_USABLE.keys() - {"BMdec", "Size", "Mom12m", "SP", "GP"}
    assert run().keys() == expected


def test_ac28_a_factor_that_weakens_is_left_out_of_the_next_run(run):
    assert run().keys() == ALL_USABLE.keys()
    save_factors(ALL_USABLE | {"Mom6m": ("Momentum", "weakened", "medium", 0.4, True)})
    assert run().keys() == ALL_USABLE.keys() - {"Mom6m"}


def test_ac29_a_stock_with_no_price_on_the_shared_date_is_not_scored(run):
    close = flat_prices()
    close.loc[PRICE_DATE, "OAK"] = np.nan  # its last price is from the day before
    result = run(close)
    assert all("OAK" not in by_stock for by_stock in result.values())
    assert sorted(r[0] for r in rows("stocks")) == [t for t in TICKERS if t != "OAK"]
    with connect() as conn:
        (score_run,) = conn.execute("SELECT * FROM score_runs").fetchall()
    assert score_run["price_date"] == PRICE_DATE
    assert score_run["finished_at"].endswith("+00:00")


def test_each_run_replaces_the_stocks_and_scores(run):
    run()
    first = rows("stocks"), rows("scores")
    run()
    assert (rows("stocks"), rows("scores")) == first
    assert len(rows("score_runs")) == 2


def test_ac29_stocks_have_their_name_price_and_market_value(run):
    run(moved(OAK={PRICE_DATE: 50}), books={"ASH": {"assets": (1000, 199)}})
    by_ticker = {r[0]: r[1:] for r in rows("stocks")}
    assert by_ticker["OAK"] == ("Oak Inc.", 150, 15e6)
    # More than 50 times its total assets, so we don't believe its value (AC-43).
    assert by_ticker["ASH"] == ("Ash Inc.", 100, None)


def test_ac45_a_value_below_1_million_gives_no_value_scores(run):
    result = run(books={"OAK": {"shares": (9, 9)}, "ELM": {"shares": (10, 10)}})
    with connect() as conn:
        values = dict(conn.execute("SELECT ticker, market_value FROM stocks").fetchall())
    assert (values["OAK"], values["ELM"]) == (None, 1e6)
    for slug in ("BMdec", "SP", "Size"):
        assert "OAK" not in result[slug] and "ELM" in result[slug]
    assert "OAK" in result["GP"] and "OAK" in result["roaq"]


def break_lists(folder, close, monkeypatch):
    (folder / "nasdaqlisted.txt").unlink()


def break_yahoo(folder, close, monkeypatch):
    def broken(*_, **__):
        raise ConnectionError("Too many requests")

    monkeypatch.setattr(rebuild.yf, "download", broken)


def break_sec(folder, close, monkeypatch):
    (folder / "Archives/edgar/daily-index/xbrl/companyfacts.zip").unlink()


def forget_contact(folder, close, monkeypatch):
    monkeypatch.delenv("SEC_USER_AGENT")


def stop_two_prices(folder, close, monkeypatch):
    close.loc[PRICE_DATE, ["OAK", "ELM"]] = np.nan


@pytest.mark.parametrize(
    ("break_it", "message"),
    [
        (break_lists, "nasdaqlisted.txt"),
        (break_yahoo, "Too many requests"),
        (break_sec, "companyfacts.zip"),
        (forget_contact, "SEC_USER_AGENT"),
        (stop_two_prices, "8 of 10 stocks have a price for 2013-06-19"),
    ],
)
def test_ac30_a_failure_is_explained_and_keeps_the_old_scores(
    run, break_it, message, tmp_path, monkeypatch
):
    run()
    before = [rows(t) for t in ("stocks", "scores", "score_runs")]
    for copy in (tmp_path / "sec").glob("*"):
        copy.unlink()
    close = moved(OAK={"2013-06-03": 20})
    use_market(tmp_path, close, monkeypatch.setattr)
    break_it(tmp_path, close, monkeypatch)
    with pytest.raises(SystemExit) as stopped:
        scores.main()
    assert message in str(stopped.value)
    assert [rows(t) for t in ("stocks", "scores", "score_runs")] == before


def test_ac30_nine_in_ten_prices_are_enough(run):
    close = flat_prices()
    close.loc[PRICE_DATE, "OAK"] = np.nan
    assert run(close)


def test_scores_need_a_refresh_first(run):
    save_factors({})
    with pytest.raises(SystemExit, match="make refresh"):
        scores.main()


FIVE = TICKERS[:5]


def test_ac31_scores_from_best_to_worst(run):
    close = flat_prices(FIVE)
    for stock, rise in zip(FIVE, [5, 4, 3, 2, 1], strict=True):
        close.loc["2013-03-01":, stock] *= 1 + rise / 100
        close.loc["2013-06-03":, stock] *= 1 + rise / 100
    result = run(close, tickers=FIVE)
    assert [result["Mom6m"][s][1] for s in FIVE] == [100, 75, 50, 25, 0]
    # Reversal buys the stocks that fell most, so the lowest figure wins.
    assert [result["STreversal"][s][1] for s in FIVE] == [0, 25, 50, 75, 100]


def test_ac31_ties_count_as_half(run):
    close = flat_prices(FIVE)
    for stock, rise in zip(FIVE, [5, 5, 3, 2, 1], strict=True):
        close.loc["2013-03-01":, stock] *= 1 + rise / 100
    result = run(close, tickers=FIVE)
    assert [result["Mom6m"][s][1] for s in FIVE] == [87.5, 87.5, 50, 25, 0]


def test_a_stock_is_ranked_only_against_stocks_with_data(run):
    books = {"ASH": {"sales": 3000}, "BAY": {"sales": 2000}}
    sales = run(books=books, without_accounts=["IVY", "PEA"])["SP"]
    assert "IVY" not in sales
    assert sales["ASH"][1] == 100
    assert sales["BAY"][1] == pytest.approx(100 * 6 / 7)


def test_ac31_a_stock_with_no_others_to_beat_has_no_score(run):
    result = run(without_accounts=[t for t in TICKERS if t != "OAK"])
    from_prices = {"Mom12m", "Mom6m", "STreversal", "RealizedVol", "MaxRet"}
    assert result.keys() == from_prices
    assert all(by_stock.keys() == set(TICKERS) for by_stock in result.values())


def test_momentum_and_reversal_count_back_from_the_price_date(run):
    # The price date is 19 June. One month before is 19 May, a Sunday, so the price used is from
    # Friday the 17th. Six months before is 19 December.
    result = run(
        moved(
            OAK={"2012-12-19": 10, "2012-12-20": 20, "2013-05-17": 30, "2013-05-20": 40},
            ELM={"2013-06-19": -5},
        )
    )
    assert result["Mom6m"]["OAK"][0] == pytest.approx(1.2 * 1.3 - 1)
    assert result["STreversal"]["OAK"][0] == pytest.approx(0.4)
    assert result["STreversal"]["ELM"][0] == pytest.approx(-0.05)
    assert result["Mom6m"]["ELM"][0] == pytest.approx(0)
    # Twelve-month momentum would start on 19 June 2012.
    assert result["Mom12m"]["OAK"][0] == pytest.approx(1.1 * 1.2 * 1.3 - 1)


def test_ac41_scores_count_a_monthly_gain_above_300_percent_as_300(run):
    assert run(moved(OAK={"2013-06-03": 9900}))["STreversal"]["OAK"][0] == 3


def test_figures_from_accounts_by_hand(run):
    books = {
        "OAK": {
            "equity": 700,
            "sales": 2000,
            "costs": 1500,
            "income": 50,
            "assets": (1600, 2000),
            "current_assets": (300, 390),
            "shares": (100, 120),
        }
    }
    result = {slug: by_stock["OAK"][0] for slug, by_stock in run(books=books).items()}
    assert result["BMdec"] == pytest.approx(700 / 12_000)
    assert result["SP"] == pytest.approx(2000 / 12_000)
    assert result["Size"] == 12e6
    assert result["GP"] == pytest.approx(500 / 2000)
    assert result["roaq"] == pytest.approx(50 / 2000)
    assert result["AssetGrowth"] == pytest.approx(400 / 1600)
    assert result["Accruals"] == pytest.approx(90 / 1800)
    assert result["ShareIss1Y"] == pytest.approx(0.2)


@pytest.mark.parametrize(("filed", "counts"), [("2013-06-18", True), ("2013-06-19", False)])
def test_ac24_accounts_filed_on_the_price_date_are_too_late(run, filed, counts):
    assert ("OAK" in run(books={"OAK": {"filed": filed}})["GP"]) == counts


def test_ac34_doubling_the_price_halves_the_value_figures_and_no_others(run):
    before = run()
    after = run(moved(OAK={PRICE_DATE: 100}))
    for slug in ("BMdec", "SP"):
        assert after[slug]["OAK"][0] == pytest.approx(before[slug]["OAK"][0] / 2)
    for slug in ("GP", "roaq"):
        assert after[slug]["OAK"][0] == before[slug]["OAK"][0]
    for slug in ("BMdec", "SP", "GP", "roaq"):
        assert after[slug]["ELM"][0] == before[slug]["ELM"][0]


def test_prices_go_back_far_enough_to_adjust_old_share_counts(run, monkeypatch):
    run()
    asked = {}
    download = rebuild.yf.download

    def recorded(tickers, start, **rest):
        asked["start"] = start
        return download(tickers, **rest)

    monkeypatch.setattr(rebuild.yf, "download", recorded)
    scores.main()
    # A company's usual share count comes from 36 months of reports, each adjusted for later splits.
    start = date.fromisoformat(asked["start"])
    assert months_before(date.today(), 48) < start < months_before(date.today(), 36)
