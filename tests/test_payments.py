"""Payments through the proxy: everything it refuses, and what a real payment changes."""

import re
from datetime import timedelta

import pytest

from driveshare.models import user as user_model
from driveshare.patterns.proxy import PaymentError, PaymentProxy
from driveshare.timeutil import now_string, today_utc

RENTER = "jordan.renter@example.com"
OWNER = "ava.owner@example.com"


def _user(email):
    return user_model.get_by_email(email)


def _make_booking(db, status="confirmed", total=10_000, renter=RENTER):
    """Insert a booking on Ava's first car straight into the DB. Faster than clicking through request + confirm."""
    car_id = db.execute(
        "SELECT cars.id FROM cars JOIN users u ON u.id = owner_id WHERE u.email = ? ORDER BY cars.id", (OWNER,)
    ).fetchone()[0]
    start = today_utc() + timedelta(days=5)
    cur = db.execute(
        "INSERT INTO bookings (car_id, renter_id, start_date, end_date, total_cents, status, created_at, expires_at)"
        " VALUES (?, (SELECT id FROM users WHERE email = ?), ?, ?, ?, ?, ?, ?)",
        (car_id, renter, start.isoformat(), (start + timedelta(days=2)).isoformat(), total, status, now_string(), now_string()),
    )
    db.commit()
    return cur.lastrowid


def _balance(db, email):
    return db.execute("SELECT balance_cents FROM users WHERE email = ?", (email,)).fetchone()[0]


def test_successful_payment_moves_money_and_notifies_both(db):
    booking_id = _make_booking(db)
    renter_before, owner_before = _balance(db, RENTER), _balance(db, OWNER)

    assert PaymentProxy(_user(RENTER)).pay(booking_id) == 10_000

    assert _balance(db, RENTER) == renter_before - 10_000
    assert _balance(db, OWNER) == owner_before + 10_000
    assert db.execute("SELECT COUNT(*) FROM payments WHERE booking_id = ?", (booking_id,)).fetchone()[0] == 1
    messages = [r[0] for r in db.execute("SELECT message FROM notifications ORDER BY id")]
    assert any("You paid $100.00" in m for m in messages)
    assert any("Jordan Rivera paid you $100.00" in m for m in messages)


@pytest.mark.parametrize(
    "who, status, message",
    [
        (None, "confirmed", "Log in"),
        ("sam.renter@example.com", "confirmed", "not found"),  # someone else's booking
        (OWNER, "confirmed", "not found"),  # the owner can't pay their own booking
        (RENTER, "pending", "confirms"),
    ],
)
def test_proxy_refuses(db, who, status, message):
    booking_id = _make_booking(db, status=status)
    proxy = PaymentProxy(_user(who) if who else None)
    with pytest.raises(PaymentError, match=message):
        proxy.pay(booking_id)
    # refused before the real service was ever created
    assert proxy._real is None
    assert db.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 0


def test_cant_pay_twice(db):
    booking_id = _make_booking(db)
    PaymentProxy(_user(RENTER)).pay(booking_id)
    balance = _balance(db, RENTER)
    with pytest.raises(PaymentError, match="already paid"):
        PaymentProxy(_user(RENTER)).pay(booking_id)
    assert _balance(db, RENTER) == balance


def test_not_enough_balance(db):
    booking_id = _make_booking(db, total=10_000_000)  # $100k trip
    with pytest.raises(PaymentError, match="Not enough"):
        PaymentProxy(_user(RENTER)).pay(booking_id)


# ---- through the pages -------------------------------------------------------------------


def _csrf(html):
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def test_pay_button_flow(client, login, db):
    booking_id = _make_booking(db)
    login()
    page = client.get("/bookings").get_data(as_text=True)
    assert "Pay $100.00" in page

    res = client.post(f"/bookings/{booking_id}/pay", data={"csrf_token": _csrf(page)})
    assert res.status_code == 302
    page = client.get("/bookings").get_data(as_text=True)
    assert "Paid $100.00" in page  # the flash message
    assert "Pay $100.00" not in page

    assert "You paid $100.00" in client.get("/notifications").get_data(as_text=True)


def test_notifications_get_marked_read(client, login, db):
    booking_id = _make_booking(db)
    login()
    client.post(f"/bookings/{booking_id}/pay", data={"csrf_token": _csrf(client.get("/bookings").get_data(as_text=True))})
    assert db.execute("SELECT COUNT(*) FROM notifications WHERE read_at IS NULL").fetchone()[0] == 2
    client.get("/notifications")
    # only Jordan's got read. Ava hasn't looked at hers yet.
    assert db.execute("SELECT COUNT(*) FROM notifications WHERE read_at IS NULL").fetchone()[0] == 1
