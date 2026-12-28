import os
import time
from datetime import date

import pytest

from app import accounts
from app.sources import SourceError
from tests.fixtures.made_up_sec import (
    FACTS_FILE,
    INDUSTRIES_PAGE,
    SHARE_TAGS,
    TICKERS_FILE,
    company_facts,
    write_sec,
)
from tests.fixtures.made_up_sec import filing as filing_in_dollars

MILLION = 1e6


def day(text: str) -> date:
    return date.fromisoformat(text)


def filing(form: str, filed: str, *facts: tuple) -> list[dict]:
    """Dollar figures are in millions, so that companies are big enough to count (AC-47)."""
    return [
        fact if fact["tag"] in SHARE_TAGS else fact | {"val": fact["val"] * MILLION}
        for fact in filing_in_dollars(form, filed, *facts)
    ]


def known_on(filings: list[list[dict]], *days: str, splits=()) -> list[dict]:
    facts = accounts.read_facts(company_facts(1, filings))
    return accounts.figures_on(facts, [day(d) for d in days], splits)


def report(year: int, filed: str, form="10-K", **balances) -> list[dict]:
    """A yearly report with this year's balances. Each can be a pair: last year's, this year's."""
    facts = []
    for tag, value in balances.items():
        before, now = value if isinstance(value, tuple) else (None, value)
        facts.append((tag, f"{year}-12-31", now))
        if before is not None:
            facts.append((tag, f"{year - 1}-12-31", before))
    return filing(form, filed, *facts)


def income(start: str, end: str, value: float, tag="NetIncomeLoss") -> tuple:
    return (tag, start, end, value)


def test_ac24_a_figure_counts_only_from_the_day_after_it_was_filed():
    filings = [
        report(2011, "2012-02-20", Assets=(100, 110)),
        report(2012, "2013-02-20", Assets=(110, 132)),
    ]
    before, on, after = known_on(filings, "2013-02-19", "2013-02-20", "2013-02-21")
    assert before["asset_growth"] == on["asset_growth"] == pytest.approx(0.10)
    assert after["asset_growth"] == pytest.approx(0.20)


def test_ac24_earlier_days_keep_the_figure_that_was_filed_first():
    filings = [
        report(2012, "2013-02-20", Assets=(100, 120)),
        report(2012, "2013-09-10", form="10-K/A", Assets=(100, 150)),
    ]
    original, restated = known_on(filings, "2013-06-28", "2013-09-30")
    assert original["asset_growth"] == pytest.approx(0.20)
    assert restated["asset_growth"] == pytest.approx(0.50)


def test_ac24_the_order_of_the_file_does_not_matter():
    first = report(2012, "2013-02-20", Assets=(100, 120))
    restated = report(2012, "2013-09-10", form="10-K/A", Assets=(100, 150))
    dates = ("2013-06-28", "2013-09-30")
    assert known_on([first, restated], *dates) == known_on([restated, first], *dates)


def test_old_accounts_count_as_missing():
    yearly = [report(2011, "2012-02-20", Assets=(100, 110))]
    fresh, old = known_on(yearly, "2013-06-28", "2013-07-31")  # 18 months after December 2011
    assert fresh["asset_growth"] == pytest.approx(0.10)
    assert old.get("asset_growth") is None

    quarterly = filing(
        "10-Q",
        "2013-05-05",
        ("Assets", "2012-12-31", 100),
        ("Assets", "2013-03-31", 100),
        income("2013-01-01", "2013-03-31", 4),
    )
    fresh, old = known_on([quarterly], "2013-09-30", "2013-10-31")  # 6 months after March
    assert fresh["roaq"] == pytest.approx(0.04)
    assert old.get("roaq") is None


def test_fourth_quarter_income_is_the_year_minus_the_first_three_quarters():
    filings = [
        filing(
            "10-Q",
            "2012-11-05",
            ("Assets", "2012-09-30", 200),
            income("2012-07-01", "2012-09-30", 9),
            income("2012-01-01", "2012-09-30", 30),
        ),
        filing(
            "10-K",
            "2013-02-20",
            ("Assets", "2012-12-31", 400),
            income("2012-01-01", "2012-12-31", 50),
        ),
    ]
    (figures,) = known_on(filings, "2013-02-28")
    assert figures["roaq"] == pytest.approx((50 - 30) / 200)


