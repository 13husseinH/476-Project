"""In-app notifications: add one, list them, mark them read."""

from ..db import get_db
from ..timeutil import now_string


def add(user_id, message, link=None):
    db = get_db()
    with db:
        db.execute(
            "INSERT INTO notifications (user_id, message, link, created_at) VALUES (?, ?, ?, ?)",
            (user_id, message, link, now_string()),
        )


def list_for_user(user_id, limit=50):
    # id as a tiebreaker, since several can land in the same second
    return get_db().execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()


def unread_count(user_id):
    return get_db().execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND read_at IS NULL", (user_id,)
    ).fetchone()[0]


def mark_all_read(user_id):
    db = get_db()
    with db:
        db.execute(
            "UPDATE notifications SET read_at = ? WHERE user_id = ? AND read_at IS NULL", (now_string(), user_id)
        )
