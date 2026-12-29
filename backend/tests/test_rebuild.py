import warnings
from datetime import date

import numpy as np
import pandas as pd
import pytest

from app import rebuild
from app.sources import SourceError

QUARTERLY = {
    "Sign": 1.0,
    "Stock Weight": "EW",
    "LS Quantile": 0.1,
    "Portfolio Period": 3.0,
    "Start Month": 6.0,
    "Filter": None,
}
PAPERS = {
    "Mom12m": QUARTERLY,
    "Mom6m": QUARTERLY,
    "STreversal": QUARTERLY | {"Sign": -1.0, "Portfolio Period": 1.0},
}


def prices(moves: dict[str, dict[str, float]], start="2011-12", end="2013-06") -> pd.DataFrame:
    """Month-end prices for ten stocks that stand still, apart from these percentage moves.

    With ten stocks, the top and bottom 10% are one stock each, so a factor's return is one stock's
    return minus another's.
    """
    months = pd.period_range(start, end, freq="M")
    returns = pd.DataFrame(0.0, index=months, columns=[f"S{i}" for i in range(10)])
    for stock, by_month in moves.items():
        for month, percent in by_month.items():
            returns.loc[month, stock] = percent / 100
    frame = 100 * (1 + returns).cumprod()
    frame.index = months.to_timestamp(how="end").normalize()
    return frame


def market(frame: pd.DataFrame) -> rebuild.Market:
    return rebuild.Market(rebuild.Prices(adjusted=frame, close=frame, splits={}))


def rebuilt(slug: str, frame: pd.DataFrame) -> pd.Series:
    series = rebuild.factor_returns(slug, market(frame), PAPERS[slug])
    series.index = series.index.astype(str)
    return series


def test_ac20_streversal_by_hand():
    frame = prices(
        {
            "S0": {"2013-01": -10, "2013-02": 5},  # January's worst, so bought for February
            "S1": {"2013-01": 20, "2013-02": -2, "2013-03": 4},  # January's best; February's worst
            "S2": {"2013-03": 1},
        }
    )
    series = rebuilt("STreversal", frame)
    assert series["2013-02"] == pytest.approx(5 - -2, abs=0.01)
    # February's worst was S1 (-2%) and its best was S0 (+5%), which then stood still.
    assert series["2013-03"] == pytest.approx(4 - 0, abs=0.01)


def test_ac20_mom6m_by_hand():
    frame = prices(
        {
            # The winner and loser from July to November, the window for December's choice.
            "S0": {"2012-08": 10, "2012-10": 10, "2013-01": 5, "2013-02": 2, "2013-03": 1},
            "S1": {"2012-09": -20, "2013-01": 1, "2013-02": 4, "2013-03": -3, "2013-04": 3},
            # December is the latest month, so it is skipped, and the choice then holds until March.
            "S2": {"2012-12": 200, "2013-02": 50, "2013-04": -7},
            # A big gain in February 2012 is too old to count.
            "S3": {"2012-02": 90, "2013-01": 30},
        }
    )
    series = rebuilt("Mom6m", frame)
    assert series["2013-01"] == pytest.approx(5 - 1, abs=0.01)
    assert series["2013-02"] == pytest.approx(2 - 4, abs=0.01)
    assert series["2013-03"] == pytest.approx(1 - -3, abs=0.01)
    # March's choice looks at October to February: S2 leads, and S1's fall in September has dropped
    # out, so every other stock is level or up and the bottom 10% is all the level ones.
    assert series["2013-04"] == pytest.approx(-7 - 0, abs=0.01)


def test_ac20_mom12m_by_hand():
    frame = prices(
        {
            # January to November 2012 is the window for December's choice.
            "S3": {"2012-01": 60, "2013-01": 7},
            "S0": {"2012-10": 30, "2013-01": 1},
            "S1": {"2012-02": -40, "2013-01": 2, "2013-02": -6},
            "S2": {"2012-12": 200, "2013-01": 50},
        }
    )
    series = rebuilt("Mom12m", frame)
    assert series["2013-01"] == pytest.approx(7 - 2, abs=0.01)
    assert series["2013-02"] == pytest.approx(0 - -6, abs=0.01)


