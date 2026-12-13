"""Writes small made-up copies of the two source files, laid out as they are online.

Every paper starts its sample in 1990 and is published in 2000, apart from the two in OLDER, which
are published in 1993 so that the data runs for 15 years after them. Returns alternate evenly around
an average, so the averages are exact: 1.00% a month before publication, and AFTER[i % 5] minus
i/1000 after it, where i is the factor's place in the catalogue. The months before 1990 hold
wild numbers that the verdicts must ignore.

Run it to fill a folder: python -m tests.fixtures.made_up_source <folder>
"""

import sys
from pathlib import Path

import pandas as pd

from app.catalogue import load_catalogue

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


def after_average(average: float, recent: float | None, year: int) -> float:
    """The average for one year after publication, so that all of them together give `average`."""
    if recent is None or year >= 1996:
        return average if recent is None else recent
    return (average * 17 - recent * 15) / 2


def write_source(folder: Path) -> None:
    slugs = [f["slug"] for f in load_catalogue()]
    doc = pd.DataFrame(
        {
            "Acronym": slugs,
            "Signal Rep Quality": ["2_fair" if i % 7 == 6 else "1_good" for i in range(len(slugs))],
            "Authors": [f"Author {i}" for i in range(len(slugs))],
            "Year": [1993 if s in OLDER else 2000 for s in slugs],
            "Journal": "JF",
            "SampleStartYear": 1990.0,
        }
    )
    days = pd.date_range("1987-01-01", "2010-12-31", freq="BME")
    wide = {"date": days.date}
    for i, slug in enumerate(slugs):
        average, swing, _ = AFTER[i % 5]
        sign = [1 if n % 2 else -1 for n in range(len(days))]
        wide[slug] = [
            None
            if d.year == 1987
            else 99.0
            if d.year < 1990
            else 1.0 + 0.5 * s
            if d.year <= (1993 if slug in OLDER else 2000)
            else after_average(average - i / 1000, OLDER.get(slug), d.year) + swing * s
            for d, s in zip(days, sign, strict=True)
        ]
    returns_path = folder / RETURNS_FILE
    returns_path.parent.mkdir(parents=True, exist_ok=True)
    doc.to_csv(folder / DOC_FILE, index=False)
    pd.DataFrame(wide).to_parquet(returns_path)


if __name__ == "__main__":
    write_source(Path(sys.argv[1]))
