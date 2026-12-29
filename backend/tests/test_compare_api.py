from datetime import UTC, datetime

import pytest

from app.db import connect
from app.scoring import holidays, is_stale
from tests.fixtures.made_up_market import save_factors

# The example in the spec
FACTORS = {
    "BMdec": ("Value", "alive", "medium", 0.60, True),
    "SP": ("Value", "alive", "medium", 0.80, True),
    "Mom6m": ("Momentum", "alive", "medium", 1.50, True),
    "GP": ("Quality", "alive", "medium", 0.50, True),
}
SCORES = {"AAA": (90, 70, 40, 60), "BBB": (20, 30, 80, 20)}


def save_scores(scores: dict[str, tuple], price_date="2026-12-11") -> None:
    """Each stock's score on each factor in FACTORS, or None if it has no data."""
    with connect() as conn:
        for i, (ticker, by_factor) in enumerate(scores.items()):
            conn.execute("INSERT INTO stocks VALUES (?, ?, ?, 1e9)", (ticker, f"{ticker} Inc.", i))
            conn.executemany(
                "INSERT INTO scores VALUES (?, ?, ?, ?)",
                [
                    (ticker, slug, score / 1000, score)
                    for slug, score in zip(FACTORS, by_factor, strict=True)
                    if score is not None
                ],
            )
        conn.execute(
            "INSERT INTO score_runs (finished_at, price_date) VALUES ('2026-12-11', ?)",
            (price_date,),
        )


@pytest.fixture
def compare(client):
    save_factors(FACTORS)

    def get(tickers: str):
        return client.get("/api/compare", params={"tickers": tickers})

    return get


def combined(body: dict) -> dict[str, float | None]:
    return {s["ticker"]: s["combined"] for s in body["stocks"]}


def weights(body: dict) -> dict[str, float | None]:
    return {f["slug"]: f["weight"] for f in body["factors"]}


def test_ac32_weights_and_combined_scores(compare):
    save_scores(SCORES)
    body = compare("AAA,BBB").json()
    assert weights(body) == pytest.approx({"BMdec": 0.30, "SP": 0.40, "Mom6m": 1.00, "GP": 0.50})
    assert {t: round(s) for t, s in combined(body).items()} == {"AAA": 57, "BBB": 49}


def test_ac36_the_answer_has_prices_figures_and_scores(compare):
    save_scores(SCORES)
    body = compare("BBB,AAA").json()
    assert body["price_date"] == "2026-12-11"
    first = body["stocks"][0]
    assert (first["ticker"], first["company"], first["price"]) == ("AAA", "AAA Inc.", 0)
    assert first["scores"]["SP"] == {"raw_value": 0.07, "score": 70}
    value = body["factors"][0]
    assert value["name"] == "The BMdec factor" and value["group"] == "Value"
    assert value["figure"] == "Book value ÷ market value"
    assert (value["favours"], value["unit"], value["used"]) == ("high", "ratio", True)


def test_ac36_the_price_date_is_from_the_latest_run(compare):
    save_scores({"AAA": SCORES["AAA"]}, price_date="2026-12-10")
    save_scores({"BBB": SCORES["BBB"]}, price_date="2026-12-11")
    assert compare("AAA,BBB").json()["price_date"] == "2026-12-11"


def test_ac33_a_factor_one_stock_lacks_is_left_out_for_all(compare):
    # Without SP, BMdec is the only Value factor, so it has the group's whole weight.
    save_scores({"AAA": (90, None, 40, 60), "BBB": (20, 30, 80, 20)})
    body = compare("AAA,BBB").json()
    assert weights(body) == {"BMdec": 0.60, "SP": None, "Mom6m": 1.00, "GP": 0.50}
    expected = (0.6 * 90 + 40 + 0.5 * 60) / 2.1
    assert combined(body)["AAA"] == pytest.approx(expected)
    aaa, bbb = sorted(body["stocks"], key=lambda s: s["ticker"])
    assert "SP" not in aaa["scores"] and bbb["scores"]["SP"]["score"] == 30
    (sp,) = [f for f in body["factors"] if f["slug"] == "SP"]
    assert sp["used"] is False and sp["left_out"] == "No data for AAA"


