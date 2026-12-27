"""Factors that need company accounts or share counts, checked against answers worked out by hand.

There are ten stocks, S0 to S9. Every price stands still at 100 and every company files the same
accounts, in thousands, apart from what each test changes. The top and bottom 10% are then one stock
each, and 20% is two.
"""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from app import accounts, rebuild
from tests.fixtures.made_up_sec import filing, in_thousands, write_sec

STOCKS = [f"S{i}" for i in range(10)]
COLUMNS = ["Sign", "Stock Weight", "LS Quantile", "Portfolio Period", "Start Month", "Filter"]
# As they are in SignalDoc.csv
RULES = {
    "Mom12m": (1, "EW", 0.1, 3, 6, None),
    "Mom6m": (1, "EW", 0.1, 3, 6, None),
    "STreversal": (-1, "EW", 0.1, 1, 6, None),
    "RealizedVol": (-1, "VW", 0.2, 1, 6, None),
    "MaxRet": (-1, "VW", 0.1, 1, 6, None),
    "Size": (-1, "EW", 0.5, 12, 6, None),
    "BMdec": (1, "EW", None, 12, 6, None),
    "SP": (1, "EW", None, 12, 6, None),
    "GP": (1, "VW", 0.2, 12, 6, None),
    "roaq": (1, "EW", 0.1, 1, 12, "abs(prc)>1"),
    "AssetGrowth": (-1, "EW", 0.1, 12, 6, None),
    "Accruals": (-1, "EW", 0.1, 12, 6, "abs(prc)>5"),
    "ShareIss1Y": (-1, "EW", None, 12, 6, None),
}
DOC = pd.DataFrame.from_dict(RULES, orient="index", columns=COLUMNS)

COVER = "EntityCommonStockSharesOutstanding"
DEFAULTS = {
    "assets": (1000, 1000),
    "current_assets": (300, 300),
    "equity": 500,
    "deferred": 0,
    "preferred": 0,
    "sales": 1000,
    "costs": 600,
    "nine_months": 30,
    "year": 40,
    "next_quarter": 10,
    "shares": (100, 100, 100),  # October 2011, October 2012 and April 2013
    "filed": "2013-02-20",
}


def company(**changes) -> list[list[dict]]:
    """Accounts for 2012 and the first quarter of 2013, as the SEC would have them.

    `changes` are in thousands.
    """
    assert changes.keys() <= DEFAULTS.keys()
    c = DEFAULTS | changes
    year = ("2012-01-01", "2012-12-31")
    filings = [
        filing("10-Q", "2011-11-04", (COVER, "2011-10-31", c["shares"][0])),
        filing(
            "10-Q",
            "2012-11-05",
            (COVER, "2012-10-31", c["shares"][1]),
            ("Assets", "2012-09-30", 1000),
            ("NetIncomeLoss", "2012-01-01", "2012-09-30", c["nine_months"]),
        ),
        filing(
            "10-K",
            c["filed"],
            ("Assets", "2011-12-31", c["assets"][0]),
            ("Assets", "2012-12-31", c["assets"][1]),
            ("AssetsCurrent", "2011-12-31", c["current_assets"][0]),
            ("AssetsCurrent", "2012-12-31", c["current_assets"][1]),
            ("LiabilitiesCurrent", "2011-12-31", 100),
            ("LiabilitiesCurrent", "2012-12-31", 100),
            ("CashAndCashEquivalentsAtCarryingValue", "2011-12-31", 50),
            ("CashAndCashEquivalentsAtCarryingValue", "2012-12-31", 50),
            ("StockholdersEquity", "2012-12-31", c["equity"]),
            ("DeferredIncomeTaxLiabilitiesNet", "2012-12-31", c["deferred"]),
            ("PreferredStockValue", "2012-12-31", c["preferred"]),
            ("Revenues", *year, c["sales"]),
            ("CostOfRevenue", *year, c["costs"]),
            ("NetIncomeLoss", *year, c["year"]),
        ),
        filing(
            "10-Q",
            "2013-05-06",
            (COVER, "2013-04-30", c["shares"][2]),
            ("NetIncomeLoss", "2013-01-01", "2013-03-31", c["next_quarter"]),
        ),
    ]
    return in_thousands(filings)


