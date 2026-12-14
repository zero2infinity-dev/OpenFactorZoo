"""The spec's rules for comparing stocks. No database, files or network."""

from collections import Counter
from datetime import date, datetime, timedelta
from typing import NamedTuple
from zoneinfo import ZoneInfo

ENOUGH_GROUPS = 3
TOO_CLOSE = 10  # points behind the highest


class Figure(NamedTuple):
    """The number behind a stock's score on one factor."""

    figure: str
    favours: str  # "high" or "low"
    unit: str  # "percent", "ratio" or "dollars"


FIGURES = {
    "BMdec": Figure("Book value ÷ market value", "high", "ratio"),
    "SP": Figure("Yearly sales ÷ market value", "high", "ratio"),
    "Mom12m": Figure("Return over 12 months, skipping the latest", "high", "percent"),
    "Mom6m": Figure("Return over 6 months, skipping the latest", "high", "percent"),
    "STreversal": Figure("Return over the latest month", "low", "percent"),
    "RealizedVol": Figure("Typical daily move over the latest month", "low", "percent"),
    "MaxRet": Figure("Biggest daily gain in the latest month", "low", "percent"),
    "Size": Figure("Market value", "low", "dollars"),
    "GP": Figure("Yearly gross profit ÷ total assets", "high", "percent"),
    "roaq": Figure("Quarterly net income ÷ total assets", "high", "percent"),
    "AssetGrowth": Figure("Growth in total assets over a year", "low", "percent"),
    "Accruals": Figure("Yearly accruals ÷ average total assets", "low", "percent"),
    "ShareIss1Y": Figure("Growth in shares over the year to 6 months ago", "low", "percent"),
}


def unusable(verdict: str, rebuilt: bool, reliability: str) -> str | None:
    """Why stocks can't be scored on a factor, or None if they can."""
    if verdict != "alive":
        return "Not Alive"
    if not rebuilt:
        return "Alive, but we haven't rebuilt it yet"
    if reliability == "low":
        return "Alive, but its reliability is Low"
    return None


def weights(factors: dict[str, tuple[str, float]]) -> dict[str, float]:
    """Each factor's weight, from its group and how much of its return it kept.

    That counts as 100% at most, and factors in the same group share it.
    """
    in_group = Counter(group for group, _ in factors.values())
    return {slug: min(kept, 1) / in_group[group] for slug, (group, kept) in factors.items()}


def add_combined_scores(stocks: list[dict], factors: list[dict]) -> list[dict]:
    """The stocks with a combined score each, highest first, if there are enough groups."""
    used = [f for f in factors if f["used"]]
    if len({f["group"] for f in used}) < ENOUGH_GROUPS:
        return [s | {"combined": None, "too_close": False} for s in stocks]
    total = sum(f["weight"] for f in used)

    def combined(stock: dict) -> float:
        return sum(stock["scores"][f["slug"]]["score"] * f["weight"] for f in used) / total

    first, *others = sorted(
        (s | {"combined": combined(s)} for s in stocks), key=lambda s: s["combined"], reverse=True
    )
    # The rounding only undoes tiny errors from adding up fractions.
    return [first | {"too_close": False}] + [
        s | {"too_close": round(first["combined"] - s["combined"], 9) < TOO_CLOSE} for s in others
    ]


def is_stale(price_date: str, now: datetime) -> bool:
    """Whether a weekday in New York has started since the price date."""
    day = date.fromisoformat(price_date) + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day <= now.astimezone(ZoneInfo("America/New_York")).date()
