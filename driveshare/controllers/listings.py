"""Car listing pages: list a car, my cars, car details, and editing price and availability."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..auth_session import login_required
from ..models import booking as booking_model
from ..models import car as car_model
from ..models import review as review_model
from ..models import watch as watch_model
from ..patterns.builder import VEHICLE_TYPES, FormListingBuilder, ListingDirector
from ..patterns.observer import WatchedCar
from ..timeutil import today_utc
from ..validation import parse_date, parse_dollars

bp = Blueprint("listings", __name__)


def _own_car_or_abort(car_id):
    """Load the car and make sure the logged-in user owns it. 404 if it doesn't exist, 403 if it isn't theirs."""
    car = car_model.get(car_id)
    if car is None:
        abort(404)
    if car["owner_id"] != g.user["id"]:
        abort(403)
    return car


@bp.route("/cars/new", methods=["GET", "POST"])
@login_required
def new_car():
    """Owner lists a car. The Builder does the assembling and checking."""
    errors = {}
    if request.method == "POST":
        builder = FormListingBuilder(g.user["id"], request.form)
        ListingDirector().construct(builder)
        errors = builder.errors
        if not errors:
            car_id = car_model.create_listing(builder.get_result())
            flash("Your car is listed!")
            return redirect(url_for("listings.detail", car_id=car_id))
    return render_template("listings/new.html", errors=errors, form=request.form, vehicle_types=VEHICLE_TYPES)


@bp.route("/cars/mine")
@login_required
def my_cars():
    return render_template("listings/mine.html", cars=car_model.list_by_owner(g.user["id"]))


@bp.route("/cars/<int:car_id>")
def detail(car_id):
    """Public car page. Anyone can look, logged in or not."""
    car = car_model.get(car_id)
    if car is None:
        abort(404)
    reviews = review_model.for_car(car_id)
    return render_template(
        "listings/detail.html",
        car=car,
        reviews=reviews,
        avg_rating=review_model.average(reviews),
        availability=car_model.list_availability(car_id),
        booked=booking_model.booked_ranges(car_id),
        watch=watch_model.get(car_id, g.user["id"]) if g.user else None,
        # dates carried over from search, to pre-fill the booking form
        start=request.args.get("start", ""),
        end=request.args.get("end", ""),
    )


@bp.route("/cars/<int:car_id>/edit")
@login_required
def edit(car_id):
    car = _own_car_or_abort(car_id)
    return render_template(
        "listings/edit.html", car=car, availability=car_model.list_availability(car_id), error=None
    )


@bp.route("/cars/<int:car_id>/price", methods=["POST"])
@login_required
def update_price(car_id):
    car = _own_car_or_abort(car_id)
    price = parse_dollars(request.form.get("daily_price"))
    if price is None:
        return _edit_with_error(car, "Enter a daily price, like 45 or 45.50.")
    # through the Subject, so anyone watching this car hears about it
    WatchedCar.load(car_id).set_price(price)
    flash("Price updated.")
    return redirect(url_for("listings.edit", car_id=car_id))


@bp.route("/cars/<int:car_id>/availability", methods=["POST"])
@login_required
def add_availability(car_id):
    car = _own_car_or_abort(car_id)
    start = parse_date(request.form.get("start_date"))
    end = parse_date(request.form.get("end_date"))
    if start is None or end is None or end <= start:
        return _edit_with_error(car, "Pick a start date and a later end date.")
    if start < today_utc():
        return _edit_with_error(car, "Availability can't start in the past.")
    WatchedCar.load(car_id).add_availability(start, end)
    flash("Availability added.")
    return redirect(url_for("listings.edit", car_id=car_id))


@bp.route("/cars/<int:car_id>/availability/<int:availability_id>/delete", methods=["POST"])
@login_required
def delete_availability(car_id, availability_id):
    _own_car_or_abort(car_id)
    car_model.delete_availability(car_id, availability_id)
    flash("Availability removed.")
    return redirect(url_for("listings.edit", car_id=car_id))


def _edit_with_error(car, message):
    # re-render instead of redirecting, so the message shows right next to the forms
    return render_template(
        "listings/edit.html", car=car, availability=car_model.list_availability(car["id"]), error=message
    ), 400
