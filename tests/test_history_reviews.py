"""Rental history and two-way reviews."""

import re
from datetime import timedelta

from driveshare.timeutil import now_string, today_utc


def _csrf(client):
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get("/account").get_data(as_text=True)).group(1)


def _trip(db, days_ago_ended=2, status="confirmed"):
    """Jordan's trip in Ava's first car. Ended a couple of days ago unless told otherwise."""
    car_id = db.execute(
        "SELECT cars.id FROM cars JOIN users u ON u.id = owner_id WHERE u.email = 'ava.owner@example.com' ORDER BY cars.id"
    ).fetchone()[0]
    end = today_utc() - timedelta(days=days_ago_ended)
    cur = db.execute(
        "INSERT INTO bookings (car_id, renter_id, start_date, end_date, total_cents, status, created_at, expires_at)"
        " VALUES (?, (SELECT id FROM users WHERE email = 'jordan.renter@example.com'), ?, ?, 9000, ?, ?, ?)",
        (car_id, (end - timedelta(days=2)).isoformat(), end.isoformat(), status, now_string(), now_string()),
    )
    db.commit()
    return cur.lastrowid, car_id


def _review(client, booking_id, rating="5", comment="Great!"):
    return client.post(
        f"/bookings/{booking_id}/review", data={"rating": rating, "comment": comment, "csrf_token": _csrf(client)}
    )


def _switch(client, login, email):
    client.post("/logout", data={"csrf_token": _csrf(client)})
    login(email=email)


def test_history_shows_finished_trips_on_both_sides(client, login, db):
    _trip(db)
    login()
    assert "Ava Thompson" in client.get("/history").get_data(as_text=True)
    _switch(client, login, "ava.owner@example.com")
    assert "Jordan Rivera" in client.get("/history").get_data(as_text=True)


def test_upcoming_trips_arent_history_yet(client, login, db):
    _trip(db, days_ago_ended=-5)  # ends 5 days from now
    login()
    assert "No finished trips yet" in client.get("/history").get_data(as_text=True)


def test_two_way_reviews(client, login, db):
    booking_id, car_id = _trip(db)
    login()
    _review(client, booking_id, "5", "Smooth pickup, clean car.")
    _switch(client, login, "ava.owner@example.com")
    _review(client, booking_id, "4", "Returned on time.")

    rows = db.execute("SELECT rating FROM reviews WHERE booking_id = ? ORDER BY id", (booking_id,)).fetchall()
    assert [r["rating"] for r in rows] == [5, 4]

    # the renter's review shows on the car page. The owner's review of the renter doesn't.
    car_page = client.get(f"/cars/{car_id}").get_data(as_text=True)
    assert "Smooth pickup" in car_page and "Returned on time" not in car_page

    _switch(client, login, "jordan.renter@example.com")
    account = client.get("/account").get_data(as_text=True)
    assert "Returned on time" in account and "4.0" in account


def test_cant_review_twice(client, login, db):
    booking_id, _ = _trip(db)
    login()
    _review(client, booking_id)
    _review(client, booking_id, "1", "changed my mind")
    assert db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 1


def test_cant_review_before_trip_ends(client, login, db):
    booking_id, _ = _trip(db, days_ago_ended=-3)
    login()
    assert _review(client, booking_id).status_code == 400


def test_cant_review_a_declined_booking(client, login, db):
    booking_id, _ = _trip(db, status="declined")
    login()
    assert _review(client, booking_id).status_code == 400


def test_strangers_cant_review(client, login, db):
    booking_id, _ = _trip(db)
    login(email="sam.renter@example.com")
    assert _review(client, booking_id).status_code == 403


def test_rating_has_to_be_1_to_5(client, login, db):
    booking_id, _ = _trip(db)
    login()
    assert "Pick a rating" in _review(client, booking_id, rating="9").get_data(as_text=True)
    assert db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0


def test_review_notifies_the_other_person(client, login, db):
    booking_id, _ = _trip(db)
    login()
    _review(client, booking_id, "5")
    ava = db.execute("SELECT id FROM users WHERE email = 'ava.owner@example.com'").fetchone()["id"]
    notes = [r[0] for r in db.execute("SELECT message FROM notifications WHERE user_id = ?", (ava,))]
    assert any("5-star review" in n for n in notes)
