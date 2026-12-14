"""Ten made-up stocks to score, behind copies of the stock lists, Yahoo and the SEC's files.

Every price stands still at 100 until Wednesday 19 June 2013 and every company files the same
accounts, in thousands, apart from what each test changes. Each company is then worth $10 million.
"""

from collections.abc import Callable
from pathlib import Path

import pandas as pd

from app import accounts, rebuild
from app.db import connect
from tests.fixtures.made_up_sec import filing, in_thousands, write_sec

TICKERS = ["ASH", "BAY", "BOX", "ELM", "FIR", "GUM", "IVY", "OAK", "PEA", "YEW-B"]
PRICE_DATE = "2013-06-19"
DAYS = pd.bdate_range("2010-06-01", PRICE_DATE)

DEFAULTS = {
    "assets": (1000, 1000),
    "current_assets": (300, 300),
    "equity": 500,
    "sales": 1000,
    "costs": 600,
    "income": 10,
    "shares": (100, 100),  # in December 2011 and December 2012
    "filed": "2013-02-20",
}


def company(**changes) -> list[list[dict]]:
    """Accounts for 2012 and the first quarter of 2013, as the SEC would have them.

    `changes` are in thousands.
    """
    assert changes.keys() <= DEFAULTS.keys()
    c = DEFAULTS | changes
    count = "EntityCommonStockSharesOutstanding"
    year = ("2012-01-01", "2012-12-31")
    filings = [
        filing("10-Q", "2011-12-20", (count, "2011-12-10", c["shares"][0])),
        filing(
            "10-K",
            c["filed"],
            (count, "2012-12-15", c["shares"][1]),
            ("Assets", "2011-12-31", c["assets"][0]),
            ("Assets", "2012-12-31", c["assets"][1]),
            ("AssetsCurrent", "2011-12-31", c["current_assets"][0]),
            ("AssetsCurrent", "2012-12-31", c["current_assets"][1]),
            ("LiabilitiesCurrent", "2011-12-31", 100),
            ("LiabilitiesCurrent", "2012-12-31", 100),
            ("StockholdersEquity", "2012-12-31", c["equity"]),
            ("Revenues", *year, c["sales"]),
            ("CostOfRevenue", *year, c["costs"]),
        ),
        filing("10-Q", "2013-05-06", ("NetIncomeLoss", "2013-01-01", "2013-03-31", c["income"])),
    ]
    return in_thousands(filings)


def flat_prices(tickers: list[str] = TICKERS) -> pd.DataFrame:
    return pd.DataFrame(100.0, index=DAYS, columns=tickers)


def yahoo(close: pd.DataFrame) -> Callable:
    """Stands in for yfinance.download. Like the real one, it gives blanks for unknown stocks."""

    def download(tickers, **_):
        wanted = close.reindex(columns=tickers)
        return pd.concat({"Adj Close": wanted, "Close": wanted, "Stock Splits": wanted * 0}, axis=1)

    return download


def write_market(folder: Path, tickers=TICKERS, books=None, without_accounts=()) -> None:
    """The stock lists and the SEC's files. `books` is what each company files differently."""
    header = "Symbol|Security Name|Market Category|Test Issue|Financial Status|Round Lot Size|ETF"
    rows = [f"{t.replace('-', '.')}|{t.title()} Inc. - Common Stock|Q|N|N|100|N" for t in tickers]
    (folder / "nasdaqlisted.txt").write_text("\n".join([header, *rows]))
    (folder / "otherlisted.txt").write_text(
        "ACT Symbol|Security Name|Exchange|CQS Symbol|ETF|Round Lot Size|Test Issue|NASDAQ Symbol\n"
    )
    write_sec(
        folder,
        {t: [] if t in without_accounts else company(**(books or {}).get(t, {})) for t in tickers},
    )


def use_market(folder: Path, close: pd.DataFrame, replace: Callable = setattr) -> None:
    """Read `folder` and `close` in place of the internet."""
    replace(rebuild, "LISTS_URL", folder.as_uri())
    replace(accounts, "SEC_URL", folder.as_uri())
    replace(rebuild.yf, "download", yahoo(close))


def save_factors(factors: dict[str, tuple]) -> None:
    """Each factor's (group, verdict, grade, kept, whether we have rebuilt it)."""
    with connect() as conn:
        conn.execute("DELETE FROM factors")
        conn.execute("DELETE FROM results")
        for slug, (group, verdict, grade, kept, rebuilt) in factors.items():
            conn.execute(
                "INSERT INTO factors VALUES (?, ?, ?, 'What it buys', NULL, 'A', 'JF', 2000, 1990, "
                "'1_good')",
                (slug, f"The {slug} factor", group),
            )
            conn.execute(
                "INSERT INTO results VALUES (?, 1, ?, 0, 1, ?, 99, 99, ?, ?, ?, NULL)",
                (slug, kept, kept, verdict, grade, 0.9 if rebuilt else None),
            )