@pytest.mark.parametrize("slug", PAPERS)
@pytest.mark.parametrize("month", ["2013-02", "2013-04"])
def test_ac19_prices_during_a_month_never_change_what_is_held_in_it(slug, month):
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2011-12-01", "2013-09-30")
    steps = rng.normal(0, 0.02, (len(days), 40))
    frame = pd.DataFrame(100 * np.exp(steps.cumsum(axis=0)), index=days)
    frame.columns = [f"S{i}" for i in range(40)]
    changed = frame.copy()
    during = changed.index.to_period("M") == month
    changed[during] *= rng.uniform(0.2, 5, (during.sum(), 40))

    def held(f):
        return rebuild.holdings(slug, market(f), PAPERS[slug])

    before, after = held(frame), held(changed)
    pd.testing.assert_frame_equal(before.loc[:month], after.loc[:month])
    assert (before.loc[month] == 1).sum() == (before.loc[month] == -1).sum() == 4
    # The new prices do change what is held later on, so the check above means something.
    assert not before.loc[month:].equals(after.loc[month:])


def test_ac41_a_monthly_gain_above_300_percent_counts_as_300():
    frame = prices({"S0": {"2013-01": 2_499_900, "2013-02": 300, "2013-03": 299, "2013-04": -50}})
    returns = rebuild.monthly_returns(frame)["S0"]
    assert returns["2013-01"] == returns["2013-02"] == 3.0
    assert returns["2013-03"] == pytest.approx(2.99)
    assert returns["2013-04"] == pytest.approx(-0.5)


def test_ac41_the_limit_applies_when_choosing_stocks_and_when_adding_up_returns():
    frame = prices(
        {
            # With the limit S0 doubles (4 x 0.5) and S1 is ahead. Without it S0 would be.
            "S0": {"2012-08": 10_000, "2012-09": -50},
            "S1": {"2012-10": 150, "2013-01": 900},
            "S2": {"2012-10": -10},
        }
    )
    assert rebuilt("Mom6m", frame)["2013-01"] == pytest.approx(300, abs=0.01)


def test_a_stock_needs_its_whole_window_of_prices_to_be_chosen():
    frame = prices({"S0": {"2012-10": 50, "2013-01": 8}, "S1": {"2012-10": 30, "2013-01": 3}})
    frame.loc[:"2012-08", "S0"] = np.nan  # listed in September 2012, so too new
    assert rebuilt("Mom6m", frame)["2013-01"] == pytest.approx(3, abs=0.01)


def test_rebuild_covers_the_agreed_months(monkeypatch):
    # One stock rises and one falls every month, so there is always a winner and a loser to choose.
    months = pd.period_range("2012-01", "2013-06", freq="M").astype(str)
    frame = prices({"S0": dict.fromkeys(months, 10), "S1": dict.fromkeys(months, -10)})
    monkeypatch.setattr(rebuild, "listed_stocks", lambda: list(frame.columns))
    monkeypatch.setattr(
        rebuild, "download_prices", lambda tickers: rebuild.Prices(frame, frame, {})
    )
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    doc = pd.DataFrame(PAPERS).T
    result = rebuild.rebuild_factors(doc, last_month="2013-04")
    assert set(result.returns) == {"Mom12m", "Mom6m", "STreversal"}
    for returns in result.returns.values():
        assert list(returns) == ["2013-01", "2013-02", "2013-03", "2013-04"]