def test_a_factor_that_no_chosen_stock_has_data_for_names_them_all(compare):
    save_scores({"AAA": (90, None, 40, 60), "BBB": (20, None, 80, 20), "CCC": SCORES["AAA"]})
    (sp,) = [f for f in compare("AAA,BBB").json()["factors"] if f["slug"] == "SP"]
    assert sp["used"] is False and sp["left_out"] == "No data for AAA or BBB"


def test_ac33_fewer_than_three_groups_gives_no_combined_score(compare):
    save_scores({"AAA": (90, 70, None, 60), "BBB": (20, 30, 80, 20)})
    body = compare("BBB,AAA").json()
    assert combined(body) == {"BBB": None, "AAA": None}
    assert not any(s["too_close"] for s in body["stocks"])
    # The scores are still there, with the stocks in the order they were asked for.
    assert [s["ticker"] for s in body["stocks"]] == ["BBB", "AAA"]
    assert body["stocks"][0]["scores"]["Mom6m"]["score"] == 80


def test_the_answer_says_why_each_other_factor_is_left_out(compare):
    save_scores(SCORES)
    save_factors(
        FACTORS
        | {
            "RealizedVol": ("Low risk", "dead", "high", 0.1, True),
            "MS": ("Quality", "alive", "medium", 0.6, False),
            "Accruals": ("Accruals", "alive", "low", 0.6, True),
            "roaq": ("Quality", "alive", "high", 0.9, True),
        }
    )
    factors = {f["slug"]: f for f in compare("AAA,BBB").json()["factors"]}
    assert {slug: f["left_out"] for slug, f in factors.items()} == {
        **dict.fromkeys(FACTORS),
        "RealizedVol": "Not Alive",
        "MS": "Alive, but we haven't rebuilt it yet",
        "Accruals": "Alive, but its reliability is Low",
        "roaq": "Not in the latest scores",  # it became usable after they were worked out
    }
    assert all(factors[s]["used"] for s in FACTORS)
    assert not factors["MS"]["used"] and factors["MS"]["weight"] is None


@pytest.mark.parametrize(
    ("sp_now", "reason"),
    [
        (("Value", "dead", "medium", -5.0, True), "Not Alive"),
        (("Value", "weakened", "medium", 0.4, True), "Not Alive"),
        (("Value", "alive", "low", 0.8, True), "Alive, but its reliability is Low"),
        (("Value", "alive", "medium", 0.8, False), "Alive, but we haven't rebuilt it yet"),
    ],
)
def test_ac28_a_factor_we_can_no_longer_use_stops_counting_before_the_next_run(
    compare, sp_now, reason
):
    save_scores(SCORES)
    save_factors(FACTORS | {"SP": sp_now})  # a refresh, with no new scores since
    body = compare("AAA,BBB").json()
    # The same as if SP had never been scored, so BMdec has the group's whole weight.
    assert weights(body) == {"BMdec": 0.60, "SP": None, "Mom6m": 1.00, "GP": 0.50}
    assert combined(body) == pytest.approx(
        {"AAA": (0.6 * 90 + 40 + 0.5 * 60) / 2.1, "BBB": (0.6 * 20 + 80 + 0.5 * 20) / 2.1}
    )
    (sp,) = [f for f in body["factors"] if f["slug"] == "SP"]
    assert (sp["used"], sp["left_out"], sp["figure"]) == (False, reason, None)
    assert all(s["scores"].keys() == {"BMdec", "Mom6m", "GP"} for s in body["stocks"])


@pytest.mark.parametrize(
    "tickers", ["aaa,bbb-b", "AAA,BBB.B", " Aaa , bbb.b ", "AAA,BBB-B,aaa,BBB.B", "AAA,,BBB-B"]
)
def test_ac35_tickers_work_in_any_case_with_either_mark_and_once_each(compare, tickers):
    save_scores({"AAA": SCORES["AAA"], "BBB-B": SCORES["BBB"]})
    response = compare(tickers)
    assert response.status_code == 200
    assert combined(response.json()).keys() == {"AAA", "BBB-B"}


