"""Search API filters, plus the search page itself."""

from datetime import timedelta

from driveshare.timeutil import today_utc


def _titles(client, **params):
    res = client.get("/api/search", query_string=params)
    assert res.status_code == 200
    return [r["title"] for r in res.get_json()["results"]]


def test_no_filters_returns_everything(client):
    assert len(_titles(client)) == 7


def test_location_is_a_partial_case_insensitive_match(client):
    titles = _titles(client, location="ann arbor")
    assert sorted(titles) == ["2022 Ford Mustang", "2023 Tesla Model 3"]


def test_type_and_max_price(client):
    assert _titles(client, type="sedan", max_price="50") == ["2019 Chevrolet Malibu", "2021 Toyota Camry"]


def test_dates_need_availability_covering_the_whole_trip(client, db):
    soon = today_utc() + timedelta(days=5)
    assert len(_titles(client, start=soon.isoformat(), end=(soon + timedelta(days=3)).isoformat())) == 7

    # demo availability runs 90 days out, so a trip ending past that matches nothing
    far = today_utc() + timedelta(days=85)
    assert _titles(client, start=far.isoformat(), end=(far + timedelta(days=10)).isoformat()) == []


def test_bad_dates_get_a_json_error(client):
    tomorrow = today_utc() + timedelta(days=1)
    for params in (
        {"start": tomorrow.isoformat()},
        {"start": tomorrow.isoformat(), "end": tomorrow.isoformat()},
        {"start": "2001-01-01", "end": "2001-01-05"},
    ):
        res = client.get("/api/search", query_string=params)
        assert res.status_code == 400
        assert res.get_json()["error"]


def test_bad_filters_get_a_json_error(client):
    assert client.get("/api/search?type=boat").status_code == 400
    assert client.get("/api/search?max_price=cheap").status_code == 400


def test_result_links_carry_the_dates(client):
    tomorrow = today_utc() + timedelta(days=1)
    end = tomorrow + timedelta(days=2)
    res = client.get("/api/search", query_string={"start": tomorrow.isoformat(), "end": end.isoformat()})
    assert f"start={tomorrow.isoformat()}" in res.get_json()["results"][0]["url"]


def test_search_page_loads_the_mediator_scripts(client):
    res = client.get("/search")
    html = res.get_data(as_text=True)
    assert res.status_code == 200
    assert "search_page_mediator.js" in html and 'id="results"' in html
    assert "Set-Cookie" not in res.headers  # public page, so no session
