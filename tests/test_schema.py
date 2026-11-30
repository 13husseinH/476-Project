"""The schema should catch bad data even if app code slips up."""

import sqlite3

import pytest

from driveshare.timeutil import now_string


# raw insert that skips the app code, so we're testing the DB constraints themselves
def _insert_user(db, email="new@example.com", created_at=None, balance=0):
    db.execute(
        "INSERT INTO users (full_name, email, password_hash, balance_cents, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        ("Test User", email, "x", balance, created_at or now_string()),
    )


def test_local_time_strings_are_rejected(db):
    # no trailing Z means someone stored local time, which the DB should refuse
    with pytest.raises(sqlite3.IntegrityError):
        _insert_user(db, created_at="2026-11-30 16:00:00")


def test_negative_balance_is_rejected(db):
    with pytest.raises(sqlite3.IntegrityError):
        _insert_user(db, balance=-1)


def test_email_is_unique_ignoring_case(db):
    with pytest.raises(sqlite3.IntegrityError):
        _insert_user(db, email="AVA.OWNER@example.com")  # seeded as lowercase


def test_foreign_keys_are_enforced(db):
    stamp = now_string()
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO cars (owner_id, model, year, mileage, vehicle_type, pickup_location,"
            " daily_price_cents, created_at, updated_at) VALUES (9999, 'Ghost', 2020, 1, 'sedan',"
            " 'Nowhere', 1000, ?, ?)",
            (stamp, stamp),
        )


def test_deleting_owner_removes_their_cars(db):
    owner_id = db.execute("SELECT id FROM users WHERE email = 'ava.owner@example.com'").fetchone()["id"]
    db.execute("DELETE FROM users WHERE id = ?", (owner_id,))
    left = db.execute("SELECT COUNT(*) FROM cars WHERE owner_id = ?", (owner_id,)).fetchone()[0]
    assert left == 0
