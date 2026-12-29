"""`make scores`: price every stock on the same day and rank them all on each factor we can use."""

import sys
from datetime import UTC, date, datetime

import pandas as pd

from . import accounts, rebuild
from .db import connect, init_db
from .scoring import FIGURES, unusable
from .sources import SourceError

# A company's usual share count comes from its last few years of reports, and those need every later
# split. The extra month is for a price date that isn't today.
HISTORY = accounts.USUAL_MONTHS + 1

SIGNALS = rebuild.SIGNALS | {
    # The paper used last December's market value. This scores stocks at today's.
    "BMdec": lambda m: m.figures["book_equity"] / m.market_value,
}


def usable_factors() -> list[str]:
    with connect() as conn:
        rows = conn.execute("SELECT slug, verdict, reliability, rebuild_corr FROM results")
        slugs = [
            r["slug"]
            for r in rows
            if not unusable(r["verdict"], r["rebuild_corr"] is not None, r["reliability"])
        ]
    if not slugs:
        raise SourceError("there are no factors to score stocks on. Run make refresh first")
    return slugs


def latest_prices(tickers: list[str]) -> rebuild.Prices:
    """Prices up to the latest day there is, for the stocks that have one on that day."""
    start = accounts.months_before(date.today(), HISTORY)
    prices = rebuild.download_prices(tickers, start=start.isoformat())
    latest = prices.close.dropna(how="all").iloc[-1]
    priced = latest.dropna().index
    if len(priced) < rebuild.ENOUGH * len(tickers):
        raise SourceError(
            f"only {len(priced)} of {len(tickers)} stocks have a price for {latest.name.date()}. "
            "If the market has just opened, try again later"
        )
    return rebuild.Prices(
        prices.adjusted.loc[: latest.name, priced],
        prices.close.loc[: latest.name, priced],
        {ticker: prices.splits[ticker] for ticker in priced},
    )


def months_back(days: pd.DatetimeIndex) -> pd.Index:
    """Which month each day belongs to, when months end on the day of the month of the last one."""
    last = days[-1].date()
    ends = [accounts.months_before(last, n) for n in range(HISTORY, -1, -1)]
    return pd.Index(pd.DatetimeIndex(ends).searchsorted(days))


def ranked(figures: pd.Series, favours: str) -> pd.Series:
    """The percentage of the other stocks that each one beats, where a tie counts as half.

    A stock with no others to beat has no score.
    """
    if len(figures) < 2:
        return figures.iloc[:0]
    beaten = figures.rank(ascending=favours == "high") - 1
    return 100 * beaten / (len(figures) - 1)


def make_scores() -> None:
    init_db()
    slugs = usable_factors()
    companies = rebuild.listed_companies()
    prices = latest_prices(list(companies))
    market = rebuild.Market(prices, months_back(prices.close.index))
    market.add_accounts(accounts.read_accounts(market.last_days, market.share_splits))

    scores = []
    for slug in slugs:
        figures = SIGNALS[slug](market).iloc[-1].dropna()
        for ticker, score in ranked(figures, FIGURES[slug].favours).items():
            scores.append((ticker, slug, figures[ticker], score))
    values = market.market_value.iloc[-1]
    stocks = [
        (ticker, companies[ticker], price, values[ticker])  # SQLite stores a missing value as NULL
        for ticker, price in prices.close.iloc[-1].items()
    ]
    price_date = market.last_days[-1].isoformat()

    with connect() as conn:  # one transaction, so a failure leaves the old scores in place
        conn.execute("DELETE FROM stocks")
        conn.execute("DELETE FROM scores")
        conn.executemany(
            "INSERT INTO stocks (ticker, company, price, market_value) VALUES (?, ?, ?, ?)", stocks
        )
        conn.executemany(
            "INSERT INTO scores (ticker, slug, raw_value, score) VALUES (?, ?, ?, ?)", scores
        )
        conn.execute(
            "INSERT INTO score_runs (finished_at, price_date) VALUES (?, ?)",
            (datetime.now(UTC).isoformat(timespec="seconds"), price_date),
        )
    print(f"{len(stocks)} stocks scored on {len(slugs)} factors, at prices from {price_date}.")


def main() -> None:
    try:
        make_scores()
    except SourceError as e:
        sys.exit(f"Scoring failed, so the previous scores are unchanged: {e}")


if __name__ == "__main__":
    main()
