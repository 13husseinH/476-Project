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
