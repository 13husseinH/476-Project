"""Booking requests, owner decisions, expiry, and the no-overlap rules (code and DB)."""

import re
import sqlite3
from datetime import timedelta

import pytest

from driveshare.timeutil import now_string, to_utc_string, today_utc, utc_now

DAY = timedelta(days=1)
START = today_utc() + timedelta(days=10)
END = START + timedelta(days=3)


def _csrf(client):
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get("/account").get_data(as_text=True)).group(1)


def _car(db, owner="ava.owner@example.com"):
    return db.execute(
        "SELECT cars.* FROM cars JOIN users u ON u.id = owner_id WHERE u.email = ? ORDER BY cars.id", (owner,)
    ).fetchone()


def _request(client, car_id, start=START, end=END):
    return client.post(
        f"/cars/{car_id}/book",
        data={"start_date": start.isoformat(), "end_date": end.isoformat(), "csrf_token": _csrf(client)},
    )


def _bookings(db, car_id):
    return db.execute("SELECT * FROM bookings WHERE car_id = ? ORDER BY id", (car_id,)).fetchall()


def _switch_user(client, login, email):
    """Log out (with the CSRF token) and log in as someone else on the same client."""
    client.post("/logout", data={"csrf_token": _csrf(client)})
    login(email=email)


# ---- requesting ----------------------------------------------------------------------


def test_request_creates_pending_booking_with_total(client, login, db):
    car = _car(db)
    login()
    res = _request(client, car["id"])
    assert res.headers["Location"].endswith("/bookings")
    [b] = _bookings(db, car["id"])
    assert b["status"] == "pending"
    assert b["total_cents"] == 3 * car["daily_price_cents"]
    assert b["expires_at"] > now_string()


def test_cant_book_own_car(client, login, db):
    car = _car(db)
    login(email="ava.owner@example.com")
    _request(client, car["id"])
    assert _bookings(db, car["id"]) == []


def test_dates_must_be_inside_availability(client, login, db):
    car = _car(db)
    login()
    far = today_utc() + timedelta(days=200)  # demo availability only runs 90 days
    _request(client, car["id"], far, far + DAY)
    assert _bookings(db, car["id"]) == []


def test_past_and_backwards_dates_rejected(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"], today_utc() - DAY, today_utc() + DAY)
    _request(client, car["id"], END, START)
    assert _bookings(db, car["id"]) == []


# ---- overlap rules ---------------------------------------------------------------------


def test_overlapping_request_is_rejected(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"])
    _switch_user(client, login, "sam.renter@example.com")
    res = _request(client, car["id"], START + DAY, END + DAY)  # overlaps by 2 days
    assert len(_bookings(db, car["id"])) == 1
    assert "already has those dates" in client.get(res.headers["Location"]).get_data(as_text=True)


def test_back_to_back_bookings_are_fine(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"])
    _request(client, car["id"], END, END + DAY)  # starts the day the first one ends
    assert len(_bookings(db, car["id"])) == 2


def test_database_trigger_blocks_overlap_even_without_the_app(db):
    car = _car(db)
    renter = db.execute("SELECT id FROM users WHERE email = 'jordan.renter@example.com'").fetchone()["id"]
    stamp = now_string()

    def insert():
        db.execute(
            "INSERT INTO bookings (car_id, renter_id, start_date, end_date, total_cents, status, created_at, expires_at)"
            " VALUES (?, ?, ?, ?, 100, 'confirmed', ?, ?)",
            (car["id"], renter, START.isoformat(), END.isoformat(), stamp, stamp),
        )

    insert()
    with pytest.raises(sqlite3.IntegrityError, match="already booked"):
        insert()


def test_trigger_also_guards_updates(db):
    # reactivating a declined booking on top of a confirmed one must fail too
    car = _car(db)
    renter = db.execute("SELECT id FROM users WHERE email = 'jordan.renter@example.com'").fetchone()["id"]
    stamp = now_string()
    sql = (
        "INSERT INTO bookings (car_id, renter_id, start_date, end_date, total_cents, status, created_at, expires_at)"
        " VALUES (?, ?, ?, ?, 100, ?, ?, ?)"
    )
    db.execute(sql, (car["id"], renter, START.isoformat(), END.isoformat(), "declined", stamp, stamp))
    db.execute(sql, (car["id"], renter, START.isoformat(), END.isoformat(), "confirmed", stamp, stamp))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE bookings SET status = 'confirmed' WHERE status = 'declined'")


# ---- owner decisions -----------------------------------------------------------------------


def test_owner_confirms(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"])
    [b] = _bookings(db, car["id"])

    _switch_user(client, login, "ava.owner@example.com")
    assert "Jordan Rivera" in client.get("/bookings").get_data(as_text=True)
    client.post(f"/bookings/{b['id']}/confirm", data={"csrf_token": _csrf(client)})
    assert _bookings(db, car["id"])[0]["status"] == "confirmed"


def test_decline_frees_the_dates(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"])
    [b] = _bookings(db, car["id"])

    _switch_user(client, login, "ava.owner@example.com")
    client.post(f"/bookings/{b['id']}/decline", data={"csrf_token": _csrf(client)})
    _switch_user(client, login, "sam.renter@example.com")
    _request(client, car["id"])
    assert [x["status"] for x in _bookings(db, car["id"])] == ["declined", "pending"]


def test_only_the_owner_can_decide(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"])
    [b] = _bookings(db, car["id"])
    # the renter can't confirm their own request, and neither can another owner
    assert client.post(f"/bookings/{b['id']}/confirm", data={"csrf_token": _csrf(client)}).status_code == 403
    _switch_user(client, login, "marcus.owner@example.com")
    assert client.post(f"/bookings/{b['id']}/confirm", data={"csrf_token": _csrf(client)}).status_code == 403


# ---- expiry ------------------------------------------------------------------------------


def test_unanswered_request_expires_and_frees_dates(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"])
    # pretend the owner sat on it for more than 24 hours
    db.execute("UPDATE bookings SET expires_at = ?", (to_utc_string(utc_now() - DAY),))
    db.commit()

    client.get("/")  # any request runs the expiry sweep
    assert _bookings(db, car["id"])[0]["status"] == "expired"

    _switch_user(client, login, "sam.renter@example.com")
    _request(client, car["id"])
    assert _bookings(db, car["id"])[-1]["status"] == "pending"


def test_expired_request_cant_be_confirmed(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"])
    [b] = _bookings(db, car["id"])
    db.execute("UPDATE bookings SET expires_at = ?", (to_utc_string(utc_now() - DAY),))
    db.commit()

    _switch_user(client, login, "ava.owner@example.com")
    client.post(f"/bookings/{b['id']}/confirm", data={"csrf_token": _csrf(client)})
    assert _bookings(db, car["id"])[0]["status"] == "expired"


# ---- search ----------------------------------------------------------------------------------


def test_search_hides_cars_booked_for_those_dates(client, login, db):
    car = _car(db)
    login()
    _request(client, car["id"])
    res = client.get("/api/search", query_string={"start": START.isoformat(), "end": END.isoformat()})
    ids = [r["id"] for r in res.get_json()["results"]]
    assert car["id"] not in ids and len(ids) == 6
