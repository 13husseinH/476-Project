"""SQL for reviews and ratings."""

from ..db import get_db
from ..timeutil import now_string

MAX_COMMENT = 1000

_REVIEW_SELECT = (
    "SELECT r.*, reviewer.full_name AS reviewer_name FROM reviews r"
    " JOIN users reviewer ON reviewer.id = r.reviewer_id"
)


def create(booking_id, reviewer_id, reviewee_id, rating, comment):
    db = get_db()
    with db:
        db.execute(
            "INSERT INTO reviews (booking_id, reviewer_id, reviewee_id, rating, comment, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (booking_id, reviewer_id, reviewee_id, rating, comment, now_string()),
        )


def exists(booking_id, reviewer_id):
    return get_db().execute(
        "SELECT 1 FROM reviews WHERE booking_id = ? AND reviewer_id = ?", (booking_id, reviewer_id)
    ).fetchone() is not None


def about_user(user_id):
    return get_db().execute(
        f"{_REVIEW_SELECT} WHERE r.reviewee_id = ? ORDER BY r.created_at DESC", (user_id,)
    ).fetchall()


def for_car(car_id):
    """Renters' reviews from trips in this car (the owner's reviews of renters don't belong on the car page)."""
    return get_db().execute(
        f"{_REVIEW_SELECT} JOIN bookings b ON b.id = r.booking_id"
        " WHERE b.car_id = ? AND r.reviewer_id = b.renter_id ORDER BY r.created_at DESC",
        (car_id,),
    ).fetchall()


def average(reviews):
    """Average rating to 1 decimal, or None when there aren't any reviews yet."""
    if not reviews:
        return None
    return round(sum(r["rating"] for r in reviews) / len(reviews), 1)
