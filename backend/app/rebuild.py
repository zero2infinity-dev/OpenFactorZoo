"""Our own rebuild of some factors from today's stocks, Yahoo's prices and the SEC's accounts.

It follows Chen and Zimmermann's code: rank the stocks on last month's signal, buy one end, sell the
other, and hold for as long as the paper did. It never decides a verdict.
"""

import re
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field

import pandas as pd
import yfinance as yf

from . import accounts
from .sources import SourceError, fetch

LISTS_URL = "https://www.nasdaqtrader.com/dynamic/SymDir"
NOT_COMMON_STOCK = (
    r"(?i)warrant|\brights?\b|\bunits?\b|depositar|depository|\bnotes?\b|debenture|"
    r"\bfund\b|closed.end|\bETN|subordinated|\bAD[RS]s?\b(?!-)|"
    r"preferred(?! bank\b)|"  # Preferred Bank is a company
    # Bonds, and certificates backed by them
    r"mortgage bonds|\bSTRATS\b|\bCorTS\b|certificates|\bTr Ct|\bTr Certs|"
    # Funds that don't call themselves one. Property companies use some of the same words.
    r"municipal|\b(?:term|opportunity) trust\b|(?<!realty )(?<!properties )\bincome trust\b|"
    r"^(?!.*realty)(?:the )?(?:abrdn|barings (?:corporate|participation)|blackrock|eaton vance|"
    r"franklin|gabelli|gamco|invesco|john hancock|nuveen|royce)\b"
    r".*\b(?:trust|beneficial|investors|portfolio|opp)\b"
)
# Where a listed name stops naming the company, such as " - Common Stock" or " Class B".
KIND_OF_STOCK = (
    r"(?i) - |,? (?:new )?(?:class|series) [a-z]\b|"
    r"\s*\b(?:(?:new|registered|subordinate) )*(?:common|ordinary|capital|registry|voting)\s+"
    r"(?:stock|shares?)\b| shares of beneficial| common\b"
)

FIRST_MONTH = "2013-01"
# 12-month momentum needs the 11 monthly returns before December 2012, so prices from the month
# before those.
FIRST_PRICE = "2011-12-01"
BATCH = 200
ENOUGH = 0.9  # fewer stocks than this and the download counts as failed
MAX_GAIN = 3.0  # 300% in a month; some of Yahoo's prices are plainly wrong
# A company's value in terms of its total assets. More means that a price or share count is wrong.
# Without total assets there is no telling, so the company has no value.
MAX_VALUE = 50
# Too little for a company listed on these exchanges. It mostly means that the share count is out of
# date after a merger or a large reverse split.
MIN_VALUE = 1e6  # dollars


@dataclass
class Prices:
    adjusted: pd.DataFrame  # daily closes adjusted for splits and dividends
    close: pd.DataFrame  # daily closes adjusted for splits alone
    splits: dict[str, list[accounts.Split]]  # for every stock, even if it has none


@dataclass
class Rebuild:
    returns: dict[str, dict[str, float]] = field(default_factory=dict)  # by factor, then month
    missing_pct: dict[str, float | None] = field(default_factory=dict)  # by factor, with accounts
    error: SourceError | None = None  # why some factors, or all of them, are absent


def company_name(listed: str) -> str:
    """A listed name without its kind of stock or a note in brackets at the end."""
    name = re.split(KIND_OF_STOCK, listed)[0]
    return re.sub(r"\s*\([^)]*\)$", "", name.strip()).strip(" ,")


def listed_companies() -> dict[str, str]:
    """Yahoo's tickers and names for the common stocks on NYSE, Nasdaq and NYSE American today."""

    def read(file: str) -> pd.DataFrame:
        # There is a real ticker called NA.
        return fetch(
            LISTS_URL, file, lambda f: pd.read_csv(f, sep="|", dtype=str, keep_default_na=False)
        )

    nasdaq = read("nasdaqlisted.txt").rename(columns={"Symbol": "ticker"})
    other = read("otherlisted.txt").rename(columns={"ACT Symbol": "ticker"})
    other = other[other["Exchange"].isin(["N", "A"])]
    stocks = pd.concat([nasdaq, other])
    stocks = stocks[
        (stocks["Test Issue"] == "N")
        & (stocks["ETF"] == "N")
        & ~stocks["ticker"].str.contains("$", regex=False)
        & ~stocks["Security Name"].str.contains(NOT_COMMON_STOCK)
    ]
    names = stocks["Security Name"].map(company_name)
    return dict(sorted(zip(stocks["ticker"].str.replace(".", "-"), names, strict=True)))