LISTS = {
    "nasdaqlisted.txt": """\
Symbol|Security Name|Market Category|Test Issue|Financial Status|Round Lot Size|ETF|NextShares
AAPL|Apple Inc. - Common Stock|Q|N|N|100|N|N
NA|Nano Labs Ltd - Class A Ordinary Shares|G|N|N|100|N|N
QQQ|Invesco QQQ Trust, Series 1|G|N|N|100|Y|N
ZVZZT|NASDAQ TEST STOCK Common Stock|G|Y|N|100|N|N
BIAFW|bioAffinity Technologies, Inc. - Warrant|S|N|N|100|N|N
TDWDU|Tailwind 2.0 Acquisition Corp. - Unit|G|N|N|100|N|N
IQ|iQIYI, Inc. - American Depositary Shares|Q|N|N|100|N|N
File Creation Time: 1211202618:01|||||||
""",
    "otherlisted.txt": """\
ACT Symbol|Security Name|Exchange|CQS Symbol|ETF|Round Lot Size|Test Issue|NASDAQ Symbol
BRK.B|Berkshire Hathaway Inc. Class B Common Stock|N|BRK.B|N|1|N|BRK.B
IOR|Income Opportunity Realty Investors, Inc. Common Stock|A|IOR|N|100|N|IOR
SF$D|Stifel Financial Corporation 4.50% Preferred Stock, Series D|N|SFpD|N|100|N|SF-D
EHI|Western Asset Global High Income Fund Inc Common Stock|N|EHI|N|100|N|EHI
SPY|SPDR S&P 500|P|SPY|Y|100|N|SPY
ARCA|Listed On Another Exchange Common Stock|P|ARCA|N|100|N|ARCA
File Creation Time: 1211202618:01|||||||
""",
}


def test_listed_stocks_are_common_shares_on_the_three_exchanges(tmp_path, monkeypatch):
    for name, text in LISTS.items():
        (tmp_path / name).write_text(text)
    monkeypatch.setattr(rebuild, "LISTS_URL", tmp_path.as_uri())
    assert rebuild.listed_stocks() == ["AAPL", "BRK-B", "IOR", "NA"]


@pytest.mark.parametrize(
    ("name", "kept"),
    [
        ("Blackrock Core Bond Trust", False),
        ("Gabelli Equity Trust, Inc. (The) Common Stock", False),
        ("Invesco Municipal Opportunity Trust Common Stock", False),
        ("XAI Floating Rate & Alternative Income Trust Common Shares", False),
        ("Entergy New Orleans, LLC First Mortgage Bonds, 5.0% Series due 2052", False),
        ("PPlus Tr GSC-2 Tr Ctf Fltg Rate", False),
        ("SAP SE ADS", False),
        ("Nanobiotix S.A. - ADSs", False),
        ("Mizuho Financial Group, Inc. Sponosred ADR (Japan)", False),
        ("Adamas Trust, Inc. - 8.00% Series D Cumulative Redeemable Preferred Stock", False),
        ("Preferred Bank - 8.00% Series A Preferred Stock", False),
        # Companies with much the same words in their names
        ("BlackRock, Inc. Common Stock", True),
        ("Invesco Mortgage Capital Inc. Common Stock", True),
        ("Franklin BSP Realty Trust, Inc. Common Stock", True),
        ("Universal Health Realty Income Trust Common Stock", True),
        ("Office Properties Income Trust - Common shares of beneficial interest", True),
        ("Our Bond, Inc. - Common Stock", True),
        ("ADS-TEC ENERGY PLC - Ordinary Shares", True),
        ("Preferred Bank - Common Stock", True),
    ],
)
def test_ac44_funds_and_bonds_are_told_from_companies_by_name(name, kept, tmp_path, monkeypatch):
    for file, text in LISTS.items():
        (tmp_path / file).write_text(text.replace("Apple Inc. - Common Stock", name))
    monkeypatch.setattr(rebuild, "LISTS_URL", tmp_path.as_uri())
    assert ("AAPL" in rebuild.listed_stocks()) == kept