def daily_prices(moves, june, splits) -> rebuild.Prices:
    """Each month's percentage move happens on its first trading day.

    `june` makes a stock swing between 100 and that percentage more, every day of June 2013.
    """
    days = pd.bdate_range("2011-12-01", "2013-09-30")
    changes = pd.DataFrame(0.0, index=days, columns=STOCKS)
    for stock, by_month in moves.items():
        for month, percent in by_month.items():
            changes.loc[days[days.strftime("%Y-%m") == month][0], stock] = percent / 100
    close = 100 * (1 + changes).cumprod()
    in_june = days[days.strftime("%Y-%m") == "2013-06"]
    for stock, percent in june.items():
        close.loc[in_june[::2], stock] *= 1 + percent / 100
    return rebuild.Prices(adjusted=close, close=close, splits={s: [] for s in STOCKS} | splits)


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Rebuild every factor from made-up prices and accounts, and give one factor's returns."""
    monkeypatch.setattr(accounts, "SEC_URL", tmp_path.as_uri())
    monkeypatch.setenv("SEC_USER_AGENT", "Made-up tests test@example.com")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "db" / "test.db"))

    def rebuild_one(slug, books=None, moves=None, june=None, splits=None, banks=(), edit=None):
        companies = {s: company(**(books or {}).get(s, {})) for s in STOCKS}
        write_sec(tmp_path, companies, industries=dict.fromkeys(banks, 6021))
        prices = daily_prices(moves or {}, june or {}, splits or {})
        if edit:
            edit(prices)
        monkeypatch.setattr(rebuild, "listed_stocks", lambda: STOCKS)
        monkeypatch.setattr(rebuild, "download_prices", lambda tickers: prices)
        result = rebuild.rebuild_factors(DOC, "2013-08")
        assert result.error is None
        return result.returns[slug]

    return rebuild_one


def about(value):
    return pytest.approx(value, abs=0.01)


def july(**moves) -> dict:
    return {stock: {"2013-07": move} for stock, move in moves.items()}


def test_ac25_size_by_hand(run):
    big = {f"S{i}": {"shares": (400, 400, 400)} for i in range(5, 10)}
    returns = run("Size", big, july(S0=10, S9=5))
    # Five small stocks averaged 10 / 5, and five big ones 5 / 5.
    assert returns["2013-07"] == about(2 - 1)


def test_ac25_bmdec_by_hand(run):
    books = {
        "S0": {"equity": 900, "deferred": 100},  # 1,000
        "S1": {"equity": 950},
        "S2": {"equity": 1000, "preferred": 800},  # 200
        "S3": {"equity": 300},
    }
    moves = july(S0=6, S1=2, S2=-1, S3=3, S9=50)
    # S9 doubled in March. The market value is December's, so that changes nothing.
    moves["S9"]["2013-03"] = 100
    assert run("BMdec", books, moves)["2013-07"] == about((6 + 2) / 2 - (-1 + 3) / 2)


def test_ac25_sp_by_hand(run):
    moves = july(S0=4, S1=2, S2=1, S3=-3)
    moves["S0"]["2013-05"] = -50  # sales of 1,000 for a market value of 5,000, not 10,000
    moves["S3"]["2013-05"] = 100  # and for 20,000
    books = {"S1": {"sales": 3000}, "S2": {"sales": 100}}
    assert run("SP", books, moves)["2013-07"] == about((4 + 2) / 2 - (1 - 3) / 2)


