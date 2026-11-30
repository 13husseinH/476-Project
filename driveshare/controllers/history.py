"""Rental history for both sides, and leaving a review after a trip."""

import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..auth_session import login_required
from ..models import booking as booking_model
from ..models import notification
from ..models import review as review_model
from ..timeutil import today_utc
from ..validation import parse_int

bp = Blueprint("history", __name__)


@bp.route("/history")
@login_required
def rental_history():
    return render_template(
        "history/list.html",
        as_renter=booking_model.completed_for_renter(g.user["id"]),
        as_owner=booking_model.completed_for_owner(g.user["id"]),
    )


def _reviewable_booking_or_abort(booking_id):
    """The booking plus who's being reviewed. Only the two people on a finished, confirmed trip get through."""
    booking = booking_model.get(booking_id)
    if booking is None:
        abort(404)
    me = g.user["id"]
    if me == booking["renter_id"]:
        reviewee_id, reviewee_name = booking["owner_id"], booking["owner_name"]
    elif me == booking["owner_id"]:
        reviewee_id, reviewee_name = booking["renter_id"], booking["renter_name"]
    else:
        abort(403)
    # reviewing a trip that never happened (or hasn't finished) doesn't make sense
    if booking["status"] != "confirmed" or booking["end_date"] > today_utc().isoformat():
        abort(400)
    return booking, reviewee_id, reviewee_name


@bp.route("/bookings/<int:booking_id>/review", methods=["GET", "POST"])
@login_required
def review(booking_id):
    booking, reviewee_id, reviewee_name = _reviewable_booking_or_abort(booking_id)
    if review_model.exists(booking_id, g.user["id"]):
        flash("You already reviewed this trip.", "error")
        return redirect(url_for("history.rental_history"))

    error = None
    if request.method == "POST":
        rating = parse_int(request.form.get("rating"), 1, 5)
        comment = request.form.get("comment", "").strip() or None
        if rating is None:
            error = "Pick a rating from 1 to 5."
        elif comment and len(comment) > review_model.MAX_COMMENT:
            error = f"Keep the comment under {review_model.MAX_COMMENT} characters."
        else:
            try:
                review_model.create(booking_id, g.user["id"], reviewee_id, rating, comment)
            except sqlite3.IntegrityError:
                # double-submitted form. The UNIQUE constraint caught the second one.
                flash("You already reviewed this trip.", "error")
                return redirect(url_for("history.rental_history"))
            notification.add(
                reviewee_id,
                f"{g.user['full_name']} left you a {rating}-star review.",
                url_for("auth.account"),
            )
            flash("Thanks for the review!")
            return redirect(url_for("history.rental_history"))

    return render_template("history/review.html", booking=booking, reviewee_name=reviewee_name, error=error)