@pytest.mark.parametrize("year_end", ["2013-09-01", "2013-09-08"])
def test_a_last_quarter_of_16_or_17_weeks_after_three_of_12(year_end):
    # Costco's year, which has 52 weeks or 53. AutoZone's works the same way.
    filings = [
        filing(
            "10-Q",
            "2013-06-06",
            ("Assets", "2013-05-12", 200),
            income("2013-02-18", "2013-05-12", 9),
            income("2012-09-03", "2013-05-12", 30),
        ),
        filing(
            "10-K",
            "2013-10-16",
            ("Assets", year_end, 400),
            income("2012-09-03", year_end, 50),
        ),
    ]
    (figures,) = known_on(filings, "2013-10-31")
    assert figures["roaq"] == pytest.approx((50 - 30) / 200)


def test_36_weeks_are_not_the_first_three_quarters_of_a_normal_year():
    # Like a shell company that began in late January and then merged with one that has a full year.
    filings = [
        filing(
            "10-Q",
            "2012-11-05",
            ("Assets", "2012-09-30", 200),
            income("2012-01-24", "2012-09-30", 30),
        ),
        filing("10-K", "2013-02-20", ("Assets", "2012-12-31", 400), income(*YEAR_2012, 50)),
    ]
    (figures,) = known_on(filings, "2013-02-28")
    assert "roaq" not in figures


@pytest.mark.parametrize("quarter_end", ["2013-05-25", "2013-06-01"])
def test_a_first_quarter_of_16_or_17_weeks(quarter_end):
    # Kroger's year. Albertsons's works the same way.
    filings = [
        filing(
            "10-K",
            "2013-04-02",
            ("Assets", "2012-11-10", 100),
            ("Assets", "2013-02-02", 200),
            income("2012-11-11", "2013-02-02", 3),
        ),
        filing(
            "10-Q",
            "2013-06-28",
            ("Assets", quarter_end, 400),
            income("2013-02-03", quarter_end, 20),
        ),
    ]
    before, after = known_on(filings, "2013-06-28", "2013-07-31")
    assert before["roaq"] == pytest.approx(3 / 100)
    assert after["roaq"] == pytest.approx(20 / 200)


# 110, 112, 119, 120 and 121 days. None is a whole number of weeks.
@pytest.mark.parametrize("last", ["06-19", "06-21", "06-28", "06-29", "06-30"])
def test_part_of_a_year_that_is_about_16_weeks_is_not_a_quarter(last):
    # Companies report one when their accounts start again, or as FedEx did in 2026, when their
    # year changes.
    filings = [
        filing(
            "10-Q",
            "2013-04-05",
            ("Assets", "2012-11-30", 100),
            ("Assets", "2013-02-28", 100),
            income("2012-12-01", "2013-02-28", 4),
        ),
        filing(
            "10-Q",
            "2013-08-05",
            ("Assets", f"2013-{last}", 100),
            income("2013-03-01", f"2013-{last}", 9),
        ),
    ]
    (figures,) = known_on(filings, "2013-08-30")
    assert figures["roaq"] == pytest.approx(0.04)


TO_COMMON = "NetIncomeLossAvailableToCommonStockholdersBasic"
NINE_MONTHS_2012 = ("2012-01-01", "2012-09-30")


def last_quarter_of_2012(nine_months: list[tuple], year: list[tuple]) -> dict:
    """The figures after a third quarter and an annual report with these incomes."""
    filings = [
        filing("10-Q", "2012-11-05", ("Assets", "2012-09-30", 200), *nine_months),
        filing("10-K", "2013-02-20", ("Assets", "2012-12-31", 400), *year),
    ]
    return known_on(filings, "2013-02-28")[0]


