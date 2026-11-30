"""SQL for booking requests: creating, confirming/declining, and expiring them."""

import sqlite3
from datetime import timedelta

from ..db import get_db
from ..timeutil import now_string, to_utc_string, today_utc, utc_now

# how long the owner has to answer before a request lapses and frees the dates
REQUEST_LIFETIME = timedelta(hours=24)

# bookings joined with what the pages need to show: car, owner, renter, and
# whether it's been paid (payment_id is NULL until it is)
_BOOKING_SELECT = (
    "SELECT b.*, c.model, c.year, c.owner_id, c.pickup_location,"
    " owner.full_name AS owner_name, renter.full_name AS renter_name, p.id AS payment_id"
    " FROM bookings b"
    " JOIN cars c ON c.id = b.car_id"
    " JOIN users owner ON owner.id = c.owner_id"
    " JOIN users renter ON renter.id = b.renter_id"
    " LEFT JOIN payments p ON p.booking_id = b.id"
)


class DatesTakenError(Exception):
    """The dates clash with another active booking. Either our own check or the DB trigger caught it."""


def expire_stale():
    """Flip pending requests that ran out of time to 'expired'. Returns the rows that changed.

    Runs at the start of every request instead of on a timer, so we don't need
    a background job. Anything stale gets cleaned up the moment anyone loads a page.
    """
    db = get_db()
    with db:
        return db.execute(
            "UPDATE bookings SET status = 'expired'"
            " WHERE status = 'pending' AND (expires_at <= ? OR start_date < ?)"
            " RETURNING id, car_id, renter_id",
            (now_string(), today_utc().isoformat()),
        ).fetchall()


def has_conflict(car_id, start, end):
    """True if an active booking on this car overlaps [start, end)."""
    return get_db().execute(
        "SELECT 1 FROM bookings WHERE car_id = ? AND status IN ('pending', 'confirmed')"
        " AND start_date < ? AND ? < end_date LIMIT 1",
        (car_id, end.isoformat(), start.isoformat()),
    ).fetchone() is not None


def create_request(car_id, renter_id, start, end, total_cents):
    """Insert a pending request. Raises DatesTakenError if the dates are gone."""
    if has_conflict(car_id, start, end):
        raise DatesTakenError()
    now = utc_now()
    db = get_db()
    try:
        with db:
            cur = db.execute(
                "INSERT INTO bookings (car_id, renter_id, start_date, end_date, total_cents, status, created_at, expires_at)"
                " VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)",
                (car_id, renter_id, start.isoformat(), end.isoformat(), total_cents,
                 to_utc_string(now), to_utc_string(now + REQUEST_LIFETIME)),
            )
    except sqlite3.IntegrityError as err:
        # two people grabbed the same dates at the same moment. Our check
        # passed for both, but the trigger only lets one of them in.
        if "already booked" in str(err):
            raise DatesTakenError() from err
        raise
    return cur.lastrowid


def get(booking_id):
    return get_db().execute(f"{_BOOKING_SELECT} WHERE b.id = ?", (booking_id,)).fetchone()


def list_for_renter(renter_id):
    return get_db().execute(
        f"{_BOOKING_SELECT} WHERE b.renter_id = ? ORDER BY b.start_date DESC", (renter_id,)
    ).fetchall()


def list_for_owner(owner_id):
    return get_db().execute(
        f"{_BOOKING_SELECT} WHERE c.owner_id = ? ORDER BY b.status = 'pending' DESC, b.start_date DESC",
        (owner_id,),
    ).fetchall()


def booked_ranges(car_id):
    """Upcoming active bookings on a car, so the car page can show taken dates (without saying who)."""
    return get_db().execute(
        "SELECT start_date, end_date, status FROM bookings"
        " WHERE car_id = ? AND status IN ('pending', 'confirmed') AND end_date > ? ORDER BY start_date",
        (car_id, today_utc().isoformat()),
    ).fetchall()


def change_status(booking_id, from_status, to_status):
    """Move a booking from one status to another. Returns False if it wasn't in from_status anymore.

    The status check sits in the WHERE clause, so an owner double-clicking
    "confirm", or confirming a request that just expired, is a no-op instead
    of a mess.
    """
    db = get_db()
    with db:
        cur = db.execute(
            "UPDATE bookings SET status = ? WHERE id = ? AND status = ?",
            (to_status, booking_id, from_status),
        )
    return cur.rowcount == 1


def completed_for_renter(renter_id):
    """Finished trips (confirmed, end date passed), plus whether this renter has reviewed each one yet."""
    return get_db().execute(
        f"SELECT * FROM ({_BOOKING_SELECT}) x"
        " LEFT JOIN (SELECT booking_id AS reviewed_booking FROM reviews WHERE reviewer_id = ?) r"
        " ON r.reviewed_booking = x.id"
        " WHERE x.renter_id = ? AND x.status = 'confirmed' AND x.end_date <= ? ORDER BY x.end_date DESC",
        (renter_id, renter_id, today_utc().isoformat()),
    ).fetchall()


def completed_for_owner(owner_id):
    """Same thing from the owner's side: finished trips on their cars."""
    return get_db().execute(
        f"SELECT * FROM ({_BOOKING_SELECT}) x"
        " LEFT JOIN (SELECT booking_id AS reviewed_booking FROM reviews WHERE reviewer_id = ?) r"
        " ON r.reviewed_booking = x.id"
        " WHERE x.owner_id = ? AND x.status = 'confirmed' AND x.end_date <= ? ORDER BY x.end_date DESC",
        (owner_id, owner_id, today_utc().isoformat()),
    ).fetchall()
