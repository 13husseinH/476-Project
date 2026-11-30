"""Watch / unwatch a car, and the watchlist page."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..auth_session import login_required
from ..models import car as car_model
from ..models import watch as watch_model
from ..validation import parse_dollars

bp = Blueprint("watchlist", __name__)


@bp.route("/cars/<int:car_id>/watch", methods=["POST"])
@login_required
def watch(car_id):
    car = car_model.get(car_id)
    if car is None:
        abort(404)
    if car["owner_id"] == g.user["id"]:
        flash("That's your own car.", "error")
        return redirect(url_for("listings.detail", car_id=car_id))

    # blank target = "tell me about any price drop"
    raw = request.form.get("target_price", "").strip()
    target = parse_dollars(raw) if raw else None
    if raw and target is None:
        flash("Target price should be a dollar amount, like 40.", "error")
        return redirect(url_for("listings.detail", car_id=car_id))

    watch_model.save(car_id, g.user["id"], target)
    flash("Watching this car. We'll let you know when something changes.")
    return redirect(url_for("listings.detail", car_id=car_id))


@bp.route("/cars/<int:car_id>/unwatch", methods=["POST"])
@login_required
def unwatch(car_id):
    watch_model.remove(car_id, g.user["id"])
    flash("Stopped watching.")
    return redirect(request.referrer or url_for("watchlist.my_watchlist"))


@bp.route("/watchlist")
@login_required
def my_watchlist():
    return render_template("watchlist/list.html", watches=watch_model.list_for_renter(g.user["id"]))
