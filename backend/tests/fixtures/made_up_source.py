"""Small made-up copies of the two source files, laid out as they are online, and a made-up rebuild.

Every paper starts its sample in 1990 and is published in 2000, apart from the two in OLDER, which
are published in 1993 so that the data runs for 15 years after them. Returns alternate evenly around
an average, so the averages are exact: 1.00% a month before publication, and AFTER[i % 5] minus
i/1000 after it, where i is the factor's place in the catalogue. The months before 1990 hold
wild numbers that the verdicts must ignore.

To fill the database that DB_PATH names, with scores for ten made-up stocks as well:
python -m tests.fixtures.made_up_source <folder>
"""

import sys
from pathlib import Path

import pandas as pd

from app import accounts, rebuild, refresh, scores
from app.catalogue import load_catalogue
from tests.fixtures.made_up_market import TICKERS, flat_prices, use_market, write_market

DOC_FILE = "SignalDoc.csv"
RETURNS_FILE = "Portfolios/Full Sets OP/PredictorLSretWide.parquet"

# (average, swing) after publication, then the verdict it should get.
AFTER = [
    (0.9055, 0.5, "alive"),
    (0.8055, 10.0, "unclear"),
    (0.4055, 0.5, "weakened"),
    (0.1055, 0.5, "dead"),
    (-0.2055, 0.5, "dead"),
]
# Both are Alive. IndMom earned most of its return in the two years after its paper and averages
# 0.30% a month over the last 15 years (1996 to 2010). MaxRet earned the same throughout.
OLDER = {"IndMom": 0.30, "MaxRet": None}

# Our rebuild runs from January 2005 here. For most factors it matches the ready-made returns
# exactly. For Mom12m it has the same ups and downs but a higher average, and STreversal moves the
# opposite way. Size stands in for the factors that use company accounts. The last three are Alive,
# so stocks are scored on those.
REBUILD = {
    "Mom6m": lambda r: r,
    "Mom12m": lambda r: r + 0.25,
    "STreversal": lambda r: -r,
    "Size": lambda r: r,
    "MaxRet": lambda r: r,
    "AssetGrowth": lambda r: r,
    "Accruals": lambda r: r,
}
MISSING_PCT = 45.4

SLUGS = [f["slug"] for f in load_catalogue()]
DAYS = pd.date_range("1987-01-01", "2010-12-31", freq="BME")


def after_average(average: float, recent: float | None, year: int) -> float:
    """The average for one year after publication, so that all of them together give `average`."""
    if recent is None or year >= 1996:
        return average if recent is None else recent
    return (average * 17 - recent * 15) / 2


def ready_made(slug: str) -> list[float | None]:
    i = SLUGS.index(slug)
    average, swing, _ = AFTER[i % 5]
    returns = []
    for n, day in enumerate(DAYS):
        sign = 1 if n % 2 else -1
        if day.year == 1987:
            returns.append(None)
        elif day.year < 1990:
            returns.append(99.0)
        elif day.year <= (1993 if slug in OLDER else 2000):
            returns.append(1.0 + 0.5 * sign)
        else:
            returns.append(
                after_average(average - i / 1000, OLDER.get(slug), day.year) + swing * sign
            )
    return returns


def write_source(folder: Path) -> None:
    doc = pd.DataFrame(
        {
            "Acronym": SLUGS,
            "Signal Rep Quality": [
                "2_fair" if i % 7 == 6 and s != "MaxRet" else "1_good" for i, s in enumerate(SLUGS)
            ],
            "Authors": [f"Author {i}" for i in range(50)],
            "Year": [1993 if s in OLDER else 2000 for s in SLUGS],
            "Journal": "JF",
            "SampleStartYear": 1990.0,
            "Sign": 1.0,
            "Stock Weight": "EW",
            "LS Quantile": 0.1,
            "Portfolio Period": 1.0,
            "Start Month": 6.0,
            "Filter": None,
        }
    )
    returns_path = folder / RETURNS_FILE
    returns_path.parent.mkdir(parents=True, exist_ok=True)
    doc.to_csv(folder / DOC_FILE, index=False)
    wide = {"date": DAYS.date} | {slug: ready_made(slug) for slug in SLUGS}
    pd.DataFrame(wide).to_parquet(returns_path)


def rebuild_factors(doc: pd.DataFrame, last_month: str) -> rebuild.Rebuild:
    """Stands in for app.rebuild.rebuild_factors, which needs the internet."""
    months = DAYS.strftime("%Y-%m")
    returns = {
        slug: {m: change(r) for m, r in zip(months, ready_made(slug), strict=True) if m >= "2005"}
        for slug, change in REBUILD.items()
    }
    return rebuild.Rebuild(returns, missing_pct={"Size": MISSING_PCT})


def score_stocks(folder: Path) -> None:
    """The first stock had no big day in the last month, and each one after it had a bigger one.

    Assets grew in the same order, except that OAK's shrank. Everyone's accruals are zero, and IVY
    has no accounts.
    """
    close = flat_prices()
    growth = {}
    for i, ticker in enumerate(TICKERS):
        close.loc["2013-06-05":, ticker] *= 1 + i / 100
        growth[ticker] = {"assets": (1000, 950 if ticker == "OAK" else 1000 + 10 * i)}
    write_market(folder, books=growth, without_accounts=["IVY"])
    use_market(folder, close)
    accounts.download = lambda file, zipped=False: folder / file
    scores.main()


if __name__ == "__main__":
    write_source(Path(sys.argv[1]))
    refresh.SOURCE_URL = Path(sys.argv[1]).as_uri()
    rebuild.rebuild_factors = rebuild_factors
    refresh.main()
    score_stocks(Path(sys.argv[1]))
