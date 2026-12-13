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
    returns = filled.get("/api/factors/BMdec").json()["returns"]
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
