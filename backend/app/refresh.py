"""`make refresh`: get the ready-made returns, work out every verdict and rebuild what we can."""

import os
import sys
from collections import Counter
from datetime import UTC, datetime

import pandas as pd

from . import rebuild
from .catalogue import load_catalogue
from .db import connect, init_db
from .sources import SourceError, fetch
from .verdicts import compare, reliability, score

# A fixed release, so results only change when we choose to move to a new one.
RELEASE = "Data-Release-2026.10"
SOURCE_URL = os.environ.get(
    "SOURCE_URL",
    f"https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/{RELEASE}",
)
DOC_FILE = "SignalDoc.csv"
RETURNS_FILE = "Portfolios/Full Sets OP/PredictorLSretWide.parquet"
DOC_COLUMNS = [
    "Acronym",
    "Authors",
    "Journal",
    "Year",
    "SampleStartYear",
    "Signal Rep Quality",
    # How the paper built its portfolios, for our rebuild
    "Sign",
    "Stock Weight",
    "LS Quantile",
    "Portfolio Period",
    "Start Month",
    "Filter",
]


def last_rebuild() -> rebuild.Rebuild:
    """The rebuild that is already stored."""
    stored = rebuild.Rebuild()
    with connect() as conn:
        for row in conn.execute("SELECT slug, month, ret_pct FROM returns WHERE source='rebuild'"):
            stored.returns.setdefault(row["slug"], {})[row["month"]] = row["ret_pct"]
        for row in conn.execute("SELECT slug, missing_pct FROM results"):
            stored.missing_pct[row["slug"]] = row["missing_pct"]
    return stored


def refresh() -> SourceError | None:
    """Update everything. Returns the error if only some or all of the rebuild failed."""
    doc = fetch(
        SOURCE_URL, DOC_FILE, lambda f: pd.read_csv(f, usecols=DOC_COLUMNS).set_index("Acronym")
    )
    wide = fetch(SOURCE_URL, RETURNS_FILE, lambda f: pd.read_parquet(f).set_index("date"))
    wide.index = pd.to_datetime(wide.index).strftime("%Y-%m")

    factors, ready_made, results = [], {}, []
    for entry in load_catalogue():
        slug = entry["slug"]
        if slug not in doc.index:
            raise SourceError(f"{slug} is missing from {DOC_FILE}")
        if slug not in wide.columns:
            raise SourceError(f"{slug} is missing from {RETURNS_FILE}")
        paper = doc.loc[slug]
        monthly = wide[slug].dropna().to_dict()
        pub_year, sample_start_year = int(paper["Year"]), int(paper["SampleStartYear"])
        try:
            result = score(monthly, sample_start_year, pub_year)
        except ValueError as e:
            raise SourceError(f"{slug}: {e}") from e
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
        ready_made[slug] = monthly
        results.append(result | {"slug": slug})

    data_through = max(max(monthly) for monthly in ready_made.values())
    init_db()
    new = rebuild.rebuild_factors(doc, data_through)
    rebuilt, missing_pct = new.returns, new.missing_pct
    if new.error:  # keep the last good rebuild of whatever is absent
        last = last_rebuild()
        rebuilt, missing_pct = last.returns | rebuilt, last.missing_pct | missing_pct
    for factor, result in zip(factors, results, strict=True):
        slug = factor["slug"]
        comparison = compare(rebuilt.get(slug, {}), ready_made[slug])
        result["rebuild_corr"] = comparison and comparison["corr"]
        result["missing_pct"] = missing_pct.get(slug)
        result["reliability"] = reliability(factor["copy_quality"], comparison)

    with connect() as conn:  # one transaction, so a failure leaves the old results in place
        conn.execute("DELETE FROM factors")
        conn.execute("DELETE FROM returns")
        conn.execute("DELETE FROM results")
        conn.executemany(
            "INSERT INTO factors (slug, name, group_name, summary, caveat, authors, journal, "
            "pub_year, sample_start_year, copy_quality) VALUES (:slug, :name, :group_name, "
            ":summary, nullif(:caveat, ''), :authors, :journal, :pub_year, :sample_start_year, "
            ":copy_quality)",
            factors,
        )
        for source, by_factor in (("ready_made", ready_made), ("rebuild", rebuilt)):
            conn.executemany(
                "INSERT INTO returns (slug, source, month, ret_pct) VALUES (?, ?, ?, ?)",
                [
                    (slug, source, month, ret)
                    for slug, monthly in by_factor.items()
                    for month, ret in monthly.items()
                ],
            )
        conn.executemany(
            "INSERT INTO results (slug, before_avg, after_avg, after_low, after_high, kept, "
            "before_months, after_months, verdict, reliability, rebuild_corr, missing_pct) VALUES "
            "(:slug, :before_avg, :after_avg, :after_low, :after_high, :kept, :before_months, "
            ":after_months, :verdict, :reliability, :rebuild_corr, :missing_pct)",
            results,
        )
        conn.execute(
            "INSERT INTO refreshes (finished_at, data_release, data_through) VALUES (?, ?, ?)",
            (datetime.now(UTC).isoformat(timespec="seconds"), RELEASE, data_through),
        )

    counts = Counter(r["verdict"] for r in results)
    summary = ", ".join(f"{counts[v]} {v}" for v in ("alive", "weakened", "unclear", "dead"))
    print(f"{len(results)} factors updated, data to {data_through}: {summary}.")
    return new.error


def main() -> None:
    try:
        rebuild_error = refresh()
    except SourceError as e:
        sys.exit(f"Refresh failed, so the previous results are unchanged: {e}")
    if rebuild_error:
        sys.exit(
            "The new results are saved, but some or all of our own rebuild failed, so any earlier "
            f"rebuild of those factors is kept. What went wrong: {rebuild_error}"
        )


if __name__ == "__main__":
    main()