def test_ac25_gp_by_hand(run):
    books = {
        "S0": {"costs": 200},
        "S1": {"costs": 300, "shares": (300, 300, 300)},
        "S2": {"costs": 900},
        "S3": {"costs": 1000},
        "S4": {"costs": 100},  # the highest, but it is a bank
    }
    moves = july(S0=8, S1=4, S2=-2, S3=0, S4=40)
    moves["S0"]["2013-08"], moves["S1"]["2013-08"] = 1, 2
    returns = run("GP", books, moves, banks=["S4"])
    # S1 is worth three times as much as S0.
    assert returns["2013-07"] == about((8 * 1 + 4 * 3) / 4 - (-2 + 0) / 2)
    # July's returns then change the weights: 10,800 and 31,200.
    assert returns["2013-08"] == about((1 * 10_800 + 2 * 31_200) / 42_000)


def test_ac25_roaq_by_hand(run):
    books = {
        # Fourth-quarter income is the year minus nine months: 70, -80 and 10 for everyone else.
        "S2": {"year": 100},
        "S3": {"year": -50},
        # First-quarter income, known from May.
        "S0": {"next_quarter": 50},
        "S1": {"next_quarter": -40},
        "S5": {"next_quarter": 900},  # the highest, but its price is below $1
    }
    moves = {
        "S2": {"2013-03": 6, "2013-06": 20},
        "S3": {"2013-03": 1},
        "S0": {"2013-06": 3},
        "S1": {"2013-06": -2},
        "S5": {"2013-05": -99.5, "2013-06": 70},
    }
    returns = run("roaq", books, moves)
    assert returns["2013-03"] == about(6 - 1)
    assert returns["2013-06"] == about(3 - -2)


def test_ac25_asset_growth_by_hand(run):
    books = {"S0": {"assets": (2000, 1800)}, "S1": {"assets": (1000, 1500)}}
    assert run("AssetGrowth", books, july(S0=2, S1=-3))["2013-07"] == about(2 - -3)


def test_ac25_accruals_by_hand(run):
    books = {
        "S1": {"current_assets": (300, 420)},
        "S2": {"current_assets": (300, 600)},  # the highest, but its price is $4
        "S3": {"current_assets": (300, 100)},  # the lowest, and its price was $40
    }
    moves = july(S1=1, S2=50, S3=5)
    moves["S2"]["2013-05"] = moves["S3"]["2013-05"] = -96
    # Yahoo shows S3 at $4 in June, because of this later 10-for-1 split.
    splits = {"S3": [(date(2013, 8, 15), 10.0)]}
    assert run("Accruals", books, moves, splits=splits)["2013-07"] == about(5 - 1)


def test_ac25_share_issuance_by_hand(run):
    books = {
        "S0": {"shares": (100, 80, 80)},
        "S1": {"shares": (100, 90, 90)},
        "S8": {"shares": (100, 150, 150)},
        "S9": {"shares": (100, 120, 120)},
        "S5": {"shares": (100, 200, 200)},  # only because of a 2-for-1 split
    }
    # Yahoo lists spin-offs as splits with odd ratios. They don't change the number of shares.
    splits = {"S5": [(date(2012, 6, 15), 2.0)], "S6": [(date(2012, 6, 15), 1.398)]}
    moves = july(S0=3, S1=1, S8=-1, S9=1, S5=30, S6=30)
    returns = run("ShareIss1Y", books, moves, splits=splits)
    assert returns["2013-07"] == about((3 + 1) / 2 - (-1 + 1) / 2)


def test_ac25_realized_volatility_by_hand(run):
    # S0 and S1 stand still through June, and S8 and S9 swing the most.
    june = {f"S{i}": 1 for i in range(2, 8)} | {"S7": 9, "S8": 4, "S9": 3}

    def listed_late(prices):  # S7 has ten trading days in June, which is too few
        prices.close.loc[:"2013-06-14", "S7"] = np.nan

    books = {"S1": {"shares": (300, 300, 300)}}
    moves = july(S0=2, S1=4, S7=60, S8=-1, S9=1)
    returns = run("RealizedVol", books, moves, june=june, edit=listed_late)
    # S1 is worth three times as much as S0.
    assert returns["2013-07"] == about((2 * 1 + 4 * 3) / 4 - (-1 + 1) / 2)


def test_ac25_maximum_return_by_hand(run):
    june = {f"S{i}": 1 for i in range(1, 9)} | {"S9": 5}
    assert run("MaxRet", None, july(S0=3, S9=-1), june=june)["2013-07"] == about(3 - -1)


