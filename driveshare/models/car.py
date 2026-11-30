"""SQL for cars and their availability calendar."""

from ..db import get_db
from ..timeutil import now_string, today_utc

# every car query wants the owner's name for display, so share the SELECT
_CAR_SELECT = "SELECT cars.*, users.full_name AS owner_name FROM cars JOIN users ON users.id = cars.owner_id"


def list_newest(limit=6):
    """Most recently listed cars, for the home page."""
    return get_db().execute(
        f"{_CAR_SELECT} ORDER BY cars.created_at DESC, cars.id DESC LIMIT ?", (limit,)
    ).fetchall()


def get(car_id):
    return get_db().execute(f"{_CAR_SELECT} WHERE cars.id = ?", (car_id,)).fetchone()


def list_by_owner(owner_id):
    return get_db().execute(
        f"{_CAR_SELECT} WHERE cars.owner_id = ? ORDER BY cars.created_at DESC", (owner_id,)
    ).fetchall()


def create_listing(listing):
    """Save a CarListing that came out of the Builder, plus its availability. Returns the new id."""
    stamp = now_string()
    db = get_db()
    with db:  # one transaction, so we never end up with a car that has no calendar
        cur = db.execute(
            "INSERT INTO cars (owner_id, model, year, mileage, vehicle_type, pickup_location,"
            " daily_price_cents, color, seats, description, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                listing.owner_id, listing.model, listing.year, listing.mileage, listing.vehicle_type,
                listing.pickup_location, listing.daily_price_cents, listing.color, listing.seats,
                listing.description, stamp, stamp,
            ),
        )
        for start, end in listing.availability:
            db.execute(
                "INSERT INTO car_availability (car_id, start_date, end_date) VALUES (?, ?, ?)",
                (cur.lastrowid, start.isoformat(), end.isoformat()),
            )
    return cur.lastrowid


def update_price(car_id, price_cents):
    db = get_db()
    with db:
        db.execute(
            "UPDATE cars SET daily_price_cents = ?, updated_at = ? WHERE id = ?",
            (price_cents, now_string(), car_id),
        )


def list_availability(car_id):
    """Availability ranges that haven't ended yet. Old ones are just clutter."""
    return get_db().execute(
        "SELECT * FROM car_availability WHERE car_id = ? AND end_date > ? ORDER BY start_date",
        (car_id, today_utc().isoformat()),
    ).fetchall()


def add_availability(car_id, start, end):
    db = get_db()
    with db:
        db.execute(
            "INSERT INTO car_availability (car_id, start_date, end_date) VALUES (?, ?, ?)",
            (car_id, start.isoformat(), end.isoformat()),
        )
        db.execute("UPDATE cars SET updated_at = ? WHERE id = ?", (now_string(), car_id))


def delete_availability(car_id, availability_id):
    # car_id is in the WHERE too, so a made-up id from someone else's car does nothing
    db = get_db()
    with db:
        db.execute(
            "DELETE FROM car_availability WHERE id = ? AND car_id = ?", (availability_id, car_id)
        )


def search(location=None, start=None, end=None, vehicle_type=None, max_price_cents=None):
    """Cars matching whatever filters were given. Any filter left as None is skipped.

    With dates, the car needs one availability range that covers the whole
    trip (two ranges that happen to touch don't count, to keep it simple), and
    no active booking overlapping it.
    """
    sql = f"{_CAR_SELECT} WHERE 1 = 1"
    params = []
    if location:
        sql += " AND cars.pickup_location LIKE ?"
        params.append(f"%{location}%")
    if vehicle_type:
        sql += " AND cars.vehicle_type = ?"
        params.append(vehicle_type)
    if max_price_cents:
        sql += " AND cars.daily_price_cents <= ?"
        params.append(max_price_cents)
    if start and end:
        sql += (
            " AND EXISTS (SELECT 1 FROM car_availability a"
            " WHERE a.car_id = cars.id AND a.start_date <= ? AND a.end_date >= ?)"
        )
        sql += (
            " AND NOT EXISTS (SELECT 1 FROM bookings b WHERE b.car_id = cars.id"
            " AND b.status IN ('pending', 'confirmed') AND b.start_date < ? AND ? < b.end_date)"
        )
        params += [start.isoformat(), end.isoformat(), end.isoformat(), start.isoformat()]
    sql += " ORDER BY cars.daily_price_cents, cars.id"
    return get_db().execute(sql, params).fetchall()


def is_covered_by_availability(car_id, start, end):
    """True if one of the owner's availability ranges covers the whole trip."""
    return get_db().execute(
        "SELECT 1 FROM car_availability WHERE car_id = ? AND start_date <= ? AND end_date >= ? LIMIT 1",
        (car_id, start.isoformat(), end.isoformat()),
    ).fetchone() is not None
