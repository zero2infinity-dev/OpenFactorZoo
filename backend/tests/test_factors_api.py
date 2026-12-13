from app import refresh


def test_ac7_list_is_empty_before_the_first_refresh(client):
    r = client.get("/api/factors")
    assert r.status_code == 200
    assert r.json() == {"data_through": None, "refreshed_at": None, "factors": []}


def test_ac6_list_has_every_factor_in_the_default_order(client, source):
    refresh.main()
    body = client.get("/api/factors").json()
    assert body["data_through"] == "2010-12"
    assert body["refreshed_at"].endswith("+00:00")
    factors = body["factors"]
    assert len(factors) == 50
    assert set(factors[0]) == {
        "slug",
        "name",
        "group",
        "pub_year",
        "before_avg",
        "after_avg",
        "kept",
        "verdict",
        "reliability",
    }
    rank = ["alive", "weakened", "unclear", "dead"]
    order = [(rank.index(f["verdict"]), -f["kept"]) for f in factors]
    assert order == sorted(order)
    assert {f["verdict"] for f in factors} == set(rank)