def test_market_value_is_what_the_company_was_worth_at_the_time():
    later = date(2013, 8, 15)
    prices = daily_prices({}, {}, {"S0": [(later, 2.0)], "S1": [(later, 1.398)]})
    market = rebuild.Market(prices)
    assert market.share_splits["S0"] == [(later, 2.0)] and market.share_splits["S1"] == []
    # Both reported 100,000 shares. Yahoo now shows 100 as the June price of every stock.
    shares = pd.DataFrame(1e5, index=market.last_days, columns=STOCKS).assign(S0=2e5)
    figures = {"shares": shares, "assets": shares * 1000}
    market.add_accounts(accounts.Accounts(figures, set(), {}, 0))
    june, september = market.market_value.loc["2013-06"], market.market_value.loc["2013-09"]
    assert june["S0"] == 200 * 1e5  # $200 a share before the split
    assert june["S1"] == pytest.approx(139.8 * 1e5)  # $139.80 before the spin-off
    assert (september["S0"], september["S1"]) == (100 * 2e5, 100 * 1e5)


@pytest.mark.parametrize("ratio", [2, 1.5, 4 / 3, 1.25, 1.1, 1.05, 0.5, 0.1, 1 / 15, 0.04, 0.222])
def test_real_splits_change_the_number_of_shares(ratio):
    assert rebuild.changes_shares(ratio)


@pytest.mark.parametrize("ratio", [1.398, 1.2484394506866416, 1.139, 1.461, 1.019, 1.281, 2.044])
def test_spin_offs_do_not_change_the_number_of_shares(ratio):
    assert not rebuild.changes_shares(ratio)


@pytest.mark.parametrize(("filed", "expected"), [("2013-06-27", 2 - -3), ("2013-06-28", 0 - -3)])
def test_ac24_accounts_filed_on_the_last_trading_day_are_too_late(run, filed, expected):
    # Stocks are chosen at the end of Friday 28 June. Without S0's accounts, the stocks whose
    # assets stayed level are the best there are.
    books = {"S0": {"assets": (2000, 1800), "filed": filed}, "S1": {"assets": (1000, 1500)}}
    assert run("AssetGrowth", books, july(S0=2, S1=-3))["2013-07"] == about(expected)


def test_each_class_of_shares_has_the_whole_value_and_they_split_the_weight():
    prices = daily_prices({"S1": {"2013-06": -99}}, {}, {})
    market = rebuild.Market(prices)
    # Like Berkshire Hathaway, the company behind S0 and S1 counts its shares in terms of the
    # dearer class. S2 is on its own, and nobody knows which company S3 belongs to.
    shares = pd.DataFrame(1e5, index=market.last_days, columns=STOCKS)
    figures = {"shares": shares, "assets": shares * 1000}
    market.add_accounts(accounts.Accounts(figures, set(), {"S0": 1, "S1": 1, "S2": 2}, 0))
    june = market.market_value.loc["2013-06"]
    assert (june["S0"], june["S1"], june["S2"], june["S3"]) == (1e7, 1e7, 1e7, 1e7)
    weights = market.weights.loc["2013-06"]
    assert (weights["S0"], weights["S1"], weights["S2"], weights["S3"]) == (5e6, 5e6, 1e7, 1e7)


def test_a_company_with_two_share_classes_counts_once(run, monkeypatch):
    books = {"S0": {"costs": 200, "shares": (300, 300, 300)}, "S1": {"costs": 300}}
    real = accounts.read_accounts

    def three_classes(*args):
        result = real(*args)
        result.companies |= dict.fromkeys(["S0", "S8", "S9"], 1000)
        return result

    monkeypatch.setattr(accounts, "read_accounts", three_classes)
    # S0's three classes share its value, so this one weighs the same as S1.
    assert run("GP", books, july(S0=8, S1=4))["2013-07"] == about((8 + 4) / 2)


