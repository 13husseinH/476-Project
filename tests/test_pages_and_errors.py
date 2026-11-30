"""Home page, sessions, and the friendly error handling."""


def test_home_lists_seeded_cars(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"Tesla Model 3" in res.data
    assert b"$89.00" in res.data  # money filter, cents -> dollars


def test_home_shows_all_three_team_members(client):
    html = client.get("/").get_data(as_text=True)
    for name in ("Hussein", "Mohammad Hider Ahmad", "Mohamed Alhmood"):
        assert name in html


def test_anonymous_visitors_get_no_session_cookie(client):
    # public pages shouldn't set any cookie, otherwise every bot gets a session
    res = client.get("/")
    assert "Set-Cookie" not in res.headers


def test_404_is_a_friendly_page(client):
    res = client.get("/no-such-page")
    assert res.status_code == 404
    assert b"find that page" in res.data  # apostrophe gets HTML-escaped, so skip it
    assert b"Back to home" in res.data


def test_api_404_returns_json(client):
    res = client.get("/api/no-such-thing")
    assert res.status_code == 404
    assert res.is_json
    assert res.get_json()["status"] == 404


def test_unexpected_error_shows_friendly_500(make_app):
    app = make_app()

    # throwaway route that always crashes, to see what the user gets
    @app.route("/boom")
    def boom():
        raise RuntimeError("kaboom")

    res = app.test_client().get("/boom")
    assert res.status_code == 500
    assert b"Something went wrong on our end" in res.data
    assert b"kaboom" not in res.data  # internals never leak to the user


def test_unexpected_api_error_returns_json(make_app):
    app = make_app()

    # same idea, but on an /api/ path so we should get JSON back
    @app.route("/api/boom")
    def api_boom():
        raise RuntimeError("kaboom")

    res = app.test_client().get("/api/boom")
    assert res.status_code == 500
    assert res.get_json()["status"] == 500
