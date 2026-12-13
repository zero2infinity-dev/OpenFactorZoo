"""Our own rebuild of some factors from today's stocks and Yahoo's prices.

It follows Chen and Zimmermann's code: rank the stocks on last month's signal, buy one end, sell the
other, and hold for as long as the paper did. It never decides a verdict.
"""

import pandas as pd
import yfinance as yf

from .sources import SourceError, fetch

LISTS_URL = "https://www.nasdaqtrader.com/dynamic/SymDir"
NOT_COMMON_STOCK = (
    r"(?i)warrant|\brights?\b|\bunits?\b|preferred|depositar|depository|\bnotes?\b|debenture|"
    r"\bfund\b|closed.end|\bETN|subordinated"
)

FIRST_MONTH = "2013-01"
# 12-month momentum needs the 11 monthly returns before December 2012, so prices from the month
# before those.
FIRST_PRICE = "2011-12-01"
BATCH = 200
ENOUGH = 0.9  # fewer stocks than this and the download counts as failed
MAX_GAIN = 3.0  # 300% in a month; some of Yahoo's prices are plainly wrong


def momentum(months: int):
    """The return over the past so many months, skipping the latest one."""
    return lambda returns: (
        (1 + returns).shift(1).rolling(months - 1).apply(lambda growth: growth.prod(), raw=True) - 1
    )


SIGNALS = {
    "Mom12m": momentum(12),
    "Mom6m": momentum(6),
    "STreversal": lambda returns: returns,
}


def listed_stocks() -> list[str]:
    """Yahoo's tickers for the common stocks listed on NYSE, Nasdaq and NYSE American today."""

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
    return sorted(set(stocks["ticker"].str.replace(".", "-")))


def download_prices(tickers: list[str]) -> pd.DataFrame:
    """Daily closing prices, adjusted for splits and dividends, with a column for each stock."""
    batches = []
    for i in range(0, len(tickers), BATCH):
        try:
            data = yf.download(
                tickers[i : i + BATCH], start=FIRST_PRICE, auto_adjust=True, progress=False
            )
            batches.append(data["Close"].dropna(axis=1, how="all"))
        except Exception as e:  # yfinance raises many kinds, and they all mean no prices
            raise SourceError(f"could not get prices from Yahoo: {e}") from e
    prices = pd.concat(batches, axis=1)
    if prices.shape[1] < ENOUGH * len(tickers):
        raise SourceError(
            f"Yahoo returned prices for only {prices.shape[1]} of {len(tickers)} stocks"
        )
    return prices


def monthly_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Each stock's return in each month, as a fraction, from one month's last price to the next."""
    month_ends = prices.groupby(prices.index.to_period("M")).last()
    return month_ends.pct_change(fill_method=None).clip(upper=MAX_GAIN)


def holdings(slug: str, returns: pd.DataFrame, paper: pd.Series) -> pd.DataFrame:
    """What is held during each month: 1 for stocks bought, -1 for stocks sold, 0 for the rest."""
    signal = SIGNALS[slug](returns) * paper["Sign"]
    cut = 0.2 if pd.isna(paper["LS Quantile"]) else paper["LS Quantile"]
    low, high = signal.quantile(cut, axis=1), signal.quantile(1 - cut, axis=1)
    sold = signal.le(low, axis=0)
    bought = signal.ge(high, axis=0) & ~sold
    chosen = bought.astype(int) - sold.astype(int)

    # Stocks are chosen at the end of every so many months, counting from the start month.
    due = (chosen.index.month - int(paper["Start Month"])) % int(paper["Portfolio Period"]) == 0
    return chosen[due].reindex(chosen.index, method="ffill").shift(1).fillna(0)


def factor_returns(slug: str, returns: pd.DataFrame, paper: pd.Series) -> pd.Series:
    """The stocks bought minus the stocks sold, equally weighted, as a percentage a month."""
    held = holdings(slug, returns, paper)
    bought, sold = (returns.where(held == side).mean(axis=1) for side in (1, -1))
    return ((bought - sold) * 100).dropna()


def rebuild_factors(doc: pd.DataFrame, last_month: str) -> dict[str, dict[str, float]]:
    """Every rebuilt factor's monthly returns, by factor and then by month."""
    returns = monthly_returns(download_prices(listed_stocks()))
    rebuilt = {}
    for slug in SIGNALS:
        series = factor_returns(slug, returns, doc.loc[slug])
        series.index = series.index.astype(str)
        rebuilt[slug] = series.loc[FIRST_MONTH:last_month].to_dict()
    return rebuilt
