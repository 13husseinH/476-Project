"""Search page, plus the small JSON API its JavaScript calls."""

from flask import Blueprint, jsonify, render_template, request, url_for

from ..filters import money
from ..models import car as car_model
from ..patterns.builder import VEHICLE_TYPES
from ..timeutil import today_utc
from ..validation import parse_date, parse_dollars

bp = Blueprint("search", __name__)


@bp.route("/search")
def search_page():
    # the page is just an empty shell. The Mediator JS fills in the results.
    return render_template("search/search.html", vehicle_types=VEHICLE_TYPES)


def _bad_request(message):
    return jsonify(error=message, status=400), 400


@bp.route("/api/search")
def api_search():
    """Search with optional location, dates, type, and max price. Returns JSON."""
    args = request.args
    location = args.get("location", "").strip() or None

    vehicle_type = args.get("type") or None
    if vehicle_type and vehicle_type not in VEHICLE_TYPES:
        return _bad_request("Unknown vehicle type.")

    max_price = None
    if args.get("max_price"):
        max_price = parse_dollars(args["max_price"])
        if max_price is None:
            return _bad_request("Max price should be a dollar amount.")

    # dates are both-or-neither. One date on its own doesn't mean much.
    start, end = parse_date(args.get("start")), parse_date(args.get("end"))
    if args.get("start") or args.get("end"):
        if start is None or end is None:
            return _bad_request("Pick both a start and an end date.")
        if end <= start:
            return _bad_request("The end date has to be after the start date.")
        if start < today_utc():
            return _bad_request("The start date can't be in the past.")

    cars = car_model.search(location, start, end, vehicle_type, max_price)
    results = [
        {
            "id": c["id"],
            "title": f"{c['year']} {c['model']}",
            "type": c["vehicle_type"],
            "location": c["pickup_location"],
            "price": money(c["daily_price_cents"]),
            # carry the dates over so the car page can pre-fill the booking form
            "url": url_for("listings.detail", car_id=c["id"], start=args.get("start") or None, end=args.get("end") or None),
        }
        for c in cars
    ]
    return jsonify(results=results, count=len(results))
