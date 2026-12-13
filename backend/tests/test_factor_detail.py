import pytest

from app import refresh


@pytest.fixture
def filled(client, source):
    refresh.main()
    return client


@pytest.mark.parametrize("slug", ["Nope", "bmdec", "BMdec' OR '1'='1"])
def test_ac10_unknown_factor_is_not_found(filled, slug):
    assert filled.get(f"/api/factors/{slug}").status_code == 404


def test_ac10_no_factor_is_found_before_the_first_refresh(client):
    assert client.get("/api/factors/BMdec").status_code == 404


def test_ac11_returns_are_the_months_the_verdict_uses(filled):
    f = filled.get("/api/factors/BMdec").json()
    assert f["rebuild"] is None
    returns = f["returns"]
    assert list(returns) == ["ready_made"]
    months = returns["ready_made"]
    # The sample starts in 1990. Earlier months hold 99% returns that would swamp the chart.
    assert len(months) == 21 * 12
    assert months[0]["month"] == "1990-01"
    assert months[-1]["month"] == "2010-12"
    assert sum(m["ret_pct"] for m in months) == pytest.approx(132 * 1.0 + 120 * 0.9055)


def test_ac12_detail_has_both_averages_month_counts_likely_range_and_kept(filled):
    f = filled.get("/api/factors/BMdec").json()
    assert (f["before_avg"], f["after_avg"]) == (pytest.approx(1.0), pytest.approx(0.9055))
    assert (f["before_months"], f["after_months"]) == (132, 120)
    # Returns swing 0.5 either side of the average: standard deviation 0.5 x sqrt(120 / 119),
    # divided by sqrt(120), and doubled, is 0.09167.
    assert f["after_low"] == pytest.approx(0.9055 - 0.09167, abs=1e-5)
    assert f["after_high"] == pytest.approx(0.9055 + 0.09167, abs=1e-5)
    assert f["kept"] == pytest.approx(0.9055)


def test_ac13_detail_has_the_paper_and_the_verdict_sentence(filled):
    f = filled.get("/api/factors/BMdec").json()
    assert (f["name"], f["group"]) == ("Book value vs price", "Value")
    assert f["summary"].startswith("Buys companies")
    assert (f["authors"], f["pub_year"]) == ("Author 0", 2000)
    assert f["journal"] == "Journal of Finance"
    assert f["verdict"] == "alive"
    assert "2000" in f["verdict_sentence"]
    assert "1.00%" in f["verdict_sentence"]
    assert "0.91%" in f["verdict_sentence"]


def test_ac15_detail_has_the_reliability_note(filled):
    f = filled.get("/api/factors/BMdec").json()
    assert f["reliability_note"].startswith("Medium reliability")
    assert "Not rebuilt yet" in f["reliability_note"]


def test_ac16_only_low_risk_factors_have_the_caveat(filled):
    caveat = (
        "The case for this factor is lower risk, not only higher returns. "
        "This verdict only tests returns."
    )
    for listed in filled.get("/api/factors").json()["factors"]:
        f = filled.get(f"/api/factors/{listed['slug']}").json()
        assert f["caveat"] == (caveat if f["group"] == "Low risk" else None), f["slug"]


def test_ac40_detail_has_the_last_15_years_and_the_warning(filled):
    faded = filled.get("/api/factors/IndMom").json()
    assert faded["verdict"] == "alive"
    assert faded["recent_avg"] == pytest.approx(0.30)
    assert "0.30% a month over the last 15 years" in faded["faded_warning"]

    steady = filled.get("/api/factors/MaxRet").json()
    assert steady["verdict"] == "alive"
    assert steady["recent_avg"] == pytest.approx(steady["after_avg"])
    assert steady["faded_warning"] is None

    too_new = filled.get("/api/factors/BMdec").json()
    assert too_new["recent_avg"] is None
    assert too_new["faded_warning"] is None


@pytest.mark.parametrize(
    ("slug", "corr", "gap", "grade"),
    [("Mom6m", 1, 0, "high"), ("Mom12m", 1, 0.25, "medium"), ("STreversal", -1, None, "low")],
)
def test_ac21_detail_has_our_rebuild_and_how_it_compares(filled, slug, corr, gap, grade):
    f = filled.get(f"/api/factors/{slug}").json()
    ours = f["returns"]["rebuild"]
    assert (ours[0]["month"], ours[-1]["month"], len(ours)) == ("2005-01", "2010-12", 72)
    assert f["rebuild"]["corr"] == pytest.approx(corr)
    if gap is not None:
        assert f["rebuild"]["our_avg"] - f["rebuild"]["their_avg"] == pytest.approx(gap)
    assert f["reliability"] == grade
    assert "Not rebuilt yet" not in f["reliability_note"]


def test_ac26_detail_has_the_share_of_companies_without_prices(filled):
    f = filled.get("/api/factors/Size").json()
    assert f["missing_pct"] == 45.4
    assert "no prices for 45% of" in f["reliability_note"]
    for slug in ("Mom12m", "BMdec"):  # needs only prices; not rebuilt
        f = filled.get(f"/api/factors/{slug}").json()
        assert f["missing_pct"] is None
        assert "no prices for" not in f["reliability_note"]
