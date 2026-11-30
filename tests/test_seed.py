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
