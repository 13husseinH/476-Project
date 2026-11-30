"""Messaging between owners and renters, and the booking notifications."""

import re
from datetime import timedelta

from driveshare.timeutil import to_utc_string, today_utc, utc_now


def _csrf(client):
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get("/account").get_data(as_text=True)).group(1)


def _ids(db):
    row = db.execute(
        "SELECT cars.id AS car_id, cars.owner_id FROM cars JOIN users u ON u.id = owner_id"
        " WHERE u.email = 'ava.owner@example.com' ORDER BY cars.id"
    ).fetchone()
    jordan = db.execute("SELECT id FROM users WHERE email = 'jordan.renter@example.com'").fetchone()["id"]
    return row["car_id"], row["owner_id"], jordan


def _switch(client, login, email):
    client.post("/logout", data={"csrf_token": _csrf(client)})
    login(email=email)


def _notes(db, user_id):
    return [r["message"] for r in db.execute("SELECT message FROM notifications WHERE user_id = ? ORDER BY id", (user_id,))]


# ---- messaging ------------------------------------------------------------------------------


def test_renter_messages_owner_before_booking(client, login, db):
    car_id, owner_id, _ = _ids(db)
    login()
    client.post(f"/messages/{car_id}/{owner_id}", data={"body": "Is the Camry free next weekend?", "csrf_token": _csrf(client)})

    _switch(client, login, "ava.owner@example.com")
    inbox = client.get("/messages").get_data(as_text=True)
    assert "Jordan Rivera" in inbox and "Is the Camry free" in inbox
    assert any("New message from Jordan Rivera" in n for n in _notes(db, owner_id))


def test_owner_replies_in_the_same_thread(client, login, db):
    car_id, owner_id, jordan = _ids(db)
    login()
    client.post(f"/messages/{car_id}/{owner_id}", data={"body": "Hi!", "csrf_token": _csrf(client)})
    _switch(client, login, "ava.owner@example.com")
    client.post(f"/messages/{car_id}/{jordan}", data={"body": "Yep, it's free.", "csrf_token": _csrf(client)})

    _switch(client, login, "jordan.renter@example.com")
    thread = client.get(f"/messages/{car_id}/{owner_id}").get_data(as_text=True)
    assert thread.index("Hi!") < thread.index("free.")  # oldest first


def test_two_renters_cant_message_about_someone_elses_car(client, login, db):
    car_id, _, _ = _ids(db)
    sam = db.execute("SELECT id FROM users WHERE email = 'sam.renter@example.com'").fetchone()["id"]
    login()
    assert client.get(f"/messages/{car_id}/{sam}").status_code == 403


def test_other_people_dont_see_the_thread(client, login, db):
    car_id, owner_id, _ = _ids(db)
    login()
    client.post(f"/messages/{car_id}/{owner_id}", data={"body": "secret plans", "csrf_token": _csrf(client)})
    _switch(client, login, "sam.renter@example.com")
    # same URL, but from Sam's side it's his own (empty) thread with Ava
    assert "secret plans" not in client.get(f"/messages/{car_id}/{owner_id}").get_data(as_text=True)


def test_empty_message_is_rejected(client, login, db):
    car_id, owner_id, _ = _ids(db)
    login()
    client.post(f"/messages/{car_id}/{owner_id}", data={"body": "   ", "csrf_token": _csrf(client)})
    assert db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 0


# ---- booking notifications ---------------------------------------------------------------------


def _request(client, car_id):
    start = today_utc() + timedelta(days=10)
    client.post(
        f"/cars/{car_id}/book",
        data={"start_date": start.isoformat(), "end_date": (start + timedelta(days=2)).isoformat(), "csrf_token": _csrf(client)},
    )
    return start


def test_request_confirm_decline_notifications(client, login, db):
    car_id, owner_id, jordan = _ids(db)
    login()
    _request(client, car_id)
    assert any("Jordan Rivera wants to book" in n for n in _notes(db, owner_id))

    booking_id = db.execute("SELECT id FROM bookings").fetchone()["id"]
    _switch(client, login, "ava.owner@example.com")
    client.post(f"/bookings/{booking_id}/confirm", data={"csrf_token": _csrf(client)})
    assert any("was confirmed" in n for n in _notes(db, jordan))


def test_decline_notification(client, login, db):
    car_id, _, jordan = _ids(db)
    login()
    _request(client, car_id)
    booking_id = db.execute("SELECT id FROM bookings").fetchone()["id"]
    _switch(client, login, "ava.owner@example.com")
    client.post(f"/bookings/{booking_id}/decline", data={"csrf_token": _csrf(client)})
    assert any("was declined" in n for n in _notes(db, jordan))


def test_expiry_notification(client, login, db):
    car_id, _, jordan = _ids(db)
    login()
    _request(client, car_id)
    db.execute("UPDATE bookings SET expires_at = ?", (to_utc_string(utc_now() - timedelta(minutes=1)),))
    db.commit()
    client.get("/")
    assert any("expired" in n for n in _notes(db, jordan))


def test_unread_badge_in_nav(client, login, db):
    car_id, _, _ = _ids(db)
    login()
    _request(client, car_id)
    _switch(client, login, "ava.owner@example.com")
    assert '<span class="badge">1</span>' in client.get("/").get_data(as_text=True)
    client.get("/notifications")
    assert 'class="badge"' not in client.get("/").get_data(as_text=True)
