"""SQL for the watchlist: which renters are watching which cars."""

from ..db import get_db
from ..timeutil import now_string


def save(car_id, renter_id, target_price_cents):
    """Start watching, or just update the target price if they already are."""
    db = get_db()
    with db:
        db.execute(
            "INSERT INTO watches (car_id, renter_id, target_price_cents, created_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(car_id, renter_id) DO UPDATE SET target_price_cents = excluded.target_price_cents",
            (car_id, renter_id, target_price_cents, now_string()),
        )


def remove(car_id, renter_id):
    db = get_db()
    with db:
        db.execute("DELETE FROM watches WHERE car_id = ? AND renter_id = ?", (car_id, renter_id))


def get(car_id, renter_id):
    return get_db().execute(
        "SELECT * FROM watches WHERE car_id = ? AND renter_id = ?", (car_id, renter_id)
    ).fetchone()


def list_for_car(car_id):
    return get_db().execute("SELECT * FROM watches WHERE car_id = ?", (car_id,)).fetchall()


def list_for_renter(renter_id):
    """The renter's watchlist, with each car's current price next to their target."""
    return get_db().execute(
        "SELECT w.*, c.model, c.year, c.daily_price_cents, c.pickup_location"
        " FROM watches w JOIN cars c ON c.id = w.car_id"
        " WHERE w.renter_id = ? ORDER BY w.created_at DESC",
        (renter_id,),
    ).fetchall()