def test_part_of_a_year_never_replaces_its_last_quarter():
    # Like a company that was taken over in September, so its accounts start again there.
    figures = last_quarter_of_2012(
        [("Assets", "2012-09-11", 100), income(*NINE_MONTHS_2012, 30)],
        [income(*YEAR_2012, 50), income("2012-09-12", "2012-12-31", 25)],
    )
    assert figures["roaq"] == pytest.approx((50 - 30) / 200)


def test_income_for_common_shareholders_counts_if_there_is_nothing_else():
    # Booking has no other name for a quarter's income.
    quarter = filing(
        "10-Q",
        "2013-05-05",
        ("Assets", "2012-12-31", 100),
        income("2013-01-01", "2013-03-31", 4, TO_COMMON),
    )
    (figures,) = known_on([quarter], "2013-06-28")
    assert figures["roaq"] == pytest.approx(0.04)
    figures = last_quarter_of_2012(
        [income(*NINE_MONTHS_2012, 30, TO_COMMON)], [income(*YEAR_2012, 50, TO_COMMON)]
    )
    assert figures["roaq"] == pytest.approx((50 - 30) / 200)


def test_income_for_common_shareholders_never_replaces_net_income():
    # It is after preferred dividends, so it can be lower.
    figures = last_quarter_of_2012(
        [income(*NINE_MONTHS_2012, 30)],
        [income(*YEAR_2012, 50), income("2012-10-01", "2012-12-31", 14, TO_COMMON)],
    )
    assert figures["roaq"] == pytest.approx((50 - 30) / 200)


@pytest.mark.parametrize(("half_year", "counts"), [(20, True), (20.1, True), (17, False)])
def test_the_year_and_its_quarters_can_have_different_names_that_mean_the_same(half_year, counts):
    # Viatris calls a quarter's income one thing and the year's another. Taking one from the other
    # is right only if they have never been different, as they are with preferred dividends.
    half = ("2012-01-01", "2012-06-30")
    figures = last_quarter_of_2012(
        [
            income(*half, 20, "ProfitLoss"),
            income(*half, half_year, TO_COMMON),
            income(*NINE_MONTHS_2012, 30, TO_COMMON),
        ],
        [income(*YEAR_2012, 50, "ProfitLoss")],
    )
    assert figures.get("roaq") == (pytest.approx((50 - 30) / 200) if counts else None)


def test_ac46_a_period_that_ends_after_it_was_filed_is_a_mistake():
    # Like ONE Nuclear in 2026, whose report in May had an income for the year to December. Taking
    # nine months of losses away from that made a big profit for a quarter that hadn't happened.
    may = filing(
        "10-Q",
        "2013-05-06",
        ("Assets", "2012-12-31", 100),
        ("Assets", "2013-03-31", 100),
        ("Assets", "2013-12-31", 7),
        income("2013-01-01", "2013-03-31", -5),
        income("2013-01-01", "2013-12-31", 1),
    )
    november = filing(
        "10-Q",
        "2013-11-05",
        ("Assets", "2013-06-30", 200),
        ("Assets", "2013-09-30", 300),
        income("2013-07-01", "2013-09-30", -20),
        income("2013-01-01", "2013-09-30", -30),
    )
    first, latest = known_on([may, november], "2013-05-31", "2013-11-29")
    assert (first["roaq"], first["assets"]) == (pytest.approx(-0.05), 100 * MILLION)
    assert (latest["roaq"], latest["assets"]) == (pytest.approx(-0.10), 300 * MILLION)


def test_accruals_by_hand():
    filings = [
        report(
            2012,
            "2013-02-20",
            Assets=(900, 1100),
            AssetsCurrent=(300, 380),
            CashAndCashEquivalentsAtCarryingValue=(40, 50),
            ShortTermInvestments=(10, 20),
            LiabilitiesCurrent=(150, 190),
            ShortTermBorrowings=(20, 25),
            LongTermDebtCurrent=(5, 10),
            AccruedIncomeTaxesCurrent=(4, 7),
        )
        + filing(
            "10-K",
            "2013-02-20",
            ("DepreciationDepletionAndAmortization", "2012-01-01", "2012-12-31", 15),
        )
    ]
    (figures,) = known_on(filings, "2013-06-28")
    # Current assets rose 80, of which cash and short-term investments were 20.
    # Current liabilities rose 40, of which debt was 10 and tax 3. Average assets were 1,000.
    assert figures["accruals"] == pytest.approx(((80 - 20) - (40 - 10 - 3) - 15) / 1000)