def listed_stocks() -> list[str]:
    return list(listed_companies())


def download_prices(tickers: list[str], start: str = FIRST_PRICE) -> Prices:
    batches = []
    for i in range(0, len(tickers), BATCH):
        try:
            data = yf.download(
                tickers[i : i + BATCH],
                start=start,
                auto_adjust=False,
                actions=True,
                progress=False,
            )
            batches.append(data[["Adj Close", "Close", "Stock Splits"]])
        except Exception as e:  # yfinance raises many kinds, and they all mean no prices
            raise SourceError(f"could not get prices from Yahoo: {e}") from e
    data = pd.concat(batches, axis=1, sort=True)
    close = data["Close"].dropna(axis=1, how="all")
    if close.shape[1] < ENOUGH * len(tickers):
        raise SourceError(
            f"Yahoo returned prices for only {close.shape[1]} of {len(tickers)} stocks"
        )
    splits = {
        ticker: [(day.date(), ratio) for day, ratio in ratios[ratios > 0].items()]
        for ticker, ratios in data["Stock Splits"][close.columns].items()
    }
    adjusted = data["Adj Close"][close.columns]
    # Taking off a dividend bigger than the price leaves less than nothing, which isn't a price.
    return Prices(adjusted.where(adjusted > 0), close, splits)


def monthly_returns(prices: pd.DataFrame, day_months=None) -> pd.DataFrame:
    """Each stock's return in each month, as a fraction, from one month's last price to the next."""
    if day_months is None:
        day_months = prices.index.to_period("M")
    return prices.groupby(day_months).last().pct_change(fill_method=None).clip(upper=MAX_GAIN)


def changes_shares(ratio: float) -> bool:
    """Whether one of Yahoo's splits is a real one, such as 2, 1.05 or 1/15.

    It also lists spin-offs as splits, with odd ratios such as 1.139. Those change only the price.
    They are always above 1, because the price falls.
    """
    return ratio < 1 or any(abs(n - round(n)) < 0.01 for n in (ratio * 100, ratio * 3))


class Market:
    """What the signals are worked out from, with a row for each month and a column for each stock.

    Months are calendar months, unless `day_months` gives the one that each day belongs to. The
    figures that need company accounts are there only after `add_accounts`.
    """

    def __init__(self, prices: Prices, day_months=None):
        self.daily = prices.adjusted.pct_change(fill_method=None)
        self.day_months = prices.close.index.to_period("M") if day_months is None else day_months
        self.returns = monthly_returns(prices.adjusted, self.day_months)
        self.close = prices.close.groupby(self.day_months).last()
        days = prices.close.index.to_series().groupby(self.day_months).last()
        self.last_days = [day.date() for day in days]

        # What Yahoo's prices were at the time, before any later split or spin-off. Then how many
        # of today's shares one share has become since.
        self.price = self.close.copy()
        self.shares_since = self.close * 0 + 1
        self.share_splits = {
            stock: [(day, ratio) for day, ratio in splits if changes_shares(ratio)]
            for stock, splits in prices.splits.items()
        }
        for splits, table in (
            (prices.splits, self.price),
            (self.share_splits, self.shares_since),
        ):
            for stock, stock_splits in splits.items():
                for split_day, ratio in stock_splits:
                    table.loc[[day < split_day for day in self.last_days], stock] *= ratio

    def add_accounts(self, known: accounts.Accounts) -> None:
        self.figures = {
            name: figures.set_axis(self.close.index) for name, figures in known.figures.items()
        }
        # The counts are in today's shares, so turn them back into the shares of the time.
        value = self.price * self.figures["shares"] / self.shares_since
        value = value.where((value >= MIN_VALUE) & (value <= MAX_VALUE * self.figures["assets"]))
        # A count covers every class of shares, sometimes in terms of the dearest one, as with
        # Berkshire Hathaway. So each class has the highest value of any, and they split its weight.
        company = [known.companies.get(stock, stock) for stock in value.columns]
        classes = value.T.groupby(company, sort=False)
        self.market_value = classes.transform("max").T
        self.weights = self.market_value / classes.transform("size")
        self.non_financial = sorted(known.non_financial)


Signal = Callable[[Market], pd.DataFrame]


def momentum(months: int) -> Signal:
    """The return over the past so many months, skipping the latest one."""
    return lambda m: (
        (1 + m.returns).shift(1).rolling(months - 1).apply(lambda growth: growth.prod(), raw=True)
        - 1
    )


