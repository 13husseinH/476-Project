"""Car listings: the Builder on its own, then listing and editing through the pages."""

import re
from datetime import timedelta

from driveshare.patterns.builder import FormListingBuilder, ListingDirector, SeedListingBuilder
from driveshare.timeutil import today_utc

TOMORROW = today_utc() + timedelta(days=1)


def _form(**overrides):
    """A valid "list a car" form, with the extras left blank."""
    data = {
        "model": "Mazda 3",
        "year": "2020",
        "mileage": "30000",
        "vehicle_type": "sedan",
        "pickup_location": "Dearborn, MI",
        "daily_price": "41.50",
        "available_from": TOMORROW.isoformat(),
        "available_until": (TOMORROW + timedelta(days=10)).isoformat(),
    }
    data.update(overrides)
    return data


def _build(form):
    builder = FormListingBuilder(owner_id=1, form=form)
    ListingDirector().construct(builder)
    return builder


def _csrf(client, path):
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get(path).get_data(as_text=True)).group(1)


# ---- the Builder ------------------------------------------------------------------


def test_director_builds_a_full_listing():
    builder = _build(_form(color="Blue", seats="5", description="Clean"))
    listing = builder.get_result()
    assert builder.errors == {}
    assert listing.daily_price_cents == 4150
    assert listing.availability == [(TOMORROW, TOMORROW + timedelta(days=10))]
    assert (listing.color, listing.seats, listing.description) == ("Blue", 5, "Clean")


def test_extras_are_optional():
    listing = _build(_form()).get_result()
    assert listing.color is None and listing.seats is None and listing.description is None


def test_builder_collects_all_the_errors():
    builder = _build(_form(model="", year="1800", daily_price="-5", vehicle_type="boat", seats="40"))
    assert set(builder.errors) == {"model", "year", "daily_price", "vehicle_type", "seats"}


def test_availability_end_has_to_be_after_start():
    builder = _build(_form(available_until=TOMORROW.isoformat()))
    assert "availability" in builder.errors


def test_seed_builder_uses_the_same_director():
    spec = {"model": "Kia Soul", "year": 2020, "mileage": 1, "type": "suv", "location": "Detroit, MI", "price_cents": 3000}
    builder = SeedListingBuilder(owner_id=1, spec=spec)
    ListingDirector().construct(builder)
    listing = builder.get_result()
    assert listing.model == "Kia Soul" and listing.color is None
    assert listing.availability[0][0] == today_utc()


# ---- pages -----------------------------------------------------------------------


def test_list_a_car(client, login, db):
    login(email="ava.owner@example.com")
    token = _csrf(client, "/cars/new")
    res = client.post("/cars/new", data={**_form(color="Blue"), "csrf_token": token})
    assert res.status_code == 302

    car = db.execute("SELECT * FROM cars WHERE model = 'Mazda 3'").fetchone()
    assert car["daily_price_cents"] == 4150 and car["color"] == "Blue"
    windows = db.execute("SELECT * FROM car_availability WHERE car_id = ?", (car["id"],)).fetchall()
    assert len(windows) == 1
    assert "Mazda 3" in client.get(res.headers["Location"]).get_data(as_text=True)


def test_list_a_car_needs_login(client):
    assert client.get("/cars/new").status_code == 302


def test_bad_form_shows_errors(client, login):
    login(email="ava.owner@example.com")
    token = _csrf(client, "/cars/new")
    res = client.post("/cars/new", data={**_form(daily_price="free"), "csrf_token": token})
    assert "Enter a daily price" in res.get_data(as_text=True)


def _first_car(db, email):
    return db.execute(
        "SELECT cars.* FROM cars JOIN users ON users.id = owner_id WHERE email = ? ORDER BY cars.id", (email,)
    ).fetchone()


def test_owner_updates_price(client, login, db):
    car = _first_car(db, "ava.owner@example.com")
    login(email="ava.owner@example.com")
    token = _csrf(client, f"/cars/{car['id']}/edit")
    client.post(f"/cars/{car['id']}/price", data={"daily_price": "39.99", "csrf_token": token})
    assert db.execute("SELECT daily_price_cents FROM cars WHERE id = ?", (car["id"],)).fetchone()[0] == 3999


def test_owner_adds_and_removes_availability(client, login, db):
    car = _first_car(db, "ava.owner@example.com")
    login(email="ava.owner@example.com")
    token = _csrf(client, f"/cars/{car['id']}/edit")
    start = today_utc() + timedelta(days=200)
    client.post(
        f"/cars/{car['id']}/availability",
        data={"start_date": start.isoformat(), "end_date": (start + timedelta(days=5)).isoformat(), "csrf_token": token},
    )
    row = db.execute("SELECT id FROM car_availability WHERE start_date = ?", (start.isoformat(),)).fetchone()
    assert row is not None

    client.post(f"/cars/{car['id']}/availability/{row['id']}/delete", data={"csrf_token": token})
    assert db.execute("SELECT 1 FROM car_availability WHERE id = ?", (row["id"],)).fetchone() is None


def test_other_users_cant_edit(client, login, db):
    car = _first_car(db, "ava.owner@example.com")
    login(email="marcus.owner@example.com")
    assert client.get(f"/cars/{car['id']}/edit").status_code == 403


def test_car_page_is_public(client, db):
    car = _first_car(db, "priya.owner@example.com")
    html = client.get(f"/cars/{car['id']}").get_data(as_text=True)
    assert car["model"] in html and "Available" in html
    assert client.get("/cars/99999").status_code == 404
