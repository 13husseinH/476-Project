"""The demo data loads and is usable (the presentation depends on it)."""

from werkzeug.security import check_password_hash

from driveshare import seed


def test_seed_counts(db):
    users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    cars = db.execute("SELECT COUNT(*) FROM cars").fetchone()[0]
    assert users == len(seed.OWNERS) + len(seed.RENTERS)
    assert cars == len(seed.CARS)


def test_every_owner_has_a_car_and_renters_have_none(db):
    for _, email, _ in seed.OWNERS:
        n = db.execute(
            "SELECT COUNT(*) FROM cars JOIN users ON users.id = cars.owner_id WHERE users.email = ?",
            (email,),
        ).fetchone()[0]
        assert n > 0, email
    for _, email, _ in seed.RENTERS:
        n = db.execute(
            "SELECT COUNT(*) FROM cars JOIN users ON users.id = cars.owner_id WHERE users.email = ?",
            (email,),
        ).fetchone()[0]
        assert n == 0, email


def test_demo_password_works(db):
    row = db.execute("SELECT password_hash FROM users LIMIT 1").fetchone()
    assert check_password_hash(row["password_hash"], seed.DEMO_PASSWORD)


def test_reset_without_seed_leaves_tables_empty(make_app):
    app = make_app(seed=False)
    with app.app_context():
        from driveshare.db import get_db

        assert get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


# ---- full demo data (what `reset-db` and the first run load) ------------------------------


def _demo_app(tmp_path):
    from driveshare import create_app
    from driveshare.db import reset_database

    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "demo.db")})
    with app.app_context():
        reset_database(seed=True, activity=True)
    return app


def test_demo_activity_is_consistent(tmp_path):
    app = _demo_app(tmp_path)
    with app.app_context():
        from driveshare.db import get_db

        db = get_db()
        # payments only move money around, they never create or destroy it
        total = db.execute("SELECT SUM(balance_cents) FROM users").fetchone()[0]
        assert total == sum(b for _, _, b in seed.OWNERS + seed.RENTERS)
        # every paid booking is a confirmed one
        assert db.execute(
            "SELECT COUNT(*) FROM payments p JOIN bookings b ON b.id = p.booking_id WHERE b.status != 'confirmed'"
        ).fetchone()[0] == 0
        statuses = {r[0] for r in db.execute("SELECT DISTINCT status FROM bookings")}
        assert statuses == {"confirmed", "pending"}


def test_every_page_loads_for_every_demo_user(tmp_path):
    # smoke test with real-looking data: catches template errors the empty-DB tests can't
    app = _demo_app(tmp_path)
    pages = ["/", "/search", "/cars/1", "/cars/mine", "/cars/1/edit", "/bookings", "/history",
             "/messages", "/watchlist", "/notifications", "/account"]
    for _, email, _ in seed.OWNERS + seed.RENTERS:
        client = app.test_client()
        client.post("/login", data={"email": email, "password": seed.DEMO_PASSWORD})
        for page in pages:
            status = client.get(page).status_code
            # /cars/1/edit is Ava's car, so everyone else should get a 403 there
            expected = 403 if page == "/cars/1/edit" and email != "ava.owner@example.com" else 200
            assert status == expected, (email, page, status)
