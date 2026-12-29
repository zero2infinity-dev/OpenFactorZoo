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


def easter(year: int) -> date:
    """Easter Sunday, by a rule that works from 1900 to 2099."""
    moon = (225 - 11 * (year % 19) - 21) % 30 + 21
    moon -= moon > 48
    return date(year, 3, 1) + timedelta(moon + 6 - (year + year // 4 + moon + 1) % 7)


def holidays(year: int) -> set[date]:
    """The New York Stock Exchange's regular holidays. One-off closures can't be known ahead."""

    def nth(n: int, weekday: int, month: int) -> date:
        first = date(year, month, 1)
        return first + timedelta((weekday - first.weekday()) % 7 + 7 * (n - 1))

    def day_off(month: int, day: int) -> date:
        """Friday for a holiday on a Saturday, and Monday for one on a Sunday."""
        holiday = date(year, month, day)
        return holiday + timedelta({5: -1, 6: 1}.get(holiday.weekday(), 0))

    monday, thursday = 0, 3
    days = {
        day_off(1, 1),
        nth(3, monday, 1),  # Martin Luther King Jr. Day
        nth(3, monday, 2),  # Washington's Birthday
        easter(year) - timedelta(days=2),  # Good Friday
        nth(1, monday, 6) - timedelta(days=7),  # Memorial Day, the last Monday in May
        day_off(6, 19),  # Juneteenth, since 2022
        day_off(7, 4),
        nth(1, monday, 9),  # Labor Day
        nth(4, thursday, 11),  # Thanksgiving
        day_off(12, 25),
    }
    # The exchange opens as usual on 31 December, even if New Year's Day is a Saturday.
    return {day for day in days if day.year == year}


def is_stale(price_date: str, now: datetime) -> bool:
    """Whether a trading day in New York has started since the price date."""
    day = date.fromisoformat(price_date) + timedelta(days=1)
    while day.weekday() >= 5 or day in holidays(day.year):
        day += timedelta(days=1)
    return day <= now.astimezone(ZoneInfo("America/New_York")).date()
