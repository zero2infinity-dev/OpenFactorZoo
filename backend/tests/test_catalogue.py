from app.catalogue import load_catalogue


def test_ac1_fifty_unique_factors_each_with_name_group_and_summary():
    factors = load_catalogue()
    assert len(factors) == 50
    assert len({f["slug"] for f in factors}) == 50
    for f in factors:
        assert set(f) == {"slug", "name", "group_name", "summary", "caveat"}, f
        assert f["slug"] and f["name"] and f["group_name"], f
        assert f["summary"].endswith(".") and '"' not in f["summary"], f  # no text cut short
