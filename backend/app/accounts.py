"""Company accounts and share counts from the SEC, for the data commands only.

Figures are worked out as they were known on each day. One counts only from the day after it was
filed, so a figure that a company restates later never changes an earlier month.
"""

import csv
import json
import os
import re
import shutil
import time
import zipfile
from calendar import monthrange
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from io import TextIOWrapper
from itertools import permutations
from math import isclose, prod
from pathlib import Path
from statistics import median
from typing import NamedTuple, TypeVar
from urllib.parse import quote
from urllib.request import Request, urlopen

import pandas as pd

from .db import db_path
from .sources import SourceError

SEC_URL = "https://www.sec.gov"
FACTS_FILE = "Archives/edgar/daily-index/xbrl/companyfacts.zip"
TICKERS_FILE = "files/company_tickers.json"
INDUSTRIES_PAGE = "data-research/sec-markets-data/financial-statement-data-sets"
KEEP_DAYS = 7

# The SEC's names for each item, best first. Companies choose which to use.
ASSETS = ["Assets"]
CURRENT_ASSETS = ["AssetsCurrent"]
CURRENT_LIABILITIES = ["LiabilitiesCurrent"]
CASH_AND_INVESTMENTS = ["CashCashEquivalentsAndShortTermInvestments"]
CASH = [
    "CashAndCashEquivalentsAtCarryingValue",
    "CashAndDueFromBanks",
    "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    "Cash",
]
SHORT_TERM_INVESTMENTS = [
    "ShortTermInvestments",
    "MarketableSecuritiesCurrent",
    "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
    "AvailableForSaleSecuritiesCurrent",
]
SHORT_TERM_DEBT = ["DebtCurrent"]
BORROWINGS = ["ShortTermBorrowings", "CommercialPaper"]
LONG_TERM_DEBT_DUE = ["LongTermDebtAndCapitalLeaseObligationsCurrent", "LongTermDebtCurrent"]
TAXES_PAYABLE = ["AccruedIncomeTaxesCurrent", "TaxesPayableCurrent"]
DEPRECIATION = [
    "DepreciationDepletionAndAmortization",
    "DepreciationAmortizationAndAccretionNet",
    "DepreciationAndAmortization",
    "Depreciation",
]
EQUITY = ["StockholdersEquity"]
EQUITY_WITH_MINORITIES = ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]
MINORITIES = ["MinorityInterest"]
LIABILITIES = ["Liabilities"]
DEFERRED_TAXES = [
    "DeferredIncomeTaxLiabilitiesNet",
    "DeferredTaxLiabilitiesNoncurrent",
    "DeferredIncomeTaxesAndOtherTaxLiabilitiesNoncurrent",
]
PREFERRED = ["PreferredStockValue", "PreferredStockValueOutstanding"]
SALES = [
    "Revenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
    "SalesRevenueGoodsNet",
    "SalesRevenueServicesNet",
    "RevenuesNetOfInterestExpense",
]
BANK_INTEREST = ["InterestAndDividendIncomeOperating"]
BANK_OTHER_INCOME = ["NoninterestIncome"]
COSTS = [
    "CostOfRevenue",
    "CostOfGoodsAndServicesSold",
    "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization",
    "CostOfGoodsSold",
    "CostOfGoodsSoldExcludingDepreciationDepletionAndAmortization",
    "CostOfServices",
    "CostOfServicesExcludingDepreciationDepletionAndAmortization",
]
GROSS_PROFIT = ["GrossProfit"]
NET_INCOME = ["NetIncomeLoss", "ProfitLoss"]
# After preferred dividends, so only for companies that give nothing else, such as Booking
INCOME_TO_COMMON = ["NetIncomeLossAvailableToCommonStockholdersBasic"]
PUBLIC_FLOAT = "EntityPublicFloat"
# The cover page, the balance sheet, then the average in the income statement. Companies with two
# classes of shares often have a total only in the last.
SHARES = [
    "EntityCommonStockSharesOutstanding",
    "CommonStockSharesOutstanding",
    "WeightedAverageNumberOfSharesOutstandingBasic",
]
MONEY = [
    *ASSETS,
    *CURRENT_ASSETS,
    *CURRENT_LIABILITIES,
    *CASH_AND_INVESTMENTS,
    *CASH,
    *SHORT_TERM_INVESTMENTS,
    *SHORT_TERM_DEBT,
    *BORROWINGS,
    *LONG_TERM_DEBT_DUE,
    *TAXES_PAYABLE,
    *DEPRECIATION,
    *EQUITY,
    *EQUITY_WITH_MINORITIES,
    *MINORITIES,
    *LIABILITIES,
    *DEFERRED_TAXES,
    *PREFERRED,
    *SALES,
    *BANK_INTEREST,
    *BANK_OTHER_INCOME,
    *COSTS,
    *GROSS_PROFIT,
    *NET_INCOME,
    *INCOME_TO_COMMON,
]

