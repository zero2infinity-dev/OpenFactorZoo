import pytest

from app.verdicts import (
    faded_warning,
    recent_average,
    reliability,
    reliability_note,
    score,
    sentence,
    verdict,
)


def months(first_year: int, last_year: int, values: tuple[float, float]) -> dict[str, float]:
    return {
        f"{y}-{m:02d}": values[m % 2]
        for y in range(first_year, last_year + 1)
        for m in range(1, 13)
    }


def test_ac2_before_runs_from_sample_start_to_december_of_the_paper_year():
    returns = months(1960, 1964, (99, 99)) | months(1965, 1993, (0.5, 1.5))
    returns |= months(1994, 2000, (0.2, 1.0))
    result = score(returns, sample_start_year=1965, pub_year=1993)
    assert result["before_months"] == 29 * 12
    assert result["before_avg"] == pytest.approx(1.0)
    assert result["after_months"] == 7 * 12
    assert result["after_avg"] == pytest.approx(0.6)


def test_ac2_months_either_side_of_each_boundary():
    returns = {"1964-12": 99, "1965-01": 1, "1993-12": 3, "1994-01": 4, "1994-02": 6}
    result = score(returns, sample_start_year=1965, pub_year=1993)
    assert (result["before_avg"], result["before_months"]) == (2, 2)
    assert (result["after_avg"], result["after_months"]) == (5, 2)


# With a "before" average of 1.00, "kept" and the "after" average are the same number.
@pytest.mark.parametrize(
    ("kept", "standard_errors", "expected"),
    [
        (0.2499, 5, "dead"),
        (0.25, 5, "weakened"),
        (0.4999, 5, "weakened"),
        (0.50, 2, "alive"),
        (0.50, 1.99, "unclear"),
        (-0.30, 5, "dead"),
    ],
)
def test_ac3_verdict_boundaries(kept, standard_errors, expected):
    after_se = abs(kept) / standard_errors
    assert verdict(kept, after_avg=kept, after_se=after_se) == expected


def test_ac3_kept_and_likely_range_are_worked_out_from_the_returns():
    # After: 1, 2, 3, 4, 5 averages 3 with standard deviation sqrt(2.5), so the standard error
    # is sqrt(2.5 / 5) = 0.7071 and two of them are 1.4142.
    returns = {"1999-01": 3, "1999-02": 5} | {f"2000-{m:02d}": m for m in range(1, 6)}
    result = score(returns, sample_start_year=1999, pub_year=1999)
    assert result["kept"] == pytest.approx(0.75)
    assert result["after_low"] == pytest.approx(3 - 1.41421356)
    assert result["after_high"] == pytest.approx(3 + 1.41421356)
    assert result["verdict"] == "alive"


@pytest.mark.parametrize(
    ("copy_quality", "correlation", "expected"),
    [
        ("2_fair", None, "low"),
        ("2_fair", 0.95, "low"),
        ("1_good", None, "medium"),
        ("1_good", 0.49, "low"),
        ("1_good", 0.50, "medium"),
        ("1_good", 0.79, "medium"),
        ("1_good", 0.80, "high"),
    ],
)
def test_ac14_reliability_grades(copy_quality, correlation, expected):
    assert reliability(copy_quality, correlation) == expected


@pytest.mark.parametrize(
    ("verdict_name", "after_avg", "expected"),
    [
        (
            "alive",
            0.591,
            "Still alive. It earned 0.93% a month up to the end of 1992, the year its paper came "
            "out, and 0.59% a month since. That is at least half of what it used to earn.",
        ),
        (
            "weakened",
            0.25,
            "Weakened. It earned 0.93% a month up to the end of 1992, the year its paper came "
            "out, and 0.25% a month since. More than half of the return has gone.",
        ),
        (
            "unclear",
            0.9,
            "Unclear. It earned 0.93% a month up to the end of 1992, the year its paper came "
            "out, and 0.90% a month since. That looks alive, but luck could explain it.",
        ),
        (
            "dead",
            0.03,
            "Dead. It earned 0.93% a month up to the end of 1992, the year its paper came out, "
            "and 0.03% a month since. Little or nothing is left.",
        ),
        (
            "dead",
            -0.07,
            "Dead. It earned 0.93% a month up to the end of 1992, the year its paper came out, "
            "but has lost 0.07% a month since. Little or nothing is left.",
        ),
    ],
)
def test_ac13_each_verdict_has_its_own_sentence(verdict_name, after_avg, expected):
    assert sentence(verdict_name, 1992, before_avg=0.93, after_avg=after_avg) == expected


@pytest.mark.parametrize(
    ("grade", "copy_quality", "correlation", "expected"),
    [
        ("medium", "1_good", None, ["Medium reliability", "good match", "Not rebuilt yet"]),
        ("low", "2_fair", None, ["Low reliability", "below good", "Not rebuilt yet"]),
        ("high", "1_good", 0.91, ["High reliability", "good match", "correlation of 0.91"]),
    ],
)
def test_ac15_note_explains_the_grade_costs_dates_and_rebuild(
    grade, copy_quality, correlation, expected
):
    note = reliability_note(grade, copy_quality, correlation)
    for words in [*expected, "before trading costs", "only the year the paper came out"]:
        assert words in note


def test_ac40_last_15_years_covers_the_latest_180_months():
    returns = months(1990, 2010, (9, 9)) | months(2011, 2025, (0.1, 0.5))
    assert recent_average(returns, pub_year=1992) == pytest.approx(0.3)


@pytest.mark.parametrize(
    ("latest", "pub_year", "shown"),
    [("2025-12", 2010, True), ("2025-12", 2011, False), ("2025-06", 2009, True)]
    + [("2025-06", 2010, False)],
)
def test_ac40_last_15_years_needs_a_paper_at_least_15_years_old(latest, pub_year, shown):
    returns = {m: r for m, r in months(1990, 2025, (1, 1)).items() if m <= latest}
    assert (recent_average(returns, pub_year) is not None) is shown


def test_ac40_warning_gives_both_averages():
    assert faded_warning("alive", before_avg=2.97, recent_avg=0.224) == (
        "This factor has faded. It averaged 0.22% a month over the last 15 years, against 2.97% "
        "before its paper. The verdict counts every year since the paper, so it doesn't show this."
    )


@pytest.mark.parametrize(
    ("verdict_name", "recent_avg", "warns"),
    [
        ("alive", 0.4999, True),
        ("alive", -0.1, True),
        ("alive", 0.5, False),
        ("alive", None, False),
        ("weakened", 0.1, False),
        ("unclear", 0.1, False),
        ("dead", 0.1, False),
    ],
)
def test_ac40_only_alive_factors_below_half_are_warned_about(verdict_name, recent_avg, warns):
    assert (faded_warning(verdict_name, 1.0, recent_avg) is not None) is warns