def volatility(m: Market) -> pd.DataFrame:
    """How much the daily returns varied, for stocks with at least 15 of them in the month."""
    by_month = m.daily.groupby(m.day_months)
    return by_month.std().where(by_month.count() >= 15)


def book_to_market(m: Market) -> pd.DataFrame:
    decembers = m.market_value[m.market_value.index.month == 12]
    return m.figures["book_equity"] / decembers.reindex(m.close.index, method="ffill")


PRICE_SIGNALS: dict[str, Signal] = {
    "Mom12m": momentum(12),
    "Mom6m": momentum(6),
    "STreversal": lambda m: m.returns,
}
ACCOUNT_SIGNALS: dict[str, Signal] = {
    "RealizedVol": volatility,
    "MaxRet": lambda m: m.daily.groupby(m.day_months).max(),
    "Size": lambda m: m.market_value,
    "BMdec": book_to_market,
    "SP": lambda m: m.figures["sales"] / m.market_value,
    "GP": lambda m: m.figures["gross_profitability"].loc[:, m.non_financial],
    "roaq": lambda m: m.figures["roaq"],
    "AssetGrowth": lambda m: m.figures["asset_growth"],
    "Accruals": lambda m: m.figures["accruals"],
    "ShareIss1Y": lambda m: m.figures["share_growth"],
}
SIGNALS = PRICE_SIGNALS | ACCOUNT_SIGNALS


def lowest_price(paper: pd.Series) -> float:
    """The paper's price filter, such as "abs(prc)>5"."""
    if pd.isna(paper["Filter"]):
        return 0
    return float(re.fullmatch(r"abs\(prc\)>(\d+)", paper["Filter"])[1])


def holdings(slug: str, market: Market, paper: pd.Series) -> pd.DataFrame:
    """What is held during each month: 1 for stocks bought, -1 for stocks sold, 0 for the rest."""
    signal = SIGNALS[slug](market) * paper["Sign"]
    signal = signal.reindex(columns=market.close.columns)
    signal = signal.where(market.price > lowest_price(paper))
    cut = 0.2 if pd.isna(paper["LS Quantile"]) else paper["LS Quantile"]
    low, high = signal.quantile(cut, axis=1), signal.quantile(1 - cut, axis=1)
    sold = signal.le(low, axis=0)
    bought = signal.ge(high, axis=0) & ~sold
    chosen = bought.astype(int) - sold.astype(int)

    # Stocks are chosen at the end of every so many months, counting from the start month.
    due = (chosen.index.month - int(paper["Start Month"])) % int(paper["Portfolio Period"]) == 0
    return chosen[due].reindex(chosen.index, method="ffill").shift(1).fillna(0)


def factor_returns(slug: str, market: Market, paper: pd.Series) -> pd.Series:
    """The stocks bought minus the stocks sold, as a percentage a month.

    Stocks count equally, or by what their company was worth at the end of the month before.
    """
    held = holdings(slug, market, paper)
    by_size = paper["Stock Weight"] == "VW"

    def average(side: int) -> pd.Series:
        returns = market.returns.where(held == side)
        if not by_size:
            return returns.mean(axis=1)
        weights = market.weights.shift(1).where(returns.notna())
        return (returns * weights).sum(axis=1) / weights.sum(axis=1)

    return ((average(1) - average(-1)) * 100).dropna()


def rebuild_factors(doc: pd.DataFrame, last_month: str) -> Rebuild:
    """Every factor we can rebuild. If the accounts fail, the factors that need only prices."""
    result = Rebuild()

    def add(slugs) -> None:
        for slug in slugs:
            series = factor_returns(slug, market, doc.loc[slug])
            series.index = series.index.astype(str)
            result.returns[slug] = series.loc[FIRST_MONTH:last_month].to_dict()

    try:
        market = Market(download_prices(listed_stocks()))
        add(PRICE_SIGNALS)
        known = accounts.read_accounts(market.last_days, market.share_splits)
        market.add_accounts(known)
        add(ACCOUNT_SIGNALS)
        result.missing_pct = dict.fromkeys(ACCOUNT_SIGNALS, known.missing_pct)
    except SourceError as e:
        result.error = e
    except Exception as e:  # such as a file with a new layout. The verdicts must still be saved
        traceback.print_exc()
        result.error = SourceError(f"unexpected {type(e).__name__}: {e}")
    return result