def test_ac43_a_value_above_50_times_total_assets_or_without_any_does_not_count():
    market = rebuild.Market(daily_prices({}, {}, {}))
    shares = pd.DataFrame(1e5, index=market.last_days, columns=STOCKS)  # worth $10 million
    assets = shares * 0 + 1e6
    figures = {"shares": shares, "assets": assets.assign(S0=200_000, S1=199_000, S2=np.nan)}
    market.add_accounts(accounts.Accounts(figures, set(), {}, 0))
    june = market.market_value.loc["2013-06"]
    assert june["S0"] == 1e7
    assert np.isnan(june["S1"]) and np.isnan(june["S2"])
    assert market.weights.loc["2013-06"].isna().tolist() == [False, True, True] + [False] * 7


def test_ac45_a_value_below_1_million_does_not_count():
    market = rebuild.Market(daily_prices({}, {}, {}))
    shares = pd.DataFrame(1e5, index=market.last_days, columns=STOCKS)
    shares = shares.assign(S0=10_000, S1=9_999, S2=1)  # at $100 each
    figures = {"shares": shares, "assets": shares * 0 + 1e6}
    market.add_accounts(accounts.Accounts(figures, set(), {}, 0))
    assert market.market_value.loc["2013-06", "S0"] == 1e6
    assert market.market_value.loc["2013-06"].isna().tolist() == [False, True, True] + [False] * 7


def test_ac45_factors_that_need_a_value_skip_a_company_below_1_million(run):
    # S0 would be the smallest company and the cheapest one for its sales.
    books = {"S0": {"shares": (9, 9, 9)}, "S1": {"sales": 3000}, "S2": {"sales": 2000}}
    moves = july(S0=50, S1=4, S2=2)
    # The other seven stand still, and ties at the bottom take in all of them.
    assert run("SP", books, moves)["2013-07"] == about((4 + 2) / 2)


def test_ac27_without_a_contact_only_the_price_factors_are_rebuilt(run, monkeypatch):
    prices = daily_prices({"S0": {"2013-01": 5}, "S1": {"2013-01": -5}}, {}, {})
    monkeypatch.delenv("SEC_USER_AGENT")
    monkeypatch.setattr(rebuild, "listed_stocks", lambda: STOCKS)
    monkeypatch.setattr(rebuild, "download_prices", lambda tickers: prices)
    result = rebuild.rebuild_factors(DOC, "2013-08")
    assert set(result.returns) == {"Mom12m", "Mom6m", "STreversal"}
    assert result.missing_pct == {}
    assert "SEC_USER_AGENT" in str(result.error)


@pytest.mark.parametrize(
    ("step", "kept"),
    [("download_prices", set()), ("read_accounts", {"Mom12m", "Mom6m", "STreversal"})],
)
def test_ac23_a_failure_nobody_expected_does_not_stop_the_refresh(run, monkeypatch, step, kept):
    def broken(*_):
        raise KeyError("Exchange")  # as if a file came with new column names

    monkeypatch.setattr(rebuild, "listed_stocks", lambda: STOCKS)
    monkeypatch.setattr(rebuild, "download_prices", lambda tickers: daily_prices({}, {}, {}))
    monkeypatch.setattr(rebuild if step == "download_prices" else accounts, step, broken)
    result = rebuild.rebuild_factors(DOC, "2013-08")
    assert set(result.returns) == kept
    assert str(result.error) == "unexpected KeyError: 'Exchange'"


def test_ac26_the_missing_share_goes_with_factors_that_use_accounts(run, monkeypatch, tmp_path):
    run("Size")
    floats = filing("10-K", "2013-02-20", ("EntityPublicFloat", "2012-06-30", 1e9))
    write_sec(tmp_path, {s: [*company(), floats] for s in STOCKS}, unlisted=[[floats]] * 10)
    for copy in (tmp_path / "db" / "sec").iterdir():
        copy.unlink()
    result = rebuild.rebuild_factors(DOC, "2013-08")
    assert result.missing_pct == dict.fromkeys(set(RULES) - {"Mom12m", "Mom6m", "STreversal"}, 50)