def test_accruals_need_current_assets_in_both_years_or_neither():
    both = {"Assets": (1000, 1000), "CashAndCashEquivalentsAtCarryingValue": (50, 70)}
    (bank,) = known_on([report(2012, "2013-02-20", **both)], "2013-06-28")
    assert bank["accruals"] == pytest.approx(-0.02)
    (gap,) = known_on([report(2012, "2013-02-20", **both, AssetsCurrent=300)], "2013-06-28")
    assert gap.get("accruals") is None


@pytest.mark.parametrize(
    ("balances", "expected"),
    [
        ({"StockholdersEquity": 500}, 500),
        (
            {
                "StockholdersEquity": 500,
                "DeferredIncomeTaxLiabilitiesNet": 30,
                "PreferredStockValue": 100,
            },
            430,
        ),
        (
            {
                "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": 520,
                "MinorityInterest": 20,
            },
            500,
        ),
        ({"Liabilities": 600}, 400),
        ({}, None),
    ],
)
def test_book_equity_uses_the_best_figure_there_is(balances, expected):
    (figures,) = known_on([report(2012, "2013-02-20", Assets=1000, **balances)], "2013-06-28")
    assert figures.get("book_equity") == (expected and expected * MILLION)


YEAR_2012 = ("2012-01-01", "2012-12-31")


@pytest.mark.parametrize(
    ("flows", "sales", "gross"),
    [
        ({"Revenues": 800, "CostOfRevenue": 500}, 800, 0.3),
        ({"SalesRevenueNet": 800, "GrossProfit": 250}, 800, 0.25),
        # Contracts with customers are only part of this company's revenue.
        ({"Revenues": 800, "RevenueFromContractWithCustomerExcludingAssessedTax": 700}, 800, None),
        ({"InterestAndDividendIncomeOperating": 90, "NoninterestIncome": 10}, 100, None),
        ({}, None, None),
    ],
)
def test_sales_and_gross_profit_use_the_best_figures_there_are(flows, sales, gross):
    facts = [(tag, *YEAR_2012, value) for tag, value in flows.items()]
    filings = [filing("10-K", "2013-02-20", ("Assets", "2012-12-31", 1000), *facts)]
    (figures,) = known_on(filings, "2013-06-28")
    assert figures.get("sales") == (sales and sales * MILLION)
    assert figures.get("gross_profitability") == (gross and pytest.approx(gross))


@pytest.mark.parametrize(("smallest", "counts"), [(1, True), (0.999999, False)])
def test_ac47_total_assets_below_1_million_are_never_divided_by(smallest, counts):
    ratios = {"gross_profitability", "asset_growth", "accruals"}

    def yearly(before: float, now: float) -> dict:
        balances = report(2012, "2013-02-20", Assets=(before, now), StockholdersEquity=2)
        flows = [("Revenues", *YEAR_2012, 8), ("CostOfRevenue", *YEAR_2012, 5)]
        return known_on([balances, filing("10-K", "2013-02-20", *flows)], "2013-06-28")[0]

    shrank, grew = yearly(5, smallest), yearly(smallest, 5)
    assert ratios & shrank.keys() == (ratios if counts else set())
    assert ratios & grew.keys() == (ratios if counts else {"gross_profitability"})
    # These don't divide by total assets, so they still count.
    assert (shrank["sales"], shrank["book_equity"]) == (8 * MILLION, 2 * MILLION)
    assert shrank["assets"] == smallest * MILLION

    quarter = filing(
        "10-Q",
        "2013-05-05",
        ("Assets", "2012-12-31", smallest),
        ("Assets", "2013-03-31", 5),
        income("2013-01-01", "2013-03-31", 4),
    )
    (quarterly,) = known_on([quarter], "2013-06-28")
    assert ("roaq" in quarterly) == counts