# How many days a figure covers. A balance is for a single day.
BALANCE = (0, 0)
QUARTER = (80, 100)
NINE_MONTHS = (260, 285)
YEAR = (350, 380)
# Some companies, such as Costco, have three quarters of 12 weeks and a last one of 16 or 17.
LONG_QUARTER = (108, 122)
THREE_SHORT_QUARTERS = (245, 255)
# For others, such as Kroger, the long one is the first. Any other length is part of a year that was
# cut short, because a company changed hands or changed its year.
WHOLE_WEEKS = ((111, 111), (118, 118))  # 16 and 17

YEARLY_FORMS = ("10-K", "20-F", "40-F")
# Foreign companies' reports. Many of them trade here as receipts worth several shares each, or part
# of one, so these counts don't go with Yahoo's prices.
NO_SHARE_COUNTS = ("20-F", "6-K")
LARGE_FLOAT = 75e6  # dollars of shares in public hands
LARGE_SINCE = 2012
# Never divide by total assets below this. They mostly come from shell companies and new listings,
# where a small profit or loss would look enormous.
MIN_ASSETS = 1e6  # dollars

# Some counts are filed in the wrong units, 1,000 or 1,000,000 times too big or too small.
USUAL_MONTHS = 36
MOST_UNUSUAL = 30  # times the usual count, or less than one part in 30 of it

Split = tuple[date, float]
T = TypeVar("T")


class Fact(NamedTuple):
    tag: str
    start: date | None  # None for a balance
    end: date
    filed: date
    value: float
    yearly: bool  # from an annual report


@dataclass
class Accounts:
    figures: dict[
        str, pd.DataFrame
    ]  # by name, with a row for each date and a column for each stock
    non_financial: set[str]  # leaves out stocks whose industry we don't know
    companies: dict[str, int]  # each stock's company, which can have several classes of shares
    missing_pct: float | None


def contact() -> str:
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if not agent:
        raise SourceError(
            "set SEC_USER_AGENT to a name and contact email, which the SEC asks of anyone who "
            'downloads its data. For example: export SEC_USER_AGENT="OpenFactorZoo you@example.com"'
        )
    return agent


def download(file: str, read: Callable[[Path], T]) -> T:
    """What `read` makes of our copy of one of the SEC's files.

    It is downloaded again if it is more than a week old, or if `read` raises an error, which means
    that it isn't the file we asked for. The SEC sometimes sends an error page instead.
    """
    agent = contact()
    folder = Path(db_path()).parent / "sec"
    copy = folder / file.rsplit("/", 1)[-1]
    if copy.exists() and time.time() - copy.stat().st_mtime < KEEP_DAYS * 86400:
        try:
            return read(copy)
        except Exception:  # a bad copy, so get another
            pass
    folder.mkdir(parents=True, exist_ok=True)
    unfinished = copy.with_name(copy.name + ".part")
    try:
        request = Request(f"{SEC_URL}/{quote(file)}", headers={"User-Agent": agent})
        with urlopen(request, timeout=60) as response, unfinished.open("wb") as f:
            shutil.copyfileobj(response, f, 1024 * 1024)
        contents = read(unfinished)
    except Exception as e:  # network, HTTP, disk and parsing errors all mean the same thing here
        unfinished.unlink(missing_ok=True)
        raise SourceError(f"could not download {copy.name} from the SEC: {e}") from e
    unfinished.replace(copy)
    return contents


def read_tickers(file: Path) -> list[tuple[int, str]]:
    """The number of the company behind each ticker."""
    tickers = [(int(c["cik_str"]), c["ticker"]) for c in json.loads(file.read_text()).values()]
    if not tickers:
        raise ValueError("it has no tickers in it")
    return tickers


def read_quarters(page: Path) -> list[str]:
    """The financial statements that the SEC's page links to, newest first."""
    links = re.findall(r"/(files/[^\"'\s]*?(\d{4}q[1-4])\.zip)", page.read_text())
    if not links:
        raise ValueError("it has no links to financial statements")
    return [file for file, _ in sorted(set(links), key=lambda link: link[1], reverse=True)]


