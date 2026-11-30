"""SQL for owner <-> renter messages."""

from ..db import get_db
from ..timeutil import now_string

MAX_LENGTH = 2000


def send(car_id, sender_id, recipient_id, body):
    db = get_db()
    with db:
        db.execute(
            "INSERT INTO messages (car_id, sender_id, recipient_id, body, created_at) VALUES (?, ?, ?, ?, ?)",
            (car_id, sender_id, recipient_id, body, now_string()),
        )


def thread(car_id, user_id, other_id):
    """Every message between these two people about this car, oldest first."""
    return get_db().execute(
        "SELECT m.*, u.full_name AS sender_name FROM messages m JOIN users u ON u.id = m.sender_id"
        " WHERE m.car_id = ? AND ((m.sender_id = ? AND m.recipient_id = ?) OR (m.sender_id = ? AND m.recipient_id = ?))"
        " ORDER BY m.id",
        (car_id, user_id, other_id, other_id, user_id),
    ).fetchall()


def conversations(user_id):
    """One row per (car, other person) the user has talked with, newest conversation first."""
    # "mine" flips every message around so other_id is always the other
    # person, whether they sent it or got it. Then grab the latest message per pair.
    return get_db().execute(
        """
        WITH mine AS (
            SELECT id, car_id,
                   CASE WHEN sender_id = :me THEN recipient_id ELSE sender_id END AS other_id
            FROM messages WHERE sender_id = :me OR recipient_id = :me
        ),
        latest AS (
            SELECT car_id, other_id, MAX(id) AS last_id FROM mine GROUP BY car_id, other_id
        )
        SELECT l.car_id, l.other_id, m.body, m.created_at, m.sender_id,
               u.full_name AS other_name, c.year, c.model
        FROM latest l
        JOIN messages m ON m.id = l.last_id
        JOIN users u ON u.id = l.other_id
        JOIN cars c ON c.id = l.car_id
        ORDER BY l.last_id DESC
        """,
        {"me": user_id},
    ).fetchall()