COVER, BALANCE, AVERAGE = accounts.SHARES


def test_shares_use_the_newest_count_and_prefer_the_cover_page():
    filings = [
        filing(
            "10-Q",
            "2013-05-05",
            (COVER, "2013-04-30", 1000),
            (BALANCE, "2013-03-31", 990),
            (AVERAGE, "2013-01-01", "2013-03-31", 980),
        ),
        # With two classes of shares the cover page has no total, so the average is all there is.
        filing("10-Q", "2013-08-05", (AVERAGE, "2013-04-01", "2013-06-30", 1100)),
    ]
    first, second = known_on(filings, "2013-06-28", "2013-08-30")
    assert (first["shares"], second["shares"]) == (1000, 1100)


def test_share_counts_are_adjusted_for_later_splits():
    filings = [
        filing("10-Q", "2013-05-05", (COVER, "2013-04-30", 1000)),
        filing("10-Q", "2013-08-05", (COVER, "2013-07-31", 2000)),
    ]
    splits = [(day("2013-06-10"), 2.0)]
    first, second = known_on(filings, "2013-05-31", "2013-08-30", splits=splits)
    assert first["shares"] == second["shares"] == 2000


def test_share_growth_runs_from_18_to_6_months_ago_and_ignores_splits():
    counts = [("2012-01-31", 1000), ("2012-07-31", 1050), ("2013-01-31", 2200), ("2013-06-15", 9)]
    filings = [filing("10-Q", end, (COVER, end, value)) for end, value in counts]
    # The 2-for-1 split in October 2012 is why 1,050 shares became 2,200.
    (figures,) = known_on(filings, "2013-07-31", splits=[(day("2012-10-01"), 2.0)])
    assert figures["share_growth"] == pytest.approx(2200 / 2000 - 1)


def test_share_growth_never_mixes_two_kinds_of_count():
    filings = [
        filing("10-K", "2012-02-01", (AVERAGE, "2011-01-01", "2011-12-31", 900)),
        filing("10-K", "2013-02-01", (COVER, "2013-01-31", 1000)),
    ]
    (figures,) = known_on(filings, "2013-07-31")
    assert figures.get("share_growth") is None


def quarters(*counts: float) -> list[list[dict]]:
    """A quarterly report every three months from April 2012, each with one share count."""
    ends = ["2012-04-30", "2012-07-31", "2012-10-31", "2013-01-31", "2013-04-30", "2013-07-31"]
    return [filing("10-Q", end, (COVER, end, n)) for end, n in zip(ends, counts, strict=False)]


@pytest.mark.parametrize("wrong", [1000 * 1000, 1000 * 1e6, 1, 31 * 1000, 1000 / 31])
def test_ac42_a_share_count_in_the_wrong_units_is_passed_over(wrong):
    (figures,) = known_on(quarters(990, 995, 1000, wrong), "2013-02-28")
    assert figures["shares"] == 1000


@pytest.mark.parametrize("real", [29 * 1000, 1000 / 29])
def test_ac42_a_big_but_believable_change_in_shares_counts(real):
    (figures,) = known_on(quarters(1000, 1000, 1000, real), "2013-02-28")
    assert figures["shares"] == real


def test_wrong_units_do_not_look_like_share_growth():
    counts = [("2012-01-31", 1e9), ("2012-04-30", 1000), ("2012-07-31", 1000), ("2013-01-31", 1100)]
    filings = [filing("10-Q", end, (COVER, end, value)) for end, value in counts]
    (figures,) = known_on(filings, "2013-07-31")
    assert figures.get("share_growth") is None


def test_each_kind_of_count_has_one_vote_per_report():
    # The income statement is in thousands and has ten figures, but the cover pages outvote it.
    averages = [(AVERAGE, f"20{y}-01-01", f"20{y}-12-31", 1) for y in range(10, 13)] * 3
    filings = quarters(1000, 1000, 1000)
    filings.append(filing("10-K", "2013-02-20", (COVER, "2013-01-31", 1010), *averages))
    (figures,) = known_on(filings, "2013-02-28")
    assert figures["shares"] == 1010


