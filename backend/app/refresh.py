"""`make refresh`: download the ready-made returns, work out every verdict and store the lot."""

import os
import sys
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from io import BytesIO
from urllib.parse import quote
from urllib.request import urlopen

import pandas as pd

from .catalogue import load_catalogue
from .db import connect, init_db
from .verdicts import reliability, score

# A fixed release, so results only change when we choose to move to a new one.
RELEASE = "Data-Release-2026.10"
SOURCE_URL = os.environ.get(
    "SOURCE_URL",
    f"https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/{RELEASE}",
)
DOC_FILE = "SignalDoc.csv"
RETURNS_FILE = "Portfolios/Full Sets OP/PredictorLSretWide.parquet"
DOC_COLUMNS = ["Acronym", "Authors", "Journal", "Year", "SampleStartYear", "Signal Rep Quality"]


class RefreshError(Exception):
    pass


def fetch(file: str, parse: Callable[[BytesIO], pd.DataFrame]) -> pd.DataFrame:
    try:
        with urlopen(f"{SOURCE_URL}/{quote(file)}", timeout=60) as response:
            return parse(BytesIO(response.read()))
    except Exception as e:  # network, HTTP and parsing errors all mean the same thing here
        raise RefreshError(f"could not read {file}: {e}") from e


def refresh() -> None:
    doc = fetch(DOC_FILE, lambda f: pd.read_csv(f, usecols=DOC_COLUMNS).set_index("Acronym"))
    wide = fetch(RETURNS_FILE, lambda f: pd.read_parquet(f).set_index("date"))
    wide.index = pd.to_datetime(wide.index).strftime("%Y-%m")

    factors, returns, results = [], [], []
    for entry in load_catalogue():
        slug = entry["slug"]
        if slug not in doc.index:
            raise RefreshError(f"{slug} is missing from {DOC_FILE}")
        if slug not in wide.columns:
            raise RefreshError(f"{slug} is missing from {RETURNS_FILE}")
        paper = doc.loc[slug]
        monthly = wide[slug].dropna().to_dict()
        pub_year, sample_start_year = int(paper["Year"]), int(paper["SampleStartYear"])
        try:
            result = score(monthly, sample_start_year, pub_year)
        except ValueError as e:
            raise RefreshError(f"{slug}: {e}") from e
        factors.append(
            entry
            | {
                "authors": paper["Authors"],
                "journal": paper["Journal"],
                "pub_year": pub_year,
                "sample_start_year": sample_start_year,
                "copy_quality": paper["Signal Rep Quality"],
            }
        )
        returns += [(slug, month, ret) for month, ret in monthly.items()]
        results.append(
            result | {"slug": slug, "reliability": reliability(paper["Signal Rep Quality"], None)}
        )

    data_through = max(month for _, month, _ in returns)
    init_db()
    with connect() as conn:  # one transaction, so a failure leaves the old results in place
        conn.execute("DELETE FROM factors")
        conn.execute("DELETE FROM returns WHERE source = 'ready_made'")
        conn.execute("DELETE FROM results")
        conn.executemany(
            "INSERT INTO factors (slug, name, group_name, summary, caveat, authors, journal, "
            "pub_year, sample_start_year, copy_quality) VALUES (:slug, :name, :group_name, "
            ":summary, nullif(:caveat, ''), :authors, :journal, :pub_year, :sample_start_year, "
            ":copy_quality)",
            factors,
        )
        conn.executemany(
            "INSERT INTO returns (slug, source, month, ret_pct) VALUES (?, 'ready_made', ?, ?)",
            returns,
        )
        conn.executemany(
            "INSERT INTO results (slug, before_avg, after_avg, after_low, after_high, kept, "
            "before_months, after_months, verdict, reliability) VALUES (:slug, :before_avg, "
            ":after_avg, :after_low, :after_high, :kept, :before_months, :after_months, "
            ":verdict, :reliability)",
            results,
        )
        conn.execute(
            "INSERT INTO refreshes (finished_at, data_release, data_through) VALUES (?, ?, ?)",
            (datetime.now(UTC).isoformat(timespec="seconds"), RELEASE, data_through),
        )

    counts = Counter(r["verdict"] for r in results)
    summary = ", ".join(f"{counts[v]} {v}" for v in ("alive", "weakened", "unclear", "dead"))
    print(f"{len(results)} factors updated, data to {data_through}: {summary}.")


def main() -> None:
    try:
        refresh()
    except RefreshError as e:
        sys.exit(f"Refresh failed, so the previous results are unchanged: {e}")


if __name__ == "__main__":
    main()