def non_financial_companies() -> set[int]:
    """Companies whose industry code is outside 6000 to 6999.

    The SEC lists the codes of the companies that filed accounts in each quarter. Some file nothing
    in a given quarter, so this reads a year of them. The newest code counts.
    """
    codes: dict[int, int] = {}
    for file in download(INDUSTRIES_PAGE, read_quarters)[:4]:
        with download(file, zipfile.ZipFile) as z, z.open("sub.txt") as f:
            for row in csv.DictReader(TextIOWrapper(f, "utf-8", "replace"), delimiter="\t"):
                if row["sic"]:
                    codes.setdefault(int(row["cik"]), int(float(row["sic"])))
    return {company for company, code in codes.items() if not 6000 <= code <= 6999}


def believable(fact: dict, unit: str) -> bool:
    """Whether to use a fact at all. Dollar figures can't be for a period that hadn't ended yet."""
    if unit == "USD":
        return fact["end"] <= fact["filed"]
    return not fact["form"].startswith(NO_SHARE_COUNTS)


def read_facts(company: dict) -> list[Fact]:
    """The facts we use from one company's file."""
    sections = company.get("facts", {})
    tags = sections.get("dei", {}) | sections.get("us-gaap", {})
    return [
        Fact(
            tag,
            date.fromisoformat(f["start"]) if "start" in f else None,
            date.fromisoformat(f["end"]),
            date.fromisoformat(f["filed"]),
            f["val"],
            f["form"].startswith(YEARLY_FORMS),
        )
        for names, unit in ((MONEY, "USD"), (SHARES, "shares"))
        for tag in names
        for f in tags.get(tag, {}).get("units", {}).get(unit, [])
        if believable(f, unit)
    ]


def was_large(company: dict) -> bool:
    """Whether any annual report since 2012 gave a public float of at least $75 million."""
    item = company.get("facts", {}).get("dei", {}).get(PUBLIC_FLOAT, {})
    return any(
        f["val"] >= LARGE_FLOAT and int(f["end"][:4]) >= LARGE_SINCE
        for f in item.get("units", {}).get("USD", [])
        if f["form"].startswith(YEARLY_FORMS)
    )