def test_a_new_company_with_100_shares_before_it_listed():
    before, after = known_on(quarters(100, 5e6, 5e6), "2012-06-29", "2012-11-30")
    assert (before["shares"], after["shares"]) == (100, 5e6)


def test_total_assets_come_from_the_latest_balance_sheet_of_any_kind():
    filings = [
        report(2012, "2013-02-20", Assets=(800, 1000)),
        filing("10-Q", "2013-05-06", ("Assets", "2013-03-31", 1200)),
    ]
    yearly, quarterly, old = known_on(filings, "2013-02-28", "2013-05-31", "2014-10-31")
    assert (yearly["assets"], quarterly["assets"]) == (1000 * MILLION, 1200 * MILLION)
    # Growth still comes from the two year ends.
    assert yearly["asset_growth"] == quarterly["asset_growth"] == pytest.approx(0.25)
    assert "assets" not in old


@pytest.mark.parametrize("form", ["20-F", "20-F/A", "6-K"])
def test_ac42_foreign_reports_count_shares_that_may_not_be_the_ones_traded_here(form):
    foreign = filing(form, "2013-02-20", (COVER, "2012-12-31", 1000), ("Assets", "2012-12-31", 50))
    (figures,) = known_on([foreign], "2013-02-28")
    assert "shares" not in figures
    assert figures["assets"] == 50 * MILLION  # the dollars are still good


@pytest.fixture
def sec(tmp_path, monkeypatch):
    """A folder that stands in for the SEC's website."""
    folder = tmp_path / "sec"
    folder.mkdir()
    monkeypatch.setattr(accounts, "SEC_URL", folder.as_uri())
    monkeypatch.setenv("SEC_USER_AGENT", "Made-up tests test@example.com")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "db" / "test.db"))
    return folder


def read(*tickers: str) -> accounts.Accounts:
    return accounts.read_accounts([day("2013-06-28")], {t: [] for t in tickers})


def test_ac26_missing_companies_are_large_ones_without_prices(sec):
    def with_float(*floats):
        return [
            filing(form, f"{year + 1}-02-20", ("EntityPublicFloat", f"{year}-06-30", value))
            for form, year, value in floats
        ]

    write_sec(
        sec,
        {
            "PRICED": with_float(("10-K", 2012, 75)),
            "NOPRICE": with_float(("10-K", 2012, 80)),
            "SMALL": with_float(("10-K", 2012, 74)),
        },
        unlisted=[
            # Large once, then small. It still counts.
            with_float(("10-K", 2013, 900), ("10-K", 2014, 1)),
            with_float(("10-K", 2011, 900)),  # too long ago
            with_float(("10-K", 2012, 10)),  # never large
            with_float(("S-1", 2015, 900)),  # not an annual report
            with_float(("10-K/A", 2020, 300)),
        ],
    )
    # Four were large: PRICED, NOPRICE and two of the unlisted ones. We have prices for one.
    assert read("PRICED", "SMALL").missing_pct == pytest.approx(75)


def test_non_financial_companies_come_from_the_latest_industry_codes(sec):
    assets = [report(2012, "2013-02-20", Assets=1000)]
    codes = {"FIRST": 6000, "BANK": 6021, "REIT": 6798, "LAST": 5990, "NEXT": 7000}
    write_sec(sec, dict.fromkeys(["MAKER", *codes], assets), industries=codes)
    assert read("MAKER", *codes, "UNKNOWN").non_financial == {"MAKER", "LAST", "NEXT"}


def test_industry_codes_cover_companies_that_skipped_the_latest_quarter(sec):
    assets = [report(2012, "2013-02-20", Assets=1000)]
    write_sec(
        sec,
        dict.fromkeys(["QUIET", "QUIETBANK", "NOWBANK", "NOWMAKER", "NEVER"], assets),
        industries={"QUIET": None, "QUIETBANK": None, "NOWBANK": 6021, "NEVER": None},
        older_industries={"QUIET": 3500, "QUIETBANK": 6021, "NOWBANK": 3500, "NOWMAKER": 6021},
    )
    read_stocks = read("QUIET", "QUIETBANK", "NOWBANK", "NOWMAKER", "NEVER")
    assert read_stocks.non_financial == {"QUIET", "NOWMAKER"}


