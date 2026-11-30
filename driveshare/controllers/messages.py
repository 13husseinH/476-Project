"""Messaging between owners and renters. Works before any booking exists."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..auth_session import login_required
from ..models import car as car_model
from ..models import message as message_model
from ..models import notification
from ..models import user as user_model

bp = Blueprint("messages", __name__)


@bp.route("/messages")
@login_required
def inbox():
    return render_template("messages/inbox.html", conversations=message_model.conversations(g.user["id"]))


def _thread_parts_or_abort(car_id, other_id):
    """Check this conversation is allowed and return (car, other user).

    One of the two people has to be the car's owner. Without that rule, any
    two users could chat "about" a random car, and it'd stop being owner-renter messaging.
    """
    car = car_model.get(car_id)
    other = user_model.get_by_id(other_id)
    if car is None or other is None:
        abort(404)
    if other_id == g.user["id"]:
        abort(400)
    if car["owner_id"] not in (g.user["id"], other_id):
        abort(403)
    return car, other


@bp.route("/messages/<int:car_id>/<int:other_id>", methods=["GET", "POST"])
@login_required
def conversation(car_id, other_id):
    car, other = _thread_parts_or_abort(car_id, other_id)

    if request.method == "POST":
        body = request.form.get("body", "").strip()
        if not body or len(body) > message_model.MAX_LENGTH:
            flash(f"Messages need to be between 1 and {message_model.MAX_LENGTH} characters.", "error")
        else:
            message_model.send(car_id, g.user["id"], other_id, body)
            # the link points at the thread from the recipient's side (they're "me" there)
            notification.add(
                other_id,
                f"New message from {g.user['full_name']} about the {car['year']} {car['model']}.",
                url_for("messages.conversation", car_id=car_id, other_id=g.user["id"]),
            )
        # redirect after POST, so refreshing the page doesn't send the message twice
        return redirect(url_for("messages.conversation", car_id=car_id, other_id=other_id))

    return render_template(
        "messages/thread.html", car=car, other=other, messages=message_model.thread(car_id, g.user["id"], other_id)
    )