def months_before(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


class Known:
    """What a company has reported so far: the newest figure filed for each item and period."""

    def __init__(self, splits: Iterable[Split]):
        self.splits = splits
        self.values: dict[tuple[str, date], dict[int, float]] = defaultdict(dict)
        self.year_end: date | None = None
        self.balance_end: date | None = None  # of the latest balance sheet
        self.income_end: date | None = None  # of the latest quarter or year
        self.share_dates: dict[str, set[date]] = defaultdict(set)
        self.counts_filed: dict[tuple[date, str], list[float]] = defaultdict(list)

    def add(self, fact: Fact) -> None:
        value = fact.value
        days = (fact.end - fact.start).days if fact.start else 0
        if fact.tag in SHARES:
            if value <= 0:
                return
            # Companies restate counts for splits before they file, so only later ones matter.
            value *= prod(ratio for day, ratio in self.splits if day > fact.filed)
            self.share_dates[fact.tag].add(fact.end)
            self.counts_filed[fact.filed, fact.tag].append(value)
        self.values[fact.tag, fact.end][days] = value
        if fact.tag in ASSETS:
            self.balance_end = max(self.balance_end or fact.end, fact.end)
            if fact.yearly:
                self.year_end = max(self.year_end or fact.end, fact.end)
        if fact.tag in NET_INCOME + INCOME_TO_COMMON:
            if any(a <= days <= b for a, b in (QUARTER, *WHOLE_WEEKS, YEAR)):
                self.income_end = max(self.income_end or fact.end, fact.end)

    def get(self, tags: list[str], end: date, length=BALANCE) -> float | None:
        for tag in tags:
            for days, value in self.values.get((tag, end), {}).items():
                if length[0] <= days <= length[1]:
                    return value
        return None

    def agree(self, tag: str, other: str) -> bool:
        """Whether two names were within 1% of each other every time the company gave both."""
        return all(
            isclose(value, self.values[other, end][days], rel_tol=0.01)
            for (name, end), by_length in self.values.items()
            if name == tag
            for days, value in by_length.items()
            if days in self.values.get((other, end), {})
        )

    def assets_before(self, end: date, length: tuple[int, int]) -> date | None:
        """The balance sheet date about a quarter, or a year, before another one."""
        for days in range(length[0], length[1] + 1):
            day = end - timedelta(days=days)
            if self.get(ASSETS, day) is not None:
                return day
        return None

    def usual_shares(self, day: date) -> float:
        """The middle one of what each recent report gave, with a vote for each kind of count."""
        oldest = months_before(day, USUAL_MONTHS)
        votes = [median(c) for (filed, _), c in self.counts_filed.items() if filed >= oldest]
        return median(votes) if votes else 0

    def shares(self, tag: str, day: date, months: int, usual: float) -> tuple[date, float] | None:
        """The newest believable count of one kind by a day, and its date, unless it is too old."""
        oldest = months_before(day, months)
        for end in sorted((d for d in self.share_dates[tag] if oldest <= d <= day), reverse=True):
            counts = self.values[tag, end]
            count = counts[min(counts)]  # the average over the shortest period
            if usual / MOST_UNUSUAL <= count <= usual * MOST_UNUSUAL:
                return end, count
        return None


def cash(known: Known, day: date) -> float | None:
    total = known.get(CASH_AND_INVESTMENTS, day)
    if total is not None:
        return total
    alone = known.get(CASH, day)
    return None if alone is None else alone + (known.get(SHORT_TERM_INVESTMENTS, day) or 0)


def short_term_debt(known: Known, day: date) -> float:
    total = known.get(SHORT_TERM_DEBT, day)
    if total is not None:
        return total
    return (known.get(BORROWINGS, day) or 0) + (known.get(LONG_TERM_DEBT_DUE, day) or 0)


def accruals(known: Known, now: date, before: date) -> float | None:
    def change(item) -> float | None:
        a, b = item(now), item(before)
        if a is None and b is None:
            return 0  # as Chen and Zimmermann do, for banks and others without these totals
        return None if a is None or b is None else a - b

    parts = [
        change(lambda day: known.get(CURRENT_ASSETS, day)),
        change(lambda day: cash(known, day)),
        change(lambda day: known.get(CURRENT_LIABILITIES, day)),
        change(lambda day: short_term_debt(known, day)),
        change(lambda day: known.get(TAXES_PAYABLE, day) or 0),
    ]
    if None in parts:
        return None
    assets, cash_change, liabilities, debt, taxes = parts
    depreciation = known.get(DEPRECIATION, now, YEAR) or 0
    average_assets = (known.get(ASSETS, now) + known.get(ASSETS, before)) / 2
    return ((assets - cash_change) - (liabilities - debt - taxes) - depreciation) / average_assets


def book_equity(known: Known, day: date) -> float | None:
    equity = known.get(EQUITY, day)
    if equity is None and (both := known.get(EQUITY_WITH_MINORITIES, day)) is not None:
        equity = both - (known.get(MINORITIES, day) or 0)
    if equity is None and (liabilities := known.get(LIABILITIES, day)) is not None:
        equity = known.get(ASSETS, day) - liabilities
    if equity is None:
        return None
    return equity + (known.get(DEFERRED_TAXES, day) or 0) - (known.get(PREFERRED, day) or 0)


def sales(known: Known, day: date) -> float | None:
    total = known.get(SALES, day, YEAR)
    if total is None and (interest := known.get(BANK_INTEREST, day, YEAR)) is not None:
        total = interest + (known.get(BANK_OTHER_INCOME, day, YEAR) or 0)
    return total


def yearly_figures(known: Known) -> dict[str, float | None]:
    """From the latest annual report."""
    day = known.year_end
    if day is None or (assets := known.get(ASSETS, day)) is None or assets <= 0:
        return {}
    figures = {"book_equity": book_equity(known, day), "sales": sales(known, day)}
    if assets < MIN_ASSETS:
        return figures

    gross = known.get(GROSS_PROFIT, day, YEAR)
    costs = known.get(COSTS, day, YEAR)
    if gross is None and figures["sales"] is not None and costs is not None:
        gross = figures["sales"] - costs
    if gross is not None:
        figures["gross_profitability"] = gross / assets

    before = known.assets_before(day, YEAR)
    if before is not None and (assets_before := known.get(ASSETS, before)) >= MIN_ASSETS:
        figures["asset_growth"] = assets / assets_before - 1
        figures["accruals"] = accruals(known, day, before)
    return figures


def quarterly_figures(known: Known) -> dict[str, float | None]:
    """From the latest quarter, which may be the last one of a year."""
    day = known.income_end
    if day is None or (quarter := quarterly_income(known, day)) is None:
        return {}
    income, length = quarter
    before = known.assets_before(day, length)
    if before is None or known.get(ASSETS, before) < MIN_ASSETS:
        return {}
    return {"roaq": income / known.get(ASSETS, before)}


def quarterly_income(known: Known, day: date) -> tuple[float, tuple[int, int]] | None:
    """The income for the quarter that ends on a day, and the quarter's length."""
    for tags in (NET_INCOME, INCOME_TO_COMMON):
        income = known.get(tags, day, QUARTER)
        if income is not None:
            return income, QUARTER
        if last := fourth_quarter(known, day, [(tag, tag) for tag in tags]):
            return last
        for weeks in WHOLE_WEEKS:
            income = known.get(tags, day, weeks)
            if income is not None:
                return income, LONG_QUARTER
    # Some, such as Viatris, have one name for the year's income and another for the quarters'.
    pairs = permutations(NET_INCOME + INCOME_TO_COMMON, 2)
    return fourth_quarter(known, day, [pair for pair in pairs if known.agree(*pair)])


def fourth_quarter(
    known: Known, day: date, tags: list[tuple[str, str]]
) -> tuple[float, tuple[int, int]] | None:
    """The full year minus its first three quarters. Each pair of tags has one for each of them."""
    for year_tag, rest_tag in tags:
        year = known.get([year_tag], day, YEAR)
        if year is None:
            continue
        for length, rest in ((QUARTER, NINE_MONTHS), (LONG_QUARTER, THREE_SHORT_QUARTERS)):
            for days in range(length[0], length[1] + 1):
                three_quarters = known.get([rest_tag], day - timedelta(days=days), rest)
                if three_quarters is not None:
                    return year - three_quarters, length
    return None


def share_figures(known: Known, day: date) -> dict[str, float]:
    figures = {}
    usual = known.usual_shares(day)
    # A tie goes to the first kind, because max keeps the first of equals.
    counts = [count for tag in SHARES if (count := known.shares(tag, day, 18, usual))]
    if counts:
        figures["shares"] = max(counts, key=lambda count: count[0])[1]
    for tag in SHARES:
        now = known.shares(tag, months_before(day, 6), 6, usual)
        before = known.shares(tag, months_before(day, 18), 6, usual)
        if now and before:
            figures["share_growth"] = now[1] / before[1] - 1
            break
    return figures


def figures_on(
    facts: list[Fact], days: list[date], splits: Iterable[Split] = ()
) -> list[dict[str, float | None]]:
    """What one company's filings showed on each day, in order."""
    facts = sorted(facts, key=lambda f: f.filed)
    known = Known(splits)
    read, yearly, quarterly, rows = 0, {}, {}, []
    for day in days:
        start = read
        while read < len(facts) and facts[read].filed < day:
            known.add(facts[read])
            read += 1
        if read > start:
            yearly, quarterly = yearly_figures(known), quarterly_figures(known)
        row = share_figures(known, day)
        if known.balance_end and known.balance_end >= months_before(day, 18):
            row["assets"] = known.get(ASSETS, known.balance_end)
        if known.year_end and known.year_end >= months_before(day, 18):
            row |= yearly
        if known.income_end and known.income_end >= months_before(day, 6):
            row |= quarterly
        rows.append(row)
    return rows


def read_accounts(days: list[date], splits: dict[str, list[Split]]) -> Accounts:
    """Every stock's figures on each day. `splits` has an entry for each stock with prices."""
    tickers = defaultdict(list)
    for cik, ticker in download(TICKERS_FILE, read_tickers):
        if ticker in splits:
            tickers[cik].append(ticker)
    non_financial = non_financial_companies()

    rows: dict[str, list[dict]] = {}
    large = Counter()
    with download(FACTS_FILE, zipfile.ZipFile) as z:
        for name in z.namelist():
            company = json.loads(z.read(name))
            if "cik" not in company:
                continue
            ours = tickers.get(int(company["cik"]), [])
            if was_large(company):
                large["priced" if ours else "missing"] += 1
            facts = read_facts(company) if ours else []
            for ticker in ours:
                rows[ticker] = figures_on(facts, days, splits[ticker])

    names = [
        *("shares", "share_growth", "assets", "book_equity", "sales"),
        *("gross_profitability", "asset_growth", "accruals", "roaq"),
    ]
    empty = [{}] * len(days)
    return Accounts(
        figures={
            name: pd.DataFrame(
                {t: [row.get(name) for row in rows.get(t, empty)] for t in splits},
                index=days,
                dtype=float,
            )
            for name in names
        },
        non_financial={t for cik in non_financial for t in tickers.get(cik, [])},
        companies={t: cik for cik, same in tickers.items() for t in same},
        missing_pct=100 * large["missing"] / large.total() if large else None,
    )