@pytest.mark.parametrize(
    ("listed", "name"),
    [
        ("Apple Inc. - Common Stock", "Apple Inc."),
        ("Alphabet Inc. - Class C Capital Stock", "Alphabet Inc."),
        ("Berkshire Hathaway Inc. New Common Stock", "Berkshire Hathaway Inc."),
        ("Coca-Cola Company (The) Common Stock", "Coca-Cola Company"),
        ("Lennar Corporation Class B", "Lennar Corporation"),
        ("Garmin Ltd. Common Stock (Switzerland)", "Garmin Ltd."),
        ("ASML Holding N.V. - New York Registry Shares", "ASML Holding N.V."),
        ("SLB Limited Common Shares", "SLB Limited"),
        ("Visa Inc.", "Visa Inc."),
        ("Dogness (International) Corp. - Common Stock", "Dogness (International) Corp."),
    ],
)
def test_companies_are_named_without_their_kind_of_stock(listed, name):
    assert rebuild.company_name(listed) == name


def test_ac23_a_missing_stock_list_is_named(tmp_path, monkeypatch):
    monkeypatch.setattr(rebuild, "LISTS_URL", tmp_path.as_uri())
    with pytest.raises(SourceError, match="nasdaqlisted.txt"):
        rebuild.listed_stocks()


def fake_yahoo(missing: int):
    """Like yfinance, gives a column of blanks for a stock it can't find."""

    def download(tickers, **_):
        days = pd.bdate_range("2013-01-01", periods=3)
        close = pd.DataFrame(1.0, index=days, columns=tickers)
        splits = close * 0
        splits.loc["2013-01-02", tickers[-1]] = 2
        close[[t for t in tickers if int(t[1:]) < missing]] = np.nan
        return pd.concat({"Adj Close": close * 0.9, "Close": close, "Stock Splits": splits}, axis=1)

    return download


def test_ac23_prices_count_as_failed_below_90_percent(monkeypatch):
    tickers = [f"S{i}" for i in range(500)]
    monkeypatch.setattr(rebuild.yf, "download", fake_yahoo(missing=50))
    prices = rebuild.download_prices(tickers)
    assert prices.close.shape == prices.adjusted.shape == (3, 450)
    assert prices.close.iloc[0, 0] == 1 and prices.adjusted.iloc[0, 0] == 0.9
    assert prices.splits.keys() == set(prices.close.columns)
    assert prices.splits["S499"] == [(date(2013, 1, 2), 2)]
    assert prices.splits["S450"] == []
    monkeypatch.setattr(rebuild.yf, "download", fake_yahoo(missing=51))
    with pytest.raises(SourceError, match="449 of 500"):
        rebuild.download_prices(tickers)


def test_days_stay_in_order_when_batches_have_different_ones(monkeypatch):
    def download(tickers, **_):
        data = fake_yahoo(missing=0)(tickers)
        return data.drop(data.index[1 if tickers == ["S0"] else 0])

    monkeypatch.setattr(rebuild.yf, "download", download)
    monkeypatch.setattr(rebuild, "BATCH", 1)
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # pandas warns that it will stop sorting them for us
        prices = rebuild.download_prices(["S0", "S1"])
    assert [str(day.date()) for day in prices.close.index] == [
        "2013-01-01",
        "2013-01-02",
        "2013-01-03",
    ]


def test_an_adjusted_price_below_zero_counts_as_missing(monkeypatch):
    # Yahoo takes later dividends off earlier prices, and some companies have paid out more in one
    # go than their shares cost.
    def download(tickers, **_):
        data = fake_yahoo(missing=0)(tickers)
        data.loc["2013-01-01", ("Adj Close", "S0")] = -12.5
        data.loc["2013-01-02", ("Adj Close", "S0")] = 0
        return data

    monkeypatch.setattr(rebuild.yf, "download", download)
    prices = rebuild.download_prices(["S0", "S1"])
    assert prices.adjusted["S0"].isna().tolist() == [True, True, False]
    assert prices.adjusted["S1"].notna().all() and prices.close.notna().all(axis=None)


def test_ac23_an_error_from_yahoo_counts_as_failed(monkeypatch):
    def broken(*_, **__):
        raise ConnectionError("Too many requests")

    monkeypatch.setattr(rebuild.yf, "download", broken)
    with pytest.raises(SourceError, match="Yahoo.*Too many requests"):
        rebuild.download_prices(["AAPL"])