@pytest.mark.parametrize(
    ("tickers", "problem"),
    [
        ("", "Enter at least two different tickers."),
        ("AAA", "Enter at least two different tickers."),
        ("AAA,aaa", "Enter at least two different tickers."),
        ("AAA,BBB,C,D,E,F", "Enter five tickers at most."),
        ("AAA,NOPE", "We don't score NOPE. "),
        ("ZZZ,AAA,BRK.X", "We don't score ZZZ or BRK-X. "),
        ("X,Y,Z", "We don't score X, Y or Z. "),
    ],
)
def test_ac35_bad_tickers_are_refused_with_the_reason(compare, tickers, problem):
    save_scores(SCORES)
    response = compare(tickers)
    assert response.status_code == 422
    assert response.json()["detail"].startswith(problem)


def test_ac35_five_tickers_are_allowed(compare):
    save_scores({t: SCORES["AAA"] for t in "ABCDE"})
    assert compare("A,B,C,D,E").status_code == 200


@pytest.mark.parametrize("tickers", ["", "AAA,BBB"])
def test_ac35_before_the_first_run_it_says_what_to_run(compare, tickers):
    response = compare(tickers)
    assert response.status_code == 409
    assert response.json()["detail"] == "No scores yet. Run make scores."


def test_ac37_highest_first_and_close_ones_marked(compare):
    # Every factor has the same score, so that is the combined score too.
    save_scores({t: (s,) * 4 for t, s in {"A": 50, "B": 79.9, "C": 70, "D": 70.1, "E": 80}.items()})
    body = compare("A,B,C,D,E").json()
    assert [(s["ticker"], s["too_close"]) for s in body["stocks"]] == [
        ("E", False),
        ("B", True),
        ("D", True),  # 9.9 points behind
        ("C", False),  # exactly 10
        ("A", False),
    ]


def test_ac37_a_tie_is_too_close_to_call(compare):
    save_scores({"A": SCORES["AAA"], "B": SCORES["AAA"]})
    assert [s["too_close"] for s in compare("B,A").json()["stocks"]] == [False, True]


FRIDAY, THURSDAY = "2026-12-11", "2026-12-10"


@pytest.mark.parametrize(
    ("price_date", "now", "stale"),
    [
        (FRIDAY, "2026-12-11 15:00", False),
        (FRIDAY, "2026-12-12 15:00", False),  # Saturday
        (FRIDAY, "2026-12-14 04:59", False),  # still Sunday in New York
        (FRIDAY, "2026-12-14 05:00", True),  # Monday there
        (THURSDAY, "2026-12-11 04:59", False),
        (THURSDAY, "2026-12-11 05:00", True),
        (THURSDAY, "2026-12-12 15:00", True),  # Friday has started since
        (FRIDAY, "2027-03-01 12:00", True),
        ("2026-12-24", "2026-12-25 15:00", False),  # Christmas Day, a Friday
        ("2026-12-24", "2026-12-28 04:59", False),
        ("2026-12-24", "2026-12-28 05:00", True),
        ("2026-12-23", "2026-12-25 15:00", True),  # Christmas Eve was a trading day
        ("2027-01-15", "2027-01-18 15:00", False),  # a holiday Monday
        ("2027-01-15", "2027-01-19 05:00", True),
        ("2026-12-31", "2027-01-03 15:00", False),  # over New Year
    ],
)
def test_ac39_prices_are_old_once_another_trading_day_starts_in_new_york(price_date, now, stale):
    assert is_stale(price_date, datetime.fromisoformat(now).replace(tzinfo=UTC)) == stale


@pytest.mark.parametrize(
    ("year", "days"),
    [
        (2024, "01-01 01-15 02-19 03-29 05-27 06-19 07-04 09-02 11-28 12-25"),
        (2026, "01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25"),
        # Holidays on a Saturday move to Friday, and those on a Sunday to Monday...
        (2027, "01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24"),
        # ...except New Year's Day, which has no day off instead of a Saturday.
        (2022, "01-17 02-21 04-15 05-30 06-20 07-04 09-05 11-24 12-26"),
    ],
)
def test_ac39_the_exchange_has_these_holidays(year, days):
    assert sorted(f"{day:%m-%d}" for day in holidays(year)) == days.split()
    assert {day.year for day in holidays(year)} == {year}


def test_ac39_the_answer_says_whether_the_prices_are_old(compare):
    save_scores(SCORES, price_date="2013-06-19")
    assert compare("AAA,BBB").json()["stale"] is True
    with connect() as conn:
        conn.execute("UPDATE score_runs SET price_date = '2999-01-01'")
    assert compare("AAA,BBB").json()["stale"] is False