def test_two_share_classes_have_the_same_accounts(sec):
    write_sec(sec, {"ONE-A": [report(2012, "2013-02-20", Assets=(100, 120))]})
    tickers = (
        '{"0": {"cik_str": 1000, "ticker": "ONE-A"}, "1": {"cik_str": 1000, "ticker": "ONE-B"}}'
    )
    (sec / TICKERS_FILE).write_text(tickers)
    result = read("ONE-A", "ONE-B")
    assert result.figures["asset_growth"].iloc[0].tolist() == pytest.approx([0.2, 0.2])
    assert result.companies == {"ONE-A": 1000, "ONE-B": 1000}


def test_ac27_without_a_contact_the_sec_is_never_contacted(sec, monkeypatch):
    contacted = []
    monkeypatch.setattr(accounts, "urlopen", lambda *a, **k: contacted.append(a))
    for value in (None, "", "  "):
        monkeypatch.delenv("SEC_USER_AGENT", raising=False)
        if value is not None:
            monkeypatch.setenv("SEC_USER_AGENT", value)
        with pytest.raises(SourceError, match="SEC_USER_AGENT.*email"):
            read("A")
    assert contacted == []


def test_ac27_every_request_carries_the_contact(sec, monkeypatch):
    write_sec(sec, {"A": [report(2012, "2013-02-20", Assets=1000)]})
    contacts = []
    real = accounts.urlopen

    def spy(request, **options):
        contacts.append(request.get_header("User-agent"))
        return real(request, **options)

    monkeypatch.setattr(accounts, "urlopen", spy)
    read("A")
    # The tickers, the accounts, the page of quarters and the latest four of those
    assert contacts == ["Made-up tests test@example.com"] * 7


def test_our_copy_is_used_for_seven_days(sec, tmp_path):
    def growth():
        return read("A").figures["asset_growth"].loc[day("2013-06-28"), "A"]

    write_sec(sec, {"A": [report(2012, "2013-02-20", Assets=(100, 110))]})
    assert growth() == pytest.approx(0.10)
    write_sec(sec, {"A": [report(2012, "2013-02-20", Assets=(100, 120))]})
    assert growth() == pytest.approx(0.10)
    for file in (tmp_path / "db" / "sec").iterdir():
        os.utime(file, (time.time() - 8 * 86400,) * 2)
    assert growth() == pytest.approx(0.20)


@pytest.mark.parametrize("content", [None, b"", b"{}", b"<html>Busy</html>"])
@pytest.mark.parametrize("file", [FACTS_FILE, TICKERS_FILE, INDUSTRIES_PAGE])
def test_a_bad_download_is_named_and_not_kept(sec, file, content):
    write_sec(sec, {"A": [report(2012, "2013-02-20", Assets=1000)]})
    (sec / file).unlink()
    if content is not None:
        (sec / file).write_bytes(content)
    with pytest.raises(SourceError, match=file.rsplit("/", 1)[-1]):
        read("A")
    write_sec(sec, {"A": [report(2012, "2013-02-20", Assets=1000)]})
    assert "A" in read("A").figures["book_equity"]


@pytest.mark.parametrize("file", [FACTS_FILE, TICKERS_FILE, INDUSTRIES_PAGE])
def test_a_bad_copy_that_we_already_have_is_downloaded_again(sec, tmp_path, file):
    write_sec(sec, {"A": [report(2012, "2013-02-20", Assets=(100, 110))]})
    read("A")
    (tmp_path / "db" / "sec" / file.rsplit("/", 1)[-1]).write_text("<html>Busy</html>")
    assert read("A").figures["asset_growth"].loc[day("2013-06-28"), "A"] == pytest.approx(0.10)
