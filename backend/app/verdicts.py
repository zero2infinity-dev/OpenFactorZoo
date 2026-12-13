"""The spec's verdict and reliability rules. No database, files or network."""

from math import sqrt
from statistics import fmean, stdev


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


def reliability(copy_quality: str, rebuild_corr: float | None) -> str:
    if copy_quality != "1_good" or (rebuild_corr is not None and rebuild_corr < 0.5):
        return "low"
    if rebuild_corr is not None and rebuild_corr >= 0.8:
        return "high"
    return "medium"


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
