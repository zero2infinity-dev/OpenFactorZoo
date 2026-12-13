"""The spec's verdict and reliability rules. No database, files or network."""

from datetime import date
from math import sqrt
from statistics import correlation, fmean, stdev


def verdict(kept: float, after_avg: float, after_se: float) -> str:
    if kept < 0.25:
        return "dead"
    if kept < 0.5:
        return "weakened"
    if after_avg >= 2 * after_se:
        return "alive"
    return "unclear"


def sentence(verdict: str, pub_year: int, before_avg: float, after_avg: float) -> str:
    """The verdict in plain English, with the numbers behind it."""
    start, meaning = {
        "alive": ("Still alive", "That is at least half of what it used to earn."),
        "weakened": ("Weakened", "More than half of the return has gone."),
        "unclear": ("Unclear", "That looks alive, but luck could explain it."),
        "dead": ("Dead", "Little or nothing is left."),
    }[verdict]
    since = f"and {after_avg:.2f}%" if after_avg > 0 else f"but has lost {-after_avg:.2f}%"
    return (
        f"{start}. It earned {before_avg:.2f}% a month up to the end of {pub_year}, the year its "
        f"paper came out, {since} a month since. {meaning}"
    )


def compare(ours: dict[str, float], theirs: dict[str, float]) -> dict | None:
    """How our rebuild compares with the ready-made returns over the months they share."""
    months = sorted(ours.keys() & theirs.keys())
    if len(months) < 2:
        return None
    our_returns, their_returns = [ours[m] for m in months], [theirs[m] for m in months]
    gaps = [a - b for a, b in zip(our_returns, their_returns, strict=True)]
    return {
        "corr": correlation(our_returns, their_returns),
        "our_avg": fmean(our_returns),
        "their_avg": fmean(their_returns),
        "averages_agree": abs(fmean(gaps)) <= 2 * stdev(gaps) / sqrt(len(gaps)),
        "first_month": months[0],
        "last_month": months[-1],
    }


def reliability(copy_quality: str, rebuild: dict | None) -> str:
    """`rebuild` is what `compare` returns."""
    if copy_quality != "1_good" or (rebuild and rebuild["corr"] < 0.5):
        return "low"
    if rebuild and rebuild["corr"] >= 0.8 and rebuild["averages_agree"]:
        return "high"
    return "medium"


def month_name(month: str) -> str:
    return date.fromisoformat(f"{month}-01").strftime("%B %Y")


def rebuild_note(rebuild: dict | None, missing_pct: float | None) -> str:
    if rebuild is None:
        return "Not rebuilt yet, so we haven't checked these returns against our own."
    size = (
        "small enough that it could be chance"
        if rebuild["averages_agree"]
        else "that is probably too big to be chance"
    )
    data = "free prices" if missing_pct is None else "free prices and SEC filings"
    missing = (
        ""
        if missing_pct is None
        else f" We have no prices for {missing_pct:.0f}% of the companies that have had at least "
        "$75 million of shares in public hands since 2012."
    )
    return (
        f"We rebuilt it from {data} for {month_name(rebuild['first_month'])} to "
        f"{month_name(rebuild['last_month'])}. Our returns have a correlation of "
        f"{rebuild['corr']:.2f} with theirs, where 1 is a perfect match. Ours averaged "
        f"{rebuild['our_avg']:.2f}% a month against their {rebuild['their_avg']:.2f}%, a gap "
        f"{size}. Free prices leave out companies that failed or were delisted, so trust our "
        f"ups and downs more than our average.{missing}"
    )


def reliability_note(
    grade: str, copy_quality: str, rebuild: dict | None, missing_pct: float | None = None
) -> str:
    copy = (
        "as a good match."
        if copy_quality == "1_good"
        else "below good, so it may not match the original closely."
    )
    return (
        f"{grade.capitalize()} reliability. Chen and Zimmermann rate their copy of this paper "
        f"{copy} {rebuild_note(rebuild, missing_pct)} Returns are before trading costs. We know "
        "only the year the paper came out, not the month."
    )


def recent_average(returns: dict[str, float], pub_year: int) -> float | None:
    """The average over the latest 15 years, or None if the paper is newer than that."""
    year, month = max(returns).split("-")
    start = f"{int(year) - 15}-{month}"
    if f"{pub_year}-12" > start:
        return None
    return fmean(r for m, r in returns.items() if m > start)


def faded_warning(verdict: str, before_avg: float, recent_avg: float | None) -> str | None:
    """For factors that are Alive only because of the years just after their paper."""
    if verdict != "alive" or recent_avg is None or recent_avg >= before_avg / 2:
        return None
    return (
        f"This factor has faded. It averaged {recent_avg:.2f}% a month over the last 15 years, "
        f"against {before_avg:.2f}% before its paper. The verdict counts every year since the "
        "paper, so it doesn't show this."
    )


def score(returns: dict[str, float], sample_start_year: int, pub_year: int) -> dict:
    """Compare a factor's average return before and after publication.

    `returns` maps "YYYY-MM" to a percentage, which also makes months sort as text.
    """
    published = f"{pub_year}-12"
    before = [r for month, r in returns.items() if f"{sample_start_year}-01" <= month <= published]
    after = [r for month, r in returns.items() if month > published]
    if not before or len(after) < 2 or fmean(before) <= 0:
        raise ValueError("not enough returns before and after publication to work out a verdict")

    before_avg, after_avg = fmean(before), fmean(after)
    kept = after_avg / before_avg
    after_se = stdev(after) / sqrt(len(after))
    return {
        "before_avg": before_avg,
        "after_avg": after_avg,
        "after_low": after_avg - 2 * after_se,
        "after_high": after_avg + 2 * after_se,
        "kept": kept,
        "before_months": len(before),
        "after_months": len(after),
        "verdict": verdict(kept, after_avg, after_se),
    }
