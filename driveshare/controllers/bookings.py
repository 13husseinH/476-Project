"""Booking requests: renters ask for dates, owners confirm or decline."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..auth_session import login_required
from ..models import booking as booking_model
from ..models import car as car_model
from ..models import notification
from ..patterns.observer import WatchedCar
from ..patterns.proxy import PaymentError, PaymentProxy
from ..filters import money
from ..timeutil import today_utc
from ..validation import parse_date

bp = Blueprint("bookings", __name__)


@bp.before_app_request
def expire_stale_requests():
    """Clean up lapsed requests before any page reads booking data, so nothing ever shows a stale 'pending'."""
    if request.endpoint == "static":
        return  # CSS/JS requests don't need to touch the DB
    expired = booking_model.expire_stale()
    for row in expired:
        _tell_renter(booking_model.get(row["id"]), "expired because the owner didn't answer in time")
    # an expired request frees its dates, so let the car's watchers know
    for car_id in {row["car_id"] for row in expired}:
        WatchedCar.load(car_id).availability_opened()


def _car_title(booking):
    return f"{booking['year']} {booking['model']}"


def _tell_renter(booking, what_happened):
    """One place for the 'your booking was ___' notifications."""
    notification.add(
        booking["renter_id"],
        f"Your booking for the {_car_title(booking)} ({booking['start_date']} to {booking['end_date']}) {what_happened}.",
        url_for("bookings.my_bookings"),
    )


@bp.route("/cars/<int:car_id>/book", methods=["POST"])
@login_required
def request_booking(car_id):
    car = car_model.get(car_id)
    if car is None:
        abort(404)

    start = parse_date(request.form.get("start_date"))
    end = parse_date(request.form.get("end_date"))
    error = None
    if car["owner_id"] == g.user["id"]:
        error = "You can't book your own car."
    elif start is None or end is None or end <= start:
        error = "Pick a start date and a later end date."
    elif start < today_utc():
        error = "The trip can't start in the past."
    elif not car_model.is_covered_by_availability(car_id, start, end):
        error = "The car isn't available for all of those dates."
    else:
        # price is locked in when they ask, so a later price change doesn't
        # surprise anyone halfway through
        total = (end - start).days * car["daily_price_cents"]
        try:
            booking_model.create_request(car_id, g.user["id"], start, end, total)
        except booking_model.DatesTakenError:
            error = "Someone already has those dates. Try different ones."
        else:
            notification.add(
                car["owner_id"],
                f"{g.user['full_name']} wants to book your {car['year']} {car['model']} from {start} to {end}.",
                url_for("bookings.my_bookings"),
            )
            flash("Request sent! The owner has 24 hours to respond.")
            return redirect(url_for("bookings.my_bookings"))

    flash(error, "error")
    # send their dates back so they don't have to pick them again
    return redirect(url_for("listings.detail", car_id=car_id, start=request.form.get("start_date"), end=request.form.get("end_date")))


@bp.route("/bookings")
@login_required
def my_bookings():
    """Both sides on one page: trips you asked for, and requests for your cars."""
    return render_template(
        "bookings/list.html",
        trips=booking_model.list_for_renter(g.user["id"]),
        requests=booking_model.list_for_owner(g.user["id"]),
    )


def _owners_booking_or_abort(booking_id):
    booking = booking_model.get(booking_id)
    if booking is None:
        abort(404)
    if booking["owner_id"] != g.user["id"]:
        abort(403)
    return booking


@bp.route("/bookings/<int:booking_id>/confirm", methods=["POST"])
@login_required
def confirm(booking_id):
    booking = _owners_booking_or_abort(booking_id)
    if booking_model.change_status(booking_id, "pending", "confirmed"):
        _tell_renter(booking, "was confirmed. You can pay for it on your bookings page")
        flash("Booking confirmed.")
    else:
        flash("That request isn't pending anymore (it may have expired).", "error")
    return redirect(url_for("bookings.my_bookings"))


@bp.route("/bookings/<int:booking_id>/decline", methods=["POST"])
@login_required
def decline(booking_id):
    booking = _owners_booking_or_abort(booking_id)
    if booking_model.change_status(booking_id, "pending", "declined"):
        _tell_renter(booking, "was declined")
        WatchedCar.load(booking["car_id"]).availability_opened()
        flash("Request declined.")
    else:
        flash("That request isn't pending anymore.", "error")
    return redirect(url_for("bookings.my_bookings"))


@bp.route("/bookings/<int:booking_id>/pay", methods=["POST"])
@login_required
def pay(booking_id):
    """The "Pay $X" button. Always goes through the proxy, never the real service."""
    try:
        amount = PaymentProxy(g.user).pay(booking_id)
    except PaymentError as err:
        flash(str(err), "error")
    else:
        flash(f"Paid {money(amount)}. The owner has been notified.")
    return redirect(url_for("bookings.my_bookings"))
